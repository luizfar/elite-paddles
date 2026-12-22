# SPDX-License-Identifier: GPL-2.0-only
"""Offline: patch your own stock tc_mcu_joystick.ko. Usage: python3 -I build_driver.py stock.ko out.ko"""
import hashlib,pathlib,struct,subprocess,sys,tempfile
# Android build: end of AYANEO's code, and where our hooks go. The two drivers differ in one function, so later code sits 12 bytes earlier in the newer one.
BUILDS={'f18cf542f06a5e2d3e771cf3e90adc60b81345b311077b709a7650b82493ceca':('01.00_20260320',0x43c4,0),
        '31ef3470afc8c614c29d3e94b80b22fc2726728708a6aeb869f4a678be599ecf':('01.00_20260409',0x43b8,-12)}
here=pathlib.Path(__file__).parent; src=pathlib.Path(sys.argv[1]).read_bytes()
if hashlib.sha256(src).hexdigest() not in BUILDS: sys.exit('Not the driver from Android build 01.00_20260320 or 01.00_20260409')
BUILD,END,D=BUILDS[hashlib.sha256(src).hexdigest()]
def elf(b):
    sh,=struct.unpack_from('<Q',b,40); n,si=struct.unpack_from('<HH',b,60)
    S=[list(struct.unpack_from('<IIQQQQIIQQ',b,sh+64*i)) for i in range(n)]
    name=lambda s:b[S[si][4]+s[0]:b.index(b'\0',S[si][4]+s[0])].decode()
    return sh,S,[name(s) for s in S]
def syms(b,S,N):
    t,st=S[N.index('.symtab')],S[N.index('.strtab')]; r=[]
    for i in range(t[5]//24):
        nm,info,o,shn,val,sz=struct.unpack_from('<IBBHQQ',b,t[4]+24*i); r.append((b[st[4]+nm:b.index(b'\0',st[4]+nm)].decode(),info,shn,val))
    return r
with tempfile.TemporaryDirectory() as d:
    o=pathlib.Path(d)/'cz.o'; subprocess.run(['clang','-target','aarch64-linux-gnu','-c',str(here/'paddles.s'),'-o',str(o)],check=True); ob=o.read_bytes()
_,OS,ON=elf(ob); oy=syms(ob,OS,ON); t=OS[ON.index('.text')]; stub=bytearray(ob[t[4]:t[4]+t[5]]); r=OS[ON.index('.rela.text')]
rel=[struct.unpack_from('<QQq',ob,r[4]+24*i) for i in range(r[5]//24)]
sh,S,N=elf(src); Y=syms(src,S,N); T,B,R=N.index('.text'),N.index('.bss'),next(i for i,s in enumerate(S) if N[i].startswith('.rela.text') and s[7]==N.index('.text'))
base,bss=S[T][5],S[B][5]; assert (base,bss,base%4)==(END,0x30,0)
text=bytearray(src[S[T][4]:S[T][4]+base])
def branch(a,b): d=b-a; assert d%4==0 and abs(d)<1<<27; return struct.pack('<I',0x14000000|(d//4&0x3ffffff))
HOOK={0x2a44+D:('init_cz',0xaa1f03f7),0x27ec+D:('event_cz',0x2a1f03e1),0x1488+D:('ask_cz',0x52901048),0x1560+D:('keep_cz',0x39437668),0xf2c:('poll_cz',0x7855a268)}
BACK={'back_init':0x2a48+D,'back_event':0x27fc+D,'back_ask':0x1490+D,'back_keep':0x1564+D,'back_poll':0xf30}
assert struct.unpack_from('<I',text,0x1458+D)[0]==0x52800123; struct.pack_into('<I',text,0x1458+D,0x52800143)     # 9 values -> 10
relsS=[struct.unpack_from('<QQq',src,S[R][4]+24*i) for i in range(S[R][5]//24)]
for at,(label,was) in HOOK.items():
    assert struct.unpack_from('<I',text,at)[0]==was and all(x[0]!=at for x in relsS)
    text[at:at+4]=branch(at,base+next(y[3] for y in oy if y[0]==label))
bsssym=next(i for i,y in enumerate(Y) if y[1]==3 and y[2]==B); new=[]
for off,info,add in rel:
    name=oy[info>>32][0]; ty=info&0xffffffff
    if name in BACK: assert ty==282 and add==0; stub[off:off+4]=branch(base+off,BACK[name])
    elif name=='cz_state': assert ty in(275,277) and add==0; new.append((base+off,bsssym<<32|ty,bss))
    else:
        i=next(i for i,y in enumerate(Y) if y[0]==name and y[2]==0); assert ty==283 and add==0; new.append((base+off,i<<32|ty,0))
out=bytearray(src)                                   # everything stock stays where it is; new .text and its relocations go at the end
def append(b,align=16):
    while len(out)%align: out.append(0)
    p=len(out); out.extend(b); return p
nt=bytes(text+stub); pt=append(nt); pr=append(src[S[R][4]:S[R][4]+S[R][5]]+b''.join(struct.pack('<QQq',*x) for x in new))
def setsec(i,off=None,size=None):
    if off is not None: struct.pack_into('<Q',out,sh+64*i+24,off)
    struct.pack_into('<Q',out,sh+64*i+32,size)
setsec(T,pt,len(nt)); setsec(R,pr,S[R][5]+24*len(new)); setsec(B,None,bss+4)
pathlib.Path(sys.argv[2]).write_bytes(out)
print(BUILD,'added',len(stub),'bytes of code,',len(new),'relocations;',len(out),'bytes',hashlib.sha256(out).hexdigest())
