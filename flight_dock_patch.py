#!/usr/bin/env python3
"""ZV-FLIGHT-DOCK V1: زر إرسال بجانب حقل الكتابة، وترتيب الميكروفون والوكيل والدردشة أسفل ورشة الطيران.
يعمل قبل webview_encryption_patch.py. آمن لإعادة التشغيل."""
import sys
from pathlib import Path

PAGE = Path("app/src/main/assets/flight_sim.html")
MARK = "ZV-FLIGHT-DOCK V1"

BLOCK = r'''<!-- ZV-FLIGHT-DOCK V1 -->
<style>
/* الصف العلوي: الحقل ثم الميكروفون ثم إرسال */
#ai-panel{left:8px!important;right:8px!important;width:auto!important;bottom:calc(env(safe-area-inset-bottom,0px) + 60px)!important;flex-direction:row!important;flex-wrap:wrap;align-items:center;gap:6px!important}
#ai-input{flex:1 1 0;width:auto!important;min-width:0;height:44px;box-sizing:border-box}
#ai-panel>button{height:44px;margin:0!important}
#ai-btn{flex:0 0 auto;min-width:72px;padding:0 12px!important}
#ai-result{order:-1;flex:1 0 100%;max-height:28vh;overflow:auto}
/* الصف السفلي: الوكيل والدردشة (في مرحلة اختيار القطع فقط حتى لا تغطي أزرار الطيران) */
body:not(.stage-build):not(.stage-fly) #zvAgentFab,
body:not(.stage-build):not(.stage-fly) #zvChatFab{bottom:calc(env(safe-area-inset-bottom,0px) + 8px)!important;width:calc(50% - 11px)!important;height:44px!important;border-radius:12px!important}
body:not(.stage-build):not(.stage-fly) #zvAgentFab{left:8px!important}
body:not(.stage-build):not(.stage-fly) #zvChatFab{left:calc(50% + 3px)!important}
body:not(.stage-build):not(.stage-fly) #zvAgentFab::after{content:" " attr(data-label);font-size:15px;font-weight:700}
body:not(.stage-build):not(.stage-fly) #zvChatFab::after{content:" " attr(data-label);font-size:15px;font-weight:700}
#checks{bottom:calc(env(safe-area-inset-bottom,0px) + 116px)!important;max-height:22vh!important}
#flight-human-safety{bottom:calc(env(safe-area-inset-bottom,0px) + 112px)!important}
</style>
<script>
(function(){
  function set(el,attr,val){ if(el && el.getAttribute(attr)!==val) el.setAttribute(attr,val); }
  function sync(){
    var i=document.getElementById('ai-input'), b=document.getElementById('ai-btn');
    if(!i||!b) return;
    var ar=/[\u0600-\u06FF]/.test(i.placeholder), t=ar?'إرسال ➤':'Send ➤';
    if(b.textContent!==t) b.textContent=t;
    set(document.getElementById('zvAgentFab'),'data-label',ar?'الوكيل':'Agent');
    set(document.getElementById('zvChatFab'),'data-label',ar?'الدردشة':'Chat');
  }
  document.addEventListener('keydown',function(e){
    if(e.key==='Enter' && e.target.id==='ai-input'){ e.preventDefault(); document.getElementById('ai-btn').click(); }
  });
  setInterval(sync,500); sync();
})();
</script>
'''

if not PAGE.exists():
    sys.exit("flight_dock_patch: flight_sim.html not found")
s = PAGE.read_text(encoding="utf-8")
if MARK in s:
    print("flight_dock_patch: already applied")
    sys.exit(0)
i = s.rfind("</body>")
if i < 0 or 'id="ai-btn"' not in s:
    sys.exit("flight_dock_patch: anchor not found")
PAGE.write_text(s[:i] + BLOCK + s[i:], encoding="utf-8", newline="\n")
print("flight_dock_patch: " + MARK + " applied")
