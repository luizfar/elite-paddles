# How it works

## The three parts

1. **Firmware** (`firmware/paddles.s`). Stock v9 and v10 send nothing for an unassigned paddle. Three edits make it report in SPI value `0x89`: low byte right, high byte left. An assigned paddle behaves as on stock. The file size stays the same. v10 differs from v9 in three bytes, none of them code: the version number, and the margin of one stick's end of travel, 100 instead of 50 on both axes. The same edits fit both.
2. **Driver** (`driver/paddles.s`). Five hooks and one changed constant in `tc_mcu_joystick.ko`. It also asks for `0x89`, and reports `BTN_Z` (left) and `BTN_C` (right). A press or release must be seen in two readings in a row. AYANEO's driver reads the controller less often when nothing is pressed: about 10 times a second in build `20260320`, about 90 in `20260409`. A held paddle now counts as pressed, as other buttons do.
3. **App** (`app/`, `root/paddles.sh`, `native/tool.c`). The screen only shows what the script reports. The script does all checks and all work as root.

`native/patches.h` stores both changes as "copy this part of your own file, then insert these bytes of ours". It holds 352 and 355 new bytes for the two drivers and 132 for the firmware. The tool accepts only originals with a known SHA-256, and checks the SHA-256 of what it made.

## Safety rules when flashing

- Nothing is sent until the controller's own update mode message has been seen.
- The last checks run after that: screen on, AYANEO's apps stopped, nobody else on the port, battery at 60% or more.
- Every one of the 1,011 blocks must be acknowledged exactly. Nothing is resent.
- If writing stops halfway, the chip is left in update mode, because the firmware in it would be incomplete.
- A mark is saved before the first block and removed only after the controller starts normally. While it is there, the app offers only a new flash.

## Safety rules at startup

- The driver is loaded only on two exact Android builds, each with its own AYANEO driver, and one kernel.
- The app waits for AYANEO mode. If the controller stays in Xbox mode for 20 seconds with the screen on, and the choice saved by AYANEO's settings is AYANEO mode, the app applies it.
- After a restart, AYANEO's root helper can refuse apps for a few seconds. The app tries for about 40 seconds.
- A mark is saved before the driver is swapped, and removed after it has run for 20 seconds. If the mark is still there at the next start, AYANEO's driver is left alone.
- If the new driver does not work, AYANEO's is put back.

## What was tested

On one Elite, build `01.00_20260320_private_user`, with app 3.1: stock flashed over the paddles firmware, a restart, the paddles firmware flashed over stock, and another restart. All buttons, both sticks and both triggers were recorded on both firmwares, and both paddles on the paddles firmware.

Version 3.2 only changes the wording of messages. The flasher inside it is the same file.

Version 3.3 adds build `01.00_20260409_private_user`. On the same Elite, with the paddles firmware already on the controller: the driver loaded, came back by itself after a restart, and the owner checked the controls by hand. They were not recorded this time.

The two AYANEO drivers differ in one function, `mcu_joystick_poll_work_handler`, so the code after it sits 12 bytes earlier.

Version 3.4 adds controller firmware v10. On the same Elite, build `01.00_20260409_private_user`: AYANEO's v10 was installed with AYANEO's settings app, then the paddles v10 was flashed over it with this app. All 1,011 blocks were confirmed, and the owner checked the controls by hand after each step. They were not recorded. After another restart the driver loaded by itself.

**Not tested on a real device:** Undo on build `20260409` or to v10, going back from v10 to v9, repairing an interrupted flash, any other Elite, and starting from v8 with this app.

## Build and test

This was only built on an Apple Silicon Mac. You need clang, Python 3, Java 17, and Android build tools 35 and platform 35. Put your own copies of AYANEO's files in a folder outside the project: `stock.bin` (v9), `stock-v10.bin`, `v8.bin`, `stock.ko` (the driver from build `20260320`) and `stock-0409.ko` (the driver from `20260409`).

```bash
# the app
JAVA_HOME=... BUILD_TOOLS=... PLATFORM=... KEY=key.pem CERT=cert.pem ./build.sh

# the two changes, from source
python3 -I driver/build_driver.py FILES/stock.ko patched.ko
python3 -I driver/build_driver.py FILES/stock-0409.ko patched-0409.ko
python3 -I firmware/simulate.py FILES/stock.bin patched.bin
python3 -I firmware/simulate.py FILES/stock-v10.bin patched-v10.bin
python3 -I tools/make_patches.py FILES/stock.ko patched.ko FILES/stock.bin patched.bin FILES/v8.bin FILES/stock-0409.ko patched-0409.ko FILES/stock-v10.bin patched-v10.bin > native/patches.h

# the driver simulation; the number is where AYANEO's driver stops slowing down
clang -O1 -w -o harness driver/harness.c
./harness FILES/stock.ko patched.ko 100
./harness FILES/stock-0409.ko patched-0409.ko 10

# the flasher and the script, against a simulated Elite
clang -DHOST -O2 -o tool_host native/tool.c
python3 -I tests/test_tool.py ./tool_host FILES
python3 -I tests/test_paddles.py ./tool_host FILES 1/1 20260320 9
python3 -I tests/test_paddles.py ./tool_host FILES 1/1 20260409 10
```

`tests/ViewTest.java` checks what the app's screen says in each state.
