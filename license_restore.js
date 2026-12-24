// LICENSE_RESTORE_V1: bring a paid license back after reinstall (device id) or factory reset / new phone (Google account).
const MOVE_COOLDOWN_MS = 24 * 3600 * 1000;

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

    // Same phone, app reinstalled.
    route('/api/license/restore', async (req, res, deviceId) => {
        const snap = await licenses().where('deviceId', '==', deviceId).limit(20).get();
        const lic = best(snap.docs);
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
            if (x.deviceId !== deviceId) {
                if (x.movedAt && d.now() - x.movedAt < MOVE_COOLDOWN_MS) return { status: 429, body: { error: 'MOVED_RECENTLY' } };
                tx.update(licenses().doc(lic.id), { deviceId, movedAt: d.now() });
            }
            return { status: 200, body: { licenseKey: lic.id, credits: x.credits || 0 } };
        });
        res.status(out.status).json(out.body);
    });
};
