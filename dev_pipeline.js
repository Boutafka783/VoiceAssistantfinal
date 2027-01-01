'use strict';
// The autonomous cycle: intake -> classify -> plan -> develop -> review -> update candidate -> owner.
// It reuses the request log, ledger and dev agent. It never merges, signs or deploys.
const { createHash } = require('crypto');
const { staticReview, diff } = require('./dev_review');

// One agent profile per workshop. Only files that the signed update system can ship.
const WORKSHOPS = {
  arch: { name: 'العمارة', file: 'architecture_lab.html', words: ['عمار', 'مبنى', 'منزل', 'مخطط', 'غرف', 'architect', 'building', 'floor'] },
  mech: { name: 'الميكانيك', file: 'mech_style.css', words: ['ميكانيك', 'ترس', 'تروس', 'محرك', 'mechanic', 'gear', 'engine'] },
  flight: { name: 'الطيران', file: 'flight_analysis.js', words: ['طيران', 'طائر', 'درون', 'مروح', 'flight', 'drone', 'propeller'] },
  robot: { name: 'الروبوتات', file: 'robot_studio.html', words: ['روبوت', 'ذراع', 'مفصل', 'robot', 'servo'] },
  circuit: { name: 'الدوائر', file: 'circuit_sim.html', words: ['دائر', 'دوائر', 'مقاوم', 'اردوينو', 'circuit', 'arduino', 'resistor'] },
};
const MAX_ATTEMPTS = 3;
const STALE_MS = 30 * 60_000;
const WAIT = /^(INSUFFICIENT|PAUSED|WATCHER_DOWN)/; // nothing spent: not an attempt
const norm = (t) => t.toLowerCase().replace(/[أإآ]/g, 'ا').replace(/[\u064B-\u065F]/g, '');

/** Free and deterministic. Ambiguous or unknown text is left for the owner. */
function classify(text) {
  const t = norm(text);
  const hits = Object.entries(WORKSHOPS).map(([id, w]) => [id, w.words.filter((k) => t.includes(norm(k))).length])
    .filter(([, n]) => n).sort((a, b) => b[1] - a[1]);
  const workshop = hits.length && hits[0][1] !== hits[1]?.[1] ? hits[0][0] : null;
  const type = /خطا|عطل|لا يعمل|لا تعمل|bug|crash|error/.test(t) ? 'bug' : 'feature';
  return { workshop, type };
}

function checkPlan(p) {
  const int = (v, min, max) => Number.isSafeInteger(v) && v >= min && v <= max;
  if (!p || !int(p.maxCost, 1, 5e6) || !int(p.reviewMaxCost, 1, 1e6) || !int(p.dailyTasks, 1, 20) || !int(p.minUsers, 1, 1000)) throw new Error('BAD_PLAN');
  const workshops = {};
  for (const [id, w] of Object.entries(p.workshops || {})) {
    if (!Object.hasOwn(WORKSHOPS, id) || !int(w?.priority, 1, 5)) throw new Error('BAD_PLAN');
    const goals = (w.goals || []).map(String).filter((g) => g.trim().length >= 5).slice(0, 20);
    workshops[id] = { priority: w.priority, goals };
  }
  if (!Object.keys(workshops).length) throw new Error('BAD_PLAN');
  const { maxCost, reviewMaxCost, dailyTasks, minUsers } = p;
  return { maxCost, reviewMaxCost, dailyTasks, minUsers, workshops };
}

function createPipeline({ ledger, requests, agent, git, reviewer, freeReviewer, store, checkWatchers, models = {}, now = Date.now }) {
  const EMPTY = { plan: null, updates: {}, history: [], day: '', today: 0, lastError: null };
  const state = () => store.transaction(async (t) => ({ ...EMPTY, ...(await t.get('state')) }));
  const change = (fn) => store.transaction(async (t) => {
    const s = { ...EMPTY, ...(await t.get('state')) };
    fn(s); t.set('state', s);
  });
  const all = async () => (await Promise.all(['new', 'accepted', 'done', 'rejected'].map((x) => requests.list(x)))).flat();
  const save = (r, patch) => { r.task = { ...r.task, ...patch, at: now() }; return requests.setTask(r.id, r.task); };

  // Intake + planning: free. Only requests matching the approved plan become tasks.
  async function triage(plan) {
    for (const [id, w] of Object.entries(plan.workshops)) {
      for (const goal of w.goals) {
        const r = await requests.submit(`plan-${id}`, goal);
        const row = r.ok && !r.duplicate && (await requests.list('new')).find((x) => x.id === r.id);
        if (row) await save(row, { workshop: id, type: 'goal', source: 'plan', state: 'triaged', attempts: 0 });
      }
    }
    for (const r of await requests.list('new')) {
      if (!r.task) await save(r, { ...classify(r.text), source: 'user', state: 'triaged', attempts: 0 });
      const w = plan.workshops[r.task.workshop];
      if (!w || (r.task.source !== 'plan' && r.users < plan.minUsers)) continue;
      await save(r, { state: 'queued' });
      await requests.setStatus(r.id, 'accepted', 'planner');
    }
  }

  const score = (plan, r) => (r.task.source === 'plan' ? 100 : 0) + plan.workshops[r.task.workshop].priority * 10
    + (r.task.type === 'bug' ? 5 : 0) + Math.min(r.users, 9);

  async function review(r, branch, file, taskId, plan) {
    const before = await git.read(file), after = await git.read(file, branch);
    const issues = staticReview(file, before || '', after || '');
    if (issues.length) return { ok: false, issues, after };
    const changes = diff(before, after);
    if (JSON.stringify(changes).length > 60_000) return { ok: false, issues: ['DIFF_TOO_LARGE'], after };
    const hold = await ledger.reserve(`rev-${taskId}`, plan.reviewMaxCost);
    let free = !!freeReviewer && hold.reason === 'INSUFFICIENT';
    if (!free && (!hold.ok || hold.duplicate)) return { ok: false, issues: [hold.reason || 'REVIEW_ALREADY_RUN'], after };
    const input = { request: r.text, file, changes };
    const failed = { ok: false, issues: ['REVIEWER_FAILED'], after };
    let out;
    if (!free) {
      try { out = await reviewer(input); } catch (e) {
        if (e.notBilled === true) await ledger.release(`rev-${taskId}`);
        if (!(freeReviewer && e.notBilled === true && e.message === 'MODEL_402')) return failed;
        free = true;
      }
    }
    if (free) {
      try { out = await freeReviewer(input); } catch (_) { return failed; }
      if (out?.cost > 0) { await ledger.setPaused(true, 'free-guard'); return { ok: false, issues: ['FREE_MODEL_CHARGED'], after }; }
    } else {
      if (!Number.isSafeInteger(out?.cost)) return { ok: false, issues: ['UNKNOWN_COST'], after };
      await ledger.settle(`rev-${taskId}`, out.cost);
    }
    return { ok: out.approved === true, free, issues: out.issues || [], after };
  }

  // Update candidate: an UNSIGNED manifest. Signing stays with the owner (zv_signer.html).
  async function candidate(r, file, after, branch, url, used) {
    const w = r.task.workshop;
    const old = (await git.read(`zv_${w}.txt`)) || '';
    const version = Number(/^version (\d+)$/m.exec(old)?.[1] || 0) + 1;
    const files = new Map([...old.matchAll(/^file (\S+) ([0-9a-f]{64})$/gm)].map((m) => [m[1], m[2]]));
    files.set(file, createHash('sha256').update(after).digest('hex'));
    const manifest = ['zevorix-update 1', `version ${version}`,
      ...[...files].sort().map(([n, h]) => `file ${n} ${h}`)].join('\n') + '\n';
    await change((s) => { s.updates[w] = { requestId: r.id, text: r.text, file, version, branch, url, manifest, used, at: now() }; });
  }

  async function develop(r, plan) {
    const w = WORKSHOPS[r.task.workshop];
    const attempt = r.task.attempts + 1;
    const taskId = `p-${r.id}-${attempt}`;
    await save(r, { state: 'running', taskId });
    const note = `\nWorkshop: ${r.task.workshop}. Keep Arabic/RTL support and existing features.`
      + (r.task.issues?.length ? `\nThe previous attempt was rejected for: ${r.task.issues.join('; ')}` : '');
    const out = await agent.run(taskId, { requestId: r.id, files: [w.file], maxCost: plan.maxCost, note });
    // A free model's rate limit passes by itself: not an attempt.
    const limited = out.free && out.detail === 'MODEL_429';
    if (!out.ok && (limited || WAIT.test(out.reason))) return save(r, { state: 'queued', waiting: limited ? out.detail : out.reason });
    await change((s) => { s.today += 1; });
    let issues = [out.reason];
    // Which model did the work, and whether it was the free one.
    const pick = (free, paid, fallback) => ({ model: (free ? fallback : paid) || '', free: !!free });
    const used = out.ok ? { dev: pick(out.free, models.dev, models.freeDev) } : null;
    if (out.ok) {
      const result = await review(r, out.branch, w.file, taskId, plan);
      // free stays undefined when no model reviewed (static checks refused the change).
      if (result.free !== undefined) used.review = pick(result.free, models.rev, models.freeRev);
      await change((s) => { s.lastUsed = { ...used, at: now() }; });
      if (result.ok) {
        await candidate(r, w.file, result.after, out.branch, out.url, used);
        return save(r, { state: 'awaiting_owner', attempts: attempt, branch: out.branch, url: out.url, issues: [], waiting: null });
      }
      issues = result.issues.map((x) => String(x).slice(0, 200)).slice(0, 8);
    }
    return save(r, { state: attempt >= MAX_ATTEMPTS ? 'failed' : 'queued', attempts: attempt, issues, waiting: null });
  }

  let busy = false;
  async function tick() {
    if (busy) return { skipped: 'BUSY' };
    busy = true;
    try {
      const { plan } = await state();
      if (!plan) return { skipped: 'NO_APPROVED_PLAN' };
      await triage(plan);
      const day = new Date(now()).toISOString().slice(0, 10);
      await change((s) => { if (s.day !== day) { s.day = day; s.today = 0; } s.lastError = null; });
      const s = await state();
      const accepted = (await requests.list('accepted')).filter((r) => r.task);
      // A run cut off by a restart counts as a failed attempt; its money stays held.
      for (const r of accepted.filter((x) => x.task.state === 'running' && now() - x.task.at > STALE_MS)) {
        const attempts = r.task.attempts + 1;
        await save(r, { state: attempts >= MAX_ATTEMPTS ? 'failed' : 'queued', attempts, issues: ['INTERRUPTED'] });
      }
      if (s.today >= plan.dailyTasks) return { skipped: 'DAILY_TASKS' };
      // One open update per workshop, so branches never conflict.
      const next = accepted.filter((r) => r.task.state === 'queued' && plan.workshops[r.task.workshop] && !s.updates[r.task.workshop])
        .sort((a, b) => score(plan, b) - score(plan, a) || a.createdAt - b.createdAt)[0];
      if (!next) return { skipped: 'NOTHING_TO_DO' };
      await checkWatchers();
      const { blocked, available } = await ledger.status();
      if (blocked || (!freeReviewer && available < plan.maxCost + plan.reviewMaxCost)) return { skipped: blocked || 'INSUFFICIENT' };
      await develop(next, plan);
      return { ran: next.id };
    } catch (e) {
      await change((s) => { s.lastError = { message: String(e.message).slice(0, 100), at: now() }; }).catch(() => {});
      return { skipped: 'ERROR' };
    } finally { busy = false; }
  }

  return {
    tick,
    approvePlan: async (p) => { const plan = p ? checkPlan(p) : null; await change((s) => { s.plan = plan; }); return { active: !!plan }; },
    /** merged: the owner has merged and signed by hand; this only records it. */
    async decide(workshop, merged) {
      const u = (await state()).updates[workshop];
      if (!u || typeof merged !== 'boolean') throw new Error('NO_UPDATE');
      const r = (await requests.list('accepted')).find((x) => x.id === u.requestId);
      if (r) { await save(r, { state: merged ? 'released' : 'rejected' }); await requests.setStatus(r.id, merged ? 'done' : 'rejected', 'owner'); }
      await change((s) => {
        // Central record of versions and their review outcome.
        s.history = [...s.history, { workshop, version: u.version, file: u.file, url: u.url, merged, review: 'passed', at: now() }].slice(-100);
        delete s.updates[workshop];
      });
      return { ok: true };
    },
    async assign(id, workshop) {
      if (!Object.hasOwn(WORKSHOPS, workshop)) throw new Error('BAD_WORKSHOP');
      const r = (await requests.list('new')).find((x) => x.id === id);
      if (!r) throw new Error('NO_REQUEST');
      await save(r, { workshop, state: 'triaged', attempts: 0, source: r.task?.source || 'user' });
      return { ok: true };
    },
    async overview() {
      const s = await state();
      const rows = await all();
      const budget = await ledger.status();
      // True when the next task cannot be covered by the paid budget.
      const freeNow = !!freeReviewer && !!s.plan && budget.available < s.plan.maxCost + s.plan.reviewMaxCost;
      return { budget, freeNow, lastUsed: s.lastUsed || null, plan: s.plan, updates: s.updates, history: s.history, today: s.today, lastError: s.lastError,
        agents: Object.entries(WORKSHOPS).map(([id, w]) => ({ id, name: w.name, file: w.file,
          active: !!s.plan?.workshops[id], running: rows.some((r) => r.task?.workshop === id && r.task.state === 'running') })),
        requests: rows.sort((a, b) => b.updatedAt - a.updatedAt).slice(0, 100)
          .map(({ id, text, status, users, task }) => ({ id, text, status, users, task: task || null })) };
    },
  };
}
module.exports = { createPipeline, classify, checkPlan, WORKSHOPS };
