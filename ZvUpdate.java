import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

/** Signed page updates (ECDSA P-256). Anything that fails a check is never installed or loaded. */
public final class ZvUpdate {
    static final int MAX_FILE = 8_000_000, MAX_FILES = 40;

    private final File dir;
    private final PublicKey key;

    public ZvUpdate(File dir, byte[] publicKeyDer) throws GeneralSecurityException {
        this.dir = dir;
        this.key = KeyFactory.getInstance("EC").generatePublic(new X509EncodedKeySpec(publicKeyDer));
    }

    private static final class Manifest {
        int version;
        final Map<String, String> hashes = new LinkedHashMap<>();
    }

    private Manifest verify(byte[] manifest, byte[] sig) throws GeneralSecurityException {
        Signature s = Signature.getInstance("SHA256withECDSA");
        s.initVerify(key);
        s.update(manifest);
        if (!s.verify(sig)) throw new GeneralSecurityException("BAD_SIGNATURE");
        String[] lines = new String(manifest, StandardCharsets.UTF_8).split("\n");
        if (lines.length < 3 || lines.length > MAX_FILES + 2 || !lines[0].equals("zevorix-update 1")
                || !lines[1].matches("version [1-9][0-9]{0,8}")) throw new GeneralSecurityException("BAD_MANIFEST");
        Manifest m = new Manifest();
        m.version = Integer.parseInt(lines[1].substring(8));
        for (int i = 2; i < lines.length; i++) {
            String[] p = lines[i].split(" ");
            if (p.length != 3 || !p[0].equals("file") || !p[1].matches("[A-Za-z0-9_-]{1,60}\\.(html|js|css)")
                    || !p[2].matches("[0-9a-f]{64}") || m.hashes.put(p[1], p[2]) != null)
                throw new GeneralSecurityException("BAD_MANIFEST");
        }
        return m;
    }

    private static void check(byte[] data, String hash) throws GeneralSecurityException {
        if (data == null || data.length > MAX_FILE) throw new GeneralSecurityException("BAD_FILE");
        StringBuilder hex = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(data)) hex.append(String.format("%02x", b & 0xff));
        if (!hex.toString().equals(hash)) throw new GeneralSecurityException("BAD_HASH");
    }

    /** Highest version ever installed, so an old signed update cannot be replayed. */
    public int installedVersion() {
        try {
            return Integer.parseInt(new String(Files.readAllBytes(new File(dir, "current").toPath()), StandardCharsets.UTF_8));
        } catch (IOException | NumberFormatException e) {
            return 0;
        }
    }

    /** All or nothing: the pointer moves only after every file is verified and written. */
    public synchronized void install(byte[] manifest, byte[] sig, Map<String, byte[]> files)
            throws GeneralSecurityException, IOException {
        Manifest m = verify(manifest, sig);
        if (m.version <= installedVersion()) throw new GeneralSecurityException("OLD_VERSION");
        for (Map.Entry<String, String> e : m.hashes.entrySet()) check(files.get(e.getKey()), e.getValue());
        File target = new File(dir, "v" + m.version);
        if (!target.isDirectory() && !target.mkdirs()) throw new IOException("MKDIR");
        for (String name : m.hashes.keySet()) Files.write(new File(target, name).toPath(), files.get(name));
        Files.write(new File(target, "manifest").toPath(), manifest);
        Files.write(new File(target, "manifest.sig").toPath(), sig);
        File tmp = new File(dir, "current.tmp");
        Files.write(tmp.toPath(), String.valueOf(m.version).getBytes(StandardCharsets.UTF_8));
        Files.move(tmp.toPath(), new File(dir, "current").toPath(), StandardCopyOption.ATOMIC_MOVE);
    }

    /** Files to download for a signed manifest that is newer than what is installed; empty otherwise. */
    public java.util.Set<String> newerFiles(byte[] manifest, byte[] sig) throws GeneralSecurityException {
        Manifest m = verify(manifest, sig);
        return m.version > installedVersion() ? m.hashes.keySet() : Collections.<String>emptySet();
    }

    /** Names in the installed update; empty when there is none or it fails verification. */
    public java.util.Set<String> installedFiles() {
        try {
            File from = new File(dir, "v" + installedVersion());
            return verify(Files.readAllBytes(new File(from, "manifest").toPath()),
                    Files.readAllBytes(new File(from, "manifest.sig").toPath())).hashes.keySet();
        } catch (IOException | GeneralSecurityException e) {
            return Collections.<String>emptySet();
        }
    }

    /** Verified page from the installed update, or null: the caller then loads the APK asset. */
    public byte[] load(String name) {
        try {
            File from = new File(dir, "v" + installedVersion());
            Manifest m = verify(Files.readAllBytes(new File(from, "manifest").toPath()),
                    Files.readAllBytes(new File(from, "manifest.sig").toPath()));
            String hash = m.hashes.get(name);
            if (hash == null || m.version != installedVersion()) return null;
            byte[] data = Files.readAllBytes(new File(from, name).toPath());
            check(data, hash);
            return data;
        } catch (IOException | GeneralSecurityException e) {
            return null;
        }
    }
}
