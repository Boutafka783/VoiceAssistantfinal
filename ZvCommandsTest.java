public final class ZvCommandsTest {
    private static void check(String said, String want) {
        String got = ZvCommands.parse(said);
        if (!java.util.Objects.equals(got, want)) throw new AssertionError(said + " -> " + got);
    }

    public static void main(String[] args) {
        check("إفتح ورشة الدوائر.", "open:circuit");
        check("حل لي ورشة العمارة من فضلك", "open:arch");
        check("افْتَحْ مختبر الميكانيك", "open:mech");
        check("Open the flight lab", "open:flight");
        check("open robot workshop", "open:robot");
        check("افتحلي ورشة الدوائر", "open:circuit");
        check("ممكن تفتحلي ورشة الميكانيك", "open:mech");
        check("تنجم تحل ورشة الروبوت", "open:robot");
        check("حلي ورشة الطيران", "open:flight");
        check("كيفاش تفتح ورشة الدوائر", null);
        check("لا تفتحلي ورشة الدوائر", null);
        check("تراجع", "click:btnUndo");
        check("افتح الراسم", "click:btnScope");
        check("اخرج من الورشة", "back");
        check("كيفاش نفتح دائرة كهربائية", null);
        check("ما هي الدوائر", null);
        check("الدوائر", null);
        check("لا تفتح ورشة الدوائر", null);
        check("how do I open a circuit breaker", null);
        check("إفتح", null);
        check("أغلق", null);
        check("وكيل ارسم دائرة LED بمقاومة", "agent:ارسم دائرة LED بمقاومة");
        check("يا وكيل، صمم بيت", "agent:صمم بيت");
        check("قول للوكيل زيد ترس", "agent:زيد ترس");
        check("إسأل الوكيل علاش المصباح طافي", "ask:علاش المصباح طافي");
        check("Ask the agent why it is off", "ask:why it is off");
        check("وقف الوكيل", "stopagent");
        check("الوكيل ديالي ما خدمش", null);
        check("وكيل", null);
        check("وكيلة السفر غالية", null);
        System.out.println("ZvCommands OK");
    }
}
