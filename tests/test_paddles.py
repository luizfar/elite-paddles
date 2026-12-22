"""Runs paddles.sh against a fake Elite: startup, importing, flashing and undo. Usage: python3 -I test_paddles.py tool_built_for_this_computer folder_with_stock.ko_stock-0409.ko_stock.bin_stock-v10.bin_v8.bin [part/parts] [Android build, 20260320 or 20260409] [firmware, 9 or 10] [only tests with this in their name]"""
import os,pathlib,shutil,subprocess,sys,tempfile,time
from concurrent.futures import ThreadPoolExecutor
here=pathlib.Path(__file__).resolve().parent; TOOL=pathlib.Path(sys.argv[1]).resolve(); FILES=pathlib.Path(sys.argv[2]).resolve(); A9=sys.argv[4:5]==['20260409']; KO,OTHER=(FILES/x for x in (('stock-0409.ko','stock.ko') if A9 else ('stock.ko','stock-0409.ko'))); BUILD='01.00_%s_private_user'%('20260409' if A9 else '20260320')
FW='10' if sys.argv[5:6]==['10'] else '9'; ORIG={'9':FILES/'stock.bin','10':FILES/'stock-v10.bin'}; NEW,OLD=ORIG[FW],ORIG['9' if FW=='10' else '10']
LIB='''T=@T; R=$T/r; D=$R/sys/bus/spi/devices/spi0.0; has(){ [ -e $T/set.$1 ]; }
input_dev(){ { echo 'N: Name="Xbox Wireless Controller"'; echo 'B: KEY=ffff000000000000 0 0'; echo; [ -z "$1" ] || { echo 'N: Name="AYANEO Controller"'; echo "B: KEY=$1 0 0 0 0"; echo; }; } > $R/proc/bus/input/devices; }
'''
STUB=dict(dmesg='cat $T/dmesg',id='echo $(cat $T/uid)',date='echo now',sync=':',nohup='exec "$@"',setsid='exec "$@"',uname='cat $T/kernel',sha256sum='shasum -a 256 "$1"',
 getprop='[ $1 = ro.product.device ] && cat $T/device || cat $T/build',dumpsys='case $1 in battery) echo "  level: $(cat $T/battery)";; display) [ -e $T/launched ] && f=after || f=screen; echo "  mScreenState=$(cat $T/$f)";; *) echo "  mWakefulness=$(cat $T/awake)";; esac',
 settings='case $1 in get) has notime || cat $T/timeout;; put) echo "$4" >$T/timeout;; delete) echo null >$T/timeout;; esac',
 am='''echo "am $1 $5" >>$T/am; case $1 in force-stop) rm -f $T/run.$4; [ $4 = com.ayaneo.gamewindow ] && rm -f $R/proc/7/fd/3;; startservice) has noback || { touch $T/run.com.ayaneo.gamewindow; ln -sf /dev/ttyHS1 $R/proc/7/fd/3; };; start) case $5 in com.ayaneo*) has noback || touch $T/run.com.ayaneo.settings;; esac;; esac; exit 0''',
 sleep='''[ $1 = 1 ] && [ "$(cat $D/mcu_input_mode)" = 1 ] && { echo MODE >> $T/calls; echo "input_mode=dpad(1)" > $D/mcu_input_mode; }; [ $1 = 0.2 ] && { /bin/sleep 0.02; exit 0; }; n=$(($(cat $T/ticks)+1)); echo $n > $T/ticks; if [ "$n" = "$(cat $T/ready_at)" ]; then echo Awake > $T/awake; echo "input_mode=dpad(1)" > $D/mcu_input_mode; fi; [ "$n" = "$(cat $T/wake_at)" ] && echo Awake > $T/awake; [ $1 = 20 ] && has diedlater && rm -f $D/driver; exit 0''',
 pidof='[ -e $T/run.$1 ] && { echo 7; exit 0; }; [ $1 = libpaddlescz.so ] && [ -s $T/tr ] && p=$(cat $T/tr) && kill -0 $p 2>/dev/null && echo $p',
 rmmod='[ -e $T/launched ] && [ ! -e $T/wrote ] && echo BUG >> $T/calls; echo rmmod >> $T/calls; has norm && exit 1; : > $R/proc/modules; rm -f $D/driver; input_dev; echo none > $T/state',
 insmod='''[ -s $R/proc/modules ] && exit 1; [ -e $R/data/local/tmp/paddles-cz/unfinished ] || echo NOFLAG >> $T/calls
case $1 in */driver.ko) k=cz; has crash && { echo none > $T/state; kill -9 $PPID; exit 1; }; has noins && exit 1;; *) k=stock; has nostock && exit 1;; esac
echo "insmod $k" >> $T/calls; echo "tc_mcu_joystick 1 0" > $R/proc/modules; { [ $k = cz ] && has nobind; } || ln -s x $D/driver; echo $k > $T/state; echo "input_mode=xpad(0)" > $D/mcu_input_mode''',
 input='''echo $2 >> $T/calls; [ $2 = KEYCODE_WAKEUP ] && [ "$(cat $D/mcu_input_mode)" = 1 ] || exit 0; echo "input_mode=dpad(1)" > $D/mcu_input_mode
case $(cat $T/state) in cz) has nopad || { has nocz && input_dev 7fdb000000000000 || input_dev 7fff000000000000; };; stock) input_dev 7fdb000000000000;; esac''')
FAKE='''#!/bin/sh
@LIBcase $1 in flash) ;; *) exec @TOOL "$@";; esac
c=$(cat $T/rc); echo "flash $2" >>$T/calls; case $(@TOOL identify $3) in $2-firmware) v=9;; $2-firmware-10) v=10;; *) exit 2;; esac; echo $v > $T/sent
[ $c = 12 ] || [ $c = 10 ] && { touch $T/launched; exit $c; }
ln -sf /dev/ttyHS1 $R/proc/9/fd/4; has comeback && touch $T/run.com.ayaneo.gamewindow
touch $T/launched $4; n=0; while [ ! -e $5 ] && [ $n -lt 30 ]; do /bin/sleep 0.03; n=$((n+1)); done
rm -f $R/proc/9/fd/4; [ -e $5 ] || exit 20
[ -e $R/data/local/tmp/paddles-cz/repair ] || echo NOMARK >>$T/calls
[ $c = 13 ] && exit 13; echo "$2" > $T/wrote; [ $c = 137 ] && kill -9 $$; [ $c = 999 ] && { kill -9 $PPID; exit 1; }; exit $c'''
class Elite:
    def __init__(s,sh,**o):
        s.sh=sh; s.T=T=pathlib.Path(tempfile.mkdtemp()); s.kid=None; s.keep=False
        for d in ('bin','app','r/vendor_dlkm/lib/modules','r/sys/bus/spi/devices/spi0.0','r/proc/bus/input','r/data/local/tmp/paddles-cz','r/dev','r/proc/7/fd','r/proc/9/fd','r/sys/power'): (T/d).mkdir(parents=True)
        for k,v in dict(uid='0',device='PocketFITElite',build=BUILD,kernel='6.6.82-android15-8-maybe-dirty-4k',ready_at='x',wake_at='x',battery='90',screen='OFF',after='ON',timeout='300000',rc='0').items(): (T/k).write_text(str(o.pop(k,v))+'\n')
        s.late='' if (T/'ready_at').read_text().strip()=='x' else 1
        shutil.copy(OTHER if o.pop('otherko',0) else KO,T/'r/vendor_dlkm/lib/modules/tc_mcu_joystick.ko'); (T/'app/libpaddles.so').write_text((here/'../root/paddles.sh').read_text().replace('sleep ',f'{T}/bin/sleep '));     # ksh has its own sleep
        (T/'app/libtool.so').write_text(FAKE.replace('@LIB',LIB.replace('@T',str(T))).replace('@TOOL',str(TOOL))); (T/'app/libtool.so').chmod(0o755)
        s.S=T/'r/data/local/tmp/paddles-cz'; st=o.pop('state','on'); st and (s.S/'state').write_text(st+'\n'); (T/'r/sys/bus/spi/devices/spi0.0/mcu_key_val').write_text(o.pop('key','key=0')+'\n')
        if o.pop('files',1): shutil.copy(NEW,s.S/'stock.bin'); subprocess.run([TOOL,'make','firmware',NEW,s.S/'patched.bin'],check=True,capture_output=True)
        if not o.pop('noapps',0): [(T/f'run.com.ayaneo.{x}').touch() for x in ('settings','gamewindow')]; (T/'r/proc/7/fd/3').symlink_to('/dev/ttyHS1')
        for f,k in (('r/vendor_dlkm/lib/modules/tc_mcu_joystick.ko','badstock'),):
            if o.pop(k,0): (T/f).open('ab').write(b'x')
        (T/'dmesg').write_text(o.pop('dmesg','[    1.0] mcu_joystick spi0.0: probe ok\n')); (T/'r/proc/uptime').write_text('3081.90 1.0\n')
        if o.get('style'): (T/'r/data/system/aya').mkdir(parents=True); (T/'r/data/system/aya/aya_controller_style_v2.conf').write_text(o.pop('style')); (T/'r/data/system/aya/aya_keyboard_mouse_mode_on.conf').write_text(o.pop('kbm','false'))
        s.asleep=o.pop('asleep',0); s.mode=o.pop('mode',1)
        for n,b in STUB.items(): (T/'bin'/n).write_text('#!/bin/sh\n'+LIB.replace('@T',str(T))+b+'\n'); (T/'bin'/n).chmod(0o755)
        s.boot()
        if o.pop('translator',0):
            code='import time;time.sleep(60)' if not o.pop('stuck',0) else 'import signal,time;signal.signal(15,signal.SIG_IGN);print(1,flush=True);time.sleep(60)'
            s.kid=subprocess.Popen([sys.executable,'-I','-c',code],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL); (T/'tr').write_text(str(s.kid.pid))
            if 'SIG_IGN' in code: s.kid.stdout.readline()
        for k in o: s.set(k)
    def set(s,k,v=True): p=s.T/f'set.{k}'; p.touch() if v else p.unlink(missing_ok=True)
    def boot(s):
        T=s.T; D=T/'r/sys/bus/spi/devices/spi0.0'; (D/'driver').unlink(missing_ok=True); (D/'driver').symlink_to('x')
        (D/'mcu_input_mode').write_text(f'input_mode=x({0 if s.late else s.mode})\n'); (T/'awake').write_text('Asleep' if s.asleep else 'Awake'); (T/'ticks').write_text('0')
        (T/'r/proc/modules').write_text('tc_mcu_joystick 1 0 - Live\n'); (T/'r/proc/bus/input/devices').write_text('N: Name="AYANEO Controller"\nB: KEY=7fdb000000000000 0 0 0 0\n\n'); (T/'state').write_text('stock\n')
        shutil.rmtree(T/'r/dev/.paddles-cz',ignore_errors=True); (T/'calls').write_text('')
    def go(s,*what):
        e={'R':str(s.T/'r'),'PATH':f"{s.T/'bin'}:/usr/bin:/bin"}; log=s.T/'r/data/local/tmp/paddles-cz/log'; s.keep or log.unlink(missing_ok=True)
        # run the detached copy under the same shell
        (s.T/'bin/sh').unlink(missing_ok=True); (s.T/'bin/sh').symlink_to(s.sh)
        p=subprocess.run([s.sh,str(s.T/'app/libpaddles.so'),*map(str,what)],env=e,capture_output=True,text=True,timeout=120); s.rc=p.returncode; s.err=p.stderr
        if (what[0]=='boot' and (s.S/'state').exists() and (s.S/'state').read_text()=='on\n') or 'Starting the' in p.stdout:
            end=time.time()+60
            while time.time()<end and not (log.exists() and 'finished' in log.read_text()): time.sleep(.02)
        fl=s.S/'flash.log'
        if what[0]=='flash' and s.rc==0:
            end=time.time()+60
            while time.time()<end and not (fl.exists() and '\nEND ' in fl.read_text()): time.sleep(.02)
            if 'END OK' in fl.read_text() and what[1]=='patched':
                while time.time()<end and not (log.exists() and 'finished' in log.read_text()): time.sleep(.02)
            time.sleep(.05)
        s.flog=fl.read_text() if fl.exists() else ''
        s.log=log.read_text() if log.exists() else ''; s.out=p.stdout.strip(); return s
    @property
    def calls(s): return (s.T/'calls').read_text().split('\n')[:-1]
    state=property(lambda s:(s.T/'state').read_text().strip()); flag=property(lambda s:(s.T/'r/data/local/tmp/paddles-cz/unfinished').exists()); lock=property(lambda s:(s.T/'r/dev/.paddles-cz').exists())
    def st(s): return (s.S/'state').read_text().strip() if (s.S/'state').exists() else 'none'
    @property
    def repair(s): return (s.S/'repair').exists()
    @property
    def wrote(s): return (s.T/'wrote').read_text().strip() if (s.T/'wrote').exists() else ''
    sent=property(lambda s:(s.T/'sent').read_text().strip() if (s.T/'sent').exists() else '')
    def tidy(s,apps=True,time_='300000'):
        T=s.T; return all((T/f'run.com.ayaneo.{x}').exists() for x in ('settings','gamewindow'))==apps and (T/'timeout').read_text().strip()==time_ and not (s.S/'saved_timeout').exists() and not (s.S/'go').exists() and not s.lock and (not (T/'r/sys/power/wake_lock').exists() or (T/'r/sys/power/wake_unlock').exists()) and 'BUG' not in s.calls and 'NOMARK' not in s.calls
    def ok(s,state,text,flag=False,lock=False): return s.state==state and text in s.log+s.out and s.flag==flag and s.lock==lock and 'NOFLAG' not in s.calls and not s.err
    def end(s):
        if s.kid: s.kid.kill(); s.kid.wait()
        shutil.rmtree(s.T,ignore_errors=True)
SW=['rmmod','insmod cz','KEYCODE_SLEEP','KEYCODE_WAKEUP']; BACK=['rmmod','insmod stock','KEYCODE_SLEEP','KEYCODE_WAKEUP']
def simple(state,text,calls,what='run',flag=False,**o):
    def f(sh):
        e=Elite(sh,**o); e.go(what); r=e.ok(state,text,flag) and e.calls==calls; return e,r
    return f
def crash(sh):
    e=Elite(sh,crash=1); e.go('run'); a=e.flag and e.state=='none'
    e.boot(); e.go('boot'); b=e.ok('stock','did not finish',True) and e.calls==[]           # no second crash, AYANEO's driver untouched
    e.boot(); e.go('boot'); b=b and e.calls==[]; e.set('crash',False); e.go('tap'); return e,a and b and e.ok('cz','OK') and e.calls==SW
def twice(sh):
    e=Elite(sh); e.go('boot'); a=e.ok('cz','OK'); e.go('run'); b=e.ok('cz','already on') and e.calls==SW; e.go('tap'); c=e.out=='Paddles on: left = Z, right = C' and e.calls==SW; e.boot(); e.go('boot'); return e,a and b and c and e.ok('cz','OK') and e.calls==SW
def busy(sh):
    e=Elite(sh); (e.T/'r/dev/.paddles-cz').mkdir(); e.go('run'); a=e.calls==[] and e.lock; e.go('tap'); return e,a and 'Busy' in e.out and e.calls==[]
def failed_once(sh):
    e=Elite(sh,noins=1); e.go('run'); a=e.ok('stock',"AYANEO's driver is back",True); e.boot(); e.go('boot'); return e,a and e.ok('stock','did not finish',True) and e.calls==[]
def translator(sh):
    e=Elite(sh,translator=1)
    import threading; threading.Thread(target=e.kid.wait,daemon=True).start(); e.go('run'); return e,e.ok('cz','OK') and e.calls==SW and e.kid.poll() is not None
def fl(which,want,wrote='',repair=False,state='on',apps=True,before='on',calls=None,time_=None,**o):
    def f(sh):
        e=Elite(sh,state=before,**o); 
        if o.get('timeout'): pass
        if repair=='had': (e.S/'repair').touch()
        e.go('flash',which); r=want in e.out+e.flog and e.wrote==wrote and e.repair==(repair in (True,'still')) and e.st()==state and e.tidy(apps,time_ or '300000') and not e.err; return e,r and (calls is None or [c for c in e.calls if c.startswith(('rmmod','insmod'))]==calls)
    return f
LOAD=['rmmod','insmod cz']
def fixit(sh):       # stopped halfway, controls dead, then flashed again
    e=Elite(sh,rc='30',state='none'); e.go('flash','patched'); a='END FAILED Writing did not finish' in e.flog and e.repair and e.st()=='none' and e.tidy(False)
    e.boot(); e.go('boot'); a=a and 'insmod cz' not in e.calls; e.go('status'); a=a and 'repair=yes' in e.out
    (e.T/'r/sys/bus/spi/devices/spi0.0/mcu_key_val').write_text('key=17743\n'); (e.T/'rc').write_text('0\n'); [(e.T/x).unlink() for x in ('launched','wrote')]; e.go('flash','patched')
    return e,a and 'END OK' in e.flog and not e.repair and e.st()=='on' and e.tidy() and e.state=='cz'
def failagain(sh):   # a repair that does not get into update mode must stay marked
    e=Elite(sh,rc='30'); e.go('flash','stock'); (e.T/'rc').write_text('10\n'); [(e.T/x).unlink() for x in ('launched','wrote')]; e.go('flash','stock'); return e,'did not enter update mode' in e.flog and e.repair and e.tidy(False)
def cut(sh):         # the script itself dies while the chip is being written, then the Elite restarts
    e=Elite(sh,rc='999',state='none'); p=subprocess.Popen([sh,str(e.T/'app/libpaddles.so'),'write','patched'],env={'R':str(e.T/'r'),'PATH':f"{e.T/'bin'}:/usr/bin:/bin"},stdout=subprocess.PIPE,stderr=subprocess.PIPE); p.communicate(timeout=60)
    a=e.repair and (e.S/'saved_timeout').exists() and e.wrote=='patched'; e.boot(); e.go('boot'); return e,a and (e.T/'timeout').read_text()=='300000\n' and not (e.S/'saved_timeout').exists() and e.repair and 'insmod cz' not in e.calls
def undo(sh):        # back to stock: the driver must stay off after the next restart
    e=Elite(sh); e.go('flash','stock'); a='END OK' in e.flog and e.st()=='off' and e.wrote=='stock' and e.tidy(); e.boot(); e.go('boot'); time.sleep(.1); b=e.calls==[]; e.go('tap'); return e,a and b and 'not set up' in e.out and e.calls==[]
def fresh(sh):       # just installed: nothing happens at startup, then import, flash and it works after a restart
    e=Elite(sh,state=None,files=0); e.go('boot'); time.sleep(.1); a=e.calls==[] and not list(e.S.iterdir()); e.go('status'); a=a and 'state=none' in e.out and 'file=no' in e.out and 'paddles=off' in e.out and not list(e.S.iterdir())
    e.go('flash','patched'); a=a and "Choose AYANEO's original" in e.out and e.wrote==''; e.go('import',NEW); a=a and e.out=='OK'; e.go('status'); a=a and 'file=yes' in e.out and 'version='+FW in e.out.split()
    e.go('flash','patched'); a=a and e.state=='cz' and e.st()=='on' and e.sent==FW; e.go('status'); a=a and 'paddles=on' in e.out and 'END=OK' in e.out and 'busy' not in e.out; e.boot(); e.go('boot'); return e,a and e.state=='cz' and not e.err
def imp(src,want):
    def f(sh):
        e=Elite(sh,files=0); q=src if isinstance(src,pathlib.Path) else e.T/'f'; 
        if q!=src: q.write_bytes(src)
        e.go('import',q); return e,e.rc==1 and want in e.out and not (e.S/'stock.bin').exists() and not (e.S/'patched.bin').exists()
    return f
def moved(sh):       # updating from app 2.x keeps working without setting up again
    e=Elite(sh,state=None); (e.S/'log').write_text('driver running\nOK\nfinished\n'); e.keep=True; e.go('status'); a='state=on' in e.out; e.go('run'); return e,a and e.state=='cz' and e.st()=='on'
def nofile(sh):
    e=Elite(sh); (e.S/'patched.bin').write_bytes(b'x'); e.go('flash','patched'); return e,'patched firmware is missing' in e.out and e.wrote=='' and e.tidy()
def busyflash(sh):
    e=Elite(sh); (e.T/'r/dev/.paddles-cz').mkdir(); e.go('flash','patched'); return e,'Busy' in e.out and e.calls==[] and e.wrote==''
def switch(sh):      # paddles on, then the other version is chosen, flashed and undone
    e=Elite(sh); o='9' if FW=='10' else '10'; e.go('import',OLD); a=e.out=='OK' and e.wrote=='' and e.st()=='on'; e.go('status'); a=a and 'version='+o in e.out.split() and 'file=yes' in e.out
    e.go('flash','patched'); a=a and 'END OK' in e.flog and e.sent==o and e.st()=='on' and e.tidy(); [(e.T/x).unlink() for x in ('launched','wrote')]
    e.go('flash','stock'); return e,a and 'END OK' in e.flog and e.sent==o and e.st()=='off' and e.tidy()
def keepold(sh):     # a wrong file must not replace the right ones
    e=Elite(sh); old=[(e.S/x).read_bytes() for x in ('stock.bin','patched.bin')]; r=True
    for b in (bytes(P9),b'hello',(FILES/'v8.bin').read_bytes(),old[1]): (e.T/'f').write_bytes(b); e.go('import',e.T/'f'); r=r and e.rc==1
    e.go('status'); return e,r and [(e.S/x).read_bytes() for x in ('stock.bin','patched.bin')]==old and 'file=yes' in e.out and not list(e.S.glob('*.new'))
def mismatch(sh):    # an import cut off between the two files: v9 and v10 mixed
    e=Elite(sh); shutil.copy(OLD,e.S/'stock.bin'); e.go('status'); a='file=no' in e.out and 'version=' not in e.out; e.go('flash','patched'); a=a and 'patched firmware is missing' in e.out and e.wrote==''; e.go('import',OLD); e.go('status'); return e,a and 'file=yes' in e.out
def busyimport(sh):
    e=Elite(sh); (e.T/'r/dev/.paddles-cz').mkdir(); e.go('import',OLD); return e,'Busy' in e.out and (e.S/'stock.bin').read_bytes()==NEW.read_bytes()
P9=bytearray(NEW.read_bytes()); P9[9]^=1
def dm(*n): return ''.join(f'[ {x}] mcu_joystick spi0.0: '+('Head check failed: 0x0000\n' if x>0 else 'ok\n').replace('-','') for x in n)
def stuck(text,want):
    def f(sh): e=Elite(sh,dmesg=text); e.go('status'); return e,('stuck=yes' in e.out)==want and 'state=on' in e.out and not e.err
    return f
F=[('chip not answering',stuck(dm(3081.1,3081.2,3081.3,3081.4,3081.5),True)),('one failure is not stuck',stuck(dm(-3080.1,-3080.2,-3080.3,-3080.4,3081.5),False)),('old failures are not stuck',stuck(dm(3001.1,3001.2,3001.3,3001.4,3001.5),False)),('no driver messages',stuck('',False)),('log noise in between',stuck(dm(3081.1,3081.2,3081.3,3081.4,3081.5)+'[ 3081.6] audit: denied comm="libtool.so" name="tc_mcu_joystick.ko"\n'*3,True)),
('first setup from nothing',fresh),('flash patched, new user',fl('patched','END OK','patched',before='none',calls=LOAD)),('flash patched again with paddles on',fl('patched','END OK','patched')),('undo',undo),('update from app 2.x',moved),
('stopped halfway, restarted, repaired',fixit),('repair fails to start, stays marked',failagain),('script dies while writing, restart',cut),('repair with no apps and dead controls',fl('stock','END OK','stock',repair='had',state='off',noapps=1,key='key=17743')),
('no normal start',fl('patched','Writing did not finish','patched',True,'none',False,'none',rc='31')),('tool killed while writing',fl('patched','Stopped while writing','patched',True,'none',False,'none',rc='137')),
('no update mode',fl('patched','did not enter update mode',rc='10')),('port error',fl('patched','controller port',rc='12')),('chip leaves before writing',fl('patched','started normally',rc='13')),
('screen never turned off',fl('patched','screen was not turned off',screen='ON')),('screen still off in update mode',fl('patched','screen did not come on',after='OFF')),('AYANEO app comes back',fl('patched','app came back',comeback=1)),
('timeout never set',fl('patched','END OK','patched',timeout='null',time_='null')),('timeout unreadable',fl('patched','Cannot read the screen timeout',notime=1)),('low battery',fl('patched','Charge the battery',battery='59')),('button held',fl('patched','Let go',key='key=1')),
('AYANEO app not running',fl('patched','Open it once',apps=False,noapps=1)),('wrong Android',fl('patched',"not supported: x",build='x')),('wrong device, flash',fl('patched','not a Pocket FIT Elite',device='PocketFIT')),('other driver, flash',fl('patched','not the version',badstock=1)),('not root, flash',fl('patched','No root',uid=2000)),
('patched file missing',nofile),('flash while busy',busyflash),('choose the other version, flash, undo',switch),('wrong file keeps the right one',keepold),('v9 and v10 files mixed',mismatch),('choosing a file while busy',busyimport),('import v8',imp(FILES/'v8.bin','This is v8')),('import damaged file',imp(bytes(P9),'not AYANEO')),('import something else',imp(b'hello','not AYANEO')),('import nothing',imp(pathlib.Path('/nonexistent'),'not AYANEO'))]
UPD='not the version'; NB='This Android version is not supported'; C=[('restart',simple('cz','OK',SW,'boot')),('opened by hand',simple('cz','Starting the paddles',SW,'tap')),('controller ready late',simple('cz','OK',SW,'boot',ready_at=40,asleep=1)),
('screen stays off',simple('stock','not ready',[],asleep=1)),('saved AYANEO mode not applied',simple('cz','applying the saved',['MODE',*SW],'boot',mode=0,style='5505000000000000')),('same, screen on later',simple('cz','applying the saved',['MODE',*SW],'boot',mode=0,style='5505000000000000',asleep=1,wake_at=40)),('AYANEO app applies it in time',simple('cz','OK',SW,'boot',ready_at=15,style='5505000000000000')),('owner chose Xbox mode',simple('stock',"not ready: mode '0'",[],mode=0,style='5505010000000000')),('no saved choice',simple('stock',"not ready: mode '0'",[],mode=0)),('keyboard mode on',simple('stock',"not ready: mode '0'",[],mode=0,style='5505000000000000',kbm='true')),('saved choice but screen off',simple('stock','not ready',[],mode=0,asleep=1,style='5505000000000000')),('other controller mode',simple('stock',"not ready: mode '2'",[],mode=2)),('started, opened, restarted again',twice),('two at once',busy),('crash, two restarts, then opened',crash),('clean failure is not repeated at restart',failed_once),
('old background program running',translator),('old background program stuck',simple('stock','did not stop',[],translator=1,stuck=1)),
('new driver refused',simple('stock',"AYANEO's driver is back",['rmmod',*BACK[1:]],flag=True,noins=1)),('new driver does not attach',simple('stock',"AYANEO's driver is back",['rmmod','insmod cz',*BACK],flag=True,nobind=1)),
('controller does not come back',simple('stock',"AYANEO's driver is back",SW+BACK,flag=True,nopad=1)),('no C and Z after loading',simple('stock',"AYANEO's driver is back",SW+BACK,flag=True,nocz=1)),
('both drivers refused',simple('none','Restart the Pocket FIT Elite',['rmmod','rmmod'][:1],flag=True,noins=1,nostock=1)),('cannot unload',simple('stock','Nothing changed',['rmmod'],norm=1)),('driver drops out later',simple('cz','did not stay',SW,flag=True,diedlater=1)),
('AYANEO driver updated',simple('stock',UPD,[],badstock=1)),('driver from the other Android build',simple('stock',UPD,[],otherko=1)),('Android build updated',simple('stock',NB,[],build='01.00_20270101_private_user')),('kernel updated',simple('stock',NB,[],kernel='6.6.99')),('opened after an update',simple('stock',NB,[],'tap',build='x')),
('wrong device',simple('stock','not a Pocket FIT Elite',[],device='PocketFIT')),('no root',simple('stock','No root',[],uid=2000))]
def one(a):
    sh,(n,f)=a
    try: e,r=f(sh); t='' if r else f'\n   state={e.state} flag={e.flag} lock={e.lock} calls={e.calls}\n   out={e.out!r} err={e.err!r} log={e.log!r}'; e.end()
    except Exception as x: r,t=False,f' {type(x).__name__}: {x}'
    return r,f"{'ok  ' if r else 'FAIL'} {pathlib.Path(sh).name:4} {n}{t}"
SH=[s for s in ('/bin/dash','/bin/ksh','/bin/bash') if os.path.exists(s)]
J=[(s,c) for s in SH for c in C+F if len(sys.argv)<7 or sys.argv[6] in c[0]]; a,b=map(int,(sys.argv[3] if len(sys.argv)>3 else '1/1').split('/')); J=J[a-1::b]
with ThreadPoolExecutor(4) as p: L=list(p.map(one,J))
for r,t in L:
    if not r or '-v' in sys.argv: print(t)
print(sum(r for r,_ in L),'of',len(L),'passed in',len(SH),'shells'); sys.exit(not all(r for r,_ in L))
