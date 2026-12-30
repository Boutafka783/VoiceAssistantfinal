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
