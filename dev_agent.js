'use strict';
// Development agent core. Turns an owner-accepted request into one commit on agent/<taskId>.
// It never writes to main, never opens a pull request (Build.yml runs pull requests with
// secrets) and never merges. The model is injected; no model is chosen here.

const MAX_FILES = 5;
const MAX_BYTES = 300_000;
const PROTECTED = /^\.|repo[\s_.-]*agent|^(dev_budget|dev_agent|dev_server|request_log|zv_(update|signer|manifest|arch|mech|flight|robot|circuit)[\w.]*|ZvUpdate\w*\.java|ZvCommands\w*\.java|ZvAgentJs\.java|ZvVoiceLab\.kt|zv_voice_lab_patch|zv_client|webview_encryption_patch|wake_silent_patch|billing_core|license_restore)\b|^(Dockerfile|Build\.yml|package(-lock)?\.json|verify\.sh|assemble(_test)?\.py|requirements-verify\.txt|PROJECT_STATUS\.md|TASK-\d+\.md)$/i;

const isAllowedPath = (p) => typeof p === 'string' && /^[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}$/.test(p) && !PROTECTED.test(p);

function createDevAgent({ ledger, requests, model, git }) {
  const stop = (reason, extra) => ({ ok: false, reason, ...extra });

  return {
    /** files: the only paths the owner lets this task change. maxCost: micro-dollars. */
    async run(taskId, { requestId, files, maxCost }) {
      if (!/^[A-Za-z0-9_-]{1,60}$/.test(taskId || '')) return stop('BAD_TASK');
      if (!Array.isArray(files) || !files.length || files.length > MAX_FILES || !files.every(isAllowedPath)) return stop('FORBIDDEN_FILES');
      const request = (await requests.list('accepted')).find((r) => r.id === requestId);
      if (!request) return stop('NOT_ACCEPTED');

      const current = {};
      for (const path of files) current[path] = await git.read(path);

      const hold = await ledger.reserve(taskId, maxCost);
      if (!hold.ok) return stop(hold.reason || 'ALREADY_RUN');
      if (hold.duplicate) return stop('ALREADY_RUN');

      let out;
      try {
        out = await model({ request: request.text, files: current, maxCost });
      } catch (e) {
        // Unknown billing outcome keeps the money held.
        if (e.notBilled === true) await ledger.release(taskId);
        return stop('MODEL_FAILED');
      }
      if (!Number.isSafeInteger(out?.cost) || out.cost < 0) return stop('UNKNOWN_COST');
      await ledger.settle(taskId, out.cost);

      const changes = Array.isArray(out.changes) ? out.changes : [];
      const valid = changes.length > 0 && changes.every((c) => c && files.includes(c.path)
        && typeof c.content === 'string' && Buffer.byteLength(c.content) <= MAX_BYTES)
        && new Set(changes.map((c) => c.path)).size === changes.length;
      if (!valid) return stop('BAD_CHANGES');

      const branch = `agent/${taskId}`;
      try {
        return { ok: true, branch, url: await git.publish(branch, changes, `agent: ${taskId}`) };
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
    async read(path) {
      const file = await api(`contents/${encodeURIComponent(path)}?ref=${base}`);
      if (!file) return null;
      // Above 1 MB the API returns no content: refuse rather than treat it as empty.
      if (file.encoding !== 'base64') throw new Error('FILE_TOO_LARGE');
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
