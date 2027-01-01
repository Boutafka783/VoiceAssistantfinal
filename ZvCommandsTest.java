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
        System.out.println("ZvCommands OK");
    }
}
