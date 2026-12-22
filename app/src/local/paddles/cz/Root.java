package local.paddles.cz;

import android.content.Context;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.util.LinkedHashMap;
import java.util.Map;

/** Runs paddles.sh as root through AYANEO's xsu. Every check and every change happens in that script. */
final class Root {
    private Root() {}

    /** Arguments are fixed words or paths made by this app. Returns what the script printed. */
    static String run(Context c, String... args) {
        StringBuilder cmd = new StringBuilder("sh ").append(quote(c.getApplicationInfo().nativeLibraryDir + "/libpaddles.so"));
        for (String a : args) cmd.append(' ').append(quote(a));
        try {
            Process p = new ProcessBuilder("/product/bin/xsu", cmd.toString()).redirectErrorStream(true).start();
            p.getOutputStream().close();
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] b = new byte[4096];
            InputStream in = p.getInputStream();
            for (int n; (n = in.read(b)) > 0; ) out.write(b, 0, n);
            p.waitFor();
            return out.toString("UTF-8").trim();
        } catch (Exception e) {
            return "Cannot use AYANEO's root helper (xsu): " + e.getMessage();
        }
    }

    static String quote(String s) { return "'" + s.replace("'", "'\\''") + "'"; }

    /** "name=value" lines; anything else is ignored. */
    static Map<String, String> parse(String text) {
        Map<String, String> m = new LinkedHashMap<>();
        for (String l : text.split("\n")) {
            int i = l.indexOf('=');
            if (i > 0) m.put(l.substring(0, i), l.substring(i + 1).trim());
        }
        return m;
    }
}
