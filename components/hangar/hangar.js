// AEROTHERM HANGAR: drag-and-drop aircraft assembly (SVG, 2.5-D side view with snap slots).
// Python sends {sid, catalog, slots, build, summary}; the component returns {build, n} via setStateValue("build").
// All engineering numbers shown here come from Python (engine/aircraft.py); this file only draws and edits the build.

const CSS = `
.hg{font-family:Inter,system-ui,sans-serif;color:#e8eef6;display:grid;grid-template-columns:270px 1fr;gap:12px;user-select:none}
.bin{background:#0d1626;border:1px solid #1f3350;border-radius:12px;padding:10px;max-height:640px;overflow:auto}
.bin h5{margin:10px 0 6px;font-size:11px;letter-spacing:.12em;color:#38c6f4;text-transform:uppercase}
.card{background:linear-gradient(180deg,#142238,#101b2d);border:1px solid #23395a;border-radius:9px;padding:7px 9px;margin:5px 0;cursor:grab;
  touch-action:none;transition:border-color .15s,transform .1s}
.card:hover{border-color:#38c6f4}.card.inst{border-color:#5dff9b;box-shadow:0 0 0 1px #5dff9b33 inset}
.card .n{font-size:12.5px;font-weight:600}.card .s{font-size:11px;color:#9fb3c8;margin-top:2px}
.stage{position:relative;background:radial-gradient(ellipse at 50% 30%,#14243c 0%,#0a1220 75%);border:1px solid #1f3350;border-radius:12px;overflow:hidden}
.stage svg{width:100%;height:auto;display:block}
.slot{fill:rgba(56,198,244,.06);stroke:#38c6f4;stroke-width:1.2;stroke-dasharray:5 4}
.slot.req{stroke:#ffb020}.slot.hot{fill:rgba(93,255,155,.18);stroke:#5dff9b;stroke-width:2.2;stroke-dasharray:none}
.slot.ok{fill:rgba(56,198,244,.03);stroke:#38c6f455}
.lbl{font-size:10px;fill:#9fb3c8;letter-spacing:.06em}
.ghost{position:fixed;pointer-events:none;z-index:9999;background:#38c6f4;color:#04121f;font-weight:700;font-size:12px;
  padding:6px 10px;border-radius:8px;box-shadow:0 6px 20px rgba(0,0,0,.5)}
.insp{position:absolute;right:10px;top:10px;width:290px;background:rgba(8,14,26,.94);border:1px solid #2b4870;border-radius:10px;
  padding:10px 12px;font-size:12px;line-height:1.45;display:none}
.insp h4{margin:0 0 4px;color:#38c6f4;font-size:13px}.insp .k{color:#9fb3c8}.insp .x{float:right;cursor:pointer;color:#9fb3c8}
.insp .rm{margin-top:6px;background:#2a1520;border:1px solid #ff4d4d;color:#ffb3b3;border-radius:6px;padding:3px 8px;cursor:pointer;display:inline-block}
.tip{position:absolute;left:12px;bottom:10px;font-size:11.5px;color:#9fb3c8}
.part{cursor:pointer}.part:hover{filter:brightness(1.25)}
`;

const NS = "http://www.w3.org/2000/svg";
const X0 = 150, SC = 560;                 // svg x = X0 + SC * x[m] ; propeller plane at x = 0
const sx = (x) => X0 + SC * x;
const YC = 230;                           // fuselage centre line

export default function (component) {
  const { data, setStateValue, parentElement } = component;
  let root = parentElement.querySelector(".hg");
  if (!root) {
    const st = document.createElement("style"); st.textContent = CSS; parentElement.appendChild(st);
    root = document.createElement("div"); root.className = "hg";
    root.innerHTML = `<div class="bin" data-k="bin"></div><div class="stage" data-k="stage"><svg data-k="svg" viewBox="0 0 900 420"></svg>
      <div class="insp" data-k="insp"></div><div class="tip">Drag a part from the bin onto a glowing slot · click an installed part to inspect it ·
      drop a battery on FWD / MID / AFT to move the CG</div></div>`;
    parentElement.appendChild(root);
  }
  const H = root.__h || (root.__h = {});
  H.data = data; H.set = setStateValue;
  H.build = Object.assign({}, data.build);
  render(root, H);
}

function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}

function slotGeom(slot, D, pos) {
  // rectangles (svg units) where parts snap; derived from the same x stations used in the CG calculation
  const fus = D.catalog.fuselage[D.build.fuselage] || Object.values(D.catalog.fuselage)[0];
  const xle = fus.x_le, wing = D.catalog.wing[D.build.wing] || Object.values(D.catalog.wing)[0];
  const xs = D.slots;
  switch (slot) {
    case "propeller": return { x: sx(0) - 16, y: YC - 75, w: 22, h: 150 };
    case "motor": return { x: sx(0.03), y: YC - 22, w: 46, h: 44 };
    case "cooling": return { x: sx(0.11), y: YC + 26, w: 50, h: 22 };
    case "esc": return { x: sx(0.18), y: YC - 18, w: 42, h: 30 };
    case "battery": { const xb = D.bat_pos[pos]; return { x: sx(xb) - 34, y: YC - 4, w: 68, h: 24, pos }; }
    case "wing": return { x: sx(xle) - 6, y: YC - 62, w: SC * wing.chord + 12, h: 26 };
    case "fuselage": return { x: sx(0.02), y: YC - 34, w: sx(1.18) - sx(0.02), h: 68, body: true };
    case "gear": return { x: sx(xs.gear[2]) - 30, y: YC + 30, w: 60, h: 62 };
    case "payload": return { x: sx(fus.x_payload) - 30, y: YC - 30, w: 60, h: 24 };
    case "htail": return { x: sx(xs.htail[2]) - 40, y: YC - 34, w: 80, h: 16 };
    case "vtail": return { x: sx(xs.vtail[2]) - 30, y: YC - 120, w: 64, h: 86 };
  }
}

function render(root, H) {
  const D = H.data, B = H.build;
  const svg = root.querySelector("[data-k=svg]");
  svg.innerHTML = "";
  const defs = el("defs", {}, svg);
  defs.innerHTML = `<linearGradient id="fus" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#dfe7f0"/><stop offset=".55" stop-color="#9fb0c3"/><stop offset="1" stop-color="#5d6f85"/></linearGradient>
  <linearGradient id="wng" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f4f7fb"/><stop offset="1" stop-color="#8ea3ba"/></linearGradient>
  <linearGradient id="bat" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffcf5a"/><stop offset="1" stop-color="#b57c00"/></linearGradient>
  <filter id="gl"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><path d="M28 0H0V28" fill="none" stroke="#16263d" stroke-width="1"/></pattern>`;
  el("rect", { x: 0, y: 0, width: 900, height: 420, fill: "url(#grid)" }, svg);
  // floor + scale
  el("line", { x1: 40, y1: 372, x2: 880, y2: 372, stroke: "#2b4870", "stroke-width": 2 }, svg);
  for (let i = 0; i <= 12; i++) { const x = sx(i * 0.1); el("line", { x1: x, y1: 372, x2: x, y2: i % 5 ? 378 : 384, stroke: "#2b4870" }, svg); }
  const tl = el("text", { x: sx(0), y: 398, class: "lbl" }, svg); tl.textContent = "x = 0 (propeller plane)   ·   1 tick = 0.1 m";
  const parts = el("g", {}, svg);
  const C = D.catalog;
  const has = (s) => B[s] && C[s] && C[s][B[s]];
  // ---- fuselage body
  if (has("fuselage")) {
    const cargo = B.fuselage === "fus_cargo", hh = cargo ? 36 : 28;
    const d = `M ${sx(0.02)} ${YC} C ${sx(0.04)} ${YC - hh} ${sx(0.12)} ${YC - hh} ${sx(0.22)} ${YC - hh} L ${sx(0.62)} ${YC - hh + 4}
      C ${sx(0.85)} ${YC - 12} ${sx(1.05)} ${YC - 8} ${sx(1.17)} ${YC - 6} L ${sx(1.17)} ${YC + 4} C ${sx(1.0)} ${YC + 8} ${sx(0.8)} ${YC + 14}
      ${sx(0.62)} ${YC + hh - 2} L ${sx(0.22)} ${YC + hh} C ${sx(0.12)} ${YC + hh} ${sx(0.04)} ${YC + hh} ${sx(0.02)} ${YC} Z`;
    const p = el("path", { d, fill: "url(#fus)", stroke: "#1b2b44", "stroke-width": 1.5, class: "part", "data-slot": "fuselage", opacity: 0.93 }, parts);
    // inner bay (cut-away)
    el("rect", { x: sx(0.13), y: YC - hh + 8, width: sx(0.5) - sx(0.13), height: 2 * hh - 16, rx: 6, fill: "#0e1828", opacity: 0.78, "pointer-events": "none" }, parts);
  }
  if (has("htail")) el("path", { d: `M ${sx(1.03)} ${YC - 8} L ${sx(1.2)} ${YC - 12} L ${sx(1.2)} ${YC - 4} L ${sx(1.03)} ${YC - 2} Z`, fill: "url(#wng)", stroke: "#1b2b44", class: "part", "data-slot": "htail" }, parts);
  if (has("vtail")) el("path", { d: `M ${sx(1.02)} ${YC - 10} L ${sx(1.12)} ${YC - 105} L ${sx(1.19)} ${YC - 105} L ${sx(1.19)} ${YC - 8} Z`, fill: "url(#wng)", stroke: "#1b2b44", class: "part", "data-slot": "vtail" }, parts);
  if (has("wing")) {
    const fus = C.fuselage[B.fuselage] || { x_le: 0.3 }, w = C.wing[B.wing];
    const x1 = sx(fus.x_le), x2 = sx(fus.x_le + w.chord), yw = YC - 46;
    el("path", { d: `M ${x1} ${yw} C ${x1 + 10} ${yw - 14} ${x1 + (x2 - x1) * 0.35} ${yw - 16} ${x2} ${yw - 2} C ${x1 + (x2 - x1) * 0.5} ${yw + 6} ${x1 + 8} ${yw + 8} ${x1} ${yw} Z`,
      fill: "url(#wng)", stroke: "#1b2b44", "stroke-width": 1.4, class: "part", "data-slot": "wing" }, parts);
    el("line", { x1: x1 + 16, y1: yw + 4, x2: x1 + 16, y2: YC - 26, stroke: "#5d6f85", "stroke-width": 3 }, parts);
    el("line", { x1: x2 - 20, y1: yw + 2, x2: x2 - 20, y2: YC - 26, stroke: "#5d6f85", "stroke-width": 3 }, parts);
  }
  if (has("gear")) {
    const g = B.gear, xg = sx(D.slots.gear[2]);
    if (g === "gear_skid") el("path", { d: `M ${xg - 60} ${YC + 30} Q ${xg} ${YC + 44} ${xg + 60} ${YC + 30}`, stroke: "#c9d3de", "stroke-width": 5, fill: "none", class: "part", "data-slot": "gear" }, parts);
    else {
      const gg = el("g", { class: "part", "data-slot": "gear" }, parts);
      el("path", { d: `M ${xg} ${YC + 26} L ${xg - 6} ${YC + 76} M ${xg} ${YC + 26} L ${xg + 18} ${YC + 76} M ${sx(0.06)} ${YC + 24} L ${sx(0.07)} ${YC + 82}`, stroke: "#c9d3de", "stroke-width": 4, fill: "none" }, gg);
      for (const [x, r] of [[xg - 6, 15], [xg + 18, 15], [sx(0.07), 12]]) el("circle", { cx: x, cy: YC + 82, r, fill: "#1d2633", stroke: "#8ea3ba", "stroke-width": 3 }, gg);
      if (g === "gear_retract") { const t = el("text", { x: xg + 30, y: YC + 70, class: "lbl" }, gg); t.textContent = "retractable"; }
    }
  }
  if (has("motor")) {
    const g = el("g", { class: "part", "data-slot": "motor" }, parts);
    el("rect", { x: sx(0.03), y: YC - 18, width: 40, height: 36, rx: 6, fill: "#7d8896", stroke: "#2d3a4a", "stroke-width": 1.5 }, g);
    for (let i = 0; i < 5; i++) el("line", { x1: sx(0.03) + 6 + i * 7, y1: YC - 16, x2: sx(0.03) + 6 + i * 7, y2: YC + 16, stroke: "#5b6573", "stroke-width": 2 }, g);
  }
  if (has("propeller")) {
    const D_ = C.propeller[B.propeller].D, hpx = D_ * SC * 0.5;
    const g = el("g", { class: "part", "data-slot": "propeller" }, parts);
    el("ellipse", { cx: sx(0) - 4, cy: YC, rx: 5, ry: hpx, fill: "#1b2333", stroke: "#3c4a5e" }, g);
    el("ellipse", { cx: sx(0) - 4, cy: YC, rx: 9, ry: 9, fill: "#c9d3de" }, g);
    el("ellipse", { cx: sx(0) - 4, cy: YC, rx: 3, ry: hpx, fill: "rgba(56,198,244,.12)", stroke: "#38c6f4", "stroke-dasharray": "3 3" }, g);
  }
  if (has("cooling") && B.cooling !== "cool_none") el("path", { d: `M ${sx(0.11)} ${YC + 30} L ${sx(0.11) + 46} ${YC + 30} L ${sx(0.11) + 40} ${YC + 40} L ${sx(0.11) + 6} ${YC + 40} Z`, fill: "#38c6f4", opacity: 0.85, class: "part", "data-slot": "cooling" }, parts);
  if (has("esc")) {
    const g = el("g", { class: "part", "data-slot": "esc" }, parts);
    el("rect", { x: sx(0.18), y: YC - 16, width: 40, height: 24, rx: 3, fill: "#2b5d8a", stroke: "#8fd3ff" }, g);
    for (let i = 0; i < 4; i++) el("line", { x1: sx(0.18) + 6 + i * 9, y1: YC - 16, x2: sx(0.18) + 6 + i * 9, y2: YC - 22, stroke: "#8fd3ff", "stroke-width": 2 }, g);
  }
  if (has("battery")) {
    const xb = sx(D.bat_pos[B.battery_pos || "mid"]);
    const g = el("g", { class: "part", "data-slot": "battery" }, parts);
    el("rect", { x: xb - 32, y: YC - 2, width: 64, height: 22, rx: 4, fill: "url(#bat)", stroke: "#6b4a00" }, g);
    const t = el("text", { x: xb - 26, y: YC + 13, "font-size": 10, fill: "#3a2600", "font-weight": 700 }, g); t.textContent = C.battery[B.battery].name.split(" ")[0];
  }
  if ((+B.payload_kg || 0) > 0 && has("fuselage")) {
    const fus = C.fuselage[B.fuselage]; const xp = sx(fus.x_payload);
    el("rect", { x: xp - 26, y: YC - 26, width: 52, height: 20, rx: 3, fill: "#a05cff", opacity: 0.85 }, parts);
    const t = el("text", { x: xp - 22, y: YC - 12, "font-size": 10, fill: "#fff" }, parts); t.textContent = `${(+B.payload_kg).toFixed(2)} kg`;
  }
  // ---- CG / NP markers from Python
  const S = D.summary || {};
  if (S.x_cg != null) {
    const xc = sx(S.x_cg), xn = S.x_np != null ? sx(S.x_np) : null;
    const g = el("g", { "pointer-events": "none" }, svg);
    el("circle", { cx: xc, cy: YC, r: 11, fill: "#fff", stroke: "#000", "stroke-width": 1.2 }, g);
    el("path", { d: `M ${xc} ${YC - 11} A 11 11 0 0 1 ${xc + 11} ${YC} L ${xc} ${YC} Z M ${xc} ${YC + 11} A 11 11 0 0 1 ${xc - 11} ${YC} L ${xc} ${YC} Z`, fill: "#000" }, g);
    const t = el("text", { x: xc - 16, y: YC + 108, fill: S.cg_ok ? "#5dff9b" : "#ff6b6b", "font-size": 12, "font-weight": 700 }, g); t.textContent = `CG ${S.cg_pct.toFixed(1)} % MAC`;
    el("line", { x1: xc, y1: YC + 12, x2: xc, y2: YC + 94, stroke: S.cg_ok ? "#5dff9b" : "#ff6b6b", "stroke-dasharray": "4 3" }, g);
    if (xn) {
      el("line", { x1: xn, y1: YC - 120, x2: xn, y2: YC + 94, stroke: "#ffb020", "stroke-dasharray": "2 4" }, g);
      const t2 = el("text", { x: xn + 4, y: YC - 108, fill: "#ffb020", "font-size": 11 }, g); t2.textContent = "neutral point";
    }
  }
  const hdr = el("text", { x: 24, y: 30, fill: "#38c6f4", "font-size": 14, "font-weight": 700, "letter-spacing": ".12em" }, svg); hdr.textContent = "ASSEMBLY BAY · SIDE VIEW";
  if (S.mass != null) {
    const t = el("text", { x: 24, y: 50, fill: "#9fb3c8", "font-size": 12 }, svg);
    t.textContent = `mass ${S.mass.toFixed(3)} kg · T/W ${S.TW.toFixed(2)} · stall ${S.V_stall.toFixed(1)} m/s · ${S.ready ? "READY FOR PRE-FLIGHT" : "NOT READY"}`;
  }
  // ---- slots (drawn last, on top while dragging)
  const slotsG = el("g", { "data-k": "slots" }, svg);
  for (const s of Object.keys(D.slots)) {
    const poss = s === "battery" ? Object.keys(D.bat_pos) : [null];
    for (const pos of poss) {
      const g = slotGeom(s, { ...D, build: B }, pos); if (!g) continue;
      const filled = s === "payload" ? (+B.payload_kg > 0) : (s === "battery" ? (has("battery") && (B.battery_pos || "mid") === pos) : has(s));
      const r = el("rect", { x: g.x, y: g.y, width: g.w, height: g.h, rx: 6, class: "slot " + (D.slots[s][1] ? "req" : "") + (filled ? " ok" : ""),
        "data-slot": s, "data-pos": pos || "", "pointer-events": "none", opacity: filled ? 0.0 : 1 }, slotsG);
      if (!filled && !g.body) {
        const t = el("text", { x: g.x + 3, y: pos ? g.y + g.h + 12 : g.y - 4, class: "lbl" }, slotsG);
        t.textContent = pos ? pos.toUpperCase() : D.slots[s][0].toUpperCase();
      }
      r.__g = g;
    }
  }
  // ---- inspector on click
  parts.querySelectorAll(".part").forEach(p => p.addEventListener("click", () => inspect(root, H, p.getAttribute("data-slot"))));
  renderBin(root, H);
}

function specLine(slot, p) {
  switch (slot) {
    case "motor": return `${p.P_max} W · η ${p.eta} · ${p.mass * 1000} g`;
    case "propeller": return `D ${(p.D * 100).toFixed(1)} cm · ${p.mass * 1000} g`;
    case "battery": return `${p.Ns}S${p.Np > 1 ? p.Np + "P" : ""} ${p.C} Ah · ${(p.Ns * 3.7 * p.C * p.Np).toFixed(0)} Wh · ${p.mass * 1000} g`;
    case "esc": return `${p.I_max} A · η ${p.eta} · limit ${p.T_limit} °C`;
    case "wing": return `span ${p.span} m · chord ${p.chord} m · CLmax ${p.CLmax}`;
    case "fuselage": return `${p.mass} kg · payload ≤ ${p.payload_max} kg`;
    case "cooling": return `internal air ${Math.round(p.cool_frac * 100)} % of V · +${(p.CD0 * 1000).toFixed(0)} counts drag`;
    case "gear": return `${p.mass * 1000} g · CD0 ${p.CD0}`;
    default: return p.mass != null ? `${p.mass * 1000} g` : "";
  }
}

function renderBin(root, H) {
  const D = H.data, B = H.build, bin = root.querySelector("[data-k=bin]");
  bin.innerHTML = `<div style="font-weight:700;letter-spacing:.1em;color:#e8eef6">PARTS BIN</div><div style="font-size:11px;color:#9fb3c8">Drag onto the aircraft</div>`;
  const order = ["propeller", "motor", "esc", "battery", "cooling", "wing", "fuselage", "gear", "htail", "vtail"];
  for (const s of order) {
    const h = document.createElement("h5"); h.textContent = D.slots[s][0]; bin.appendChild(h);
    for (const [pid, p] of Object.entries(D.catalog[s])) {
      const c = document.createElement("div"); c.className = "card" + (B[s] === pid ? " inst" : "");
      c.innerHTML = `<div class="n">${p.name}</div><div class="s">${specLine(s, p)}</div>`;
      c.addEventListener("pointerdown", (e) => startDrag(e, root, H, s, pid, p.name));
      bin.appendChild(c);
    }
  }
}

function startDrag(e, root, H, slot, pid, name) {
  e.preventDefault();
  const ghost = document.createElement("div"); ghost.className = "ghost"; ghost.textContent = name; document.body.appendChild(ghost);
  const rects = [...root.querySelectorAll("[data-k=slots] rect")].filter(r => r.getAttribute("data-slot") === slot);
  rects.forEach(r => { r.setAttribute("opacity", 1); r.classList.add("hot"); r.classList.remove("ok"); });
  let target = null;
  const move = (ev) => {
    ghost.style.left = ev.clientX + 12 + "px"; ghost.style.top = ev.clientY + 12 + "px";
    target = null;
    for (const r of rects) {
      const b = r.getBoundingClientRect(), pad = 18;
      const inside = ev.clientX > b.left - pad && ev.clientX < b.right + pad && ev.clientY > b.top - pad && ev.clientY < b.bottom + pad;
      r.style.strokeWidth = inside ? 4 : ""; if (inside) target = r;
    }
  };
  const up = () => {
    window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up);
    ghost.remove();
    if (target) {
      const nb = Object.assign({}, H.build, { [slot]: pid });
      if (slot === "battery" && target.getAttribute("data-pos")) nb.battery_pos = target.getAttribute("data-pos");
      H.build = nb; H.set("build", { build: nb, n: Date.now() });
    }
    render(root, H);
  };
  move(e);
  window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
}

function inspect(root, H, slot) {
  const D = H.data, B = H.build, box = root.querySelector("[data-k=insp]");
  const pid = B[slot], p = pid && D.catalog[slot] ? D.catalog[slot][pid] : null;
  if (!p) { box.style.display = "none"; return; }
  const req = D.slots[slot][1];
  box.innerHTML = `<span class="x" data-k="close">✕</span><h4>${p.name}</h4><div class="k">${D.slots[slot][0]} · ${specLine(slot, p)}</div>
    <p><b>Purpose:</b> ${p.purpose || "—"}</p><p><b>Thermodynamics:</b> ${p.thermo || "—"}</p>
    <p><b>Pros:</b> ${p.pros || "—"} · <b>Cons:</b> ${p.cons || "—"}</p>
    ${req ? "" : `<span class="rm" data-k="rm">Remove part</span>`}`;
  box.style.display = "block";
  box.querySelector("[data-k=close]").onclick = () => { box.style.display = "none"; };
  const rm = box.querySelector("[data-k=rm]");
  if (rm) rm.onclick = () => { const nb = Object.assign({}, H.build); delete nb[slot]; H.build = nb; H.set("build", { build: nb, n: Date.now() }); box.style.display = "none"; render(root, H); };
}
