#!/usr/bin/env python3
"""ZV-ARCH-STL V1: imported STL files drawn as their top view on the floor plan (and in saved PNG/drawing).
Run after architecture_patch.py and BEFORE webview_encryption_patch.py. Safe to run twice.
The data comes from ZvWeb.libraryParts()/libraryData(), added later by browser_import_patch.py."""
import sys
from pathlib import Path

JSF = Path("app/src/main/assets/architecture_lab.js")
MARK = "ZV-ARCH-STL V1"
CODE = r"""/* ZV-ARCH-STL V1 */
(function(){
  var KEY='zv_arch_parts',items=[],selected=null,cache={};
  function t(a,e){return String(document.documentElement.lang||'ar').indexOf('en')!==0?a:e}
  function points(b64){
    var bin=atob(b64),n=bin.length,u=new Uint8Array(n),out=[],i,j,q;
    for(i=0;i<n;i++)u[i]=bin.charCodeAt(i);
    var d=new DataView(u.buffer);
    if(n>=84&&84+50*d.getUint32(80,true)===n){
      for(var o=84;o<n;o+=50)for(j=0;j<3;j++){q=o+12+12*j;out.push([d.getFloat32(q,true),d.getFloat32(q+4,true),d.getFloat32(q+8,true)])}
    }else{
      (bin.match(/vertex\s+\S+\s+\S+\s+\S+/g)||[]).forEach(function(l){out.push(l.split(/\s+/).slice(1).map(Number))});
    }
    out.length-=out.length%3;
    return out;
  }
  /* top view (STL is usually Z-up): picture plus real width and depth in metres */
  function shape(sha){
    if(cache.hasOwnProperty(sha))return cache[sha];
    cache[sha]=null;
    try{
      var p=points(window.ZvWeb.libraryData(sha));
      if(!p.length)return null;
      var lo=[Infinity,Infinity],hi=[-Infinity,-Infinity];
      p.forEach(function(v){for(var k=0;k<2;k++){lo[k]=Math.min(lo[k],v[k]);hi[k]=Math.max(hi[k],v[k])}});
      var w=hi[0]-lo[0],h=hi[1]-lo[1],big=Math.max(w,h);
      if(!(big>0)||!isFinite(big))return null;
      var unit=big>50?0.001:1; /* large numbers mean millimetres */
      var c=document.createElement('canvas'),s=252/big;
      c.width=Math.max(4,Math.round(w*s)+4);c.height=Math.max(4,Math.round(h*s)+4);
      var g=c.getContext('2d');g.fillStyle='#93c5fd';g.strokeStyle='#1d4ed8';g.lineWidth=1;
      for(var i=0;i<p.length;i+=3){
        g.beginPath();
        for(var j=0;j<3;j++){var x=2+(p[i+j][0]-lo[0])*s,y=c.height-2-(p[i+j][1]-lo[1])*s;if(j)g.lineTo(x,y);else g.moveTo(x,y)}
        g.closePath();g.stroke();g.fill();
      }
      cache[sha]={url:c.toDataURL('image/png'),w:w*unit,h:h*unit};
    }catch(e){}
    return cache[sha];
  }
  /* called by buildSvg: X/Y turn metres into drawing units, S is units per metre */
  window.zvArchParts=function(X,Y,S){
    return items.map(function(it){
      var m=shape(it.sha);if(!m)return '';
      var w=m.w*it.k*S,h=m.h*it.k*S,cx=X(it.x),cy=Y(it.y);
      return '<image class="zv-part" href="'+m.url+'" x="'+r2(cx-w/2)+'" y="'+r2(cy-h/2)+'" width="'+r2(w)+'" height="'+r2(h)+'" preserveAspectRatio="none" transform="rotate('+it.a+' '+cx+' '+cy+')"'+(it===selected?' opacity="0.7"':'')+'/>';
    }).join('');
  };
  function save(){try{localStorage.setItem(KEY,JSON.stringify(items))}catch(e){}}
  function draw(){
    var was=selected;
    if(panel.style.display==='none')selected=null; /* no highlight in saved drawings */
    redraw(true);selected=was;
  }

  var fab=document.createElement('button'),panel=document.createElement('div');
  fab.id='zvPartsFab';fab.type='button';fab.textContent=t('🧩 قطعي','🧩 My parts');
  fab.style.cssText='position:fixed;left:8px;top:45%;z-index:2147482000;padding:8px 10px;border-radius:12px;border:1px solid #38bdf8;background:#075985;color:#fff';
  panel.id='zvParts';
  panel.style.cssText='display:none;position:fixed;left:8px;right:8px;bottom:8px;max-height:40%;overflow:auto;z-index:2147483647;background:rgba(15,23,42,.95);color:#e2e8f0;border:1px solid #38bdf8;border-radius:12px;padding:8px';
  function button(row,text,run){
    var e=document.createElement('button');e.type='button';e.textContent=text;e.onclick=run;
    e.style.cssText='margin:3px;padding:8px 11px;border:0;border-radius:8px;background:#334155;color:#fff';
    row.appendChild(e);
  }
  function line(text){var d=document.createElement('div');if(text)d.textContent=text;panel.appendChild(d);return d}
  function change(f){return function(){if(!selected||!plan)return;f(selected);save();draw()}}
  function show(){
    panel.textContent='';panel.style.display='block';
    if(!plan){line(t('أنشئ مخططًا أولًا ثم أضف القطع.','Create a plan first, then add parts.'))}
    else{
      var list=[];try{list=JSON.parse(window.ZvWeb.libraryParts())}catch(e){}
      var lib=line(list.length?t('إضافة من مكتبتي:','Add from my library:'):t('لا توجد قطع STL بعد. نزّل ملفًا من المتصفح واختر «أضف إلى ورشة».','No STL parts yet. Download one in the browser and choose Add to a workshop.'));
      list.forEach(function(p){button(lib,'+ '+p.name,function(){
        if(!shape(p.sha)){toast(t('تعذرت قراءة الملف','Could not read the file'));return}
        selected={sha:p.sha,name:String(p.name),x:r2(plan.layout.w/2),y:r2(plan.layout.h/2),a:0,k:1};
        items.push(selected);save();draw();show();
      })});
      if(items.length){
        var placed=line(t('على المخطط:','On the plan:'));
        items.forEach(function(it){var m=shape(it.sha);if(m)button(placed,(it===selected?'✅ ':'')+it.name+' ('+r2(m.w*it.k)+' × '+r2(m.h*it.k)+' م)',function(){selected=it;draw();show()})});
      }
      if(selected){
        var move=line('');
        [['⬅','x',-.25],['➡','x',.25],['⬆','y',-.25],['⬇','y',.25]].forEach(function(m){button(move,m[0],change(function(i){i[m[1]]=r2(i[m[1]]+m[2])}))});
        var s=line('');
        button(s,'⟳',change(function(i){i.a=(i.a+15)%360}));
        button(s,t('أكبر','Bigger'),function(){change(function(i){i.k=Math.min(1000,i.k*1.15)})();show()});
        button(s,t('أصغر','Smaller'),function(){change(function(i){i.k=Math.max(.001,i.k/1.15)})();show()});
        button(s,'🗑',function(){items.splice(items.indexOf(selected),1);selected=null;save();draw();show()});
      }
    }
    button(line(''),t('إغلاق','Close'),function(){panel.style.display='none';if(plan)draw()});
  }
  fab.onclick=show;
  document.body.appendChild(fab);document.body.appendChild(panel);
  try{items=JSON.parse(localStorage.getItem(KEY)||'[]').slice(0,30).filter(function(i){return i&&/^[0-9a-f]{64}$/.test(i.sha)&&isFinite(i.x)&&isFinite(i.y)&&isFinite(i.a)&&isFinite(i.k)})}catch(e){}
})();
"""
js = JSF.read_text(encoding="utf-8")
if MARK in js:
    print(">> ARCH STL V1 already applied")
    sys.exit(0)


def swap(s, old, new):
    if s.count(old) != 1:
        sys.exit("arch_stl: anchor found %d times: %s" % (s.count(old), old[:60]))
    return s.replace(old, new)


js = swap(js, "  s.push('</svg>');\n  return s.join('');",
          "  if(window.zvArchParts)s.push(window.zvArchParts(X,Y,S));\n  s.push('</svg>');\n  return s.join('');")
js = swap(js, "var HK='arch_lab_history_v3';", CODE + "var HK='arch_lab_history_v3';")
JSF.write_text(js, encoding="utf-8", newline="\n")
print(">> ARCH STL V1 applied")
