'use strict';
// Builds and signs an update manifest. The private key must never be committed (public repo).
const { createHash, sign } = require('crypto');

function buildUpdate(version, files, privateKey) {
  if (!Number.isInteger(version) || version < 1 || version > 999_999_999) throw new Error('BAD_VERSION');
  const names = Object.keys(files).sort();
  if (!names.length || names.length > 40) throw new Error('BAD_FILES');
  const lines = names.map((n) => {
    if (!/^[A-Za-z0-9_-]{1,60}\.(html|js|css)$/.test(n) || Buffer.byteLength(files[n]) > 8_000_000) throw new Error('BAD_FILES');
    return `file ${n} ${createHash('sha256').update(files[n]).digest('hex')}`;
  });
  const manifest = Buffer.from(['zevorix-update 1', `version ${version}`, ...lines].join('\n') + '\n');
  return { manifest, signature: sign('sha256', manifest, privateKey) };
}

module.exports = { buildUpdate };
