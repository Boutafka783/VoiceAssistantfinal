'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const vm = require('vm');

// The live relay lives inside index.js: evaluate only its prompt/setup part.
const src = fs.readFileSync(__dirname + '/index.js', 'utf8');
const part = src.slice(src.indexOf('const BASE_PROMPT'), src.indexOf('module.exports = { attachLiveRelay, buildSetup }'));
const build = (o) => {
    const ctx = { process: { env: {} }, require };
    const code = part.slice(0, part.indexOf('function attachLiveRelay'));
    vm.runInNewContext(code + '\nthis.out = buildSetup(' + JSON.stringify({ model: 'm', voice: 'v', ...o }) + ');', ctx);
    return ctx.out.setup;
};
const text = (s) => s.systemInstruction.parts[0].text;

test('live voice knows the five workshops and that it cannot see inside them', () => {
    const p = text(build({ persona: 'x' }));
    for (const lab of ['circuit', 'mech', 'arch', 'flight', 'robot']) assert.match(p, new RegExp('- ' + lab + ' \\('));
    assert.match(p, /cannot see what is inside a workshop/);
    assert.ok(!p.includes('WORKSHOP TASKS'));
    assert.match(p.split('\n').pop(), /^FINAL RULE/);
});
test('with tools, workshop tasks name real tools; language rule stays last', () => {
    const s = build({ control: true, lang: 'ar' });
    const names = s.tools[0].functionDeclarations.map(f => f.name);
    for (const n of ['build_circuit', 'run_agent']) { assert.ok(names.includes(n)); assert.match(text(s), new RegExp('call ' + n)); }
    assert.match(text(s), /WORKSHOP TASKS/);
});
test('read_lab is offered only to an app that declares it can answer', () => {
    const old = build({ control: true });
    assert.ok(!old.tools[0].functionDeclarations.some(f => f.name === 'read_lab'));
    assert.match(text(old), /cannot see what is inside a workshop/);
    const now = build({ control: true, labs: true });
    assert.ok(now.tools[0].functionDeclarations.some(f => f.name === 'read_lab'));
    assert.match(text(now), /call read_lab first/);
    assert.ok(!text(now).includes('cannot see what is inside'));
    assert.ok(!build({ labs: true }).tools);
    assert.match(src, /labs: msg\.labs === true/);
});
test('voice circuit build starts the agent once: no second click on a panel', () => {
    const patch = fs.readFileSync(__dirname + '/voice_circuit_patch.py', 'utf8');
    assert.match(patch, /getElementById\('btnAgent'\)/);
    assert.ok(!patch.includes('zvCircuitAgentPanel'));
});
