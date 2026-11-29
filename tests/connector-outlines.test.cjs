const assert = require('node:assert/strict');
const test = require('node:test');
const makerjs = require('makerjs');
const molex = require('../outlines/conn_ffc_molex_12p');
const vik = require('../outlines/conn_ffc_vik_kb_12p');

const cases = [
  ['Molex', molex, {}, 1, 0.5, 1.1, [2.45]],
  ['VIK h', vik, { model: 'h' }, 0.5, 0.28, 1.25, [2.038]],
  ['VIK hm', vik, { model: 'hm' }, 0.5, 0.3, 0.65, [2.11]],
  ['VIK v', vik, { model: 'v' }, 0.5, 0.4, 1.35, [-1, 1]],
  ['VIK v back', vik, { model: 'v', side: 'B' }, 0.5, 0.4, 1.35, [1, -1]],
];

for (const [name, outline, config, pitch, width, height, rows] of cases) {
  test(`${name} has twelve contacts at the footprint pad centers`, () => {
    const [make] = outline(config, name, {}, {}, {});
    const [shape] = make({ meta: {} });
    const contacts = Object.entries(shape.models)
      .filter(([name]) => name.startsWith('contact_'))
      .map(([, model]) => makerjs.measure.modelExtents(model))
      .sort((a, b) => a.low[0] - b.low[0]);
    assert.equal(contacts.length, 12);
    for (const [i, { low, high }] of contacts.entries()) {
      const x = (i - 5.5) * pitch;
      const y = rows[i % rows.length];
      const expected = [x - width / 2, y - height / 2, x + width / 2, y + height / 2];
      for (const [index, value] of [...low, ...high].entries()) {
        assert.ok(Math.abs(value - expected[index]) < 1e-6);
      }
    }
  });
}
