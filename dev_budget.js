'use strict';
const { randomUUID } = require('crypto');
// Development budget ledger. Money is kept in integer micro-dollars (1 USD = 1,000,000).
// The caller authenticates: only server code may call recordTopup/setPaused, never an agent.

const SHARE_PERCENT = 5;
const WATCHERS = ['balance', 'feedback'];
const HEARTBEAT_TTL_MS = 5 * 60_000;
const EMPTY = { allocated: 0, reserved: 0, spent: 0, paused: false, heartbeats: {} };

const isId = (v) => typeof v === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(v);
const isAmount = (v) => Number.isSafeInteger(v) && v >= 0;
const need = (ok, code) => { if (!ok) throw new Error(code); };

function createLedger(store, now = Date.now) {
  // Every operation is one transaction: all reads first, then writes.
  const tx = (fn) => store.transaction(async (t) => fn(t, { ...EMPTY, ...(await t.get('state')) }));
  const audit = (t, kind, key, data) => t.set(`audit_${now()}_${kind}_${key}_${randomUUID()}`, { kind, key, at: now(), ...data });
  const save = (t, state) => t.set('state', state);
  const available = (s) => s.allocated - s.reserved - s.spent;

  const blockReason = (s) => {
    if (s.paused) return 'PAUSED';
    const down = WATCHERS.find((w) => !(now() - s.heartbeats[w] <= HEARTBEAT_TTL_MS));
    return down ? `WATCHER_DOWN:${down}` : null;
  };

  return {
    /** 5% of a NEW top-up, once per top-up id. The remaining balance is never re-counted. */
    recordTopup(id, amount) {
      need(isId(id) && isAmount(amount) && amount > 0, 'BAD_TOPUP');
      return tx(async (t, s) => {
        const seen = await t.get(`topup_${id}`);
        if (seen) { need(seen.amount === amount, 'TOPUP_CONFLICT'); return { added: 0, duplicate: true }; }
        const share = Math.floor((amount * SHARE_PERCENT) / 100);
        t.set(`topup_${id}`, { amount, share, at: now() });
        save(t, { ...s, allocated: s.allocated + share });
        audit(t, 'topup', id, { amount, share });
        return { added: share, duplicate: false };
      });
    },

    heartbeat(watcher) {
      need(WATCHERS.includes(watcher), 'BAD_WATCHER');
      return tx(async (t, s) => save(t, { ...s, heartbeats: { ...s.heartbeats, [watcher]: now() } }));
    },

    setPaused(paused, actor) {
      need(typeof paused === 'boolean' && isId(actor), 'BAD_PAUSE');
      return tx(async (t, s) => {
        save(t, { ...s, paused });
        audit(t, 'pause', actor, { paused });
      });
    },

    /** Hold money BEFORE a paid request is sent. Send only when ok is true and duplicate is false. */
    reserve(id, amount) {
      need(isId(id) && isAmount(amount) && amount > 0, 'BAD_RESERVATION');
      return tx(async (t, s) => {
        const seen = await t.get(`res_${id}`);
        if (seen) { need(seen.amount === amount, 'RESERVATION_CONFLICT'); return { ok: seen.status === 'held', duplicate: true }; }
        const reason = blockReason(s) || (amount > available(s) ? 'INSUFFICIENT' : null);
        if (reason) return { ok: false, reason };
        t.set(`res_${id}`, { amount, status: 'held', at: now() });
        save(t, { ...s, reserved: s.reserved + amount });
        audit(t, 'reserve', id, { amount });
        return { ok: true, duplicate: false };
      });
    },

    /** Record the real cost. A cost above the hold is still recorded, and pauses development. */
    settle(id, actual) {
      need(isId(id) && isAmount(actual), 'BAD_SETTLEMENT');
      return tx(async (t, s) => {
        const r = await t.get(`res_${id}`);
        need(r, 'NO_RESERVATION');
        if (r.status === 'settled') { need(r.actual === actual, 'SETTLEMENT_CONFLICT'); return { overrun: r.actual > r.amount }; }
        need(r.status === 'held', 'NOT_HELD');
        const overrun = actual > r.amount;
        t.set(`res_${id}`, { ...r, status: 'settled', actual });
        save(t, { ...s, reserved: s.reserved - r.amount, spent: s.spent + actual, paused: s.paused || overrun });
        audit(t, 'settle', id, { actual, overrun });
        return { overrun };
      });
    },

    /** Only when the request is KNOWN not to have been billed. Unknown outcome: keep the hold. */
    release(id) {
      need(isId(id), 'BAD_RESERVATION');
      return tx(async (t, s) => {
        const r = await t.get(`res_${id}`);
        need(r, 'NO_RESERVATION');
        if (r.status === 'released') return;
        need(r.status === 'held', 'NOT_HELD');
        t.set(`res_${id}`, { ...r, status: 'released' });
        save(t, { ...s, reserved: s.reserved - r.amount });
        audit(t, 'release', id, { amount: r.amount });
      });
    },

    status() {
      return tx(async (t, s) => ({
        allocated: s.allocated, reserved: s.reserved, spent: s.spent,
        available: available(s), paused: s.paused, blocked: blockReason(s),
      }));
    },
  };
}

/** Adapter for the firebase-admin Firestore instance the server already has. */
function firestoreStore(db, collection = 'dev_budget') {
  const ref = (key) => db.collection(collection).doc(key);
  return {
    transaction: (fn) => db.runTransaction((t) => fn({
      get: async (key) => { const d = await t.get(ref(key)); return d.exists ? d.data() : undefined; },
      set: (key, value) => { t.set(ref(key), value); },
    })),
  };
}

module.exports = { createLedger, firestoreStore, SHARE_PERCENT, HEARTBEAT_TTL_MS };
