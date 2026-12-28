class ZvPolicyTest {
    static void eq(boolean got, boolean want, String n) { if (got != want) throw new AssertionError(n); }
    public static void main(String[] x) {
        eq(ZvPolicy.appPage("file:///android_asset/mech_sim.html"), true, "asset");
        for (String u : new String[]{"https://evil.com", "https://appassets.local.evil.com/", "file:///data/data/x", "file:///android_asset/../x", "file:///android_asset/%2E%2e/x", "data:text/html,a", "javascript:alert(1)", "intent://a"})
            eq(ZvPolicy.appPage(u), false, u);
        eq(ZvPolicy.sameSite("https://ti.com/a", "https://www.ti.com/b"), true, "www");
        for (String u : new String[]{"http://ti.com", "https://ti.com.evil.com", "https://evil.com", "https://u@ti.com", "https://ti.com:8443/"})
            eq(ZvPolicy.sameSite("https://ti.com/a", u), false, u);
        eq(ZvPolicy.resource("https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js", false), true, "cdn");
        for (String u : new String[]{"https://evil.com/a.js", "http://10.0.2.2/x", "https://cdnjs.cloudflare.com/ajax/libs/x.html"})
            eq(ZvPolicy.resource(u, false), false, u);
        System.out.println("ZvPolicy: all cases passed");
    }
}
