// =====================================================================================================
// AEROTHERM — Build Your Aircraft: character-creator style assembly (Three.js + the shared aircraft model).
// Left: illustrated inventory.  Centre: 3D platform with glowing attach points, drag-and-drop / Install,
// animated snap, exploded and see-through views.  Right: live statistics from the Python engine.
// The browser never computes performance: every number and every delta arrives from engine/aircraft.py
// (game/garage.py).  Installing a part updates the 3D model at once and sends the change to Python.
// =====================================================================================================
const BCSS = `
.bd{display:grid;grid-template-columns:300px minmax(380px,1fr) 300px;gap:10px;height:720px;font-family:Inter,'Segoe UI',system-ui,sans-serif;
  color:#e8eef6;user-select:none}
.bd *{box-sizing:border-box}
.bd .pane{background:linear-gradient(180deg,rgba(18,29,48,.97),rgba(10,17,30,.97));border:1px solid rgba(56,198,244,.22);border-radius:12px;overflow:hidden;display:flex;flex-direction:column}
.bd .ph{padding:10px 12px 6px;font-size:11px;letter-spacing:.16em;color:#38c6f4;font-weight:800;text-transform:uppercase}
.bd .tabs{display:flex;gap:4px;padding:0 10px 8px;flex-wrap:wrap}
.bd .tabs button{flex:1;background:#0f1a2c;border:1px solid rgba(56,198,244,.25);color:#cfe3f3;border-radius:6px;padding:6px 4px;font-size:12px;cursor:pointer}
.bd .tabs button.on{background:#0f4a66;border-color:#38c6f4;color:#fff}
.bd .inv{flex:1;overflow-y:auto;padding:0 10px 10px}
.bd .cat{font-size:11px;letter-spacing:.12em;color:#8ea6bd;margin:10px 2px 5px;text-transform:uppercase;display:flex;justify-content:space-between}
.bd .cat i{font-style:normal;color:#ffb020}
.bd .card{display:flex;gap:9px;align-items:center;background:#0e192a;border:1px solid rgba(56,198,244,.16);border-radius:9px;padding:7px 8px;margin-bottom:6px;cursor:grab}
.bd .card:hover{border-color:#38c6f4}.bd .card.sel{border-color:#ffb020;box-shadow:0 0 0 1px #ffb020 inset}
.bd .card.inst{background:#0d2234}
.bd .card svg{flex:none;width:46px;height:38px}
.bd .card .t{font-size:13px;font-weight:650;color:#fff;line-height:1.2}
.bd .card .s{font-size:11px;color:#9fb3c8;line-height:1.3;margin-top:2px}
.bd .card .b{margin-left:auto;font-size:10px;padding:2px 6px;border-radius:4px;border:1px solid #5dff9b;color:#5dff9b;white-space:nowrap}
.bd .detail{border-top:1px solid rgba(56,198,244,.2);padding:9px 11px;max-height:330px;overflow-y:auto;background:rgba(6,12,22,.6)}
.bd .detail h4{margin:0 0 4px;font-size:14px;color:#fff}.bd .detail p{margin:3px 0;font-size:12px;color:#c3d2e0;line-height:1.4}
.bd .detail .lb{color:#38c6f4;font-size:10px;letter-spacing:.12em;text-transform:uppercase;font-weight:700}
.bd .dl{display:flex;justify-content:space-between;font-size:12px;padding:2px 0}
.bd .up{color:#5dff9b}.bd .dn{color:#ff6b6b}.bd .fl{color:#9fb3c8}
.bd .btn{background:#0f4a66;border:1px solid #38c6f4;color:#fff;border-radius:7px;padding:7px 10px;font-size:13px;font-weight:650;cursor:pointer;width:100%;margin-top:6px}
.bd .btn.sec{background:transparent;color:#cfe3f3;border-color:rgba(56,198,244,.4)}
.bd .btn.warn{background:transparent;border-color:#ff6b6b;color:#ffb3b3}
.bd .btn:disabled{opacity:.45;cursor:default}
.bd .note{font-size:11.5px;color:#ffcf7a;margin-top:4px}
.bd .view{position:relative;border-radius:12px;overflow:hidden;border:1px solid rgba(56,198,244,.22);background:#060b14}
.bd .view canvas{position:absolute;inset:0;width:100%;height:100%;cursor:grab;touch-action:none}
.bd .view.drop{box-shadow:0 0 0 2px #ffb020 inset}
.bd .vt{position:absolute;left:12px;right:12px;top:10px;display:flex;align-items:center;gap:10px;pointer-events:none}
.bd .prog{flex:1;height:8px;background:#1b2638;border-radius:4px;overflow:hidden}.bd .prog i{display:block;height:100%;background:linear-gradient(90deg,#38c6f4,#5dff9b)}
.bd .vt span{font-size:12px;color:#dfeaf5;white-space:nowrap}
.bd .tools{position:absolute;left:12px;bottom:12px;display:flex;gap:6px;flex-wrap:wrap}
.bd .tools button{background:rgba(10,20,36,.9);border:1px solid rgba(56,198,244,.35);color:#dff3ff;border-radius:6px;padding:5px 9px;font-size:12px;cursor:pointer}
.bd .tools button.on{background:#0f4a66;border-color:#38c6f4}
.bd .toast{position:absolute;left:50%;top:44px;transform:translateX(-50%);background:rgba(6,12,24,.94);border:1px solid #5dff9b;border-radius:9px;
  padding:8px 14px;font-size:13px;max-width:80%;text-align:center;display:none;line-height:1.4}
.bd .hint{position:absolute;right:12px;bottom:52px;font-size:11px;color:#7f93a8;text-align:right;pointer-events:none}
.bd .empty{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);text-align:center;color:#9fb3c8;font-size:14px;pointer-events:none;line-height:1.5}
.bd .empty b{color:#fff;font-size:17px}
.bd .stats{flex:1;overflow-y:auto;padding:4px 12px 12px}
.bd .nm{font-size:19px;font-weight:750;color:#fff}.bd .idn{font:12px Menlo,monospace;color:#38c6f4;letter-spacing:.1em}
.bd .row{display:flex;justify-content:space-between;gap:8px;font-size:13px;padding:5px 0;border-bottom:1px solid rgba(56,198,244,.09)}
.bd .row span{color:#a9bccf}.bd .row b{color:#fff;font-variant-numeric:tabular-nums;text-align:right}
.bd .cgbar{position:relative;height:10px;border-radius:5px;background:#1b2638;margin:4px 0 2px}
.bd .cgbar .ok{position:absolute;top:0;bottom:0;background:rgba(93,255,155,.25);border-left:1px solid #5dff9b;border-right:1px solid #5dff9b}
.bd .cgbar .mk{position:absolute;top:-3px;width:4px;height:16px;border-radius:2px;background:#ffb020}
.bd .chk{font-size:12px;padding:3px 0;display:flex;gap:6px;line-height:1.35}.bd .chk b{flex:none}
.bd .chg{margin-top:8px;border:1px solid rgba(201,160,255,.45);border-radius:9px;padding:8px 10px;background:rgba(201,160,255,.06)}
.bd .chg .lb{color:#c9a0ff;font-size:10px;letter-spacing:.14em;font-weight:800}
.bd .sw{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 8px}
.bd .sw button{width:30px;height:30px;border-radius:7px;border:2px solid rgba(255,255,255,.15);cursor:pointer;position:relative}
.bd .sw button.on{border-color:#fff;box-shadow:0 0 0 2px #38c6f4}
.bd .sw button.lock{opacity:.35;cursor:not-allowed}
.bd .chips{display:flex;flex-wrap:wrap;gap:5px;margin:4px 0 8px}
.bd .chips button{background:#0f1a2c;border:1px solid rgba(56,198,244,.3);color:#dfeaf5;border-radius:6px;padding:4px 8px;font-size:12px;cursor:pointer}
.bd .chips button.on{background:#0f4a66;border-color:#38c6f4}.bd .chips button.lock{opacity:.4;cursor:not-allowed}
.bd input[type=text]{width:100%;background:#0b1524;border:1px solid rgba(56,198,244,.35);color:#fff;border-radius:6px;padding:6px 8px;font-size:13px}
.bd input[type=range]{width:100%}
@media (max-width:1100px){.bd{grid-template-columns:260px 1fr;height:auto}.bd .view{height:480px}.bd .pane.right{grid-column:1 / span 2}}
`;
const B_ICON = {   // original line-art illustrations (scaled by the part's main dimension)
  fuselage: (k) => `<path d="M6 19 Q10 ${14 - 3 * k} 22 ${14 - 2 * k} L40 17 L44 19 L40 21 L22 ${24 + 2 * k} Q10 ${24 + 3 * k} 6 19Z" fill="#cfe3f3" opacity=".9"/><ellipse cx="17" cy="${16 - 2 * k}" rx="5" ry="2.2" fill="#0d2236"/>`,
  wing: (k) => `<path d="M${23 - 18 * k} 22 L23 15 L${23 + 18 * k} 22 L${23 + 18 * k} 24 L23 21 L${23 - 18 * k} 24Z" fill="#cfe3f3"/>`,
  htail: () => `<path d="M10 22 L23 17 L36 22 L36 24 L23 21 L10 24Z" fill="#cfe3f3"/>`,
  vtail: () => `<path d="M16 30 L32 30 L30 8 L24 8Z" fill="#7fb8e6"/>`,
  gear: (k) => k > 1.5 ? `<rect x="6" y="22" width="34" height="4" rx="2" fill="#9fb3c8"/>` : `<path d="M14 8 L20 24 M32 8 L26 24" stroke="#9fb3c8" stroke-width="2"/><circle cx="20" cy="28" r="5" fill="#222" stroke="#9fb3c8"/><circle cx="26" cy="28" r="5" fill="#222" stroke="#9fb3c8"/>`,
  motor: (k) => `<rect x="${14 - 3 * k}" y="${11 - 2 * k}" width="${18 + 6 * k}" height="${16 + 4 * k}" rx="4" fill="#a9b3bd"/>${[0, 1, 2, 3].map(i => `<line x1="${17 + i * 4}" y1="${12 - 2 * k}" x2="${17 + i * 4}" y2="${26 + 2 * k}" stroke="#5e6b7a"/>`).join("")}<rect x="32" y="17" width="9" height="4" fill="#5e6b7a"/>`,
  propeller: (k) => `<g transform="translate(23 19)"><ellipse rx="${8 + 10 * k}" ry="3.2" fill="#2a2e35" stroke="#9fb3c8"/><circle r="3" fill="#38c6f4"/></g>`,
  battery: (k) => `<rect x="${12 - 4 * k}" y="${11 - 2 * k}" width="${22 + 8 * k}" height="${16 + 4 * k}" rx="3" fill="#2c4a6e" stroke="#38c6f4"/><text x="23" y="23" font-size="9" fill="#fff" text-anchor="middle" font-family="sans-serif">${k > 1.2 ? "6S" : k > 0.9 ? "4S" : "3S"}</text>`,
  esc: (k) => `<rect x="10" y="15" width="26" height="12" rx="2" fill="#334c66" stroke="#9fb3c8"/>${[0, 1, 2, 3, 4].map(i => `<rect x="${12 + i * 5}" y="${15 - 4 * k}" width="2" height="${4 * k}" fill="#a9b3bd"/>`).join("")}`,
  cooling: (k) => k < 0.1 ? `<path d="M8 19 H38" stroke="#5e6b7a" stroke-dasharray="3 3"/><text x="23" y="30" font-size="8" fill="#9fb3c8" text-anchor="middle" font-family="sans-serif">sealed</text>` :
    `<path d="M8 24 L20 ${24 - 8 * k} L38 ${24 - 8 * k} L38 26 L8 26Z" fill="#7fb8e6"/>${[0, 1, 2].map(i => `<path d="M${4 + i * 3} ${12 + i * 3} H${14 + i * 3}" stroke="#6ec8ff"/>`).join("")}`,
};
const B_SLOT_LABEL = { fuselage: "Fuselage", wing: "Wings", htail: "Horizontal tail", vtail: "Vertical tail", gear: "Landing gear", motor: "Motor",
  battery: "Battery", propeller: "Propeller", esc: "ESC (speed controller)", cooling: "Cooling", payload: "Payload" };
const B_TABS = [["Airframe", ["fuselage", "wing", "htail", "vtail", "gear"]], ["Power", ["motor", "battery", "propeller", "esc"]],
  ["Systems", ["cooling", "payload"]], ["Paint", []]];

export default function (component) {
  const { data, setStateValue, parentElement } = component;
  let root = parentElement.querySelector(".bd");
  if (!root) {
    const st = document.createElement("style"); st.textContent = BCSS; parentElement.appendChild(st);
    root = document.createElement("div"); root.className = "bd"; parentElement.appendChild(root);
    root.__s = { n: 0 };
  }
  const S = root.__s;
  const cleanup = () => setTimeout(() => { if (!root.isConnected && S.dispose) { S.dispose(); S.aid = null; } }, 250);
  if (!data || !data.cards) return cleanup;
  S.data = data; S.send = setStateValue;
  if (S.aid !== data.aid || !S.ready) {                 // new aircraft in the hangar: (re)build the whole UI
    S.aid = data.aid;
    const base = window.location.href.split("?")[0].split("#")[0].replace(/[^/]*$/, "");
    import(new URL("app/static/vendor/three.module.min.js", base).href).then((THREE) => {
      if (S.dispose) S.dispose();
      if (!root.isConnected || S.aid !== data.aid) return;
      startBuilder(THREE, root, S);
    });
  } else if (S.update) S.update(data);                  // same aircraft: refresh stats / deltas, keep the 3D view
  return cleanup;
}

function startBuilder(THREE, root, S) {
  let D = S.data;
  const f = (v, d = 1) => (v === null || v === undefined || !isFinite(v)) ? "—" : (+v).toFixed(d);
  root.innerHTML = `
    <div class="pane left"><div class="ph">Inventory</div><div class="tabs"></div><div class="inv"></div><div class="detail" style="display:none"></div></div>
    <div class="view"><canvas></canvas>
      <div class="vt"><div class="prog"><i></i></div><span class="pt"></span></div>
      <div class="empty"></div><div class="toast"></div>
      <div class="tools"><button data-t="explode">Exploded view</button><button data-t="xray">See-through</button><button data-t="spin">Turntable</button>
        <button data-t="zin">Zoom +</button><button data-t="zout">Zoom −</button><button data-t="reset">Reset view</button></div>
      <div class="hint">Drag to rotate · scroll to zoom<br>Drag a part onto the platform, or press Install<br>Click an installed part to remove or replace it</div></div>
    <div class="pane right"><div class="ph">Your aircraft</div><div class="stats"></div></div>`;
  const $ = (q) => root.querySelector(q);
  const canvas = $(".view canvas"), view = $(".view");
  const AC = new AbortController(), sig = { signal: AC.signal };
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5)); renderer.toneMapping = THREE.ACESFilmicToneMapping;
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x070c15); scene.fog = new THREE.Fog(0x070c15, 7, 18);
  const camera = new THREE.PerspectiveCamera(34, 1, 0.03, 50);
  const own = [], T = (o) => { own.push(o); return o; };
  scene.add(new THREE.HemisphereLight(0xcfe3ff, 0x1a1f28, 0.8));
  const kl = new THREE.DirectionalLight(0xffffff, 2.0); kl.position.set(3, 5, 4); scene.add(kl);
  const rl = new THREE.DirectionalLight(0x38c6f4, 1.0); rl.position.set(-4, 2.5, -5); scene.add(rl);
  const floor = new THREE.Mesh(T(new THREE.CircleGeometry(12, 64)), T(new THREE.MeshStandardMaterial({ color: 0x0f1724, metalness: 0.5, roughness: 0.45 })));
  floor.rotation.x = -Math.PI / 2; scene.add(floor);
  const grid = new THREE.GridHelper(16, 40, 0x1f6f99, 0x132036); grid.material.transparent = true; grid.material.opacity = 0.35; grid.position.y = 0.002; scene.add(grid); own.push(grid.geometry, grid.material);
  const table = new THREE.Group(); scene.add(table);
  const disc = new THREE.Mesh(T(new THREE.CylinderGeometry(1.15, 1.2, 0.06, 64)), T(new THREE.MeshStandardMaterial({ color: 0x1a2536, metalness: 0.85, roughness: 0.25 })));
  disc.position.y = 0.03; table.add(disc);
  const ring = new THREE.Mesh(T(new THREE.TorusGeometry(1.18, 0.01, 8, 96)), T(new THREE.MeshBasicMaterial({ color: 0x38c6f4 }))); ring.rotation.x = Math.PI / 2; ring.position.y = 0.062; table.add(ring);
  const holder = new THREE.Group(); holder.position.y = 0.3; table.add(holder);

  // ---------------------------------------------------------------- aircraft model (rebuilt on every change: ~60 meshes, cheap)
  let geo = JSON.parse(JSON.stringify(D.geo)), model = null, anchorsG = new THREE.Group(), preview = null;
  holder.add(anchorsG);
  const anchorGeo = T(new THREE.TorusGeometry(0.045, 0.008, 8, 32)), dotGeo = T(new THREE.SphereGeometry(0.018, 12, 8));
  const beamGeo = T(new THREE.CylinderGeometry(0.004, 0.004, 0.5, 6));
  const aMat = T(new THREE.MeshBasicMaterial({ color: 0x38c6f4, transparent: true, opacity: 0.85, depthTest: false }));
  const aSel = T(new THREE.MeshBasicMaterial({ color: 0xffb020, transparent: true, opacity: 0.95, depthTest: false }));
  const ghostMat = T(new THREE.MeshBasicMaterial({ color: 0xffb020, transparent: true, opacity: 0.35, depthWrite: false }));
  let explode = 0, explodeT = 0, xray = false, spin = false, selSlot = null, selPid = null, hoverSlot = null, snap = null;
  const SLOTS = ["fuselage", "wing", "htail", "vtail", "gear", "motor", "battery", "propeller", "esc", "cooling"];
  function rebuild(animSlot) {
    if (model) { holder.remove(model.group); model.dispose(); }
    model = AT_buildAircraft(THREE, geo, {});
    holder.add(model.group);
    model.setGhost(xray, 0.18); model.setExplode(explode);
    if (model.disk) model.disk.material.opacity = 0;
    if (animSlot && model.parts[animSlot]) snap = { slot: animSlot, t0: performance.now() };
    drawAnchors(); buildPreview();
  }
  function drawAnchors() {
    while (anchorsG.children.length) anchorsG.remove(anchorsG.children[0]);
    const A = model.anchors;
    for (const s of SLOTS) {
      if (geo[s]) continue;
      if (!geo.fuselage && s !== "fuselage") continue;                // empty platform: only the fuselage cradle
      const a = A[s], on = s === (selSlot || hoverSlot);
      const g = new THREE.Group(); g.position.set(a[0], a[1], a[2]); g.userData.slot = s;
      const r = new THREE.Mesh(anchorGeo, on ? aSel : aMat); r.rotation.x = Math.PI / 2; r.renderOrder = 20; g.add(r);
      const d = new THREE.Mesh(dotGeo, on ? aSel : aMat); d.renderOrder = 20; g.add(d);
      if (on) { const b = new THREE.Mesh(beamGeo, aSel); b.position.y = 0.25; b.renderOrder = 20; g.add(b); }
      anchorsG.add(g);
    }
  }
  function buildPreview() {                    // translucent preview of the selected (not yet installed) part at its slot
    if (preview) { holder.remove(preview.group); preview.dispose(); preview = null; }
    if (!selSlot || !selPid || !D.geoParts[selSlot] || (geo[selSlot] && geo[selSlot].id === selPid)) return;
    if (selSlot !== "fuselage" && !geo.fuselage) return;
    const pg = JSON.parse(JSON.stringify(geo)); pg[selSlot] = D.geoParts[selSlot][selPid]; pg.payload = 0;
    preview = AT_buildAircraft(THREE, pg, {});
    for (const k in preview.parts) if (k !== selSlot) preview.parts[k].visible = false;   // keep only the candidate part
    preview.group.traverse((o) => { if (o.isMesh) { o.material = ghostMat; o.renderOrder = 15; } });
    preview.setExplode(explode);
    holder.add(preview.group);
  }

  // ---------------------------------------------------------------- inventory (left)
  let tab = 0;
  const tabsEl = $(".tabs"), invEl = $(".inv"), detEl = $(".detail");
  function renderTabs() { tabsEl.innerHTML = B_TABS.map((t, i) => `<button class="${i === tab ? "on" : ""}" data-i="${i}">${t[0]}</button>`).join(""); }
  tabsEl.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; tab = +b.dataset.i; renderTabs(); renderInv(); }, sig);
  function icon(slot, c) { const k = c.icon_k === undefined ? 1 : c.icon_k; const fn = B_ICON[slot]; return `<svg viewBox="0 0 46 38">${fn ? fn(k) : ""}</svg>`; }
  function renderInv() {
    if (B_TABS[tab][0] === "Paint") { renderPaint(); return; }
    let h = "";
    for (const s of B_TABS[tab][1]) {
      if (s === "payload") { h += payloadBlock(); continue; }
      const req = (D.required || []).includes(s);
      h += `<div class="cat"><span>${B_SLOT_LABEL[s]}</span>${req ? (geo[s] ? "<i style='color:#5dff9b'>✓ installed</i>" : "<i>required</i>") : "<i style='color:#9fb3c8'>optional</i>"}</div>`;
      for (const [pid, c] of Object.entries(D.cards[s] || {})) {
        const inst = geo[s] && geo[s].id === pid;
        h += `<div class="card ${inst ? "inst" : ""} ${selSlot === s && selPid === pid ? "sel" : ""}" draggable="true" data-s="${s}" data-p="${pid}">${icon(s, c)}
          <div><div class="t">${c.name}</div><div class="s">${c.spec}</div></div>${inst ? '<span class="b">✓ ON</span>' : ""}</div>`;
      }
      if (s === "battery") h += `<div class="cat"><span>Battery position (moves the CG)</span></div><div class="chips">${["fwd", "mid", "aft"].map(p =>
        `<button class="${geo.battery_pos === p ? "on" : ""}" data-bpos="${p}">${{ fwd: "Forward", mid: "Middle", aft: "Aft" }[p]}</button>`).join("")}</div>`;
    }
    invEl.innerHTML = h;
  }
  function payloadBlock() {
    const mx = D.payload_max || 0, v = geo.payload || 0;
    return `<div class="cat"><span>Payload</span><i style="color:#9fb3c8">optional</i></div>
      <div class="card" style="cursor:default"><div style="flex:1"><div class="t">Payload in the bay: <b id="payv">${f(v, 2)} kg</b></div>
      <div class="s">${geo.fuselage ? `Bay limit ${f(mx, 1)} kg (${D.fus_name})` : "Install a fuselage first"}</div>
      <input type="range" min="0" max="${mx}" step="0.05" value="${v}" id="payr" ${geo.fuselage ? "" : "disabled"}></div></div>`;
  }
  invEl.addEventListener("click", (e) => {
    const bp = e.target.closest("[data-bpos]"); if (bp) { act({ action: "battery_pos", value: bp.dataset.bpos }); geo.battery_pos = bp.dataset.bpos; rebuild(); renderInv(); return; }
    const c = e.target.closest(".card[data-s]"); if (c) select(c.dataset.s, c.dataset.p);
  }, sig);
  invEl.addEventListener("input", (e) => { if (e.target.id === "payr") { $("#payv").textContent = f(+e.target.value, 2) + " kg"; } }, sig);
  invEl.addEventListener("change", (e) => { if (e.target.id === "payr") { geo.payload = +e.target.value; rebuild(); act({ action: "payload", value: +e.target.value }); } }, sig);
  invEl.addEventListener("dragstart", (e) => { const c = e.target.closest(".card[data-s]"); if (!c) return;
    e.dataTransfer.setData("text/plain", c.dataset.s + "|" + c.dataset.p); e.dataTransfer.effectAllowed = "copy"; select(c.dataset.s, c.dataset.p); }, sig);
  function select(slot, pid) { selSlot = slot; selPid = pid; renderInv(); renderDetail(); drawAnchors(); buildPreview(); }
  function deltaRows(rows) {
    return rows.map(r => { const d = r.delta, g = r.good;
      const cls = g === true ? "up" : g === false ? "dn" : "fl", sym = d === null || d === undefined ? "" : (Math.abs(d) < Math.pow(10, -r.dec) / 2 ? "＝" : (d > 0 ? "▲" : "▼"));
      return `<div class="dl"><span>${r.label}</span><span class="${cls}">${d === null || d === undefined ? "→ " + f(r.after, r.dec) : `${sym} ${d > 0 ? "+" : ""}${f(d, r.dec)}`} ${r.unit}${g === true ? " (better)" : g === false ? " (worse)" : ""}</span></div>`; }).join("");
  }
  function renderDetail() {
    if (!selSlot || !selPid) { detEl.style.display = "none"; return; }
    const c = D.cards[selSlot][selPid], dd = (D.deltas[selSlot] || {})[selPid] || { rows: [] }, inst = geo[selSlot] && geo[selSlot].id === selPid;
    const notes = (D.compat[selSlot] || {})[selPid] || [];
    detEl.style.display = "block";
    detEl.innerHTML = `<h4>${c.name}</h4><div class="lb">Purpose</div><p>${c.purpose}</p><div class="lb">Thermodynamics / effect</div><p>${c.thermo}</p>
      <p><span class="up">+ ${c.pros}</span> · <span class="dn">− ${c.cons}</span></p>
      <div class="lb">${inst ? "Installed now" : "If you install it (recalculated by the engine)"}</div>${inst ? "<p>This part is installed. Remove it, or pick another part in this category to replace it.</p>" : (deltaRows(dd.rows) || "<p>Numbers appear once the aircraft is complete.</p>")}
      ${notes.map(n => `<div class="note">⚠ ${n}</div>`).join("")}
      ${inst ? `<button class="btn warn" data-rm="${selSlot}">Remove ${B_SLOT_LABEL[selSlot].toLowerCase()}</button>` :
        `<button class="btn" data-in="1">${geo[selSlot] ? "Replace with this part" : "Install"}</button>`}`;
  }
  detEl.addEventListener("click", (e) => {
    if (e.target.closest("[data-in]")) install(selSlot, selPid);
    const rm = e.target.closest("[data-rm]"); if (rm) remove(rm.dataset.rm);
  }, sig);
  function install(slot, pid) {
    if (!D.geoParts[slot] || !D.geoParts[slot][pid]) return;
    if (slot !== "fuselage" && !geo.fuselage) { toast(`Install a <b>fuselage</b> first: it is the structure every other part attaches to.`, "#ffb020"); return; }
    const prevStats = D.stats;
    geo[slot] = D.geoParts[slot][pid];
    if (slot === "fuselage") geo.payload = Math.min(geo.payload || 0, (D.cards.fuselage[pid].payload_max || 0));
    S.pending = { slot, pid, prevStats, name: D.cards[slot][pid].name };
    selSlot = null; selPid = null; rebuild(slot); renderInv(); renderDetail();
    toast(`<b>${D.cards[slot][pid].name}</b> installed. Recalculating…`, "#5dff9b");
    act({ action: "install", slot, pid });
  }
  function remove(slot) {
    const name = geo[slot] ? D.cards[slot][geo[slot].id].name : "";
    if (slot === "fuselage") { for (const s of SLOTS) geo[s] = null; geo.payload = 0; } else geo[slot] = null;
    S.pending = { slot, pid: null, prevStats: D.stats, name };
    selSlot = null; selPid = null; rebuild(); renderInv(); renderDetail();
    toast(slot === "fuselage" ? "Fuselage removed: every part that was attached to it came off too." : `<b>${name}</b> removed.`, "#ffb020");
    act({ action: "remove", slot });
  }
  S.tok = S.tok || Math.random().toString(36).slice(2, 10);       // events are de-duplicated in Python by (tok, n)
  function act(ev) { S.n = (S.n || 0) + 1; S.send("event", Object.assign({ n: S.n, tok: S.tok, aid: D.aid }, ev)); }
  let toastT = 0;
  function toast(html, col) { const t = $(".toast"); t.innerHTML = html; t.style.borderColor = col || "#5dff9b"; t.style.display = "block"; clearTimeout(toastT); toastT = setTimeout(() => { t.style.display = "none"; }, 5200); }

  // ---------------------------------------------------------------- paint shop (cosmetics only)
  function renderPaint() {
    const L = geo.livery, P = D.paints, lockP = new Set(D.locked_paints || []), lockD = new Set(D.locked_decals || []);
    const sw = (key) => `<div class="sw">${Object.entries(P).map(([nm, hex]) => `<button title="${nm}${lockP.has(nm) ? " (locked: " + (D.unlock_hints[nm] || "") + ")" : ""}" class="${L[key] === hex ? "on" : ""} ${lockP.has(nm) ? "lock" : ""}"
      style="background:${hex}" data-col="${key}" data-hex="${hex}" ${lockP.has(nm) ? "data-lock='1'" : ""}></button>`).join("")}</div>`;
    invEl.innerHTML = `<div class="cat"><span>Name</span></div><input type="text" maxlength="18" id="lvname" value="${(L.name || "").replace(/"/g, "&quot;")}">
      <div class="cat"><span>ID number</span></div><input type="text" maxlength="8" id="lvnum" value="${(L.number || "").replace(/"/g, "&quot;")}">
      <div class="cat"><span>Main colour</span></div>${sw("primary")}<div class="cat"><span>Second colour</span></div>${sw("secondary")}<div class="cat"><span>Accent</span></div>${sw("accent")}
      <div class="cat"><span>Stripes</span></div><div class="chips">${Object.entries(D.stripes).map(([k, v]) => `<button data-str="${k}" class="${L.stripes === k ? "on" : ""}">${v}</button>`).join("")}</div>
      <div class="cat"><span>Tail decal</span></div><div class="chips">${Object.entries(D.decals).map(([k, v]) => `<button data-dec="${k}" class="${L.decal === k ? "on" : ""} ${lockD.has(k) ? "lock" : ""}" title="${lockD.has(k) ? "Locked: " + (D.unlock_hints["decal:" + k] || "") : ""}" ${lockD.has(k) ? "data-lock='1'" : ""}>${lockD.has(k) ? "🔒 " : ""}${v}</button>`).join("")}</div>
      <div class="s" style="font-size:11px;color:#8ea6bd">Paint never changes the physics. Locked colours and decals unlock with achievements (My Aircraft → Progress).</div>`;
  }
  invEl.addEventListener("click", (e) => {
    const b = e.target.closest("[data-col],[data-str],[data-dec]"); if (!b) return;
    if (b.dataset.lock) { toast("Locked: " + (b.title || "earn an achievement to unlock it"), "#ffb020"); return; }
    if (b.dataset.col) geo.livery[b.dataset.col] = b.dataset.hex;
    if (b.dataset.str) geo.livery.stripes = b.dataset.str;
    if (b.dataset.dec) geo.livery.decal = b.dataset.dec;
    rebuild(); renderPaint(); act({ action: "livery", livery: geo.livery });
  }, sig);
  let txtT = 0;
  invEl.addEventListener("input", (e) => {
    if (e.target.id !== "lvname" && e.target.id !== "lvnum") return;
    geo.livery.name = $("#lvname").value; geo.livery.number = $("#lvnum").value.toUpperCase();
    clearTimeout(txtT); txtT = setTimeout(() => { rebuild(); act({ action: "livery", livery: geo.livery }); }, 600);
  }, sig);

  // ---------------------------------------------------------------- statistics (right) — all from Python
  function renderStats() {
    const s = D.stats || {}, L = geo.livery, pct = Math.round(100 * (s.done || 0) / (s.total || 9));
    $(".prog i").style.width = pct + "%"; $(".pt").textContent = `Build progress ${s.done || 0}/${s.total || 9} required parts`;
    $(".empty").innerHTML = geo.fuselage ? "" : `<b>Empty platform</b><br>Start with a fuselage from the Airframe tab:<br>drag it here or press Install.`;
    let h = `<div class="idn">${L.number || ""}</div><div class="nm">${L.name || "Unnamed aircraft"}</div>`;
    const row = (a, b) => `<div class="row"><span>${a}</span><b>${b}</b></div>`;
    h += row("Completion", `${pct} %`);
    h += row("Mass", s.mass ? f(s.mass, 2) + " kg" : "—");
    if (s.cg_mac !== undefined && s.cg_mac !== null) {
      const x = Math.min(100, Math.max(0, (s.cg_mac + 10) / 70 * 100));
      h += `<div class="row"><span>Balance (CG)</span><b>${f(s.cg_mac, 0)} % chord ${s.cg_ok ? "✓" : "✗"}</b></div>
        <div class="cgbar"><div class="ok" style="left:${(25 / 70) * 100}%;width:${(20 / 70) * 100}%"></div><div class="mk" style="left:calc(${x}% - 2px)"></div></div>
        <div style="font-size:10.5px;color:#8ea6bd">Safe band 15–35 % of the wing chord (green). Move the battery to shift it.</div>`;
    } else h += row("Balance (CG)", "needs a complete aircraft");
    h += row("Available energy", s.energy_Wh ? f(s.energy_Wh, 0) + " Wh" : "—");
    h += row("Endurance (model)", s.endurance_min ? f(s.endurance_min, 0) + " min" : "—");
    h += row("Power-to-weight", s.P_to_W ? f(s.P_to_W, 0) + " W/kg" : "—");
    h += row("Stall speed", s.V_stall ? f(s.V_stall, 1) + " m/s" : "—");
    h += row("Top speed", s.V_max ? f(s.V_max, 1) + " m/s" : "—");
    h += row("Thermal margin, cruise", s.thermal_margin !== undefined && s.thermal_margin !== null ? `${s.thermal_margin >= 0 ? "✓" : "✗"} ${f(s.thermal_margin, 0)} K below limits` : "—");
    if (s.thermal_margin_full !== undefined && s.thermal_margin_full !== null)
      h += `<div style="font-size:10.5px;color:#8ea6bd">Worst case, full throttle held until steady: ${s.thermal_margin_full >= 0 ? f(s.thermal_margin_full, 0) + " K margin" : f(-s.thermal_margin_full, 0) + " K over a limit"} (takes several minutes; τ ≈ ${f(s.tau_min, 1)} min).</div>`;
    if (s.checks) h += `<div class="cat"><span>Pre-flight checks</span></div>` + s.checks.map(c => `<div class="chk"><b class="${c.ok ? "up" : "dn"}">${c.ok ? "✓" : "✗"}</b><span>${c.item}<br><span style="color:#8ea6bd">${c.why}</span></span></div>`).join("");
    else if (s.error) h += `<div class="note">⚠ ${s.error}</div>`;
    else h += `<div class="cat"><span>Still needed</span></div><div style="font-size:12px;color:#c3d2e0">${(D.missing || []).map(m => "○ " + m).join("<br>")}</div>`;
    if (S.lastChange) h += S.lastChange;
    $(".stats").innerHTML = h;
  }
  function describeChange(p, prev, now) {             // "What changed?" from two engine results (no invented numbers)
    const keys = D.delta_keys, rows = [];
    for (const [k, label, unit, better, dec] of keys) {
      const a = prev ? prev[k] : null, b = now[k];
      if (b === undefined || b === null) continue;
      const d = (a === undefined || a === null) ? null : b - a;
      const good = d === null || Math.abs(d) < Math.pow(10, -dec) / 2 ? null : (d * better > 0);
      rows.push({ label, unit, dec, after: b, delta: d, good });
    }
    const why = p.pid ? (D.cards[p.slot][p.pid] || {}).thermo : "Removed parts take their mass (and their job) with them.";
    return `<div class="chg"><div class="lb">WHAT CHANGED · ${p.pid ? "installed" : "removed"} ${p.name}</div>${deltaRows(rows.filter(r => r.delta !== null || r.after !== null).slice(0, 7))}
      <p style="font-size:11.5px;color:#c3d2e0;margin:5px 0 0"><b style="color:#c9a0ff">Why:</b> ${why || ""}</p></div>`;
  }
  S.update = (nd) => {
    D = nd; S.data = nd;
    if (S.pending && JSON.stringify(nd.geo[S.pending.slot]) === JSON.stringify(geo[S.pending.slot])) {
      S.lastChange = describeChange(S.pending, S.pending.prevStats, nd.stats); S.pending = null;
    }
    if (JSON.stringify(nd.geo) !== JSON.stringify(geo) && !S.pending) { geo = JSON.parse(JSON.stringify(nd.geo)); rebuild(); }
    const typing = B_TABS[tab][0] === "Paint" && invEl.contains(document.activeElement);
    if (!typing) renderInv();
    renderDetail(); renderStats();
  };

  // ---------------------------------------------------------------- 3D interaction: orbit, zoom, drop, pick
  let yaw = 0.75, pitch = 0.42, dist = 2.6, drag = null, lastUser = 0;
  canvas.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, m: 0 }; canvas.setPointerCapture(e.pointerId); }, sig);
  canvas.addEventListener("pointermove", (e) => { if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.m += Math.abs(dx) + Math.abs(dy);
    yaw -= dx * 0.008; pitch = Math.min(1.35, Math.max(-0.2, pitch + dy * 0.005)); drag.x = e.clientX; drag.y = e.clientY; lastUser = performance.now(); }, sig);
  canvas.addEventListener("pointerup", (e) => { if (drag && drag.m < 4) pick(e); drag = null; }, sig);
  canvas.addEventListener("wheel", (e) => { dist = Math.min(6, Math.max(0.9, dist * (1 + e.deltaY * 0.001))); e.preventDefault(); }, { passive: false, signal: AC.signal });
  view.addEventListener("dragover", (e) => { e.preventDefault(); view.classList.add("drop"); }, sig);
  view.addEventListener("dragleave", () => view.classList.remove("drop"), sig);
  view.addEventListener("drop", (e) => { e.preventDefault(); view.classList.remove("drop"); const [s, p] = (e.dataTransfer.getData("text/plain") || "").split("|"); if (s && p) install(s, p); }, sig);
  const ray = new THREE.Raycaster();
  function pick(e) {
    const r = canvas.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), camera);
    const hitA = ray.intersectObject(anchorsG, true)[0];
    if (hitA) { let o = hitA.object; while (o && !o.userData.slot) o = o.parent; if (o) { const s = o.userData.slot; tab = B_TABS.findIndex(t => t[1].includes(s)); renderTabs(); selSlot = s; selPid = null; renderInv(); drawAnchors(); toast(`Empty slot: <b>${B_SLOT_LABEL[s]}</b>. Pick a part from the ${B_TABS[tab][0]} tab.`, "#38c6f4"); } return; }
    const hit = ray.intersectObject(model.group, true)[0];
    let o = hit && hit.object; while (o && o.parent && o.parent !== model.group) o = o.parent;
    const s = o && o.name;
    if (s && geo[s]) { tab = Math.max(0, B_TABS.findIndex(t => t[1].includes(s))); renderTabs(); select(s, geo[s].id); }
  }
  $(".tools").addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return; const t = b.dataset.t;
    if (t === "explode") { explodeT = explodeT ? 0 : 1; b.classList.toggle("on", !!explodeT); }
    if (t === "xray") { xray = !xray; model.setGhost(xray, 0.18); b.classList.toggle("on", xray); }
    if (t === "spin") { spin = !spin; b.classList.toggle("on", spin); }
    if (t === "zin") dist = Math.max(0.9, dist * 0.8); if (t === "zout") dist = Math.min(6, dist * 1.25);
    if (t === "reset") { yaw = 0.75; pitch = 0.42; dist = 2.6; table.rotation.y = 0; }
  }, sig);

  // ---------------------------------------------------------------- loop
  let raf = 0, last = performance.now(), disposed = false, w = 0, det = 0, onScreen = true;
  const LOOPS = (window.__AT_LOOPREG = window.__AT_LOOPREG || new Set()), loopId = {}; LOOPS.add(loopId); window.__AT_LOOPS = LOOPS.size;
  const ro = new ResizeObserver(() => { w = 0; }); ro.observe(view);
  const io = new IntersectionObserver((en) => { onScreen = en[en.length - 1].isIntersecting; }, { threshold: 0.01 }); io.observe(view);
  function frame(now) {
    if (disposed) return;
    if (!root.isConnected) { if (++det > 20) { S.dispose(); return; } } else det = 0;
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    if (!w) { w = view.clientWidth; const h = view.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / Math.max(h, 1); camera.updateProjectionMatrix(); }
    if (onScreen) {
      if (spin) table.rotation.y += dt * 0.3;
      explode += (explodeT - explode) * Math.min(1, dt * 6); if (model) model.setExplode(explode); if (preview) preview.setExplode(explode);
      if (snap && model.parts[snap.slot]) {                       // animated snap: drop in from above and settle
        const u = Math.min(1, (now - snap.t0) / 550), e = 1 - Math.pow(1 - u, 3), g = model.parts[snap.slot];
        g.position.y += (1 - e) * 0.45; g.scale.setScalar(0.85 + 0.15 * e);
        ring.material.color.setRGB(0.22 + 0.7 * (1 - e), 0.78, 0.96 - 0.4 * (1 - e));
        if (u >= 1) { snap = null; g.scale.setScalar(1); }
      }
      const pulse = 0.55 + 0.4 * Math.sin(now / 260);
      aMat.opacity = pulse; aSel.opacity = 0.6 + 0.4 * Math.sin(now / 140);
      if (model && model.prop) model.prop.rotation.z += dt * 0.5;
      camera.position.set(dist * Math.cos(pitch) * Math.sin(yaw), 0.3 + dist * Math.sin(pitch), dist * Math.cos(pitch) * Math.cos(yaw));
      camera.lookAt(0, 0.3, 0);
      renderer.render(scene, camera);
    }
    raf = requestAnimationFrame(frame);
  }
  S.dispose = () => {
    if (disposed) return; disposed = true;
    AC.abort(); cancelAnimationFrame(raf); ro.disconnect(); io.disconnect();
    if (model) model.dispose(); if (preview) preview.dispose(); for (const o of own) if (o && o.dispose) o.dispose();
    renderer.renderLists.dispose(); renderer.dispose(); renderer.forceContextLoss();
    LOOPS.delete(loopId); window.__AT_LOOPS = LOOPS.size; S.ready = false; S.update = null;
  };
  renderTabs(); rebuild(); renderInv(); renderStats();
  S.ready = true;
  raf = requestAnimationFrame(frame);
  root.__api = { install, remove, select, state: () => ({ geo, selSlot, selPid }), diag: () => ({ calls: renderer.info.render.calls, loops: LOOPS.size }) };
}
