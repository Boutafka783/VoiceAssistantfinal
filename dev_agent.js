'use strict';
// Development agent core. Turns an owner-accepted request into one commit on agent/<taskId>.
// It never writes to main, never opens a pull request (Build.yml runs pull requests with
// secrets) and never merges. The model is injected; no model is chosen here.

const MAX_FILES = 5;
const MAX_BYTES = 300_000; // text the model may write in one file
const MAX_FILE_BYTES = 5_000_000; // size of a file it may edit
const PROTECTED = /^\.|repo[\s_.-]*agent|^(dev_budget|dev_agent|dev_server|dev_pipeline|dev_review|dev_dashboard|request_log|zv_(update|signer|manifest|arch|mech|flight|robot|circuit)[\w.]*|ZvUpdate\w*\.java|ZvCommands\w*\.java|ZvAgentJs\.java|ZvVoiceLab\.kt|zv_voice_lab_patch|zv_client|webview_encryption_patch|wake_silent_patch|billing_core|license_restore)\b|^(Dockerfile|Build\.yml|package(-lock)?\.json|verify\.sh|assemble(_test)?\.py|requirements-verify\.txt|PROJECT_STATUS\.md|TASK-\d+\.md)$/i;

const isAllowedPath = (p) => typeof p === 'string' && /^[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}$/.test(p) && !PROTECTED.test(p);

/** Applies exact, unique replacements. An empty `old` only creates a missing file.
 *  Returns null if any edit is unsafe. */
function applyEdits(current, edits) {
  const next = new Map(), written = new Map();
  for (const e of edits) {
    if (!e || !Object.hasOwn(current, e.path) || typeof e.old !== 'string' || typeof e.new !== 'string') return null;
    const text = next.get(e.path) ?? current[e.path];
    if (!e.old) {
      if (text !== null || !e.new) return null;
      next.set(e.path, e.new);
    } else {
      if (typeof text !== 'string') return null;
      const at = text.indexOf(e.old);
      if (at < 0 || text.indexOf(e.old, at + 1) >= 0) return null;
      next.set(e.path, text.slice(0, at) + e.new + text.slice(at + e.old.length));
    }
    written.set(e.path, (written.get(e.path) || 0) + Buffer.byteLength(e.new));
  }
  if ([...written.values()].some((n) => n > MAX_BYTES)) return null;
  const changes = [...next].map(([path, content]) => ({ path, content }));
  return changes.every((c) => Buffer.byteLength(c.content) <= MAX_FILE_BYTES) ? changes : null;
}

function createDevAgent({ ledger, requests, model, git, freeModel }) {
  const stop = (reason, extra) => ({ ok: false, reason, ...extra });

  return {
    /** files: the only paths the owner lets this task change. maxCost: micro-dollars. */
    async run(taskId, { requestId, files, maxCost, note = '' }) {
      if (!/^[A-Za-z0-9_-]{1,60}$/.test(taskId || '')) return stop('BAD_TASK');
      if (!Array.isArray(files) || !files.length || files.length > MAX_FILES || !files.every(isAllowedPath)) return stop('FORBIDDEN_FILES');
      const request = (await requests.list('accepted')).find((r) => r.id === requestId);
      if (!request) return stop('NOT_ACCEPTED');

      const current = {};
      for (const path of files) current[path] = await git.read(path);

      const hold = await ledger.reserve(taskId, maxCost);
      // INSUFFICIENT is only reported when nothing else blocks (pause, watchers).
      let free = !!freeModel && hold.reason === 'INSUFFICIENT';
      if (!hold.ok && !free) return stop(hold.reason || 'ALREADY_RUN');
      if (hold.duplicate) return stop('ALREADY_RUN');

      let out;
      const input = { request: request.text + note, files: current, maxCost };
      // Only a status code or a fixed word reaches the owner, never the provider's text.
      const failed = (e) => stop('MODEL_FAILED', { free, detail: /^MODEL_\d{3}$/.test(e.message) ? e.message
        : e.name === 'TimeoutError' ? 'TIMEOUT' : 'NO_RESPONSE' });
      if (!free) {
        try {
          out = await model(input);
        } catch (e) {
          // Unknown billing outcome keeps the money held.
          if (e.notBilled === true) await ledger.release(taskId);
          // 402: the OpenRouter account itself is out of credit.
          if (!(freeModel && e.notBilled === true && e.message === 'MODEL_402')) return failed(e);
          free = true;
        }
      }
      if (free) {
        try { out = await freeModel(input); } catch (e) { return failed(e); }
        if (out?.cost > 0) { await ledger.setPaused(true, 'free-guard'); return stop('FREE_MODEL_CHARGED'); }
      } else {
        if (!Number.isSafeInteger(out?.cost) || out.cost < 0) return stop('UNKNOWN_COST');
        await ledger.settle(taskId, out.cost);
      }

      // Edits only: a whole-file rewrite (out.changes) is never accepted.
      const changes = Array.isArray(out.edits) ? applyEdits(current, out.edits) : null;
      if (!changes?.length) return stop('BAD_CHANGES');

      const branch = `agent/${taskId}`;
      try {
        return { ok: true, ...(free && { free }), branch, url: await git.publish(branch, changes, `agent: ${taskId}`) };
      } catch (e) {
        return stop('PUBLISH_FAILED', { changes }); // paid work is handed back, not lost
      }
    },
  };
}

/** GitHub Git Data API. publish only CREATES an agent/ branch; it cannot update any ref. */
function githubRepo({ repo, token, base = 'main', fetchFn = fetch }) {
  const api = async (path, body) => {
    const res = await fetchFn(`https://api.github.com/repos/${repo}/${path}`, {
      method: body ? 'POST' : 'GET',
      headers: { authorization: `Bearer ${token}`, accept: 'application/vnd.github+json', 'user-agent': 'zevorix-dev-agent' },
      body: body && JSON.stringify(body),
    });
    if (res.status === 404 && !body) return null;
    if (!res.ok) throw new Error(`GITHUB_${res.status}`);
    return res.json();
  };
  return {
    async read(path, ref = base) {
      const file = await api(`contents/${encodeURIComponent(path)}?ref=${encodeURIComponent(ref)}`);
      if (!file) return null;
      if (file.size > MAX_FILE_BYTES) throw new Error('FILE_TOO_LARGE');
      // Above 1 MB the contents API returns no content: fetch the blob instead.
      if (file.encoding !== 'base64') file.content = (await api(`git/blobs/${file.sha}`))?.content;
      if (typeof file.content !== 'string') throw new Error('FILE_UNREADABLE');
      return Buffer.from(file.content, 'base64').toString('utf8');
    },
    async publish(branch, changes, message) {
      if (!branch.startsWith('agent/')) throw new Error('BAD_BRANCH');
      const head = (await api(`git/ref/heads/${base}`)).object.sha;
      const parent = await api(`git/commits/${head}`);
      const tree = await api('git/trees', { base_tree: parent.tree.sha,
        tree: changes.map((c) => ({ path: c.path, mode: '100644', type: 'blob', content: c.content })) });
      const commit = await api('git/commits', { message, tree: tree.sha, parents: [head] });
      await api('git/refs', { ref: `refs/heads/${branch}`, sha: commit.sha });
      return `https://github.com/${repo}/compare/${base}...${branch}`;
    },
  };
}

module.exports = { createDevAgent, githubRepo, isAllowedPath };
