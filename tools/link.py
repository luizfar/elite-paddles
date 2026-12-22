# Tiny static linker for one AArch64 object (no NDK on this Mac): code+constants R-X, data RW-
import struct,sys
o=open(sys.argv[1],'rb').read(); base=0x400000; U=struct.unpack_from
sh=U('<Q',o,40)[0]; n,si=U('<HH',o,60)
S=[U('<IIQQQQIIQQ',o,sh+64*i) for i in range(n)]
A={};blob=bytearray(120+56);end=[0]
def place(w):
    for i,s in enumerate(S):
        if s[2]&2 and bool(s[2]&1)==w and s[1]!=7 and s[5]:
            while len(blob)%max(s[8],1): blob.append(0)
            A[i]=base+len(blob); blob.extend(o[s[4]:s[4]+s[5]] if s[1]!=8 else bytes(s[5]))
place(False); tx=len(blob)
while len(blob)%0x4000: blob.append(0)
dt=len(blob); place(True)
def sym(t,i):
    nm,inf,_,shn,v,_=U('<IBBHQQ',o,S[t][4]+24*i); assert shn and shn in A,('undefined symbol',i); return A[shn]+v
for s in S:
    if s[1]!=4 or s[7] not in A: continue
    for k in range(s[5]//24):
        off,inf,add=U('<QQq',o,s[4]+24*k); P=A[s[7]]+off; X=sym(s[6],inf>>32)+add; r=inf&0xffffffff; q=P-base; d=X-P
        if r in(282,283): ins=U('<I',blob,q)[0]|((d>>2)&0x3ffffff)
        elif r==274: ins=U('<I',blob,q)[0]|((d&3)<<29)|(((d>>2)&0x7ffff)<<5); assert -2**20<=d<2**20
        elif r==273: ins=U('<I',blob,q)[0]|(((d>>2)&0x7ffff)<<5)
        elif r==261: ins=d&0xffffffff
        else: raise SystemExit('unhandled relocation %d'%r)
        struct.pack_into('<I',blob,q,ins)
st=next(s for s in S if s[1]==2); ti=S.index(st); strs=S[st[6]][4]; entry=None
for i in range(st[5]//24):
    nm=U('<I',o,st[4]+24*i)[0]
    if o[strs+nm:o.index(b'\0',strs+nm)]==b'_start': entry=sym(ti,i)
ph=[(1,5,0,tx)]+([(1,6,dt,len(blob)-dt)] if len(blob)>dt else [])
struct.pack_into('<16sHHIQQQIHHHHHH',blob,0,b'\x7fELF\2\1\1'+bytes(9),2,183,1,entry,64,0,0,64,56,len(ph),0,0,0)
for i,(t,f,of,sz) in enumerate(ph): struct.pack_into('<IIQQQQQQ',blob,64+56*i,t,f,of,base+of,base+of,sz,sz,0x4000)
open(sys.argv[2],'wb').write(blob)
