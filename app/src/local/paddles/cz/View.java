package local.paddles.cz;

import java.util.Map;

/** Decides what the screen says and which buttons work. Plain Java, so it can be tested on a computer. */
final class View {
    String title = "", text = "", bad = "";
    boolean choose, flash, start, undo, poll;
    String flashLabel = "Flash the paddles firmware", chooseLabel = "Choose AYANEO's original firmware file", version = "";

    static final String STEPS =
        "Read all five first, because the screen will be off.\n\n1. Press Power to turn the screen off.\n2. Wait 10 seconds.\n3. Hold the front button by the left stick for 2 seconds.\n"
        + "4. Keep holding it and press Power once. The screen should come on.\n5. Hold for 3 more seconds, then let go.\n\n"
        + "Then don't touch anything for two minutes, even if the controls seem dead. This app opens again when it is done.";

    static View of(Map<String, String> s, String raw) {
        View v = new View();
        String step = s.get("STEP"), end = s.get("END");
        if (s.containsKey("problem")) { v.title = "Not supported"; v.text = s.get("problem") + ".\nNothing was changed."; return v; }
        if (!s.containsKey("state")) { v.title = "Something went wrong"; v.text = raw.isEmpty() ? "No answer from xsu" : raw; return v; }
        boolean busy = s.containsKey("busy"), repair = s.containsKey("repair"), file = "yes".equals(s.get("file")), on = "on".equals(s.get("state"));
        if (busy) {
            v.poll = true;
            if ("turn the screen off".equals(step)) { v.title = "Do these steps now"; v.text = STEPS; }
            else if ("listening".equals(step)) { v.title = "Waiting for update mode"; v.text = "If you missed a step, just wait. Nothing is written unless update mode is reached."; }
            else if ("writing".equals(step)) { v.title = "Writing, do not touch the Pocket FIT Elite"; v.text = "This takes about 35 seconds. Do not press Power, unplug it or restart it."; }
            else { v.title = "Working"; v.text = "Wait a moment. The screen may go dark for 2 seconds."; }
            return v;
        }
        v.choose = !file;
        if (file) { v.version = s.getOrDefault("version", "9"); v.chooseLabel = "Choose another firmware file"; }
        String chosen = "Chosen firmware file: version " + v.version + ".";
        if (end != null && end.startsWith("FAILED ")) v.bad = end.substring(7) + ".";
        if (repair) {
            v.title = "The controller needs repair";
            v.text = "The last flash did not finish. Keep the Pocket FIT Elite on and charging, and flash again. The touch screen still works.";
            v.flash = v.undo = file; v.flashLabel = "Flash again"; return v;
        }
        if (s.containsKey("stuck")) {
            v.title = "The controller is not answering"; v.choose = false;
            v.text = "It may still be in update mode. Turn the screen off with Power, wait 10 seconds, and turn it on again without holding any other button. If that does not help, restart the Pocket FIT Elite.";
            return v;
        }
        v.choose = true;
        if (on) {
            v.undo = file; v.flash = file; v.flashLabel = "Flash the paddles firmware again";
            if ("on".equals(s.get("paddles"))) { v.title = "Paddles on"; v.text = "Left = Z, right = C."; }
            else {
                v.title = "Paddles are set up, but not running"; v.start = true;
                v.text = s.containsKey("crashed") ? "The last start did not finish, so AYANEO's driver was left alone." : "Start them now, or restart the Pocket FIT Elite.";
            }
            v.text += "\n\n" + (file ? chosen : "To be able to undo, choose AYANEO's original firmware file, version 9 or 10.");
            return v;
        }
        v.flash = file; v.undo = false;
        v.title = file ? "Ready to flash" : "Choose the firmware file";
        v.text = file ? chosen + " It was checked, and the patched one was made from it."
                      : "You need AYANEO's original controller firmware for the Pocket FIT Elite, version 9 or 10 (for example KPFE_KR02_v9.bin). It is not included here.";
        if ("off".equals(s.get("state"))) v.text = "AYANEO's original firmware is on the controller. Restart the Pocket FIT Elite to finish undoing.\n\n" + v.text;
        return v;
    }
}
