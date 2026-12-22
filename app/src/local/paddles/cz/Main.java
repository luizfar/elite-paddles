package local.paddles.cz;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** The only screen. It asks the script for its state and shows that; it decides nothing about safety itself. */
public final class Main extends Activity {
    private static final int PICK = 1, MAX = 1 << 20;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService work = Executors.newSingleThreadExecutor();
    private final Runnable refresh = this::refresh;
    private TextView title, text, bad;
    private Button choose, flash, start, undo, go;
    private LinearLayout main, ask;
    private TextView askTitle, askText;
    private CheckBox agree;
    private String asking, version = "";
    private boolean visible;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout l = main = column();
        title = label(l, 24); bad = label(l, 16); text = label(l, 16);
        bad.setTextColor(0xffd32f2f);
        choose = button(l, "", () -> startActivityForResult(
            new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), PICK));
        flash = button(l, "", () -> confirm("patched"));
        start = button(l, "Start the paddles", () -> act("tap"));
        undo = button(l, "Undo: flash AYANEO's original firmware", () -> confirm("stock"));
        label(l, 13).setText("Experimental and unofficial. Not made or endorsed by AYANEO.");
        ask = column();
        askTitle = label(ask, 24); askText = label(ask, 16);
        agree = new CheckBox(this);
        agree.setText("I understand that a failed flash can leave the controls dead, and that no repair is guaranteed");
        agree.setOnCheckedChangeListener((x, on) -> go.setEnabled(on));
        ask.addView(agree);
        go = button(ask, "Start", () -> { String w = asking; leave(); act("flash", w); });
        button(ask, "Cancel", this::leave);
        FrameLayout both = new FrameLayout(this);
        both.addView(main); both.addView(ask);
        page();
        ScrollView s = new ScrollView(this);
        s.setFitsSystemWindows(true);
        s.addView(both);
        setContentView(s);
        show(new View());
        title.setText("Checking");
    }

    private LinearLayout column() {
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL);
        int p = (int) (24 * getResources().getDisplayMetrics().density);
        l.setPadding(p, p, p, p);
        return l;
    }

    private TextView label(LinearLayout l, int size) {
        TextView t = new TextView(this);
        t.setTextSize(size);
        t.setPadding(0, 0, 0, 24);
        l.addView(t);
        return t;
    }

    private Button button(LinearLayout l, String name, Runnable r) {
        Button b = new Button(this);
        b.setText(name);
        b.setAllCaps(false);
        b.setOnClickListener(x -> r.run());
        l.addView(b);
        return b;
    }

    @Override protected void onResume() { super.onResume(); visible = true; refresh(); }
    @Override protected void onPause() { visible = false; ui.removeCallbacks(refresh); super.onPause(); }
    @Override protected void onDestroy() { work.shutdown(); super.onDestroy(); }

    private void refresh() {
        ui.removeCallbacks(refresh);
        work.execute(() -> {
            String raw = Root.run(this, "status");
            View v = View.of(Root.parse(raw), raw);
            ui.post(() -> { if (!visible) return; show(v); ui.postDelayed(refresh, v.poll ? 1000 : 5000); });
        });
    }

    private void show(View v) {
        title.setText(v.title); text.setText(v.text); bad.setText(v.bad);
        set(bad, !v.bad.isEmpty()); set(choose, v.choose); set(flash, v.flash); set(start, v.start); set(undo, v.undo);
        flash.setText(v.flashLabel); choose.setText(v.chooseLabel); version = v.version;
    }

    private static void set(android.view.View v, boolean on) { v.setVisibility(on ? android.view.View.VISIBLE : android.view.View.GONE); }

    private void act(String... args) {
        work.execute(() -> {
            String r = Root.run(this, args);
            ui.post(() -> { if (!r.equals("OK") && !isFinishing()) new AlertDialog.Builder(this).setMessage(r).setPositiveButton("OK", null).show(); refresh(); });
        });
    }

    /** Replaces the page with the warning. Nothing starts until the box is ticked and Start is tapped. */
    private void confirm(String which) {
        asking = which;
        boolean p = which.equals("patched");
        askTitle.setText(p ? "Flash the paddles firmware?" : "Flash AYANEO's original firmware?");
        askText.setText("This replaces the controller's firmware with " + (p ? "a patched version " : "AYANEO's version ") + version
            + ", whichever version is on it now. Some owners report random button presses on version 9. Version 10 has the same code, so it may have them too.\n\n"
            + "Plug in the charger and close your games. Leave the screen on: the next steps appear after you tap Start.");
        agree.setChecked(false);
        go.setEnabled(false);
        page();
    }

    private void page() { set(main, asking == null); set(ask, asking != null); }

    private void leave() { asking = null; page(); }

    @Override public void onBackPressed() { if (asking != null) leave(); else super.onBackPressed(); }

    @Override protected void onActivityResult(int code, int result, Intent data) {
        if (code != PICK || result != RESULT_OK || data == null || data.getData() == null) return;
        Uri u = data.getData();
        work.execute(() -> {
            File f = new File(getFilesDir(), "import.bin");
            String r;
            try (InputStream in = getContentResolver().openInputStream(u); FileOutputStream out = new FileOutputStream(f)) {
                byte[] b = new byte[8192];
                int total = 0;
                for (int n; (n = in.read(b)) > 0 && total <= MAX; total += n) out.write(b, 0, n);
                r = null;
            } catch (Exception e) { r = "Cannot read that file: " + e.getMessage(); }
            if (r == null) r = Root.run(this, "import", f.getPath());
            f.delete();
            String m = r.equals("OK") ? "The file is right. The patched firmware is ready." : r;
            ui.post(() -> { if (!isFinishing()) new AlertDialog.Builder(this).setMessage(m).setPositiveButton("OK", null).show(); refresh(); });
        });
    }
}
