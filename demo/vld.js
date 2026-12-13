/*
 * Vacuum Leak Detective: JS port of the Python physics core (src/vld/physics.py, simulate.py),
 * the curve features (features.py) and the rule baseline (diagnose.py).
 * Works in the browser (window.VLD) and in Node (require) with no build step.
 * Internal units are SI: Pa, m, m^3, m^3/s, Pa*m^3/s, s. Sources are cited in the Python files;
 * the JS code mirrors them line by line so the parity test (tests/test_demo.py) can compare.
 */
(function (root) {
  'use strict';

  // --- Constants (see physics.py for sources) ------------------------------------------------
  const R_GAS = 8.314462618;  // J/(mol K), exact
  const M_AIR = 0.0289647;    // kg/mol, dry air
  const T_ROOM = 293.15;      // K
  const ETA_AIR = 1.81e-5;    // Pa s, air at 20 C (TODO in physics.py: confirm 4th digit)
  const P_ATM = 101325.0;     // Pa, exact
  const TORR = P_ATM / 760.0; // Pa per Torr, exact
  const VBAR = Math.sqrt(8 * R_GAS * T_ROOM / (Math.PI * M_AIR)); // mean molecular speed

  // --- Conductance and pumps ------------------------------------------------------------------
  const cMolLong = (d, L) => Math.PI / 12 * VBAR * d ** 3 / L;           // Knudsen long tube
  const cAperture = (d) => VBAR / 4 * Math.PI * d * d / 4;                // thin orifice
  const cMol = (d, L) => 1 / (1 / cMolLong(d, L) + 1 / cAperture(d));     // Dushman sum
  const cVisc = (d, L, p) => Math.PI * d ** 4 * p / (128 * ETA_AIR * L);  // Hagen-Poiseuille
  const lineConductance = (line, p) => line.scale * (cVisc(line.d, line.L, p) + cMol(line.d, line.L));
  const effectiveSpeed = (s, c) => (Number.isFinite(c) ? s * c / (s + c) : s);
  const pumpSeff = (pump, p) => (pump.line ? effectiveSpeed(pump.speed, lineConductance(pump.line, p)) : pump.speed);

  function outgassing(ch, t) {
    if (!ch.q1 || !ch.area) return 0;
    return ch.q1 * ch.area * Math.pow(ch.t1 / (t + ch.t_min), ch.alpha);
  }

  // d(ln P)/dt and d(ln P_t)/dt, identical to physics.rhs_log. pump = null: valve closed.
  function rhs(t, y, ch, pump) {
    const p = Math.exp(y[0]);
    const pt = Math.exp(y[1]);
    const qVirt = ch.c_virtual * (pt - p);
    const qIn = outgassing(ch, t) + ch.q_leak + ch.q_perm + qVirt;
    const qPump = pump ? pumpSeff(pump, p) * (p - pump.p_ult) : 0;
    return [(qIn - qPump) / (ch.volume * p), ch.v_trap > 0 ? -qVirt / (ch.v_trap * pt) : 0];
  }

  // Same mapping as faults.build_system: the fault factors hit the stage in fault_stage.
  function buildSystem(p) {
    const speed = [p.rough_speed, p.turbo_speed];
    const scale = [1, 1];
    if (p.fault_stage === 0 || p.fault_stage === 1) {
      speed[p.fault_stage] *= p.speed_factor;
      scale[p.fault_stage] *= p.conductance_factor;
    }
    return {
      chamber: {
        volume: p.volume, area: p.area, q1: p.q1, alpha: p.alpha, t1: 3600, t_min: 1,
        q_leak: p.q_leak, q_perm: 0, v_trap: p.v_trap, c_virtual: p.c_virtual,
      },
      rough: { speed: speed[0], p_ult: p.rough_p_ult, line: { d: p.rough_d, L: p.rough_L, scale: scale[0] } },
      turbo: { speed: speed[1], p_ult: p.turbo_p_ult, line: { d: p.turbo_d, L: p.turbo_L, scale: scale[1] } },
      p_cross: p.p_cross,
      p0: P_ATM,
    };
  }

  // --- Stiff ODE solver: ROS2 Rosenbrock method with embedded error estimate ----------------
  // Verwer, Spee, Blom, Hundsdorfer, SIAM J. Sci. Comput. 20 (1999) 1456: L-stable, order 2,
  // gamma = 1 + 1/sqrt(2). The first-order solution y + h k1 gives the error estimate.
  const GAMMA = 1 + 1 / Math.SQRT2;
  const RTOL = 1e-7;
  const ATOL = 1e-9; // on ln P

  function jacobian(f, t, y, f0) {
    const J = [[0, 0], [0, 0]];
    for (let j = 0; j < 2; j++) {
      const dy = 1e-7 * Math.max(1, Math.abs(y[j]));
      const y1 = y.slice();
      y1[j] += dy;
      const f1 = f(t, y1);
      J[0][j] = (f1[0] - f0[0]) / dy;
      J[1][j] = (f1[1] - f0[1]) / dy;
    }
    return J;
  }

  function solve2(A, b) {
    const det = A[0][0] * A[1][1] - A[0][1] * A[1][0];
    return [(b[0] * A[1][1] - A[0][1] * b[1]) / det, (A[0][0] * b[1] - b[0] * A[1][0]) / det];
  }

  function ros2Step(f, t, y, h) {
    const f0 = f(t, y);
    const J = jacobian(f, t, y, f0);
    const A = [[1 - GAMMA * h * J[0][0], -GAMMA * h * J[0][1]],
               [-GAMMA * h * J[1][0], 1 - GAMMA * h * J[1][1]]];
    const k1 = solve2(A, f0);
    const f1 = f(t + h, [y[0] + h * k1[0], y[1] + h * k1[1]]);
    const k2 = solve2(A, [f1[0] - 2 * k1[0], f1[1] - 2 * k1[1]]);
    const yNew = [y[0] + 1.5 * h * k1[0] + 0.5 * h * k2[0], y[1] + 1.5 * h * k1[1] + 0.5 * h * k2[1]];
    const err = [0.5 * h * (k1[0] + k2[0]), 0.5 * h * (k1[1] + k2[1])];
    return [yNew, err];
  }

  /*
   * Integrate y' = f(t, y) from (t0, y0), returning y at each time in tOut (increasing, >= t0).
   * Every output time is hit exactly by a step. Optional event g(y): stop where g goes from
   * positive to <= 0 (located by secant iteration); then {stopIndex, tEvent, yEvent} are set.
   */
  function integrate(f, t0, y0, tOut, g) {
    let t = t0;
    let y = y0.slice();
    let h = 1e-3;
    const out = [];
    let k = 0;
    while (k < tOut.length && tOut[k] <= t) { out.push(y.slice()); k++; }
    let guard = 0;
    while (k < tOut.length) {
      if (++guard > 200000) throw new Error('integrate: too many steps');
      const target = tOut[k];
      const hTry = Math.min(h, target - t);
      const [yNew, err] = ros2Step(f, t, y, hTry);
      let e = 0;
      for (let i = 0; i < 2; i++) {
        const sc = ATOL + RTOL * Math.max(Math.abs(y[i]), Math.abs(yNew[i]));
        e = Math.max(e, Math.abs(err[i]) / sc);
      }
      if (e <= 1) {
        if (g && g(y) > 0 && g(yNew) <= 0) {
          // Secant / regula falsi on the step length to land on g = 0.
          let lo = 0; let hi = hTry; let gLo = g(y); let gHi = g(yNew);
          let hc = hTry; let yc = yNew;
          for (let it = 0; it < 60; it++) {
            hc = lo + (hi - lo) * gLo / (gLo - gHi);
            yc = ros2Step(f, t, y, hc)[0];
            const gc = g(yc);
            if (Math.abs(gc) < 1e-10 || hi - lo < 1e-12 * Math.max(1, t)) break;
            if (gc > 0) { lo = hc; gLo = gc; } else { hi = hc; gHi = gc; }
          }
          return { out, stopIndex: k, tEvent: t + hc, yEvent: yc };
        }
        t += hTry;
        y = yNew;
        if (hTry === target - t + hTry && Math.abs(t - target) <= 1e-9 * Math.max(1, target)) t = target;
        while (k < tOut.length && tOut[k] <= t * (1 + 1e-15)) { out.push(y.slice()); k++; }
      }
      const factor = Math.min(4, Math.max(0.2, 0.9 / Math.sqrt(Math.max(e, 1e-12))));
      h = Math.max(hTry * factor, 1e-12);
    }
    return { out, stopIndex: tOut.length, tEvent: null, yEvent: null };
  }

  // --- Simulations ------------------------------------------------------------------------------
  function logTimeGrid(tEnd, nPoints) {
    // [0] + numpy.logspace(0, log10(tEnd), nPoints - 1)
    const L = Math.log10(tEnd);
    const t = [0];
    for (let i = 0; i < nPoints - 1; i++) t.push(Math.pow(10, (L * i) / (nPoints - 2)));
    t[t.length - 1] = tEnd;
    return t;
  }

  function pumpdown(sys, tEnd, nPoints) {
    const t = logTimeGrid(tEnd, nPoints || 201);
    const ch = sys.chamber;
    const y0 = [Math.log(sys.p0), Math.log(sys.p0)];
    const lnCross = Math.log(sys.p_cross);
    const s1 = integrate((tt, y) => rhs(tt, y, ch, sys.rough), 0, y0, t, (y) => y[0] - lnCross);
    let ys = s1.out;
    const stage = ys.map(() => 0);
    let tCross = null;
    if (s1.tEvent !== null) {
      tCross = s1.tEvent;
      const s2 = integrate((tt, y) => rhs(tt, y, ch, sys.turbo), tCross, s1.yEvent, t.slice(s1.stopIndex));
      ys = ys.concat(s2.out);
      for (let i = 0; i < s2.out.length; i++) stage.push(1);
    }
    return { t, p: ys.map((y) => Math.exp(y[0])), pt: ys.map((y) => Math.exp(y[1])), stage, tCross };
  }

  function rateOfRise(ch, tIso, pStart, ptStart, duration, dt) {
    duration = duration || 300; dt = dt || 1;
    const tRel = [];
    for (let s = 0; s <= duration + dt / 2; s += dt) tRel.push(s);
    const res = integrate((tt, y) => rhs(tt, y, ch, null), tIso, [Math.log(pStart), Math.log(ptStart)],
      tRel.map((s) => tIso + s));
    return { t: tRel, p: res.out.map((y) => Math.exp(y[0])), pt: res.out.map((y) => Math.exp(y[1])) };
  }

  // Pump-down to t_iso, then a 300 s rate-of-rise test (generate.run_scenario, noise-free).
  function simulateScenario(params) {
    const sys = buildSystem(params);
    const pd = pumpdown(sys, params.t_iso, 201);
    const n = pd.p.length - 1;
    const ror = rateOfRise(sys.chamber, params.t_iso, pd.p[n], pd.pt[n], 300, 1);
    return { pd_t: pd.t, pd_p: pd.p, stage: pd.stage, t_cross: pd.tCross, ror_t: ror.t, ror_p: ror.p };
  }

  // --- Features (features.py) -------------------------------------------------------------------
  function timeTo(t, p, target) {
    for (let i = 0; i < p.length; i++) {
      if (p[i] <= target) {
        if (i === 0) return t[0];
        const lp0 = Math.log(p[i - 1]); const lp1 = Math.log(p[i]);
        return t[i - 1] + ((Math.log(target) - lp0) / (lp1 - lp0)) * (t[i] - t[i - 1]);
      }
    }
    return NaN;
  }

  function linSlope(x, y) {
    let mx = 0; let my = 0;
    for (let i = 0; i < x.length; i++) { mx += x[i]; my += y[i]; }
    mx /= x.length; my /= y.length;
    let sxy = 0; let sxx = 0;
    for (let i = 0; i < x.length; i++) { sxy += (x[i] - mx) * (y[i] - my); sxx += (x[i] - mx) ** 2; }
    return sxy / sxx;
  }

  function slopeWindow(t, p, t0, t1) {
    const x = []; const y = [];
    for (let i = 0; i < t.length; i++) if (t[i] >= t0 && t[i] <= t1) { x.push(t[i]); y.push(p[i]); }
    return linSlope(x, y);
  }

  // Least-squares quadratic p = a + b x + c x^2; returns [c, b, a] like numpy.polyfit.
  function quadFit(x, y) {
    const S = [0, 0, 0, 0, 0]; const T = [0, 0, 0];
    for (let i = 0; i < x.length; i++) {
      let xp = 1;
      for (let k = 0; k < 5; k++) { S[k] += xp; if (k < 3) T[k] += xp * y[i]; xp *= x[i]; }
    }
    const M = [[S[0], S[1], S[2], T[0]], [S[1], S[2], S[3], T[1]], [S[2], S[3], S[4], T[2]]];
    for (let c = 0; c < 3; c++) {           // Gaussian elimination with partial pivoting
      let piv = c;
      for (let r = c + 1; r < 3; r++) if (Math.abs(M[r][c]) > Math.abs(M[piv][c])) piv = r;
      [M[c], M[piv]] = [M[piv], M[c]];
      for (let r = 0; r < 3; r++) {
        if (r === c) continue;
        const f = M[r][c] / M[c][c];
        for (let k = c; k < 4; k++) M[r][k] -= f * M[c][k];
      }
    }
    const a = M[0][3] / M[0][0]; const b = M[1][3] / M[1][1]; const cc = M[2][3] / M[2][2];
    return [cc, b, a];
  }

  const ratio = (a, b) => (b > 0 ? a / b : NaN);

  function rorFeatures(t, p) {
    const span = t[t.length - 1];
    const sFirst = slopeWindow(t, p, 0, 60);
    const sLast = slopeWindow(t, p, span - 60, span);
    const sHalf1 = slopeWindow(t, p, 0, span / 2);
    const sHalf2 = slopeWindow(t, p, span / 2, span);
    const [c, b] = quadFit(t.map((v) => v / span), p);
    const rise = b + c;
    return {
      log_ror_slope0: sFirst > 0 ? Math.log10(sFirst) : NaN,
      ror_slope_ratio: ratio(sLast, sFirst),
      ror_curvature: rise > 0 ? (2 * c) / rise : NaN,
      ror_levelling: ratio(sHalf2, sHalf1),
    };
  }

  function pumpdownFeatures(t, p) {
    const f = {
      t_1kPa: timeTo(t, p, 1e3), t_13Pa: timeTo(t, p, 13), t_1Pa: timeTo(t, p, 1),
      't_1e-2Pa': timeTo(t, p, 1e-2), 't_1e-3Pa': timeTo(t, p, 1e-3),
      log_p_end: Math.log10(p[p.length - 1]),
    };
    const tEnd = t[t.length - 1];
    const lx = []; const ly = [];
    for (let i = 0; i < t.length; i++) if (t[i] >= tEnd / 4) { lx.push(Math.log10(t[i])); ly.push(Math.log10(p[i])); }
    f.pd_late_slope = linSlope(lx, ly);
    return f;
  }

  // All features for one scenario; spec data (V, A, nominal speeds, turbo line) from params.
  function extractFeatures(params, sim) {
    const f = Object.assign(pumpdownFeatures(sim.pd_t, sim.pd_p), rorFeatures(sim.ror_t, sim.ror_p));
    f.log_gas_load_per_area = f.log_ror_slope0 + Math.log10(params.volume) - Math.log10(params.area);
    const tauRough = params.volume / params.rough_speed;
    f.t_1kPa_norm = f.t_1kPa / tauRough;
    f.t_13Pa_norm = f.t_13Pa / tauRough;
    const pEnd = Math.pow(10, f.log_p_end);
    const sNom = effectiveSpeed(params.turbo_speed,
      lineConductance({ d: params.turbo_d, L: params.turbo_L, scale: 1 }, pEnd));
    const qRor = Math.pow(10, f.log_ror_slope0) * params.volume;
    f.log_speed_ratio = Math.log10(qRor / (sNom * pEnd));
    return f;
  }

  // --- Rule baseline (diagnose.RuleBaseline.predict_one), with the reason for the verdict -----
  const RATIO_VIRTUAL = 0.80;
  const RATIO_LINEAR = 0.90;
  const SLOPE_FLAT = -0.5;

  function diagnose(f, lim) {
    if (f.log_gas_load_per_area > lim.log_gas_load_per_area) {
      const gas = 'Gas load per wall area is above the normal range';
      if (f.ror_slope_ratio < RATIO_VIRTUAL || f.ror_levelling < RATIO_VIRTUAL) {
        return { label: 'virtual_leak', reason: `${gas}, and the rate of rise is levelling off.` };
      }
      if (f.pd_late_slope > SLOPE_FLAT && f.ror_slope_ratio > RATIO_LINEAR) {
        return { label: 'real_leak', reason: `${gas}, the base pressure is flat and the rate of rise is linear.` };
      }
      return { label: 'high_outgassing', reason: `${gas}, and the pressure keeps falling slowly like outgassing.` };
    }
    if (!(f.t_13Pa_norm <= lim.t_13Pa_norm)) {
      if (!(f.t_1kPa_norm <= lim.t_1kPa_norm)) {
        return { label: 'degraded_pump', reason: 'Roughing is slower than the spec already at high pressure: the roughing pump is weak.' };
      }
      return { label: 'restriction', reason: 'Roughing is only slow near crossover: the roughing line limits the flow.' };
    }
    if (f.log_speed_ratio < lim.log_speed_ratio) {
      return { label: 'degraded_pump', reason: 'Effective turbo speed (RoR gas load / base pressure) is below the spec: weak turbo or restricted turbo line.' };
    }
    return { label: 'normal', reason: 'Gas load, roughing time and effective pumping speed are all within the normal range.' };
  }

  const api = {
    P_ATM, TORR, lineConductance, effectiveSpeed, buildSystem, integrate, pumpdown, rateOfRise,
    simulateScenario, extractFeatures, rorFeatures, pumpdownFeatures, timeTo, diagnose,
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.VLD = api;
})(typeof self !== 'undefined' ? self : this);
