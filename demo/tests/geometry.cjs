// node demo/tests/geometry.cjs '<json list of overrides>' -> volume, area, pump line per case (SI)
const Chamber = require('../chamber.js');
const DEFAULTS = require('../geometry.js');
const cases = JSON.parse(process.argv[2] || '[{}]');
process.stdout.write(JSON.stringify(cases.map((c) => {
  const g = Object.assign({}, DEFAULTS, c);
  return { volume: Chamber.innerVolume(g), area: Chamber.wallArea(g), pump_line: Chamber.pumpLine(g) };
})));
