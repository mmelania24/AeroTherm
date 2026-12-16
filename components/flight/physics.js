// =====================================================================================================
// AEROTHERM flight physics — LINE-BY-LINE MIRROR of engine/flight.py, engine/atmosphere.py,
// engine/terrain.py, engine/propeller.py and engine/electric.py.  Any change there must be repeated here.
// Units: SI (m, s, kg, N, W, J, K).  World: x east, y up, z SOUTH.  Heading psi clockwise from north.
// =====================================================================================================
const PHYS = (() => {
  const G0 = 9.80665, R_AIR = 287.0;
  const ISA_T0 = 288.15, ISA_P0 = 101325.0, ISA_L = 0.0065, ISA_EXP = G0 / (R_AIR * ISA_L);
  const DT = 1.0 / 120.0, ALPHA_TRIM = 0.04, CY_BETA = 0.6, BANK_MAX = 1.3, PITCH_MAX = 1.4;
  const CRASH_SINK = 3.0, SAFE_SINK = 1.5;
  const OCV_EMPTY = 3.5, OCV_FULL = 4.2;
  const RUNWAY = { x0: -9, x1: 9, z0: -300, z1: 0 };

  function isa(h, dT) {
    const Tstd = ISA_T0 - ISA_L * h;
    const P = ISA_P0 * Math.pow(Tstd / ISA_T0, ISA_EXP);
    const T = Tstd + dT;
    return [T, P, P / (R_AIR * T)];
  }
  function smoothstep(e0, e1, x) { const t = Math.min(Math.max((x - e0) / (e1 - e0), 0), 1); return t * t * (3 - 2 * t); }
  function height(x, z) {
    const hills = 14.0 * Math.sin(x * 0.0061 + 1.3) * Math.cos(z * 0.0047 + 0.4)
      + 7.0 * Math.sin(x * 0.013 + z * 0.011) + 4.0 * Math.cos(z * 0.023 - x * 0.017) + 16.0;
    const mountain = 260.0 * Math.exp(-((x + 900) ** 2 + (z + 1500) ** 2) / (2 * 350 ** 2))
      + 170.0 * Math.exp(-((x + 350) ** 2 + (z + 1950) ** 2) / (2 * 260 ** 2));
    const lake = -38.0 * Math.exp(-((x - 650) ** 2 + (z + 650) ** 2) / (2 * 170 ** 2));
    const d = Math.hypot(x - 0.0, (z + 150.0) * 0.8);
    const w = smoothstep(230.0, 420.0, d);
    return w * (hills + lake) + mountain;
  }
  function onRunway(x, z) { return x >= RUNWAY.x0 && x <= RUNWAY.x1 && z >= RUNWAY.z0 && z <= RUNWAY.z1; }
  function ocvCell(soc) { soc = Math.min(Math.max(soc, 0), 1); return OCV_EMPTY + (OCV_FULL - OCV_EMPTY) * soc; }
  function hAeff(h0, h1, V) { return h0 + h1 * Math.pow(Math.max(V, 0) / 10.0, 0.8); }
  function thrustFromPower(P, V, rho, A) {
    if (P <= 0) return 0.0;
    V = Math.max(V, 0.0);
    let T = Math.pow(2.0 * rho * A * P * P, 1.0 / 3.0);
    if (V > 0) T = Math.min(T, P / V);
    for (let i = 0; i < 12; i++) {
      const s = Math.sqrt(0.25 * V * V + T / (2.0 * rho * A));
      const vi = -0.5 * V + s;
      const f = T * (V + vi) - P;
      const df = (V + vi) + T / (4.0 * rho * A * s);
      T = Math.max(T - f / df, 1e-9);
    }
    return T;
  }

  function newState(p, env, x = 0.0, z = -10.0, psi = 0.0, y = null, V0 = 0.0, airborne = false) {
    const hg = height(x, z);
    if (y === null) y = hg + p.gear_h;
    const fx = Math.sin(psi), fz = -Math.cos(psi);
    const T0 = env.T_ground !== undefined ? env.T_ground : isa(env.elev || 0, env.dT || 0)[0];
    return { t: 0, x, y, z, vx: V0 * fx, vy: 0, vz: V0 * fz, psi, th: 0, phi: 0,
      soc: env.soc0 !== undefined ? env.soc0 : 1.0, Tb: T0, Te: T0, Tm: T0, Tb0: T0, Te0: T0, Tm0: T0,
      on_ground: !airborne, crashed: false, crash_reason: "", landed: false, esc_cut: false,
      touch_sink: 0, touch_speed: 0, touch_x: 0, touch_z: 0, touch_runway: false, n_touch: 0,
      E_chem: 0, Q_b: 0, Q_e: 0, Q_m: 0, W_shaft: 0, E_thrust: 0, E_prop_loss: 0,
      Qout_b: 0, Qout_e: 0, Qout_m: 0, W_drag: 0, W_grav: 0, W_fric: 0, W_aero_other: 0,
      dist: 0, max_Tb: T0, max_Te: T0, max_Tm: T0 };
  }

  function step(s, c, p, env, dt) {
    const [T_amb, P_amb, rho] = isa((env.elev || 0) + Math.max(s.y, -400.0), env.dT || 0);
    const m = p.mass;
    const cps = Math.cos(s.psi), sps = Math.sin(s.psi), cth = Math.cos(s.th), sth = Math.sin(s.th);
    const cph = Math.cos(s.phi), sph = Math.sin(s.phi);
    const fx = sps * cth, fy = sth, fz = -cps * cth;
    const r0x = cps, r0y = 0.0, r0z = sps;
    const u0x = r0y * fz - r0z * fy, u0y = r0z * fx - r0x * fz, u0z = r0x * fy - r0y * fx;
    const rx = r0x * cph - u0x * sph, ry = r0y * cph - u0y * sph, rz = r0z * cph - u0z * sph;
    const ux = u0x * cph + r0x * sph, uy = u0y * cph + r0y * sph, uz = u0z * cph + r0z * sph;
    let vx = s.vx, vy = s.vy, vz = s.vz;
    const V = Math.sqrt(vx * vx + vy * vy + vz * vz);
    const vf = vx * fx + vy * fy + vz * fz, vu = vx * ux + vy * uy + vz * uz, vr = vx * rx + vy * ry + vz * rz;
    let alpha, beta, vhx, vhy, vhz;
    if (V > 0.5) {
      alpha = Math.atan2(-vu, vf); beta = Math.asin(Math.max(-1, Math.min(1, vr / V)));
      vhx = vx / V; vhy = vy / V; vhz = vz / V;
    } else { alpha = 0; beta = 0; vhx = fx; vhy = fy; vhz = fz; }
    const qd = 0.5 * rho * V * V;
    // aerodynamics
    const flaps = c.flaps ? 1.0 : 0.0;
    const CL0 = p.CL0 + flaps * p.flap_dCL, CLmax = p.CLmax + flaps * p.flap_dCL * 0.8;
    const a_s = (CLmax - CL0) / p.CLa;
    let CL, stalled;
    if (alpha <= a_s) { CL = Math.max(CL0 + p.CLa * alpha, -0.8); stalled = false; }
    else { CL = Math.max(CLmax - 2.0 * (alpha - a_s), 0.35 * CLmax); stalled = true; }
    const gear_down = (!p.retract) || (c.gear !== undefined ? c.gear : true);
    const CD0 = p.CD0 + (gear_down ? p.CD0_gear_down : p.CD0_gear_up) + flaps * p.flap_dCD;
    const CD = CD0 + CL * CL / (Math.PI * p.e * p.AR) + (stalled ? 1.0 * (alpha - a_s) : 0.0);
    const L = qd * p.S * CL, D = qd * p.S * CD, Y = -CY_BETA * qd * p.S * beta;
    const ud = ux * vhx + uy * vhy + uz * vhz;
    let lx = ux - ud * vhx, ly = uy - ud * vhy, lz = uz - ud * vhz;
    const ln = Math.sqrt(lx * lx + ly * ly + lz * lz);
    if (ln > 1e-9) { lx /= ln; ly /= ln; lz /= ln; }
    // propulsion
    let tau = Math.max(0, Math.min(1, c.throttle || 0));
    if ((c.motor === false) || s.soc <= 0 || s.crashed) tau = 0;
    if (s.esc_cut) tau = Math.min(tau, 0.5);
    const P_cmd = tau * p.P_shaft_max;
    const Vo = p.Ns * ocvCell(s.soc), Rp = p.Ns * p.R_cell / p.Np;
    let P_min = P_cmd / p.eta_m, P_t = P_min / p.eta_esc, limited = false, I;
    if (P_t > 0) {
      const disc = Vo * Vo - 4.0 * Rp * P_t;
      if (disc < 0) { I = Vo / (2 * Rp); P_t = Vo * I - I * I * Rp; P_min = P_t * p.eta_esc; limited = true; }
      else I = (Vo - Math.sqrt(disc)) / (2 * Rp);
    } else { I = 0; P_t = 0; P_min = 0; }
    const P_shaft = P_min * p.eta_m, Q_batt = I * I * Rp, Q_esc = P_t * (1 - p.eta_esc), Q_mot = P_min * (1 - p.eta_m);
    const P_chem = Vo * I, Vax = Math.max(vf, 0);
    const A_disk = Math.PI * p.D_prop * p.D_prop / 4.0;
    const T = thrustFromPower(p.eta_prof * P_shaft, Vax, rho, A_disk);
    const vi = T > 0 ? (-0.5 * Vax + Math.sqrt(0.25 * Vax * Vax + T / (2 * rho * A_disk))) : 0;
    // lumped thermal
    const cf = env.cooling_factor !== undefined ? env.cooling_factor : 1.0;
    const hb = hAeff(p.hA0_b, p.hA1_b * cf, p.cool_frac * V), he = hAeff(p.hA0_e, p.hA1_e * cf, p.cool_frac * V);
    const hm = hAeff(p.hA0_m, p.hA1_m * cf, Vax + 2 * vi);
    const qob = hb * (s.Tb - T_amb), qoe = he * (s.Te - T_amb), qom = hm * (s.Tm - T_amb);
    s.Tb += dt * (Q_batt - qob) / p.mc_batt; s.Te += dt * (Q_esc - qoe) / p.mc_esc; s.Tm += dt * (Q_mot - qom) / p.mc_mot;
    if (s.Te > p.T_lim_e + 273.15) s.esc_cut = true; else if (s.Te < p.T_lim_e + 263.15) s.esc_cut = false;
    s.soc = Math.max(0, s.soc - I * dt / (3600 * p.Np * p.C_cell));
    // forces
    const Fx = L * lx - D * vhx + Y * rx + T * fx;
    const Fy = L * ly - D * vhy + Y * ry + T * fy - m * G0;
    const Fz = L * lz - D * vhz + Y * rz + T * fz;
    // attitude kinematics
    const eff = Math.min(1, Math.pow(V / p.V_ctrl, 2));
    const elev = Math.max(-1, Math.min(1, c.elevator || 0)), ail = Math.max(-1, Math.min(1, c.aileron || 0));
    const rud = Math.max(-1, Math.min(1, c.rudder || 0));
    const a_cmd = ALPHA_TRIM + elev * p.alpha_cmd_max;
    const qb = p.k_alpha * eff * (a_cmd - alpha);
    const level_gain = ((c.assist !== false) && Math.abs(ail) < 0.05) ? 1.5 : 0.25;
    const pb = ail * p.p_max * eff - level_gain * s.phi * eff;
    const rb = rud * p.r_max * eff + p.k_beta * beta * eff;
    s.phi += dt * (pb + (qb * sph + rb * cph) * Math.tan(s.th));
    s.th += dt * (qb * cph - rb * sph);
    s.psi += dt * (qb * sph + rb * cph) / cth;
    s.phi = Math.max(-BANK_MAX, Math.min(BANK_MAX, s.phi));
    s.th = Math.max(-PITCH_MAX, Math.min(PITCH_MAX, s.th));
    // translation
    vx += Fx / m * dt; vy += Fy / m * dt; vz += Fz / m * dt;
    s.W_drag += -D * (vhx * vx + vhy * vy + vhz * vz) * dt;
    s.W_grav += -m * G0 * vy * dt;
    s.W_aero_other += (L * (lx * vx + ly * vy + lz * vz) + Y * (rx * vx + ry * vy + rz * vz)) * dt;
    let x = s.x + vx * dt, y = s.y + vy * dt, z = s.z + vz * dt;
    const hg = height(x, z);
    if (y - hg <= p.gear_h && !s.crashed) {
      if (!s.on_ground) {
        const sink = -vy;
        s.n_touch += 1; s.touch_sink = sink; s.touch_speed = Math.sqrt(vx * vx + vz * vz);
        s.touch_x = x; s.touch_z = z; s.touch_runway = onRunway(x, z);
        let reason = "";
        if (hg < 0) reason = "Ditched in the lake";
        else if (sink > CRASH_SINK) reason = "Hard impact: sink rate " + sink.toFixed(1) + " m/s > 3 m/s";
        else if (Math.abs(s.phi) > 0.35) reason = "Wing strike: bank angle too large at touchdown";
        else if (s.th < -0.15) reason = "Nose-first impact";
        else if (p.retract && !gear_down) reason = "Gear-up landing";
        if (reason) { s.crashed = true; s.crash_reason = reason; }
      }
      s.on_ground = true;
      y = hg + p.gear_h;
      vy = !s.crashed ? Math.max(vy, 0) : 0;
      const hx = Math.sin(s.psi), hz = -Math.cos(s.psi);
      const vh = vx * hx + vz * hz;
      vx = vh * hx; vz = vh * hz;
      const mu = p.skid ? p.mu_skid : (c.brakes ? p.mu_brake : p.mu_roll);
      const N = Math.max(m * G0 - L * ly - T * fy, 0);
      const dv = mu * N / m * dt, spd = Math.abs(vh);
      if (s.crashed) { vx *= 0.9; vz *= 0.9; }
      else if (spd > 1e-9) {
        const k = Math.max(0, spd - dv) / spd;
        s.W_fric -= dv < spd ? mu * N * spd * dt : 0.5 * m * spd * spd;
        vx *= k; vz *= k;
      }
      s.psi += dt * rud * 1.2 * Math.min(spd, 8) / 8;
      s.phi *= Math.max(0, 1 - 8 * dt);
      s.th = Math.max(0, Math.min(0.22, s.th));
    } else if (s.on_ground && y - hg > p.gear_h + 0.02) s.on_ground = false;
    s.landed = s.on_ground && !s.crashed && s.n_touch > 0 && Math.hypot(vx, vz) < 0.5;
    s.dist += Math.sqrt(vx * vx + vz * vz) * dt;
    s.x = x; s.y = y; s.z = z; s.vx = vx; s.vy = vy; s.vz = vz;
    s.E_chem += P_chem * dt; s.Q_b += Q_batt * dt; s.Q_e += Q_esc * dt; s.Q_m += Q_mot * dt;
    s.W_shaft += P_shaft * dt; s.E_thrust += T * Vax * dt; s.E_prop_loss += (P_shaft - T * Vax) * dt;
    s.Qout_b += qob * dt; s.Qout_e += qoe * dt; s.Qout_m += qom * dt;
    s.max_Tb = Math.max(s.max_Tb, s.Tb); s.max_Te = Math.max(s.max_Te, s.Te); s.max_Tm = Math.max(s.max_Tm, s.Tm);
    s.t += dt;
    return { V, alpha, beta, CL, CD, L, D, T, v_i: vi, rho, T_amb, P_amb, stalled, I, V_oc: Vo, V_t: Vo - I * Rp,
      P_chem, P_t, P_shaft, Q_batt, Q_esc, Q_mot, qob, qoe, qom, hb, he, hm, limited, tau, vs: vy, agl: y - hg, Vax };
  }
  return { isa, height, onRunway, newState, step, DT, G0, SAFE_SINK, CRASH_SINK };
})();
