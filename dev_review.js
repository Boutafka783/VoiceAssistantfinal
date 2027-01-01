'use strict';
// Independent review: free static checks first, then a second model (never the developer model).
const vm = require('vm');

const RISKY = [/https?:\/\/[^\s"'<>)]+/g, /\beval\s*\(/g, /new\s+Function\s*\(/g, /\bfetch\s*\(/g,
  /XMLHttpRequest|WebSocket|sendBeacon/g, /\bAndroid\.\w+/g, /\bZv[A-Z]\w*\.\w+/g, /PRIVATE KEY/g, /document\.cookie/g];

const scripts = (path, text) => path.endsWith('.js') ? [text] : path.endsWith('.html')
  ? [...text.matchAll(/<script(?![^>]*\b(?:src|type)=)[^>]*>([\s\S]*?)<\/script>/gi)].map((m) => m[1]) : [];
const parses = (path, text) => { try { scripts(path, text).forEach((s) => new vm.Script(s)); return true; } catch (_) { return false; } };
const count = (text, re) => (text.match(re) || []).length;
const braces = (t) => count(t, /\{/g) - count(t, /\}/g);

function staticReview(path, before, after) {
  const issues = [];
  if (before === after) issues.push('NO_CHANGE');
  if (parses(path, before) && !parses(path, after)) issues.push('SYNTAX_ERROR');
  if (path.endsWith('.css') && braces(before) !== braces(after)) issues.push('CSS_BRACES');
  if (after.length < before.length * 0.9) issues.push('LARGE_DELETION');
  for (const re of RISKY) if (count(after, re) > count(before, re)) issues.push(`NEW_RISKY:${re.source}`);
  return issues;
}

/** Lines removed and added (order ignored): enough for a reviewer to judge a small edit. */
function diff(before, after) {
  const only = (a, b) => {
    const left = new Map();
    for (const l of b.split('\n')) left.set(l, (left.get(l) || 0) + 1);
    return a.split('\n').filter((l) => { const n = left.get(l) || 0; if (n) left.set(l, n - 1); return !n; });
  };
  return { removed: only(before, after), added: only(after, before) };
}
module.exports = { staticReview, diff };
