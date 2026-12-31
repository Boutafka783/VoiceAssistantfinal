'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { createLedger, firestoreStore, HEARTBEAT_TTL_MS } = require('./dev_budget');

// Optimistic concurrency like Firestore: a transaction retries if anything it read has changed.
function memoryStore() {
  const docs = new Map();
  return {
    docs,
    async transaction(fn) {
      for (;;) {
        const reads = new Map(), writes = new Map();
        const out = await fn({
          get: async (k) => { reads.set(k, docs.get(k)); await null; return docs.get(k) && structuredClone(docs.get(k)); },
          set: (k, v) => writes.set(k, structuredClone(v)),
        });
        if ([...reads].some(([k, v]) => docs.get(k) !== v)) continue;
        for (const [k, v] of writes) docs.set(k, v);
        return out;
      }
    },
  };
}
const USD = 1_000_000;
async function setup() {
  const clock = { t: 1_000 };
  const store = memoryStore();
  const ledger = createLedger(store, () => clock.t);
  await ledger.heartbeat('balance');
  await ledger.heartbeat('feedback');
  return { ledger, clock, store };
}

test('starts at zero and refuses to spend', async () => {
  const { ledger } = await setup();
  assert.strictEqual((await ledger.status()).allocated, 0);
  assert.deepStrictEqual(await ledger.reserve('a', 1), { ok: false, reason: 'INSUFFICIENT' });
});

test('10 USD adds 0.50 and 20 USD adds 1.00; a repeated top-up adds nothing', async () => {
  const { ledger } = await setup();
  assert.strictEqual((await ledger.recordTopup('t1', 10 * USD)).added, 500_000);
  assert.strictEqual((await ledger.recordTopup('t2', 20 * USD)).added, USD);
  assert.strictEqual((await ledger.recordTopup('t1', 10 * USD)).added, 0);
  assert.strictEqual((await ledger.status()).allocated, 1_500_000);
  assert.throws(() => ledger.recordTopup('t3', 1.5));
  await assert.rejects(ledger.recordTopup('t1', 11 * USD), /TOPUP_CONFLICT/);
});

test('concurrent reservations cannot exceed the budget', async () => {
  const { ledger } = await setup();
  await ledger.recordTopup('t1', 10 * USD);
  const all = await Promise.all(Array.from({ length: 20 }, (_, i) => ledger.reserve(`r${i}`, 100_000)));
  assert.strictEqual(all.filter((r) => r.ok).length, 5);
  assert.strictEqual((await ledger.status()).available, 0);
});

test('same request id is held once and flagged as duplicate', async () => {
  const { ledger } = await setup();
  await ledger.recordTopup('t1', 10 * USD);
  const both = await Promise.all([ledger.reserve('same', 100), ledger.reserve('same', 100)]);
  assert.strictEqual(both.filter((r) => r.ok && !r.duplicate).length, 1);
  assert.strictEqual((await ledger.status()).reserved, 100);
});

test('settle and release', async () => {
  const { ledger } = await setup();
  await ledger.recordTopup('t1', 10 * USD);
  await ledger.reserve('a', 200);
  await ledger.reserve('b', 300);
  await ledger.settle('a', 150);
  await ledger.settle('a', 150);
  await ledger.release('b');
  await ledger.release('b');
  const s = await ledger.status();
  assert.deepStrictEqual([s.spent, s.reserved, s.available], [150, 0, 499_850]);
  await assert.rejects(ledger.release('a'), /NOT_HELD/);
});

test('cost above the hold is recorded and pauses development', async () => {
  const { ledger } = await setup();
  await ledger.recordTopup('t1', 10 * USD);
  await ledger.reserve('a', 100);
  assert.strictEqual((await ledger.settle('a', 160)).overrun, true);
  assert.strictEqual((await ledger.reserve('b', 1)).reason, 'PAUSED');
  assert.strictEqual((await ledger.status()).spent, 160);
});

test('a silent or never-seen watcher blocks paid requests', async () => {
  const { ledger, clock } = await setup();
  await ledger.recordTopup('t1', 10 * USD);
  clock.t += HEARTBEAT_TTL_MS + 1;
  await ledger.heartbeat('balance');
  assert.strictEqual((await ledger.reserve('a', 1)).reason, 'WATCHER_DOWN:feedback');
  await ledger.heartbeat('feedback');
  assert.strictEqual((await ledger.reserve('a', 1)).ok, true);
  const fresh = createLedger(memoryStore());
  assert.strictEqual((await fresh.status()).blocked, 'WATCHER_DOWN:balance');
});

test('admin pause and audit trail', async () => {
  const { ledger, store } = await setup();
  await ledger.recordTopup('t1', 10 * USD);
  await ledger.setPaused(true, 'owner');
  assert.strictEqual((await ledger.reserve('a', 1)).reason, 'PAUSED');
  await ledger.setPaused(false, 'owner');
  assert.strictEqual((await ledger.reserve('a', 1)).ok, true);
  assert.strictEqual([...store.docs.keys()].filter((k) => k.includes('_pause_owner')).length, 2);
});

test('firestore adapter maps get and set onto a transaction', async () => {
  const data = new Map();
  const db = {
    collection: (c) => ({ doc: (k) => `${c}/${k}` }),
    runTransaction: (fn) => fn({
      get: async (r) => ({ exists: data.has(r), data: () => data.get(r) }),
      set: (r, v) => data.set(r, v),
    }),
  };
  await createLedger(firestoreStore(db)).recordTopup('t1', USD);
  assert.strictEqual(data.get('dev_budget/state').allocated, 50_000);
});
