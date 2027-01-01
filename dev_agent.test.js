'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { createDevAgent, githubRepo, isAllowedPath } = require('./dev_agent');
const { createLedger } = require('./dev_budget');

const store = () => {
  const docs = new Map();
  return { transaction: async (fn) => fn({ get: async (k) => docs.get(k), set: (k, v) => docs.set(k, v) }) };
};
async function setup({ model, publish, funded = true } = {}) {
  const ledger = createLedger(store());
  await ledger.heartbeat('balance');
  await ledger.heartbeat('feedback');
  if (funded) await ledger.recordTopup('t1', 10_000_000);
  const calls = { model: 0, publish: [] };
  const agent = createDevAgent({
    ledger,
    requests: { list: async () => [{ id: 'r1', text: 'add a button' }] },
    model: async (input) => { calls.model++; return model ? model(input) : { cost: 40, edits: [{ path: 'ui.js', old: 'old', new: 'new' }] }; },
    git: { read: async () => 'old', publish: publish || (async (b) => { calls.publish.push(b); return 'url'; }) },
  });
  const run = (o) => agent.run('task1', { requestId: 'r1', files: ['ui.js'], maxCost: 100, ...o });
  return { ledger, calls, run };
}

test('publishes to an agent branch, settles the cost, and runs a task once', async () => {
  const { run, calls, ledger } = await setup();
  assert.deepStrictEqual(await run(), { ok: true, branch: 'agent/task1', url: 'url' });
  assert.strictEqual((await ledger.status()).spent, 40);
  assert.strictEqual((await run()).ok, false);
  assert.strictEqual(calls.model, 1);
});

test('protected and nested files are refused before any spending', async () => {
  const { run, calls } = await setup();
  for (const f of ['repo_agent.js', 'repo_agent.test.js', 'dev_budget.js', 'ZvUpdate.java', 'zv_update_sign.js', 'Dockerfile', 'Build.yml', '.github', 'a/b.js', '../x']) {
    assert.strictEqual(isAllowedPath(f), false, f);
    assert.strictEqual((await run({ files: [f] })).reason, 'FORBIDDEN_FILES');
  }
  assert.strictEqual(calls.model, 0);
});

test('no budget or unaccepted request means no model call', async () => {
  const { run, calls } = await setup({ funded: false });
  assert.strictEqual((await run()).reason, 'INSUFFICIENT');
  assert.strictEqual((await run({ requestId: 'other' })).reason, 'NOT_ACCEPTED');
  assert.strictEqual(calls.model, 0);
});

test('a change outside the task files is never published', async () => {
  const { run, calls } = await setup({ model: () => ({ cost: 10, edits: [{ path: 'index.js', old: 'old', new: 'x' }] }) });
  assert.strictEqual((await run()).reason, 'BAD_CHANGES');
  assert.strictEqual(calls.publish.length, 0);
});

test('model failure keeps the hold unless known unbilled', async () => {
  for (const [notBilled, held] of [[false, 100], [true, 0]]) {
    const { run, ledger } = await setup({ model: () => { throw Object.assign(new Error('x'), { notBilled }); } });
    assert.strictEqual((await run()).reason, 'MODEL_FAILED');
    assert.strictEqual((await ledger.status()).reserved, held);
  }
});

test('a failed publish hands the paid work back', async () => {
  const { run } = await setup({ publish: async () => { throw new Error('GITHUB_422'); } });
  assert.strictEqual((await run()).changes[0].content, 'new');
});

test('github adapter only creates an agent branch', async () => {
  const posts = [];
  const fetchFn = async (url, o) => {
    if (o.method === 'POST') posts.push([url.split('/git/')[1], JSON.parse(o.body)]);
    return { ok: true, status: 200, json: async () => ({ sha: 's', object: { sha: 'h' }, tree: { sha: 't' } }) };
  };
  const git = githubRepo({ repo: 'o/r', token: 'x', fetchFn });
  await git.publish('agent/a', [{ path: 'ui.js', content: 'n' }], 'm');
  assert.deepStrictEqual(posts.map((p) => p[0]), ['trees', 'commits', 'refs']);
  assert.strictEqual(posts[2][1].ref, 'refs/heads/agent/a');
  await assert.rejects(git.publish('main', [], 'm'), /BAD_BRANCH/);
});

test('edits are applied to large files only when each one is exact and unique', async () => {
  const big = 'a'.repeat(2_000_000) + '<b>old</b>';
  const run = async (edits) => {
    let sent;
    const ledger = createLedger(store());
    await ledger.heartbeat('balance'); await ledger.heartbeat('feedback'); await ledger.recordTopup('t1', 10_000_000);
    const agent = createDevAgent({
      ledger, requests: { list: async () => [{ id: 'r1', text: 'x' }] },
      model: async () => ({ cost: 1, edits }),
      git: { read: async () => big, publish: async (b, changes) => { sent = changes; return 'url'; } },
    });
    return { out: await agent.run('task1', { requestId: 'r1', files: ['ui.js'], maxCost: 100 }), sent };
  };
  const good = await run([{ path: 'ui.js', old: '<b>old</b>', new: '<b>new</b>' }]);
  assert.strictEqual(good.out.ok, true);
  assert.ok(good.sent[0].content.endsWith('<b>new</b>'));
  for (const bad of [[{ path: 'ui.js', old: 'aa', new: '' }], [{ path: 'ui.js', old: 'missing', new: '' }],
    [{ path: 'index.js', old: '<b>', new: '' }], [{ path: 'ui.js', old: '<b>', new: 'z'.repeat(300_001) }]]) {
    assert.strictEqual((await run(bad)).out.reason, 'BAD_CHANGES');
  }
});

test('a whole-file rewrite is refused', async () => {
  const { run, calls } = await setup({ model: () => ({ cost: 1, changes: [{ path: 'ui.js', content: 'new' }] }) });
  assert.strictEqual((await run()).reason, 'BAD_CHANGES');
  assert.strictEqual(calls.publish.length, 0);
});
