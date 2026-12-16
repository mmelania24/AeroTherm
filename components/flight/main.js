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
.at-panel{position:absolute;background:rgba(8,16,30,.82);border:1px solid rgba(56,198,244,.28);border-radius:8px;
  padding:8px 10px;font-size:12px;backdrop-filter:blur(4px)}
.at-tl{top:10px;left:10px;width:270px}.at-tr{top:10px;right:10px;width:300px}
.at-title{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#38c6f4;margin-bottom:4px;font-weight:600}
.at-row{display:flex;justify-content:space-between;line-height:1.55}.at-row span:last-child{font-variant-numeric:tabular-nums;color:#fff}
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
.at-lever .lbl{position:absolute;bottom:-18px;width:100%;text-align:center;font-size:10px;color:#9fb3c8}
.at-stick{position:absolute;right:90px;bottom:160px;width:120px;height:120px;border-radius:50%;background:radial-gradient(circle,#13223a,#0a1424);
  border:1px solid rgba(56,198,244,.3);cursor:grab}
.at-stick .knob{position:absolute;width:34px;height:34px;border-radius:50%;background:radial-gradient(circle at 35% 35%,#dfe7f1,#5e6b7a);
  box-shadow:0 0 10px rgba(56,198,244,.5);left:43px;top:43px}
.at-stick .lbl{position:absolute;bottom:-18px;width:100%;text-align:center;font-size:10px;color:#9fb3c8}
.at-btns{position:absolute;left:10px;bottom:160px;display:flex;flex-wrap:wrap;gap:5px;width:300px}
.at-btn{background:rgba(12,24,42,.9);border:1px solid rgba(56,198,244,.35);color:#cfe9f7;border-radius:5px;padding:4px 8px;font-size:11px;cursor:pointer}
.at-btn.on{background:#0f4a66;border-color:#38c6f4;color:#fff}
.at-btn.hot{background:#5a1d12;border-color:#ff6a3d;color:#fff}
.at-legend{position:absolute;right:10px;top:300px;width:300px;display:none}
.at-legend .bar{height:12px;border-radius:3px;margin:4px 0}
.at-legend .ticks{display:flex;justify-content:space-between;font-size:10px;color:#cfe}
.at-info{position:absolute;left:10px;top:250px;width:330px;display:none;max-height:300px;overflow:auto}
.at-info canvas{width:100%;height:70px;background:#07101d;border-radius:4px;margin-top:4px}
.at-tag{position:absolute;font-size:11px;padding:2px 6px;border-radius:4px;background:rgba(0,0,0,.65);border:1px solid #555;
  pointer-events:none;white-space:nowrap;transform:translate(-50%,-120%)}
.at-center{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;pointer-events:none}
.at-msg{background:rgba(6,12,24,.9);border:1px solid #38c6f4;border-radius:10px;padding:18px 26px;text-align:center;pointer-events:auto;max-width:460px}
.at-msg h3{margin:0 0 6px 0;color:#38c6f4;font-size:18px}.at-msg p{margin:4px 0;font-size:13px;color:#cfe0ee}
.at-help{position:absolute;inset:60px 25%;display:none;font-size:12px;line-height:1.7}
.at-scrub{position:absolute;left:330px;right:200px;bottom:158px;display:none}
.at-scrub input{width:100%}
`;

const HTML = `<div class="at-root" tabindex="0">
  <canvas class="gl"></canvas>
  <div class="at-panel at-tl"><div class="at-title" data-k="mtitle">Mission</div><div data-k="mbody"></div></div>
  <div class="at-panel at-tr"><div class="at-title">Live engineering data</div><div data-k="live"></div></div>
  <div class="at-warn" data-k="warn"></div>
  <div class="at-panel at-legend" data-k="legend"><div class="at-title">Thermal Vision — component-average temperature</div>
    <div class="bar" data-k="lbar"></div><div class="ticks" data-k="lticks"></div>
    <div style="font-size:10px;color:#9fb3c8;margin-top:4px">Lumped-parameter model: one temperature per component (not a CFD or spatial field).
    Arrows: <span style="color:#ffd84a">electrical</span> · <span style="color:#5dff9b">shaft work</span> · <span style="color:#ff6a4a">heat out</span> · <span style="color:#6ec8ff">cooling air</span></div></div>
  <div class="at-panel at-info" data-k="info"></div>
  <div class="at-bottom"><canvas data-k="inst"></canvas></div>
  <div class="at-btns" data-k="btns"></div>
  <div class="at-lever" data-k="lever"><div class="slot"></div><div class="knob" data-k="lknob"></div><div class="lbl">THROTTLE</div></div>
  <div class="at-stick" data-k="stick"><div class="knob" data-k="sknob"></div><div class="lbl">STICK (drag)</div></div>
  <div class="at-scrub" data-k="scrub"><input type="range" min="0" max="1000" value="0" data-k="scrubin"></div>
  <div class="at-panel at-help" data-k="help"></div>
  <div class="at-center" data-k="center"></div>
</div>`;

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
  if (!data || !data.p) return;
  if (sim.sid === data.sid) return;          // same session: keep the running simulation untouched
  sim.sid = data.sid;
  const base = window.location.href.split("?")[0].split("#")[0].replace(/[^/]*$/, "");
  import(new URL("app/static/vendor/three.module.min.js", base).href).then((THREE) => {
    if (sim.dispose) sim.dispose();
    startSim(THREE, host, sim, data, setStateValue);
  }).catch((e) => { host.querySelector("[data-k=center]").innerHTML = `<div class="at-msg"><h3>3D engine failed to load</h3><p>${e}</p></div>`; });
}

function startSim(THREE, host, sim, D, setStateValue) {
  const $ = (k) => host.querySelector(`[data-k=${k}]`);
  const P = D.p, ENV = Object.assign({}, D.env), M = D.mission || {}, S = D.settings || {};
  const REPLAY = D.replay || null;
  const old = host.querySelector("canvas.gl"); const canvas = document.createElement("canvas"); canvas.className = "gl"; old.replaceWith(canvas);
  const AC = new AbortController(); const sig = { signal: AC.signal };
  const LOW = S.quality === "low";
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: !LOW });
  renderer.setPixelRatio(LOW ? 1 : Math.min(window.devicePixelRatio, 2));
  const scene = new THREE.Scene();
  const SKY = new THREE.Color(0x8fb8de);
  scene.background = SKY; scene.fog = new THREE.Fog(0x9fc3e3, 400, 3200);
  const camera = new THREE.PerspectiveCamera(60, 1, 0.05, 6000);
  scene.add(new THREE.HemisphereLight(0xdfefff, 0x3a4a2a, 0.9));
  const sun = new THREE.DirectionalLight(0xfff2dd, 1.6); sun.position.set(-400, 600, 300); scene.add(sun);

  // ------------------------------------------------------------------ world
  const world = new THREE.Group(); scene.add(world);
  {
    const N = LOW ? 100 : 200, SZ = 6000;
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
    for (let z = -10; z > -295; z -= 18) {
      const d = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.07, 8), new THREE.MeshBasicMaterial({ color: 0xf2f2f2 }));
      d.position.set(0, 0.04, z); world.add(d);
    }
    for (const zz of [-3, -297]) for (let k = -3; k <= 3; k++) {
      const t = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.07, 5), new THREE.MeshBasicMaterial({ color: 0xffffff }));
      t.position.set(k * 2.2, 0.04, zz); world.add(t);
    }
    const tw = new THREE.Mesh(new THREE.BoxGeometry(10, 0.05, 120), new THREE.MeshLambertMaterial({ color: 0x4a4d52 }));
    tw.position.set(40, 0.025, -120); world.add(tw);
    // hangars
    for (let i = 0; i < 3; i++) {
      const hg = new THREE.Group();
      const body = new THREE.Mesh(new THREE.BoxGeometry(24, 10, 20), new THREE.MeshLambertMaterial({ color: 0x8d97a3 }));
      body.position.y = 5; hg.add(body);
      const roof = new THREE.Mesh(new THREE.CylinderGeometry(12, 12, 20, 20, 1, false, 0, Math.PI), new THREE.MeshLambertMaterial({ color: 0x6b7783 }));
      roof.rotation.x = Math.PI / 2; roof.rotation.z = Math.PI / 2; roof.position.y = 10; hg.add(roof);
      const door = new THREE.Mesh(new THREE.BoxGeometry(16, 8, 0.2), new THREE.MeshLambertMaterial({ color: 0x2b3340 }));
      door.position.set(0, 4, 10.1); hg.add(door);
      hg.position.set(70, 0, -60 - i * 34); hg.rotation.y = -Math.PI / 2; world.add(hg);
    }
    // seeded RNG for repeatable decoration
    let seed = 12345; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    // forest (instanced)
    const trunkG = new THREE.CylinderGeometry(0.4, 0.5, 4, 6), crownG = new THREE.ConeGeometry(3, 9, 7);
    const NT = LOW ? 300 : 1400, trunks = new THREE.InstancedMesh(trunkG, new THREE.MeshLambertMaterial({ color: 0x5b3b22 }), NT);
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
    // clouds
    const cg = new THREE.SphereGeometry(1, 10, 8), cm = new THREE.MeshLambertMaterial({ color: 0xffffff, transparent: true, opacity: 0.85 });
    for (let i = 0; i < 40; i++) {
      const cl = new THREE.Group(), cx = -2500 + rnd() * 5000, cz = -3000 + rnd() * 4000, cy = 260 + rnd() * 160;
      for (let k = 0; k < 6; k++) { const s = new THREE.Mesh(cg, cm); s.scale.setScalar(25 + rnd() * 30); s.position.set(rnd() * 80, rnd() * 20, rnd() * 50); cl.add(s); }
      cl.position.set(cx, cy, cz); world.add(cl);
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

  // ------------------------------------------------------------------ aircraft model
  const ac = new THREE.Group(); scene.add(ac);
  const skinMat = new THREE.MeshStandardMaterial({ color: 0xe9edf2, metalness: 0.35, roughness: 0.45, transparent: true, opacity: 1 });
  const accentMat = new THREE.MeshStandardMaterial({ color: 0x1b4f8a, metalness: 0.4, roughness: 0.4, transparent: true, opacity: 1 });
  const skinParts = [];
  const span = P.span, chord = P.chord, fusL = 1.25;
  const fusPts = []; for (let i = 0; i <= 20; i++) { const t = i / 20; fusPts.push(new THREE.Vector2(0.075 * Math.sin(Math.PI * Math.pow(t, 0.55)) + 0.008, t * fusL)); }
  const fus = new THREE.Mesh(new THREE.LatheGeometry(fusPts, 24), skinMat); fus.rotation.x = -Math.PI / 2; fus.position.z = -0.05; ac.add(fus); skinParts.push(fus);
  const wingG = new THREE.BoxGeometry(span, 0.022, chord); const wing = new THREE.Mesh(wingG, skinMat); wing.position.set(0, 0.06, 0.30 + chord / 2 - fusL / 2 + 0.05); ac.add(wing); skinParts.push(wing);
  const tipL = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.024, chord * 0.9), accentMat); tipL.position.set(-span / 2, 0.06, wing.position.z); ac.add(tipL); skinParts.push(tipL);
  const tipR = tipL.clone(); tipR.position.x = span / 2; ac.add(tipR); skinParts.push(tipR);
  const ht = new THREE.Mesh(new THREE.BoxGeometry(span * 0.36, 0.014, chord * 0.65), skinMat); ht.position.set(0, 0.03, fusL / 2 + 0.38); ac.add(ht); skinParts.push(ht);
  const vt = new THREE.Mesh(new THREE.BoxGeometry(0.014, 0.22, chord * 0.7), accentMat); vt.position.set(0, 0.13, fusL / 2 + 0.38); ac.add(vt); skinParts.push(vt);
  const gearMat = new THREE.MeshStandardMaterial({ color: 0x222831, metalness: 0.5, roughness: 0.6, transparent: true });
  const gearG = new THREE.Group(); ac.add(gearG);
  if (!P.skid) {
    for (const [gx, gz] of [[-0.18, 0.1], [0.18, 0.1], [0, -0.45]]) {
      const strut = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.12), gearMat); strut.position.set(gx, -0.06, gz); gearG.add(strut);
      const wh = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.02, 16), gearMat); wh.rotation.z = Math.PI / 2; wh.position.set(gx, -0.115, gz); gearG.add(wh);
    }
  } else {
    const sk = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.02, 0.6), gearMat); sk.position.set(0, -0.085, -0.1); gearG.add(sk);
  }
  // internal components (thermal / X-ray targets) — positions along the fuselage (nose at z = -0.63)
  const nose = -fusL / 2 - 0.02;
  const compMat = (c) => new THREE.MeshStandardMaterial({ color: c, metalness: 0.4, roughness: 0.5, emissive: 0x000000 });
  const batPos = { fwd: 0.16, mid: 0.26, aft: 0.36 }[(P.build || {}).battery_pos || "mid"] || 0.26;
  const comps = {
    motor: new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.06, 20), compMat(0x9aa3ad)),
    esc: new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.02, 0.07), compMat(0x335577)),
    battery: new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.045, 0.14), compMat(0x334455)),
  };
  comps.motor.rotation.x = Math.PI / 2; comps.motor.position.set(0, 0, nose + 0.05);
  comps.esc.position.set(0, -0.01, nose + 0.20); comps.battery.position.set(0, -0.005, nose + batPos + 0.02);
  for (const k in comps) { comps[k].userData.comp = k; ac.add(comps[k]); }
  const prop = new THREE.Group(); prop.position.set(0, 0, nose - 0.01); ac.add(prop);
  const blade = new THREE.Mesh(new THREE.BoxGeometry(P.D_prop, 0.025, 0.006), new THREE.MeshStandardMaterial({ color: 0x1a1a1a })); prop.add(blade);
  const disk = new THREE.Mesh(new THREE.CircleGeometry(P.D_prop / 2, 32), new THREE.MeshBasicMaterial({ color: 0x9fb3c8, transparent: true, opacity: 0.12, side: THREE.DoubleSide }));
  prop.add(disk);
  if ((P.payload || 0) > 0) { const pl = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.06, 0.12), compMat(0x7a5c2e)); pl.position.set(0, -0.01, nose + 0.45); ac.add(pl); }
  // control-volume boxes (X-ray)
  const cvBoxes = [];
  for (const k of ["motor", "esc", "battery"]) {
    const bb = new THREE.Box3().setFromObject(comps[k]); const sz = new THREE.Vector3(); bb.getSize(sz);
    const box = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(0.11, 0.08, sz.z + 0.05)),
      new THREE.LineDashedMaterial({ color: 0xffb020, dashSize: 0.01, gapSize: 0.008 }));
    box.computeLineDistances(); box.position.copy(comps[k].position); box.visible = false; ac.add(box); cvBoxes.push(box);
  }
  // energy-flow particles (local aircraft frame)
  const FLOWS = [];
  function addFlow(color, path, count, size) {
    const g = new THREE.BufferGeometry(); const arr = new Float32Array(count * 3); g.setAttribute("position", new THREE.BufferAttribute(arr, 3));
    const pts = new THREE.Points(g, new THREE.PointsMaterial({ color, size, transparent: true, opacity: 0.95, depthTest: false }));
    pts.renderOrder = 10; ac.add(pts);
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
  const modes = { thermal: false, xray: false, exploded: false, cam: 0 };
  const CAMS = ["Chase", "Cockpit", "External orbit", "Inspection"];
  let timeScale = 1;
  let orbit = { yaw: 0.6, pitch: 0.25, dist: 3.2 };
  let selected = null;
  const thermHist = { t: [], b: [], e: [], m: [] };
  function reset() {
    const st = START;
    if (st.mode === "air") s = PHYS.newState(P, ENV, st.x || 0, st.z || 300, st.psi || 0, st.y || 120, st.V0 || 16, true);
    else s = PHYS.newState(P, ENV, st.x || 0, st.z || -10, st.psi || 0, null, 0, false);
    if (st.mode === "catapult") { s.th = ((D.launch && D.launch.theta_deg) || 10) * Math.PI / 180; }
    ctrl = { throttle: 0, elevator: 0, aileron: 0, rudder: 0, flaps: false, gear: true, brakes: false, motor: !(st.motor_failed), assist: S.assist !== false };
    if (st.mode === "air") ctrl.throttle = 0;
    inputLog = []; samples = {}; events = []; stepIdx = 0; acc = 0; paused = false; ended = false; ringIdx = 0; warnState = {}; launchStep = -1;
    rings.forEach(r => { r.passed = false; r.mesh.material.color.set(0x38c6f4); });
    thermHist.t = []; thermHist.b = []; thermHist.e = []; thermHist.m = [];
    lastLogged = null; startTime = performance.now();
    $("center").innerHTML = "";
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
    else if (k === "p") { paused = !paused; refreshBtns(); } else if (k === "r") { if (!REPLAY) reset(); }
    else if (k === "f") { ctrl.flaps = !ctrl.flaps; refreshBtns(); } else if (k === "g" && P.retract) { ctrl.gear = !ctrl.gear; refreshBtns(); }
    else if (k === "e") { if (!START.motor_failed) { ctrl.motor = !ctrl.motor; refreshBtns(); } }
    else if (k === "h") { const h = $("help"); h.style.display = h.style.display === "block" ? "none" : "block"; }
    else if (k === "v") { modes.exploded = !modes.exploded; refreshBtns(); }
    else if (k === " ") fireCatapult();
  }, sig);
  host.addEventListener("keyup", (e) => { e.stopPropagation(); keys[e.key.length === 1 ? e.key.toLowerCase() : e.key] = false; }, sig);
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
    ["Camera (C)", () => { modes.cam = (modes.cam + 1) % 4; }, () => false], ["Pause (P)", () => { paused = !paused; }, () => paused],
    ["Flaps (F)", () => { ctrl.flaps = !ctrl.flaps; }, () => ctrl && ctrl.flaps], ["Brakes (B)", null, () => ctrl && ctrl.brakes],
    ["Motor (E)", () => { if (!START.motor_failed) ctrl.motor = !ctrl.motor; }, () => ctrl && ctrl.motor],
    ["Assist", () => { ctrl.assist = !ctrl.assist; }, () => ctrl && ctrl.assist],
    ["Speed ×0.25", () => { timeScale = 0.25; }, () => timeScale === 0.25], ["×1", () => { timeScale = 1; }, () => timeScale === 1],
    ["×2", () => { timeScale = 2; }, () => timeScale === 2], ["×4", () => { timeScale = 4; }, () => timeScale === 4],
    ["Reset (R)", () => { if (!REPLAY) reset(); }, () => false], ["Help (H)", () => { const h = $("help"); h.style.display = h.style.display === "block" ? "none" : "block"; }, () => false],
    ["End flight → Debrief", () => endFlight("User ended the flight"), () => false]];
  if (P.retract) BTN.splice(6, 0, ["Gear (G)", () => { ctrl.gear = !ctrl.gear; }, () => ctrl && ctrl.gear]);
  if (START.mode === "catapult") BTN.unshift(["LAUNCH (Space)", () => fireCatapult(), () => launchStep >= 0]);
  const btnEls = [];
  BTN.forEach(([label, fn, on]) => {
    const b = document.createElement("button"); b.className = "at-btn"; b.textContent = label;
    if (label.startsWith("Brakes")) { b.addEventListener("pointerdown", () => { ctrl.brakes = true; }, sig); b.addEventListener("pointerup", () => { ctrl.brakes = false; }, sig); }
    else b.addEventListener("click", () => { fn && fn(); refreshBtns(); host.focus({ preventScroll: true }); }, sig);
    $("btns").appendChild(b); btnEls.push([b, on]);
  });
  function refreshBtns() { btnEls.forEach(([b, on]) => b.classList.toggle("on", !!on())); }
  $("help").innerHTML = `<div class="at-title">Controls</div>
   <b>Throttle</b>: W / S or drag the lever · <b>Pitch</b>: ${S.invert ? "UP arrow = nose up" : "DOWN arrow = nose up (pull), UP = nose down"} ·
   <b>Roll</b>: LEFT / RIGHT · <b>Rudder / nose-wheel steering</b>: A / D · <b>Brakes</b>: hold B · <b>Flaps</b>: F · <b>Gear</b>: G (retractable only) ·
   <b>Motor arm</b>: E · <b>Catapult</b>: SPACE<br><b>Thermal Vision</b>: T · <b>X-Ray</b>: X · <b>Exploded view</b>: V · <b>Camera</b>: C (chase / cockpit / orbit / inspection — drag to orbit, wheel to zoom) ·
   <b>Pause</b>: P · <b>Reset</b>: R · Click any internal component to inspect its energy balance.<br>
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
  function gauge(cx, cy, R, val, vmin, vmax, label, unit, dec, redFrom) {
    const g = ictx; g.save(); g.translate(cx, cy);
    g.fillStyle = "#0b1526"; g.strokeStyle = "#2a4560"; g.lineWidth = 2; g.beginPath(); g.arc(0, 0, R, 0, 2 * Math.PI); g.fill(); g.stroke();
    const a0 = Math.PI * 0.75, a1 = Math.PI * 2.25;
    if (redFrom !== undefined) { g.strokeStyle = "rgba(255,70,70,.8)"; g.lineWidth = 4; g.beginPath(); g.arc(0, 0, R - 5, a0 + (a1 - a0) * (redFrom - vmin) / (vmax - vmin), a1); g.stroke(); }
    g.strokeStyle = "#7fa6c4"; g.lineWidth = 1.2;
    for (let i = 0; i <= 10; i++) { const a = a0 + (a1 - a0) * i / 10; g.beginPath(); g.moveTo(Math.cos(a) * (R - 8), Math.sin(a) * (R - 8)); g.lineTo(Math.cos(a) * (R - 2), Math.sin(a) * (R - 2)); g.stroke(); }
    const f = Math.min(1, Math.max(0, (val - vmin) / (vmax - vmin))), a = a0 + (a1 - a0) * f;
    g.strokeStyle = "#38c6f4"; g.lineWidth = 2.5; g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(a) * (R - 10), Math.sin(a) * (R - 10)); g.stroke();
    g.fillStyle = "#9fb3c8"; g.font = "10px sans-serif"; g.textAlign = "center"; g.fillText(label, 0, -R * 0.35);
    g.fillStyle = "#fff"; g.font = "bold 13px sans-serif"; g.fillText(fmt(val, dec), 0, R * 0.45); g.fillStyle = "#9fb3c8"; g.font = "9px sans-serif"; g.fillText(unit, 0, R * 0.68);
    g.restore();
  }
  function attitude(cx, cy, R) {
    const g = ictx; g.save(); g.translate(cx, cy); g.beginPath(); g.arc(0, 0, R, 0, 2 * Math.PI); g.clip();
    g.rotate(-s.phi); const off = s.th * R * 1.6;
    g.fillStyle = "#2d6fb0"; g.fillRect(-2 * R, -2 * R + off, 4 * R, 2 * R); g.fillStyle = "#7a5230"; g.fillRect(-2 * R, off, 4 * R, 2 * R);
    g.strokeStyle = "#fff"; g.lineWidth = 1; for (let k = -2; k <= 2; k++) if (k) { g.beginPath(); g.moveTo(-12, off - k * 0.1745 * R * 1.6); g.lineTo(12, off - k * 0.1745 * R * 1.6); g.stroke(); }
    g.restore(); g.save(); g.translate(cx, cy);
    g.strokeStyle = "#ffb020"; g.lineWidth = 3; g.beginPath(); g.moveTo(-R * 0.55, 0); g.lineTo(-R * 0.15, 0); g.lineTo(0, 6); g.lineTo(R * 0.15, 0); g.lineTo(R * 0.55, 0); g.stroke();
    g.strokeStyle = "#2a4560"; g.lineWidth = 2; g.beginPath(); g.arc(0, 0, R, 0, 2 * Math.PI); g.stroke();
    g.fillStyle = "#9fb3c8"; g.font = "10px sans-serif"; g.textAlign = "center"; g.fillText("ATTITUDE", 0, R + 12); g.restore();
  }
  function drawInstruments() {
    const w = ic.clientWidth, h = ic.clientHeight; if (ic.width !== w) { ic.width = w; ic.height = h; }
    ictx.clearRect(0, 0, w, h);
    const R = 46, y = h - 62; let x = 60; const dx = 104;
    const Vs = Math.sqrt(2 * P.mass * PHYS.G0 / (out.rho * P.S * P.CLmax));
    gauge(x, y, R, out.V, 0, 40, "AIRSPEED", "m/s", 1); x += dx;
    attitude(x, y, R); x += dx;
    gauge(x, y, R, s.y, 0, 400, "ALTITUDE", "m (MSL+field)", 0); x += dx;
    gauge(x, y, R, out.vs, -10, 10, "VERT SPEED", "m/s", 1); x += dx;
    gauge(x, y, R, ((s.psi * 180 / Math.PI) % 360 + 360) % 360, 0, 360, "HEADING", "deg", 0); x += dx;
    gauge(x, y, R, out.tau * 100, 0, 100, "THROTTLE", "%", 0); x += dx;
    gauge(x, y, R, out.I, 0, P.I_esc_max * 1.25, "CURRENT", "A", 1, P.I_esc_max); x += dx;
    gauge(x, y, R, s.soc * 100, 0, 100, "BATTERY", "% SOC", 0); x += dx;
    gauge(x, y, R, s.Tb - K0, 0, 90, "BATT TEMP", "°C", 1, P.T_lim_b); x += dx;
    gauge(x, y, R, s.Tm - K0, 0, 150, "MOTOR TEMP", "°C", 1, P.T_lim_m); x += dx;
    gauge(x, y, R, s.Te - K0, 0, 130, "ESC TEMP", "°C", 1, P.T_lim_e); x += dx;
    ictx.fillStyle = out.stalled ? "#ff5050" : (out.V < 1.2 * Vs && !s.on_ground ? "#ffb020" : "#5dff9b");
    ictx.font = "bold 11px sans-serif"; ictx.textAlign = "left";
    ictx.fillText(out.stalled ? "STALL" : (out.V < 1.2 * Vs && !s.on_ground ? "LOW SPEED" : "SPEED OK"), x - 30, y - 30);
    ictx.fillStyle = "#9fb3c8"; ictx.font = "10px sans-serif";
    ictx.fillText(`Stall ${fmt(Vs)} m/s`, x - 30, y - 14); ictx.fillText(`Flaps ${ctrl.flaps ? "DOWN" : "UP"}`, x - 30, y + 2);
    ictx.fillText(`Gear ${(!P.retract || ctrl.gear) ? "DOWN" : "UP"}`, x - 30, y + 18); ictx.fillText(`Motor ${ctrl.motor ? "ARMED" : "OFF"}`, x - 30, y + 34);
  }

  // ------------------------------------------------------------------ HUD text, warnings, Thermal Vision legend & inspector
  function scaleRange() {
    if (S.thermal_scale === "auto") { const T = [s.Tb, s.Te, s.Tm, out.T_amb].map(t => t - K0); return [Math.floor(Math.min(...T) - 2), Math.ceil(Math.max(...T) + 5)]; }
    return [S.t_min !== undefined ? S.t_min : 0, S.t_max !== undefined ? S.t_max : 120];
  }
  function updatePanels() {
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
    $("live").innerHTML = rows.map(r => `<div class="at-row"><span>${r[0]}</span><span>${r[1]}</span></div>`).join("");
    const nextR = ringIdx < rings.length ? rings[ringIdx] : null;
    let mb = (M.brief_short ? `<div style="color:#cfe0ee;margin-bottom:4px">${M.brief_short}</div>` : "");
    if (rings.length) mb += `<div class="at-row"><span>Checkpoints</span><span>${ringIdx} / ${rings.length}</span></div>`;
    if (nextR) mb += `<div class="at-row"><span>Next checkpoint</span><span>${fmt(Math.hypot(s.x - nextR.x, s.z - nextR.z), 0)} m, alt ${fmt(nextR.y, 0)} m</span></div>`;
    if (M.zone) mb += `<div class="at-row"><span>Landing zone</span><span>${fmt(Math.hypot(s.x - M.zone.x, s.z - M.zone.z), 0)} m away</span></div>`;
    if (M.time_limit) mb += `<div class="at-row"><span>Time left</span><span>${fmt(M.time_limit - s.t, 0)} s</span></div>`;
    mb += `<div class="at-row"><span>Camera</span><span>${CAMS[modes.cam]}</span></div>`;
    if (START.mode === "catapult" && launchStep < 0) mb += `<div style="color:#ffb020">Catapult armed: ${fmt((D.launch || {}).v)} m/s available — press SPACE</div>`;
    $("mtitle").textContent = M.title || "Free Flight"; $("mbody").innerHTML = mb;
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
    const wEl = $("warn"); wEl.className = "at-warn " + level; wEl.innerHTML = W.slice(0, 2).join("<br>");
    // legend
    $("legend").style.display = modes.thermal ? "block" : "none";
    if (modes.thermal) {
      const [a, b] = scaleRange();
      $("lbar").style.background = `linear-gradient(90deg,${[0, .18, .36, .54, .72, .88, 1].map(f => `rgb(${colormap(f).join(",")}) ${f * 100}%`).join(",")})`;
      $("lticks").innerHTML = [0, .25, .5, .75, 1].map(f => `<span>${fmt(a + f * (b - a), 0)} °C</span>`).join("");
    }
    // inspector
    if (selected) {
      const k = selected;
      const d = k === "battery" ? { T: s.Tb, T0: s.Tb0, Q: out.Q_batt, qo: out.qob, hA: out.hb, mc: P.mc_batt, lim: P.T_lim_b, why: "Q_gen = I² R_pack", sub: `I = ${fmt(out.I)} A, R_pack = ${fmt(P.Ns * P.R_cell / P.Np * 1000, 1)} mΩ` }
        : k === "esc" ? { T: s.Te, T0: s.Te0, Q: out.Q_esc, qo: out.qoe, hA: out.he, mc: P.mc_esc, lim: P.T_lim_e, why: "Q_gen = (1 − η_esc) P_t", sub: `η_esc = ${P.eta_esc}, P_t = ${fmt(out.P_t, 0)} W` }
          : { T: s.Tm, T0: s.Tm0, Q: out.Q_mot, qo: out.qom, hA: out.hm, mc: P.mc_mot, lim: P.T_lim_m, why: "Q_gen = (1 − η_m) P_in", sub: `η_m = ${P.eta_m}, P_in = ${fmt(out.P_shaft / P.eta_m, 0)} W` };
      const dTdt = (d.Q - d.qo) / d.mc;
      const name = { battery: "Battery pack", esc: "ESC", motor: "Motor" }[k];
      $("info").innerHTML = `<div class="at-title">${name} — lumped energy balance</div>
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
        ${dTdt > 0.0005 ? "Temperature is RISING because heat is generated faster than convection removes it." : (dTdt < -0.0005 ? "Temperature is FALLING: convection removes more heat than is generated." : "Near steady state: generation ≈ rejection.")}</div>
        <canvas data-k="spark"></canvas>`;
      const sc = $("info").querySelector("canvas"), g = sc.getContext("2d"); sc.width = sc.clientWidth; sc.height = 70;
      const arr = k === "battery" ? thermHist.b : k === "esc" ? thermHist.e : thermHist.m;
      if (arr.length > 1) {
        const lo = Math.min(...arr, d.lim) - 2, hi = Math.max(...arr, d.lim) + 2, X = (i) => i / (arr.length - 1) * sc.width, Y = (v) => sc.height - (v - lo) / (hi - lo) * sc.height;
        g.strokeStyle = "rgba(255,70,70,.7)"; g.setLineDash([4, 3]); g.beginPath(); g.moveTo(0, Y(d.lim)); g.lineTo(sc.width, Y(d.lim)); g.stroke(); g.setLineDash([]);
        g.strokeStyle = "#38c6f4"; g.lineWidth = 2; g.beginPath(); arr.forEach((v, i) => i ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v))); g.stroke();
        g.fillStyle = "#9fb3c8"; g.font = "10px sans-serif"; g.fillText(`Temperature history (last ${fmt(thermHist.t[thermHist.t.length - 1] - thermHist.t[0], 0)} s) — dashed = limit`, 4, 11);
      }
    }
  }
  // floating temperature tags (thermal mode)
  const tags = {};
  for (const k of ["battery", "esc", "motor"]) { const el = document.createElement("div"); el.className = "at-tag"; host.appendChild(el); tags[k] = el; }

  // ------------------------------------------------------------------ visuals per frame
  const tmpV = new THREE.Vector3();
  function updateVisuals(dtFrame) {
    ac.position.set(s.x, s.y, s.z); ac.rotation.set(s.th, -s.psi, -s.phi, "YXZ");
    prop.rotation.z += Math.min(out.P_shaft / P.P_shaft_max, 1) * dtFrame * 120;
    disk.material.opacity = 0.05 + 0.25 * Math.min(out.P_shaft / P.P_shaft_max, 1);
    gearG.visible = !P.retract || ctrl.gear;
    const ghost = modes.thermal || modes.xray;
    skinParts.forEach(m => { m.material.opacity = ghost ? 0.13 : 1; m.material.depthWrite = !ghost; });
    gearMat.opacity = ghost ? 0.25 : 1;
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
        const r = canvas.getBoundingClientRect();
        if (tmpV.z < 1) {
          tg.style.display = "block"; tg.style.left = ((tmpV.x + 1) / 2 * r.width) + "px"; tg.style.top = ((1 - tmpV.y) / 2 * r.height) + "px";
          const TC = TT[k] - K0, over = TC > LIM[k], near = TC > LIM[k] - 10;
          tg.style.borderColor = over ? "#ff3b3b" : near ? "#ffb020" : "#38c6f4";
          tg.innerHTML = `${{ battery: "Battery", esc: "ESC", motor: "Motor" }[k]} <b>${fmt(TC)} °C</b>`;
        } else tg.style.display = "none";
      } else tg.style.display = "none";
    }
    // energy-flow particles: speeds proportional to the modelled power / heat flow
    const vis = ghost;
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
    const fwd = new THREE.Vector3(Math.sin(s.psi) * Math.cos(s.th), Math.sin(s.th), -Math.cos(s.psi) * Math.cos(s.th));
    const target = new THREE.Vector3(s.x, s.y, s.z);
    if (modes.cam === 0) {
      const flat = new THREE.Vector3(Math.sin(s.psi), 0, -Math.cos(s.psi));
      const want = target.clone().addScaledVector(flat, -orbit.dist - 0.5).add(new THREE.Vector3(0, 0.9 + orbit.dist * 0.12, 0));
      camera.position.lerp(want, 1 - Math.pow(0.0015, dtFrame)); camera.lookAt(target.clone().addScaledVector(fwd, 2));
    } else if (modes.cam === 1) {
      const up = new THREE.Vector3(0, 1, 0).applyEuler(ac.rotation);
      camera.position.copy(target).addScaledVector(fwd, 0.05).addScaledVector(up, 0.12); camera.up.copy(up); camera.lookAt(target.clone().addScaledVector(fwd, 10).addScaledVector(up, 0.12));
    } else {
      const d = modes.cam === 3 ? Math.min(orbit.dist, 2.2) : orbit.dist * 3;
      camera.position.set(s.x + d * Math.cos(orbit.pitch) * Math.sin(orbit.yaw), s.y + d * Math.sin(orbit.pitch), s.z + d * Math.cos(orbit.pitch) * Math.cos(orbit.yaw));
      camera.up.set(0, 1, 0); camera.lookAt(target);
    }
    if (modes.cam !== 1) camera.up.set(0, 1, 0);
    // next ring highlight
    rings.forEach((r, i) => { if (!r.passed) r.mesh.material.color.set(i === ringIdx ? 0xffb020 : 0x38c6f4); r.mesh.rotation.z += dtFrame * 0.3; });
    if (!DBGV.includes("noknob")) lknob.style.top = (14 + (1 - ctrl.throttle) * (lever.clientHeight - 28) - 11) + "px";
    sknob.style.left = (43 + (ctrl.aileron) * 40) + "px"; sknob.style.top = (43 - (ctrl.elevator) * 40) + "px";
    scene.fog.far = modes.thermal ? 1800 : 3200;
    scene.background = modes.thermal ? new THREE.Color(0x0a0f1e) : SKY;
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
  let last = performance.now(), raf = 0, frames = 0;
  function frame(now) {
    const dtF = Math.min(0.1, (now - last) / 1000); last = now; frames++;
    const w = host.clientWidth, h = host.clientHeight;
    if (canvas.width !== Math.floor(w * renderer.getPixelRatio())) { renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }
    if (REPLAY) {
      if (!paused) { rpT += dtF * timeScale; if (rpT > REPLAY.t[REPLAY.t.length - 1]) rpT = 0; $("scrubin").value = Math.round(rpT / REPLAY.t[REPLAY.t.length - 1] * 1000); }
      replayState(rpT);
    } else if (!paused && !ended) {
      acc += dtF * timeScale; let n = 0;
      while (acc >= PHYS.DT && n < 40) { physicsStep(); acc -= PHYS.DT; n++; if (ended) break; }
    }
    const DBG = S.dbg || "";
    if (!DBG.includes("novis")) updateVisuals(dtF);
    if (frames % 6 === 0 && !DBG.includes("nopanel")) { updatePanels(); }
    if (!DBG.includes("noinst")) drawInstruments();
    if (!DBG.includes("norender")) renderer.render(scene, camera);
    host.dataset.frames = frames; host.dataset.t = s.t.toFixed(3); host.dataset.alt = s.y.toFixed(2); host.dataset.v = (out.V || 0).toFixed(2);
    raf = requestAnimationFrame(frame);
  }
  raf = requestAnimationFrame(frame);
  refreshBtns(); host.focus({ preventScroll: true });
  // test hook (used by the automated browser tests)
  host.__api = { state: () => s, out: () => out, ctrl: () => ctrl, end: endFlight, fire: fireCatapult, modes };
  sim.dispose = () => { AC.abort(); cancelAnimationFrame(raf); renderer.dispose(); Object.values(tags).forEach(t => t.remove()); $("btns").innerHTML = ""; };
}
