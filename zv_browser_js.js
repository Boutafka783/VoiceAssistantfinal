'use strict';
// Zevorix Agent Browser - optional headless Chromium renderer (needs playwright-core or playwright).
// Chromium never opens its own connections: every request is answered by the guarded fetcher, and the
// context proxy points to a closed port so anything that escapes interception fails.
function loadPlaywright() {
    for (const name of ['playwright-core', 'playwright']) { try { return require(name); } catch (_) { /* next */ } }
    return null;
}

function createRenderer({ fetcher, executablePath, noSandbox = false, maxRequests = 60, maxTotalBytes = 8 * 1024 * 1024 }) {
    const pw = loadPlaywright();
    if (!pw) return null;
    let launching = null;
    const browser = () => {
        if (!launching) {
            launching = pw.chromium.launch({
                executablePath: executablePath || undefined, chromiumSandbox: !noSandbox,
                proxy: { server: 'http://127.0.0.1:9' },
                args: ['--force-webrtc-ip-handling-policy=disable_non_proxied_udp', '--disable-dev-shm-usage'],
                // the browser gets no server secrets
                env: { HOME: process.env.HOME || '/tmp', PATH: process.env.PATH || '' }
            }).then(b => { b.on('disconnected', () => { launching = null; }); return b; })
              .catch(e => { launching = null; throw e; });
        }
        return launching;
    };

    async function render(url, { timeoutMs = 15000 } = {}) {
        const context = await (await browser()).newContext({ serviceWorkers: 'block', acceptDownloads: false, locale: 'ar' });
        const abort = new AbortController();
        const killer = setTimeout(() => { abort.abort(); context.close().catch(() => {}); }, timeoutMs);
        let requests = 0, bytes = 0, blocked = 0;
        try {
            await context.routeWebSocket(/.*/, ws => { blocked++; ws.close(); });
            await context.route('**/*', async (route) => {
                const req = route.request();
                try {
                    if (req.method() !== 'GET' || ['image', 'media', 'font', 'stylesheet'].includes(req.resourceType())
                        || ++requests > maxRequests || bytes >= maxTotalBytes) return await route.abort();
                    const h = req.headers();
                    const headers = {};
                    for (const k of ['accept', 'origin', 'referer']) if (h[k]) headers[k] = h[k];
                    const r = await fetcher.fetch(req.url(), { headers, signal: abort.signal, maxBytes: Math.min(3 * 1024 * 1024, maxTotalBytes - bytes) });
                    bytes += r.body.length;
                    const out = {};
                    for (const k of ['content-type', 'access-control-allow-origin', 'content-security-policy']) if (r.headers[k]) out[k] = String(r.headers[k]);
                    await route.fulfill({ status: r.status, headers: out, body: r.body });
                } catch (_) { blocked++; await route.abort().catch(() => {}); }
            });
            const page = await context.newPage();
            page.on('dialog', d => d.dismiss().catch(() => {}));
            context.on('page', p => { if (p !== page) p.close().catch(() => {}); });
            await page.goto(url, { waitUntil: 'domcontentloaded', timeout: timeoutMs });
            await page.waitForLoadState('networkidle', { timeout: Math.min(5000, timeoutMs / 2) }).catch(() => {});
            const html = (await page.content()).slice(0, 2 * 1024 * 1024);
            return { html, url: page.url(), requests, blocked };
        } finally {
            clearTimeout(killer);
            await context.close().catch(() => {});
        }
    }
    const close = async () => { if (launching) await (await launching).close().catch(() => {}); };
    return { render, close };
}

module.exports = { createRenderer };
