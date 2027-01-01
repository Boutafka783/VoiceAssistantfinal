import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Local voice commands: only a short, exact sentence is a command; everything else goes to the AI. */
public final class ZvCommands {
    private static final Set<String> FILLERS = words("ورشه الورشه مختبر المختبر تاع ديال من فضلك لي ليا the lab workshop please ممكن تنجم تقدر بالله");
    private static final Set<String> OPEN = words("افتح حل open افتحي افتحلي افتحلنا حلي حللي حلنا تفتح تفتحلي تحل تحلي");
    private static final String[][] LABS = {
        {"arch", "العماره عماره المعماري architecture"},
        {"mech", "الميكانيك ميكانيك الميكانيكي الميكانيكيه mechanical mechanics"},
        {"flight", "الطيران طيران flight aviation"},
        {"robot", "الروبوت روبوت الروبوتات robot"},
        {"circuit", "الدوائر دوائر الدارات دارات الالكترونيات الكترونيات circuit circuits electronics"},
    };
    private static final String[][] ACTIONS = {
        {"click:btnDemo", "مثال", "اعرض مثال", "example"},
        {"click:btnUndo", "تراجع", "undo"},
        {"click:btnRedo", "اعاده", "redo"},
        {"click:btnScope", "الراسم", "افتح الراسم", "راسم الاشاره", "scope", "open scope"},
        {"click:btnLogic", "المنطق", "محلل المنطق", "logic"},
        {"click:btnRot", "دور", "تدوير", "rotate"},
        {"click:btnPlus", "زيد", "زيد القيمه", "increase"},
        {"click:btnMinus", "نقص", "نقص القيمه", "decrease"},
        {"click:btnToggle", "بدل القاطع", "toggle"},
        {"back", "ارجع", "اخرج", "خرج", "back"},
    };

    // Agent requests spend credits, so they need an explicit lead-in at the start of the sentence.
    private static final Pattern STOP_AGENT = Pattern.compile("^(?:وقف|حبس|أوقف|اوقف) (?:ال)?وكيل[ .!،]*$");
    private static final Pattern ASK = Pattern.compile(
            "^(?:(?:[اأإ]سأل|[اأإ]سال|سول|سقسي) (?:ال)?وكيل|ask (?:the )?agent)(?!\\p{L})[ ،,:.]*(.+)$", Pattern.CASE_INSENSITIVE);
    private static final Pattern RUN = Pattern.compile(
            "^(?:(?:يا )?وكيل|(?:قل|قول) (?:لل|ل ?ال)وكيل|agent)(?!\\p{L})[ ،,:.]*(.+)$", Pattern.CASE_INSENSITIVE);

    private ZvCommands() { }

    private static String agent(String heard) {
        String text = heard.replaceAll("[\u064B-\u065F\u0640]", "").trim().replaceAll("\\s+", " ");
        if (STOP_AGENT.matcher(text).matches()) return "stopagent";
        Matcher m = ASK.matcher(text);
        if (m.matches()) return "ask:" + cut(m.group(1));
        m = RUN.matcher(text);
        return m.matches() ? "agent:" + cut(m.group(1)) : null;
    }

    private static String cut(String s) { return s.length() > 300 ? s.substring(0, 300) : s; }

    /** "open:&lt;lab&gt;", "click:&lt;button id&gt;", "back", "ask:&lt;text&gt;", "agent:&lt;text&gt;", "stopagent", or null. */
    public static String parse(String heard) {
        String forAgent = agent(heard);
        if (forAgent != null) return forAgent;
        List<String> said = new ArrayList<>();
        for (String w : normalize(heard).split(" ")) if (!w.isEmpty() && !FILLERS.contains(w)) said.add(w);
        if (said.isEmpty() || said.size() > 3) return null;
        if (said.size() == 2 && OPEN.contains(said.get(0))) {
            for (String[] lab : LABS) if (words(lab[1]).contains(said.get(1))) return "open:" + lab[0];
        }
        String phrase = String.join(" ", said);
        for (String[] a : ACTIONS) for (int i = 1; i < a.length; i++) if (a[i].equals(phrase)) return a[0];
        return null;
    }

    private static Set<String> words(String s) { return new HashSet<>(Arrays.asList(s.split(" "))); }

    private static String normalize(String text) {
        StringBuilder b = new StringBuilder();
        for (char c : text.toLowerCase(Locale.ROOT).toCharArray()) {
            if ((c >= '\u064B' && c <= '\u065F') || c == '\u0640') continue;
            if (c == 'أ' || c == 'إ' || c == 'آ') c = 'ا';
            else if (c == 'ى') c = 'ي';
            else if (c == 'ة') c = 'ه';
            b.append(Character.isLetter(c) ? c : ' ');
        }
        return b.toString().trim().replaceAll(" +", " ");
    }
}
