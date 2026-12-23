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

function utcDayMonth(timestamp = Date.now()) {
    const d = new Date(timestamp);
    return { day: d.toISOString().slice(0, 10), month: d.toISOString().slice(0, 7) };
}

module.exports = { finiteNonNegative, normalizeUsage, calculateBilling, reconcilePoints, utcDayMonth };
