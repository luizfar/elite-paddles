# Elite Paddles

Makes the two back paddles of the **KONKR Pocket FIT Elite** work as two extra buttons: **left = Z, right = C**.

On the original firmware, a paddle can only copy a button you already have. This app changes the controller's firmware once, then loads a small addition to the controller driver every time the system boots up. This way, flashing a custom driver is not needed. Nothing keeps running in the background, and the app has no internet permission.

You can still remap the back paddle function to something else using Ayaneo's configuration. But when they aren't mapped to anything, they will behave as Z and C.

> [!WARNING]
> **Experimental. Tested on one Elite only.** Flashing can go wrong. If it is interrupted, the controls may stop working until another flash succeeds, and repairing an interrupted flash has only been simulated, never proven on a real Elite. The touch screen does not depend on the controller. Use this at your own risk.

**[Download the app (version 3.4, APK)](https://github.com/luizfar/elite-paddles/releases/download/v3.4/Elite-Paddles-3.4.apk)** · [Release notes and checksum](https://github.com/luizfar/elite-paddles/releases/tag/v3.4)

Read the next section before you install it.

## Check this first

| | |
|---|---|
| Device | KONKR Pocket FIT **Elite**. Not the G3 or other models. |
| Android build | `01.00_20260320_private_user` or `01.00_20260409_private_user`. Look in Android's Settings, About, Build number. |
| Firmware file | AYANEO's original controller firmware, **v9** or **v10**. It is not included. |
| Battery | 60% or more, with the charger plugged in. |

The app checks the device, the Android build, AYANEO's driver and your file, and refuses any file that is not valid.

1. You must provide the firmware file for the app to patch and flash it (see below how).
2. With the file in hand, you flash the controller firmware. The app will walk you through the process.
3. Once the firmware is flashed, you must keep the app installed as it loads the needed driver patch every time you start/restart your device.

**This application was only tested on my device, using both builds `20260409` and `20260320`.**

**This puts the version you choose on your controller, whichever version is there now.** Some owners report random button presses on v9. The code in v10 is the same, so it may have them too. If you use v8 because of that, don't install this.

**AYANEO's v10 update removes the paddles**, because it replaces our firmware. If AYANEO's settings app offers it, skip it and use this app with a v10 file instead. If you already installed it, this app works from there too.

## Get the firmware file

This project does not include AYANEO's files. Use your own copy of the original v9 or v10 file. A copy of v9 is also kept in [mrdidit's restore project](https://github.com/mrdidit/kpfe-controller-fw-restore/tree/main/updater/KPFE-stock).

Both files are 58,592 bytes, with these SHA-256 values:

```
v9   1a43b810b4a5d19ea6e41c14b2b4b1b734b2959a12b200f38868221dc01ee0fe
v10  66bd67fb0bcd7fbc17b14758b9182722079aa943515f05f17bdaf0fb8ff7912e
```

v10 differs from v9 in the version number and in one setting of one joystick, which should reach full tilt slightly sooner. The paddles work the same way on both.

The app checks this for you.

## Set up

1. Copy/Download the v9 or v10 firmware file to the Pocket Fit Elite.
2. [Download the app](https://github.com/luizfar/elite-paddles/releases/download/v3.4/Elite-Paddles-3.4.apk), install it and open **Elite Paddles**.
3. Tap **Choose AYANEO's original firmware file** and pick the file. The app makes the patched firmware from it.
4. Plug in the charger and close your games.
5. Tap **Flash the paddles firmware**, tick the box and tap **Start**. Leave the screen on.
6. Wait for the page **Do these steps now**. Read all five steps, then follow them:
   1. Press Power to turn the screen off.
   2. Wait 10 seconds.
   3. Hold the front button by the left stick for 2 seconds.
   4. Keep holding it and press Power once. The screen should come on.
   5. Hold for 3 more seconds, then let go.
7. Don't touch anything for two minutes. The app opens again when it is done.

**Don't do the button steps unless the app is showing that page.** They put the controller in update mode, where the controls don't work.

![The page before flashing, with the Start button](docs/flash-page.png)

When it says **Paddles on**, you're done. After each restart the app loads the driver by itself. The screen goes dark for about 2 seconds while it does.

**If a paddle has a button assigned in AYANEO's settings, it sends that button instead of Z or C.** Clear the assignment to get Z or C back.

Z and C are standard Android gamepad buttons, but not every game or emulator lets you assign them.

## Change from v9 to v10

Install the new app over the old one, tap **Choose another firmware file**, pick the v10 file, then tap **Flash the paddles firmware again**. Going back to v9 works the same way.

## Undo

1. Open the app and tap **Undo: flash AYANEO's original firmware**. The steps are the same as above.
2. Restart the console.
3. Uninstall the app if you like.

This puts back the original version you chose, **v9** or **v10**. If you had v8 before, use mrdidit's project to return to it.

**Undo before you update Android to a build that is not listed above.** On an unsupported build this app stops working, and that includes its Undo button.

If AYANEO updates the controller firmware, it replaces ours. Flash the paddles firmware again, but only if the app still supports your Android build.

## If something goes wrong

**The app says nothing was changed.** The old firmware is still there. Fix what the message says and try again.

**The controls don't work and the app says "The controller is not answering".** It is probably still in update mode. Turn the screen off with Power, wait 10 seconds and turn it on again without holding anything else. If that does not help, restart the Elite.

**The app says "The controller needs repair".** The flash was interrupted while writing. Keep the Elite on and charging, use the touch screen, and tap **Flash again**. This repair has only been simulated. If it fails, please don't keep trying: open an issue with what the app says.

**The app says "Paddles are set up, but not running".** Make sure the controller is in its normal AYANEO mode, not Xbox mode, then tap **Start the paddles**. The app only starts them in AYANEO mode. If AYANEO mode is your saved choice but the controller is still in Xbox mode 20 seconds after a restart, the app switches it.

**The driver did not finish starting last time.** The app then leaves AYANEO's driver alone, so the Elite starts normally. Open the app to try again.

## What it changes

- **The controller chip:** 142 bytes of code are rewritten in the firmware, so an unassigned paddle reports its own state.
- **The driver, in memory only:** it reads that state and sends Z and C. AYANEO's driver file is not changed, and a restart without the app brings it back.
- **Files:** a folder at `/data/local/tmp/paddles-cz`. Uninstalling the app does not remove it.

The app gets root through `xsu`, which AYANEO includes in this Android build. More details are in [docs/TECHNICAL.md](docs/TECHNICAL.md).

## Credits and licence

Thanks to slimpdev and mrdidit, see [CREDITS.md](CREDITS.md). The code is MIT, except `driver/`, which is GPL-2.0-only. Not made or endorsed by AYANEO.
