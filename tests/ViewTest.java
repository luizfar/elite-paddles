package local.paddles.cz;

/** Checks what the screen says and offers for each state. */
public class ViewTest {
    static int n, bad;
    static void t(String name, String status, String title, String buttons, String text) {
        View v = View.of(Root.parse(status), status); n++;
        String b = (v.choose ? "C" : "") + (v.flash ? "F" : "") + (v.start ? "S" : "") + (v.undo ? "U" : "") + (v.poll ? "p" : "");
        if (!v.title.equals(title) || !b.equals(buttons) || !(v.text + v.bad + v.chooseLabel).contains(text)) { bad++; System.out.println("FAIL " + name + ": " + v.title + " [" + b + "] " + v.text + " | " + v.bad); }
    }
    public static void main(String[] a) {
        t("no root helper", "Cannot use AYANEO's root helper (xsu): x", "Something went wrong", "", "xsu");
        t("silence", "", "Something went wrong", "", "No answer");
        t("other Android", "problem=This Android version is not supported: 01.00_20270101_private_user\nandroid=x\nstate=none\nfile=no", "Not supported", "", "20270101");
        t("not supported hides everything", "problem=No root access\nstate=on\nfile=yes\nrepair=yes", "Not supported", "", "No root");
        t("new", "state=none\npaddles=off\nfile=no", "Choose the firmware file", "C", "version 9 or 10");
        t("new, button", "state=none\npaddles=off\nfile=no", "Choose the firmware file", "C", "Choose AYANEO's original firmware file");
        t("file ready, v10", "state=none\npaddles=off\nfile=yes\nversion=10", "Ready to flash", "CF", "Chosen firmware file: version 10. It was checked");
        t("on, v10 chosen", "state=on\npaddles=on\nfile=yes\nversion=10", "Paddles on", "CFU", "version 10");
        t("on, other file", "state=on\npaddles=on\nfile=yes\nversion=9", "Paddles on", "CFU", "Choose another firmware file");
        t("file ready", "state=none\npaddles=off\nfile=yes", "Ready to flash", "CF", "checked");
        t("steps", "state=none\nfile=yes\nbusy=yes\nSTEP=turn the screen off", "Do these steps now", "p", "Press Power to turn the screen off");
        t("listening", "state=none\nfile=yes\nbusy=yes\nSTEP=listening", "Waiting for update mode", "p", "Nothing is written unless");
        t("writing", "state=none\nfile=yes\nbusy=yes\nrepair=yes\nSTEP=writing", "Writing, do not touch the Pocket FIT Elite", "p", "Do not press Power");
        t("loading", "state=on\npaddles=off\nfile=yes\nbusy=yes\nEND=OK", "Working", "p", "dark");
        t("on", "state=on\npaddles=on\nfile=yes\nEND=OK", "Paddles on", "CFU", "Left = Z, right = C");
        t("on, from 2.x", "state=on\npaddles=on\nfile=no", "Paddles on", "C", "To be able to undo");
        t("not running", "state=on\npaddles=off\nfile=yes", "Paddles are set up, but not running", "CFSU", "Start them");
        t("crashed", "state=on\npaddles=off\nfile=yes\ncrashed=yes", "Paddles are set up, but not running", "CFSU", "did not finish");
        t("failed safely", "state=none\nfile=yes\nEND=FAILED The screen was not turned off. Nothing was changed", "Ready to flash", "CF", "not turned off");
        t("repair", "state=on\npaddles=off\nfile=yes\nrepair=yes\nEND=FAILED Writing did not finish", "The controller needs repair", "FU", "flash again");
        t("repair without file", "state=on\nfile=no\nrepair=yes", "The controller needs repair", "C", "flash again");
        t("stuck in update mode", "state=on\npaddles=on\nfile=yes\nstuck=yes", "The controller is not answering", "", "wait 10 seconds");
        t("stuck, but needs repair", "state=on\nfile=yes\nrepair=yes\nstuck=yes", "The controller needs repair", "FU", "flash again");
        t("undone", "state=off\npaddles=on\nfile=yes\nEND=OK", "Ready to flash", "CF", "Restart the Pocket FIT Elite to finish");
        if (!Root.quote("a'b").equals("'a'\\''b'")) { bad++; System.out.println("FAIL quote"); }
        System.out.println((n - bad) + " of " + n + " screens right"); System.exit(bad == 0 ? 0 : 1);
    }
}
