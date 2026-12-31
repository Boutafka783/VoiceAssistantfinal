'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { createPublicKey, verify, generateKeyPairSync } = require('crypto');
const { buildUpdate } = require('./zv_update_sign');

const html = fs.readFileSync(path.join(__dirname, 'zv_signer.html'), 'utf8');
const core = html.split('<script id="core">')[1].split('</script>')[0];
const { makeKey, signUpdate } = new Function(`${core}; return { makeKey, signUpdate };`)();
const PASS = 'correct horse battery';

test('phone signer matches the Node format and verifies as DER', async () => {
  const k = await makeKey(PASS);
  const pub = createPublicKey({ key: Buffer.from(k.publicKey, 'base64'), format: 'der', type: 'spki' });
  const other = generateKeyPairSync('ec', { namedCurve: 'P-256' }).privateKey;
  for (let v = 1; v <= 8; v++) { // several signatures: DER integers vary in length
    const u = await signUpdate(k.file, PASS, v, { 'lab.html': new TextEncoder().encode('page'), 'a.js': new TextEncoder().encode('x') });
    assert.deepStrictEqual(Buffer.from(u.manifest), buildUpdate(v, { 'lab.html': 'page', 'a.js': 'x' }, other).manifest);
    assert.ok(verify('sha256', u.manifest, pub, u.signature));
  }
  await assert.rejects(signUpdate(k.file, 'wrong password 123', 1, { 'lab.html': new Uint8Array(1) }));
  await assert.rejects(makeKey('short'));
});
