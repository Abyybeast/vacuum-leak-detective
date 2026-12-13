// Prints the rule-baseline label and key features for every demo preset.
const App = require('../app.js');
const VLD = require('../vld.js');
const LIMITS = require('../rules_limits.js');
const out = {};
for (const [name, over] of Object.entries(App.PRESETS)) {
  const r = App.run(Object.assign(App.defaults(), over));
  const f = r.feats;
  out[name] = { label: VLD.diagnose(f, LIMITS).label, gas: +f.log_gas_load_per_area.toFixed(2),
    t1k: +f.t_1kPa_norm.toFixed(2), t13: +f.t_13Pa_norm.toFixed(2), sr: +f.log_speed_ratio.toFixed(2),
    ratio: +f.ror_slope_ratio.toFixed(3), late: +f.pd_late_slope.toFixed(2) };
}
process.stdout.write(JSON.stringify(out, null, 1));
