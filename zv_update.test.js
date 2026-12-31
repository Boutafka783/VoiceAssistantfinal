'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { generateKeyPairSync } = require('crypto');
const { execFileSync } = require('child_process');
const { buildUpdate } = require('./zv_update_sign');

// Signed in Node, verified by the real Java class, in one source file (no javac needed).
const HARNESS = `
class Main {
  static String dir;
  static byte[] read(String n) throws Exception { return java.nio.file.Files.readAllBytes(new File(dir, n).toPath()); }
  static String tryInstall(ZvUpdate u, String set, String body) throws Exception {
    try { u.install(read(set + ".m"), read(set + ".s"), java.util.Map.of("lab.html", body.getBytes())); return "OK"; }
    catch (GeneralSecurityException e) { return e.getMessage(); }
  }
  public static void main(String[] a) throws Exception {
    dir = a[0];
    File store = new File(dir, "store");
    ZvUpdate u = new ZvUpdate(store, read("pub"));
    System.out.println(u.load("lab.html") == null);
    System.out.println(tryInstall(u, "evil", "two"));
    System.out.println(tryInstall(u, "v2", "tampered"));
    System.out.println(tryInstall(u, "v2", "two"));
    System.out.println(new String(u.load("lab.html")));
    System.out.println(tryInstall(u, "v1", "one"));
    java.nio.file.Files.write(new File(store, "v2/lab.html").toPath(), "changed".getBytes());
    System.out.println(u.load("lab.html") == null);
  }
}
`;

test('java installs only newer, correctly signed, untouched updates', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'zvu-'));
  const good = generateKeyPairSync('ec', { namedCurve: 'P-256' });
  const bad = generateKeyPairSync('ec', { namedCurve: 'P-256' });
  const put = (name, version, body, key) => {
    const u = buildUpdate(version, { 'lab.html': body }, key);
    fs.writeFileSync(path.join(dir, `${name}.m`), u.manifest);
    fs.writeFileSync(path.join(dir, `${name}.s`), u.signature);
  };
  put('v1', 1, 'one', good.privateKey);
  put('v2', 2, 'two', good.privateKey);
  put('evil', 3, 'two', bad.privateKey);
  fs.writeFileSync(path.join(dir, 'pub'), good.publicKey.export({ type: 'spki', format: 'der' }));
  const src = fs.readFileSync(path.join(__dirname, 'ZvUpdate.java'), 'utf8').replace('public final class', 'final class');
  const at = src.indexOf('/** Signed page updates');
  const file = path.join(dir, 'Main.java');
  fs.writeFileSync(file, src.slice(0, at) + HARNESS + src.slice(at));
  const out = execFileSync('java', [file, dir], { encoding: 'utf8' }).trim().split('\n');
  assert.deepStrictEqual(out, ['true', 'BAD_SIGNATURE', 'BAD_HASH', 'OK', 'two', 'OLD_VERSION', 'true']);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('signer refuses bad names and versions', () => {
  const { privateKey } = generateKeyPairSync('ec', { namedCurve: 'P-256' });
  assert.throws(() => buildUpdate(1, { '../x.html': 'a' }, privateKey), /BAD_FILES/);
  assert.throws(() => buildUpdate(0, { 'a.html': 'a' }, privateKey), /BAD_VERSION/);
});
