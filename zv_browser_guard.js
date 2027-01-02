'use strict';
// Zevorix Agent Browser - SSRF guard and bounded HTTP fetch. No dependencies.
// Every connection goes to an address that was validated inside the socket's own DNS lookup (no rebinding window).
const http = require('http');
const https = require('https');
const net = require('net');
const zlib = require('zlib');
const dns = require('dns');

const blocked4 = new net.BlockList();
for (const [a, p] of [['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8], ['169.254.0.0', 16],
    ['172.16.0.0', 12], ['192.0.0.0', 24], ['192.0.2.0', 24], ['192.88.99.0', 24], ['192.168.0.0', 16], ['198.18.0.0', 15],
    ['198.51.100.0', 24], ['203.0.113.0', 24], ['224.0.0.0', 4], ['240.0.0.0', 4]]) blocked4.addSubnet(a, p, 'ipv4');
blocked4.addAddress('168.63.129.16', 'ipv4');   // Azure platform endpoint
// IPv6: only global unicast is allowed, minus tunnelling and documentation ranges.
const global6 = new net.BlockList();
global6.addSubnet('2000::', 3, 'ipv6');
const blocked6 = new net.BlockList();
for (const [a, p] of [['2001::', 32], ['2001:db8::', 32], ['2002::', 16], ['3fff::', 20]]) blocked6.addSubnet(a, p, 'ipv6');

function isPublicAddress(ip) {
    if (net.isIPv4(ip)) return !blocked4.check(ip, 'ipv4');
    if (net.isIPv6(ip)) return !ip.includes('%') && global6.check(ip, 'ipv6') && !blocked6.check(ip, 'ipv6');
    return false;
}

class BrowseError extends Error {
    constructor(code, detail) { super(detail ? code + ': ' + detail : code); this.code = code; }
}

function createFetcher(opts = {}) {
    // lookup / allowAddress / ports exist for tests only; nothing in the environment can change them.
    const lookup = opts.lookup || dns.lookup;
    const allow = opts.allowAddress || isPublicAddress;
    const ports = new Set(opts.ports || [80, 443]);
    const blockedHosts = new Set((opts.blockedHosts || []).map(h => String(h).toLowerCase()).filter(Boolean));

    function checkUrl(input, base) {
        let u;
        try { u = new URL(input, base); } catch (_) { throw new BrowseError('BAD_URL'); }
        if (u.href.length > 2048) throw new BrowseError('BAD_URL', 'too long');
        if (u.protocol !== 'http:' && u.protocol !== 'https:') throw new BrowseError('BLOCKED_URL', 'protocol');
        if (u.username || u.password) throw new BrowseError('BLOCKED_URL', 'credentials');
        const port = Number(u.port || (u.protocol === 'https:' ? 443 : 80));
        if (!ports.has(port)) throw new BrowseError('BLOCKED_URL', 'port');
        const host = u.hostname.toLowerCase().replace(/^\[|\]$/g, '').replace(/\.+$/, '');
        if (!host || /(^|\.)(localhost|local|internal|lan|home\.arpa|onion)$/.test(host) || blockedHosts.has(host)) throw new BrowseError('BLOCKED_URL', 'host');
        if (net.isIP(host)) { if (!allow(host)) throw new BrowseError('BLOCKED_URL', 'address'); }
        else if (!host.includes('.')) throw new BrowseError('BLOCKED_URL', 'single-label host');
        u.hash = '';
        return u;
    }

    const safeLookup = (host, options, cb) => lookup(host, { all: true }, (err, list) => {
        if (err) return cb(new BrowseError('DNS_FAILED', err.code));
        if (!list.length || !list.every(a => allow(a.address))) return cb(new BrowseError('BLOCKED_URL', 'resolves to a private address'));
        if (options && options.all) return cb(null, list);
        cb(null, list[0].address, list[0].family);
    });

    function once(u, { headers, signal, maxBytes }) {
        return new Promise((resolve, reject) => {
            const lib = u.protocol === 'https:' ? https : http;
            let done = false;
            const fail = (e) => { if (done) return; done = true; req.destroy(); reject(signal.aborted ? new BrowseError('TIMEOUT') : (e instanceof BrowseError ? e : new BrowseError('FETCH_FAILED', e.code || e.message))); };
            const req = lib.request(u, { method: 'GET', headers, signal, lookup: safeLookup, agent: false }, (res) => {
                const status = res.statusCode;
                if (status >= 300 && status < 400 && res.headers.location) { done = true; res.destroy(); return resolve({ status, location: res.headers.location }); }
                let stream = res;
                const enc = String(res.headers['content-encoding'] || '').toLowerCase();
                if (enc === 'gzip' || enc === 'deflate') stream = res.pipe(zlib.createUnzip());
                else if (enc === 'br') stream = res.pipe(zlib.createBrotliDecompress());
                else if (enc && enc !== 'identity') return fail(new BrowseError('FETCH_FAILED', 'encoding'));
                const chunks = [];
                let size = 0;
                const finish = (truncated) => { if (done) return; done = true; resolve({ status, headers: res.headers, body: Buffer.concat(chunks), truncated }); req.destroy(); };
                stream.on('data', (c) => {
                    if (done) return;
                    const room = maxBytes - size;          // the cap applies AFTER decompression
                    chunks.push(c.length > room ? c.subarray(0, room) : c);
                    size += Math.min(c.length, room);
                    if (c.length >= room) finish(true);
                });
                stream.on('end', () => finish(false));
                stream.on('error', fail);
                res.on('error', fail);
                res.on('aborted', () => fail(new Error('aborted')));
            });
            req.on('error', fail);
            req.end();
        });
    }

    async function fetch(url, { timeoutMs = 12000, maxBytes = 2 * 1024 * 1024, maxRedirects = 5, headers = {}, signal } = {}) {
        const timeout = AbortSignal.timeout(timeoutMs);
        const both = signal ? AbortSignal.any([signal, timeout]) : timeout;
        let u = checkUrl(url);
        for (let hop = 0; hop <= maxRedirects; hop++) {
            const r = await once(u, {
                signal: both, maxBytes,
                headers: {
                    'User-Agent': 'Mozilla/5.0 (compatible; ZevorixAgentBrowser/1.0)',
                    'Accept': 'text/html,application/xhtml+xml,application/json,text/plain;q=0.9,*/*;q=0.5',
                    'Accept-Language': 'ar,en;q=0.8', ...headers, 'Accept-Encoding': 'gzip, deflate, br'
                }
            });
            if (r.location === undefined) return { ...r, url: u.href };
            u = checkUrl(r.location, u);
        }
        throw new BrowseError('TOO_MANY_REDIRECTS');
    }

    return { fetch, checkUrl };
}

module.exports = { createFetcher, isPublicAddress, BrowseError };
