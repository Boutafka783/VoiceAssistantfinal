'use strict';
// LIVE checks (real internet, real server). Not part of the unit tests. Writes live-report.json.
//   SERVER_URL          deployed server, e.g. https://name.onrender.com   (optional)
//   ZV_BROWSER_TOKEN    enables the shared-store check                    (optional)
//   SITES               comma separated URLs                              (optional)
const fs = require('fs');
const { createBrowser } = require('./zv_browser');

const SITES = (process.env.SITES || 'https://example.com,https://ar.wikipedia.org/wiki/ESP32,https://docs.espressif.com/projects/esp-idf/en/stable/esp32/get-started/index.html,https://www.arduino.cc/en/hardware,https://quotes.toscrape.com/js/,https://books.toscrape.com/').split(',').map(s => s.trim()).filter(Boolean);
const server = (process.env.SERVER_URL || '').trim().replace(/\/+$/, '');
const token = (process.env.ZV_BROWSER_TOKEN || '').trim();
const device = 'zvlivetest' + Date.now().toString(36);
const report = { at: new Date().toISOString(), sites: [], server: [] };
const log = (...a) => console.log(...a);

async function sites() {
    const b = createBrowser({ js: true, noSandbox: true });
    log('Chromium engine available:', b.jsAvailable);
    for (const url of SITES) {
        const row = { url };
        for (const mode of ['static', 'auto', 'js']) {
            if (mode === 'js' && !b.jsAvailable) continue;
            const t = Date.now();
            try {
                const p = await b.open(url, { mode });
                row[mode] = { ok: p.text.length >= 100, ms: Date.now() - t, engine: p.engine, warning: p.warning, chars: p.text.length,
                    tables: p.tables.length, prices: p.prices.length, specs: p.specs.length, links: p.links.length };
            } catch (e) { row[mode] = { ok: false, ms: Date.now() - t, error: e.code || e.message }; }
            log('SITE', mode.padEnd(6), url, JSON.stringify(row[mode]));
        }
        report.sites.push(row);
    }
    await b.close();
}

async function post(path, body, headers = {}) {
    const r = await fetch(server + path, { method: 'POST', body: JSON.stringify(body), signal: AbortSignal.timeout(150_000),
        headers: { 'Content-Type': 'application/json', ...headers } });
    return { status: r.status, body: await r.json().catch(() => ({})) };
}
async function check(name, fn) {
    const t = Date.now();
    let row;
    try { row = { name, ...(await fn()), ms: Date.now() - t }; } catch (e) { row = { name, ok: false, error: String(e.message), ms: Date.now() - t }; }
    report.server.push(row);
    log('SERVER', JSON.stringify(row));
}

async function agents() {
    const base = { deviceId: device, licenseKey: 'FREE_MODE', lang: 'ar', provider: 'gemini' };
    const page = 'https://books.toscrape.com/';
    await check('health', async () => { const r = await fetch(server + '/health'); return { ok: r.ok, status: r.status }; });
    // "sources" appears in a workshop reply only when the server really fetched the page.
    const lab = async (path, extra) => {
        const r = await post(path, { ...base, ...extra });
        return { ok: r.status === 200 && (r.body.sources || []).length > 0, status: r.status, error: r.body.error, sources: (r.body.sources || []).map(s => s.url) };
    };
    const prompt = 'What is the price of the first book on this page? ' + page;
    await check('circuit', () => lab('/api/ai/circuit', { mode: 'chat', prompt }));
    for (const l of ['aerospace', 'architecture', 'robot', 'mechanical', 'bridge', 'blueprint'])
        await check(l, () => lab('/api/ai/lab', { lab: l, mode: 'ask', prompt }));
    await check('general-agent', async () => {
        const r = await post('/api/agent/step', { ...base, messages: [{ role: 'user', content: 'Read this page with your internal browser and tell me the first book price: ' + page }] });
        return { ok: r.status === 200 && String(r.body.text || '').includes('books.toscrape.com'), status: r.status, type: r.body.type, tool: r.body.tool,
            error: r.body.error, reply: String(r.body.text || '').slice(0, 300) };
    });
    if (token) await check('shared-store', async () => {
        const r = await post('/api/browser/v1/results', { owner: device }, { Authorization: 'Bearer ' + token });
        return { ok: r.status === 200 && (r.body.results || []).length > 0, status: r.status, error: r.body.error,
            records: (r.body.results || []).map(x => ({ id: x.id, workshop: x.workshop, expireAt: x.expireAt })) };
    });
    log('Test deviceId (search it in the server log):', device);
}

(async () => {
    await sites();
    if (server) await agents(); else log('SERVER_URL not set: agent checks skipped');
    fs.writeFileSync('live-report.json', JSON.stringify(report, null, 2));
    const failed = report.server.filter(x => !x.ok).length + report.sites.filter(s => !(s.auto && s.auto.ok)).length;
    log('Failed checks:', failed);
    process.exit(failed ? 1 : 0);
})();
