'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { createRequestLog, firestoreStore, redact, DAILY_LIMIT } = require('./request_log');

// Optimistic concurrency like Firestore: retry if anything read has changed.
function memoryStore() {
  const docs = new Map();
  return {
    docs,
    async transaction(fn) {
      for (;;) {
        const reads = new Map(), writes = new Map();
        const out = await fn({
          get: async (k) => { const v = docs.get(k); reads.set(k, v); await null; return v && { ...v }; },
          set: (k, v) => writes.set(k, { ...v }),
        });
        if ([...reads].some(([k, v]) => docs.get(k) !== v)) continue;
        for (const [k, v] of writes) docs.set(k, v);
        return out;
      }
    },
    async byStatus(s) { return [...docs.values()].filter((d) => d.status === s); },
  };
}
const make = (clock = { t: 0 }) => {
  const store = memoryStore();
  return { store, clock, log: createRequestLog(store, { salt: 'test-salt-0123456789', now: () => clock.t }) };
};

test('similar texts merge and count distinct users only', async () => {
  const { log } = make();
  const a = await log.submit('u1', 'أضف محاكاة للروبوت');
  const b = await log.submit('u2', '  اضف   مُحاكاة للروبوت! ');
  await log.submit('u1', 'أضف محاكاة للروبوت');
  assert.strictEqual(a.id, b.id);
  assert.strictEqual((await log.list())[0].users, 2);
});

test('concurrent votes are all counted', async () => {
  const { log } = make();
  await Promise.all(Array.from({ length: 10 }, (_, i) => log.submit(`u${i}`, 'export the BOM')));
  assert.strictEqual((await log.list())[0].users, 10);
});

test('daily limit resets the next day', async () => {
  const { log, clock } = make();
  for (let i = 0; i < DAILY_LIMIT; i++) await log.submit('u1', `request number ${i}`);
  assert.strictEqual((await log.submit('u1', 'one more thing')).reason, 'DAILY_LIMIT');
  clock.t += 86_400_000;
  assert.strictEqual((await log.submit('u1', 'one more thing')).ok, true);
});

test('contact data, secrets and raw user keys are not stored', async () => {
  const { log, store } = make();
  await log.submit('device-ABC', 'call +212 612-345678 or a@b.com key sk-abcdefghijklmnop');
  const dump = JSON.stringify([...store.docs]);
  for (const s of ['612', 'a@b.com', 'abcdefghij', 'device-ABC']) assert.ok(!dump.includes(s), s);
  assert.strictEqual(redact('gear with 24 teeth, 1500 rpm'), 'gear with 24 teeth, 1500 rpm');
});

test('status changes are filtered, ordered and audited', async () => {
  const { log, store } = make();
  const a = await log.submit('u1', 'first idea');
  await log.submit('u1', 'second idea');
  await log.submit('u2', 'second idea');
  assert.strictEqual((await log.list())[0].text, 'second idea');
  await log.setStatus(a.id, 'accepted', 'owner');
  assert.deepStrictEqual((await log.list('accepted')).map((r) => r.id), [a.id]);
  assert.strictEqual([...store.docs.keys()].filter((k) => k.startsWith('audit_')).length, 1);
});

test('bad input is rejected', () => {
  const { log } = make();
  assert.throws(() => log.submit('u1', 'abc'), /BAD_TEXT/);
  assert.throws(() => log.submit('u1', '!!!!!!!'), /BAD_TEXT/);
  assert.throws(() => log.submit('', 'valid text'), /BAD_USER/);
  assert.throws(() => createRequestLog(memoryStore(), { salt: 'short' }), /BAD_SALT/);
});

test('firestore adapter maps transaction and query', async () => {
  const data = new Map();
  const db = {
    collection: (c) => ({
      doc: (k) => `${c}/${k}`,
      where: (f, _op, v) => ({ limit: () => ({ get: async () => ({ docs: [...data.values()].filter((d) => d[f] === v).map((d) => ({ data: () => d })) }) }) }),
    }),
    runTransaction: (fn) => fn({
      get: async (r) => ({ exists: data.has(r), data: () => data.get(r) }),
      set: (r, v) => data.set(r, v),
    }),
  };
  const log = createRequestLog(firestoreStore(db), { salt: 'test-salt-0123456789' });
  await log.submit('u1', 'hello workshop');
  assert.strictEqual((await log.list()).length, 1);
});
