'use strict';
const test = require('node:test'), assert = require('node:assert');
const { createLedger } = require('./dev_budget');
const { createRequestLog } = require('./request_log');
const { createDevAgent } = require('./dev_agent');
const { createPipeline, classify } = require('./dev_pipeline');
const { staticReview } = require('./dev_review');

function memory() {
  const m = new Map();
  return { transaction: async (fn) => fn({ get: async (k) => structuredClone(m.get(k)), set: (k, v) => m.set(k, structuredClone(v)) }),
    byStatus: async (s) => structuredClone([...m].filter(([k, v]) => k.startsWith('req_') && v.status === s).map(([, v]) => v)) };
}
async function setup({ verdicts = [true], watchers = true } = {}) {
  const ledger = createLedger(memory());
  const requests = createRequestLog(memory(), { salt: 's'.repeat(16) });
  const branches = {}, notes = [];
  const git = {
    read: async (p, ref) => ref ? branches[ref] : p.startsWith('zv_') ? 'zevorix-update 1\nversion 3\n' : 'let a = 1;\n',
    publish: async (b, c) => { branches[b] = c[0].content; return 'url'; },
  };
  const model = async ({ request }) => { notes.push(request); return { cost: 1000, edits: [{ path: 'flight_analysis.js', old: 'a = 1', new: 'a = 2' }] }; };
  const pipeline = createPipeline({ ledger, requests, git, store: memory(),
    agent: createDevAgent({ ledger, requests, model, git }),
    reviewer: async () => ({ cost: 100, approved: verdicts.length ? verdicts.shift() : true, issues: ['wrong value'] }),
    checkWatchers: async () => { if (watchers) { await ledger.heartbeat('balance'); await ledger.heartbeat('feedback'); } } });
  await ledger.recordTopup('t1', 100_000_000);
  const plan = { maxCost: 100000, reviewMaxCost: 10000, dailyTasks: 5, minUsers: 2, workshops: { flight: { priority: 3, goals: [] } } };
  return { ledger, requests, pipeline, plan, notes };
}
const ask = async (x) => { await x.requests.submit('u1', 'improve flight analysis'); await x.requests.submit('u2', 'improve flight analysis'); };

test('classification and static review', () => {
  assert.strictEqual(classify('خطأ في محرك الترس').workshop, 'mech');
  assert.strictEqual(classify('hello there').workshop, null);
  assert.ok(staticReview('a.js', 'let a=1;', 'let a=;').includes('SYNTAX_ERROR'));
  assert.ok(staticReview('a.js', 'let a=1;', 'let a=1;fetch("https://x.io")').length >= 2);
});

test('nothing runs without an approved plan, then a full cycle waits for the owner', async () => {
  const x = await setup();
  await ask(x);
  assert.strictEqual((await x.pipeline.tick()).skipped, 'NO_APPROVED_PLAN');
  await x.pipeline.approvePlan(x.plan);
  assert.ok((await x.pipeline.tick()).ran);
  const o = await x.pipeline.overview();
  assert.match(o.updates.flight.manifest, /version 4\nfile flight_analysis\.js [0-9a-f]{64}/);
  assert.strictEqual(o.requests[0].task.state, 'awaiting_owner');
  assert.strictEqual(o.budget.spent, 1100);
  await x.pipeline.decide('flight', true);
  assert.strictEqual((await x.requests.list('done')).length, 1);
  assert.strictEqual((await x.pipeline.overview()).history[0].version, 4);
});

test('a rejected review is retried with its reasons, and stops after three attempts', async () => {
  const x = await setup({ verdicts: [false, false, false] });
  await ask(x);
  await x.pipeline.approvePlan(x.plan);
  for (let i = 0; i < 4; i++) await x.pipeline.tick();
  assert.strictEqual(x.notes.length, 3);
  assert.match(x.notes[1], /wrong value/);
  assert.strictEqual((await x.pipeline.overview()).requests[0].task.state, 'failed');
});

test('too few votes or a dead watcher spend nothing', async () => {
  const x = await setup({ watchers: false });
  await x.requests.submit('u1', 'improve flight analysis');
  await x.pipeline.approvePlan(x.plan);
  assert.strictEqual((await x.pipeline.tick()).skipped, 'NOTHING_TO_DO');
  await x.requests.submit('u2', 'improve flight analysis');
  assert.match((await x.pipeline.tick()).skipped, /WATCHER_DOWN/);
  assert.strictEqual(x.notes.length, 0);
});

test('dashboard script still parses', () => {
  const page = require('./dev_dashboard');
  new (require('vm').Script)(page.split('<script>')[1].split('</script>')[0]);
});
