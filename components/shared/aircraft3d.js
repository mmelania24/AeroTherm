// =====================================================================================================
// AEROTHERM — shared 3D aircraft model (main menu hangar, Build Your Aircraft, flight simulator).
// Input: the geometry spec from game/garage.py geometry(): installed parts + livery.  Every part sits at the
// same station (metres aft of the propeller plane) that engine/aircraft.py uses for the centre-of-gravity
// calculation, so what you see is the configuration that is simulated.
// Frame: nose toward -z, up +y, right wing +x.  Propeller plane at z = Z_PROP.
// =====================================================================================================
const AT_Z_PROP = -0.66;
const AT_STATIONS = { motor: 0.06, esc: 0.20, cooling: 0.14, gear: 0.40, htail: 1.10, vtail: 1.12 };
const AT_BAT_POS = { fwd: 0.16, mid: 0.26, aft: 0.36 };
const AT_FUS = { trainer: { L: 1.29, r: 0.075, x_le: 0.30, x_pay: 0.40, wide: 1.0 }, cargo: { L: 1.33, r: 0.098, x_le: 0.32, x_pay: 0.44, wide: 1.18 } };
// how far each part moves in the exploded view (aircraft frame, metres)
const AT_EXPLODE = { fuselage: [0, 0, 0], wing: [0, 0.32, 0], htail: [0, 0.18, 0.28], vtail: [0, 0.34, 0.22], gear: [0, -0.3, 0],
  motor: [0, 0.18, -0.32], propeller: [0, 0, -0.55], battery: [0, 0.42, 0], esc: [0.26, 0.2, 0], cooling: [0, -0.24, 0], payload: [0, -0.4, 0] };

function AT_livCanvas(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; return [c, c.getContext("2d")]; }

// original decal shapes (drawn, not copied from any brand)
function AT_drawDecal(g, kind, cx, cy, R, col, col2) {
  g.save(); g.translate(cx, cy); g.fillStyle = col; g.strokeStyle = col2; g.lineWidth = R * 0.08;
  g.beginPath();
  if (kind === "bolt") { g.moveTo(-0.15 * R, -R); g.lineTo(0.45 * R, -R); g.lineTo(0.05 * R, -0.1 * R); g.lineTo(0.45 * R, -0.1 * R);
    g.lineTo(-0.35 * R, R); g.lineTo(-0.05 * R, 0.15 * R); g.lineTo(-0.45 * R, 0.15 * R); g.closePath(); }
  else if (kind === "star") { for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, r = i % 2 ? R * 0.42 : R; g.lineTo(Math.cos(a) * r, Math.sin(a) * r); } g.closePath(); }
  else if (kind === "cross") { const a = R * 0.32; g.rect(-a, -R, 2 * a, 2 * R); g.rect(-R, -a, 2 * R, 2 * a); }
  else if (kind === "chevron") { for (const dy of [-0.55, 0.15]) { g.moveTo(-R, (dy) * R); g.lineTo(0, (dy + 0.55) * R); g.lineTo(R, dy * R); g.lineTo(R, (dy + 0.3) * R); g.lineTo(0, (dy + 0.85) * R); g.lineTo(-R, (dy + 0.3) * R); g.closePath(); } }
  else if (kind === "ring") { g.arc(0, 0, R, 0, Math.PI * 2); g.arc(0, 0, R * 0.62, 0, Math.PI * 2, true); g.moveTo(R * 0.3, 0); g.arc(0, 0, R * 0.3, 0, Math.PI * 2); }
  else if (kind === "wave") { g.moveTo(-R, 0.2 * R); for (let i = 0; i <= 24; i++) { const x = -R + i * R / 12; g.lineTo(x, -0.15 * R + Math.sin(i / 24 * Math.PI * 3) * 0.35 * R); }
    g.lineTo(R, 0.6 * R); for (let i = 24; i >= 0; i--) { const x = -R + i * R / 12; g.lineTo(x, 0.35 * R + Math.sin(i / 24 * Math.PI * 3) * 0.35 * R); } g.closePath(); }
  g.fill("evenodd"); if (kind !== "none") g.stroke(); g.restore();
}

function AT_buildAircraft(THREE, geo, opts) {
  opts = opts || {};
  const L = Object.assign({ primary: "#e9edf2", secondary: "#1b3a6b", accent: "#38c6f4", stripes: "single", decal: "bolt", name: "", number: "" }, geo.livery || {});
  const disposables = [];
  const track = (o) => { disposables.push(o); return o; };
  const root = new THREE.Group(); root.name = "aircraft";
  const parts = {}, anchors = {}, base = {};
  const fk = (geo.fuselage && geo.fuselage.kind) || "trainer", F = AT_FUS[fk];
  const zN = AT_Z_PROP + 0.03, zOf = (x) => AT_Z_PROP + x;           // station x (m aft of prop plane) -> z
  const wingC = geo.wing ? geo.wing.chord : 0.26, wingS = geo.wing ? geo.wing.span : 1.6;

  // ------------------------------------------------------------------ materials (shared)
  const M = (p) => track(new THREE.MeshStandardMaterial(p));
  const [fc, fg] = AT_livCanvas(512, 512);
  fg.fillStyle = L.primary; fg.fillRect(0, 0, 512, 512);
  // u (x) runs around the fuselage: 0 = belly, 0.25 = right side, 0.5 = top, 0.75 = left side; v (y) runs nose -> tail
  const band = (u0, u1, v0, v1, col) => { fg.fillStyle = col; fg.fillRect(u0 * 512, v0 * 512, (u1 - u0) * 512, (v1 - v0) * 512); };
  if (L.stripes === "single") for (const u of [0.25, 0.75]) { band(u - 0.035, u + 0.035, 0.08, 0.98, L.secondary); band(u + 0.04, u + 0.052, 0.12, 0.98, L.accent); }
  if (L.stripes === "twin") for (const du of [-0.045, 0.045]) band(0.5 + du - 0.018, 0.5 + du + 0.018, 0.0, 1.0, L.secondary);
  if (L.stripes === "chevron") { fg.fillStyle = L.secondary; for (const u0 of [0, 0.5]) { fg.beginPath(); fg.moveTo((u0) * 512, 0); fg.lineTo((u0 + 0.25) * 512, 0.32 * 512); fg.lineTo((u0 + 0.5) * 512, 0); fg.lineTo((u0 + 0.5) * 512, 0.1 * 512); fg.lineTo((u0 + 0.25) * 512, 0.42 * 512); fg.lineTo(u0 * 512, 0.1 * 512); fg.fill(); } }
  band(0, 1, 0, 0.035, L.secondary);                              // nose ring
  const fusTex = track(new THREE.CanvasTexture(fc)); fusTex.colorSpace = THREE.SRGBColorSpace; fusTex.anisotropy = 4;
  const skin = M({ map: fusTex, metalness: 0.25, roughness: 0.42 });
  const skinFlat = M({ color: L.primary, metalness: 0.25, roughness: 0.42 });
  const second = M({ color: L.secondary, metalness: 0.3, roughness: 0.4 });
  const accent = M({ color: L.accent, metalness: 0.3, roughness: 0.35 });
  const dark = M({ color: 0x1d2128, metalness: 0.4, roughness: 0.55 });
  const metal = M({ color: 0xa9b3bd, metalness: 0.85, roughness: 0.28 });
  const glass = M({ color: 0x0d2236, metalness: 0.9, roughness: 0.08 });
  const rubber = M({ color: 0x111316, metalness: 0.0, roughness: 0.9 });
  const skinMats = [skin, skinFlat, second, accent, glass];          // see-through in Thermal Vision / X-Ray
  const comps = {};

  // ------------------------------------------------------------------ airfoil helper (12 % thick cambered section)
  function airfoilShape(c, t) {
    const s = new THREE.Shape(), N = 14, up = [], lo = [];
    for (let i = 0; i <= N; i++) {
      const x = (1 - Math.cos(Math.PI * i / N)) / 2, yt = 5 * t * (0.2969 * Math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x ** 3 - 0.1036 * x ** 4);
      const yc = 0.02 * (x < 0.4 ? (2 * 0.4 * x - x * x) / 0.16 : ((1 - 0.8) + 2 * 0.4 * x - x * x) / 0.36);
      up.push([x * c, (yc + yt) * c]); lo.push([x * c, (yc - yt) * c]);
    }
    s.moveTo(up[0][0], up[0][1]); for (let i = 1; i <= N; i++) s.lineTo(up[i][0], up[i][1]);
    for (let i = N; i >= 0; i--) s.lineTo(lo[i][0], lo[i][1]);
    return s;
  }
  // a lifting surface: chordwise along +z (LE at z=0), spanwise along +x from 0 to span
  function surface(c, span, t, taper) {
    const g = new THREE.ExtrudeGeometry(airfoilShape(c, t), { depth: span, bevelEnabled: false, steps: 1 });
    g.rotateY(-Math.PI / 2); g.scale(-1, 1, 1);                     // span -> +x, chord -> +z
    if (taper && taper !== 1) {                                      // linear taper toward the tip (LE straight)
      const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const f = 1 - (1 - taper) * (p.getX(i) / span); p.setZ(i, p.getZ(i) * f); p.setY(i, p.getY(i) * f); }
      g.computeVertexNormals();
    }
    return track(g);
  }
  const slot = (name) => { const g = new THREE.Group(); g.name = name; root.add(g); parts[name] = g; return g; };

  // ------------------------------------------------------------------ anchors (attach points) — always defined
  function fusR(z) {                                                   // fuselage radius at z (same profile as the lathe)
    const t = Math.min(1, Math.max(0, (z - zN) / F.L));
    if (t < 0.06) return F.r * (0.55 + 0.45 * Math.sin(t / 0.06 * Math.PI / 2));
    if (t < 0.42 || (fk === "cargo" && t < 0.6)) return F.r;
    return F.r * (1 - 0.78 * ((t - 0.42) / 0.58) ** 1.1);
  }
  const zLE = zOf(F.x_le), batZ = zOf(AT_BAT_POS[geo.battery_pos] || 0.26);
  const zH = zOf(AT_STATIONS.htail) + 0.05, zV = zOf(AT_STATIONS.vtail);
  Object.assign(anchors, {
    fuselage: [0, 0, 0], wing: [0, fusR(zLE + wingC / 2) * 0.92, zLE + wingC / 2], htail: [0, fusR(zH) * 0.2, zH],
    vtail: [0, fusR(zV) * 0.8, zV], gear: [0, -F.r - 0.06, zOf(AT_STATIONS.gear)], motor: [0, 0, zOf(AT_STATIONS.motor)],
    propeller: [0, 0, AT_Z_PROP - 0.01], battery: [0, -0.005, batZ], esc: [0, -0.012, zOf(AT_STATIONS.esc)],
    cooling: [0, -F.r * 0.92, zOf(AT_STATIONS.cooling)], payload: [0, -0.01, zOf(F.x_pay)],
  });

  // ------------------------------------------------------------------ fuselage (+ canopy, decal planes)
  if (geo.fuselage) {
    const g = slot("fuselage"), pts = [], N = 28;
    for (let i = 0; i <= N; i++) {
      const t = i / N;
      let r = t < 0.06 ? F.r * (0.55 + 0.45 * Math.sin(t / 0.06 * Math.PI / 2)) : t < 0.42 ? F.r : F.r * (1 - 0.78 * ((t - 0.42) / 0.58) ** 1.1);
      if (fk === "cargo" && t > 0.06 && t < 0.6) r = F.r;
      pts.push(new THREE.Vector2(Math.max(r, 0.004), zN + t * F.L));
    }
    pts.unshift(new THREE.Vector2(0.0001, zN)); pts.push(new THREE.Vector2(0.0001, zN + F.L));
    const lg = track(new THREE.LatheGeometry(pts, 32)); lg.rotateX(Math.PI / 2);
    const body = new THREE.Mesh(lg, skin); body.scale.x = F.wide; g.add(body);
    const can = new THREE.Mesh(track(new THREE.SphereGeometry(1, 20, 12, 0, Math.PI * 2, 0, Math.PI / 2)), glass);
    can.scale.set(F.r * 0.62 * F.wide, F.r * 0.55, 0.16); can.position.set(0, F.r * 0.78, zOf(0.30)); g.add(can);
    // name on both sides (alpha-tested plane: no transparent sorting cost)
    if (L.name) {
      const [nc, ng] = AT_livCanvas(512, 96); ng.font = "bold 58px Inter, Segoe UI, sans-serif"; ng.textAlign = "center"; ng.textBaseline = "middle";
      ng.lineWidth = 8; ng.strokeStyle = L.secondary; ng.strokeText(L.name.slice(0, 18), 256, 50); ng.fillStyle = "#ffffff"; ng.fillText(L.name.slice(0, 18), 256, 50);
      const nt = track(new THREE.CanvasTexture(nc)); nt.colorSpace = THREE.SRGBColorSpace;
      const nm = track(new THREE.MeshBasicMaterial({ map: nt, alphaTest: 0.4 }));
      for (const sx of [1, -1]) { const pl = new THREE.Mesh(track(new THREE.PlaneGeometry(0.32, 0.06)), nm);
        pl.rotation.y = sx * Math.PI / 2; pl.position.set(sx * (F.r * F.wide * 0.97 + 0.004), -F.r * 0.3, zOf(0.62)); g.add(pl); }
      skinMats.push(nm);
    }
  }
  // ------------------------------------------------------------------ wing (two dihedral halves + accent tips)
  if (geo.wing) {
    const g = slot("wing"), half = geo.wing.span / 2, c = geo.wing.chord; g.position.set(...anchors.wing);
    for (const sx of [1, -1]) {
      const m = new THREE.Mesh(surface(c, half, 0.12, 0.72), skinFlat);
      m.scale.x = sx; m.rotation.z = sx * 0.05; m.position.set(0, 0, -c / 2); g.add(m);
      const tip = new THREE.Mesh(track(new THREE.BoxGeometry(0.025, 0.02, c * 0.72)), accent); tip.position.set(sx * (half - 0.01), half * 0.05 + 0.005, -c / 2 + c * 0.36); g.add(tip);
      const ail = new THREE.Mesh(track(new THREE.BoxGeometry(half * 0.42, 0.004, c * 0.2)), second);
      ail.position.set(sx * half * 0.68, half * 0.68 * 0.05 + 0.012, c * 0.21); g.add(ail);
    }
  }
  if (geo.htail) {
    const g = slot("htail"), hc = wingC * 0.62, hs = wingS * 0.18; g.position.set(...anchors.htail);
    for (const sx of [1, -1]) { const m = new THREE.Mesh(surface(hc, hs, 0.09, 0.75), skinFlat); m.scale.x = sx; m.position.set(0, 0, -hc / 2); g.add(m);
      const el = new THREE.Mesh(track(new THREE.BoxGeometry(hs * 0.85, 0.004, hc * 0.28)), second); el.position.set(sx * hs * 0.47, 0.008, hc * 0.3); g.add(el); }
  }
  if (geo.vtail) {
    const g = slot("vtail"), h = 0.21, c0 = wingC * 0.72; g.position.set(...anchors.vtail);
    const sh = new THREE.Shape(); sh.moveTo(0, 0); sh.lineTo(c0, 0); sh.lineTo(c0 * 0.98, h); sh.lineTo(c0 * 0.55, h); sh.closePath();
    const vg = track(new THREE.ExtrudeGeometry(sh, { depth: 0.012, bevelEnabled: false })); vg.translate(-c0 * 0.4, 0, -0.006); vg.rotateY(-Math.PI / 2);
    const fin = new THREE.Mesh(vg, second); g.add(fin);
    // tail art: decal + ID number on both sides
    const [tc, tg] = AT_livCanvas(256, 256);
    if (L.decal && L.decal !== "none") AT_drawDecal(tg, L.decal, 150, 90, 56, L.accent, "#ffffff");
    tg.font = "bold 44px Menlo, Consolas, monospace"; tg.textAlign = "center"; tg.fillStyle = "#ffffff"; tg.strokeStyle = "#000"; tg.lineWidth = 5;
    if (L.number) { tg.strokeText(L.number.slice(0, 8), 135, 205); tg.fillText(L.number.slice(0, 8), 135, 205); }
    const tt = track(new THREE.CanvasTexture(tc)); tt.colorSpace = THREE.SRGBColorSpace;
    const tm = track(new THREE.MeshBasicMaterial({ map: tt, alphaTest: 0.35 }));
    for (const sx of [1, -1]) { const pl = new THREE.Mesh(track(new THREE.PlaneGeometry(c0 * 0.78, h * 0.78)), tm);
      pl.rotation.y = sx * Math.PI / 2; pl.position.set(sx * 0.0075, h * 0.45, c0 * 0.05); g.add(pl); }
    skinMats.push(tm);
  }
  // ------------------------------------------------------------------ landing gear
  const gearDown = new THREE.Group();
  if (geo.gear) {
    const g = slot("gear"); g.add(gearDown);
    const yb = -F.r;
    const wheel = (x, y, z, r) => { const w = new THREE.Mesh(track(new THREE.CylinderGeometry(r, r, 0.018, 18)), rubber); w.rotation.z = Math.PI / 2; w.position.set(x, y, z); gearDown.add(w);
      const hub = new THREE.Mesh(track(new THREE.CylinderGeometry(r * 0.45, r * 0.45, 0.02, 12)), metal); hub.rotation.z = Math.PI / 2; hub.position.set(x, y, z); gearDown.add(hub); };
    if (geo.gear.kind === "skid") {
      const sk = new THREE.Mesh(track(new THREE.BoxGeometry(0.04, 0.016, 0.62)), dark); sk.position.set(0, yb - 0.012, -0.12); gearDown.add(sk);
    } else {
      const zM = zOf(AT_STATIONS.gear), zNg = zOf(0.10), h = 0.11, thin = geo.gear.kind === "retract" ? 0.005 : 0.007;
      for (const sx of [1, -1]) { const st = new THREE.Mesh(track(new THREE.CylinderGeometry(thin, thin, h + 0.03)), metal); st.position.set(sx * 0.12, yb - h / 2, zM); st.rotation.z = sx * 0.45; gearDown.add(st); wheel(sx * 0.16, yb - h, zM, 0.036); }
      const ns = new THREE.Mesh(track(new THREE.CylinderGeometry(thin, thin, h)), metal); ns.position.set(0, yb - h / 2 + 0.01, zNg); gearDown.add(ns); wheel(0, yb - h, zNg, 0.03);
    }
  }
  // ------------------------------------------------------------------ drivetrain + internal components (thermal targets)
  if (geo.motor) {
    const g = slot("motor"), r = 0.022 + 0.00003 * geo.motor.P, l = 0.045 + 0.00004 * geo.motor.P;
    const can = M({ color: 0x9aa3ad, metalness: 0.75, roughness: 0.3, emissive: 0x000000 });
    const m = new THREE.Mesh(track(new THREE.CylinderGeometry(r, r, l, 24)), can); m.rotation.x = Math.PI / 2; m.position.z = zOf(AT_STATIONS.motor); g.add(m);
    for (let i = 0; i < 6; i++) { const f = new THREE.Mesh(track(new THREE.BoxGeometry(0.004, r * 2.02, l * 0.8)), metal); f.rotation.z = i * Math.PI / 6; f.position.z = m.position.z; g.add(f); }
    m.userData.comp = "motor"; comps.motor = m;
  }
  if (geo.battery) {
    const g = slot("battery"), k = Math.cbrt(geo.battery.mass / 0.36);
    const mat = M({ color: 0x2c4a6e, metalness: 0.3, roughness: 0.6, emissive: 0x000000 });
    const m = new THREE.Mesh(track(new THREE.BoxGeometry(0.07 * k, 0.045 * k, 0.14 * k)), mat); m.position.set(0, -0.005, batZ); g.add(m);
    const lab = new THREE.Mesh(track(new THREE.BoxGeometry(0.071 * k, 0.012, 0.1 * k)), accent); lab.position.set(0, -0.005 + 0.017 * k, batZ); g.add(lab);
    m.userData.comp = "battery"; comps.battery = m;
  }
  if (geo.esc) {
    const g = slot("esc"), big = geo.esc.I >= 80;
    const mat = M({ color: 0x334c66, metalness: 0.4, roughness: 0.5, emissive: 0x000000 });
    const m = new THREE.Mesh(track(new THREE.BoxGeometry(0.05, 0.02, 0.06 + 0.0004 * geo.esc.I)), mat); m.position.set(0, -0.012, zOf(AT_STATIONS.esc)); g.add(m);
    for (let i = -2; i <= 2; i++) { const f = new THREE.Mesh(track(new THREE.BoxGeometry(0.004, big ? 0.018 : 0.01, 0.05)), metal); f.position.set(i * 0.009, 0.004, zOf(AT_STATIONS.esc)); g.add(f); }
    m.userData.comp = "esc"; comps.esc = m;
  }
  const prop = new THREE.Group(); prop.position.set(0, 0, AT_Z_PROP - 0.01);
  let disk = null;
  if (geo.propeller) {
    const g = slot("propeller"); g.add(prop);
    const D = geo.propeller.D, bm = M({ color: 0x1a1c20, metalness: 0.2, roughness: 0.5 });
    for (const s of [1, -1]) { const b = new THREE.Mesh(track(new THREE.BoxGeometry(D / 2, 0.022, 0.006)), bm); b.position.x = s * D / 4; b.rotation.x = s * 0.35; prop.add(b); }
    const spin = new THREE.Mesh(track(new THREE.ConeGeometry(0.028, 0.06, 20)), accent); spin.rotation.x = -Math.PI / 2; spin.position.z = -0.025; prop.add(spin);
    disk = new THREE.Mesh(track(new THREE.CircleGeometry(D / 2, 40)), track(new THREE.MeshBasicMaterial({ color: 0x9fb3c8, transparent: true, opacity: 0.0, side: THREE.DoubleSide, depthWrite: false })));
    prop.add(disk);
  }
  if (geo.cooling && geo.cooling.kind !== "none") {
    const g = slot("cooling"), duct = geo.cooling.kind === "duct", z = zOf(AT_STATIONS.cooling);
    const sc = new THREE.Mesh(track(new THREE.BoxGeometry(duct ? 0.06 : 0.045, 0.022, duct ? 0.16 : 0.11)), second);
    sc.position.set(0, -F.r * 0.92, z + 0.03); sc.rotation.x = 0.12; g.add(sc);
    const mouth = new THREE.Mesh(track(new THREE.BoxGeometry(duct ? 0.05 : 0.036, 0.012, 0.01)), dark); mouth.position.set(0, -F.r * 0.92 - 0.004, z - (duct ? 0.05 : 0.025)); g.add(mouth);
    if (duct) for (let i = -2; i <= 2; i++) { const f = new THREE.Mesh(track(new THREE.BoxGeometry(0.003, 0.02, 0.06)), metal); f.position.set(i * 0.01, -F.r * 0.6, zOf(AT_STATIONS.esc)); g.add(f); }
  }
  if (geo.payload > 0 && geo.fuselage) {
    const g = slot("payload"), k = Math.cbrt(Math.max(geo.payload, 0.1) / 1.0);
    const box = new THREE.Mesh(track(new THREE.BoxGeometry(0.08 * k, 0.06 * k, 0.11 * k)), M({ color: L.decal === "cross" ? 0xf2f2f2 : 0x8a6a3a, metalness: 0.1, roughness: 0.8 }));
    box.position.set(0, -0.01, zOf(F.x_pay)); g.add(box);
    if (L.decal === "cross") { const cr = new THREE.Mesh(track(new THREE.BoxGeometry(0.081 * k, 0.012, 0.03)), M({ color: 0xd7263d })); cr.position.copy(box.position); cr.position.y += 0.031 * k; g.add(cr); }
  }
  for (const k in parts) base[k] = parts[k].position.clone();

  // ------------------------------------------------------------------ behaviour
  let ghost = false;
  function setGhost(on, opacity) {
    if (on === ghost) return; ghost = on;
    for (const m of skinMats) { m.transparent = on; m.opacity = on ? (opacity || 0.14) : 1; m.depthWrite = !on; m.needsUpdate = true; }
    if (parts.gear) gearDown.traverse((o) => { if (o.material) { o.material.transparent = on; o.material.opacity = on ? 0.3 : 1; o.material.needsUpdate = true; } });
  }
  function setExplode(f) { for (const k in parts) { const o = AT_EXPLODE[k] || [0, 0, 0]; parts[k].position.set(base[k].x + o[0] * f, base[k].y + o[1] * f, base[k].z + o[2] * f); } }
  function setGear(down) { gearDown.visible = down; }
  function dispose() { for (const d of disposables) if (d && d.dispose) d.dispose(); }
  // lowest point of the airframe in the model frame (wheels / skid / belly) — used to sit the aircraft on the ground
  const groundY = geo.gear ? (geo.gear.kind === "skid" ? -F.r - 0.02 : -F.r - 0.11 - 0.036) : -F.r;
  return { group: root, parts, anchors, comps, prop, disk, skinMats, setGhost, setExplode, setGear, dispose, fus: F, zOf, fusR, groundY };
}
