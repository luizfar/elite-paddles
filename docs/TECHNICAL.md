# How it works

## The three parts

1. **Firmware** (`firmware/paddles.s`). Stock v9 sends nothing for an unassigned paddle. Three edits make it report in SPI value `0x89`: low byte right, high byte left. An assigned paddle behaves as on stock. The file size stays the same.
2. **Driver** (`driver/paddles.s`). Five hooks and one changed constant in `tc_mcu_joystick.ko`. It also asks for `0x89`, and reports `BTN_Z` (left) and `BTN_C` (right). A press or release must be seen in two readings in a row. AYANEO's driver reads the controller only about 10 times a second when nothing is pressed. A held paddle now counts as pressed, as other buttons do.
3. **App** (`app/`, `root/paddles.sh`, `native/tool.c`). The screen only shows what the script reports. The script does all checks and all work as root.

`native/patches.h` stores both changes as "copy this part of your own file, then insert these bytes of ours". It holds 352 new bytes for the driver and 132 for the firmware. The tool accepts only originals with a known SHA-256, and checks the SHA-256 of what it made.

## Safety rules when flashing

- Nothing is sent until the controller's own update mode message has been seen.
- The last checks run after that: screen on, AYANEO's apps stopped, nobody else on the port, battery at 60% or more.
- Every one of the 1,011 blocks must be acknowledged exactly. Nothing is resent.
- If writing stops halfway, the chip is left in update mode, because the firmware in it would be incomplete.
- A mark is saved before the first block and removed only after the controller starts normally. While it is there, the app offers only a new flash.

## Safety rules at startup

- The driver is loaded only on the exact Android build, kernel and AYANEO driver this was made for.
- A mark is saved before the driver is swapped, and removed after it has run for 20 seconds. If the mark is still there at the next start, AYANEO's driver is left alone.
- If the new driver does not work, AYANEO's is put back.

## What was tested

On one Elite, build `01.00_20260320_private_user`, with app 3.1: stock flashed over the paddles firmware, a restart, the paddles firmware flashed over stock, and another restart. All buttons, both sticks and both triggers were recorded on both firmwares, and both paddles on the paddles firmware.

Version 3.2 only changes the wording of messages. The flasher inside it is the same file.

**Not tested on a real device:** repairing an interrupted flash, any other Elite, and starting from v8 with this app.

## Build and test

This was only built on an Apple Silicon Mac. You need clang, Python 3, Java 17, and Android build tools 35 and platform 35. Put your own copies of AYANEO's files in a folder outside the project: `stock.bin` (v9), `v8.bin` and `stock.ko` (the driver from the supported build).

```bash
# the app
JAVA_HOME=... BUILD_TOOLS=... PLATFORM=... KEY=key.pem CERT=cert.pem ./build.sh

# the two changes, from source
python3 -I driver/build_driver.py FILES/stock.ko patched.ko
python3 -I firmware/simulate.py FILES/stock.bin patched.bin
python3 -I tools/make_patches.py FILES/stock.ko patched.ko FILES/stock.bin patched.bin FILES/v8.bin > native/patches.h

# the driver simulation
clang -O1 -w -o harness driver/harness.c && ./harness FILES/stock.ko patched.ko

# the flasher and the script, against a simulated Elite
clang -DHOST -O2 -o tool_host native/tool.c
python3 -I tests/test_tool.py ./tool_host FILES
python3 -I tests/test_paddles.py ./tool_host FILES
```

`tests/ViewTest.java` checks what the app's screen says in each state.
