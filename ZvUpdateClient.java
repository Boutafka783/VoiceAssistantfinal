import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Collections;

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
    static boolean refresh(ZvUpdate store, String page) {
        try {
            byte[] manifest = get("zv_manifest.txt", 4096);
            String[] lines = new String(manifest, StandardCharsets.UTF_8).split("\n");
            if (lines.length < 2 || Integer.parseInt(lines[1].replace("version ", "")) <= store.installedVersion()) return false;
            store.install(manifest, get("zv_manifest.sig", 200), Collections.singletonMap(page, get(page, ZvUpdate.MAX_FILE)));
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    /** The verified updated page, or null to use the page inside the APK. */
    public static String page(File dir, String name, String publicKey) {
        try {
            final ZvUpdate store = new ZvUpdate(dir, Base64.getDecoder().decode(publicKey));
            byte[] data = store.load(name);
            Thread t = new Thread(() -> refresh(store, name));
            t.setDaemon(true);
            t.start();
            return data == null ? null : new String(data, StandardCharsets.UTF_8);
        } catch (Exception e) {
            return null;
        }
    }
}
