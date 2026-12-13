/*
 * Demo controller: sliders -> scenario parameters -> VLD model -> Plotly figures (MATLAB look).
 * The parameter mapping and presets also load in Node (demo/tests/presets.cjs) without a DOM.
 */
(function (root) {
  'use strict';
  const VLD = root.VLD || (typeof require !== 'undefined' ? require('./vld.js') : null);

  const T_ISO = 1800; // s; the rule limits were learned at this isolation time (faults.T_ISO)

  // Slider definitions. `log` sliders move in decades. Display units are converted to SI in
  // paramsFrom() only.
  const CONTROLS = [
    { id: 'volume', group: 'Chamber', label: 'Volume', unit: 'L', min: 20, max: 100, step: 1, value: 50 },
    { id: 'q1', group: 'Chamber', label: 'Outgassing q₁ (1 h)', unit: 'Pa·m/s', log: true, min: 1e-7, max: 1e-4, value: 2.5e-6 },
    { id: 'alpha', group: 'Chamber', label: 'Outgassing decay α', unit: '', min: 0.5, max: 1.2, step: 0.05, value: 1.0 },
    { id: 'rough_speed', group: 'Pumps and lines', label: 'Roughing pump speed', unit: 'm³/h', min: 1, max: 12, step: 0.1, value: 8.5 },
    { id: 'rough_d', group: 'Pumps and lines', label: 'Roughing line diameter', unit: 'mm', min: 4, max: 40, step: 0.5, value: 25 },
    { id: 'rough_L', group: 'Pumps and lines', label: 'Roughing line length', unit: 'm', min: 0.3, max: 5, step: 0.1, value: 1.2 },
    { id: 'turbo_speed', group: 'Pumps and lines', label: 'Turbo pump speed', unit: 'L/s', min: 20, max: 300, step: 1, value: 245 },
    { id: 'valve', group: 'Pumps and lines', label: 'Gate valve conductance', unit: '%', min: 2, max: 100, step: 1, value: 100 },
    { id: 'q_leak', group: 'Faults', label: 'Real leak rate', unit: 'Pa·m³/s', log: true, min: 1e-11, max: 1e-4, value: 1e-10 },
  ];

  const PRESETS = {
    'Healthy chamber': {},
    'Real leak': { q_leak: 2e-5 },
    'Virtual leak (trapped volume)': { virtual: true },
    'High outgassing (wet chamber)': { q1: 4e-5, alpha: 0.6 },
    'Weak roughing pump': { rough_speed: 4 },
    'Restricted roughing line': { rough_d: 12 },
    'Weak turbo pump': { turbo_speed: 60 },
  };

  function defaults() {
    const v = { virtual: false };
    for (const c of CONTROLS) v[c.id] = c.value;
    return v;
  }

  // Controls (display units) -> scenario parameters (SI), same keys as faults.sample_params.
  function paramsFrom(v) {
    const volume = v.volume / 1000;
    const vTrap = v.virtual ? 1e-5 : 0; // 10 cm^3 trapped volume, emptying with tau = 400 s
    return {
      label: 'demo', volume, area: 6 * volume ** (2 / 3) * 1.25,
      q1: v.q1, alpha: v.alpha, q_leak: v.q_leak, v_trap: vTrap, c_virtual: vTrap / 400,
      rough_speed: v.rough_speed / 3600, rough_p_ult: 1.0, rough_d: v.rough_d / 1000, rough_L: v.rough_L,
      turbo_speed: v.turbo_speed / 1000, turbo_p_ult: 1e-7, turbo_d: 0.10, turbo_L: 0.22,
      p_cross: 13.0, fault_stage: 1, speed_factor: 1.0, conductance_factor: v.valve / 100,
      t_iso: T_ISO,
    };
  }

  // Spec data for the spec-normalized features: what the chamber was designed with, i.e. the
  // nominal pumps and lines of the healthy chamber, not the (possibly faulty) values above.
  function specFrom(v) {
    const p = paramsFrom(defaults());
    return Object.assign({}, p, { volume: v.volume / 1000, area: 6 * (v.volume / 1000) ** (2 / 3) * 1.25 });
  }

  function run(v) {
    const params = paramsFrom(v);
    const sim = VLD.simulateScenario(params);
    const feats = VLD.extractFeatures(specFrom(v), sim);
    return { params, sim, feats };
  }

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { CONTROLS, PRESETS, defaults, paramsFrom, specFrom, run, T_ISO };
    return;
  }

  // ---------------------------------------------------------------- browser only from here on
  const COLORS = ['#0072BD', '#D95319', '#EDB120', '#7E2F8E', '#77AC30', '#4DBEEE', '#A2142F'];
  const LIMITS = root.VLD_RULE_LIMITS;
  const state = { v: defaults(), unit: 'Torr', rorShown: false, ref: null, cur: null, diag: null };

  const fmt = (x, d) => {
    if (!Number.isFinite(x)) return '—';
    const e = Math.floor(Math.log10(Math.abs(x)));
    if (e >= -2 && e < 4) return x.toFixed(Math.max(0, (d || 3) - 1 - e));
    const m = x / 10 ** e;
    return `${m.toFixed((d || 3) - 1)}e${e}`;
  };
  const toUnit = (p) => (state.unit === 'Torr' ? p / VLD.TORR : p);

  // ---- uicontrol panel -----------------------------------------------------------------------
  function sliderPos(c, value) {
    return c.log ? (Math.log10(value) - Math.log10(c.min)) / (Math.log10(c.max) - Math.log10(c.min)) * 1000
      : value;
  }
  function sliderValue(c, pos) {
    return c.log ? 10 ** (Math.log10(c.min) + (pos / 1000) * (Math.log10(c.max) - Math.log10(c.min))) : pos;
  }

  function buildPanel() {
    const host = document.getElementById('controls');
    let group = null; let box = null;
    for (const c of CONTROLS) {
      if (c.group !== group) {
        group = c.group;
        box = document.createElement('fieldset');
        box.className = 'uipanel';
        box.innerHTML = `<legend>${group}</legend>`;
        host.appendChild(box);
      }
      const row = document.createElement('div');
      row.className = 'urow';
      const input = c.log ? `min="0" max="1000" step="1"` : `min="${c.min}" max="${c.max}" step="${c.step}"`;
      row.innerHTML = `<label for="s_${c.id}">${c.label}${c.unit ? ` [${c.unit}]` : ''}</label>
        <div class="uline"><input type="range" id="s_${c.id}" ${input}>
        <input type="text" class="uedit" id="e_${c.id}" readonly></div>`;
      box.appendChild(row);
      row.querySelector('input[type=range]').addEventListener('input', (ev) => {
        state.v[c.id] = sliderValue(c, Number(ev.target.value));
        syncEdit(c);
        update();
      });
      if (c.id === 'q_leak') {
        const cb = document.createElement('label');
        cb.className = 'ucheck';
        cb.innerHTML = '<input type="checkbox" id="cb_virtual"> Virtual leak (10 cm³ trapped volume)';
        box.appendChild(cb);
        cb.querySelector('input').addEventListener('change', (ev) => { state.v.virtual = ev.target.checked; update(); });
      }
    }
    const sel = document.getElementById('preset');
    for (const name of Object.keys(PRESETS)) sel.add(new Option(name, name));
    sel.addEventListener('change', () => applyPreset(sel.value));
    for (const r of document.querySelectorAll('input[name=unit]')) {
      r.addEventListener('change', (ev) => { state.unit = ev.target.value; draw(); showDiagnosis(); });
    }
    document.getElementById('btn_ror').addEventListener('click', () => { state.rorShown = true; draw(); });
    document.getElementById('btn_diag').addEventListener('click', () => {
      state.rorShown = true;
      state.diag = VLD.diagnose(state.cur.feats, LIMITS);
      draw();
      showDiagnosis();
    });
    syncAll();
  }

  function syncEdit(c) {
    const v = state.v[c.id];
    document.getElementById(`e_${c.id}`).value = c.log ? fmt(v, 2) : (c.step < 1 ? v.toFixed(c.step < 0.1 ? 2 : 1) : String(Math.round(v)));
  }
  function syncAll() {
    for (const c of CONTROLS) {
      document.getElementById(`s_${c.id}`).value = sliderPos(c, state.v[c.id]);
      syncEdit(c);
    }
    document.getElementById('cb_virtual').checked = state.v.virtual;
  }

  function applyPreset(name) {
    state.v = Object.assign(defaults(), PRESETS[name]);
    syncAll();
    update();
  }

  // ---- figures -------------------------------------------------------------------------------
  function axisStyle(extra) {
    return Object.assign({
      showline: true, mirror: 'ticks', linecolor: '#262626', linewidth: 0.75,
      ticks: 'inside', ticklen: 5, tickcolor: '#262626',
      showgrid: true, gridcolor: '#DCDCDC', griddash: 'dot', gridwidth: 1,
      zeroline: false, tickfont: { size: 11, color: '#262626' },
      title: { font: { size: 12, color: '#262626' } },
    }, extra);
  }
  function layout(title, x, y, extra) {
    return Object.assign({
      title: { text: title, font: { size: 13, color: '#000', family: 'Helvetica, Arial, sans-serif' }, y: 0.97 },
      paper_bgcolor: '#F0F0F0', plot_bgcolor: '#FFFFFF',
      font: { family: 'Helvetica, Arial, sans-serif', size: 11, color: '#262626' },
      margin: { l: 72, r: 18, t: 34, b: 46 },
      xaxis: axisStyle(x), yaxis: axisStyle(y),
      legend: { x: 0.99, xanchor: 'right', y: 0.99, bgcolor: '#FFFFFF', bordercolor: '#262626', borderwidth: 0.5, font: { size: 10 } },
      showlegend: true,
    }, extra || {});
  }

  function draw() {
    const u = state.unit;
    const cur = state.cur.sim; const ref = state.ref.sim;
    const minutes = (t) => t.map((s) => s / 60);
    const pd = [
      { x: minutes(ref.pd_t), y: ref.pd_p.map(toUnit), name: 'Healthy reference', mode: 'lines',
        line: { color: COLORS[1], width: 1.2, dash: 'dash' } },
      { x: minutes(cur.pd_t), y: cur.pd_p.map(toUnit), name: 'This chamber', mode: 'lines',
        line: { color: COLORS[0], width: 2 } },
    ];
    const shapes = [];
    if (cur.t_cross) {
      shapes.push({ type: 'line', xref: 'x', yref: 'paper', x0: cur.t_cross / 60, x1: cur.t_cross / 60, y0: 0, y1: 1,
        line: { color: '#7F7F7F', width: 1, dash: 'dot' } });
    }
    const annotations = cur.t_cross ? [{ x: cur.t_cross / 60, y: 1, yref: 'paper', yanchor: 'top', xanchor: 'left',
      text: ' roughing → turbo', showarrow: false, font: { size: 10, color: '#595959' } }] : [];
    if (state.rorShown) {
      const pIso = cur.pd_p[cur.pd_p.length - 1];
      pd.push({ x: [T_ISO / 60], y: [toUnit(pIso)], name: 'Valve closed (RoR)', mode: 'markers',
        marker: { color: COLORS[3], size: 8, symbol: 'diamond' } });
    }
    Plotly.react('fig_pd', pd, layout('Pump-down curve', { title: { text: 'Time (min)' }, range: [0, T_ISO / 60] },
      { title: { text: `Pressure (${u})` }, type: 'log', exponentformat: 'power', dtick: 1 },
      { shapes, annotations }), { displaylogo: false, responsive: true });

    let ror = [];
    let rorLayout;
    if (state.rorShown) {
      const p0 = cur.ror_p[0];
      const dp = cur.ror_p.map((p) => toUnit(p - p0));
      const t = cur.ror_t;
      // Straight line through the first 60 s: a pure leak stays on it, outgassing falls below it,
      // a virtual leak bends away and levels off.
      let sx = 0; let sy = 0; let sxx = 0; let sxy = 0; let n = 0;
      for (let i = 0; i < t.length && t[i] <= 60; i++) { sx += t[i]; sy += dp[i]; sxx += t[i] * t[i]; sxy += t[i] * dp[i]; n++; }
      const b = (n * sxy - sx * sy) / (n * sxx - sx * sx); const a = (sy - b * sx) / n;
      const refP0 = state.ref.sim.ror_p[0];
      ror = [
        { x: state.ref.sim.ror_t, y: state.ref.sim.ror_p.map((p) => toUnit(p - refP0)), name: 'Healthy reference',
          mode: 'lines', line: { color: COLORS[1], width: 1.2, dash: 'dash' } },
        { x: t, y: dp, name: 'This chamber', mode: 'lines', line: { color: COLORS[0], width: 2 } },
        { x: [0, t[t.length - 1]], y: [a, a + b * t[t.length - 1]], name: 'Linear (first 60 s)', mode: 'lines',
          line: { color: '#262626', width: 1, dash: 'dot' } },
      ];
      rorLayout = layout(`Rate-of-rise test (valve closed at ${T_ISO / 60} min)`, { title: { text: 'Time after valve closed (s)' }, range: [0, 300] },
        { title: { text: `Pressure rise ΔP (${u})` }, exponentformat: 'power' }, { legend: { x: 0.01, xanchor: 'left', y: 0.99, bgcolor: '#FFFFFF', bordercolor: '#262626', borderwidth: 0.5, font: { size: 10 } } });
    } else {
      rorLayout = layout('Rate-of-rise test', { title: { text: 'Time after valve closed (s)' }, range: [0, 300] },
        { title: { text: `Pressure rise ΔP (${u})` } }, {
          showlegend: false,
          annotations: [{ x: 0.5, y: 0.5, xref: 'paper', yref: 'paper', showarrow: false,
            text: 'Press <b>Run rate-of-rise test</b> to close the gate valve at 30 min and record 300 s.',
            font: { size: 12, color: '#595959' } }],
        });
    }
    Plotly.react('fig_ror', ror, rorLayout, { displaylogo: false, responsive: true });
    showReadouts();
  }

  function showReadouts() {
    const s = state.cur.sim; const f = state.cur.feats;
    const tTo = VLD.timeTo(s.pd_t, s.pd_p, 1e-3);
    const pEnd = s.pd_p[s.pd_p.length - 1];
    const rows = [
      ['Crossover to turbo', s.t_cross ? `${(s.t_cross / 60).toFixed(1)} min` : 'not reached'],
      [`Time to ${fmt(toUnit(1e-3), 2)} ${state.unit}`, Number.isFinite(tTo) ? `${(tTo / 60).toFixed(1)} min` : 'not reached'],
      ['Pressure at 30 min', `${fmt(toUnit(pEnd), 3)} ${state.unit}`],
      ['Rate of rise (first 60 s)', `${fmt(toUnit(10 ** f.log_ror_slope0), 3)} ${state.unit}/s`],
    ];
    document.getElementById('readouts').innerHTML = rows.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join('');
  }

  const NAMES = {
    normal: 'Normal', real_leak: 'Real leak', high_outgassing: 'High outgassing', virtual_leak: 'Virtual leak',
    degraded_pump: 'Degraded pump', restriction: 'Restriction',
  };

  function showDiagnosis() {
    const box = document.getElementById('diagnosis');
    if (!state.diag) {
      box.innerHTML = '<p class="hint">Press <b>Diagnose</b> to run the rule baseline on the curves.</p>';
      return;
    }
    const f = state.cur.feats;
    const checks = [
      ['Gas load per wall area', f.log_gas_load_per_area, LIMITS.log_gas_load_per_area, '≤', 'log₁₀ Pa·m/s'],
      ['Roughing time to 1 kPa', f.t_1kPa_norm, LIMITS.t_1kPa_norm, '≤', '× V/S'],
      ['Roughing time to 13 Pa', f.t_13Pa_norm, LIMITS.t_13Pa_norm, '≤', '× V/S'],
      ['Gas load / (S_eff · P)', f.log_speed_ratio, LIMITS.log_speed_ratio, '≥', 'log₁₀'],
    ];
    const ok = (x, lim, op) => (op === '≤' ? x <= lim : x >= lim);
    box.innerHTML = `<div class="verdict v_${state.diag.label}">${NAMES[state.diag.label]}</div>
      <p class="reason">${state.diag.reason}</p>
      <table class="checks"><tr><th>Check</th><th>Value</th><th>Normal</th></tr>
      ${checks.map(([n, x, lim, op, unit]) => `<tr class="${ok(x, lim, op) ? '' : 'bad'}"><td title="${unit}">${n}</td>
        <td>${Number.isFinite(x) ? x.toFixed(2) : '—'}</td><td>${op} ${lim.toFixed(2)}</td></tr>`).join('')}</table>
      <p class="hint">Rule baseline (64 % on the 2,000-chamber test set). The ML model in the report reaches 88 %.</p>`;
  }

  let pending = false;
  function update() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => {
      pending = false;
      state.cur = run(state.v);
      if (state.diag) state.diag = VLD.diagnose(state.cur.feats, LIMITS);
      draw();
      showDiagnosis();
    });
  }

  function init() {
    state.ref = run(defaults());
    buildPanel();
    state.cur = state.ref;
    draw();
    showDiagnosis();
  }
  root.VLDApp = { state, update, applyPreset };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})(typeof self !== 'undefined' ? self : this);
