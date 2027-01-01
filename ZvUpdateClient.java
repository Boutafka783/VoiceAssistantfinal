import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.HashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Serves the installed update at once and fetches a newer one for the next opening. */
public final class ZvUpdateClient {
    static String base = "https://raw.githubusercontent.com/Boutafka783/VoiceAssistantfinal/main/";

    private static byte[] get(String name, int max) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(base + name).openConnection();
        c.setConnectTimeout(10_000);
        c.setReadTimeout(15_000);
        try {
            if (c.getResponseCode() != 200) throw new IOException("HTTP");
            try (InputStream in = c.getInputStream()) {
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                for (int n; (n = in.read(buf)) > 0; ) {
                    if (out.size() + n > max) throw new IOException("TOO_BIG");
                    out.write(buf, 0, n);
                }
                return out.toByteArray();
            }
        } finally {
            c.disconnect();
        }
    }

    /** True when a newer signed version was installed. Every failure leaves things as they were. */
    static boolean refresh(ZvUpdate store, String id) {
        try {
            byte[] manifest = get("zv_" + id + ".txt", 8192), sig = get("zv_" + id + ".sig", 200);
            java.util.Set<String> names = store.newerFiles(manifest, sig);
            if (names.isEmpty()) return false;
            Map<String, byte[]> files = new HashMap<>();
            for (String name : names) files.put(name, get(name, ZvUpdate.MAX_FILE));
            store.install(manifest, sig, files);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    /**
     * The page with the installed update applied, or null to load the one inside the APK.
     * Updated .js and .css files are embedded as data: URLs in place of the APK references.
     */
    public static String page(File dir, String id, String pageName, String apkPage, String publicKey) {
        try {
            final ZvUpdate store = new ZvUpdate(new File(dir, id), Base64.getDecoder().decode(publicKey));
            String result = compose(store, pageName, apkPage);
            Thread t = new Thread(() -> refresh(store, id));
            t.setDaemon(true);
            t.start();
            return result;
        } catch (Exception e) {
            return null;
        }
    }

    private static String compose(ZvUpdate store, String pageName, String apkPage) {
        java.util.Set<String> names = store.installedFiles();
        if (names.isEmpty()) return null;
        String html = apkPage;
        Map<String, byte[]> parts = new HashMap<>();
        for (String name : names) {
            byte[] data = store.load(name);
            if (data == null) return null;
            if (name.equals(pageName)) html = new String(data, StandardCharsets.UTF_8);
            else parts.put(name, data);
        }
        for (Map.Entry<String, byte[]> part : parts.entrySet()) {
            boolean css = part.getKey().endsWith(".css");
            Matcher m = Pattern.compile((css ? "(<link\\b[^>]*?\\shref=\")" : "(<script\\b[^>]*?\\ssrc=\")")
                    + "(?:[A-Za-z0-9_-]+/)?" + Pattern.quote(part.getKey()) + "\"").matcher(html);
            if (!m.find()) continue;
            String url = "data:" + (css ? "text/css" : "text/javascript") + ";charset=utf-8;base64,"
                    + Base64.getEncoder().encodeToString(part.getValue());
            html = html.substring(0, m.end(1)) + url + html.substring(m.end() - 1);
        }
        return badge(html, store.installedVersion());
    }

    /** Small mark that never takes touches: shown only when the page comes from a signed update. */
    static String badge(String html, int version) {
        String mark = "<div style=\"position:fixed;left:2px;bottom:2px;z-index:2147483647;pointer-events:none;"
                + "font:10px sans-serif;color:#4ade80;background:rgba(0,0,0,.6);padding:1px 5px;border-radius:6px\""
                + " dir=\"ltr\">v" + version + " &#10003;</div>";
        int end = html.lastIndexOf("</body>");
        return end < 0 ? html + mark : html.substring(0, end) + mark + html.substring(end);
    }
}
