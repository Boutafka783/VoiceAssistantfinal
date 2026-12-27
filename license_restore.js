// LICENSE_RESTORE_V1: bring a paid license back after reinstall (device id) or factory reset / new phone (Google account).
const MOVE_COOLDOWN_MS = 24 * 3600 * 1000;
const MAX_DEVICES = 3;

// LICENSE_DEVICES_V1: the primary deviceId plus the devices the account owner added.
const allows = (data, deviceId) => !data.deviceId || data.deviceId === deviceId
    || (Array.isArray(data.authorizedDeviceIds) && data.authorizedDeviceIds.includes(deviceId));
const devicesOf = data => [...new Set([data.deviceId, ...(data.authorizedDeviceIds || [])].filter(Boolean))];

module.exports = function registerLicenseRestore(app, d) {
    const limiter = new d.RateLimiter(20, 60_000, 'license-restore');
    const licenses = () => d.db().collection('licenses');
    const best = docs => docs.filter(x => d.isValidLicenseKey(x.id) && !x.data().owner)
        .sort((a, b) => (b.data().credits || 0) - (a.data().credits || 0))[0] || null;

    async function account(req) {
        const token = String(req.get('authorization') || '').replace(/^Bearer\s+/i, '');
        if (!token) return null;
        try { return (await d.verifyIdToken(token)).uid || null; } catch { return null; }
    }

    function route(path, handler) {
        app.post(path, async (req, res) => {
            res.set('Cache-Control', 'no-store');
            const deviceId = req.body && req.body.deviceId;
            if (!d.isValidDeviceId(deviceId)) return res.status(400).json({ error: 'Invalid request' });
            if (!limiter.check(req.ip).allowed) return res.status(429).json({ error: 'Too many requests' });
            if (!d.ready()) return res.status(503).json({ error: 'DB not ready' });
            try { await handler(req, res, deviceId); }
            catch (e) { console.warn('[license-restore]', e.message); res.status(500).json({ error: 'Failed' }); }
        });
    }

    // PAIR_CODE_V1: the phone creates a short one-time code, the browser enters it. No Google sign-in needed.
    const pairs = () => d.db().collection('pair_codes');
    route('/api/license/pair/create', async (req, res, deviceId) => {
        const key = req.body.licenseKey;
        if (!d.isValidLicenseKey(key) || deviceId.startsWith('zvweb_')) return res.status(400).json({ error: 'Invalid request' });
        const snap = await d.db().runTransaction(tx => tx.get(licenses().doc(key)));
        if (!snap.exists || !allows(snap.data(), deviceId)) return res.status(404).json({ error: 'NO_LICENSE' });
        const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
        const code = Array.from({ length: 8 }, () => chars[require('crypto').randomInt(chars.length)]).join('');
        await d.db().runTransaction(async tx => tx.set(pairs().doc(code), { key, expires: d.now() + 10 * 60_000 }));
        res.json({ code, minutes: 10 });
    });
    route('/api/license/pair/claim', async (req, res, deviceId) => {
        const code = String(req.body.code || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
        if (code.length !== 8 || !deviceId.startsWith('zvweb_')) return res.status(400).json({ error: 'Invalid request' });
        const out = await d.db().runTransaction(async tx => {
            const pair = await tx.get(pairs().doc(code));
            if (!pair.exists || pair.data().expires < d.now()) return { status: 404, body: { error: 'BAD_CODE' } };
            const ref = licenses().doc(pair.data().key);
            const snap = await tx.get(ref);
            if (!snap.exists) return { status: 404, body: { error: 'NO_LICENSE' } };
            let list = devicesOf(snap.data());
            if (!list.includes(deviceId)) {
                if (list.length >= MAX_DEVICES) {   // make room by dropping the oldest browser, never a phone
                    const old = list.find(id => id.startsWith('zvweb_') && id !== snap.data().deviceId);
                    if (!old) return { status: 409, body: { error: 'DEVICE_LIMIT' } };
                    list = list.filter(id => id !== old);
                }
                tx.update(ref, { authorizedDeviceIds: [...list, deviceId] });
            }
            tx.delete(pairs().doc(code));
            return { status: 200, body: { licenseKey: ref.id, credits: snap.data().credits || 0 } };
        });
        res.status(out.status).json(out.body);
    });

    // Same phone, app reinstalled.
    route('/api/license/restore', async (req, res, deviceId) => {
        const snap = await licenses().where('deviceId', '==', deviceId).limit(20).get();
        const extra = await licenses().where('authorizedDeviceIds', 'array-contains', deviceId).limit(20).get();
        const lic = best([...snap.docs, ...extra.docs]);
        if (!lic) return res.status(404).json({ error: 'NO_LICENSE' });
        res.json({ licenseKey: lic.id, credits: lic.data().credits || 0 });
    });

    // Attach the license this device holds to the signed-in account.
    route('/api/license/link', async (req, res, deviceId) => {
        const uid = await account(req);
        if (!uid) return res.status(401).json({ error: 'SIGN_IN_REQUIRED' });
        const key = req.body.licenseKey;
        if (!d.isValidLicenseKey(key)) return res.status(400).json({ error: 'Invalid request' });
        const status = await d.db().runTransaction(async tx => {
            const ref = licenses().doc(key);
            const snap = await tx.get(ref);
            if (!snap.exists || snap.data().deviceId !== deviceId) return 404;
            if (snap.data().uid && snap.data().uid !== uid) return 409;
            tx.update(ref, { uid });
            return 200;
        });
        res.status(status).json(status === 200 ? { status: 'linked' } : { error: status === 409 ? 'LINKED_TO_OTHER_ACCOUNT' : 'NO_LICENSE' });
    });

    // New phone or factory reset: move the account's license to this device.
    route('/api/license/account-restore', async (req, res, deviceId) => {
        const uid = await account(req);
        if (!uid) return res.status(401).json({ error: 'SIGN_IN_REQUIRED' });
        const out = await d.db().runTransaction(async tx => {
            const lic = best((await tx.get(licenses().where('uid', '==', uid).limit(20))).docs);
            if (!lic) return { status: 404, body: { error: 'NO_LICENSE' } };
            const x = lic.data();
            if (!allows(x, deviceId)) {
                if (x.movedAt && d.now() - x.movedAt < MOVE_COOLDOWN_MS) return { status: 429, body: { error: 'MOVED_RECENTLY' } };
                const others = devicesOf(x).filter(id => id !== x.deviceId);
                tx.update(licenses().doc(lic.id), { deviceId, authorizedDeviceIds: [deviceId, ...others], movedAt: d.now() });
            }
            return { status: 200, body: { licenseKey: lic.id, credits: x.credits || 0 } };
        });
        res.status(out.status).json(out.body);
    });

    // List, add and remove devices. Only the account the license is linked to may do this.
    function deviceRoute(action, change) {
        route(`/api/license/devices/${action}`, async (req, res, deviceId) => {
            const uid = await account(req);
            if (!uid) return res.status(401).json({ error: 'SIGN_IN_REQUIRED' });
            const key = req.body.licenseKey;
            if (!d.isValidLicenseKey(key)) return res.status(400).json({ error: 'Invalid request' });
            const out = await d.db().runTransaction(async tx => {
                const ref = licenses().doc(key);
                const snap = await tx.get(ref);
                if (!snap.exists || snap.data().uid !== uid) return { status: 404, body: { error: 'NO_LICENSE' } };
                return change(tx, ref, snap.data(), deviceId, req.body);
            });
            res.status(out.status).json(out.body);
        });
    }

    deviceRoute('list', (tx, ref, x, deviceId) => ({ status: 200, body: {
        maxDevices: MAX_DEVICES,
        devices: devicesOf(x).map(id => ({ deviceId: id, current: id === deviceId })),
    } }));

    deviceRoute('add', (tx, ref, x, deviceId) => {
        const list = devicesOf(x);
        if (list.includes(deviceId)) return { status: 200, body: { status: 'already_linked' } };
        if (list.length >= MAX_DEVICES) return { status: 409, body: { error: 'DEVICE_LIMIT' } };
        tx.update(ref, { authorizedDeviceIds: [...list, deviceId] });
        return { status: 200, body: { status: 'added' } };
    });

    deviceRoute('remove', (tx, ref, x, deviceId, body) => {
        const target = body.removeDeviceId;
        if (!d.isValidDeviceId(target)) return { status: 400, body: { error: 'Invalid request' } };
        if (target === x.deviceId) return { status: 409, body: { error: 'CANNOT_REMOVE_PRIMARY' } };
        // Only a device that is already on the license may remove another one.
        if (!devicesOf(x).includes(deviceId)) return { status: 403, body: { error: 'DEVICE_NOT_AUTHORIZED' } };
        tx.update(ref, { authorizedDeviceIds: devicesOf(x).filter(id => id !== target) });
        return { status: 200, body: { status: 'removed' } };
    });
};
module.exports.allows = allows;
