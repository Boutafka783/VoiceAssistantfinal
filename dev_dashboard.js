'use strict';
// Static owner page: holds no secret. All data is written with textContent.
module.exports = `<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>لوحة المشرف</title>
<style>:root{color-scheme:light dark}body{font:15px sans-serif;margin:12px}input,textarea,button,select{font:inherit;padding:8px;margin:3px 0;max-width:100%;box-sizing:border-box}input,textarea{width:100%}article{border:1px solid #8886;border-radius:8px;padding:8px;margin:6px 0;overflow-wrap:anywhere}pre{direction:ltr;white-space:pre-wrap}</style>
<input id="token" type="password" placeholder="DEV_ADMIN_TOKEN" autocomplete="off"><button id="load">تحديث</button><p id="msg"></p>
<h3>الميزانية</h3><article id="alert" hidden></article><article id="budget"></article><h3>تحديثات تنتظر اعتمادك</h3><div id="updates"></div>
<h3>سجل الإصدارات</h3><div id="history"></div><h3>الوكلاء</h3><div id="agents"></div><h3>الطلبات والمهام</h3><div id="requests"></div>
<h3>خطة المشرف</h3><textarea id="plan" rows="10" dir="ltr"></textarea><button id="approve">اعتمد الخطة وشغّل</button><button id="stop">أوقف الدورة</button>
<script>
const $=(i)=>document.getElementById(i);
const sample={maxCost:300000,reviewMaxCost:50000,dailyTasks:3,minUsers:2,workshops:{arch:{priority:3,goals:[]},mech:{priority:3,goals:[]},flight:{priority:3,goals:[]},robot:{priority:3,goals:[]},circuit:{priority:3,goals:[]}}};
async function api(path,body){const r=await fetch('/dev/'+path,{method:body?'POST':'GET',headers:{authorization:'Bearer '+$('token').value.trim(),'content-type':'application/json'},body:body&&JSON.stringify(body)});const d=await r.json();if(!r.ok)throw new Error(d.error);return d}
function el(tag,text,parent){const e=document.createElement(tag);e.textContent=text;parent.append(e);return e}
function btn(text,parent,fn){el('button',text,parent).onclick=()=>act(fn)}
async function act(fn){try{$('msg').textContent='...';await fn();await load()}catch(e){$('msg').textContent=e.message}}
const usd=(n)=>'$'+(n/1e6).toFixed(3);
const who=(x)=>x.model+(x.free?' (مجاني)':' (مدفوع)');
const ran=(u)=>['التنفيذ: '+who(u.dev),u.review&&'المراجعة: '+who(u.review)].filter(Boolean).join(' · ');
async function load(){const d=await api('overview');const b=d.budget;
$('budget').textContent='المتاح '+usd(b.available)+' · المحجوز '+usd(b.reserved)+' · المصروف '+usd(b.spent)+' · مهام اليوم '+d.today+(b.blocked?' · متوقف: '+b.blocked:'')+(d.lastError?' · آخر خطأ: '+d.lastError.message:'');
const last=d.lastUsed;const usedFree=last&&(last.dev.free||(last.review&&last.review.free));
$('alert').hidden=!d.freeNow&&!usedFree;
$('alert').textContent=[d.freeNow&&'⚠️ الميزانية لا تكفي: المهمة القادمة بالمجاني. اشحن ثم سجّل الشحنة.',usedFree&&'⚠️ آخر مهمة استعملت نموذجاً مجانياً: '+ran(last)].filter(Boolean).join(' ');
if(!$('plan').value)$('plan').value=JSON.stringify(d.plan||sample,null,1);
for(const i of ['updates','history','agents','requests'])$(i).replaceChildren();
for(const [w,u] of Object.entries(d.updates)){const a=el('article','',$('updates'));el('p',w+' · إصدار '+u.version+' · '+u.text,a);const l=el('a','مراجعة الفرق على GitHub',a);l.href=u.url;l.target='_blank';l.rel='noopener';if(u.used)el('p',ran(u.used),a);el('pre',u.manifest,a);
btn('دمجتُ ووقّعت',a,()=>api('decide',{workshop:w,merged:true}));btn('رفض',a,()=>api('decide',{workshop:w,merged:false}))}
for(const h of d.history.slice().reverse())el('article',h.workshop+' · إصدار '+h.version+' · '+(h.merged?'معتمد':'مرفوض')+' · '+h.file,$('history'));
for(const g of d.agents)el('article',g.name+' · '+g.file+' · '+(g.running?'يعمل':g.active?'في الخطة':'خارج الخطة'),$('agents'));
for(const r of d.requests){const t=r.task||{};const a=el('article','',$('requests'));el('div',r.text,a);el('small',[r.status,t.workshop||'غير مصنف',t.state,'مصوتون '+r.users,'محاولات '+(t.attempts||0),(t.issues||[]).join('، '),t.waiting].filter(Boolean).join(' · '),a);
if(r.status==='new'&&!t.workshop){const s=el('select','',a);for(const g of d.agents)el('option',g.name,s).value=g.id;btn('وزّع',a,()=>api('assign',{id:r.id,workshop:s.value}))}}
$('msg').textContent=''}
$('load').onclick=()=>act(async()=>{});
$('approve').onclick=()=>act(()=>api('plan',{plan:JSON.parse($('plan').value)}));
$('stop').onclick=()=>act(()=>api('plan',{plan:null}));
</script></html>`;
