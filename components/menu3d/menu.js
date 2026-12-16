// =====================================================================================================
// AEROTHERM — main-menu hangar scene: the active aircraft on a turntable (Three.js, vendored).
// Performance: no shadow maps or post-processing; resolution capped at 1.5x; renders only while visible;
// stops and frees the GPU when the menu is left.
// =====================================================================================================
const MCSS = `
.mh{position:relative;width:100%;height:440px;border-radius:14px;overflow:hidden;background:#060b14;border:1px solid rgba(56,198,244,.22);
  font-family:Inter,'Segoe UI',system-ui,sans-serif;color:#e8eef6;user-select:none}
.mh canvas{position:absolute;inset:0;width:100%;height:100%;cursor:grab;touch-action:none}
.mh canvas:active{cursor:grabbing}
.mh .ttl{position:absolute;left:28px;top:22px;pointer-events:none}
.mh .ttl .k{font-size:11px;letter-spacing:.22em;color:#ffb020;font-weight:700}
.mh .ttl h1{margin:4px 0 2px;font-size:54px;letter-spacing:.2em;font-weight:800;line-height:1.05;
  background:linear-gradient(90deg,#f2f6fb,#38c6f4 62%,#ffb020);-webkit-background-clip:text;background-clip:text;color:transparent}
.mh .ttl p{margin:0;color:#b9cadb;font-size:14px;max-width:440px;line-height:1.45}
.mh .plate{position:absolute;right:22px;bottom:20px;background:rgba(6,12,22,.82);border:1px solid rgba(56,198,244,.35);border-radius:10px;
  padding:10px 14px;min-width:230px;pointer-events:none}
.mh .plate .n{font-size:18px;font-weight:700;color:#fff}.mh .plate .id{font:12px Menlo,monospace;color:#38c6f4;letter-spacing:.1em}
.mh .plate .r{display:flex;justify-content:space-between;gap:14px;font-size:12px;color:#9fb3c8;margin-top:3px}
.mh .plate .r b{color:#fff;font-variant-numeric:tabular-nums}
.mh .hint{position:absolute;left:28px;bottom:18px;font-size:11px;color:#7f93a8;pointer-events:none}
.mh .tip{position:absolute;display:none;pointer-events:none;background:rgba(6,12,22,.92);border:1px solid #38c6f4;border-radius:8px;padding:7px 10px;
  font-size:12px;max-width:260px;line-height:1.4}
.mh .tip b{color:#38c6f4}
`;

export default function (component) {
  const { data, parentElement } = component;
  let root = parentElement.querySelector(".mh");
  if (!root) {
    const st = document.createElement("style"); st.textContent = MCSS; parentElement.appendChild(st);
    root = document.createElement("div"); root.className = "mh";
    root.innerHTML = `<canvas></canvas><div class="ttl"><div class="k">AME 310 · CATEGORY 6 · SSSF + TRANSIENT SYSTEMS</div><h1>AEROTHERM</h1>
      <p>Design it. Charge it. Fly it. Every watt and every degree comes from a validated thermodynamic model.</p></div>
      <div class="plate"></div><div class="hint">Drag to inspect · scroll to zoom · click a part to identify it</div><div class="tip"></div>`;
    parentElement.appendChild(root); root.__s = {};
  }
  const S = root.__s;
  const cleanup = () => setTimeout(() => { if (!root.isConnected && S.dispose) { S.dispose(); S.key = null; } }, 250);
  if (!data || !data.geo) return cleanup;
  // nameplate always reflects the latest data (cheap DOM update, no scene rebuild)
  const st = data.stats || {}, f = (v, d) => (v === null || v === undefined || !isFinite(v)) ? "—" : (+v).toFixed(d);
  root.querySelector(".plate").innerHTML = `<div class="id">${(data.geo.livery || {}).number || ""}</div><div class="n">${(data.geo.livery || {}).name || "Your aircraft"}</div>
    <div class="r"><span>Mass</span><b>${f(st.mass, 2)} kg</b></div>
    <div class="r"><span>Endurance (model)</span><b>${st.endurance_min ? f(st.endurance_min, 0) + " min" : "—"}</b></div>
    <div class="r"><span>Stall speed</span><b>${st.V_stall ? f(st.V_stall, 1) + " m/s" : "—"}</b></div>
    <div class="r"><span>Status</span><b>${st.complete ? (st.ready ? "Ready to fly" : "Needs attention") : `Under construction ${st.done || 0}/${st.total || 9}`}</b></div>`;
  const key = JSON.stringify(data.geo);
  if (S.key === key) return cleanup;
  S.key = key;
  const base = window.location.href.split("?")[0].split("#")[0].replace(/[^/]*$/, "");
  import(new URL("app/static/vendor/three.module.min.js", base).href).then((THREE) => {
    if (S.dispose) S.dispose();
    if (!root.isConnected || S.key !== key) return;
    start(THREE, root, S, data);
  });
  return cleanup;
}

function start(THREE, root, S, D) {
  const old = root.querySelector("canvas"), canvas = document.createElement("canvas"); old.replaceWith(canvas);
  const AC = new AbortController(), sig = { signal: AC.signal };
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x070c15); scene.fog = new THREE.Fog(0x070c15, 9, 22);
  const camera = new THREE.PerspectiveCamera(32, 2, 0.05, 60);
  const own = [];                                                    // scene-owned GPU resources to free on exit
  const T = (o) => { own.push(o); return o; };

  // ---- lights: key, cool rim, warm fill (no shadow maps)
  scene.add(new THREE.HemisphereLight(0xcfe3ff, 0x1a1f28, 0.75));
  const key = new THREE.DirectionalLight(0xffffff, 2.2); key.position.set(3, 5, 4); scene.add(key);
  const rim = new THREE.DirectionalLight(0x38c6f4, 1.1); rim.position.set(-4, 2.5, -5); scene.add(rim);
  const warm = new THREE.DirectionalLight(0xffb070, 0.6); warm.position.set(-3, 1, 4); scene.add(warm);

  // ---- hangar interior: polished floor, grid, ribbed walls, light strips, turntable
  const floor = new THREE.Mesh(T(new THREE.CircleGeometry(16, 64)), T(new THREE.MeshStandardMaterial({ color: 0x101826, metalness: 0.6, roughness: 0.35 })));
  floor.rotation.x = -Math.PI / 2; scene.add(floor);
  const grid = new THREE.GridHelper(24, 48, 0x1f6f99, 0x142338); grid.material.transparent = true; grid.material.opacity = 0.35; grid.position.y = 0.002; scene.add(grid);
  own.push(grid.geometry, grid.material);
  const ribG = T(new THREE.BoxGeometry(0.18, 7, 0.3)), ribM = T(new THREE.MeshStandardMaterial({ color: 0x1b2638, metalness: 0.7, roughness: 0.4 }));
  const ribs = new THREE.InstancedMesh(ribG, ribM, 26), m4 = new THREE.Matrix4();
  for (let i = 0; i < 26; i++) { const a = Math.PI * 0.15 + i / 25 * Math.PI * 0.7; m4.makeRotationY(-a + Math.PI / 2).setPosition(Math.cos(a) * -11, 3.5, Math.sin(a) * -11); ribs.setMatrixAt(i, m4); }
  scene.add(ribs);
  const wall = new THREE.Mesh(T(new THREE.CylinderGeometry(11.2, 11.2, 7, 48, 1, true, Math.PI * 0.65, Math.PI * 0.7)),
    T(new THREE.MeshStandardMaterial({ color: 0x0d1522, metalness: 0.3, roughness: 0.8, side: THREE.BackSide }))); wall.position.y = 3.5; scene.add(wall);
  const stripM = T(new THREE.MeshBasicMaterial({ color: 0xbfe9ff })), stripG = T(new THREE.BoxGeometry(5, 0.05, 0.25));
  for (const z of [-2.5, 0, 2.5]) { const s = new THREE.Mesh(stripG, stripM); s.position.set(0, 6.2, z - 2); scene.add(s); }
  const table = new THREE.Group(); scene.add(table);
  const disc = new THREE.Mesh(T(new THREE.CylinderGeometry(1.25, 1.32, 0.08, 64)), T(new THREE.MeshStandardMaterial({ color: 0x1a2536, metalness: 0.85, roughness: 0.25 })));
  disc.position.y = 0.04; table.add(disc);
  const ring = new THREE.Mesh(T(new THREE.TorusGeometry(1.29, 0.012, 8, 96)), T(new THREE.MeshBasicMaterial({ color: 0x38c6f4 })));
  ring.rotation.x = Math.PI / 2; ring.position.y = 0.082; table.add(ring);
  // soft contact shadow (radial gradient texture: no shadow map)
  const [sc, sg] = (() => { const c = document.createElement("canvas"); c.width = c.height = 128; return [c, c.getContext("2d")]; })();
  const grd = sg.createRadialGradient(64, 64, 4, 64, 64, 64); grd.addColorStop(0, "rgba(0,0,0,0.75)"); grd.addColorStop(1, "rgba(0,0,0,0)");
  sg.fillStyle = grd; sg.fillRect(0, 0, 128, 128);
  const shadow = new THREE.Mesh(T(new THREE.PlaneGeometry(1.9, 1.4)), T(new THREE.MeshBasicMaterial({ map: T(new THREE.CanvasTexture(sc)), transparent: true, depthWrite: false })));
  shadow.rotation.x = -Math.PI / 2; shadow.position.y = 0.085; table.add(shadow);

  // ---- the aircraft (shared model)
  const AC3 = AT_buildAircraft(THREE, D.geo, {});
  const ac = AC3.group; ac.position.y = 0.085 + 0.16; table.add(ac);
  if (AC3.disk) AC3.disk.material.opacity = 0;
  const empty = !D.geo.fuselage;
  let label = null;
  if (empty) {                                                       // empty platform: show the attach points
    const g = T(new THREE.SphereGeometry(0.03, 12, 8)), mm = T(new THREE.MeshBasicMaterial({ color: 0x38c6f4 }));
    for (const k in AC3.anchors) { const a = AC3.anchors[k], s = new THREE.Mesh(g, mm); s.position.set(a[0], a[1] + 0.16, a[2]); table.add(s); }
  }

  // ---- interaction: drag to orbit, wheel to zoom, click to identify a part
  let yaw = 0.9, pitch = 0.3, dist = 2.75, auto = true, lastUser = 0, drag = null;
  canvas.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, m: 0 }; canvas.setPointerCapture(e.pointerId); }, sig);
  canvas.addEventListener("pointermove", (e) => { if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.m += Math.abs(dx) + Math.abs(dy);
    yaw -= dx * 0.008; pitch = Math.min(1.2, Math.max(0.05, pitch + dy * 0.005)); drag.x = e.clientX; drag.y = e.clientY; lastUser = performance.now(); }, sig);
  canvas.addEventListener("pointerup", (e) => { if (drag && drag.m < 4) pick(e); drag = null; }, sig);
  canvas.addEventListener("wheel", (e) => { dist = Math.min(7, Math.max(1.6, dist * (1 + e.deltaY * 0.001))); lastUser = performance.now(); e.preventDefault(); }, { passive: false, signal: AC.signal });
  const ray = new THREE.Raycaster(), tip = root.querySelector(".tip"), info = D.info || {};
  function pick(e) {
    const r = canvas.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), camera);
    const hit = ray.intersectObject(ac, true)[0];
    let o = hit && hit.object; while (o && o.parent && o.parent !== ac) o = o.parent;
    const k = o && o.name;
    if (k && info[k]) { tip.innerHTML = `<b>${info[k].name}</b><br>${info[k].purpose || ""}`; tip.style.left = (e.clientX - r.left + 12) + "px"; tip.style.top = (e.clientY - r.top + 12) + "px"; tip.style.display = "block"; }
    else tip.style.display = "none";
    lastUser = performance.now();
  }

  // ---- loop (renders only while on screen and the tab is visible)
  let raf = 0, last = performance.now(), disposed = false, onScreen = true, w = 0, h = 0, det = 0;
  const LOOPS = (window.__AT_LOOPREG = window.__AT_LOOPREG || new Set()), loopId = {}; LOOPS.add(loopId); window.__AT_LOOPS = LOOPS.size;
  const io = new IntersectionObserver((en) => { onScreen = en[en.length - 1].isIntersecting; }, { threshold: 0.01 }); io.observe(root);
  const ro = new ResizeObserver(() => { w = 0; }); ro.observe(root);
  function frame(now) {
    if (disposed) return;
    if (!root.isConnected) { if (++det > 20) { S.dispose(); return; } } else det = 0;
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    if (!w) { w = root.clientWidth; h = root.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }
    if (onScreen) {
      if (now - lastUser > 4000) table.rotation.y += dt * 0.22;    // slow turntable when nobody is inspecting
      if (AC3.prop) AC3.prop.rotation.z += dt * 0.6;
      const tx = 0, ty = 0.28, tz = 0;
      camera.position.set(tx + dist * Math.cos(pitch) * Math.sin(yaw), ty + dist * Math.sin(pitch), tz + dist * Math.cos(pitch) * Math.cos(yaw));
      camera.lookAt(tx, ty, tz);
      ring.material.color.setHSL(0.54, 0.9, 0.55 + 0.1 * Math.sin(now / 600));
      renderer.render(scene, camera);
    }
    raf = requestAnimationFrame(frame);
  }
  raf = requestAnimationFrame(frame);
  S.dispose = () => {
    if (disposed) return; disposed = true;
    AC.abort(); cancelAnimationFrame(raf); io.disconnect(); ro.disconnect();
    AC3.dispose(); for (const o of own) if (o && o.dispose) o.dispose();
    renderer.renderLists.dispose(); renderer.dispose(); renderer.forceContextLoss();
    LOOPS.delete(loopId); window.__AT_LOOPS = LOOPS.size;
  };
  root.__api = { diag: () => ({ calls: renderer.info.render.calls, tris: renderer.info.render.triangles, loops: LOOPS.size }) };
}
