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
    String apk = "<link rel=\\"stylesheet\\" href=\\"s.css\\"><script src=\\"gears/a.js\\"></script><script src=\\"b.js\\"></script>";
    System.out.println(ZvUpdateClient.refresh(store, "lab"));
    System.out.println(ZvUpdateClient.refresh(store, "lab"));
    System.out.println(ZvUpdateClient.page(new File(a[0]).getParentFile(), "store", "lab.html", apk, a[2]));
    System.out.println(ZvUpdateClient.page(new File(a[0]).getParentFile(), "other", "lab.html", apk, a[2]));
  }
}
`;

test('java downloads, installs once and serves the signed page', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'zvc-'));
  const { privateKey, publicKey } = generateKeyPairSync('ec', { namedCurve: 'P-256' });
  const body = { 'a.js': 'A=1', 's.css': 'b{}' }; // no page: the APK page is kept
  const u = buildUpdate(1, body, privateKey);
  const files = { '/zv_lab.txt': u.manifest, '/zv_lab.sig': u.signature, '/a.js': body['a.js'], '/s.css': body['s.css'] };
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
  const data = (type, text) => `data:${type};charset=utf-8;base64,${Buffer.from(text).toString('base64')}`;
  assert.deepStrictEqual(out.trim().split('\n'), ['true', 'false',
    `<link rel="stylesheet" href="${data('text/css', 'b{}')}"><script src="${data('text/javascript', 'A=1')}"></script><script src="b.js"></script><div style="position:fixed;left:2px;bottom:2px;z-index:2147483647;pointer-events:none;font:10px sans-serif;color:#4ade80;background:rgba(0,0,0,.6);padding:1px 5px;border-radius:6px" dir="ltr">v1 &#10003;</div>`,
    'null']);
  fs.rmSync(dir, { recursive: true, force: true });
});
