/** Page scripts that drive each workshop's own agent. "ask" = discussion chat, otherwise the acting agent. */
public final class ZvAgentJs {
    private static final String CHAT = "var f=document.getElementById('zvChatInput');"
            + "var b=f&&[].filter.call(f.parentNode.querySelectorAll('button'),function(x){return x.textContent==='➤'})[0];";
    private static final String AGENT = "var g=document.getElementById('zvAgentGoal'),l=document.getElementById('zvAgentLog');"
            + "var b=l&&l.previousElementSibling&&l.previousElementSibling.firstElementChild;";
    private static final String CIRCUIT = "var g=document.getElementById('aiText'),b=document.getElementById('btnAgent');";
    private static final String ARCH = "var g=document.getElementById('prompt'),b=document.getElementById('generate-btn'),"
            + "l=document.getElementById('toast');";

    private ZvAgentJs() { }

    /** Returns 'ok', 'busy' or 'none'. [text] must already be a quoted JavaScript string. */
    public static String start(String lab, boolean ask, String text) {
        String body;
        if (lab.equals("arch")) {
            if (ask) return "'none'";
            body = ARCH + "if(!g||!b)return 'none';if(b.disabled)return 'busy';if(l)l.textContent='';g.value=t;b.click();";
        } else if (ask) {
            body = CHAT + "if(!b)return 'none';if(b.disabled)return 'busy';"
                    + "var x=document.getElementById('zvChatBox'),o=document.getElementById('zvChatFab');"
                    + "if(x&&o&&x.style.display==='none')o.click();f.value=t;b.click();";
        } else if (lab.equals("circuit")) {
            body = CIRCUIT + "if(!g||!b)return 'none';if(b.textContent.indexOf('⏹')>=0)return 'busy';"
                    + "window.__zvReport='';g.value=t;b.click();";
        } else {
            body = AGENT + "if(!g||!b)return 'none';if(b.textContent.indexOf('⏹')>=0)return 'busy';"
                    + "var x=document.getElementById('zvAgentBox'),c=document.getElementById('zvChatBox');"
                    + "if(c)c.style.display='none';if(x)x.style.display='block';l.textContent='';g.value=t;b.click();";
        }
        return "(function(t){" + body + "return 'ok'})(" + text + ")";
    }

    /** Returns '' while working, then the reply (a single space when there is nothing to read). */
    public static String poll(String lab, boolean ask) {
        String body;
        if (lab.equals("arch")) {
            body = ARCH + "if(b.disabled)return '';return (l&&l.textContent)||' ';";
        } else if (ask) {
            body = CHAT + "if(b.disabled)return '';var e=f.parentNode.previousElementSibling.lastElementChild;"
                    + "return (e&&e.firstChild&&e.firstChild.textContent)||' ';";
        } else if (lab.equals("circuit")) {
            body = CIRCUIT + "if(b.textContent.indexOf('⏹')>=0)return '';return window.__zvReport||' ';";
        } else {
            body = AGENT + "if(b.textContent.indexOf('⏹')>=0)return '';return l.textContent.slice(-600)||' ';";
        }
        return "(function(){" + body + "})()";
    }

    public static String stop(String lab) {
        if (lab.equals("arch")) return "'none'";
        String body = lab.equals("circuit") ? CIRCUIT : AGENT;
        return "(function(){" + body + "if(b&&b.textContent.indexOf('⏹')>=0)b.click();return 'ok'})()";
    }
}
