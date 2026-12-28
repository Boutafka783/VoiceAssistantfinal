final class ZvPolicy {
    /** Only our own bundled pages may load in a WebView that carries an app interface. */
    static boolean appPage(String u) {
        return u != null && !u.contains("..") && !u.toLowerCase().contains("%2e") &&
            (u.startsWith("file:///android_asset/") || u.startsWith("https://appassets.local/"));
    }
    /** Subresources, frames and POSTs: nothing from the network except the two bundled libraries' CDN scripts. */
    static boolean resource(String u, boolean mainFrame) {
        String l = u.toLowerCase();
        if (!l.startsWith("http:") && !l.startsWith("https:")) return true;
        return !mainFrame && l.startsWith("https://cdnjs.cloudflare.com/ajax/libs/") && l.endsWith(".js") || appPage(u);
    }
    /** Redirect allowed without new approval: https, same host or www/bare variant, default port. */
    static boolean sameSite(String from, String to) {
        try {
            java.net.URI a = new java.net.URI(from), b = new java.net.URI(to);
            if (!"https".equals(b.getScheme()) || b.getUserInfo() != null || b.getHost() == null || a.getHost() == null) return false;
            if (b.getPort() != -1 && b.getPort() != 443) return false;
            return bare(a.getHost()).equals(bare(b.getHost()));
        } catch (Exception e) { return false; }
    }
    private static String bare(String h) { h = h.toLowerCase(); return h.startsWith("www.") ? h.substring(4) : h; }
}
