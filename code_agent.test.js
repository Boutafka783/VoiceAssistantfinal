const test = require('node:test');
const assert = require('node:assert');
const { runAgent, safeNames } = require('./code_agent');

const call = (name, args) => ({ message: { role: 'assistant', tool_calls: [{ id: '1', function: { name, arguments: JSON.stringify(args) } }] } });
function fake(replies) {
    const files = {}, seen = [];
    return { files, seen, opts: (extra) => ({
        sbx: { files: { write: async (p, c) => { files[p] = c; }, read: async p => files[p] }, commands: { run: async () => ({ stdout: 'ok', stderr: '' }) } },
        task: 't', maxSteps: 5, log: () => {}, charge: async () => true,
        ask: async m => { seen.push(m.at(-1).content); return replies.shift(); }, ...extra }) };
}

test('edits files then reports', async () => {
    const f = fake([call('write_file', { path: 'a.js', content: 'x=1' }), call('replace', { path: 'a.js', old: '1', new: '2' }), { message: { content: 'done' } }]);
    assert.equal((await runAgent(f.opts())).report, 'done');
    assert.equal(f.files['/home/user/project/a.js'], 'x=2');
});
test('refuses paths outside the project', async () => {
    const f = fake([call('write_file', { path: '../x', content: '' }), { message: { content: 'ok' } }]);
    await runAgent(f.opts());
    assert.match(f.seen[1], /inside the project/);
});
test('stops when points run out', async () => {
    const f = fake([call('run', { command: 'ls' })]);
    assert.equal((await runAgent(f.opts({ charge: async () => false }))).stopped, 'points');
});
test('uploaded names stay inside the project and unique', () => {
    assert.deepEqual(safeNames(['../a.py', 'a.py', '..', 'ملف.kt']), ['a.py', '2_a.py', 'file', 'ملف.kt']);
});
test('keeps paid work when a later step fails', async () => {
    const f = fake([call('write_file', { path: 'a.js', content: 'x' })]);
    let n = 0;
    const r = await runAgent(f.opts({ ask: async () => { if (n++) throw new Error('model 500'); return f.opts().ask([{}]); } }));
    assert.equal(r.stopped, 'error');
    assert.ok(r.history.length > 2);
    assert.equal(f.files['/home/user/project/a.js'], 'x');
});
test('a failed charge after paid steps also keeps the work', async () => {
    const f = fake([call('run', { command: 'ls' }), call('run', { command: 'ls' })]);
    let n = 0;
    const r = await runAgent(f.opts({ charge: async () => { if (n++) throw new Error('INSUFFICIENT_CREDITS'); return true; } }));
    assert.equal(r.stopped, 'points');
    assert.ok(r.history);
});
test('a failure before anything was paid stays an error', async () => {
    const f = fake([]);
    await assert.rejects(runAgent(f.opts({ ask: async () => { throw new Error('model 500'); } })), /model 500/);
});
test('the points cap stops after applying the paid step and can continue', async () => {
    const f = fake([call('write_file', { path: 'a.js', content: 'x' })]);
    const r = await runAgent(f.opts({ charge: async () => 'cap' }));
    assert.equal(r.stopped, 'cap');
    assert.equal(f.files['/home/user/project/a.js'], 'x');
    assert.equal(r.history.at(-1).role, 'tool');
});
test('sandbox time is added to the model cost', () => {
    const { addSandboxCost } = require('./code_agent');
    const r = addSandboxCost({ cost: 0.01 }, 1800000, 0.17);
    assert.ok(Math.abs(r.usage.cost - 0.095) < 1e-12 && r.billed);
    assert.equal(addSandboxCost({}, 1000, 0.17).billed, false);
});
