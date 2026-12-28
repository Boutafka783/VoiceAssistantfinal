(function(name,b64){
 function no(m){return JSON.stringify({error:m})}
 var bin=atob(b64),n=bin.length,ext=name.toLowerCase().split('.').pop(),u=new Uint8Array(n);
 for(var i=0;i<n;i++)u[i]=bin.charCodeAt(i);
 if(/^(MZ|PK|.ELF|#!|%PDF)/.test(bin)||/<script|<!doctype|<!entity|<html/i.test(bin))return no('unsupported or active content');
 var lo=[1/0,1/0,1/0],hi=[-1/0,-1/0,-1/0],vol=0,tri=0;
 function add(a,b,c){[a,b,c].forEach(function(p){for(var k=0;k<3;k++){lo[k]=Math.min(lo[k],p[k]);hi[k]=Math.max(hi[k],p[k])}});
  vol+=(a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6;tri++}
 function ok(type,spec){return JSON.stringify({type:type,spec:spec})}
 if(ext==='stl'){
  var d=new DataView(u.buffer);
  if(n>=84&&84+50*d.getUint32(80,true)===n){
   for(var o=84;o<n;o+=50){var v=[];for(var j=0;j<3;j++){var q=o+12+12*j;v.push([d.getFloat32(q,true),d.getFloat32(q+4,true),d.getFloat32(q+8,true)])}add(v[0],v[1],v[2])}
  }else{
   var m=bin.match(/vertex\s+\S+\s+\S+\s+\S+/g)||[];
   if(!/^\s*solid/.test(bin)||m.length%3)return no('invalid STL');
   var p=m.map(function(l){return l.trim().split(/\s+/).slice(1).map(Number)});
   for(var t=0;t<p.length;t+=3)add(p[t],p[t+1],p[t+2]);
  }
  var size=hi.map(function(h,k){return +(h-lo[k]).toFixed(3)});
  if(!tri||!size.every(isFinite)||!isFinite(vol))return no('invalid STL');
  return ok('STL',{triangles:tri,size:size,volume:+Math.abs(vol).toFixed(3),units:'not stored in STL; assumed mm, confirm. volume valid only if mesh is closed'});
 }
 var s=bin;
 if(ext==='urdf'){
  if(!/<robot[\s>]/.test(s)||!/<\/robot>/.test(s))return no('invalid URDF');
  var mass=0;(s.match(/<mass\s+value="[^"]*"/g)||[]).forEach(function(x){mass+=Number(x.split('"')[1])});
  var joints=(s.match(/<joint\s[^>]*type="[^"]*"/g)||[]).map(function(x){return (x.match(/name="([^"]*)"/)||[])[1]+':'+x.match(/type="([^"]*)"/)[1]});
  var links=(s.match(/<link\s+name=/g)||[]).length;
  if(!links||!isFinite(mass))return no('invalid URDF');
  return ok('URDF',{links:links,joints:joints.slice(0,30),total_mass_kg:mass,limits:(s.match(/<limit\s[^>]*>/g)||[]).slice(0,8)});
 }
 if(['lib','mod','sub','cir','sp'].indexOf(ext)>=0){
  if(/^\s*(\.control|\.include|\.inc\s|\.shell|shell\s|\.system)/im.test(s))return no('SPICE file with commands or includes');
  var defs=s.replace(/\r?\n\+/g,' ').match(/^\s*\.(model|subckt)\s.*/gim);
  return defs?ok('SPICE',{definitions:defs.slice(0,8).map(function(x){return x.trim().slice(0,220)})}):no('no .model or .subckt');
 }
 if(ext==='kicad_mod'){
  if(!/^\s*\((module|footprint)\s/.test(s))return no('invalid footprint');
  var pads=s.match(/\(pad\s[\s\S]*?\(at\s+[-\d.]+\s+[-\d.]+/g)||[];
  return ok('KiCad footprint',{pads:pads.length,positions_mm:pads.slice(0,40).map(function(x){return x.split('(at')[1].trim()})});
 }
 if(ext==='ifc'){
  if(s.indexOf('ISO-10303-21')!==0||s.indexOf('END-ISO-10303-21')<0)return no('invalid IFC');
  var c={};(s.match(/=\s*IFC(WALL\w*|SLAB|DOOR|WINDOW|COLUMN|BEAM|SPACE|MATERIAL)\(/g)||[]).forEach(function(x){var k=x.replace(/[=(\s]/g,'');c[k]=(c[k]||0)+1});
  return ok('IFC',{schema:(s.match(/FILE_SCHEMA\s*\(\(\s*'([^']+)/)||[])[1],elements:c,note:'element counts only, no geometry'});
 }
 return no('unsupported format: '+ext);
})
