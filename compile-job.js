'use strict';
// Runs inside GitHub Actions (see .github/workflows/compile.yml). Three separate steps so that user code is
// never compiled while the secret key is in the environment:
//   node compile-job.js decrypt   (has COMPILE_KEY) -> decrypts the sketch the server sent
//   node compile-job.js compile   (no secrets)      -> runs arduino-cli with a clean environment
//   node compile-job.js report    (has COMPILE_KEY) -> signs the result and POSTs it back to the server
// Nothing about the sketch or the compiler output is ever printed to the (public) job log.
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const crypto = require('crypto');
const { spawn } = require('child_process');

const E = process.env;
const BASE = path.join(E.RUNNER_TEMP || '/tmp', 'zjob');
const SKETCH_DIR = path.join(BASE, 'sketch');
const OUT_DIR = path.join(BASE, 'out');
const META = path.join(BASE, 'meta.json');
const RESULT = path.join(BASE, 'result.json');
const MAX_BIN = 8 * 1024 * 1024;
const COMPILE_TIMEOUT_MS = 9 * 60 * 1000;

function decrypt() {
    const key = Buffer.from(E.COMPILE_KEY || '', 'hex');
    if (key.length !== 32) throw new Error('COMPILE_KEY must be 64 hex characters');
    const raw = Buffer.from(E.PAYLOAD || '', 'base64');
    if (raw.length < 29) throw new Error('payload too short');
    const d = crypto.createDecipheriv('aes-256-gcm', key, raw.subarray(0, 12));
    d.setAuthTag(raw.subarray(12, 28));
    const gz = Buffer.concat([d.update(raw.subarray(28)), d.final()]);
    const p = JSON.parse(zlib.gunzipSync(gz, { maxOutputLength: 400000 }).toString('utf8'));
    const artifact = String(p.artifact || '');
    const ext = String(p.ext || '');
    if (!/^[A-Za-z0-9_.-]+$/.test(artifact) || !/^\.[a-z0-9]+$/.test(ext)) throw new Error('bad meta');
    fs.mkdirSync(SKETCH_DIR, { recursive: true });
    fs.writeFileSync(path.join(SKETCH_DIR, 'sketch.ino'), String(p.code || ''), 'utf8');
    fs.writeFileSync(META, JSON.stringify({ artifact, ext, loose: !!p.loose }));
    console.log('payload decrypted');
}

function findArtifact(meta) {
    const exact = path.join(OUT_DIR, meta.artifact);
    if (fs.existsSync(exact)) return exact;
    if (!meta.loose) return null;
    let names = [];
    try { names = fs.readdirSync(OUT_DIR); } catch (_) {}
    const skip = /bootloader|partitions|boot_app0|\.elf$|\.map$/i;
    const hit = names.find((n) => n.toLowerCase().endsWith(meta.ext) && !skip.test(n));
    return hit ? path.join(OUT_DIR, hit) : null;
}

function compile() {
    return new Promise((resolve) => {
        const meta = JSON.parse(fs.readFileSync(META, 'utf8'));
        const args = ['compile', '--no-color', '--fqbn', E.FQBN, '--warnings', 'none',
            '--build-path', path.join(BASE, 'build'), '--output-dir', OUT_DIR, SKETCH_DIR];
        // clean environment: nothing from the runner leaks into the compiler
        const env = { PATH: E.PATH, HOME: E.HOME, LANG: 'C.UTF-8' };
        let out = '', timedOut = false, done = false;
        let child;
        try { child = spawn('arduino-cli', args, { cwd: BASE, env, stdio: ['ignore', 'pipe', 'pipe'], detached: true }); }
        catch (e) { return finish(-1, String(e && e.message || e)); }
        const add = (d) => { if (out.length < 200000) out += d.toString('utf8'); };
        child.stdout.on('data', add);
        child.stderr.on('data', add);
        const timer = setTimeout(() => {
            timedOut = true;
            try { process.kill(-child.pid, 'SIGKILL'); } catch (_) { try { child.kill('SIGKILL'); } catch (_) {} }
        }, COMPILE_TIMEOUT_MS);
        child.on('error', (e) => { out += '\n' + (e && e.message || e); finish(-1); });
        child.on('close', (code) => finish(code === null ? -1 : code));

        function finish(code, extra) {
            if (done) return; done = true; clearTimeout(timer);
            if (extra) out += extra;
            const result = { exitCode: code, timedOut, log: out.split(BASE).join('<work>'), bin: null };
            if (code === 0 && !timedOut) {
                const p = findArtifact(meta);
                if (p) {
                    const buf = fs.readFileSync(p);
                    if (buf.length > 0 && buf.length <= MAX_BIN) result.bin = buf.toString('base64');
                }
            }
            fs.writeFileSync(RESULT, JSON.stringify(result));
            console.log('compile finished (exit ' + code + ')');
            resolve();
        }
    });
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function report() {
    const key = Buffer.from(E.COMPILE_KEY || '', 'hex');
    if (key.length !== 32) throw new Error('COMPILE_KEY must be 64 hex characters');
    let r;
    try { r = JSON.parse(fs.readFileSync(RESULT, 'utf8')); }
    catch (_) { r = { exitCode: -1, timedOut: false, log: 'The remote job failed before the compiler ran.', bin: null }; }
    const body = Buffer.from(JSON.stringify({
        jobId: E.JOB_ID, exitCode: r.exitCode, timedOut: !!r.timedOut, log: r.log, bin: r.bin
    }), 'utf8');
    const sig = crypto.createHmac('sha256', key).update(body).digest('hex');
    for (let attempt = 1; attempt <= 5; attempt++) {
        try {
            const resp = await fetch(E.CALLBACK_URL, {
                method: 'POST',
                headers: { 'Content-Type': 'application/octet-stream', 'X-Signature': sig },
                body,
                signal: AbortSignal.timeout(60000)
            });
            if (resp.ok) { console.log('result delivered'); return; }
            console.log('callback answered ' + resp.status);
            if (resp.status === 401 || resp.status === 404) return; // wrong key, or the server already gave up
        } catch (e) { console.log('callback error: ' + (e.code || e.name)); }
        await sleep(attempt * 10000); // the server may be waking up
    }
    process.exit(1);
}

const mode = process.argv[2];
(async () => {
    if (mode === 'decrypt') decrypt();
    else if (mode === 'compile') await compile();
    else if (mode === 'report') await report();
    else throw new Error('usage: compile-job.js decrypt|compile|report');
})().catch((e) => { console.error('error: ' + (e && e.message || e)); process.exit(1); });
