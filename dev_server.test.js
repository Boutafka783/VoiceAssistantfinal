'use strict';
const test = require('node:test'), assert = require('node:assert');
const { registerDevAgent } = require('./dev_server');

function memory() {
  const m = new Map();
  const transaction = (fn) => fn({ get: async (k) => m.get(k), set: (k, v) => m.set(k, v) });
  return { transaction, byStatus: async (s) => [...m].filter(([k, v]) => k.startsWith('req_') && v.status === s).map(([, v]) => v) };
}
const env = { DEV_AGENT_ENABLED: '1', DEV_ADMIN_TOKEN: 'a'.repeat(32), DEV_LOG_SALT: 's'.repeat(16), DEV_GH_TOKEN: 't', DEV_OPENROUTER_KEY: 'k', DEV_MODEL: 'm' };

test('off by default', () => {
  assert.strictEqual(registerDevAgent({}, { env: {} }), false);
});

test('auth, then request, topup and run publish an agent branch', async () => {
  const routes = {}, posted = [];
  const app = { get: (p, f) => { routes[p] = f; }, post: (p, f) => { routes[p] = f; } };
  const reply = (body) => ({ ok: true, status: 200, json: async () => body });
  const fetchFn = async (url, o = {}) => {
    if (url.endsWith('/chat/completions')) return reply({ usage: { cost: 0.01 }, choices: [{ message: { content: '{"edits":[{"path":"a.html","old":"old","new":"new"}]}' } }] });
    if (url.includes('/contents/')) return reply({ encoding: 'base64', content: Buffer.from('old').toString('base64') });
    if (o.method === 'POST') posted.push(url);
    return reply({ object: { sha: '1' }, tree: { sha: '2' }, sha: '3' });
  };
  registerDevAgent(app, { env, fetchFn, stores: { ledger: memory(), log: memory() } });
  const call = async (path, body, token = env.DEV_ADMIN_TOKEN) => {
    const res = { code: 200, status(c) { this.code = c; return this; }, json(v) { this.body = v; } };
    await routes[path]({ headers: { authorization: `Bearer ${token}` }, body }, res);
    return res;
  };
  assert.strictEqual((await call('/dev/status', {}, 'wrong')).code, 401);
  await call('/dev/topup', { id: 'first', usd: 10 });
  const { body: { id } } = await call('/dev/request', { text: 'improve the page' });
  const run = await call('/dev/run', { taskId: 't1', requestId: id, files: ['a.html'], maxUsd: 0.1 });
  assert.strictEqual(run.body.ok, true);
  assert.strictEqual(posted.length, 3);
  assert.strictEqual((await call('/dev/status')).body.spent, 10000);
});

test('large files are searched first, then edited from exact excerpts, and both calls are billed', async () => {
  const { openRouterModel } = require('./dev_server');
  const big = 'x'.repeat(500_000) + '<button id="go">Go</button>' + 'y'.repeat(500_000);
  const sent = [];
  const replies = ['{"search":["id=\\"go\\""]}', '{"edits":[]}'];
  const fetchFn = async (url, o) => {
    sent.push(o.body);
    return { ok: true, json: async () => ({ usage: { cost: 0.01 }, choices: [{ message: { content: replies[sent.length - 1] } }] }) };
  };
  const out = await openRouterModel({ key: 'k', model: 'm', maxTokens: 10, fetchFn })({ request: 'r', files: { 'a.html': big } });
  assert.strictEqual(out.cost, 20000);
  assert.ok(sent[1].includes('<button id=\\\\\\"go'));
  assert.ok(sent[1].length < 20_000);
});

test('readiness check only reads, and reports what is missing', async () => {
  const routes = {}, methods = [];
  const app = { get: (p, f) => { routes[p] = f; }, post: () => {} };
  let guarded = false;
  const fetchFn = async (url, o = {}) => {
    methods.push(o.method || 'GET');
    const body = url.endsWith('/key') ? { data: { limit: 5 } } : url.endsWith('/models') ? { data: [{ id: 'm' }] }
      : url.includes('/branches/') ? { protected: guarded } : {};
    return { ok: true, json: async () => body };
  };
  registerDevAgent(app, { env, fetchFn, stores: { ledger: memory(), log: memory() } });
  const check = async () => {
    const res = { status() { return this; }, json(v) { this.body = v; } };
    await routes['/dev/check']({ headers: { authorization: `Bearer ${env.DEV_ADMIN_TOKEN}` } }, res);
    return res.body;
  };
  const first = await check();
  assert.strictEqual(first.ready, false);
  assert.strictEqual(first.checks.mainProtected.ok, false);
  guarded = true;
  assert.strictEqual((await check()).ready, true);
  assert.ok(methods.every((m) => m === 'GET'));
});

test('a queued order waits for money, then runs once by itself', async () => {
  const routes = {};
  const app = { get: (p, f) => { routes[`get ${p}`] = f; }, post: (p, f) => { routes[`post ${p}`] = f; } };
  let tick, paid = 0;
  const reply = (body) => ({ ok: true, status: 200, json: async () => body });
  const fetchFn = async (url) => {
    if (url.endsWith('/chat/completions')) { paid++; return reply({ usage: { cost: 0.01 }, choices: [{ message: { content: '{"edits":[{"path":"a.html","old":"old","new":"new"}]}' } }] }); }
    if (url.includes('/contents/')) return reply({ encoding: 'base64', content: Buffer.from('old').toString('base64') });
    return reply({ object: { sha: '1' }, tree: { sha: '2' }, sha: '3' });
  };
  registerDevAgent(app, { env, fetchFn, stores: { ledger: memory(), log: memory() }, schedule: (fn) => { tick = fn; } });
  const call = async (key, body) => {
    const res = { status() { return this; }, json(v) { this.body = v; } };
    await routes[key]({ headers: { authorization: `Bearer ${env.DEV_ADMIN_TOKEN}` }, body }, res);
    return res.body;
  };
  assert.strictEqual((await call('post /dev/queue', { text: 'improve the page', files: ['a.html'], maxUsd: 0.1 })).queued, true);
  await tick();
  assert.strictEqual(paid, 0);
  await call('post /dev/topup', { id: 'first', usd: 10 });
  await tick();
  await tick();
  assert.strictEqual(paid, 1);
  const state = await call('get /dev/queue');
  assert.strictEqual(state.waiting.length, 0);
  assert.match(state.finished[0].result, /compare/);
});

test('free models take over when money runs out, and charge nothing', async () => {
  for (const status of ['empty', 402]) {
    const routes = {}, used = [];
    const app = { get: (p, f) => { routes[p] = f; }, post: (p, f) => { routes[p] = f; } };
    const reply = (body) => ({ ok: true, status: 200, json: async () => body });
    const fetchFn = async (url, o = {}) => {
      if (url.endsWith('/chat/completions')) {
        const { model } = JSON.parse(o.body);
        used.push(model);
        if (model === 'm') return { ok: false, status: 402 };
        return reply({ usage: { cost: 0 }, choices: [{ message: { content: '{"edits":[{"path":"a.html","old":"old","new":"new"}]}' } }] });
      }
      if (url.includes('/contents/')) return reply({ encoding: 'base64', content: Buffer.from('old').toString('base64') });
      return reply({ object: { sha: '1' }, tree: { sha: '2' }, sha: '3' });
    };
    registerDevAgent(app, { env: { ...env, DEV_MODEL_FREE: 'a:free', DEV_REVIEW_MODEL_FREE: 'b:free' }, fetchFn,
      stores: { ledger: memory(), log: memory() }, schedule: () => {} });
    const call = async (path, body) => {
      const res = { status() { return this; }, json(v) { this.body = v; } };
      await routes[path]({ headers: { authorization: `Bearer ${env.DEV_ADMIN_TOKEN}` }, body }, res);
      return res.body;
    };
    if (status === 402) await call('/dev/topup', { id: 'first', usd: 10 });
    const { id } = await call('/dev/request', { text: 'improve the page' });
    const out = await call('/dev/run', { taskId: 't1', requestId: id, files: ['a.html'], maxUsd: 0.1 });
    assert.strictEqual(out.ok, true);
    assert.deepStrictEqual(used, status === 402 ? ['m', 'a:free'] : ['a:free']);
    const money = await call('/dev/status');
    assert.strictEqual(money.spent + money.reserved, 0);
  }
});

test('the cycle records the free models and the dashboard is told', async () => {
  const routes = {}; let run;
  const app = { get: (p, f) => { routes[p] = f; }, post: (p, f) => { routes[p] = f; } };
  const reply = (body) => ({ ok: true, status: 200, json: async () => body });
  const fetchFn = async (url, o = {}) => {
    if (url.endsWith('/chat/completions')) {
      const content = JSON.parse(o.body).model === 'b:free' ? '{"approved":true}' : '{"edits":[{"path":"mech_style.css","old":"red","new":"tan"}]}';
      return reply({ usage: { cost: 0 }, choices: [{ message: { content } }] });
    }
    if (url.includes('/contents/mech_style.css')) return reply({ encoding: 'base64', content: Buffer.from(url.includes('agent') ? 'a{color:tan}' : 'a{color:red}').toString('base64') });
    if (url.includes('/contents/')) return reply({ encoding: 'base64', content: '' });
    if (url.includes('/branches/')) return reply({ protected: true });
    if (url.endsWith('/key')) return reply({ data: { limit: 5 } });
    if (url.endsWith('/models')) return reply({ data: ['m', 'r', 'a:free', 'b:free'].map((id) => ({ id })) });
    return reply({ object: { sha: '1' }, tree: { sha: '2' }, sha: '3' });
  };
  registerDevAgent(app, { env: { ...env, DEV_PIPELINE: '1', DEV_REVIEW_MODEL: 'r', DEV_MODEL_FREE: 'a:free', DEV_REVIEW_MODEL_FREE: 'b:free' },
    fetchFn, stores: { ledger: memory(), log: memory(), pipeline: memory() }, schedule: (f) => { run = f; } });
  const call = async (path, body) => {
    const res = { status() { return this; }, json(v) { this.body = v; } };
    await routes[path]({ headers: { authorization: `Bearer ${env.DEV_ADMIN_TOKEN}` }, body }, res);
    return res.body;
  };
  await call('/dev/plan', { plan: { maxCost: 300000, reviewMaxCost: 50000, dailyTasks: 3, minUsers: 1, workshops: { mech: { priority: 3, goals: ['change the colour'] } } } });
  await run();
  const view = await call('/dev/overview');
  assert.strictEqual(view.freeNow, true);
  assert.deepStrictEqual(view.updates.mech.used, { dev: { model: 'a:free', free: true }, review: { model: 'b:free', free: true } });
});
