#!/system/bin/sh
# Everything Elite Paddles does as root. Started through AYANEO's xsu.
#   status              print what the app shows, change nothing
#   import FILE         keep a copy of the original v9 or v10 firmware and make the patched one from it
#   flash patched|stock check, then guide and flash the controller chip (returns at once, see $S/flash.log)
#   boot                after a restart: load the driver, only if the paddles were set up
#   tap                 load the driver now;    on = the chip is already patched, use the paddles from now on
#   run, write          the work itself, started by the lines above
# R is empty on the Pocket FIT Elite; the tests on the computer point it at a folder of fake files.
R=${R:-}; here=$(cd "$(dirname "$0")" && pwd); me=$here/libpaddles.so; tool=$here/libtool.so
S=$R/data/local/tmp/paddles-cz; log=$S/log; flog=$S/flash.log; flag=$S/unfinished; repair=$S/repair; ko=$S/driver.ko
READY=$S/ready; GO=$S/go; oldtime=$S/saved_timeout; lock=$R/dev/.paddles-cz
stock=$R/vendor_dlkm/lib/modules/tc_mcu_joystick.ko; dev=$R/sys/bus/spi/devices/spi0.0; mode=$dev/mcu_input_mode
AYACONF=$R/data/system/aya; AYA=com.ayaneo.settings; GW=com.ayaneo.gamewindow; APP=local.paddles.cz/.Main
KERNEL=6.6.82-android15-8-maybe-dirty-4k
umask 077
quit(){ echo "$1"; exit $2; }
detach(){ setsid nohup sh "$me" "$@" >/dev/null 2>&1 </dev/null & }
kind(){ "$tool" identify "$1" 2>/dev/null; }
fw(){ # prints the version of the saved original file
  case "$(kind $S/stock.bin)" in stock-firmware) echo 9;; stock-firmware-10) echo 10;; *) return 1;; esac; }
pair(){ # the saved patched file was made from the saved original
  case "$(kind $S/stock.bin) $(kind $S/patched.bin)" in 'stock-firmware patched-firmware'|'stock-firmware-10 patched-firmware-10') ;; *) return 1;; esac; }
state(){ if [ -e $S/state ]; then cat $S/state; elif grep -qx OK $log 2>/dev/null; then echo on; else echo none; fi; }   # OK: set up with app 2.x
setstate(){ echo $1 > $S/state.new && mv $S/state.new $S/state && sync; }
level(){ l=$(dumpsys battery | sed -n 's/^ *level: \([0-9]*\).*/\1/p'); echo ${l:-0}; }
# ---- the controller driver
loaded(){ grep -q '^tc_mcu_joystick ' $R/proc/modules; }
bound(){ loaded && [ -L $dev/driver ]; }
getmode(){ sed -n 's/.*(\([0-9]\)).*/\1/p' $mode 2>/dev/null; }
keys(){ sed -n '/Name="AYANEO Controller"/,/^$/s/^B: KEY=\([0-9a-f]*\) .*/\1/p' $R/proc/bus/input/devices; }
pad(){ [ -n "$(keys)" ]; }
on(){ [ "$(keys)" = 7fff000000000000 ]; }              # AYANEO's driver has no C and Z: 7fdb000000000000
awake(){ dumpsys power | grep 'mWakefulness=Awake' >/dev/null; }
forgotten(){ # still in Xbox mode with the screen on, although the owner's saved choice in AYANEO's settings is AYANEO mode
  bound && [ "$(getmode)" = 0 ] && awake && [ "$(cat $AYACONF/aya_controller_style_v2.conf 2>/dev/null)" = 5505000000000000 ] && [ "$(cat $AYACONF/aya_keyboard_mouse_mode_on.conf 2>/dev/null)" != true ]; }
normal(){ bound && [ "$(getmode)" = 1 ] && pad && awake; }
waitfor(){ n=0; until "$@"; do n=$((n+1)); [ $n -ge 50 ] && return 1; sleep 0.1; done; }
put(){ insmod "$1" && waitfor bound; }
wake(){ echo 1 > $mode; input keyevent KEYCODE_SLEEP; sleep 2; input keyevent KEYCODE_WAKEUP; waitfor pad; }
ours(){ # the AYANEO driver that belongs to this Android build
  case "$(getprop ro.build.display.id)" in 01.00_20260320_private_user) echo stock-driver;; 01.00_20260409_private_user) echo stock-driver-0409;; *) return 1;; esac; }
problem(){ # prints why this device cannot be used; fails if there is no reason
  if [ "$(id -u)" != 0 ]; then echo "No root access"
  elif [ "$(getprop ro.product.device)" != PocketFITElite ]; then echo "This is not a Pocket FIT Elite"
  elif ! want=$(ours) || [ "$(uname -r)" != $KERNEL ]; then echo "This Android version is not supported: $(getprop ro.build.display.id)"
  elif [ "$(kind $stock)" != "$want" ]; then echo "AYANEO's controller driver is not the version this was made for"
  else return 1; fi; }
# ---- the controller chip
stuck(){ # the chip stopped answering, for example because it was left in update mode: the last 5 driver messages are failures, the newest under 5 seconds old
  dmesg 2>/dev/null | grep 'mcu_joystick spi0.0:' | tail -5 | awk -v now="$(cut -d. -f1 $R/proc/uptime)" '/Head check failed/{n++} {gsub(/[][]/," "); t=$1} END{exit !(n==5 && now-t<5)}'; }
users(){ ls -l $R/proc/[0-9]*/fd 2>/dev/null | grep -c 'ttyHS1$'; }
alive(){ pidof "$1" >/dev/null 2>&1; }
apps(){ alive $AYA || alive $GW; }
screen(){ dumpsys display 2>/dev/null | grep "^ *mScreenState=$1 *\$" >/dev/null; }
cannotflash(){ # prints why flashing $1 must not start; fails if there is no reason
  problem && return 0
  [ "$(level)" -ge 60 ] || { echo "Charge the battery to 60% first. It is at $(level)%"; return 0; }
  fw >/dev/null || { echo "Choose AYANEO's original firmware file first"; return 0; }
  [ $1 = stock ] || pair || { echo "The patched firmware is missing. Choose the original file again"; return 0; }
  for p in libpaddlescz.so paddles_cz; do alive $p && { echo "An older version of this app is still running. Restart the Pocket FIT Elite"; return 0; }; done
  [ ! -e $oldtime ] || { echo "An earlier attempt was cut off. Restart the Pocket FIT Elite and try again"; return 0; }
  if [ ! -e $repair ]; then                              # a chip that needs repair cannot pass these
    alive $AYA && alive $GW || { echo "AYANEO's settings app is not running. Open it once, then come back"; return 0; }
    [ "$(users)" -ge 1 ] || { echo "Cannot see which program uses the controller's port"; return 0; }
    [ "$(cat $dev/mcu_key_val)" = "key=0" ] || { echo "Let go of all buttons and try again"; return 0; }
  fi; return 1; }
gettime(){ o=$(cat $oldtime 2>/dev/null)                # puts the owner's screen timeout back
  [ -n "$o" ] || { rm -f $oldtime; return 0; }
  if [ "$o" = null ]; then settings delete system screen_off_timeout >/dev/null; else settings put system screen_off_timeout "$o"; fi
  [ "$(settings get system screen_off_timeout)" = "$o" ] && rm -f $oldtime; }
recover(){ [ ! -e $oldtime ] || [ -d $lock ] || gettime; }   # after a flash that was cut off by a restart
paused=0
finish(){ [ $paused = 1 ] || return 0; paused=0; rm -f $READY $GO
  gettime || echo "NOTE screen timeout not restored, it was $o"
  echo paddleflash > $R/sys/power/wake_unlock
  if [ ! -e $repair ]; then
    am startservice --user 0 -n $GW/.service.NotificationService >/dev/null 2>&1
    am start --user 0 -n $AYA/.ui.global.MainActivity >/dev/null 2>&1
    i=0; until alive $AYA && alive $GW && [ "$(users)" -ge 1 ]; do i=$((i+1)); [ $i -lt 10 ] || { echo "NOTE AYANEO's apps did not come back. Restart the Pocket FIT Elite"; break; }; sleep 1; done
  fi
  am start --user 0 -n $APP >/dev/null 2>&1; }
done_(){ finish; rmdir $lock 2>/dev/null; echo "END $1"; }
fail(){ done_ "FAILED $1"; trap - EXIT; exit 1; }
write(){ # $1 = patched or stock
  mkdir $lock 2>/dev/null || exit 0
  exec > $flog 2>&1; echo "BEGIN $1"; trap 'done_ "FAILED stopped unexpectedly"' EXIT; trap '' HUP INT TERM
  why=$(cannotflash $1) && fail "$why"
  rm -f $READY $GO
  settings get system screen_off_timeout > $oldtime; [ -s $oldtime ] || { rm -f $oldtime; fail "Cannot read the screen timeout"; }
  paused=1; settings put system screen_off_timeout 1800000
  [ "$(settings get system screen_off_timeout)" = 1800000 ] || fail "Cannot keep the screen on"
  echo "paddleflash 1800000000000" > $R/sys/power/wake_lock || fail "Cannot keep the Pocket FIT Elite awake"
  am force-stop --user 0 $AYA; am force-stop --user 0 $GW; sleep 1
  [ "$(users)" = 0 ] || fail "The controller's port is still in use. Nothing was changed"
  echo "STEP turn the screen off"
  i=0; n=0; while [ $n -lt 5 ]; do [ $i -lt 600 ] || fail "The screen was not turned off. Nothing was changed"
    if screen OFF; then n=$((n+1)); else n=0; fi; i=$((i+1)); sleep 1; done
  if apps || [ "$(users)" != 0 ]; then fail "An AYANEO app came back. Nothing was changed"; fi
  echo "STEP listening"; "$tool" flash $1 $S/$1.bin $READY $GO & pid=$!
  while [ ! -e $READY ] && kill -0 $pid 2>/dev/null; do sleep 0.2; done
  why=; had=0; [ ! -e $repair ] || had=1
  if [ -e $READY ]; then                                 # in update mode: last checks before anything is written
    if ! screen ON; then why="The screen did not come on"; elif apps; then why="An AYANEO app came back"
    elif [ "$(users)" != 1 ]; then why="Another program uses the controller's port"; elif [ "$(level)" -lt 60 ]; then why="The battery is too low"
    elif ! { : > $repair && sync && [ -e $repair ]; }; then why="Cannot save the safety mark"
    else echo "STEP writing"; : > $GO; fi; fi
  wait $pid; c=$?; echo "exit code $c"
  [ $c -ge 30 ] || [ $had = 1 -a $c != 0 ] || { [ $c -lt 128 ] && rm -f $repair && sync; }
  case $c in
  0) ;;
  30|31) fail "Writing did not finish. The controls will not work until it is repaired. Keep the Pocket FIT Elite on and charging, and flash again";;
  21) fail "The controller is still in update mode. Nothing was written. Restart the Pocket FIT Elite";;
  20) fail "${why:-The write was not allowed}. Nothing was changed";;
  10) fail "The controller did not enter update mode. Nothing was changed";;
  11|13) fail "The controller started normally instead of entering update mode. Nothing was changed";;
  *) if [ -e $repair ]; then fail "Stopped while writing (code $c). Keep the Pocket FIT Elite on and flash again"; else fail "${why:-Could not use the controller port} (code $c). Nothing was changed"; fi;;
  esac
  if [ $1 = patched ]; then setstate on; else setstate off; fi
  trap - EXIT; done_ OK; [ $1 = stock ] || { rm -f $flag; detach run; }; }
case "$1" in
status)
  why=$(problem) && echo "problem=$why"
  [ "$(id -u)" = 0 ] || exit 0
  echo "android=$(getprop ro.build.display.id)"; echo "state=$(state)"; on && echo "paddles=on" || echo "paddles=off"
  if pair; then echo "file=yes"; echo "version=$(fw)"; else echo "file=no"; fi
  [ -e $repair ] && echo "repair=yes"; [ -d $lock ] && echo "busy=yes"; [ -e $flag ] && [ ! -d $lock ] && echo "crashed=yes"
  [ -d $lock ] || { stuck && echo "stuck=yes"; }
  echo "battery=$(level)"; [ -e $flog ] && sed -n -e 's/^STEP /STEP=/p' -e 's/^END /END=/p' $flog | tail -1; tail -2 $log 2>/dev/null | head -1 | sed 's/^/log=/'
  exit 0;;
import)
  why=$(problem) && quit "$why" 1; mkdir -p $S
  [ ! -d $lock ] || quit "Busy. Wait a moment and try again" 1
  k=$(kind "$2"); case "$k" in stock-firmware|stock-firmware-10) ;;
  v8-firmware) quit "This is v8. The paddles need the original v9 or v10 file" 1;;
  patched-firmware*) quit "This file is already patched. Choose AYANEO's original file" 1;;
  *) quit "This is not AYANEO's original v9 or v10 firmware, or it is damaged" 1;; esac
  # the files saved before stay in use until both new ones are complete
  cat "$2" > $S/stock.new && [ "$(kind $S/stock.new)" = "$k" ] || { rm -f $S/stock.new; quit "Cannot save the file" 1; }
  o=$("$tool" make firmware $S/stock.new $S/patched.new) || { rm -f $S/stock.new $S/patched.new; quit "$o" 1; }
  sync; mv $S/stock.new $S/stock.bin && mv $S/patched.new $S/patched.bin && pair || quit "Cannot save the file" 1
  sync; quit OK 0;;
flash)
  case "$2" in patched|stock) ;; *) quit "use flash patched or flash stock" 2;; esac
  [ ! -d $lock ] || quit "Busy. Wait a moment and try again" 1
  recover; why=$(cannotflash $2) && quit "$why" 1
  rm -f $flog; detach write $2; quit OK 0;;
boot) [ "$(id -u)" = 0 ] || exit 0; recover; [ "$(state)" = on ] && detach run; quit STARTED 0;;   # the app tries again until it sees this
on) why=$(problem) && quit "$why" 1; mkdir -p $S; setstate on; quit OK 0;;
tap)
  why=$(problem) && quit "$why" 1
  [ "$(state)" = on ] || quit "The paddles are not set up yet" 1
  [ ! -e $repair ] || quit "The controller needs repair first" 1
  on && quit "Paddles on: left = Z, right = C" 0
  [ ! -d $lock ] || quit "Busy. Wait a moment and try again" 0
  rm -f $flag; detach run; quit "Starting the paddles. The screen goes dark for 2 seconds" 0;;
write) [ "$(id -u)" = 0 ] || exit 1; case "$2" in patched|stock) write $2;; esac; exit 0;;
run) ;;
*) quit "use status, import, flash, boot, tap or on" 2;;
esac
# ---- run: load the driver once, then exit
[ "$(id -u)" = 0 ] || quit "No root access" 1
[ "$(state)" = on ] || quit "The paddles are not set up yet" 1
mkdir $lock 2>/dev/null || exit 0                      # cleared by a restart
trap 'rmdir $lock; echo finished' EXIT; trap '' HUP INT TERM
setstate on; exec > $log 2>&1; date
[ ! -e $repair ] || quit "The controller needs repair first" 1
why=$(problem) && quit "$why" 1
on && quit "already on" 0
[ ! -e $flag ] || quit "The last start did not finish, so AYANEO's driver was left alone. Open the app to try again" 1
"$tool" make driver $stock $ko || quit "Could not make the driver" 1
i=0; k=0; f=0                                          # wait until the controller has been normal for 5 seconds, 10 minutes at most
while [ $k -lt 5 ]; do [ $i -lt 600 ] || quit "The controller was not ready: mode '$(getmode)'" 1
  if normal; then k=$((k+1)); else k=0; fi
  if forgotten; then f=$((f+1)); else f=0; fi            # AYANEO's app sometimes does not apply the choice after a restart: after 20 seconds, do it for it
  [ $f != 20 ] || { echo "applying the saved AYANEO mode"; echo 1 > $mode; }
  i=$((i+1)); sleep 1; done
for t in libpaddlescz.so paddles_cz; do p=$(pidof $t) && kill $p; done
gone(){ ! pidof libpaddlescz.so >/dev/null && ! pidof paddles_cz >/dev/null; }
waitfor gone || quit "The old background program did not stop" 1
: > $flag && sync && [ -e $flag ] || quit "Cannot save the safety mark" 1
rmmod tc_mcu_joystick || { rm -f $flag; quit "Could not unload AYANEO's driver. Nothing changed" 1; }
if put $ko && wake && on; then
  echo "driver running"; sleep 20                      # only a start that stays up counts as good
  bound || quit "the driver did not stay loaded" 1
  rm -f $flag; sync; quit "OK" 0
fi
echo "The new driver did not work. Putting AYANEO's back"; loaded && rmmod tc_mcu_joystick
if put $stock && wake; then quit "AYANEO's driver is back" 3; fi
quit "Restart the Pocket FIT Elite to recover" 3
