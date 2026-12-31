'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const { generateKeyPairSync } = require('crypto');
const { execFile } = require('child_process');
const { buildUpdate } = require('./zv_update_sign');

// The real Java classes download from a local server. One source file, so no javac is needed.
const HARNESS = `
class Main {
  public static void main(String[] a) throws Exception {
    ZvUpdateClient.base = a[1];
    ZvUpdate store = new ZvUpdate(new File(a[0]), java.util.Base64.getDecoder().decode(a[2]));
    System.out.println(ZvUpdateClient.refresh(store, "lab.html"));
    System.out.println(ZvUpdateClient.refresh(store, "lab.html"));
    System.out.println(ZvUpdateClient.page(new File(a[0]), "lab.html", a[2]));
  }
}
`;

test('java downloads, installs once and serves the signed page', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'zvc-'));
  const { privateKey, publicKey } = generateKeyPairSync('ec', { namedCurve: 'P-256' });
  const u = buildUpdate(1, { 'lab.html': 'new page' }, privateKey);
  const files = { '/zv_manifest.txt': u.manifest, '/zv_manifest.sig': u.signature, '/lab.html': 'new page' };
  const server = http.createServer((q, r) => { r.statusCode = files[q.url] ? 200 : 404; r.end(files[q.url]); });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  const parts = ['ZvUpdate.java', 'ZvUpdateClient.java'].map((f) => fs.readFileSync(path.join(__dirname, f), 'utf8'));
  const imports = [...new Set(parts.join('\n').match(/^import .*$/gm))].join('\n');
  const [store, client] = parts.map((p) => p.replace(/^import .*$/gm, '').replace('public final class', 'final class'));
  const file = path.join(dir, 'Main.java');
  fs.writeFileSync(file, [imports, HARNESS, store, client].join('\n'));
  const key = publicKey.export({ type: 'spki', format: 'der' }).toString('base64');
  const out = await new Promise((ok, no) => execFile('java', [file, path.join(dir, 'store'), `http://127.0.0.1:${server.address().port}/`, key],
    (e, so) => (e ? no(e) : ok(so))));
  server.close();
  assert.deepStrictEqual(out.trim().split('\n'), ['true', 'false', 'new page']);
  fs.rmSync(dir, { recursive: true, force: true });
});
