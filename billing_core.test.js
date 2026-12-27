'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { calculateBilling, accrueCharge, reconcilePoints } = require('./billing_core');

test('1000 cheap requests are billed at exactly cost + 30%', () => {
    let carry = 0, points = 0;
    for (let i = 0; i < 1000; i++) {
        const r = accrueCharge(carry, calculateBilling(0.001, 0.10, 30).billedCostUsd, 0.10);
        carry = r.carryUsd; points += r.points;
    }
    assert.strictEqual(points, 13);
    assert.strictEqual(carry, 0);
});

test('the reserved point is returned when no full point has accrued', () => {
    const r = reconcilePoints(1, accrueCharge(0, 0.0013, 0.10).points, 9);
    assert.strictEqual(r.refund, 1);
    assert.strictEqual(r.balanceAfter, 10);
});

require('node:test')('debt and minimum balance block a new charge', (t) => {
    const assert = require('node:assert');
    const { planCharge } = require('./billing_core');
    assert.equal(planCharge(1, 0, 1, 7).ok, false);
    assert.equal(planCharge(7, 0, 1, 7).ok, true);
    assert.equal(planCharge(10, 6, 1, 7).ok, false);
    assert.equal(planCharge(13, 6, 1, 7).ok, true);
    assert.equal(planCharge(1, 0, 1).ok, true);
});

require('node:test')('task estimate: range in points, rounds only widen the high end', () => {
    const assert = require('node:assert');
    const { estimatePoints } = require('./billing_core');
    const base = { price: { in: 2, out: 10 }, inputChars: 9000, creditUsd: 0.10, marginPercent: 40 };
    const one = estimatePoints({ ...base, kind: 'lab', rounds: 1 });
    const five = estimatePoints({ ...base, kind: 'lab', rounds: 5 });
    assert.deepStrictEqual(one, { low: 0.3, high: 0.7, rounds: 1 });
    assert.strictEqual(five.low, one.low);
    assert.strictEqual(five.high, 3.4);
    assert.strictEqual(estimatePoints({ ...base, kind: 'nope', rounds: 999, inputChars: -5 }).rounds, 10);
});
