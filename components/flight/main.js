// =====================================================================================================
// AEROTHERM — real-time flight simulator component (Streamlit components v2, no build step).
// Rendering: Three.js (vendored, MIT).  Physics: PHYS (physics.js, mirror of engine/flight.py).
// Python sends {sid, p, env, start, launch, mission, settings, replay?}; the component returns
// state "flight_log" when a flight ends.  The browser never invents temperatures: every colour,
// number and arrow is driven by the PHYS state.
// =====================================================================================================
const K0 = 273.15;
const fmt = (v, d = 1) => (v === undefined || v === null || !isFinite(v)) ? "—" : v.toFixed(d);

function colormap(f) { // calibrated thermal palette: blue -> cyan -> green -> yellow -> orange -> red -> white
  const stops = [[0, [20, 40, 160]], [0.18, [0, 170, 230]], [0.36, [40, 200, 90]], [0.54, [240, 230, 40]],
    [0.72, [250, 140, 20]], [0.88, [230, 30, 30]], [1.0, [255, 255, 255]]];
  f = Math.min(1, Math.max(0, f));
  for (let i = 1; i < stops.length; i++) if (f <= stops[i][0]) {
    const [a, ca] = stops[i - 1], [b, cb] = stops[i], t = (f - a) / (b - a);
    return ca.map((c, j) => Math.round(c + t * (cb[j] - c)));
  }
  return [255, 255, 255];
}

const CSS = `
.at-root{position:relative;width:100%;height:740px;background:#050a14;border-radius:10px;overflow:hidden;
  font-family:'Inter','Segoe UI',system-ui,sans-serif;color:#e8eef6;user-select:none;outline:none}
.at-root canvas.gl{position:absolute;inset:0;width:100%;height:100%}
.at-panel{position:absolute;background:rgba(8,16,30,.88);border:1px solid rgba(56,198,244,.28);border-radius:8px;
  padding:8px 10px;font-size:12px}
.at-tl{top:10px;left:10px;width:270px}
.at-rcol{position:absolute;top:10px;right:10px;width:300px;display:flex;flex-direction:column;gap:6px;pointer-events:none;
  max-height:calc(100% - 390px)}
.at-rcol .at-panel{position:relative;pointer-events:auto;flex:none}
.at-rcol .at-tr{flex:0 1 auto;min-height:60px;overflow-y:auto;scrollbar-width:thin}
.at-title{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#38c6f4;margin-bottom:4px;font-weight:600}
.at-row{display:flex;justify-content:space-between;gap:8px;line-height:1.45}.at-row span:last-child{font-variant-numeric:tabular-nums;color:#fff}
.at-warn{position:absolute;top:10px;left:50%;transform:translateX(-50%);max-width:46%;text-align:center;font-size:13px;font-weight:600;
  padding:6px 14px;border-radius:6px;display:none}
.at-warn.amber{display:block;background:rgba(255,176,32,.16);border:1px solid #ffb020;color:#ffd27a}
.at-warn.red{display:block;background:rgba(255,59,59,.18);border:1px solid #ff3b3b;color:#ff9b9b}
.at-bottom{position:absolute;left:0;right:0;bottom:0;height:150px;background:linear-gradient(180deg,rgba(6,12,22,.0),rgba(6,12,22,.92) 30%);}
.at-bottom canvas{position:absolute;left:0;bottom:0;width:100%;height:150px}
.at-lever{position:absolute;right:18px;bottom:160px;width:58px;height:210px;border-radius:10px;background:rgba(10,20,36,.85);
  border:1px solid rgba(56,198,244,.3);cursor:ns-resize}
.at-lever .slot{position:absolute;left:26px;top:14px;bottom:14px;width:6px;background:#1c2a40;border-radius:3px}
.at-lever .knob{position:absolute;left:8px;width:42px;height:22px;border-radius:5px;background:linear-gradient(#cfd8e3,#7b8794);
  box-shadow:0 0 8px rgba(56,198,244,.6)}
.at-lever .lbl{position:absolute;bottom:-18px;width:100%;text-align:center;font-size:10px;color:#cfe0f0;text-shadow:0 0 3px #000,0 1px 2px #000}
.at-stick{position:absolute;right:90px;bottom:160px;width:120px;height:120px;border-radius:50%;background:radial-gradient(circle,#13223a,#0a1424);
  border:1px solid rgba(56,198,244,.3);cursor:grab}
.at-stick .knob{position:absolute;width:34px;height:34px;border-radius:50%;background:radial-gradient(circle at 35% 35%,#dfe7f1,#5e6b7a);
  box-shadow:0 0 10px rgba(56,198,244,.5);left:43px;top:43px}
.at-stick .lbl{position:absolute;bottom:-18px;width:100%;text-align:center;font-size:10px;color:#cfe0f0;text-shadow:0 0 3px #000,0 1px 2px #000}
.at-btns{position:absolute;left:10px;bottom:160px;display:flex;flex-wrap:wrap;gap:5px;width:300px}
.at-btn{background:rgba(12,24,42,.9);border:1px solid rgba(56,198,244,.35);color:#cfe9f7;border-radius:5px;padding:4px 8px;font-size:11px;cursor:pointer}
.at-btn.on{background:#0f4a66;border-color:#38c6f4;color:#fff}
.at-btn.hot{background:#5a1d12;border-color:#ff6a3d;color:#fff}
.at-legend{display:none}
.at-legend .bar{height:12px;border-radius:3px;margin:4px 0}
.at-legend .ticks{display:flex;justify-content:space-between;font-size:10px;color:#cfe}
.at-info{position:absolute;left:10px;top:10px;width:330px;display:none;max-height:calc(100% - 400px);overflow:auto;z-index:2;background:rgba(8,16,30,.97)!important}
.at-info canvas{width:100%;height:70px;background:#07101d;border-radius:4px;margin-top:4px}
.at-itabs{display:flex;gap:4px;margin-bottom:6px;align-items:center}
.at-itabs button{flex:1;background:#0f2338;border:1px solid rgba(56,198,244,.3);color:#cfe9f7;border-radius:5px;padding:3px 4px;font-size:10.5px;cursor:pointer}
.at-itabs button.on{background:#0f4a66;border-color:#38c6f4;color:#fff}
.at-itabs .x{flex:0 0 22px;background:none;border:none;color:#9fb3c8;font-size:14px}
.at-ex{font-size:12px;line-height:1.5;color:#d5e2ee}.at-ex p{margin:4px 0}
.at-ex .st{font-weight:700;padding:3px 6px;border-radius:4px;display:inline-block;margin-bottom:3px}
.at-ex .st.red{background:#5a1d12;color:#ffb3a0}.at-ex .st.amber{background:#4a3510;color:#ffd98a}.at-ex .st.ok{background:#0f3a2a;color:#9fe8bd}
.at-bar{height:10px;border-radius:3px;margin:2px 0 6px 0}
.at-cmp td{padding:1px 6px 1px 0;font-size:11px}.at-cmp tr.sel td{color:#fff;font-weight:700}
.at-tag{position:absolute;left:0;top:0;font-size:11px;padding:2px 6px;border-radius:4px;background:rgba(0,0,0,.65);border:1px solid #555;
  pointer-events:none;white-space:nowrap;transform:translate(-50%,-120%)}
.at-center{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;pointer-events:none}
.at-msg{background:rgba(6,12,24,.9);border:1px solid #38c6f4;border-radius:10px;padding:18px 26px;text-align:center;pointer-events:auto;max-width:460px}
.at-msg h3{margin:0 0 6px 0;color:#38c6f4;font-size:18px}.at-msg p{margin:4px 0;font-size:13px;color:#cfe0ee}
.at-help{position:absolute;inset:60px 25%;display:none;font-size:12px;line-height:1.7;z-index:5}
.at-pause{position:absolute;inset:0;display:none;align-items:center;justify-content:center;background:rgba(4,8,16,.55);z-index:4}
.at-pause .box{background:rgba(8,16,30,.96);border:1px solid #38c6f4;border-radius:12px;padding:18px 22px;width:340px;text-align:center}
.at-pause h3{margin:0 0 4px 0;color:#38c6f4;font-size:20px;letter-spacing:.12em}
.at-pause .sum{font-size:12px;color:#9fb3c8;margin-bottom:12px}
.at-pause button{display:block;width:100%;margin:6px 0;padding:9px 10px;border-radius:7px;font-size:14px;cursor:pointer;
  background:#0f2338;border:1px solid rgba(56,198,244,.45);color:#e8f6ff}
.at-pause button:hover{background:#15334f}.at-pause button.pri{background:#0f4a66;border-color:#38c6f4;font-weight:600}
.at-live-more{display:block;margin-top:6px;font-size:11px;color:#38c6f4;cursor:pointer;text-align:right}
.at-scrub{position:absolute;left:330px;right:200px;bottom:158px;display:none}
.at-fps{position:absolute;left:290px;right:320px;top:10px;display:none;font:10.5px/1.45 Menlo,monospace;color:#bfe9ff;text-align:center;
  background:rgba(5,10,20,.85);border:1px solid rgba(56,198,244,.35);border-radius:5px;padding:3px 8px;pointer-events:none}
.at-root.fps-on .at-warn{top:64px}
.at-coach{position:absolute;left:50%;top:12px;transform:translateX(-50%);width:min(470px,calc(100% - 700px));min-width:300px;display:none;z-index:3;
  background:rgba(6,14,28,.94);border:1px solid #ffd84a;border-radius:9px;padding:8px 30px 8px 12px;font-size:13.5px;line-height:1.45;color:#fff}
.at-coach b{color:#ffd84a}.at-coach .x{position:absolute;right:6px;top:4px;cursor:pointer;color:#9fb3c8;font-size:15px}
.at-coach .k{font-size:10px;letter-spacing:.12em;color:#ffd84a;font-weight:700}
.at-root.fps-on .at-coach{top:64px}
.at-focus{position:absolute;left:50%;top:46%;transform:translate(-50%,-50%);display:none;background:rgba(6,12,24,.92);border:1px solid #38c6f4;
  border-radius:8px;padding:10px 16px;font-size:14px;color:#fff;pointer-events:none}
.at-scrub input{width:100%}
`;

const HTML = `<div class="at-root" tabindex="0">
  <canvas class="gl"></canvas>
  <div class="at-panel at-tl"><div class="at-title" data-k="mtitle">Mission</div><div data-k="mbody"></div></div>
  <div class="at-rcol">
  <div class="at-panel at-tr"><div class="at-title" data-k="livetitle">Live engineering data</div><div data-k="live"></div></div>
  <div class="at-warn" data-k="warn"></div>
  <div class="at-panel at-legend" data-k="legend"><div class="at-title">Thermal Vision · component temperature</div>
    <div class="bar" data-k="lbar"></div><div class="ticks" data-k="lticks"></div>
    <div style="font-size:10px;color:#9fb3c8;margin-top:3px" title="Lumped-parameter model: one average temperature per component, not a CFD or spatial field.">One average temperature per part (lumped model) ·
    <span style="color:#ffd84a">electrical</span> · <span style="color:#5dff9b">shaft</span> · <span style="color:#ff6a4a">heat out</span> · <span style="color:#6ec8ff">cooling air</span></div></div>
  </div>
  <div class="at-panel at-info" data-k="info"><div class="at-itabs" data-k="itabs"></div><div data-k="infotext"></div><canvas data-k="spark"></canvas></div>
  <div class="at-bottom"><canvas data-k="inst"></canvas></div>
  <div class="at-btns" data-k="btns"></div>
  <div class="at-lever" data-k="lever"><div class="slot"></div><div class="knob" data-k="lknob"></div><div class="lbl">THROTTLE</div></div>
  <div class="at-stick" data-k="stick"><div class="knob" data-k="sknob"></div><div class="lbl">STICK (drag)</div></div>
  <div class="at-scrub" data-k="scrub"><input type="range" min="0" max="1000" value="0" data-k="scrubin"></div>
  <div class="at-pause" data-k="pause"></div>
  <div class="at-panel at-help" data-k="help"></div>
  <div class="at-center" data-k="center"></div>
  <div class="at-fps" data-k="fps"></div>
  <div class="at-coach" data-k="coach"></div>
  <div class="at-focus" data-k="focus">Click the simulator to use the keyboard</div>
</div>`;

// Graphics presets (P1 performance work).  "auto" starts at Balanced geometry and adapts the render resolution
// to the measured frame rate.  Nothing here changes the physics: PHYS always steps at a fixed 120 Hz.
const QUALITY = {
  performance: { label: "Performance", dpr: 1.0, aa: false, terrain: 90, trees: 350, clouds: 14, cloudSeg: [10, 7], fog: 2300, instHz: 15, panelMs: 250 },
  balanced: { label: "Balanced", dpr: 1.5, aa: false, terrain: 140, trees: 800, clouds: 26, cloudSeg: [12, 9], fog: 2800, instHz: 20, panelMs: 200 },
  high: { label: "High", dpr: 2.0, aa: true, terrain: 200, trees: 1400, clouds: 40, cloudSeg: [14, 10], fog: 3200, instHz: 30, panelMs: 160 },
};
function qualityKey(q) { q = String(q || "auto").toLowerCase(); return q === "low" ? "performance" : (QUALITY[q] || q === "auto") ? q : "auto"; }
// one registry for every animation loop the app starts (flight, lab) so duplicates are visible in diagnostics
const LOOPS = (window.__AT_LOOPREG = window.__AT_LOOPREG || new Set());
function loopCount() { window.__AT_LOOPS = LOOPS.size; return LOOPS.size; }

export default function (component) {
  const { data, setStateValue, parentElement } = component;
  let host = parentElement.querySelector(".at-root");
  if (!host) {
    const st = document.createElement("style"); st.textContent = CSS; parentElement.appendChild(st);
    const wrap = document.createElement("div"); wrap.innerHTML = HTML; parentElement.appendChild(wrap.firstElementChild);
    host = parentElement.querySelector(".at-root");
    host.__sim = { started: false };
  }
  const sim = host.__sim;
  // Streamlit calls the returned function when the component unmounts (page navigation).  It can also be called
  // early if a rerun interrupts this call, so it only disposes when the simulator has really left the page.
  const cleanup = () => setTimeout(() => { if (!host.isConnected && sim.dispose) { sim.dispose(); sim.sid = null; } }, 250);
  if (!data || !data.p) return cleanup;
  if (sim.sid === data.sid) {                // same session: keep the running simulation untouched
    if (sim.setMode) sim.setMode((data.settings || {}).ui_mode);   // Beginner/Engineering switch only changes the HUD
    return cleanup;
  }
  sim.sid = data.sid;
  const base = window.location.href.split("?")[0].split("#")[0].replace(/[^/]*$/, "");
  import(new URL("app/static/vendor/three.module.min.js", base).href).then((THREE) => {
    if (sim.dispose) sim.dispose();
    if (!host.isConnected || sim.sid !== data.sid) return;   // left the page (or a newer flight was requested) while loading
    startSim(THREE, host, sim, data, setStateValue);
  }).catch((e) => { host.querySelector("[data-k=center]").innerHTML = `<div class="at-msg"><h3>3D engine failed to load</h3><p>${e}</p></div>`; });
  return cleanup;
}

function fallbackGeo(P) {
  return { livery: {}, battery_pos: (P.build || {}).battery_pos || "mid", payload: P.payload || 0, fuselage: { kind: "trainer" },
    wing: { span: P.span, chord: P.chord }, htail: {}, vtail: {}, gear: { kind: P.skid ? "skid" : (P.retract ? "retract" : "tri") },
    motor: { P: P.P_shaft_max }, propeller: { D: P.D_prop }, battery: { mass: P.mc_batt / 1000, Ns: P.Ns }, esc: { I: P.I_esc_max },
    cooling: { kind: P.cool_frac >= 0.5 ? "duct" : P.cool_frac >= 0.3 ? "scoop" : "none" } };
}

function startSim(THREE, host, sim, D, setStateValue) {
  const ELC = {}; const $ = (k) => ELC[k] || (ELC[k] = host.querySelector(`[data-k=${k}]`));
  const htmlCache = new Map();          // write innerHTML only when the text actually changed
  const setHTML = (el, h) => { if (htmlCache.get(el) !== h) { htmlCache.set(el, h); el.innerHTML = h; } };
  const P = D.p, ENV = Object.assign({}, D.env), M = D.mission || {}, S = D.settings || {};
  let BEGIN = S.ui_mode === "beginner";     // Beginner: fewer instruments and plain-language live data (same simulation)
  let liveAll = !BEGIN;
  const REPLAY = D.replay || null;
  const old = host.querySelector("canvas.gl"); const canvas = document.createElement("canvas"); canvas.className = "gl"; old.replaceWith(canvas);
  const AC = new AbortController(); const sig = { signal: AC.signal };
  const QK = qualityKey(S.quality), AUTO = QK === "auto", Q = QUALITY[AUTO ? "balanced" : QK];
  const DEV_DPR = window.devicePixelRatio || 1;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: Q.aa, powerPreference: "high-performance" });
  let renderScale = Math.min(DEV_DPR, Q.dpr);              // device pixels per CSS pixel actually rendered
  renderer.setPixelRatio(renderScale);
  const scene = new THREE.Scene();
  const SKY = new THREE.Color(0x8fb8de), THERMAL_BG = new THREE.Color(0x0a0f1e);
  scene.background = SKY; scene.fog = new THREE.Fog(0x9fc3e3, 400, Q.fog);
  const camera = new THREE.PerspectiveCamera(60, 1, 0.05, 6000);
  scene.add(new THREE.HemisphereLight(0xdfefff, 0x3a4a2a, 0.9));
  const sun = new THREE.DirectionalLight(0xfff2dd, 1.6); sun.position.set(-400, 600, 300); scene.add(sun);

  // ------------------------------------------------------------------ world
  const world = new THREE.Group(); scene.add(world);
  {
    const N = Q.terrain, SZ = 6000;
    const g = new THREE.PlaneGeometry(SZ, SZ, N, N); g.rotateX(-Math.PI / 2);
    const pos = g.attributes.position, col = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), z = pos.getZ(i) - 600, h = PHYS.height(x, z);
      pos.setY(i, h); pos.setZ(i, z);
      let c;
      if (h < 0.5) c = [0.76, 0.70, 0.52];
      else if (h > 190) c = [0.94, 0.95, 0.97];
      else if (h > 110) c = [0.45, 0.42, 0.40];
      else { const n = 0.5 + 0.5 * Math.sin(x * 0.05) * Math.cos(z * 0.04); c = [0.22 + 0.06 * n, 0.42 + 0.1 * n, 0.20]; }
      col.set(c, i * 3);
    }
    g.setAttribute("color", new THREE.BufferAttribute(col, 3)); g.computeVertexNormals();
    world.add(new THREE.Mesh(g, new THREE.MeshLambertMaterial({ vertexColors: true })));
    const water = new THREE.Mesh(new THREE.PlaneGeometry(SZ, SZ), new THREE.MeshPhongMaterial({ color: 0x2a6f9e, transparent: true, opacity: 0.85, shininess: 90 }));
    water.rotation.x = -Math.PI / 2; water.position.set(0, -0.05, -600); world.add(water);
    // runway + markings
    const rw = new THREE.Mesh(new THREE.BoxGeometry(18, 0.06, 300), new THREE.MeshLambertMaterial({ color: 0x3a3d42 }));
    rw.position.set(0, 0.03, -150); world.add(rw);
    // runway markings: one instanced mesh (was ~30 separate meshes = 30 draw calls)
    {
      const marks = []; for (let z = -10; z > -295; z -= 18) marks.push([0, z, 0.5, 8]);
      for (const zz of [-3, -297]) for (let k = -3; k <= 3; k++) marks.push([k * 2.2, zz, 1.2, 5]);
      const im = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 0.07, 1), new THREE.MeshBasicMaterial({ color: 0xf2f2f2 }), marks.length);
      const m4 = new THREE.Matrix4();
      marks.forEach(([x, z, w, l], i) => { m4.makeScale(w, 1, l).setPosition(x, 0.04, z); im.setMatrixAt(i, m4); });
      world.add(im);
    }
    const tw = new THREE.Mesh(new THREE.BoxGeometry(10, 0.05, 120), new THREE.MeshLambertMaterial({ color: 0x4a4d52 }));
    tw.position.set(40, 0.025, -120); world.add(tw);
    // hangars: shared geometry + materials, 3 instanced draw calls (was 9 meshes with 9 materials)
    {
      const parts = [[new THREE.BoxGeometry(24, 10, 20), 0x8d97a3, (o) => o.position.set(0, 5, 0)],
        [new THREE.CylinderGeometry(12, 12, 20, 20, 1, false, 0, Math.PI), 0x6b7783, (o) => { o.rotation.set(Math.PI / 2, 0, Math.PI / 2); o.position.set(0, 10, 0); }],
        [new THREE.BoxGeometry(16, 8, 0.2), 0x2b3340, (o) => o.position.set(0, 4, 10.1)]];
      const holder = new THREE.Object3D(), child = new THREE.Object3D(); holder.add(child);
      for (const [geo, col, place] of parts) {
        const im = new THREE.InstancedMesh(geo, new THREE.MeshLambertMaterial({ color: col }), 3);
        for (let i = 0; i < 3; i++) {
          child.position.set(0, 0, 0); child.rotation.set(0, 0, 0); place(child);
          holder.position.set(70, 0, -60 - i * 34); holder.rotation.set(0, -Math.PI / 2, 0); holder.updateMatrixWorld(true);
          im.setMatrixAt(i, child.matrixWorld);
        }
        world.add(im);
      }
    }
    // seeded RNG for repeatable decoration
    let seed = 12345; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    // forest (instanced)
    const trunkG = new THREE.CylinderGeometry(0.4, 0.5, 4, 6), crownG = new THREE.ConeGeometry(3, 9, 7);
    const NT = Q.trees, trunks = new THREE.InstancedMesh(trunkG, new THREE.MeshLambertMaterial({ color: 0x5b3b22 }), NT);
    const crowns = new THREE.InstancedMesh(crownG, new THREE.MeshLambertMaterial({ color: 0x1f5a2a }), NT);
    const mtx = new THREE.Matrix4(); let n = 0;
    while (n < NT) {
      const x = -2600 + rnd() * 5200, z = -3200 + rnd() * 4600, h = PHYS.height(x, z);
      if (h < 1.5 || h > 160 || Math.hypot(x, (z + 150) * 0.8) < 300) continue;
      if (Math.sin(x * 0.004) * Math.cos(z * 0.005) < -0.1) continue;   // clustered forests
      const s = 0.7 + rnd() * 0.8;
      mtx.makeScale(s, s, s).setPosition(x, h + 2 * s, z); trunks.setMatrixAt(n, mtx);
      mtx.makeScale(s, s, s).setPosition(x, h + 8 * s, z); crowns.setMatrixAt(n, mtx); n++;
    }
    world.add(trunks, crowns);
    // town (instanced buildings, east of the field)
    const NB = 120, bld = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshLambertMaterial({ color: 0xb9c0c8 }), NB);
    for (let i = 0; i < NB; i++) {
      const x = 750 + (i % 12) * 34 + rnd() * 8, z = 50 - Math.floor(i / 12) * 38 + rnd() * 8, h = PHYS.height(x, z);
      const hh = 8 + rnd() * 36, w = 14 + rnd() * 10;
      mtx.makeScale(w, hh, w).setPosition(x, h + hh / 2, z); bld.setMatrixAt(i, mtx);
      bld.setColorAt(i, new THREE.Color().setHSL(0.58, 0.08, 0.55 + rnd() * 0.25));
    }
    world.add(bld);
    // clouds: every puff is one instance of a single sphere mesh (was 40 x 6 = 240 separate transparent draw calls)
    {
      const NC = Q.clouds, PUFFS = 6;
      const cl = new THREE.InstancedMesh(new THREE.SphereGeometry(1, Q.cloudSeg[0], Q.cloudSeg[1]),
        new THREE.MeshLambertMaterial({ color: 0xffffff, transparent: true, opacity: 0.85, depthWrite: false }), NC * PUFFS);
      let j = 0;
      for (let i = 0; i < 40; i++) {
        const cx = -2500 + rnd() * 5000, cz = -3000 + rnd() * 4000, cy = 260 + rnd() * 160;
        for (let k = 0; k < PUFFS; k++) {
          const sc = 25 + rnd() * 30, px = rnd() * 80, py = rnd() * 20, pz = rnd() * 50;
          if (i < NC) { mtx.makeScale(sc, sc, sc).setPosition(cx + px, cy + py, cz + pz); cl.setMatrixAt(j++, mtx); }
        }
      }
      world.add(cl);
    }
  }
  // mission rings and landing zone
  const rings = [];
  (M.rings || []).forEach((r, i) => {
    const mesh = new THREE.Mesh(new THREE.TorusGeometry(r.r, 0.6, 10, 48), new THREE.MeshBasicMaterial({ color: 0x38c6f4, transparent: true, opacity: 0.85 }));
    mesh.position.set(r.x, r.y, r.z); mesh.rotation.y = -(r.psi || 0);
    world.add(mesh); rings.push({ ...r, mesh, passed: false });
  });
  let zoneMesh = null;
  if (M.zone) {
    zoneMesh = new THREE.Mesh(new THREE.RingGeometry(M.zone.r - 1.5, M.zone.r, 48), new THREE.MeshBasicMaterial({ color: 0xffb020, side: THREE.DoubleSide }));
    zoneMesh.rotation.x = -Math.PI / 2; zoneMesh.position.set(M.zone.x, PHYS.height(M.zone.x, M.zone.z) + 0.15, M.zone.z); world.add(zoneMesh);
  }
  // catapult rail
  const START = D.start || { mode: "runway" };
  if (START.mode === "catapult") {
    const L = (D.launch && D.launch.rail_len) || 2.5, th = ((D.launch && D.launch.theta_deg) || 10) * Math.PI / 180;
    const rail = new THREE.Mesh(new THREE.BoxGeometry(0.25, 0.12, L), new THREE.MeshStandardMaterial({ color: 0x9aa4ae, metalness: 0.8, roughness: 0.3 }));
    rail.position.set(START.x || 0, (L / 2) * Math.sin(th) + 0.1, (START.z || -10) - (L / 2) * Math.cos(th)); rail.rotation.x = th; world.add(rail);
    const tank = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.5, 16), new THREE.MeshStandardMaterial({ color: 0x3b82c4, metalness: 0.6 }));
    tank.rotation.z = Math.PI / 2; tank.position.set((START.x || 0) + 0.6, 0.15, (START.z || -10) + 0.3); world.add(tank);
  }

  // ------------------------------------------------------------------ aircraft model (shared with the hangar: same parts, same livery)
  const ac = new THREE.Group(); scene.add(ac);
  const MODEL = AT_buildAircraft(THREE, D.geo || fallbackGeo(P), {});
  const acm = MODEL.group; acm.position.y = -P.gear_h - MODEL.groundY; ac.add(acm);   // wheels (or skid) on the ground
  const comps = MODEL.comps, prop = MODEL.prop;
  const disk = MODEL.disk || new THREE.Mesh(new THREE.CircleGeometry(0.01, 4), new THREE.MeshBasicMaterial({ visible: false }));
  for (const k in comps) comps[k].userData.comp = k;
  const nose = AT_Z_PROP + 0.03;
  // control-volume boxes (X-ray)
  const cvBoxes = [];
  for (const k of ["motor", "esc", "battery"]) {
    const bb = new THREE.Box3().setFromObject(comps[k]); const sz = new THREE.Vector3(); bb.getSize(sz);
    const box = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(0.11, 0.08, sz.z + 0.05)),
      new THREE.LineDashedMaterial({ color: 0xffb020, dashSize: 0.01, gapSize: 0.008 }));
    box.computeLineDistances(); box.position.copy(comps[k].position); box.visible = false; acm.add(box); cvBoxes.push(box);
  }
  // energy-flow particles (local aircraft frame)
  const FLOWS = [];
  function addFlow(color, path, count, size) {
    const g = new THREE.BufferGeometry(); const arr = new Float32Array(count * 3); g.setAttribute("position", new THREE.BufferAttribute(arr, 3));
    const pts = new THREE.Points(g, new THREE.PointsMaterial({ color, size, transparent: true, opacity: 0.95, depthTest: false }));
    pts.renderOrder = 10; acm.add(pts);
    const f = { pts, path: path.map(v => new THREE.Vector3(...v)), count, phase: Array.from({ length: count }, (_, i) => i / count), rate: 0, visible: false };
    FLOWS.push(f); return f;
  }
  const zb = comps.battery.position.z, ze = comps.esc.position.z, zm = comps.motor.position.z;
  const flowElec = addFlow(0xffd84a, [[0.025, 0.03, zb], [0.025, 0.03, ze], [0.02, 0.03, zm]], 26, 0.018);
  const flowShaft = addFlow(0x5dff9b, [[0, 0, zm], [0, 0, nose - 0.01]], 10, 0.02);
  const heatB = addFlow(0xff6a4a, [[0, 0.03, zb], [0, 0.16, zb + 0.02]], 12, 0.02);
  const heatE = addFlow(0xff6a4a, [[0, 0.0, ze], [0.12, 0.05, ze]], 12, 0.02);
  const heatM = addFlow(0xff6a4a, [[0, 0.03, zm], [0, 0.10, zm + 0.12]], 12, 0.02);
  const coolAir = addFlow(0x6ec8ff, [[-0.03, -0.03, nose + 0.08], [-0.03, -0.03, nose + 0.6]], 24, 0.014);
  const slip = addFlow(0x6ec8ff, [[0.0, 0.09, nose - 0.02], [0.0, 0.09, 0.9]], 24, 0.012);

  // ------------------------------------------------------------------ simulation state
  let s, out = {}, ctrl, inputLog, samples, events, stepIdx, acc, paused, ended, ringIdx, warnState, launchStep, startTime;
  // performance diagnostics (shown with I or the FPS button; also read by the automated browser tests)
  // render interpolation: physics runs at a fixed 120 Hz; the picture blends the last two physics states so motion
  // is smooth at any display rate (60, 120 or a 30 fps fallback) without changing the simulated trajectory
  const POSE = ["x", "y", "z", "th", "psi", "phi"], PREV = {}, RP = {};
  function showFps(on) { diag.show = on; $("fps").style.display = on ? "block" : "none"; host.classList.toggle("fps-on", on); }
  function snapPrev() { for (const k of POSE) PREV[k] = s[k]; }
  function blendPose(a) { for (const k of POSE) RP[k] = PREV[k] + (s[k] - PREV[k]) * a; }
  const diag = { show: !!S.show_fps, fps: 0, p95: 0, cpu: 0, steps: 0, dropped: 0, frames: 0, win: [], cpuWin: [], t0: performance.now(), f0: 0, st0: 0, good: 0, bad: 0 };
  const modes = { thermal: false, xray: false, exploded: false, cam: 0 };
  const CAMS = ["Chase", "Cockpit", "External orbit", "Inspection"];
  let timeScale = 1;
  let orbit = { yaw: 0.6, pitch: 0.25, dist: 3.2 };
  let selected = null;
  const thermHist = { t: [], b: [], e: [], m: [] };
  function reset() {
    const st = START;
    Object.assign(ENV, D.env);    // a restart restores the mission environment (e.g. the cooling failure of Mission 5)
    if (st.mode === "air") s = PHYS.newState(P, ENV, st.x || 0, st.z || 300, st.psi || 0, st.y || 120, st.V0 || 16, true);
    else s = PHYS.newState(P, ENV, st.x || 0, st.z || -10, st.psi || 0, null, 0, false);
    if (st.mode === "catapult") { s.th = ((D.launch && D.launch.theta_deg) || 10) * Math.PI / 180; }
    ctrl = { throttle: 0, elevator: 0, aileron: 0, rudder: 0, flaps: false, gear: true, brakes: false, motor: !(st.motor_failed), assist: S.assist !== false };
    if (st.mode === "air") ctrl.throttle = 0;
    inputLog = []; samples = {}; events = []; stepIdx = 0; acc = 0; paused = false; ended = false; ringIdx = 0; warnState = {}; launchStep = -1;
    rings.forEach(r => { r.passed = false; r.mesh.material.color.set(0x38c6f4); });
    thermHist.t = []; thermHist.b = []; thermHist.e = []; thermHist.m = [];
    lastLogged = null; startTime = performance.now(); snapPrev(); blendPose(1);
    $("center").innerHTML = ""; if ($("pause").style.display !== "none") $("pause").style.display = "none";
    if (typeof coachSeen !== "undefined") { coachSeen = new Set(); coachCur = null; coachUntil = 0; groundIdle = 0; lastCoachT = 0; $("coach").style.display = "none"; }
    if (st.mode === "catapult") event("info", "On the catapult rail. Throttle up, then press SPACE to fire the launch valve.");
    else if (st.mode === "air") event("info", st.motor_failed ? "Motor failure at altitude! Glide to the landing zone." : "Airborne start.");
    else event("info", "On the runway. Throttle up (W or lever), pull back gently (DOWN arrow) at ~1.3x stall speed.");
  }
  let lastLogged = null, brakeBtn = false;
  const keys = {};
  const EL_KEYS = S.invert ? { up: "ArrowDown", down: "ArrowUp" } : { up: "ArrowUp", down: "ArrowDown" };
  function q2(v) { return Math.round(v * 100) / 100; }
  function event(type, text) { events.push([s ? +s.t.toFixed(2) : 0, type, text]); }

  // ------------------------------------------------------------------ input
  host.addEventListener("keydown", (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    e.stopPropagation();          // keep Streamlit's global shortcuts (R = rerun, C = clear cache) out of the simulator
    if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", " "].includes(e.key)) e.preventDefault();
    keys[e.key.length === 1 ? e.key.toLowerCase() : e.key] = true;
    const k = e.key.toLowerCase();
    if (k === "t") toggle("thermal"); else if (k === "x") toggle("xray"); else if (k === "c") { modes.cam = (modes.cam + 1) % 4; refreshBtns(); }
    else if (k === "p" || e.key === "Escape") { setPaused(!paused); } else if (k === "r") { if (!REPLAY) reset(); }
    else if (k === "f") { ctrl.flaps = !ctrl.flaps; refreshBtns(); } else if (k === "g" && P.retract) { ctrl.gear = !ctrl.gear; refreshBtns(); }
    else if (k === "e") { if (!START.motor_failed) { ctrl.motor = !ctrl.motor; refreshBtns(); } }
    else if (k === "h") { const h = $("help"); h.style.display = h.style.display === "block" ? "none" : "block"; }
    else if (k === "v") { modes.exploded = !modes.exploded; refreshBtns(); }
    else if (k === "i") { showFps(!diag.show); refreshBtns(); }
    else if (k === " ") fireCatapult();
  }, sig);
  host.addEventListener("keyup", (e) => { e.stopPropagation(); keys[e.key.length === 1 ? e.key.toLowerCase() : e.key] = false; }, sig);
  // keyboard focus: when focus leaves the simulator, release every held key (no stuck controls) and say how to resume
  host.addEventListener("focusout", (e) => {
    if (host.contains(e.relatedTarget)) return;
    for (const k in keys) keys[k] = false;
    $("focus").style.display = (ended || REPLAY) ? "none" : "block";
  }, sig);
  host.addEventListener("focusin", () => { $("focus").style.display = "none"; }, sig);
  // throttle lever
  const lever = $("lever"), lknob = $("lknob");
  let leverDrag = false;
  const setLever = (ev) => { const r = lever.getBoundingClientRect(); const f = 1 - (ev.clientY - r.top - 14) / (r.height - 28); ctrl.throttle = Math.min(1, Math.max(0, f)); };
  lever.addEventListener("pointerdown", (e) => { leverDrag = true; lever.setPointerCapture(e.pointerId); setLever(e); host.focus({ preventScroll: true }); }, sig);
  lever.addEventListener("pointermove", (e) => { if (leverDrag) setLever(e); }, sig);
  lever.addEventListener("pointerup", () => { leverDrag = false; }, sig);
  // joystick
  const stick = $("stick"), sknob = $("sknob");
  let stickDrag = false, stickVal = [0, 0];
  const setStick = (ev) => { const r = stick.getBoundingClientRect(); let dx = (ev.clientX - r.left - r.width / 2) / (r.width / 2 - 17), dy = (ev.clientY - r.top - r.height / 2) / (r.height / 2 - 17);
    const n = Math.hypot(dx, dy); if (n > 1) { dx /= n; dy /= n; } stickVal = [dx, dy]; };
  stick.addEventListener("pointerdown", (e) => { stickDrag = true; stick.setPointerCapture(e.pointerId); setStick(e); host.focus({ preventScroll: true }); }, sig);
  stick.addEventListener("pointermove", (e) => { if (stickDrag) setStick(e); }, sig);
  stick.addEventListener("pointerup", () => { stickDrag = false; stickVal = [0, 0]; }, sig);
  // camera orbit with mouse on canvas + click-to-select
  let drag = null;
  canvas.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, moved: false }; host.focus({ preventScroll: true }); }, sig);
  canvas.addEventListener("pointermove", (e) => { if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true; orbit.yaw -= dx * 0.008; orbit.pitch = Math.min(1.4, Math.max(-0.3, orbit.pitch + dy * 0.006)); drag.x = e.clientX; drag.y = e.clientY; }, sig);
  canvas.addEventListener("pointerup", (e) => { if (drag && !drag.moved) pick(e); drag = null; }, sig);
  canvas.addEventListener("wheel", (e) => { orbit.dist = Math.min(30, Math.max(1.2, orbit.dist * (1 + e.deltaY * 0.001))); e.preventDefault(); }, { passive: false, signal: AC.signal });
  const ray = new THREE.Raycaster();
  function pick(e) {
    const r = canvas.getBoundingClientRect();
    const v = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(v, camera);
    const hit = ray.intersectObjects(Object.values(comps), false)[0];
    selected = hit ? hit.object.userData.comp : null;
    if (selected && !modes.thermal && !modes.xray) toggle("thermal");
    $("info").style.display = selected ? "block" : "none";
  }
  function toggle(k) { modes[k] = !modes[k]; if (k === "thermal" && modes.thermal) modes.xray = false; if (k === "xray" && modes.xray) modes.thermal = false; refreshBtns(); }
  function fireCatapult() {
    if (START.mode !== "catapult" || launchStep >= 0 || REPLAY || !s.on_ground) return;
    const v = (D.launch && D.launch.v) || 0;
    if (v <= 0) { event("warn", "Catapult tank pressure too low: no launch."); return; }
    applyLaunch(s, v);
    launchStep = stepIdx; event("launch", `Catapult fired: released at ${v.toFixed(1)} m/s (from the tank's stored energy).`);
  }
  function applyLaunch(st, v) {
    const th = ((D.launch && D.launch.theta_deg) || 10) * Math.PI / 180, L = (D.launch && D.launch.rail_len) || 2.5;
    st.th = th; st.vx = v * Math.cos(th) * Math.sin(st.psi); st.vz = -v * Math.cos(th) * Math.cos(st.psi); st.vy = v * Math.sin(th);
    st.x += L * Math.cos(th) * Math.sin(st.psi); st.z -= L * Math.cos(th) * Math.cos(st.psi); st.y += L * Math.sin(th) + 0.05; st.on_ground = false;
  }
  // buttons
  const BTN = [["Thermal (T)", () => toggle("thermal"), () => modes.thermal], ["X-Ray (X)", () => toggle("xray"), () => modes.xray],
    ["Exploded (V)", () => { modes.exploded = !modes.exploded; }, () => modes.exploded],
    ["Camera (C)", () => { modes.cam = (modes.cam + 1) % 4; }, () => false], ["Pause (P)", () => setPaused(!paused), () => paused],
    ["Flaps (F)", () => { ctrl.flaps = !ctrl.flaps; }, () => ctrl && ctrl.flaps], ["Brakes (B)", null, () => ctrl && ctrl.brakes],
    ["Motor (E)", () => { if (!START.motor_failed) ctrl.motor = !ctrl.motor; }, () => ctrl && ctrl.motor],
    ["Assist", () => { ctrl.assist = !ctrl.assist; }, () => ctrl && ctrl.assist],
    ["Speed ×0.25", () => { timeScale = 0.25; }, () => timeScale === 0.25], ["×1", () => { timeScale = 1; }, () => timeScale === 1],
    ["×2", () => { timeScale = 2; }, () => timeScale === 2], ["×4", () => { timeScale = 4; }, () => timeScale === 4],
    ["Reset (R)", () => { if (!REPLAY) reset(); }, () => false],
    ["FPS (I)", () => showFps(!diag.show), () => diag.show], ["Help (H)", () => { const h = $("help"); h.style.display = h.style.display === "block" ? "none" : "block"; }, () => false],
    ["End flight → Debrief", () => endFlight("User ended the flight"), () => false]];
  if (P.retract) BTN.splice(6, 0, ["Gear (G)", () => { ctrl.gear = !ctrl.gear; }, () => ctrl && ctrl.gear]);
  // Beginner mode keeps the flying controls and Thermal Vision; the analysis tools stay on their keys (X, V, I) and in Engineering mode
  const BEGIN_HIDE = ["X-Ray (X)", "Exploded (V)", "Speed ×0.25", "×4", "FPS (I)"];
  if (START.mode === "catapult") BTN.unshift(["LAUNCH (Space)", () => fireCatapult(), () => launchStep >= 0]);
  const btnEls = [], hideable = [];
  BTN.forEach(([label, fn, on]) => {
    const b = document.createElement("button"); b.className = "at-btn"; b.textContent = label;
    if (label.startsWith("Brakes")) { b.addEventListener("pointerdown", () => { ctrl.brakes = true; }, sig); b.addEventListener("pointerup", () => { ctrl.brakes = false; }, sig); }
    else b.addEventListener("click", () => { fn && fn(); refreshBtns(); host.focus({ preventScroll: true }); }, sig);
    $("btns").appendChild(b); btnEls.push([b, on]);
    if (BEGIN_HIDE.includes(label)) hideable.push(b);
  });
  function applyMode() { for (const b of hideable) b.style.display = BEGIN ? "none" : ""; }
  applyMode();
  sim.setMode = (m) => { const nb = m === "beginner"; if (nb === BEGIN) return; BEGIN = nb; liveAll = !BEGIN; applyMode(); updatePanels(); };
  function refreshBtns() { btnEls.forEach(([b, on]) => b.classList.toggle("on", !!on())); }
  // pause menu (Esc / P / Pause button).  Replays keep the plain pause used by the scrubber.
  function setPaused(v) {
    if (ended && !REPLAY) return;
    paused = v; refreshBtns(); showPause();
  }
  function showPause() {
    const el = $("pause");
    if (!paused || ended || REPLAY) { if (el.style.display !== "none") el.style.display = "none"; return; }
    const hot = hottest();
    el.innerHTML = `<div class="box"><h3>PAUSED</h3>
      <div class="sum">${fmt(s.t, 0)} s flown · ${fmt(s.dist / 1000, 2)} km · ${fmt(s.E_chem / 3600, 2)} Wh used · battery ${fmt(s.soc * 100, 0)} %<br>
      Closest to its limit: ${hot.name} ${fmt(hot.T, 0)} °C (limit ${hot.lim} °C)</div>
      <button class="pri" data-a="resume">Resume (P / Esc)</button>
      <button data-a="restart">Restart this flight (R)</button>
      <button data-a="help">Controls (H)</button>
      <button data-a="end">End flight → Debrief</button></div>`;
    el.style.display = "flex";
  }
  $("live").addEventListener("click", (e) => {
    if (e.target && e.target.dataset && e.target.dataset.k === "livemore") { liveAll = !liveAll; updatePanels(); host.focus({ preventScroll: true }); }
  }, sig);
  $("pause").addEventListener("click", (e) => {
    const a = e.target && e.target.dataset ? e.target.dataset.a : null; if (!a) return;
    if (a === "resume") setPaused(false);
    else if (a === "restart") { reset(); showPause(); refreshBtns(); }
    else if (a === "help") { const h = $("help"); h.style.display = h.style.display === "block" ? "none" : "block"; }
    else if (a === "end") { paused = false; showPause(); endFlight("User ended the flight"); }
    host.focus({ preventScroll: true });
  }, sig);
  // Thermal Vision inspector views: Explain (plain language, from the live state) · Energy flow · History · Math
  let inspTab = BEGIN ? "explain" : "math", flowOn = true;
  const ITABS = [["explain", "Explain"], ["flow", "Energy flow"], ["hist", "History"], ["math", "Math"]];
  function drawTabs() {
    setHTML($("itabs"), ITABS.map(([k, l]) => `<button data-t="${k}" class="${inspTab === k ? "on" : ""}">${l}</button>`).join("") +
      `<button class="x" data-t="close" title="Close">×</button>`);
    const sp = inspTab === "hist" ? "block" : "none"; if ($("spark").style.display !== sp) $("spark").style.display = sp;
  }
  $("itabs").addEventListener("click", (e) => {
    const t = e.target && e.target.dataset ? e.target.dataset.t : null; if (!t) return;
    if (t === "close") { selected = null; $("info").style.display = "none"; }
    else { inspTab = t; if (t === "flow" && !modes.thermal && !modes.xray) toggle("thermal"); drawTabs(); updatePanels(); }
    host.focus({ preventScroll: true });
  }, sig);
  $("infotext").addEventListener("click", (e) => {
    if (e.target && e.target.dataset && e.target.dataset.flow) { flowOn = !flowOn; updatePanels(); host.focus({ preventScroll: true }); }
  }, sig);
  function compInfo(k) {
    return k === "battery" ? { name: "battery", T: s.Tb, T0: s.Tb0, Q: out.Q_batt, qo: out.qob, hA: out.hb, mc: P.mc_batt, lim: P.T_lim_b, hist: thermHist.b,
        cause: `${fmt(out.I, 1)} A flows through the pack's ${fmt(P.Ns * P.R_cell / P.Np * 1000, 0)} mΩ internal resistance (I²R). Heat grows with the <b>square</b> of the current.` }
      : k === "esc" ? { name: "ESC", T: s.Te, T0: s.Te0, Q: out.Q_esc, qo: out.qoe, hA: out.he, mc: P.mc_esc, lim: P.T_lim_e, hist: thermHist.e,
        cause: `it switches ${fmt(out.P_t, 0)} W for the motor at ${fmt(100 * P.eta_esc, 0)} % efficiency: the other ${fmt(100 - 100 * P.eta_esc, 0)} % becomes heat.` }
        : { name: "motor", T: s.Tm, T0: s.Tm0, Q: out.Q_mot, qo: out.qom, hA: out.hm, mc: P.mc_mot, lim: P.T_lim_m, hist: thermHist.m,
          cause: `${fmt(100 - 100 * P.eta_m, 0)} % of the ${fmt(out.P_shaft / P.eta_m, 0)} W going into it is lost in its windings and bearings.` };
  }
  function explainHTML(k) {
    const d = compInfo(k), TC = d.T - K0, Ta = out.T_amb - K0, net = d.Q - d.qo, Tss = Ta + d.Q / d.hA, tau = d.mc / d.hA;
    const Vs = Math.sqrt(2 * P.mass * PHYS.G0 / (out.rho * P.S * P.CLmax));
    let st, cls;
    if (TC > d.lim) { st = `Over its ${d.lim} °C limit by ${fmt(TC - d.lim, 0)} K`; cls = "red"; }
    else if (net > 0.02 && Tss > d.lim) { st = `Heating up: it will pass its ${d.lim} °C limit in about ${fmt(-tau * Math.log((Tss - d.lim) / (Tss - TC)), 0)} s if nothing changes`; cls = "amber"; }
    else if (net > 0.02) { st = `Warming up: it will level off near ${fmt(Tss, 0)} °C, ${fmt(d.lim - Tss, 0)} K below its limit`; cls = "ok"; }
    else if (net < -0.02) { st = `Cooling down towards ${fmt(Tss, 0)} °C`; cls = "ok"; }
    else { st = `Steady at ${fmt(TC, 0)} °C: heat in ≈ heat out`; cls = TC > d.lim - 10 ? "amber" : "ok"; }
    const lowV = !s.on_ground && out.V < 1.3 * Vs;
    let tip = "";
    if (cls !== "ok") tip = `<p><b>What you can do:</b> throttle back (the heat falls with power)${k === "motor" ? "" : ", fly faster for more cooling air"}, or fit a better cooling duct or a ${k === "battery" ? "higher-voltage pack" : "bigger " + (k === "esc" ? "ESC" : "motor")} in the Hangar.</p>`;
    const rows = ["battery", "esc", "motor"].map((c) => { const q = compInfo(c); return `<tr class="${c === k ? "sel" : ""}"><td>${q.name[0].toUpperCase() + q.name.slice(1)}</td><td>${fmt(q.T - K0, 0)} °C</td><td>limit ${q.lim} °C</td><td>${fmt(q.lim - (q.T - K0), 0)} K margin</td></tr>`; }).join("");
    return `<div class="at-title">${d.name.toUpperCase()} · Thermal Vision</div><div class="at-ex">
      <span class="st ${cls}">${st}</span>
      <p><b>Why it makes heat:</b> ${fmt(d.Q, 1)} W, because ${d.cause}</p>
      <p><b>Why it loses heat:</b> it is ${fmt(TC - Ta, 1)} K hotter than the ${fmt(Ta, 0)} °C air, so convection carries away ${fmt(d.qo, 1)} W
      (hA = ${fmt(d.hA, 2)} W/K${k === "motor" ? ", cooled by the propeller slipstream" : ", cooled by the air through the fuselage"}).${lowV ? " You are flying slowly, so there is little cooling air." : ""}</p>
      ${tip}<table class="at-cmp">${rows}</table></div>`;
  }
  function flowHTML(k) {
    const d = compInfo(k), net = d.Q - d.qo, mx = Math.max(d.Q, d.qo, Math.abs(net), 0.1);
    const bar = (v, c) => `<div class="at-bar" style="width:${Math.max(2, 100 * Math.abs(v) / mx)}%;background:${c}"></div>`;
    return `<div class="at-title">${d.name.toUpperCase()} · energy flow (first law)</div><div class="at-ex">
      Heat generated inside: <b>${fmt(d.Q, 2)} W</b>${bar(d.Q, "#ffd84a")}
      Heat carried away by the air: <b>${fmt(d.qo, 2)} W</b>${bar(d.qo, "#6ec8ff")}
      ${net >= 0 ? "Stored (the part warms up)" : "Released from storage (the part cools)"}: <b>${fmt(Math.abs(net), 2)} W</b>${bar(net, net >= 0 ? "#ff6a4a" : "#5dff9b")}
      <p>Generated − carried away = stored: ${fmt(d.Q, 2)} − ${fmt(d.qo, 2)} = ${fmt(net, 2)} W = m·c·dT/dt.</p>
      <p>On the aircraft: <span style="color:#ffd84a">yellow</span> = electrical power, <span style="color:#5dff9b">green</span> = shaft power,
      <span style="color:#ff6a4a">red</span> = heat leaving, <span style="color:#6ec8ff">blue</span> = cooling air.</p>
      <button class="at-btn ${flowOn ? "on" : ""}" data-flow="1">Energy-flow particles: ${flowOn ? "ON" : "OFF"}</button></div>`;
  }
  function histHTML(k) {
    const d = compInfo(k), a = d.hist, n = a.length;
    if (n < 2) return `<div class="at-title">${d.name.toUpperCase()} · temperature history</div><div class="at-ex">Recording… (one point per 0.5 s)</div>`;
    const span = thermHist.t[n - 1] - thermHist.t[0], rate = span > 0 ? (a[n - 1] - a[0]) / span * 60 : 0;
    return `<div class="at-title">${d.name.toUpperCase()} · temperature history</div><div class="at-ex">
      Over the last ${fmt(span, 0)} s: lowest ${fmt(Math.min(...a), 1)} °C, highest ${fmt(Math.max(...a), 1)} °C, now ${fmt(a[n - 1], 1)} °C
      (${rate >= 0 ? "+" : ""}${fmt(rate, 2)} K/min on average). The dashed line is the ${d.lim} °C limit. The full history is in the Debrief.</div>`;
  }
  function hottest() {   // the component closest to its temperature limit
    const c = [["Battery", s.Tb, P.T_lim_b], ["ESC", s.Te, P.T_lim_e], ["Motor", s.Tm, P.T_lim_m]].map(([n, T, l]) => ({ name: n, T: T - K0, lim: l }));
    return c.reduce((a, b) => (b.lim - b.T < a.lim - a.T ? b : a));
  }
  $("help").innerHTML = `<div class="at-title">Controls</div>
   <b>Throttle</b>: W / S or drag the lever · <b>Pitch</b>: ${S.invert ? "UP arrow = nose up" : "DOWN arrow = nose up (pull), UP = nose down"} ·
   <b>Roll</b>: LEFT / RIGHT · <b>Rudder / nose-wheel steering</b>: A / D · <b>Brakes</b>: hold B · <b>Flaps</b>: F · <b>Gear</b>: G (retractable only) ·
   <b>Motor arm</b>: E · <b>Catapult</b>: SPACE<br><b>Thermal Vision</b>: T · <b>X-Ray</b>: X · <b>Exploded view</b>: V · <b>Camera</b>: C (chase / cockpit / orbit / inspection — drag to orbit, wheel to zoom) ·
   <b>Pause</b>: P · <b>Reset</b>: R · <b>Frame-rate / performance readout</b>: I · Click any internal component to inspect its energy balance.<br>
   Beginner assist auto-levels the wings when the stick is centred. Elevator commands angle of attack; control power falls at low speed (q = ½ρV²).`;

  // ------------------------------------------------------------------ recorder
  const SAMPLE_EVERY = 12; // 10 Hz
  const SKEYS = ["t", "x", "y", "z", "V", "agl", "vs", "psi", "th", "phi", "alpha", "throttle", "I", "V_t", "P_chem", "P_shaft", "T", "D", "L",
    "Tb", "Te", "Tm", "soc", "T_amb", "rho", "Q_batt", "Q_esc", "Q_mot", "qob", "qoe", "qom", "E_chem", "E_thrust", "dist", "cf"];
  function sample() {
    const row = { t: s.t, x: s.x, y: s.y, z: s.z, V: out.V, agl: out.agl, vs: out.vs, psi: s.psi, th: s.th, phi: s.phi, alpha: out.alpha,
      throttle: out.tau, I: out.I, V_t: out.V_t, P_chem: out.P_chem, P_shaft: out.P_shaft, T: out.T, D: out.D, L: out.L, Tb: s.Tb, Te: s.Te, Tm: s.Tm,
      soc: s.soc, T_amb: out.T_amb, rho: out.rho, Q_batt: out.Q_batt, Q_esc: out.Q_esc, Q_mot: out.Q_mot, qob: out.qob, qoe: out.qoe, qom: out.qom,
      E_chem: s.E_chem, E_thrust: s.E_thrust, dist: s.dist, cf: ENV.cooling_factor };
    for (const k of SKEYS) (samples[k] = samples[k] || []).push(+(+row[k]).toPrecision(7));
  }
  function logInputs() {
    const c = [q2(ctrl.throttle), q2(ctrl.elevator), q2(ctrl.aileron), q2(ctrl.rudder), ctrl.flaps ? 1 : 0, ctrl.gear ? 1 : 0, ctrl.brakes ? 1 : 0, ctrl.motor ? 1 : 0, ctrl.assist ? 1 : 0];
    const key = c.join(",");
    if (key !== lastLogged) { inputLog.push([stepIdx, ...c]); lastLogged = key; }
    return c;
  }
  function endFlight(reason) {
    if (ended || REPLAY) return; ended = true;
    event("end", reason);
    const final = {}; for (const k in s) if (typeof s[k] !== "object") final[k] = s[k];
    const log = { sid: D.sid, reason, inputs: inputLog, samples, events, final, launch_step: launchStep, rings_passed: rings.map(r => r.passed),
      steps: stepIdx, dt: PHYS.DT, wall_s: (performance.now() - startTime) / 1000 };
    setStateValue("flight_log", log);
    const ok = reason.startsWith("Mission complete");
    $("center").innerHTML = `<div class="at-msg"><h3>${ok ? "Mission complete" : "Flight ended"}</h3><p>${reason}</p>
      <p>The flight log (${stepIdx} physics steps) was sent to the Python engine for the authoritative replay, scoring and debrief.</p>
      <p style="color:#9fb3c8">Scroll down for the debrief, or press R to fly again.</p></div>`;
  }

  // ------------------------------------------------------------------ physics stepping
  function physicsStep() {
    // keyboard -> control targets (smoothed); joystick overrides when dragged
    const dts = PHYS.DT;
    if (keys["w"]) ctrl.throttle = Math.min(1, ctrl.throttle + 0.5 * dts);
    if (keys["s"]) ctrl.throttle = Math.max(0, ctrl.throttle - 0.5 * dts);
    let eT = 0, aT = 0, rT = 0;
    if (keys[EL_KEYS.down]) eT += 1; if (keys[EL_KEYS.up]) eT -= 1;
    if (keys["ArrowRight"]) aT += 1; if (keys["ArrowLeft"]) aT -= 1;
    if (keys["d"]) rT += 1; if (keys["a"]) rT -= 1;
    if (stickDrag) { eT = -stickVal[1]; aT = stickVal[0]; }
    const ramp = (v, t, r) => v + Math.max(-r * dts, Math.min(r * dts, t - v));
    ctrl.elevator = ramp(ctrl.elevator, eT, 3.0); ctrl.aileron = ramp(ctrl.aileron, aT, 4.0); ctrl.rudder = ramp(ctrl.rudder, rT, 4.0);
    ctrl.brakes = !!keys["b"] || brakeBtn;
    if (ENV.cool_fail && s.t >= ENV.cool_fail.t && ENV.cooling_factor !== ENV.cool_fail.factor) {
      ENV.cooling_factor = ENV.cool_fail.factor; event("fail", `Cooling system degraded to ${Math.round(ENV.cool_fail.factor * 100)} % effectiveness!`);
    }
    const c = logInputs();
    const cc = { throttle: c[0], elevator: c[1], aileron: c[2], rudder: c[3], flaps: !!c[4], gear: !!c[5], brakes: !!c[6], motor: !!c[7], assist: !!c[8] };
    out = PHYS.step(s, cc, P, ENV, PHYS.DT);
    stepIdx++;
    if (stepIdx % SAMPLE_EVERY === 0) sample();
    if (stepIdx % 60 === 0) { thermHist.t.push(s.t); thermHist.b.push(s.Tb - K0); thermHist.e.push(s.Te - K0); thermHist.m.push(s.Tm - K0); if (thermHist.t.length > 240) for (const k in thermHist) thermHist[k].shift(); }
    // rings
    if (ringIdx < rings.length) {
      const r = rings[ringIdx];
      if (Math.hypot(s.x - r.x, s.y - r.y, s.z - r.z) < r.r) { r.passed = true; r.mesh.material.color.set(0x5dff9b); event("ring", `Checkpoint ${ringIdx + 1} passed`); ringIdx++; }
    }
    if (s.crashed) { endFlight("Crash: " + s.crash_reason); return; }
    if (M.time_limit && s.t > M.time_limit) { endFlight("Time limit reached"); return; }
    const ringsDone = ringIdx >= rings.length;
    if (s.landed && s.t > 3) {
      if (M.zone) {
        const inZone = Math.hypot(s.x - M.zone.x, s.z - M.zone.z) <= M.zone.r;
        endFlight((ringsDone && inZone) ? "Mission complete: landed in the target zone" : (inZone ? "Landed in the zone, but checkpoints were missed" : "Landed outside the target zone"));
      } else if (M.require_landing) endFlight(ringsDone ? "Mission complete: safe landing" : "Landed before completing all checkpoints");
      else endFlight("Landed and stopped");
      return;
    }
    if (ringsDone && rings.length && !M.require_landing && !M.zone) { endFlight("Mission complete: all checkpoints passed"); return; }
    if (s.soc <= 0 && s.on_ground && Math.hypot(s.vx, s.vz) < 0.3 && s.t > 5) endFlight("Battery depleted");
  }


  // ------------------------------------------------------------------ instruments (2D canvas)
  const ic = $("inst"), ictx = ic.getContext("2d");
  const IDPR = Math.min(DEV_DPR, 2);   // instrument canvas drawn at device resolution (crisp text on Retina)
  let instW = 0, instH = 0;
  function gauge(cx, cy, R, val, vmin, vmax, label, unit, dec, redFrom) {
    const g = ictx, k = R / 46; g.save(); g.translate(cx, cy);
    g.fillStyle = "#0b1526"; g.strokeStyle = "#2a4560"; g.lineWidth = 2; g.beginPath(); g.arc(0, 0, R, 0, 2 * Math.PI); g.fill(); g.stroke();
    const a0 = Math.PI * 0.75, a1 = Math.PI * 2.25;
    if (redFrom !== undefined) { g.strokeStyle = "rgba(255,70,70,.8)"; g.lineWidth = 4; g.beginPath(); g.arc(0, 0, R - 5, a0 + (a1 - a0) * Math.min(1, Math.max(0, (redFrom - vmin) / (vmax - vmin))), a1); g.stroke(); }
    g.strokeStyle = "#7fa6c4"; g.lineWidth = 1.2; g.beginPath();
    for (let i = 0; i <= 10; i++) { const a = a0 + (a1 - a0) * i / 10; g.moveTo(Math.cos(a) * (R - 8), Math.sin(a) * (R - 8)); g.lineTo(Math.cos(a) * (R - 2), Math.sin(a) * (R - 2)); }
    g.stroke();
    const f = Math.min(1, Math.max(0, (val - vmin) / (vmax - vmin))), a = a0 + (a1 - a0) * f;
    g.strokeStyle = "#38c6f4"; g.lineWidth = 2.5; g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(a) * (R - 10), Math.sin(a) * (R - 10)); g.stroke();
    g.fillStyle = "#9fb3c8"; g.font = `${Math.max(8, Math.round(10 * k))}px sans-serif`; g.textAlign = "center"; g.fillText(label, 0, -R * 0.35);
    g.fillStyle = "#fff"; g.font = `bold ${Math.max(10, Math.round(13 * k))}px sans-serif`; g.fillText(fmt(val, dec), 0, R * 0.45);
    g.fillStyle = "#9fb3c8"; g.font = `${Math.max(8, Math.round(9 * k))}px sans-serif`; g.fillText(unit, 0, R * 0.68);
    g.restore();
  }
  function attitude(cx, cy, R) {
    const g = ictx; g.save(); g.translate(cx, cy); g.beginPath(); g.arc(0, 0, R, 0, 2 * Math.PI); g.clip();
    g.rotate(-s.phi); const off = s.th * R * 1.6;
    g.fillStyle = "#2d6fb0"; g.fillRect(-2 * R, -2 * R + off, 4 * R, 2 * R); g.fillStyle = "#7a5230"; g.fillRect(-2 * R, off, 4 * R, 2 * R);
    g.strokeStyle = "#fff"; g.lineWidth = 1; g.beginPath(); for (let k = -2; k <= 2; k++) if (k) { g.moveTo(-12, off - k * 0.1745 * R * 1.6); g.lineTo(12, off - k * 0.1745 * R * 1.6); } g.stroke();
    g.restore(); g.save(); g.translate(cx, cy);
    g.strokeStyle = "#ffb020"; g.lineWidth = 3; g.beginPath(); g.moveTo(-R * 0.55, 0); g.lineTo(-R * 0.15, 0); g.lineTo(0, 6); g.lineTo(R * 0.15, 0); g.lineTo(R * 0.55, 0); g.stroke();
    g.strokeStyle = "#2a4560"; g.lineWidth = 2; g.beginPath(); g.arc(0, 0, R, 0, 2 * Math.PI); g.stroke();
    g.fillStyle = "#9fb3c8"; g.font = "10px sans-serif"; g.textAlign = "center"; g.fillText("ATTITUDE", 0, R + 12); g.restore();
  }
  // gauges in display order with a priority (1 = always shown); narrow windows drop the lowest priorities instead of clipping
  // [priority, draw, shown in Beginner mode, shown in Engineering mode]
  const GAUGES_ALL = [
    [1, (x, y, R) => gauge(x, y, R, out.V, 0, 40, "AIRSPEED", "m/s", 1), 1, 1],
    [1, (x, y, R) => attitude(x, y, R), 1, 1],
    [1, (x, y, R) => gauge(x, y, R, out.agl, 0, 300, "HEIGHT", "m above ground", 0), 1, 0],
    [1, (x, y, R) => gauge(x, y, R, s.y, 0, 400, "ALTITUDE", "m (MSL+field)", 0), 0, 1],
    [3, (x, y, R) => gauge(x, y, R, out.vs, -10, 10, "VERT SPEED", "m/s", 1), 0, 1],
    [4, (x, y, R) => gauge(x, y, R, ((s.psi * 180 / Math.PI) % 360 + 360) % 360, 0, 360, "HEADING", "deg", 0), 0, 1],
    [1, (x, y, R) => gauge(x, y, R, out.tau * 100, 0, 100, "THROTTLE", "%", 0), 1, 1],
    [3, (x, y, R) => gauge(x, y, R, out.I, 0, P.I_esc_max * 1.25, "CURRENT", "A", 1, P.I_esc_max), 0, 1],
    [1, (x, y, R) => gauge(x, y, R, s.soc * 100, 0, 100, "BATTERY", "% charge", 0), 1, 1],
    [1, (x, y, R) => { const h = hottest(); gauge(x, y, R, h.T, 0, h.lim + 20, "NEAR LIMIT", h.name + " °C", 0, h.lim); }, 1, 0],
    [2, (x, y, R) => gauge(x, y, R, s.Tb - K0, 0, 90, "BATT TEMP", "°C", 1, P.T_lim_b), 0, 1],
    [2, (x, y, R) => gauge(x, y, R, s.Tm - K0, 0, 150, "MOTOR TEMP", "°C", 1, P.T_lim_m), 0, 1],
    [2, (x, y, R) => gauge(x, y, R, s.Te - K0, 0, 130, "ESC TEMP", "°C", 1, P.T_lim_e), 0, 1],
  ];
  let GAUGES = null, gaugeMode = null;
  function drawInstruments() {
    const w = instW, h = instH; if (!w || !h) return;
    ictx.setTransform(IDPR, 0, 0, IDPR, 0, 0); ictx.clearRect(0, 0, w, h);
    if (gaugeMode !== BEGIN) { GAUGES = GAUGES_ALL.filter(g => (BEGIN ? g[2] : g[3])); gaugeMode = BEGIN; }
    const STATUS_W = 112, MIN_DX = 66;
    let fit = Math.min(GAUGES.length, Math.floor((w - STATUS_W - 16) / MIN_DX));
    let maxPri = 4; while (maxPri > 1 && GAUGES.filter(g => g[0] <= maxPri).length > fit) maxPri--;
    const shown = GAUGES.filter(g => g[0] <= maxPri);
    const dx = Math.min(104, (w - STATUS_W - 16) / shown.length), R = Math.max(26, Math.min(46, dx * 0.44));
    const y = h - R - 16; let x = 14 + R;
    for (const g of shown) { g[1](x, y, R); x += dx; }
    const Vs = Math.sqrt(2 * P.mass * PHYS.G0 / (out.rho * P.S * P.CLmax));
    const sx = x - R + 8;
    ictx.fillStyle = out.stalled ? "#ff5050" : (out.V < 1.2 * Vs && !s.on_ground ? "#ffb020" : "#5dff9b");
    ictx.font = "bold 11px sans-serif"; ictx.textAlign = "left";
    ictx.fillText(out.stalled ? "STALL" : (out.V < 1.2 * Vs && !s.on_ground ? "LOW SPEED" : "SPEED OK"), sx, y - 30);
    ictx.fillStyle = "#9fb3c8"; ictx.font = "10px sans-serif";
    ictx.fillText(`Stall ${fmt(Vs)} m/s`, sx, y - 14); ictx.fillText(`Flaps ${ctrl.flaps ? "DOWN" : "UP"}`, sx, y + 2);
    ictx.fillText(`Gear ${(!P.retract || ctrl.gear) ? "DOWN" : "UP"}`, sx, y + 18); ictx.fillText(`Motor ${ctrl.motor ? "ARMED" : "OFF"}`, sx, y + 34);
  }

  // ------------------------------------------------------------------ HUD text, warnings, Thermal Vision legend & inspector
  function scaleRange() {
    if (S.thermal_scale === "auto") { const T = [s.Tb, s.Te, s.Tm, out.T_amb].map(t => t - K0); return [Math.floor(Math.min(...T) - 2), Math.ceil(Math.max(...T) + 5)]; }
    return [S.t_min !== undefined ? S.t_min : 0, S.t_max !== undefined ? S.t_max : 120];
  }
  // ------------------------------------------------------------------ flight coach: contextual hints, each shown at most once per flight
  const COACH_ON = S.hints !== false;
  let coachSeen = new Set(), coachCur = null, coachUntil = 0, groundIdle = 0, lastCoachT = 0, coachAt = 0, coachCond = null;
  function bearingTo(x, z) {   // signed heading error to a point [rad], + = target is to the right
    const want = Math.atan2(x - s.x, -(z - s.z)); let e = want - s.psi;
    while (e > Math.PI) e -= 2 * Math.PI; while (e < -Math.PI) e += 2 * Math.PI; return e;
  }
  const COACH = [
    ["throttle", () => s.on_ground && START.mode === "runway" && groundIdle > 3, "Push the throttle up: hold <b>W</b> or drag the lever on the right. The motor turns battery power into thrust."],
    ["rotate", () => s.on_ground && !s.crashed && out.V > 1.25 * vsNow() && ctrl.elevator > -0.05, "Fast enough to fly (1.25 × stall speed). Pull back gently: hold the <b>DOWN arrow</b> to lift the nose."],
    ["airborne", () => !s.on_ground && out.agl > 8 && ctrl.throttle > 0.85, "You're flying! Climbing at full throttle heats the ESC and motor. Ease back to about <b>60 %</b> once you are high enough (S key)."],
    ["ring", () => !s.on_ground && out.agl > 10 && ringIdx < rings.length && Math.abs(bearingTo(rings[ringIdx].x, rings[ringIdx].z)) > 0.6,
      () => `The next checkpoint ring is to your <b>${bearingTo(rings[ringIdx].x, rings[ringIdx].z) > 0 ? "right" : "left"}</b>. Bank with the <b>${bearingTo(rings[ringIdx].x, rings[ringIdx].z) > 0 ? "RIGHT" : "LEFT"} arrow</b>, then centre the stick to roll out.`],
    ["slow", () => !s.on_ground && out.agl > 5 && out.V < 1.12 * vsNow() && !out.stalled, "Getting slow, close to the stall. <b>Lower the nose</b> (UP arrow) or add throttle: the wing needs speed to make lift."],
    ["stall", () => !s.on_ground && out.stalled, "<b>Stall!</b> The wing has passed its critical angle. Push the nose down (UP arrow) to regain speed, then level off."],
    ["thermal", () => [["Tb", P.T_lim_b], ["Te", P.T_lim_e], ["Tm", P.T_lim_m]].some(([k, l]) => s[k] - K0 > l - 15), "A part is within 15 °C of its limit. Press <b>T</b> for Thermal Vision and click the hot part to see why. Less throttle = less heat."],
    ["coolfail", () => ENV.cooling_factor < 0.5 && ENV.cool_fail, "The cooling duct is blocked: convection has collapsed. Heat now mostly <b>stays</b> in the parts. Fly gently and keep the power low."],
    ["land", () => M.zone && !s.on_ground && ringIdx >= rings.length && rings.length > 0, "All checkpoints done! Line up with the runway, <b>reduce throttle</b> to descend, and touch down gently inside the amber zone."],
    ["glide", () => START.motor_failed && !s.on_ground && s.t > 2, "No motor: you are trading height for distance. Keep the speed near <b>best glide</b> (about 1.4 × stall) and turn towards the amber zone."],
    ["battery", () => s.soc < 0.25 && !START.motor_failed && !s.on_ground, "Battery below 25 %. Head back and land while there is energy for the approach."],
  ];
  function vsNow() { return Math.sqrt(2 * P.mass * PHYS.G0 / (out.rho * P.S * P.CLmax)); }
  function updateCoach() {
    if (!COACH_ON || REPLAY || ended || paused) { if (coachCur && $("coach").style.display !== "none") $("coach").style.display = "none"; return; }
    const now = s.t, dt = now - lastCoachT; lastCoachT = now;
    groundIdle = (s.on_ground && ctrl.throttle < 0.05) ? groundIdle + Math.max(0, dt) : 0;
    // a hint stays at least 3 s, and up to 8 s while its situation lasts; then the next relevant one may replace it
    if (coachCur && (now < coachAt + 3 || (now < coachUntil && coachCond()))) return;
    for (const [id, cond, text] of COACH) {
      if (coachSeen.has(id) || !cond()) continue;
      coachSeen.add(id); coachCur = id; coachUntil = now + 8; coachAt = now; coachCond = cond;
      event("coach", (typeof text === "function" ? text() : text).replace(/<[^>]+>/g, ""));
      setHTML($("coach"), `<div class="k">FLIGHT COACH</div>${typeof text === "function" ? text() : text}<span class="x" data-x="1">×</span>`);
      $("coach").style.display = "block";
      return;
    }
    if (coachCur && (now >= coachUntil || !coachCond())) { coachCur = null; $("coach").style.display = "none"; }
  }
  $("coach").addEventListener("click", (e) => { if (e.target && e.target.dataset && e.target.dataset.x) { coachUntil = 0; $("coach").style.display = "none"; host.focus({ preventScroll: true }); } }, sig);
  function updatePanels() {
    updateCoach();
    const Vs = Math.sqrt(2 * P.mass * PHYS.G0 / (out.rho * P.S * P.CLmax));
    const etaTot = out.P_chem > 1 ? out.T * out.Vax / out.P_chem : 0;
    const rows = [["Airspeed V", fmt(out.V) + " m/s"], ["Stall speed (current ρ)", fmt(Vs) + " m/s"], ["Altitude AGL", fmt(out.agl) + " m"],
      ["Ambient T / P", fmt(out.T_amb - K0) + " °C / " + fmt(out.P_amb / 1000, 1) + " kPa"], ["Air density ρ", fmt(out.rho, 3) + " kg/m³"],
      ["Thrust T / Drag D", fmt(out.T) + " / " + fmt(out.D) + " N"], ["Battery: V_t × I", fmt(out.V_t) + " V × " + fmt(out.I) + " A"],
      ["Chemical power P_chem", fmt(out.P_chem, 0) + " W"], ["Shaft power", fmt(out.P_shaft, 0) + " W"],
      ["Heat generated (b/e/m)", fmt(out.Q_batt) + " / " + fmt(out.Q_esc) + " / " + fmt(out.Q_mot) + " W"],
      ["Overall η = TV/P_chem", fmt(100 * etaTot, 0) + " %"], ["Energy used", fmt(s.E_chem / 3600, 2) + " Wh"],
      ["Est. RPM (C_P = 0.04)", out.P_shaft > 1 ? fmt(60 * Math.cbrt(out.P_shaft / (0.04 * out.rho * Math.pow(P.D_prop, 5))), 0) : "0"],
      ["Sim time", fmt(s.t, 1) + " s ×" + timeScale + (paused ? " PAUSED" : "")]];
    let showRows = rows;
    setHTML($("livetitle"), liveAll ? "Live engineering data" : "Flight data");
    if (!liveAll) {
      const hot = hottest();
      showRows = [["Speed", fmt(out.V) + " m/s"], ["Slowest safe speed (stall)", fmt(Vs) + " m/s"], ["Height above ground", fmt(out.agl, 0) + " m"],
        ["Battery left", fmt(s.soc * 100, 0) + " %"], ["Power from battery", fmt(out.P_chem, 0) + " W"],
        ["Closest to its limit", `${hot.name} ${fmt(hot.T, 0)} °C / ${hot.lim} °C`], ["Energy used", fmt(s.E_chem / 3600, 2) + " Wh"],
        ["Sim time", fmt(s.t, 1) + " s" + (paused ? " PAUSED" : "")]];
    }
    setHTML($("live"), showRows.map(r => `<div class="at-row"><span>${r[0]}</span><span>${r[1]}</span></div>`).join("") +
      (BEGIN ? `<span class="at-live-more" data-k="livemore">${liveAll ? "Show less" : "Show all engineering data"}</span>` : ""));
    const nextR = ringIdx < rings.length ? rings[ringIdx] : null;
    let mb = (M.brief_short ? `<div style="color:#cfe0ee;margin-bottom:4px">${M.brief_short}</div>` : "");
    if (rings.length) mb += `<div class="at-row"><span>Checkpoints</span><span>${ringIdx} / ${rings.length}</span></div>`;
    if (nextR) mb += `<div class="at-row"><span>Next checkpoint</span><span>${fmt(Math.hypot(s.x - nextR.x, s.z - nextR.z), 0)} m, alt ${fmt(nextR.y, 0)} m</span></div>`;
    if (M.zone) mb += `<div class="at-row"><span>Landing zone</span><span>${fmt(Math.hypot(s.x - M.zone.x, s.z - M.zone.z), 0)} m away</span></div>`;
    if (M.time_limit) mb += `<div class="at-row"><span>Time left</span><span>${fmt(M.time_limit - s.t, 0)} s</span></div>`;
    mb += `<div class="at-row"><span>Camera</span><span>${CAMS[modes.cam]}</span></div>`;
    if (START.mode === "catapult" && launchStep < 0) mb += `<div style="color:#ffb020">Catapult armed: ${fmt((D.launch || {}).v)} m/s available — press SPACE</div>`;
    setHTML($("mtitle"), M.title || "Free Flight"); setHTML($("mbody"), mb);
    // warnings
    const W = [];
    const lim = [["Battery", s.Tb, P.T_lim_b, "I²R heating rises with the square of current; reduce throttle or use a higher-voltage pack / cooling scoop."],
      ["ESC", s.Te, P.T_lim_e, "ESC loss is (1-η)·P; reduce throttle or improve cooling airflow (fly faster, add a duct)."],
      ["Motor", s.Tm, P.T_lim_m, "Motor loss is (1-η_m)·P_in; reduce throttle — slipstream cooling falls at low speed."]];
    let level = "";
    for (const [nm, T, Tl, why] of lim) {
      const TC = T - K0;
      if (TC > Tl) { W.push(`${nm} OVER LIMIT ${fmt(TC)} °C > ${Tl} °C — ${why}`); level = "red"; if (!warnState[nm + "r"]) { warnState[nm + "r"] = 1; event("limit", `${nm} exceeded ${Tl} °C`); } }
      else if (TC > Tl - 10) { W.push(`${nm} approaching limit: ${fmt(TC)} °C (limit ${Tl} °C). ${why}`); level = level || "amber"; if (!warnState[nm + "a"]) { warnState[nm + "a"] = 1; event("caution", `${nm} within 10 °C of its limit`); } }
    }
    if (s.esc_cut) { W.unshift("ESC THERMAL PROTECTION: power limited to 50 %"); level = "red"; }
    if (out.stalled && !s.on_ground) { W.unshift("STALL — angle of attack beyond the critical value: lower the nose"); level = "red"; }
    if (out.limited) W.push("Battery power-limited (maximum power transfer V_oc²/4R reached)");
    if (out.I > P.I_esc_max) { W.push(`ESC over-current: ${fmt(out.I)} A > ${P.I_esc_max} A rating`); level = level || "amber"; }
    if (s.soc < 0.15 && !START.motor_failed) { W.push(`Battery low: ${fmt(s.soc * 100, 0)} %`); level = level || "amber"; }
    const wEl = $("warn"), wCls = "at-warn " + level; if (wEl.className !== wCls) wEl.className = wCls; setHTML(wEl, W.slice(0, 2).join("<br>"));
    // legend
    const lgd = modes.thermal ? "block" : "none"; if ($("legend").style.display !== lgd) $("legend").style.display = lgd;
    if (modes.thermal) {
      const [a, b] = scaleRange();
      if (!$("lbar").style.background) $("lbar").style.background = `linear-gradient(90deg,${[0, .18, .36, .54, .72, .88, 1].map(f => `rgb(${colormap(f).join(",")}) ${f * 100}%`).join(",")})`;
      setHTML($("lticks"), [0, .25, .5, .75, 1].map(f => `<span>${fmt(a + f * (b - a), 0)} °C</span>`).join(""));
    }
    // inspector
    if (selected) {
      const k = selected;
      drawTabs();
      if (inspTab !== "math") {
        setHTML($("infotext"), inspTab === "explain" ? explainHTML(k) : inspTab === "flow" ? flowHTML(k) : histHTML(k));
      }
      const d = k === "battery" ? { T: s.Tb, T0: s.Tb0, Q: out.Q_batt, qo: out.qob, hA: out.hb, mc: P.mc_batt, lim: P.T_lim_b, why: "Q_gen = I² R_pack", sub: `I = ${fmt(out.I)} A, R_pack = ${fmt(P.Ns * P.R_cell / P.Np * 1000, 1)} mΩ` }
        : k === "esc" ? { T: s.Te, T0: s.Te0, Q: out.Q_esc, qo: out.qoe, hA: out.he, mc: P.mc_esc, lim: P.T_lim_e, why: "Q_gen = (1 − η_esc) P_t", sub: `η_esc = ${P.eta_esc}, P_t = ${fmt(out.P_t, 0)} W` }
          : { T: s.Tm, T0: s.Tm0, Q: out.Q_mot, qo: out.qom, hA: out.hm, mc: P.mc_mot, lim: P.T_lim_m, why: "Q_gen = (1 − η_m) P_in", sub: `η_m = ${P.eta_m}, P_in = ${fmt(out.P_shaft / P.eta_m, 0)} W` };
      const dTdt = (d.Q - d.qo) / d.mc;
      const name = { battery: "Battery pack", esc: "ESC", motor: "Motor" }[k];
      if (inspTab === "math") setHTML($("infotext"), `<div class="at-title">${name} — lumped energy balance</div>
        <div class="at-row"><span>Current T / initial T₀</span><span>${fmt(d.T - K0)} / ${fmt(d.T0 - K0)} °C</span></div>
        <div class="at-row"><span>ΔT</span><span>${fmt(d.T - d.T0)} K</span></div>
        <div class="at-row"><span>Heat generated Q_gen</span><span>${fmt(d.Q, 2)} W</span></div>
        <div class="at-row"><span>Heat rejected hA(T − T∞)</span><span>${fmt(d.qo, 2)} W</span></div>
        <div class="at-row"><span>Stored thermal energy mc(T − T₀)</span><span>${fmt(d.mc * (d.T - d.T0) / 1000, 2)} kJ</span></div>
        <div class="at-row"><span>Operating limit</span><span>${d.lim} °C</span></div>
        <div style="margin-top:6px;color:#9fb3c8">Governing balance (control mass): <b style="color:#fff">m c dT/dt = Q_gen − hA (T − T∞)</b><br>
        ${d.why}: ${d.sub}<br>
        ${fmt(d.mc, 0)} J/K · dT/dt = ${fmt(d.Q, 2)} − ${fmt(d.hA, 3)} × (${fmt(d.T - K0)} − ${fmt(out.T_amb - K0)}) = <b style="color:#ffd84a">${fmt(d.Q - d.qo, 2)} W</b><br>
        ⇒ dT/dt = <b style="color:#38c6f4">${fmt(dTdt * 60, 2)} K/min</b>; steady value T_ss = T∞ + Q_gen/hA = ${fmt(out.T_amb - K0 + d.Q / d.hA)} °C, τ = mc/hA = ${fmt(d.mc / d.hA, 0)} s<br>
        ${dTdt > 0.0005 ? "Temperature is RISING because heat is generated faster than convection removes it." : (dTdt < -0.0005 ? "Temperature is FALLING: convection removes more heat than is generated." : "Near steady state: generation ≈ rejection.")}</div>`);
      const sc = $("spark"), g = sc.getContext("2d"), scw = Math.max(1, sc.clientWidth);
      if (inspTab === "hist") {
      if (sc.width !== scw) { sc.width = scw; sc.height = 70; } else g.clearRect(0, 0, sc.width, sc.height);
      const arr = k === "battery" ? thermHist.b : k === "esc" ? thermHist.e : thermHist.m;
      if (arr.length > 1) {
        const lo = Math.min(...arr, d.lim) - 2, hi = Math.max(...arr, d.lim) + 2, X = (i) => i / (arr.length - 1) * sc.width, Y = (v) => sc.height - (v - lo) / (hi - lo) * sc.height;
        g.strokeStyle = "rgba(255,70,70,.7)"; g.setLineDash([4, 3]); g.beginPath(); g.moveTo(0, Y(d.lim)); g.lineTo(sc.width, Y(d.lim)); g.stroke(); g.setLineDash([]);
        g.strokeStyle = "#38c6f4"; g.lineWidth = 2; g.beginPath(); arr.forEach((v, i) => i ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v))); g.stroke();
        g.fillStyle = "#9fb3c8"; g.font = "10px sans-serif"; g.fillText(`Temperature history (last ${fmt(thermHist.t[thermHist.t.length - 1] - thermHist.t[0], 0)} s) — dashed = limit`, 4, 11);
      }
      }
    }
  }
  // floating temperature tags (thermal mode)
  const tags = {};
  for (const k of ["battery", "esc", "motor"]) { const el = document.createElement("div"); el.className = "at-tag"; host.appendChild(el); tags[k] = el; }

  // ------------------------------------------------------------------ visuals per frame
  const tmpV = new THREE.Vector3(), _fwd = new THREE.Vector3(), _tgt = new THREE.Vector3(), _flat = new THREE.Vector3(),
    _want = new THREE.Vector3(), _up = new THREE.Vector3(), _look = new THREE.Vector3();
  // write a style property only when its value changed (per-element cache)
  const setStyle = (el, prop, v) => { const c = el.__sc || (el.__sc = {}); if (c[prop] !== v) { c[prop] = v; el.style[prop] = v; } };
  let lastGhost = null, hostW = 1, hostH = 1;
  function updateVisuals(dtFrame) {
    ac.position.set(RP.x, RP.y, RP.z); ac.rotation.set(RP.th, -RP.psi, -RP.phi, "YXZ");
    prop.rotation.z += Math.min(out.P_shaft / P.P_shaft_max, 1) * dtFrame * 120;
    disk.material.opacity = 0.05 + 0.25 * Math.min(out.P_shaft / P.P_shaft_max, 1);
    MODEL.setGear(!P.retract || ctrl.gear);
    const ghost = modes.thermal || modes.xray;
    if (ghost !== lastGhost) { lastGhost = ghost; MODEL.setGhost(ghost, 0.13); }   // see-through skin only in Thermal / X-Ray
    cvBoxes.forEach(b => b.visible = modes.xray);
    // exploded view
    const ex = modes.exploded && ghost ? 1 : 0;
    comps.motor.position.y = ex * 0.12; comps.esc.position.y = -0.01 + ex * 0.25; comps.battery.position.y = -0.005 + ex * 0.4;
    cvBoxes.forEach((b, i) => b.position.y = [comps.motor, comps.esc, comps.battery][i].position.y);
    const [a, b] = scaleRange();
    const TT = { battery: s.Tb, esc: s.Te, motor: s.Tm }, LIM = { battery: P.T_lim_b, esc: P.T_lim_e, motor: P.T_lim_m };
    for (const k in comps) {
      const m = comps[k].material;
      if (modes.thermal) {
        const c = colormap(((TT[k] - K0) - a) / (b - a)); m.color.setRGB(c[0] / 255, c[1] / 255, c[2] / 255); m.emissive.setRGB(c[0] / 400, c[1] / 400, c[2] / 400);
      } else { m.color.set(k === "motor" ? 0x9aa3ad : k === "esc" ? 0x335577 : 0x334455); m.emissive.set(selected === k ? 0x113355 : 0x000000); }
      comps[k].scale.setScalar(ghost ? 1.6 : 1);
      const tg = tags[k];
      if (ghost) {
        comps[k].getWorldPosition(tmpV); tmpV.project(camera);
        if (tmpV.z < 1) {
          setStyle(tg, "display", "block");
          tg.style.transform = `translate(${((tmpV.x + 1) / 2 * hostW).toFixed(1)}px,${((1 - tmpV.y) / 2 * hostH).toFixed(1)}px) translate(-50%,-120%)`;
          const TC = TT[k] - K0, over = TC > LIM[k], near = TC > LIM[k] - 10;
          setStyle(tg, "borderColor", over ? "#ff3b3b" : near ? "#ffb020" : "#38c6f4");
          setHTML(tg, `${{ battery: "Battery", esc: "ESC", motor: "Motor" }[k]} <b>${fmt(TC)} °C</b>`);
        } else setStyle(tg, "display", "none");
      } else setStyle(tg, "display", "none");
    }
    // energy-flow particles: speeds proportional to the modelled power / heat flow
    const vis = ghost && flowOn;
    const setFlow = (f, rate) => { f.pts.visible = vis && rate > 0.002; f.rate = rate; };
    setFlow(flowElec, Math.min(out.P_t / P.P_shaft_max, 1.5)); setFlow(flowShaft, Math.min(out.P_shaft / P.P_shaft_max, 1.5));
    setFlow(heatB, Math.min(Math.max(out.qob, 0) / 10, 1.5)); setFlow(heatE, Math.min(Math.max(out.qoe, 0) / 10, 1.5)); setFlow(heatM, Math.min(Math.max(out.qom, 0) / 20, 1.5));
    setFlow(coolAir, Math.min(P.cool_frac * out.V * (ENV.cooling_factor || 1) / 10, 1.5)); setFlow(slip, Math.min((out.Vax + 2 * out.v_i) / 30, 1.5));
    for (const f of FLOWS) {
      if (!f.pts.visible) continue;
      const arr = f.pts.geometry.attributes.position.array, segs = f.path.length - 1;
      for (let i = 0; i < f.count; i++) {
        f.phase[i] = (f.phase[i] + dtFrame * (0.25 + 1.2 * f.rate)) % 1;
        const u = f.phase[i] * segs, j = Math.min(Math.floor(u), segs - 1), t = u - j;
        const p0 = f.path[j], p1 = f.path[j + 1];
        arr[i * 3] = p0.x + (p1.x - p0.x) * t + (f === heatB || f === heatM ? Math.sin(i * 7.1) * 0.03 * t : 0);
        arr[i * 3 + 1] = p0.y + (p1.y - p0.y) * t; arr[i * 3 + 2] = p0.z + (p1.z - p0.z) * t + (f === heatE ? Math.cos(i * 3.3) * 0.03 * t : 0);
      }
      f.pts.geometry.attributes.position.needsUpdate = true;
    }
    // camera
    const DBGV = S.dbg || "";
    if (DBGV.includes("nocam")) return;
    const fwd = _fwd.set(Math.sin(RP.psi) * Math.cos(RP.th), Math.sin(RP.th), -Math.cos(RP.psi) * Math.cos(RP.th));
    const target = _tgt.set(RP.x, RP.y, RP.z);
    if (modes.cam === 0) {
      _flat.set(Math.sin(RP.psi), 0, -Math.cos(RP.psi));
      _want.copy(target).addScaledVector(_flat, -orbit.dist - 0.5); _want.y += 0.9 + orbit.dist * 0.12;
      camera.position.lerp(_want, 1 - Math.pow(0.0015, dtFrame)); camera.lookAt(_look.copy(target).addScaledVector(fwd, 2));
    } else if (modes.cam === 1) {
      const up = _up.set(0, 1, 0).applyEuler(ac.rotation);
      camera.position.copy(target).addScaledVector(fwd, 0.05).addScaledVector(up, 0.12); camera.up.copy(up);
      camera.lookAt(_look.copy(target).addScaledVector(fwd, 10).addScaledVector(up, 0.12));
    } else {
      const d = modes.cam === 3 ? Math.min(orbit.dist, 2.2) : orbit.dist * 3;
      camera.position.set(RP.x + d * Math.cos(orbit.pitch) * Math.sin(orbit.yaw), RP.y + d * Math.sin(orbit.pitch), RP.z + d * Math.cos(orbit.pitch) * Math.cos(orbit.yaw));
      camera.up.set(0, 1, 0); camera.lookAt(target);
    }
    if (modes.cam !== 1) camera.up.set(0, 1, 0);
    // next ring highlight
    rings.forEach((r, i) => { if (!r.passed) r.mesh.material.color.set(i === ringIdx ? 0xffb020 : 0x38c6f4); r.mesh.rotation.z += dtFrame * 0.3; });
    if (!DBGV.includes("noknob")) setStyle(lknob, "top", Math.round(14 + (1 - ctrl.throttle) * (210 - 28) - 11) + "px");
    setStyle(sknob, "left", Math.round(43 + ctrl.aileron * 40) + "px"); setStyle(sknob, "top", Math.round(43 - ctrl.elevator * 40) + "px");
    scene.fog.far = modes.thermal ? Math.min(1800, Q.fog) : Q.fog;
    scene.background = modes.thermal ? THERMAL_BG : SKY;
  }

  // ------------------------------------------------------------------ replay mode (from Python samples)
  let rpT = 0;
  if (REPLAY) {
    $("scrub").style.display = "block"; $("lever").style.display = "none"; $("stick").style.display = "none";
    $("scrubin").addEventListener("input", (e) => { rpT = +e.target.value / 1000 * REPLAY.t[REPLAY.t.length - 1]; paused = true; refreshBtns(); }, sig);
  }
  function replayState(t) {
    const T = REPLAY.t; let i = 0; while (i < T.length - 2 && T[i + 1] < t) i++;
    const f = Math.min(1, Math.max(0, (t - T[i]) / Math.max(T[i + 1] - T[i], 1e-9)));
    const L = (k) => REPLAY[k] ? REPLAY[k][i] + (REPLAY[k][i + 1] - REPLAY[k][i]) * f : 0;
    for (const k of ["x", "y", "z", "psi", "th", "phi", "Tb", "Te", "Tm", "soc"]) s[k] = L(k);
    s.t = t; s.E_chem = L("E_chem");
    out = { V: L("V"), alpha: L("alpha"), T: L("T"), D: L("D"), I: L("I"), V_t: L("V_t"), P_chem: L("P_chem"), P_shaft: L("P_shaft"), P_t: L("P_chem") - L("Q_batt"),
      Q_batt: L("Q_batt"), Q_esc: L("Q_esc"), Q_mot: L("Q_mot"), qob: L("qob"), qoe: L("qoe"), qom: L("qom"), tau: L("throttle"), T_amb: L("T_amb"), rho: L("rho"),
      P_amb: PHYS.isa(ENV.elev || 0, ENV.dT || 0)[1], vs: L("vs"), agl: L("agl"), Vax: L("V"), v_i: 0, hb: P.hA0_b, he: P.hA0_e, hm: P.hA0_m, stalled: false };
    ctrl.throttle = out.tau;
  }

  // ------------------------------------------------------------------ main loop
  reset();
  if (REPLAY) { replayState(0); }
  else out = PHYS.step(JSON.parse(JSON.stringify(s)), { throttle: 0 }, P, ENV, 0);
  let last = performance.now(), raf = 0, frames = 0, disposed = false, detached = 0, onScreen = true, sizeDirty = true;
  let panelT = 0, instT = 0;
  const loopId = {}; LOOPS.add(loopId); loopCount();
  const ro = new ResizeObserver(() => { sizeDirty = true; }); ro.observe(host);
  const io = new IntersectionObserver((e) => { onScreen = e[e.length - 1].isIntersecting; }, { threshold: 0.01 }); io.observe(host);
  function applySize() {
    sizeDirty = false;
    hostW = host.clientWidth || 1; hostH = host.clientHeight || 1;
    renderer.setSize(hostW, hostH, false); camera.aspect = hostW / hostH; camera.updateProjectionMatrix();
    instW = ic.clientWidth; instH = ic.clientHeight;
    ic.width = Math.round(instW * IDPR); ic.height = Math.round(instH * IDPR);
  }
  const MAX_STEPS = 40;                  // at most 40 physics steps per frame; any excess sim time is dropped, never queued
  const SCALE_MIN = 0.75, SCALE_MAX = Math.min(DEV_DPR, 2);
  function setScale(v) { renderScale = Math.round(Math.min(SCALE_MAX, Math.max(SCALE_MIN, v)) * 100) / 100; renderer.setPixelRatio(renderScale); sizeDirty = true; }
  function everySecond(now) {
    const secs = (now - diag.t0) / 1000;
    diag.fps = (frames - diag.f0) / secs; diag.steps = (stepIdx - diag.st0) / secs;
    diag.t0 = now; diag.f0 = frames; diag.st0 = stepIdx;
    const w = diag.win.slice().sort((x, y) => x - y); diag.p95 = w.length ? w[Math.floor(0.95 * (w.length - 1))] : 0;
    diag.cpu = diag.cpuWin.length ? diag.cpuWin.reduce((x, y) => x + y, 0) / diag.cpuWin.length : 0; diag.cpuWin.length = 0;
    // Automatic quality: lower the render resolution when the measured frame rate stays below 50 fps,
    // raise it again only after a long run of smooth frames (no oscillation).
    if (AUTO && onScreen && document.visibilityState === "visible") {
      if (diag.fps < 50) { diag.bad++; diag.good = 0; } else if (diag.fps >= 57) { diag.good++; diag.bad = 0; } else { diag.good = 0; diag.bad = 0; }
      if (diag.bad >= 2 && renderScale > SCALE_MIN) { setScale(renderScale - 0.25); diag.bad = 0; diag.lastDown = now; }
      else if (diag.good >= 8 && renderScale < SCALE_MAX && now - (diag.lastDown || -1e9) > 20000) { setScale(renderScale + 0.25); diag.good = 0; }
    }
    if (diag.show) {
      const info = renderer.info;
      setHTML($("fps"), `${diag.fps.toFixed(0)} fps · p95 frame ${diag.p95.toFixed(1)} ms · JS ${diag.cpu.toFixed(1)} ms/frame · ` +
        `${AUTO ? "Automatic" : Q.label} @ ${renderScale.toFixed(2)}× · ${info.render.calls} draw calls · ${(info.render.triangles / 1000).toFixed(0)}k tris · ` +
        `physics ${diag.steps.toFixed(0)} steps/s${diag.dropped > 0.05 ? ` · ${diag.dropped.toFixed(1)} s skipped` : ""} · loops ${loopCount()}`);
    }
  }
  function frame(now) {
    if (disposed) return;
    if (!host.isConnected) { if (++detached > 20) { sim.dispose(); return; } } else detached = 0;   // left the page: stop for good
    const rawMs = now - last; const dtF = Math.min(0.1, rawMs / 1000); last = now; frames++;
    const c0 = performance.now();
    diag.win.push(rawMs); if (diag.win.length > 120) diag.win.shift();
    if (sizeDirty) applySize();
    if (REPLAY) {
      if (!paused) { rpT += dtF * timeScale; if (rpT > REPLAY.t[REPLAY.t.length - 1]) rpT = 0; $("scrubin").value = Math.round(rpT / REPLAY.t[REPLAY.t.length - 1] * 1000); }
      replayState(rpT); snapPrev(); blendPose(1);
    } else if (!paused && !ended) {
      acc += dtF * timeScale; let n = 0;
      while (acc >= PHYS.DT && n < MAX_STEPS) { snapPrev(); physicsStep(); acc -= PHYS.DT; n++; if (ended) break; }
      if (acc >= PHYS.DT) { diag.dropped += acc; acc = 0; }
      blendPose(Math.min(1, acc / PHYS.DT));
    } else blendPose(1);
    const DBG = S.dbg || "";
    if (!DBG.includes("novis")) updateVisuals(dtF);
    panelT += rawMs; if (panelT >= Q.panelMs && !DBG.includes("nopanel")) { panelT = 0; updatePanels(); }
    instT += rawMs; if (instT >= 1000 / Q.instHz && !DBG.includes("noinst")) { instT = 0; drawInstruments(); }
    if (onScreen && !DBG.includes("norender")) renderer.render(scene, camera);
    diag.cpuWin.push(performance.now() - c0);
    if (now - diag.t0 >= 1000) everySecond(now);
    if (frames % 15 === 0) { host.dataset.frames = frames; host.dataset.t = s.t.toFixed(3); host.dataset.alt = s.y.toFixed(2); host.dataset.v = (out.V || 0).toFixed(2); }
    raf = requestAnimationFrame(frame);
  }
  raf = requestAnimationFrame(frame);
  refreshBtns(); host.focus({ preventScroll: true });
  showFps(diag.show);
  // test hook (used by the automated browser tests)
  host.__api = { state: () => s, out: () => out, ctrl: () => ctrl, end: endFlight, fire: fireCatapult, modes,
    // test hook: where a component appears on screen (so a test can click it through the real picking code)
    screenPos: (k) => { const v = comps[k].getWorldPosition(new THREE.Vector3()).project(camera), r = canvas.getBoundingClientRect();
      return { x: r.left + (v.x + 1) / 2 * r.width, y: r.top + (1 - v.y) / 2 * r.height }; },
    inspector: () => ({ selected, tab: inspTab, text: $("infotext").textContent }),
    diag: () => ({ fps: +diag.fps.toFixed(1), p95_ms: +diag.p95.toFixed(1), js_ms: +diag.cpu.toFixed(2), frames, quality: AUTO ? "auto" : QK,
      scale: renderScale, calls: renderer.info.render.calls, tris: renderer.info.render.triangles, geometries: renderer.info.memory.geometries,
      textures: renderer.info.memory.textures, steps_per_s: +diag.steps.toFixed(1), dropped_s: +diag.dropped.toFixed(2), loops: loopCount() }) };
  // full teardown: stop the loop, release every listener/observer and all GPU buffers, then the WebGL context itself
  sim.dispose = () => {
    if (disposed) return; disposed = true; sim.setMode = null;
    AC.abort(); cancelAnimationFrame(raf); ro.disconnect(); io.disconnect();
    scene.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      const mm = o.material; if (mm) (Array.isArray(mm) ? mm : [mm]).forEach((m) => { for (const k in m) if (m[k] && m[k].isTexture) m[k].dispose(); m.dispose(); });
    });
    MODEL.dispose(); renderer.renderLists.dispose(); renderer.dispose(); renderer.forceContextLoss();
    LOOPS.delete(loopId); loopCount();
    Object.values(tags).forEach(t => t.remove()); $("btns").innerHTML = ""; showFps(false); $("focus").style.display = "none";
    for (const k of ["mbody", "live", "warn", "infotext", "lticks"]) { const el = $(k); htmlCache.delete(el); }
  };
}
