import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Local voice commands: only a short, exact sentence is a command; everything else goes to the AI. */
public final class ZvCommands {
    private static final Set<String> FILLERS = words("ورشه الورشه مختبر المختبر تاع ديال من فضلك لي ليا the lab workshop please");
    private static final Set<String> OPEN = words("افتح حل open");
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

    private ZvCommands() { }

    /** "open:&lt;lab&gt;", "click:&lt;button id&gt;", "back", or null. */
    public static String parse(String heard) {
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
