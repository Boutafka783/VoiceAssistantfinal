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
