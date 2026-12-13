// JS vs Python parity: node demo/tests/parity.cjs <golden_dir>
// Prints a JSON list with, per golden scenario, the largest |ln P_js - ln P_py| on the pump-down
// and RoR curves and the rule-baseline label from JS and from Python.
const fs = require('fs');
const path = require('path');
const VLD = require('../vld.js');
const LIMITS = require('../rules_limits.js');

const dir = process.argv[2] || path.join(__dirname, '..', 'golden');
const maxDlnp = (a, b) => a.reduce((m, v, i) => Math.max(m, Math.abs(Math.log(v) - Math.log(b[i]))), 0);

const results = fs.readdirSync(dir).filter((f) => f.endsWith('.json')).sort().map((file) => {
  const g = JSON.parse(fs.readFileSync(path.join(dir, file), 'utf8'));
  const t0 = Date.now();
  const sim = VLD.simulateScenario(g.params);
  const ms = Date.now() - t0;
  const feats = VLD.extractFeatures(g.params, sim);
  return {
    scenario: file.replace('.json', ''),
    max_dlnp_pumpdown: maxDlnp(sim.pd_p, g.pd_p),
    max_dlnp_ror: maxDlnp(sim.ror_p, g.ror_p),
    t_cross_js: sim.t_cross,
    t_cross_py: g.t_cross,
    js_label: VLD.diagnose(feats, LIMITS).label,
    py_label: g.rules_label,
    ms,
  };
});
process.stdout.write(JSON.stringify(results, null, 1));
