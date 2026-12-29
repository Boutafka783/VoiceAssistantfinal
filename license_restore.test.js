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

// In-memory Firestore with several collections, for the account routes.
function setupFull(cols) {
    let clock = 1e12;
    const deleted = [];
    const col = c => (cols[c] = cols[c] || {});
    const snap = (c, id) => ({ id, exists: !!col(c)[id], data: () => col(c)[id] });
    const db = {
        collection: c => ({
            doc: id => ({ c, id }),
            where: (f, _, v) => ({ limit: () => ({ query: () => Object.keys(col(c)).filter(k => col(c)[k][f] === v).map(k => snap(c, k)) }) }),
        }),
        runTransaction: fn => {
            let wrote = false;   // real Firestore rejects a read after a write
            return fn({
                get: async r => { assert.ok(!wrote, 'read after write'); return r.query ? { docs: r.query() } : snap(r.c, r.id); },
                set: (r, v, o) => { wrote = true; col(r.c)[r.id] = o && o.merge ? { ...col(r.c)[r.id], ...v } : v; },
                update: (r, v) => { wrote = true; assert.ok(col(r.c)[r.id], 'update of missing doc'); Object.assign(col(r.c)[r.id], v); },
                delete: r => { wrote = true; delete col(r.c)[r.id]; },
            });
        },
    };
    const routes = {};
    register({ post: (p, h) => { routes[p] = h; } }, {
        db: () => db, ready: () => true, now: () => clock,
        RateLimiter: class { check() { return { allowed: true }; } },
        isValidDeviceId: x => typeof x === 'string' && x.length >= 6,
        isValidLicenseKey: x => typeof x === 'string' && x.startsWith('KEY'),
        verifyIdToken: async t => ({ uid: t }),
        deleteUser: async uid => { deleted.push(uid); },
        isGradiometerPackage: p => p === 'pkg',
        verifyGradiometerToken: async t => {
            if (t === 'bad') throw new Error('bad');
            return { uid: t, firebase: { sign_in_provider: t.startsWith('anon') ? 'anonymous' : 'google.com' } };
        },
    });
    const call = async (path, body, token) => {
        const out = { code: 200 };
        const res = { set() {}, status(c) { out.code = c; return res; }, json(b) { out.body = b; } };
        await routes[path]({ body, ip: '1', get: () => token ? 'Bearer ' + token : '' }, res);
        return out;
    };
    const maps = (deviceId, token, extra = {}) => call('/api/maps/account', { deviceId, pkg: 'pkg', ...extra }, token);
    return { call, maps, cols, deleted, now: () => clock, later: ms => { clock += ms; } };
}

test('a browser signing in is added without removing the phone', async () => {
    const t = setupFull({ licenses: { KEY1: { deviceId: 'phone1', credits: 5, uid: 'a' } } });
    assert.equal((await t.call('/api/license/account-restore', { deviceId: 'zvweb_1' }, 'a')).code, 200);
    assert.equal(t.cols.licenses.KEY1.deviceId, 'phone1');
    assert.ok(register.allows(t.cols.licenses.KEY1, 'zvweb_1') && register.allows(t.cols.licenses.KEY1, 'phone1'));
});

test('deleting the Zevorix account keeps the license on the phone only', async () => {
    const t = setupFull({ licenses: { KEY1: { deviceId: 'phone1', uid: 'a', authorizedDeviceIds: ['phone1', 'zvweb_1'] } } });
    assert.equal((await t.call('/api/license/account-delete', { deviceId: 'phone1' })).code, 401);
    assert.equal((await t.call('/api/license/account-delete', { deviceId: 'phone1' }, 'a')).code, 200);
    assert.equal(t.cols.licenses.KEY1.uid, null);
    assert.deepEqual(t.cols.licenses.KEY1.authorizedDeviceIds, ['phone1']);
    assert.deepEqual(t.deleted, ['a']);
});

test('maps account needs a Google sign-in and an active pass', async () => {
    const t = setupFull({ map_subscriptions: { phone1: { expiresAt: 2e12 } } });
    assert.equal((await t.maps('phone1', '')).code, 401);
    assert.equal((await t.maps('phone1', 'bad')).code, 401);
    assert.equal((await t.maps('phone1', 'anon1')).code, 401);
    assert.equal((await t.maps('phone9', 'a')).code, 404);
    assert.equal((await t.maps('phone1', 'a')).body.active, true);
    assert.equal((await t.maps('phone1', 'b')).code, 409);
});

test('maps pass and its browsers move to a new phone, with a cooldown', async () => {
    const t = setupFull({ map_subscriptions: { phone1: { expiresAt: 2e12 } }, map_links: { grweb_1: { phoneId: 'phone1' } } });
    await t.maps('phone1', 'a');
    assert.equal((await t.maps('phone2', 'a')).body.expiresAt, 2e12);
    assert.equal(t.cols.map_subscriptions.phone1, undefined);
    assert.equal(t.cols.map_links.grweb_1.phoneId, 'phone2');
    assert.equal((await t.maps('phone3', 'a')).code, 429);
    t.later(25 * 3600 * 1000);
    assert.equal((await t.maps('phone3', 'a')).code, 200);
});

test('unlink removes the account and its browsers but not the paid pass', async () => {
    const t = setupFull({ map_subscriptions: { phone1: { expiresAt: 2e12 } }, map_links: { grweb_1: { phoneId: 'phone1' } } });
    await t.maps('phone1', 'a');
    assert.equal((await t.maps('phone1', 'a', { action: 'unlink' })).code, 200);
    assert.deepEqual(t.cols.map_accounts, {});
    assert.deepEqual(t.cols.map_links, {});
    assert.ok(t.cols.map_subscriptions.phone1);
});
