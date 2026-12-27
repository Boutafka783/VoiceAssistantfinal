const test = require('node:test');
const assert = require('node:assert/strict');
const register = require('./license_restore');

function setup(store) {
    let clock = 1e12;
    const snap = id => ({ id, exists: !!store[id], data: () => store[id] });
    const query = (f, v) => ({ limit: () => ({ get: async () => ({ docs: Object.keys(store).filter(k => store[k][f] === v || (Array.isArray(store[k][f]) && store[k][f].includes(v))).map(snap) }) }) });
    const db = {
        collection: () => ({ where: (f, _, v) => query(f, v), doc: id => ({ id }) }),
        runTransaction: fn => fn({ get: async r => r.get ? r.get() : snap(r.id), update: (r, p) => Object.assign(store[r.id], p) }),
    };
    const routes = {};
    register({ post: (p, h) => { routes[p] = h; } }, {
        db: () => db, ready: () => true, now: () => clock,
        RateLimiter: class { check() { return { allowed: true }; } },
        isValidDeviceId: x => typeof x === 'string' && x.length >= 6,
        isValidLicenseKey: x => typeof x === 'string' && x.startsWith('KEY'),
        verifyIdToken: async t => { if (!t.startsWith('ok-')) throw new Error('bad'); return { uid: t.slice(3) }; },
    });
    const call = async (path, body, token) => {
        const out = { code: 200 };
        const res = { set() {}, status(c) { out.code = c; return res; }, json(b) { out.body = b; } };
        await routes[path]({ body, ip: '1', get: () => token ? 'Bearer ' + token : '' }, res);
        return out;
    };
    return { call, store, later: ms => { clock += ms; } };
}

test('reinstall returns the richest license of the device only', async () => {
    const { call } = setup({ KEY1: { deviceId: 'phone1', credits: 5 }, KEY2: { deviceId: 'phone1', credits: 90 } });
    assert.equal((await call('/api/license/restore', { deviceId: 'phone1' })).body.licenseKey, 'KEY2');
    assert.equal((await call('/api/license/restore', { deviceId: 'phone9' })).code, 404);
});

test('link needs sign-in and the bound device, and cannot be taken over', async () => {
    const { call } = setup({ KEY1: { deviceId: 'phone1', credits: 5 } });
    const body = { deviceId: 'phone1', licenseKey: 'KEY1' };
    assert.equal((await call('/api/license/link', body)).code, 401);
    assert.equal((await call('/api/license/link', { ...body, deviceId: 'phone9' }, 'ok-a')).code, 404);
    assert.equal((await call('/api/license/link', body, 'ok-a')).code, 200);
    assert.equal((await call('/api/license/link', body, 'ok-b')).code, 409);
});

test('account restore moves the license, with a 24h cooldown', async () => {
    const t = setup({ KEY1: { deviceId: 'phone1', credits: 5, uid: 'a' } });
    assert.equal((await t.call('/api/license/account-restore', { deviceId: 'phone2' }, 'ok-b')).code, 404);
    assert.equal((await t.call('/api/license/account-restore', { deviceId: 'phone2' }, 'ok-a')).code, 200);
    assert.equal(t.store.KEY1.deviceId, 'phone2');
    assert.equal((await t.call('/api/license/account-restore', { deviceId: 'phone3' }, 'ok-a')).code, 429);
    t.later(25 * 3600 * 1000);
    assert.equal((await t.call('/api/license/account-restore', { deviceId: 'phone3' }, 'ok-a')).code, 200);
});

test('owner license is never restored without the admin token', async () => {
    const { call } = setup({ KEY1: { deviceId: 'phone1', credits: 100000, owner: true, uid: 'a' } });
    assert.equal((await call('/api/license/restore', { deviceId: 'phone1' })).code, 404);
    assert.equal((await call('/api/license/account-restore', { deviceId: 'phone1' }, 'ok-a')).code, 404);
});

test('the owner adds up to three devices and the phone keeps working', async () => {
    const t = setup({ KEY1: { deviceId: 'phone1', credits: 5, uid: 'a' } });
    const add = (deviceId, token = 'ok-a') => t.call('/api/license/devices/add', { deviceId, licenseKey: 'KEY1' }, token);
    assert.equal((await add('web001', '')).code, 401);
    assert.equal((await add('web001', 'ok-b')).code, 404);
    assert.equal((await add('web001')).code, 200);
    assert.equal((await add('web002')).code, 200);
    assert.equal((await add('web003')).code, 409);
    assert.equal(t.store.KEY1.deviceId, 'phone1');
    assert.ok(register.allows(t.store.KEY1, 'phone1') && register.allows(t.store.KEY1, 'web001'));
    const remove = (deviceId, removeDeviceId) => t.call('/api/license/devices/remove', { deviceId, licenseKey: 'KEY1', removeDeviceId }, 'ok-a');
    assert.equal((await remove('web001', 'phone1')).code, 409);
    assert.equal((await remove('stranger', 'web001')).code, 403);
    assert.equal((await remove('phone1', 'web001')).code, 200);
    assert.ok(!register.allows(t.store.KEY1, 'web001'));
});
