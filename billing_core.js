'use strict';

// Pure billing helpers. OpenRouter's usage.cost is the provider-reported
// account charge; null means unknown (never interpret missing as free).
function finiteNonNegative(value) {
    const n = typeof value === 'number' ? value : (typeof value === 'string' && value.trim() ? Number(value) : NaN);
    return Number.isFinite(n) && n >= 0 ? n : null;
}

function normalizeUsage(usage) {
    if (!usage || typeof usage !== 'object') return null;
    const input = finiteNonNegative(usage.prompt_tokens ?? usage.input_tokens ?? usage.input);
    const output = finiteNonNegative(usage.completion_tokens ?? usage.output_tokens ?? usage.output);
    const cost = finiteNonNegative(usage.cost ?? usage.total_cost);
    return {
        inputTokens: input === null ? 0 : Math.floor(input),
        outputTokens: output === null ? 0 : Math.floor(output),
        actualCostUsd: cost,
        hasCost: cost !== null
    };
}

function calculateBilling(actualCostUsd, creditUsd, marginPercent = 30) {
    const actual = finiteNonNegative(actualCostUsd);
    const credit = finiteNonNegative(creditUsd);
    const margin = finiteNonNegative(marginPercent);
    if (actual === null || credit === null || credit <= 0 || margin === null) {
        throw new TypeError('Invalid billing input');
    }
    // Round upward to the next credit so rounding never under-collects.
    const profitUsd = Number((actual * margin / 100).toFixed(12));
    const billedCostUsd = Number((actual + profitUsd).toFixed(12));
    // Remove only floating-point representation noise, not a meaningful fraction
    // of a credit. A fixed 1e-10 tolerance can undercharge near a boundary.
    const ratio = billedCostUsd / credit;
    const fpTolerance = Number.EPSILON * Math.max(1, Math.abs(ratio)) * 4;
    const points = actual === 0 ? 0 : Math.ceil(ratio - fpTolerance);
    return { actualCostUsd: actual, profitUsd, billedCostUsd, points };
}


function reconcilePoints(upfrontPoints, finalPoints, currentBalance) {
    const upfront = Math.max(0, Math.floor(Number(upfrontPoints) || 0));
    const final = Math.max(0, Math.floor(Number(finalPoints) || 0));
    const balance = Math.max(0, Math.floor(Number(currentBalance) || 0));
    const delta = final - upfront;
    const extraTaken = delta > 0 ? Math.min(delta, balance) : 0;
    const refund = delta < 0 ? -delta : 0;
    const unpaidPoints = Math.max(0, delta - extraTaken);
    return { extraTaken, refund, unpaidPoints, deductedPoints: upfront + extraTaken - refund,
        balanceAfter: balance - extraTaken + refund };
}

// Whole points are taken only once enough real cost has piled up; the remainder is
// carried to the next request, so rounding never inflates the margin.
// Integer nano-dollars avoid floating-point drift.
function accrueCharge(carryUsd, billedUsd, creditUsd) {
    const nano = (v) => Math.round((finiteNonNegative(v) || 0) * 1e9);
    const credit = nano(creditUsd);
    if (credit <= 0) throw new TypeError('Invalid billing input');
    const total = nano(carryUsd) + nano(billedUsd);
    const points = Math.floor(total / credit);
    return { points, carryUsd: (total - points * credit) / 1e9 };
}

// May a new charge start? The balance must cover the old debt plus the larger of the price and the minimum.
function planCharge(balance, debt, cost, minBalance = 0) {
    return { ok: balance >= debt + Math.max(cost, minBalance) };
}

function utcDayMonth(timestamp = Date.now()) {
    const d = new Date(timestamp);
    return { day: d.toISOString().slice(0, 10), month: d.toISOString().slice(0, 7) };
}

// ZV-ESTIMATE V1: rough price shown to the user BEFORE a task. The real charge still follows the provider's usage.
// Token guesses per request: [low output, high output, fixed system-prompt input].
const ESTIMATE_PROFILES = {
    chat: [300, 1500, 600],
    lab: [1000, 4000, 900],
    agent: [500, 3000, 900],
    agent_step: [200, 1000, 2500]
};

function estimatePoints({ price, inputChars, kind, rounds, creditUsd, marginPercent }) {
    const [outLow, outHigh, system] = ESTIMATE_PROFILES[kind] || ESTIMATE_PROFILES.chat;
    const n = Math.min(10, Math.max(1, Math.floor(Number(rounds) || 1)));
    const input = system + Math.ceil((finiteNonNegative(inputChars) || 0) / 3); // ~3 characters per token (Arabic + code)
    const points = (output, times) => {
        const usd = (input * price.in + output * price.out) / 1e6 * times;
        const raw = calculateBilling(usd, creditUsd, marginPercent).billedCostUsd / creditUsd;
        return Math.ceil(raw * 10 - 1e-9) / 10; // one decimal, rounded up
    };
    // A multi-round agent may finish after one round (low) or use all of them (high).
    return { low: points(outLow, 1), high: points(outHigh, n), rounds: n };
}

module.exports = { estimatePoints, finiteNonNegative, normalizeUsage, calculateBilling, reconcilePoints, accrueCharge, utcDayMonth, planCharge };
