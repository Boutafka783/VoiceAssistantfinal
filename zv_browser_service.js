'use strict';
// Zevorix Agent Browser - shared service for all agents.
//  * in-process: require('./zv_browser_service').createAgentBrowser(...) inside index.js
//  * standalone: `node zv_browser_service.js`, and point the main server at it with ZV_BROWSER_URL
const crypto = require('crypto');
const http = require('http');
const { createBrowser, toContext, terms, score, selectText, queryTerms, BrowseError } = require('./zv_browser');

const TTL_MS = 24 * 3600_000;
const flag = (v) => v === '1' || v === 'true';

// Matching specs first, so the 25 that are stored are the useful ones.
const relevant = (query, specs) => {
    const words = queryTerms(query), hit = (s) => words.some(w => (s.name + ' ' + s.value).toLowerCase().includes(w));
    return specs.filter(hit).concat(specs.filter(s => !hit(s)));
};

// Shared research memory, private to one owner (device), with sources. Firestore when available, else memory.
function createStore(getDb = () => null) {
    const mem = [];
    const ownerId = (o) => crypto.createHash('sha256').update('zvb|' + o).digest('hex');
    async function save(owner, workshop, result) {
        if (!owner || !result.pages.length) return null;
        const rec = {
            id: crypto.randomUUID(), owner: ownerId(owner), workshop: String(workshop).slice(0, 30), query: String(result.query || '').slice(0, 300),
            createdAt: Date.now(), expireAt: new Date(Date.now() + TTL_MS), sources: result.sources,
            pages: result.pages.map(p => ({ url: p.url, title: p.title, fetchedAt: p.fetchedAt, sha256: p.sha256, text: selectText(p.text, result.query, 2000),
                prices: p.prices.slice(0, 10), specs: relevant(result.query, p.specs).slice(0, 25), tables: [] }))
        };
        const db = getDb();
        if (db) await db.collection('zv_browser_research').doc(rec.id).set(rec);
        else { mem.push(rec); if (mem.length > 200) mem.shift(); }
        return rec.id;
    }
    async function list(owner) {
        if (!owner) return [];
        const id = ownerId(owner), db = getDb();
        const all = db ? (await db.collection('zv_browser_research').where('owner', '==', id).limit(50).get()).docs.map(d => d.data()) : mem.filter(r => r.owner === id);
        return all.filter(r => Date.now() - r.createdAt < TTL_MS).sort((a, b) => b.createdAt - a.createdAt);
    }
    return { save, list };
}

function createAgentBrowser({ env = process.env, getDb, search, browser, fetchImpl = fetch } = {}) {
    const enabled = flag(env.ZV_BROWSER_ENABLED);
    const remote = (env.ZV_BROWSER_URL || '').replace(/\/+$/, '');
    const token = (env.ZV_BROWSER_TOKEN || '').trim();
    let blockedHosts = [];
    try { if (env.BASE_URL) blockedHosts = env.BASE_URL.split(',').map(u => new URL(u.trim()).hostname); } catch (_) { /* ignore */ }
    blockedHosts = blockedHosts.concat((env.ZV_BROWSER_BLOCKED_HOSTS || '').split(',').map(x => x.trim()).filter(Boolean));
    const local = browser || (enabled && !remote ? createBrowser({ js: flag(env.ZV_BROWSER_JS), chromiumPath: env.ZV_BROWSER_CHROMIUM_PATH,
        noSandbox: flag(env.ZV_BROWSER_NO_SANDBOX), blockedHosts }) : null);
    const store = createStore(getDb);
    const hits = new Map();
    const allowed = (key, max = 10) => {
        const now = Date.now(), list = (hits.get(key) || []).filter(t => now - t < 60_000);
        if (hits.size > 5000) hits.clear();
        if (list.length >= max) return false;
        hits.set(key, list.concat(now));
        return true;
    };

    async function call(method, params) {
        if (!remote) return method === 'open' ? local.open(params.url, params) : local.research(params);
        const r = await fetchImpl(`${remote}/v1/${method}`, { method: 'POST', body: JSON.stringify(params), signal: AbortSignal.timeout(65_000),
            headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token }, redirect: 'error' });
        const j = await r.json().catch(() => ({}));
        if (!r.ok) throw new BrowseError(j.error || 'SERVICE_ERROR');
        return j;
    }

    // One entry point for every agent. Returns pages + sources and remembers them for the other workshops.
    async function research({ owner, workshop = 'agent', query = '', urls = [], lang = 'ar', follow = true }) {
        if (!enabled) throw new BrowseError('DISABLED');
        if (!allowed(owner || 'anon')) throw new BrowseError('RATE_LIMIT');
        let start = urls.filter(u => typeof u === 'string').slice(0, 3);
        if (!start.length && query && search) start = (await search(query, lang)).map(x => x.url).filter(Boolean).slice(0, 3);
        if (!start.length) throw new BrowseError('NO_SOURCES');
        const result = await call('research', { query, urls: start, maxPages: 4, depth: follow ? 1 : 0, timeoutMs: 25000 });
        result.researchId = await store.save(owner, workshop, result).catch(e => { console.warn('[zv-browser] save:', e.message); return null; });
        return result;
    }

    // Extra prompt text for a workshop agent. Never throws: a browsing failure must not break the workshop.
    async function workshopContext({ body = {}, workshop, mode = '', prompt = '' }) {
        const none = { text: '', sources: [] };
        if (!enabled) return none;
        try {
            const owner = String(body.deviceId || '');
            const talk = ['ask', 'explain', 'chat'].includes(mode);
            let urls = Array.isArray(body.webUrls) ? body.webUrls : [];
            if (!urls.length && prompt.length <= 4000 && env.ZV_BROWSER_AUTO_URLS !== '0')
                urls = (prompt.match(/https?:\/\/[^\s<>"'`)\]}،]+/g) || []).map(u => u.replace(/[.,;:!?]+$/, ''));
            const query = String(body.searchQuery || prompt).slice(0, 200);
            if (urls.length || body.webResearch === true) {
                const r = await research({ owner, workshop, query, urls, lang: body.lang });
                return r.pages.length ? { text: toContext(r), sources: r.sources } : none;
            }
            if (!talk && !body.researchId) return none;
            // Reuse what another workshop of this user already found, only when it is clearly related.
            const words = terms(prompt);
            const found = (await store.list(owner)).find(r => body.researchId ? r.id === body.researchId
                : score(words, r.query + ' ' + r.sources.map(s => s.title).join(' ')) >= 2);
            if (!found) return none;
            return { text: 'Earlier research shared by the ' + found.workshop + ' agent:\n' + toContext(found, 5000, prompt), sources: found.sources };
        } catch (e) {
            console.warn('[zv-browser] workshop context:', e.code || e.message);
            return none;
        }
    }

    const agentTool = {
        free: true, confirm: false,
        en: 'Reads web pages with the internal browser (no window opens) and returns text, tables, prices and specs with sources. It follows related links of the same site. Use it when the user gives a link or asks for details from a page.',
        args: { url: { type: 'text', required: true, max: 500 }, goal: { type: 'text', required: false, max: 200 } }
    };

    // Token-protected HTTP API for services (the app itself does not call it).
    async function handle(method, path, auth, body) {
        const a = Buffer.from(String(auth || '')), b = Buffer.from('Bearer ' + token);
        if (!enabled || token.length < 32) return [404, { error: 'DISABLED' }];
        if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return [401, { error: 'UNAUTHORIZED' }];
        const owner = typeof body.owner === 'string' ? body.owner.slice(0, 120) : '';
        try {
            if (method === 'POST' && path === '/v1/open') return [200, await call('open', { url: String(body.url || ''), mode: body.mode })];
            if (method === 'POST' && path === '/v1/research') {
                const urls = Array.isArray(body.urls) ? body.urls.map(String) : [];
                const r = await call('research', { query: String(body.query || '').slice(0, 300), urls, maxPages: body.maxPages ?? 4,
                    depth: body.depth ?? 1, anySite: body.anySite === true, paginate: body.paginate !== false, timeoutMs: body.timeoutMs });
                r.researchId = await store.save(owner, body.workshop || 'api', r);
                return [200, r];
            }
            if (method === 'POST' && path === '/v1/results') return [200, { results: (await store.list(owner)).slice(0, 10).map(({ owner: _, ...r }) => r) }];
            return [404, { error: 'NOT_FOUND' }];
        } catch (e) {
            const code = e.code && /^[A-Z_0-9]+$/.test(e.code) ? e.code : 'FAILED';
            return [code === 'BUSY' ? 429 : ['BAD_URL', 'BLOCKED_URL'].includes(code) ? 400 : 502, { error: code }];
        }
    }

    function register(app, base = '/api/browser') {
        app.post(base + '/v1/:op', async (req, res) => {
            const [status, out] = await handle('POST', '/v1/' + req.params.op, req.headers.authorization, req.body || {});
            res.status(status).set('Cache-Control', 'no-store').json(out);
        });
    }

    return { enabled, research, workshopContext, agentTool, toContext, store, handle, register, close: () => local && local.close && local.close() };
}

function createServer(service) {
    return http.createServer((req, res) => {
        const send = (status, out) => { res.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' }); res.end(JSON.stringify(out)); };
        if (req.method === 'GET' && req.url === '/health') return send(200, { ok: true, enabled: service.enabled });
        const chunks = [];
        let size = 0;
        req.on('data', c => { size += c.length; if (size > 64 * 1024) req.destroy(); else chunks.push(c); });
        req.on('end', async () => {
            let body;
            try { body = JSON.parse(Buffer.concat(chunks).toString() || '{}') || {}; } catch (_) { return send(400, { error: 'BAD_JSON' }); }
            const [status, out] = await service.handle(req.method, req.url, req.headers.authorization, body);
            send(status, out);
        });
    });
}

module.exports = { createAgentBrowser, createServer, createStore };

if (require.main === module) {
    // The standalone service never forwards to another service.
    const service = createAgentBrowser({ env: { ...process.env, ZV_BROWSER_URL: '' } });
    const server = createServer(service);
    server.requestTimeout = 70_000;
    server.listen(Number(process.env.PORT) || 10001, '0.0.0.0', () => console.log('[zv-browser] listening, enabled:', service.enabled));
}
