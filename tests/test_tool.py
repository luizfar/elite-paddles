"""Simulated controller chip with its own flash memory: checks results, every byte sent and what ends up stored."""
import hashlib,pathlib,random,socket,subprocess,sys,tempfile,threading,time
from concurrent.futures import ThreadPoolExecutor
here=pathlib.Path(__file__).parent; TOOL=sys.argv[1]; FILES=pathlib.Path(sys.argv[2]);     # a folder with stock.bin (v9), stock-v10.bin, stock.ko, stock-0409.ko and v8.bin, not part of the project
BOOT=b'firmware updata mode runing'; NORMAL=b'osKernel Start...\r\n'
tmp=pathlib.Path(tempfile.mkdtemp())
def make(what,src,name): return subprocess.run([TOOL,'make',what,str(src),str(tmp/name)],capture_output=True,text=True)
make('firmware',FILES/'stock.bin','patched.bin'); STOCK=(FILES/'stock.bin').read_bytes(); (tmp/'stock.bin').write_bytes(STOCK)
PATCHED,PREV=(tmp/'patched.bin').read_bytes(),bytes(b^0x5a for b in STOCK)     # PREV: whatever was on the chip before
make('firmware',FILES/'stock-v10.bin','patched10.bin'); STOCK10=(FILES/'stock-v10.bin').read_bytes(); (tmp/'stock10.bin').write_bytes(STOCK10); PATCHED10=(tmp/'patched10.bin').read_bytes()
GOOD=(PATCHED,STOCK,PREV,PATCHED10,STOCK10); N=1011
class Chip:
    """Runs its firmware only if it is one of the complete images, like a real chip would need."""
    def __init__(s,mem=PREV): s.mem=bytearray(mem); s.log=[]; s.bad=0
    def session(s,sock,at=None,fault=None,hello=BOOT,go=None):
        f=sock.makefile('rb'); s.log=[]
        try:
            if hello: sock.sendall(b'\xff\x00'*300+hello)
            if fault=='early': time.sleep(.05); sock.sendall(NORMAL)
            while True:
                p=f.read(64)
                if len(p)<64: return
                s.log.append(p); kind=p[3]
                if kind==3:
                    if fault=='noquit': continue
                    sock.sendall(NORMAL if bytes(s.mem) in GOOD else b''); continue
                i,n=p[4]|p[5]<<8,p[2]
                if kind!=2 or sum(p[6:6+n])&0xffff!=p[0]|p[1]<<8 or any(p[6+n:]): s.bad+=1
                if i==0: s.mem[:]=b'\xff'*len(s.mem)          # erased when the first block arrives
                hit=i==at
                if hit and fault=='die': return sock.shutdown(socket.SHUT_RDWR)
                s.mem[58*i:58*i+n]=p[6:6+n]; a=bytearray(64); a[2:6]=p[2:6]
                if hit and fault=='mute': continue
                if hit and fault=='wrong': a[4]^=1
                if hit and fault=='slow': time.sleep(.6)
                if hit and fault=='banner': a=bytearray((BOOT*3)[:64])
                if hit and fault=='half': sock.sendall(a[:17]); continue
                if hit and fault=='pieces': sock.sendall(a[:17]); time.sleep(.02); sock.sendall(a[17:]); continue
                sock.sendall(a)
        except OSError: pass
def run(chip,which,file=None,allow=True,**k):
    d=pathlib.Path(tempfile.mkdtemp()); a,b=socket.socketpair(); rd,go=d/'ready',d/'go'
    p=subprocess.Popen([TOOL,'flash',which,str(file or tmp/f'{which}.bin'),str(rd),str(go),str(a.fileno()),'1500','200','600','1500','500'],pass_fds=[a.fileno()],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True); a.close()
    t=threading.Thread(target=chip.session,args=(b,),kwargs=k); t.start()
    while p.poll() is None and not rd.exists(): time.sleep(.01)
    if allow and rd.exists(): go.touch()
    out=p.communicate(timeout=60)[0]; t.join(10); b.close(); return p.returncode,out
def case(name,which,code,mem,blocks,quits,start=PREV,**k):
    c=Chip(start); r,out=run(c,which,**k); kinds=[p[3] for p in c.log]; want={'same':start,'patched':PATCHED,'stock':STOCK,'patched10':PATCHED10,'stock10':STOCK10,'broken':None}[mem]
    state=bytes(c.mem)==want if want else bytes(c.mem) not in GOOD
    ok=r==code and state and kinds.count(2)==blocks and kinds.count(3)==quits and not c.bad and len(kinds)==blocks+quits
    return f"{'ok  ' if ok else 'FAIL'} {name}: exit {r}, {kinds.count(2)} blocks, {kinds.count(3)} leave"+('' if ok else f' bad={c.bad} state={state}\n'+out[-600:]),ok
def repair():
    """Stopped halfway, then the stock file through the same route."""
    c=Chip(); r1,_=run(c,'patched',at=500,fault='mute'); broken=bytes(c.mem) not in GOOD; r2,_=run(c,'stock')
    ok=r1==30 and broken and r2==0 and bytes(c.mem)==STOCK; return f"{'ok  ' if ok else 'FAIL'} stopped halfway, then repaired with stock (if the real chip accepts it): {r1}, {r2}",ok
def repair10(which,image):
    """Stopped halfway while going from v9 to v10, then the given file through the same route."""
    c=Chip(PATCHED); r1,_=run(c,'patched',tmp/'patched10.bin',at=500,fault='mute'); broken=bytes(c.mem) not in GOOD; r2,_=run(c,'patched' if 'patched' in which else 'stock',tmp/f'{which}.bin')
    ok=r1==30 and broken and r2==0 and bytes(c.mem)==image; return f"{'ok  ' if ok else 'FAIL'} v10 stopped halfway, then repaired with {which}: {r1}, {r2}",ok
def mk(n,b): (tmp/n).write_bytes(b); return tmp/n
flip=bytearray(PATCHED); flip[30000]^=1; flip10=bytearray(PATCHED10); flip10[30000]^=1; mixed=bytearray(PATCHED10); mixed[0xe4a0]=50      # mixed: v10 with one of v9's stick values
sha=lambda b:hashlib.sha256(b).hexdigest()
def made(name,what,src,want):
    out=name.replace(' ','_'); r=make(what,src,out); f=tmp/out; ok=(r.returncode==0 and sha(f.read_bytes())==want) if want else (r.returncode!=0 and not f.exists()); return f"{'ok  ' if ok else 'FAIL'} {name}"+('' if ok else r.stdout+r.stderr),ok
def bent(src,at,n): b=bytearray(pathlib.Path(src).read_bytes()); b[at]^=1; return mk(n,bytes(b))
KO=FILES/'stock.ko'; K9=FILES/'stock-0409.ko'; V8=FILES/'v8.bin'
def fuzz():
    """Any single changed bit in an original must be refused."""
    rng=random.Random(3); bad=0
    for k in range(60):
        for what,src in (('firmware',FILES/'stock.bin'),('firmware',FILES/'stock-v10.bin'),('driver',KO),('driver',K9)):
            r=make(what,bent(src,rng.randrange(src.stat().st_size),f'z{k}{src.name}'),f'zo{k}{src.name}'); bad+=r.returncode==0 or (tmp/f'zo{k}{src.name}').exists()
    return f"{'ok  ' if not bad else 'FAIL'} 240 damaged originals refused",not bad
C=[lambda:made('make driver 0409','driver',K9,'4495fb96b53aba0f77e7dce8d84017851ba7be2e5f8ed45a9b727ed17a56a200'),lambda:made('make driver','driver',KO,'84e029de1d4b1483a109e9909f718871f91105277063bd4e45f2752056307afe'),lambda:made('make firmware','firmware',FILES/'stock.bin','4a360fec0fd5673ed8b0b84f687c18ce5a898cab6f0abaa973873d97ab876c94'),
lambda:made('make firmware v10','firmware',FILES/'stock-v10.bin','34b21c76f5055f02d82aa2491edca8e5c64b44382d4891adcf8c59f4f9e5ab69'),lambda:made('patched v10 given as original','firmware',tmp/'patched10.bin',None),
lambda:made('v8 given as v9','firmware',V8,None),lambda:made('patched given as original','firmware',tmp/'patched.bin',None),lambda:made('driver given as firmware','firmware',KO,None),lambda:made('firmware given as driver','driver',FILES/'stock.bin',None),lambda:made('missing file','driver',tmp/'none',None),fuzz,
lambda:case('patched, clean','patched',0,'patched',N,1),lambda:case('stock, clean','stock',0,'stock',N,1),
lambda:case('slow answer while erasing','patched',0,'patched',N,1,at=0,fault='slow'),lambda:case('answer in pieces','patched',0,'patched',N,1,at=77,fault='pieces'),
lambda:case('not allowed to write','patched',20,'same',0,1,allow=False),lambda:case('not allowed and chip stays','patched',21,'same',0,1,allow=False,fault='noquit'),
lambda:case('one bit changed in file','patched',2,'same',0,0,file=mk('a',bytes(flip))),lambda:case('file too short','patched',2,'same',0,0,file=mk('b',PATCHED[:-1])),
lambda:case('file too long','stock',2,'same',0,0,file=mk('c',STOCK+b'\0')),lambda:case('stock given as patched','patched',2,'same',0,0,file=tmp/'stock.bin'),
lambda:case('no message','patched',10,'same',0,0,hello=b''),lambda:case('normal start','patched',11,'same',0,0,hello=NORMAL),
lambda:case('chip leaves by itself','patched',13,'same',0,0,fault='early'),lambda:case('no answer to first block','patched',30,'broken',1,0,at=0,fault='mute'),
lambda:case('no answer halfway','patched',30,'broken',501,0,at=500,fault='mute'),lambda:case('wrong answer','patched',30,'broken',9,0,at=8,fault='wrong'),
lambda:case('half an answer','patched',30,'broken',9,0,at=8,fault='half'),lambda:case('chip restarts halfway','patched',30,'broken',301,0,at=300,fault='banner'),
lambda:case('connection lost halfway','patched',30,'broken',301,0,at=300,fault='die'),lambda:case('no normal start at the end','patched',31,'patched',N,1,fault='noquit'),repair,
lambda:case('v10 over patched v9','patched',0,'patched10',N,1,start=PATCHED,file=tmp/'patched10.bin'),lambda:case('v10 over stock v10','patched',0,'patched10',N,1,start=STOCK10,file=tmp/'patched10.bin'),lambda:case('v9 over stock v10','patched',0,'patched',N,1,start=STOCK10),
lambda:case('undo to stock v10','stock',0,'stock10',N,1,start=PATCHED10,file=tmp/'stock10.bin'),lambda:case('v10, one bit changed','patched',2,'same',0,0,file=mk('d',bytes(flip10))),lambda:case('v10 mixed with v9','patched',2,'same',0,0,file=mk('e',bytes(mixed))),
lambda:case('stock v10 given as patched','patched',2,'same',0,0,file=tmp/'stock10.bin'),lambda:case('patched v10 given as stock','stock',2,'same',0,0,file=tmp/'patched10.bin'),
lambda:repair10('patched10',PATCHED10),lambda:repair10('stock10',STOCK10),lambda:repair10('stock',STOCK)]
with ThreadPoolExecutor(6) as e: R=list(e.map(lambda f:f(),C))
print('\n'.join(r for r,_ in R)); n=sum(o for _,o in R); print(n,'of',len(R),'passed'); sys.exit(n!=len(R))
