'use strict';
const { createHash, createHmac, randomUUID } = require('crypto');
// User request log. The caller authenticates: userKey is a server-verified identity,
// and only the owner may call setStatus/list. Raw user keys are never stored.

const STATUSES = ['new', 'accepted', 'rejected', 'done'];
const DAILY_LIMIT = 20;
const MIN_TEXT = 5;
const MAX_TEXT = 1000;

const need = (ok, code) => { if (!ok) throw new Error(code); };
const isStr = (v, max) => typeof v === 'string' && v.length > 0 && v.length <= max;

/** Best effort only: removes common secrets and contact data, not names or addresses. */
function redact(text) {
  return text
    .replace(/[^\s@]+@[^\s@]+\.[^\s@]+/g, '[email]')
    .replace(/\b(sk|ghp|gho|github_pat|AIza)[-_A-Za-z0-9]{12,}/g, '[secret]')
    .replace(/\+?[0-9٠-٩](?:[ .-]?[0-9٠-٩]){7,}/g, '[number]');
}

/** Same id for texts that differ only in case, spacing, punctuation or Arabic marks. */
function requestId(text) {
  const norm = text.normalize('NFKC').toLowerCase()
    .replace(/[\u064B-\u065F\u0670\u0640]/g, '')
    .replace(/[أإآ]/g, 'ا')
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  return norm ? createHash('sha256').update(norm).digest('hex').slice(0, 32) : null;
}

function createRequestLog(store, { salt, now = Date.now } = {}) {
  need(isStr(salt, 500) && salt.length >= 16, 'BAD_SALT');
  const userHash = (key) => createHmac('sha256', salt).update(key).digest('hex').slice(0, 32);

  return {
    submit(userKey, text) {
      need(isStr(userKey, 200), 'BAD_USER');
      need(typeof text === 'string', 'BAD_TEXT');
      const clean = redact(text.trim().slice(0, MAX_TEXT));
      const id = clean.length >= MIN_TEXT ? requestId(clean) : null;
      need(id, 'BAD_TEXT');
      const user = userHash(userKey);
      return store.transaction(async (t) => {
        const at = now();
        const rateKey = `rate_${user}_${new Date(at).toISOString().slice(0, 10)}`;
        const seen = await t.get(`vote_${id}_${user}`);
        const old = await t.get(`req_${id}`);
        const rate = (await t.get(rateKey)) || { count: 0 };
        if (seen) return { ok: true, id, duplicate: true };
        if (rate.count >= DAILY_LIMIT) return { ok: false, reason: 'DAILY_LIMIT' };
        t.set(rateKey, { count: rate.count + 1 });
        t.set(`vote_${id}_${user}`, { at });
        t.set(`req_${id}`, old
          ? { ...old, users: old.users + 1, updatedAt: at }
          : { id, text: clean, status: 'new', users: 1, createdAt: at, updatedAt: at });
        return { ok: true, id, duplicate: false };
      });
    },

    setStatus(id, status, actor) {
      need(isStr(id, 32) && STATUSES.includes(status) && isStr(actor, 80), 'BAD_STATUS');
      return store.transaction(async (t) => {
        const r = await t.get(`req_${id}`);
        need(r, 'NO_REQUEST');
        t.set(`req_${id}`, { ...r, status, updatedAt: now() });
        t.set(`audit_${now()}_${randomUUID()}`, { request: id, from: r.status, to: status, actor, at: now() });
      });
    },

    /** The owner's automatic-run order: { files, maxCost, queuedAt, result? }. */
    setJob(id, job) {
      need(isStr(id, 32) && job && typeof job === 'object', 'BAD_JOB');
      return store.transaction(async (t) => {
        const r = await t.get(`req_${id}`);
        need(r, 'NO_REQUEST');
        t.set(`req_${id}`, { ...r, job, updatedAt: now() });
      });
    },

    /** Pipeline state of a request (workshop, state, attempts). Server code only. */
    setTask(id, task) {
      need(isStr(id, 32) && task && typeof task === 'object', 'BAD_TASK');
      return store.transaction(async (t) => {
        const r = await t.get(`req_${id}`);
        need(r, 'NO_REQUEST');
        t.set(`req_${id}`, { ...r, task: JSON.parse(JSON.stringify(task)), updatedAt: now() });
      });
    },

    /** Most requested first. */
    async list(status = 'new') {
      need(STATUSES.includes(status), 'BAD_STATUS');
      const rows = await store.byStatus(status);
      return rows.sort((a, b) => b.users - a.users || a.createdAt - b.createdAt);
    },
  };
}

/** Adapter for firebase-admin Firestore. byStatus reads at most 500 documents. */
function firestoreStore(db, collection = 'user_requests') {
  const ref = (key) => db.collection(collection).doc(key);
  return {
    transaction: (fn) => db.runTransaction((t) => fn({
      get: async (key) => { const d = await t.get(ref(key)); return d.exists ? d.data() : undefined; },
      set: (key, value) => { t.set(ref(key), value); },
    })),
    byStatus: async (status) =>
      (await db.collection(collection).where('status', '==', status).limit(500).get()).docs.map((d) => d.data()),
  };
}

module.exports = { createRequestLog, firestoreStore, redact, requestId, STATUSES, DAILY_LIMIT };
