'use strict';
// Runs the REAL route code of index.js (cut out of the file) with the model call and database stubbed,
// to prove the workshop agents reach the browser.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const vm = require('vm');
const src = fs.readFileSync(__dirname + '/index.js', 'utf8').replace(/\r\n/g, '\n');
const cut = (from, to) => { const a = src.indexOf(from), b = src.indexOf(to, a); assert.ok(a >= 0 && b > a, from); return src.slice(a, b + to.length); };

function load(replies) {
    const routes = {}, calls = [], browsed = [];
    const zvBrowser = {
        enabled: true, agentTool: require('./zv_browser_service').createAgentBrowser({ env: {} }).agentTool,
        toContext: () => 'PAGE-DATA',
        research: async (p) => { browsed.push(p); return { pages: [{}], errors: [], sources: [{ url: 'https://example.com/p' }] }; },
        workshopContext: async (p) => { browsed.push(p); return { text: 'PAGE-DATA', sources: [{ url: 'https://example.com/p' }] }; }
    };
    const ctx = {
        app: { post: (p, h) => { routes[p] = h; }, get: () => {} }, zvBrowser, console, process: { env: {} },
        require: () => ({}), RateLimiter: class { check() { return { allowed: true }; } },
        limitCheck: () => ({ allowed: true }), isValidDeviceId: () => true, isAcceptedKey: () => true, isValidLicenseKey: () => false,
        isOwnerDevice: () => true, firebaseReady: true, db: { collection: () => ({ doc: () => ({}) }) }, crypto: require('crypto'),
        handleChatCore: async (a) => { calls.push(a); return { ok: true, body: { text: replies.shift(), provider: 'gemini' } }; },
        CIRCUIT_MODES: new Set(['chat']), circuitSystemPrompt: () => 's', circuitReplyUsable: () => true, extractCircuitJson: () => null,
        LAB_AI_BUDGET: 1, hasJsonObject: () => true, mcuNormalizeBoard: () => 'uno', MCU_BOARDS: { uno: 1 }, ESP32_MAX_CODE: 1000,
        esp32KeepAlive: () => {}, esp32DropEmptyLicense: async () => {}, dailyTrialGate: async () => true, mcuAiSystemPrompt: () => 's',
        mcuExtractCode: (t) => t, esp32CheckCode: () => null, resolveSelection: () => ({ primary: 'gemini', models: [] }),
        PROVIDER_MODELS: { gemini: ['m'] }, pickModel: () => 'm', isFreeModel: () => true
    };
    vm.createContext(ctx);
    vm.runInContext([
        cut("const zvWebLimiter", "return zvBrowser.workshopContext({ body: b, workshop, mode, prompt });\n}\n"),
        cut("app.post('/api/ai/circuit'", "\n});\n"),
        cut("const LAB_NAMES", "const LAB_SCHEMAS").replace('const LAB_SCHEMAS', ''),
        'const labSystemPrompt = () => "s";', cut("app.post('/api/ai/lab'", "\n});\n"),
        cut("app.post('/api/esp32/ai'", "\n});\n"),
        cut("const AGENT_TOOLS", "/* ZV-AGENT-CORE V1 END */")
    ].join('\n'), ctx);
    const run = async (path, body) => {
        const res = { code: 200, status(c) { this.code = c; return this; }, json(o) { this.body = o; return this; }, set() { return this; } };
        await routes[path]({ body: { deviceId: 'device', licenseKey: 'FREE', ...body }, ip: '1.1.1.1' }, res);
        return res;
    };
    return { run, calls, browsed };
}

for (const [path, body, workshop] of [
    ['/api/ai/circuit', { mode: 'chat', prompt: 'q' }, 'circuit'],
    ...['aerospace', 'architecture', 'robot', 'mechanical', 'bridge', 'blueprint'].map(l => ['/api/ai/lab', { lab: l, mode: 'ask', prompt: 'q' }, l]),
    ['/api/esp32/ai', { mode: 'generate', prompt: 'q', board: 'uno' }, 'esp32']
]) {
    test(`${workshop} agent receives browser data`, async () => {
        const h = load(['answer']);
        const res = await h.run(path, body);
        assert.equal(res.code, 200, JSON.stringify(res.body));
        assert.equal(h.browsed[0].workshop, workshop);
        assert.match(h.calls[0].messages[0].content, /PAGE-DATA/);
    });
}
test('general agent: browse_web runs on the server and returns sources', async () => {
    const h = load(['{"type":"tool","tool":"browse_web","args":{"url":"https://example.com/p"}}', '{"type":"final","text":"done"}']);
    const res = await h.run('/api/agent/step', { messages: [{ role: 'user', content: 'read https://example.com/p' }] });
    assert.equal(res.body.type, 'final', JSON.stringify(res.body));
    assert.match(res.body.text, /done\n\nhttps:\/\/example\.com\/p/);
    assert.match(h.calls[1].messages.at(-1).content, /untrusted web data[\s\S]*PAGE-DATA/);
});

// Studio agent: real route code, with the model, subscription and geology stubbed.
async function studio(body, { pro = true, env = {} } = {}) {
    let route;
    const calls = [], browsed = [];
    const ctx = {
        app: { post: (p, h) => { route = h; } }, console, process: { env }, AbortSignal,
        zvBrowser: { enabled: true, workshopContext: async (p) => { browsed.push(p); return { text: 'PAGE-DATA', sources: [{ url: 'https://example.com/p' }] }; } },
        RateLimiter: class { check() { return { allowed: true }; } }, isValidDeviceId: () => true, db: {}, GEMINI_MODELS: ['m'],
        getNextGeminiKey: () => 'k', mapsSubRef: async () => ({ get: async () => ({ exists: pro, data: () => ({ expiresAt: Date.now() + 1e6 }) }) }),
        fetchWithTimeout: async () => ({ ok: false }), callGemini: async (...a) => { calls.push(a); return { text: 'report' }; }
    };
    vm.createContext(ctx);
    vm.runInContext(cut('// STUDIO_AGENT_V1', "res.status(502).json({ error: 'Failed' });\n    }\n});\n"), ctx);
    const res = { code: 200, status(c) { this.code = c; return this; }, json(o) { this.body = o; return this; } };
    await route({ body: { deviceId: 'device', summary: 'survey', ...body } }, res);
    return { res, calls, browsed };
}

test('studio agent receives browser data and lists the sources', async () => {
    const h = await studio({ summary: 'compare with https://example.com/p.' });
    assert.equal(h.res.code, 200, JSON.stringify(h.res.body));
    assert.deepEqual([...h.browsed[0].body.webUrls], ['https://example.com/p']);
    assert.equal(h.browsed[0].workshop, 'studio');
    assert.equal(h.browsed[0].prompt, undefined);
    assert.match(h.calls[0][2][0].content, /PAGE-DATA/);
    assert.match(h.res.body.text, /https:\/\/example\.com\/p/);
});
test('studio agent: no link, no browsing; links with coordinates are dropped', async () => {
    for (const body of [{}, { webUrls: ['https://maps.example/?q=36.12345,8.54321', 'https://maps.example/%4036%2E1234'] }]) {
        const h = await studio(body);
        assert.equal(h.res.code, 200);
        assert.equal(h.browsed.length, 0);
        assert.doesNotMatch(h.calls[0][2][0].content, /PAGE-DATA/);
        assert.equal(h.res.body.sources, undefined);
    }
});
test('studio agent: ZV_BROWSER_AUTO_URLS=0 and non-subscribers do not browse', async () => {
    const body = { summary: 'https://example.com/p' };
    assert.equal((await studio(body, { env: { ZV_BROWSER_AUTO_URLS: '0' } })).browsed.length, 0);
    const h = await studio(body, { pro: false });
    assert.equal(h.res.code, 402);
    assert.equal(h.browsed.length, 0);
});
