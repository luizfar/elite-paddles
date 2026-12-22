"""Offline. Build the paddle firmware and compare it with the stock one (v9 or v10) in a Thumb simulator. Usage: python3 -I simulate.py stock.bin out.bin"""
import hashlib,pathlib,random,re,struct,subprocess,sys,tempfile
B=0x800c000; stock=pathlib.Path(sys.argv[1]).read_bytes(); sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(stock) in ('1a43b810b4a5d19ea6e41c14b2b4b1b734b2959a12b200f38868221dc01ee0fe','66bd67fb0bcd7fbc17b14758b9182722079aa943515f05f17bdaf0fb8ff7912e')     # v9, v10
T=pathlib.Path(tempfile.mkdtemp()); here=pathlib.Path(__file__).parent; CC=['clang','-target','armv7em-none-eabi','-mcpu=cortex-m4','-mfloat-abi=hard','-c']
def text(o):
    b=o.read_bytes(); sh,=struct.unpack_from('<I',b,32); n,si=struct.unpack_from('<HH',b,48); X=[struct.unpack_from('<10I',b,sh+40*i) for i in range(n)]
    return next(b[s[4]:s[4]+s[5]] for s in X if b[X[si][4]+s[0]:].split(b'\0')[0]==b'.text')
subprocess.run(CC+[str(here/'paddles.s'),'-o',str(T/'p.o')],check=True); p=text(T/'p.o'); assert len(p)==46+46+50,len(p)
EDITS=((0x800da6a,46,p[:46]),(0x800dac8,46,p[46:92]),(0x8017010,50,p[92:])); new=bytearray(stock)
for a,n,d in EDITS: assert len(d)==n; new[a-B:a-B+n]=d
assert stock[0xda6a-0xc000:0xda6e-0xc000].hex()=='012824d1' and stock[0xdac8-0xc000:0xdacc-0xc000].hex()=='012830d1'
def dis(img,t):
    (T/f'{t}.bin').write_bytes(img); (T/f'{t}.s').write_text(f'.syntax unified\n.thumb\n.text\n.type fw,%function\n.thumb_func\nfw:\n.incbin "{T}/{t}.bin"\n')
    subprocess.run(CC+[str(T/f'{t}.s'),'-o',str(T/f'{t}.o')],check=True); D={}
    for l in subprocess.run(['objdump','-d','--mcpu=cortex-m4','--triple=thumbv7em-none-eabi','--adjust-vma=0x800c000',str(T/f'{t}.o')],capture_output=True,text=True,check=True).stdout.splitlines():
        m=re.match(r'\s*([0-9a-f]+): ([0-9a-f ]+)\t(.*)',l)
        if m: D[int(m[1],16)]=(2*len(m[2].split()),re.sub(r'\s*(@|<fw).*','',m[3]).replace('\t',' ').strip())
    return D
SD,ND=dis(stock,'s'),dis(bytes(new),'n')
inside=lambda a:any(x<=a<x+n for x,n,_ in EDITS)
assert not [a for a in ND if ND[a]!=SD.get(a) and not inside(a)],'changed outside the edits'
for D in (SD,ND):        # nothing may jump into the middle of an edited block
    for a,(n,t) in D.items():
        m=re.match(r'(?:b|bl|b[a-z]{2})(?:\.w)? (0x[0-9a-f]+)$|cbn?z \w+, (0x[0-9a-f]+)$',t)
        if m:
            x=int(m[1] or m[2],16)
            assert not (D is ND and inside(x) and x not in (0x8017010,0x800dac8) and not inside(a)),(hex(a),t)
val=lambda x:int(x.lstrip('#'),0)
def run(D,mem,pc,stop,R,calls):
    Z=0; it=[]; steps=0
    while pc not in stop:
        steps+=1; assert steps<3000; n,t=D[pc]; op,_,a=t.partition(' '); op=op.replace('.w',''); nx=pc+n
        if re.fullmatch('it[te]*',op): c=a.strip(); it=[c=='eq']+[(c=='eq')==(k=='t') for k in op[2:]]; assert c in('eq','ne'); pc=nx; continue
        if it:
            want=it.pop(0); assert op[-2:]==('eq' if want else 'ne'),(hex(pc),t); op=op[:-2]
            if bool(Z)!=want: pc=nx; continue
        ar=[x.strip() for x in re.sub(r'\[.*?\]|\{.*?\}',lambda m:m[0].replace(',',';'),a).split(',')]; g=lambda x:val(x) if x[0]=='#' else R[x]
        if op=='bl': calls.append((ar[0],R['r0'],R['r1'],R['r2'],R['r3'])) if int(ar[0],16) in (0x801439c,0x8013be4) else None
        elif op in('push','nop') or ar[0]=='sp': pass
        elif op=='pop': return
        elif op in('movw','movs','mov'): R[ar[0]]=g(ar[1]); Z=Z if op!='movs' else R[ar[0]]==0
        elif op=='movt': R[ar[0]]=R[ar[0]]&0xffff|val(ar[1])<<16
        elif op in('ldrb','strb','ldrh','strh'):
            q=[x.strip() for x in ar[1].strip('[]').split(';')]; ad=R[q[0]]+(val(q[1]) if len(q)>1 else 0); w=2 if op[-1]=='h' else 1; assert ad%w==0
            if op[0]=='l': R[ar[0]]=sum(mem.get(ad+i,0)<<8*i for i in range(w))
            else:
                for i in range(w): mem[ad+i]=R[ar[0]]>>8*i&255
        elif op in('and','ands','orr','orrs','bic','add','adds','lsl','lsls','lsrs'):
            if len(ar)==2 or (len(ar)==3 and ar[2].startswith('lsl')): ar=[ar[0]]+ar
            x,y=g(ar[1]),g(ar[2]); y=y<<val(ar[3].split()[1]) if len(ar)>3 else y; o=op if op=='bic' else op.rstrip('s')
            o={'l':'lsl'}.get(o,o); v={'and':x&y,'orr':x|y,'bic':x&~y,'add':x+y,'lsl':x<<y if y<32 else 0,'lsr':x>>y}[o]&0xffffffff; R[ar[0]]=v
            if op[-1]=='s': Z=v==0
        elif op=='bfi': l,w=val(ar[2]),val(ar[3]); k=(1<<w)-1; R[ar[0]]=R[ar[0]]&~(k<<l)|(R[ar[1]]&k)<<l
        elif op=='cmp': Z=g(ar[0])==g(ar[1])
        elif op in('cbz','cbnz'): nx=val(ar[1]) if (R[ar[0]]==0)==(op=='cbz') else nx
        elif op in('beq','bne'): nx=val(ar[0]) if bool(Z)==(op=='beq') else nx
        elif op=='b': nx=val(ar[0])
        else: raise SystemExit(f'unsupported {pc:x} {t}')
        pc=nx
REC,PKT,FL,PREV,SLOT=0x20001000,0x2000026c,0x2000021c,0x200001a2,0x200004ce
def route(D,mem,L,Rr):
    for base,(f,c,s) in ((0xe4,L),(0xf0,Rr)): mem[REC+base]=f; mem[REC+base+1]=c; mem[REC+base+2]=0x55; mem[REC+base+11]=s
    calls=[]; R={f'r{i}':0xdead0000+i for i in range(13)}; R['r4']=REC; run(D,mem,0x800da5a,{0x800daf6,0x800db2e},R,calls); assert R['r4']==REC and all(R[f'r{i}']==0xdead0000+i for i in range(6,13)); return calls
def pack(D,mem):
    for f in (0x8016f50,0x8017048): run(D,mem,f,set(),{f'r{i}':0 for i in range(13)}|{'lr':0},[])
    return mem.get(PKT+0x5e,0)|mem.get(PKT+0x5f,0)<<8
rnd=random.Random(3); n=bad=0; BTN=[1,2,3,4,5,6,7,8,9,10,11,12,13,14,24]; seen=set()
def step(mS,mN,hist,L,Rr,btn):
    """one firmware cycle on both images: real buttons, then the paddles, then packing"""
    global n,bad; n+=1
    for m in (mS,mN):
        for i,k in enumerate(BTN): m[FL+k]=btn>>i&1
    cS,cN=route(SD,mS,L,Rr),route(ND,mN,L,Rr); wS,wN=pack(SD,mS),pack(ND,mN); slot=mN.get(SLOT,0)|mN.get(SLOT+1,0)<<8; exp=0
    for (f,c,s),own,sh,h in ((L,0x17,8,0),(Rr,0x16,0,1)):
        k=f&15                                                              # hist = (last own state, own flag)
        if k not in (1,2,3): hist[h]=(s,s|hist[h][0])
        elif k==1: hist[h]=(hist[h][0],0)                                   # macro types 2 and 3 skip the edited code and keep the flag
        exp|=hist[h][1]<<sh
    own={FL+0x16,FL+0x17,PREV+0x16,PREV+0x17,SLOT,SLOT+1}
    same=all(mS.get(a,0)==mN.get(a,0) for a in set(mS)|set(mN) if a not in own)
    ok=cS==cN and wS==wN and same and slot==exp and slot in(0,1,0x100,0x101)
    if not ok:
        bad+=1
        if bad<6: print('MISMATCH',L,Rr,hex(btn),hex(wS),hex(wN),hex(slot),exp,cS==cN,same)
    seen.add((L[0]&15,Rr[0]&15,L[2],Rr[2])); return slot,wN
if __name__=='__main__':
    d=[i for i in range(len(stock)) if stock[i]!=new[i]]; print('size',len(new),'bytes changed',len(d))
    codes=[c for c in range(1,25) if c not in (0x16,0x17)]                                    # every ordinary target
    fs=[(0,0),(255,255)]+[(1,c) for c in codes]+[(2,5),(3,9),(0x23,3),(0x12,4)]
    for L in fs:                                                                              # every mapping pair, press and release
        for Rr in fs:
            mS,mN,h={}, {}, [(0,0),(0,0)]
            for a,b in ((0,0),(1,0),(1,0),(0,0),(0,0),(0,1),(1,1),(1,0),(0,0),(0,0)):
                s,_=step(mS,mN,h,L+(a,),Rr+(b,),0)
            if s: bad+=1; print('slot not cleared',L,Rr)
    print('mapping pairs done:',n,'cycles,',bad,'mismatches')
    mS,mN,h={}, {}, [(0,0),(0,0)]; order=list(range(1<<15)); rnd.shuffle(order)       # every button combination with unmapped paddles
    for c in order: step(mS,mN,h,(0,0,int(rnd.random()<.5)),(255,255,int(rnd.random()<.5)),c)
    print('button combinations done:',n,'cycles,',bad,'mismatches')
    mS,mN,h={}, {}, [(0,0),(0,0)]; s,w=step(mS,mN,h,(0,0,1),(0,0,1),0); assert s==0x101 and w==0        # right paddle does not touch the D-pad
    s,w=step(mS,mN,h,(0,0,0),(0,0,1),1<<6); assert w==1<<4 and s&1,(hex(w),hex(s))                                 # real D-pad up while the right paddle is held
    mN={}; route(ND,mN,(1,23,1),(1,22,1)); pack(ND,mN); print("today's settings 1 23 / 1 22 also give",hex(mN[SLOT]|mN[SLOT+1]<<8))
    mS,mN,h={}, {}, [(0,0),(0,0)]; L=Rr=(0,0)                                                  # remap at random moments, held or not
    for _ in range(30000):
        if rnd.random()<.1: L=rnd.choice(fs[:-4])
        if rnd.random()<.1: Rr=rnd.choice(fs[:-4])
        step(mS,mN,h,L+(int(rnd.random()<.5),),Rr+(int(rnd.random()<.5),),rnd.getrandbits(15))
    print('random remapping done:',n,'cycles,',bad,'mismatches')
    mN={}; route(ND,mN,(0,0,1),(0,0,1)); pack(ND,mN); route(ND,mN,(1,1,1),(1,2,1)); w=pack(ND,mN); print('remapped to A and B while held: buttons',hex(w),'slot',hex(mN[SLOT]|mN[SLOT+1]<<8))
    if bad: sys.exit(1)
    pathlib.Path(sys.argv[2]).write_bytes(new); print('wrote',sha(bytes(new)))
