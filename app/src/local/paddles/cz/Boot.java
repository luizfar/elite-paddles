package local.paddles.cz;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** After a restart: loads the driver if the paddles were set up. Never flashes anything. */
public final class Boot extends BroadcastReceiver {
    @Override public void onReceive(Context c, Intent i) {
        if (!Intent.ACTION_BOOT_COMPLETED.equals(i.getAction())) return;
        PendingResult r = goAsync();
        new Thread(() -> { try { Root.run(c, "boot"); } finally { r.finish(); } }).start();
    }
}
