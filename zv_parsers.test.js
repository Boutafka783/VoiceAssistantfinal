const test=require('node:test'),assert=require('node:assert'),vm=require('vm'),fs=require('fs');
const parse=vm.runInNewContext(fs.readFileSync(__dirname+'/zv_parsers.js','utf8'),{atob,Uint8Array,DataView});
const run=(n,s)=>JSON.parse(parse(n,Buffer.from(s,'latin1').toString('base64')));
// closed 10x10x10 cube
const P=[[0,0,0],[10,0,0],[10,10,0],[0,10,0],[0,0,10],[10,0,10],[10,10,10],[0,10,10]];
const F=[[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]];
test('ascii STL',()=>{const s='solid c\n'+F.map(f=>f.map(i=>'vertex '+P[i].join(' ')).join('\n')).join('\n')+'\nendsolid';
 const r=run('c.stl',s).spec;assert.deepStrictEqual(r.size,[10,10,10]);assert.strictEqual(r.volume,1000)});
test('binary STL',()=>{const b=Buffer.alloc(84+50*12);b.writeUInt32LE(12,80);F.forEach((f,t)=>f.forEach((i,j)=>P[i].forEach((v,k)=>b.writeFloatLE(v,84+50*t+12+12*j+4*k))));
 assert.strictEqual(run('c.stl',b.toString('latin1')).spec.volume,1000)});
test('URDF',()=>{const r=run('a.urdf','<robot name="a"><link name="b"><inertial><mass value="1.5"/></inertial></link><joint name="j" type="revolute"></joint></robot>').spec;
 assert.strictEqual(r.total_mass_kg,1.5);assert.deepStrictEqual(r.joints,['j:revolute'])});
test('SPICE',()=>assert.match(run('d.mod','.model D1N4148 D(IS=2.52n\n+ RS=0.568)\n').spec.definitions[0],/RS=0.568/));
test('footprint',()=>assert.strictEqual(run('r.kicad_mod','(footprint "R" (pad "1" smd rect (at -1 0)) (pad "2" smd rect (at 1 0)))').spec.pads,2));
test('IFC',()=>assert.strictEqual(run('a.ifc',"ISO-10303-21;FILE_SCHEMA(('IFC4'));#1=IFCWALL();END-ISO-10303-21;").spec.elements.IFCWALL,1));
test('rejects',()=>{for(const [n,s] of [['a.exe','MZxx'],['a.stl','<script>x</script>'],['a.cir','.control\nshell rm\n.endc'],['a.urdf','<!DOCTYPE x><robot></robot>'],['a.step','ISO-10303-21;'],['a.stl','junk'],['a.pdf','%PDF-1.7']])assert.ok(run(n,s).error,n)});
