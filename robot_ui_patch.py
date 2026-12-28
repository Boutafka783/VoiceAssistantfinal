#!/usr/bin/env python3
"""ZV-ROBOT-UI V1: ترتيب أزرار ورشة الروبوتات السفلية. يُشغَّل قبل robot_patch.py. آمن لإعادة التشغيل."""
import sys

PATH, MARK = "robot_lab.html", "ZV-ROBOT-UI V1"
BLOCK = r'''<!-- ZV-ROBOT-UI V1 -->
<style>
#bot .ask{display:flex!important;flex-wrap:wrap;gap:6px}
#bot .ask input{flex:1 1 100%!important;min-width:0;height:44px}
#bot .ask button{flex:1 1 0!important;width:auto!important;height:40px!important;margin:0!important;padding:0 4px!important}
#bot .tb{display:none!important}
#zvMain,#zvMore{display:grid;gap:6px;flex:0 0 auto}
#zvMain{grid-template-columns:repeat(4,1fr)}
#zvMore{grid-template-columns:repeat(3,1fr)}
#zvMore[hidden]{display:none}
#bot #zvMain>*,#bot #zvMore>*{position:static!important;width:100%!important;height:46px!important;margin:0!important;padding:2px 4px!important;
 border-radius:10px!important;font:700 12px/1.25 system-ui!important;box-shadow:none!important;overflow:hidden;
 border:1px solid #1f6f8f!important;background:#0e2433!important;color:#eaf8ff!important}
#bot #zvMoreBtn[aria-expanded="true"]{background:#35d0ff!important;color:#04121c!important}
</style>
<script>
(function(){
  var bot=document.getElementById('bot'); if(!bot)return;
  function grid(id){var d=document.createElement('div');d.id=id;bot.appendChild(d);return d}
  var main=grid('zvMain'),more=grid('zvMore');more.hidden=true;
  var btn=document.createElement('button');btn.type='button';btn.id='zvMoreBtn';btn.textContent='☰ المزيد';btn.setAttribute('aria-expanded','false');
  btn.onclick=function(){more.hidden=!more.hidden;btn.setAttribute('aria-expanded',String(!more.hidden));if(!more.hidden)more.scrollIntoView({block:'nearest'})};
  function add(box,id){var e=document.getElementById(id);if(e&&e.parentNode!==box)box.appendChild(e)}
  ['bUndo','bWire','bClear'].forEach(function(i){add(main,i)});main.appendChild(btn);
  ['bSelf','bDemo','bAi','bSave','bLoad'].forEach(function(i){add(more,i)});
  var floating=['r43Launch','zvAgentFab','zvChatFab'];
  function place(){
    var shown=bot.getClientRects().length>0;
    floating.forEach(function(id){
      var e=document.getElementById(id);if(!e)return;
      if(shown)add(more,id);else if(e.parentNode===more)document.body.appendChild(e);
    });
    var tools=document.getElementById('workshopTools');
    ['bWorkshop','bRobotBridge'].forEach(function(id){
      var e=document.getElementById(id);if(!e)return;
      add(more,id);var off=!!tools&&tools.style.display==='none';if(e.hidden!==off)e.hidden=off;
    });
  }
  var wait=0;
  new MutationObserver(function(){if(!wait)wait=setTimeout(function(){wait=0;place()},150)})
    .observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['style','class']});
  place();
})();
</script>
'''
s = open(PATH, encoding="utf-8").read()
if MARK not in s:
    i = s.rfind("</body>")
    if i < 0 or 'id="bot"' not in s:
        sys.exit("robot_ui_patch: robot_lab.html anchors not found")
    open(PATH, "w", encoding="utf-8", newline="\n").write(s[:i] + BLOCK + s[i:])
print(">> ROBOT UI V1 applied")
