// =====================================================================================================
// AEROTHERM — Category 6 integrated-system animator (compressor -> aftercooler -> tank -> launch valve).
// All values shown come from the Python solver's time series (data.series); the browser only animates
// and interpolates between solver output samples.  No Python reruns per frame.
// =====================================================================================================
const NS = "http://www.w3.org/2000/svg";
const K0 = 273.15;
const f1 = (v, d = 1) => (v === undefined || v === null || !isFinite(v)) ? "—" : v.toFixed(d);
function cmap(f) {
  const st = [[0, [20, 40, 160]], [0.18, [0, 170, 230]], [0.36, [40, 200, 90]], [0.54, [240, 230, 40]], [0.72, [250, 140, 20]], [0.88, [230, 30, 30]], [1, [255, 255, 255]]];
  f = Math.min(1, Math.max(0, f));
  for (let i = 1; i < st.length; i++) if (f <= st[i][0]) { const [a, ca] = st[i - 1], [b, cb] = st[i], t = (f - a) / (b - a); return `rgb(${ca.map((c, j) => Math.round(c + t * (cb[j] - c))).join(",")})`; }
  return "rgb(255,255,255)";
}
const CSS = `
.lab{position:relative;background:#07101d;border:1px solid rgba(56,198,244,.25);border-radius:12px;padding:6px;font-family:Inter,Segoe UI,sans-serif;color:#e8eef6}
.lab svg{width:100%;height:auto;display:block}
.lab .bar{display:flex;gap:8px;align-items:center;padding:6px 8px;flex-wrap:wrap}
.lab button{background:rgba(12,24,42,.9);border:1px solid rgba(56,198,244,.4);color:#dff3ff;border-radius:5px;padding:4px 10px;font-size:12px;cursor:pointer}
.lab button.on{background:#0f4a66;border-color:#38c6f4}
.lab input[type=range]{flex:1;min-width:200px}
.lab .clock{font-variant-numeric:tabular-nums;font-size:13px;min-width:150px}
.lab .info{position:absolute;right:14px;top:14px;width:340px;background:rgba(8,16,30,.94);border:1px solid #38c6f4;border-radius:8px;padding:10px 12px;font-size:12px;display:none;line-height:1.55}
.lab .info b.h{color:#38c6f4;letter-spacing:.08em;text-transform:uppercase;font-size:11px}
.lab .info .eq{color:#ffd84a;font-family:Menlo,monospace;font-size:11.5px}
.lab .x{float:right;cursor:pointer;color:#9fb3c8}
.lab .hlr{animation:labhl .7s ease-in-out 10 alternate;opacity:.55}
@keyframes labhl{from{opacity:1}to{opacity:.15}}
.lab .hint{color:#9fb3c8;font-size:11.5px;margin-left:auto}
`;
export default function (component) {
  const { data, parentElement } = component;
  let root = parentElement.querySelector(".lab");
  if (!root) {
    const st = document.createElement("style"); st.textContent = CSS; parentElement.appendChild(st);
    root = document.createElement("div"); root.className = "lab"; parentElement.appendChild(root); root.__s = {};
  }
  // Streamlit calls the returned function on unmount (page navigation); stop only if the animator really left the page
  const cleanup = () => setTimeout(() => { if (!root.isConnected && root.__s.stop) { root.__s.stop(); root.__s.sid = null; } }, 250);
  if (!data || !data.series) return cleanup;
  if (root.__s.sid === data.sid) return cleanup;
  root.__s.sid = data.sid;
  if (root.__s.stop) root.__s.stop();
  build(root, data);
  return cleanup;
}

function el(tag, attrs = {}, parent) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; }
function txt(parent, x, y, s, attrs = {}) { const t = el("text", Object.assign({ x, y, fill: "#dfe9f3", "font-size": 13 }, attrs), parent); t.textContent = s; return t; }

function build(root, D) {
  root.innerHTML = "";
  const S = D.series, N = S.t.length, tEnd = S.t[N - 1];
  const svg = el("svg", { viewBox: "0 0 1100 565" }, root);
  const defs = el("defs", {}, svg);
  const mk = (id, col) => { const m = el("marker", { id, viewBox: "0 0 10 10", refX: 6, refY: 5, markerWidth: 16, markerHeight: 16, markerUnits: "userSpaceOnUse", orient: "auto-start-reverse" }, defs); el("path", { d: "M0,0 L10,5 L0,10 z", fill: col }, m); };
  mk("ahot", "#ff6a4a"); mk("awork", "#5dff9b"); mk("aelec", "#ffd84a"); mk("amass", "#6ec8ff");
  const g = el("g", {}, svg);
  // background grid
  for (let x = 0; x <= 1100; x += 50) el("line", { x1: x, y1: 0, x2: x, y2: 465, stroke: "rgba(56,198,244,.05)" }, g);
  for (let y = 0; y <= 470; y += 50) el("line", { x1: 0, y1: y, x2: 1100, y2: y, stroke: "rgba(56,198,244,.05)" }, g);
  // ---------------- pipes
  const pipeY = 230;
  const pipe = (x1, x2) => { el("rect", { x: x1, y: pipeY - 9, width: x2 - x1, height: 18, rx: 4, fill: "#2a3646", stroke: "#4b5d73" }, g); };
  pipe(30, 150); pipe(250, 390); pipe(530, 690); pipe(830, 990);
  // ---------------- control-volume boundaries
  const cv = (x, y, w, h, col, dash, label, sub) => { el("rect", { x, y, width: w, height: h, rx: 10, fill: "none", stroke: col, "stroke-width": 2, "stroke-dasharray": dash || "" }, g);
    txt(g, x + 8, y + 18, label, { fill: col, "font-size": 12, "font-weight": 700, "letter-spacing": ".06em" }); txt(g, x + 8, y + 33, sub, { fill: col, "font-size": 11, opacity: .85 }); };
  cv(135, 95, 130, 270, "#38c6f4", "7 5", "SSSF CV", "dm/dt = 0, dE/dt = 0");
  cv(380, 95, 160, 270, "#38c6f4", "7 5", "SSSF CV", "ṁ_i = ṁ_e");
  cv(650, 50, 230, 360, "#ffb020", "", "TRANSIENT CV", "dm/dt = ṁ_i − ṁ_e ≠ 0");
  // ---------------- compressor
  const comp = el("g", { transform: `translate(200,${pipeY})`, cursor: "pointer" }, g);
  const compBody = el("circle", { r: 48, fill: "#3b4656", stroke: "#8a9bb0", "stroke-width": 3 }, comp);
  const imp = el("g", {}, comp);
  for (let i = 0; i < 8; i++) el("path", { d: "M0,0 Q14,-10 36,-6", stroke: "#cfd8e3", "stroke-width": 4, fill: "none", transform: `rotate(${i * 45})` }, imp);
  el("circle", { r: 8, fill: "#cfd8e3" }, comp);
  txt(g, 200, 172, "COMPRESSOR", { "text-anchor": "middle", fill: "#9fb3c8", "font-size": 11, "letter-spacing": ".1em" });
  // motor + electrical/shaft arrows
  const moG = el("g", { cursor: "pointer" }, g);
  el("rect", { x: 175, y: 330, width: 50, height: 30, rx: 5, fill: "#2c3a4d", stroke: "#8a9bb0" }, moG); txt(moG, 200, 350, "M", { "text-anchor": "middle", "font-weight": 700 });
  const elecArrow = el("line", { x1: 120, y1: 345, x2: 172, y2: 345, stroke: "#ffd84a", "stroke-width": 4, "marker-end": "url(#aelec)" }, g);
  const shaftArrow = el("line", { x1: 200, y1: 328, x2: 200, y2: 282, stroke: "#5dff9b", "stroke-width": 4, "marker-end": "url(#awork)" }, g);
  const tElec = txt(g, 40, 370, "", { fill: "#ffd84a", "font-size": 12 });
  const tShaft = txt(g, 210, 400, "", { fill: "#5dff9b", "font-size": 12 });
  // ---------------- aftercooler
  const acG = el("g", { cursor: "pointer" }, g);
  const acBody = el("rect", { x: 395, y: pipeY - 45, width: 130, height: 90, rx: 8, fill: "#3b4656", stroke: "#8a9bb0", "stroke-width": 3 }, acG);
  for (let i = 0; i < 9; i++) el("rect", { x: 405 + i * 13, y: pipeY - 62, width: 5, height: 124, fill: "#6d7d91" }, acG);
  txt(g, 460, 300, "AFTERCOOLER", { "text-anchor": "middle", fill: "#9fb3c8", "font-size": 11, "letter-spacing": ".1em" });
  const acHeat = [0, 1, 2].map(i => el("line", { x1: 472 + i * 24, y1: pipeY - 70, x2: 472 + i * 24, y2: pipeY - 115, stroke: "#ff6a4a", "stroke-width": 4, "marker-end": "url(#ahot)" }, g));
  const tAc = txt(g, 496, 86, "", { fill: "#ff9b80", "font-size": 12, "text-anchor": "middle" });
  // check valve
  el("path", { d: `M600,${pipeY - 14} L620,${pipeY} L600,${pipeY + 14} z`, fill: "#8a9bb0" }, g); el("line", { x1: 622, y1: pipeY - 14, x2: 622, y2: pipeY + 14, stroke: "#8a9bb0", "stroke-width": 3 }, g);
  // ---------------- tank
  const tkG = el("g", { cursor: "pointer" }, g);
  const tankShell = el("rect", { x: 700, y: 95, width: 130, height: 270, rx: 60, fill: "#1b2534", stroke: "#a8b6c8", "stroke-width": 4 }, tkG);
  const tankFill = el("rect", { x: 706, y: 101, width: 118, height: 258, rx: 55, fill: "#2b6aa3", opacity: .8 }, tkG);
  txt(g, 765, 385, "STORAGE TANK", { "text-anchor": "middle", fill: "#9fb3c8", "font-size": 11, "letter-spacing": ".1em" });
  // pressure gauge
  const gauge = el("g", { transform: "translate(838,88)" }, g);
  el("circle", { r: 34, fill: "#0b1526", stroke: "#8a9bb0", "stroke-width": 3 }, gauge);
  for (let i = 0; i <= 10; i++) { const a = (-225 + i * 27) * Math.PI / 180; el("line", { x1: 26 * Math.cos(a), y1: 26 * Math.sin(a), x2: 31 * Math.cos(a), y2: 31 * Math.sin(a), stroke: "#9fb3c8" }, gauge); }
  const needle = el("line", { x1: 0, y1: 0, x2: 0, y2: -26, stroke: "#38c6f4", "stroke-width": 3 }, gauge);
  const tGauge = txt(gauge, 0, 18, "", { "text-anchor": "middle", "font-size": 10, fill: "#fff" });
  const tankHeat = [0, 1].map(i => el("line", { x1: 836, y1: 150 + i * 180, x2: 880, y2: 150 + i * 180, stroke: "#ff6a4a", "stroke-width": 4, "marker-end": "url(#ahot)" }, g));
  const tWall = txt(g, 842, 362, "", { fill: "#ff9b80", "font-size": 12 });
  const tTank = [txt(g, 712, 200, "", { "font-size": 13, "font-weight": 700 }), txt(g, 712, 220, "", { "font-size": 12 }), txt(g, 712, 240, "", { "font-size": 12 }), txt(g, 712, 260, "", { "font-size": 12 }), txt(g, 712, 280, "", { "font-size": 12 })];
  // vent / launch valve
  const vent = el("g", { transform: `translate(910,${pipeY})`, cursor: "pointer" }, g);
  el("rect", { x: -24, y: -32, width: 48, height: 52, fill: "transparent" }, vent);
  el("path", { d: "M-16,-14 L0,0 L-16,14 z M16,-14 L0,0 L16,14 z", fill: "#8a9bb0" }, vent);
  const ventStem = el("line", { x1: 0, y1: 0, x2: 0, y2: -28, stroke: "#8a9bb0", "stroke-width": 3 }, vent);
  txt(g, 965, 292, "LAUNCH / VENT VALVE", { "text-anchor": "middle", fill: "#9fb3c8", "font-size": 11, "letter-spacing": ".08em" });
  const tVent = txt(g, 965, 272, "", { fill: "#6ec8ff", "font-size": 12, "text-anchor": "middle" });
  // stream state labels
  const tS1 = txt(g, 35, 205, "", { fill: "#6ec8ff", "font-size": 12 }), tS2 = txt(g, 270, 205, "", { fill: "#6ec8ff", "font-size": 11.5 }), tS3 = txt(g, 548, 205, "", { fill: "#6ec8ff", "font-size": 12 });
  txt(g, 35, 190, "① inlet", { fill: "#9fb3c8", "font-size": 11 }); txt(g, 270, 190, "② comp. exit", { fill: "#9fb3c8", "font-size": 11 }); txt(g, 548, 190, "③ line", { fill: "#9fb3c8", "font-size": 11 });
  // ---------------- instrument panel (dial gauges + status lamps), values from the solver series
  el("rect", { x: 8, y: 468, width: 1084, height: 92, rx: 10, fill: "#0a1424", stroke: "rgba(56,198,244,.35)" }, g);
  const arcPath = (r, f0, f1) => { const a0 = (-225 + 270 * f0) * Math.PI / 180, a1 = (-225 + 270 * f1) * Math.PI / 180;
    return `M${r * Math.cos(a0)},${r * Math.sin(a0)} A${r},${r} 0 ${(f1 - f0) * 270 > 180 ? 1 : 0} 1 ${r * Math.cos(a1)},${r * Math.sin(a1)}`; };
  function dial(cx, title, lo, hi, red, mark) {
    const G = el("g", { transform: `translate(${cx},514)` }, g);
    el("circle", { r: 34, fill: "#07101d", stroke: "#8a9bb0", "stroke-width": 2.5 }, G);
    el("path", { d: arcPath(28, 0, 1), stroke: "#3b4a5e", "stroke-width": 5, fill: "none" }, G);
    if (red !== null && red < hi) el("path", { d: arcPath(28, Math.max(0, (red - lo) / (hi - lo)), 1), stroke: "#ff4d4d", "stroke-width": 5, fill: "none" }, G);
    if (mark !== null && mark > lo && mark < hi) { const a = (-225 + 270 * (mark - lo) / (hi - lo)) * Math.PI / 180;
      el("line", { x1: 22 * Math.cos(a), y1: 22 * Math.sin(a), x2: 33 * Math.cos(a), y2: 33 * Math.sin(a), stroke: "#ffb020", "stroke-width": 3 }, G); }
    for (let i = 0; i <= 10; i++) { const a = (-225 + i * 27) * Math.PI / 180; el("line", { x1: 22 * Math.cos(a), y1: 22 * Math.sin(a), x2: 25 * Math.cos(a), y2: 25 * Math.sin(a), stroke: "#9fb3c8" }, G); }
    const nd = el("line", { x1: 0, y1: 0, x2: 0, y2: -26, stroke: "#38c6f4", "stroke-width": 3, "stroke-linecap": "round" }, G);
    el("circle", { r: 4, fill: "#cfd8e3" }, G);
    txt(g, cx + 44, 500, title, { fill: "#9fb3c8", "font-size": 10.5, "letter-spacing": ".08em" });
    const val = txt(g, cx + 44, 522, "", { "font-size": 16, "font-weight": 700, fill: "#fff" });
    const sub = txt(g, cx + 44, 539, "", { "font-size": 10.5, fill: "#9fb3c8" });
    return { set(v, txtv, subv, warn) { const f = Math.min(1, Math.max(0, (v - lo) / (hi - lo))); nd.setAttribute("transform", `rotate(${-225 + 270 * f + 90})`);
      nd.setAttribute("stroke", warn ? "#ff4d4d" : "#38c6f4"); val.textContent = txtv; sub.textContent = subv; val.setAttribute("fill", warn ? "#ff6a4a" : "#fff"); } };
  }
  const T2hi = Math.max(...S.T2, D.T2_limit) - K0 + 20, T2lo = Math.min(D.T_in - K0, 0);
  const Prt = D.P_rating || 1.2e6, Phi_ = Math.max(Prt, ...S.P) * 1.08;
  const Tt_lo = Math.min(...S.T) - K0 - 5, Tt_hi = Math.max(...S.T) - K0 + 5;
  const gPow = dial(48, "MOTOR POWER", 0, Math.max(...S.W_elec, 1) * 1.1, null, null);
  const gT2 = dial(250, "COMP. EXIT T₂", T2lo, T2hi, D.T2_limit - K0, null);
  const gP = dial(452, "TANK PRESSURE", 0, Phi_ / 1000, Prt / 1000, D.P_gauge_max ? D.P_gauge_max / 1000 : null);
  const gT = dial(654, "TANK TEMPERATURE", Tt_lo, Tt_hi, null, null);
  const lamp = (x, y, label) => { const c = el("circle", { cx: x, cy: y, r: 7, fill: "#22303f", stroke: "#4b5d73" }, g); txt(g, x + 14, y + 4, label, { "font-size": 11, fill: "#9fb3c8" }); return c; };
  const lRun = lamp(842, 496, "COMPRESSOR RUNNING"), lSw = lamp(842, 528, D.P_gauge_max ? `SWITCH ARMED ${f1(D.P_gauge_max / 1000, 0)} kPa` : "PRESSURE SWITCH OFF");
  const lVent = lamp(1002, 496, "VALVE OPEN"), lOver = lamp(1002, 528, "OVER LIMIT");
  lSw.setAttribute("fill", D.P_gauge_max ? "#38c6f4" : "#22303f");
  // ---------------- "what changed" highlight: the components the last change acts on
  const HLBOX = { inlet: [22, 178, 138, 72], motor: [163, 318, 74, 54], comp: [143, 168, 114, 142], ac: [383, 150, 154, 162],
    tank: [690, 48, 186, 348], vent: [884, 200, 52, 56] };
  (D.hl || []).forEach(k => { const b = HLBOX[k]; if (!b) return;
    el("rect", { x: b[0], y: b[1], width: b[2], height: b[3], rx: 12, fill: "none", stroke: "#ffd84a", "stroke-width": 3.5, class: "hlr" }, g); });
  if (D.changed) txt(g, 550, 24, `CHANGED: ${D.changed}`, { "text-anchor": "middle", fill: "#ffd84a", "font-size": 13, "font-weight": 700, "letter-spacing": ".06em" });
  // particles
  const parts = [];
  const lanes = [[30, 150], [250, 390], [530, 690]];
  for (let i = 0; i < 36; i++) parts.push({ el: el("circle", { r: 4, fill: "#6ec8ff" }, g), u: i / 36 });
  const ventParts = []; for (let i = 0; i < 10; i++) ventParts.push({ el: el("circle", { r: 4, fill: "#6ec8ff" }, g), u: i / 10 });
  // status strip
  const status = txt(g, 20, 455, "", { fill: "#9fb3c8", "font-size": 12 });
  // ---------------- controls
  const bar = document.createElement("div"); bar.className = "bar"; root.appendChild(bar);
  const mkb = (label, fn) => { const b = document.createElement("button"); b.textContent = label; b.onclick = fn; bar.appendChild(b); return b; };
  let t = 0, playing = true, speed = Math.max(tEnd / 20, 1), thermal = false;
  const bPlay = mkb("Pause", () => { playing = !playing; bPlay.textContent = playing ? "Pause" : "Play"; });
  mkb("Reset", () => { t = 0; });
  const speeds = [0.25, 1, Math.max(tEnd / 20, 1), Math.max(tEnd / 8, 2)];
  const bSpd = mkb(`Speed ×${f1(speed, 1)}`, () => { const i = (speeds.indexOf(speed) + 1) % speeds.length; speed = speeds[i]; bSpd.textContent = `Speed ×${f1(speed, speed < 1 ? 2 : 1)}`; });
  const bTh = mkb("Thermal Vision", () => { thermal = !thermal; bTh.classList.toggle("on", thermal); });
  const scrub = document.createElement("input"); scrub.type = "range"; scrub.min = 0; scrub.max = 1000; scrub.value = 0; bar.appendChild(scrub);
  scrub.oninput = () => { t = +scrub.value / 1000 * tEnd; playing = false; bPlay.textContent = "Play"; };
  const clock = document.createElement("span"); clock.className = "clock"; bar.appendChild(clock);
  const hint = document.createElement("span"); hint.className = "hint"; hint.textContent = "Click the motor, compressor, aftercooler, tank or valve to inspect it"; bar.appendChild(hint);
  const info = document.createElement("div"); info.className = "info"; root.appendChild(info);
  let selected = null;
  comp.onclick = () => { selected = "comp"; }; acG.onclick = () => { selected = "ac"; }; tkG.onclick = () => { selected = "tank"; };
  moG.onclick = () => { selected = "motor"; }; vent.onclick = () => { selected = "vent"; };
  // ---------------- interpolation
  function at(k, tt) {
    const T = S.t; let lo = 0, hi = N - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (T[mid] <= tt) lo = mid; else hi = mid; }
    const f = Math.min(1, Math.max(0, (tt - T[lo]) / Math.max(T[hi] - T[lo], 1e-12)));
    return S[k][lo] + (S[k][hi] - S[k][lo]) * f;
  }
  const Tmin = Math.min(...S.T, D.T_amb) - K0 - 5, Tmax = Math.max(...S.T2) - K0 + 5;
  const tcol = (TK) => cmap(((TK - K0) - Tmin) / (Tmax - Tmin));
  const Pmax = Math.max(D.P_gauge_max || 0, ...S.P) * 1.1;
  const mdotMax = Math.max(...S.m_in, 1e-9), WMax = Math.max(...S.W_elec, 1e-9), QacMax = Math.max(...S.Q_ac.map(Math.abs), 1e-9), QwMax = Math.max(...S.Q_wall.map(Math.abs), 1e-9);
  let last = performance.now(), raf = 0, ang = 0;
  let det = 0;
  function frame(now) {
    if (stopped) return;
    if (!root.isConnected) { if (++det > 20) { root.__s.stop(); return; } } else det = 0;   // left the page: stop for good
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (playing) { t += dt * speed; if (t > tEnd) { t = tEnd; playing = false; bPlay.textContent = "Play"; } scrub.value = Math.round(t / tEnd * 1000); }
    const P = at("P", t), T = at("T", t), m = at("m", t), T2 = at("T2", t), T3 = at("T3", t), mi = at("m_in", t), me = at("m_out", t);
    const W = at("W_elec", t), Wc = at("W_comp", t), Qac = at("Q_ac", t), Qw = at("Q_wall", t), U = at("U", t), Phi = at("Phi", t), r = at("r", t);
    const on = mi > 1e-12;
    clock.textContent = `t = ${f1(t, 1)} s / ${f1(tEnd, 0)} s`;
    ang += dt * (on ? 900 * (0.3 + 0.7 * mi / mdotMax) : 0); imp.setAttribute("transform", `rotate(${ang})`);
    // particles
    parts.forEach((p, i) => {
      const lane = lanes[i % 3]; p.u = (p.u + dt * (on ? 0.35 + 0.8 * mi / mdotMax : 0)) % 1;
      p.el.setAttribute("cx", lane[0] + p.u * (lane[1] - lane[0])); p.el.setAttribute("cy", pipeY + Math.sin(i * 3.7) * 4);
      p.el.setAttribute("opacity", on ? 0.9 : 0.0);
      p.el.setAttribute("fill", thermal ? tcol(i % 3 === 0 ? D.T_in : i % 3 === 1 ? T2 : T3) : "#6ec8ff");
    });
    ventParts.forEach((p, i) => { p.u = (p.u + dt * (me > 0 ? 1.2 : 0)) % 1; p.el.setAttribute("cx", 830 + p.u * 200); p.el.setAttribute("cy", pipeY + Math.sin(i * 2.1) * 4); p.el.setAttribute("opacity", me > 1e-12 ? 0.9 : 0); });
    ventStem.setAttribute("stroke", me > 1e-12 ? "#6ec8ff" : "#8a9bb0");
    // arrows sized by computed power / heat rates
    const sw = (v, vmax) => 1.5 + 9 * Math.min(Math.abs(v) / vmax, 1);
    elecArrow.setAttribute("stroke-width", on ? sw(W, WMax) : 0); shaftArrow.setAttribute("stroke-width", on ? sw(Wc, WMax) : 0);
    acHeat.forEach(a => a.setAttribute("stroke-width", on ? sw(Qac, QacMax) : 0));
    tankHeat.forEach(a => { a.setAttribute("stroke-width", Math.abs(Qw) > 1e-3 ? sw(Qw, QwMax) : 0); if (Qw > 0) { a.setAttribute("x1", 880); a.setAttribute("x2", 836); } else { a.setAttribute("x1", 836); a.setAttribute("x2", 880); } });
    // thermal colouring
    compBody.setAttribute("fill", thermal ? tcol(T2) : "#3b4656"); acBody.setAttribute("fill", thermal ? tcol((T2 + T3) / 2) : "#3b4656");
    tankFill.setAttribute("fill", thermal ? tcol(T) : "#2b6aa3");
    const rho = m / D.V; const rhoMax = Math.max(...S.m) / D.V; tankFill.setAttribute("opacity", thermal ? 0.95 : 0.25 + 0.7 * rho / rhoMax);
    // gauge
    const a = -225 + 270 * Math.min(P / Pmax, 1); needle.setAttribute("transform", `rotate(${a + 90})`);
    tGauge.textContent = `${f1(P / 1000, 0)} kPa`;
    // labels
    tElec.textContent = on ? `Ẇ_elec = ${f1(W, 0)} W` : "motor off"; tShaft.textContent = on ? `Ẇ_c = ${f1(Wc, 0)} W (in)` : "";
    tAc.textContent = on ? `Q̇_ac = ${f1(Qac, 0)} W` : "";
    tWall.textContent = `Q̇_wall = ${f1(Qw, 1)} W`;
    tVent.textContent = me > 1e-12 ? `ṁ_e = ${f1(me * 1000, 2)} g/s` : "closed";
    tS1.textContent = `${f1(D.P_in / 1000, 0)} kPa, ${f1(D.T_in - K0, 1)} °C`;
    tS2.textContent = on ? `${f1(P / 1000 + D.dP_line / 1000, 0)} kPa, ${f1(T2 - K0, 1)} °C` : "—";
    tS3.textContent = on ? `${f1(T3 - K0, 1)} °C` : "—";
    tTank[0].textContent = `P = ${f1(P / 1000, 1)} kPa`; tTank[1].textContent = `T = ${f1(T - K0, 1)} °C`; tTank[2].textContent = `m = ${f1(m * 1000, 2)} g`;
    tTank[3].textContent = `U = ${f1(U / 1000, 2)} kJ`; tTank[4].textContent = `Φ = ${f1(Phi / 1000, 2)} kJ`;
    for (const tt of tTank) tt.setAttribute("fill", thermal ? "#ffffff" : "#dfe9f3");
    status.textContent = `${on ? "COMPRESSOR RUNNING" : "COMPRESSOR STOPPED"}   ·   pressure ratio r = ${f1(r, 2)}   ·   dm/dt = ${f1((mi - me) * 1000, 3)} g/s   ·   ` +
      (!on ? "" : T2 > D.T2_limit ? "⚠ DISCHARGE TEMPERATURE OVER LIMIT" : `discharge temperature margin ${f1(D.T2_limit - T2, 0)} K`) + (thermal ? `   ·   Thermal scale ${f1(Tmin, 0)}–${f1(Tmax, 0)} °C` : "");
    status.setAttribute("fill", T2 > D.T2_limit && on ? "#ff6a4a" : "#9fb3c8");
    // instrument panel
    gPow.set(on ? W : 0, on ? `${f1(W, 0)} W` : "0 W", on ? `shaft ${f1(-Wc, 0)} W` : "motor off", false);
    gT2.set(on ? T2 - K0 : D.T_in - K0, on ? `${f1(T2 - K0, 0)} °C` : "—", `limit ${f1(D.T2_limit - K0, 0)} °C`, on && T2 > D.T2_limit);
    gP.set(P / 1000, `${f1(P / 1000, 0)} kPa`, `rating ${f1(Prt / 1000, 0)} kPa`, P > Prt);
    gT.set(T - K0, `${f1(T - K0, 1)} °C`, `air around ${f1(D.T_amb - K0, 0)} °C`, false);
    lRun.setAttribute("fill", on ? "#5dff9b" : "#22303f");
    lVent.setAttribute("fill", me > 1e-12 ? "#6ec8ff" : "#22303f");
    lOver.setAttribute("fill", (on && T2 > D.T2_limit) || P > Prt ? "#ff4d4d" : "#22303f");
    // inspector
    if (selected) {
      info.style.display = "block";
      let h = `<span class="x" id="xx">✕</span>`;
      if (selected === "comp") h += `<b class="h">Compressor — SSSF control volume</b><br>Mass: ṁ_i = ṁ_e = ${f1(mi * 1000, 3)} g/s (nothing stored)<br>
        <span class="eq">Ẇ = ṁ (h_i − h_e) = ṁ C_p (T_1 − T_2)</span><br>= ${f1(mi * 1000, 3)}e-3 × 1004 × (${f1(D.T_in, 1)} − ${f1(T2, 1)}) = <b>${f1(Wc, 1)} W</b><br>
        Exit temperature (η_s model): <span class="eq">T_2 = T_1 + T_1(r^((k−1)/k) − 1)/η_s</span>, r = ${f1(r, 3)} → T_2 = ${f1(T2 - K0, 1)} °C<br>
        <i>Why it heats:</i> compression work is added to the gas's enthalpy; with irreversibility (η_s < 1) even more work becomes internal energy.`;
      if (selected === "ac") h += `<b class="h">Aftercooler — SSSF control volume</b><br><span class="eq">Q̇ = ṁ C_p (T_3 − T_2)</span>, Ẇ = 0<br>= ${f1(mi * 1000, 3)}e-3 × 1004 × (${f1(T3, 1)} − ${f1(T2, 1)}) = <b>${f1(Qac, 1)} W</b><br>
        <span class="eq">T_3 = T_2 − ε (T_2 − T_amb)</span>, ε = ${D.eps}<br><i>Why:</i> cooling the air before it enters the tank lowers the energy stored as internal energy, so less pressure is lost later as the tank cools.`;
      if (selected === "motor") h += `<b class="h">Drive motor</b><br>Electrical power in: <b>${f1(W, 0)} W</b><br>Shaft power to the compressor: ${f1(-Wc, 0)} W<br>
        <span class="eq">Ẇ_elec = |Ẇ_c| / η_motor</span>, η_motor = ${f1(D.eta_motor, 2)}<br>Lost as heat in the motor: ${f1(W + Wc, 0)} W<br>
        <i>Why:</i> no motor is perfect; the difference between electrical input and shaft output warms the motor.`;
      if (selected === "vent") h += `<b class="h">Launch / vent valve — orifice (nozzle CV)</b><br>${me > 1e-12 ? `Open: ṁ_e = <b>${f1(me * 1000, 2)} g/s</b> leaving the tank` : "Closed: no flow"}<br>
        <span class="eq">h_i = h_e + V_e²/2</span>, choked when P_amb/P ≤ 0.528<br>Tank pressure now ${f1(P / 1000, 0)} kPa<br>
        <i>Why it matters:</i> this valve feeds the catapult. Air that leaves takes its stored exergy with it.`;
      if (selected === "tank") h += `<b class="h">Tank — transient (USUF) control volume</b><br><span class="eq">dm/dt = ṁ_i − ṁ_e</span> = ${f1((mi - me) * 1000, 3)} g/s<br>
        <span class="eq">dU/dt = Q̇ − Ẇ + ṁ_i h_i − ṁ_e h_e</span>, Ẇ = 0 (rigid)<br>= ${f1(Qw, 2)} + ${f1(mi * 1004 * T3, 1)} − ${f1(me * 1004 * T, 1)} = <b>${f1(Qw + mi * 1004 * T3 - me * 1004 * T, 1)} W</b><br>
        <span class="eq">P = m R T / V</span> = ${f1(m * 1000, 2)}e-3 × 287 × ${f1(T, 1)} / ${D.V} = <b>${f1(P / 1000, 1)} kPa</b><br>
        <i>Flow vs storage:</i> entering air carries h = u + Pv; stored air holds only u, so the flow work Pv heats the tank (k T_i effect).`;
      if (info.__h !== h) { info.__h = h; info.innerHTML = h; info.querySelector("#xx").onclick = () => { selected = null; info.__h = null; info.style.display = "none"; }; }
    }
    if (!(D.dbg || "").includes("noloop")) raf = requestAnimationFrame(frame);
  }
  const LOOPS = (window.__AT_LOOPREG = window.__AT_LOOPREG || new Set()), loopId = {};
  LOOPS.add(loopId); window.__AT_LOOPS = LOOPS.size;
  let stopped = false;
  raf = requestAnimationFrame(frame);
  root.__s.stop = () => { if (stopped) return; stopped = true; cancelAnimationFrame(raf); LOOPS.delete(loopId); window.__AT_LOOPS = LOOPS.size; };
}
