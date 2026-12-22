"""Describes our two changes as "copy this part of your own file, then insert these bytes of ours", so the project ships no AYANEO file.
Usage: python3 -I make_patches.py stock_driver.ko patched_driver.ko stock_v9.bin patched_v9.bin stock_v8.bin stock_driver_0409.ko patched_driver_0409.ko stock_v10.bin patched_v10.bin > ../native/patches.h
The first driver is from Android build 01.00_20260320, the second from 01.00_20260409."""
import hashlib,pathlib,sys
A=[pathlib.Path(p).read_bytes() for p in sys.argv[1:10]]; sha=lambda b:hashlib.sha256(b).digest()
words=lambda b:'{'+','.join('0x'+sha(b)[i:i+4].hex() for i in range(0,32,4))+'}'
K=12                                   # shorter runs than this are written out instead of copied
def ops(src,dst):
    idx={}; out=[]; lit=bytearray(); i=0
    for p in range(len(src)-K+1): idx.setdefault(src[p:p+K],[]).append(p)
    def flush():
        if lit: out.append((None,bytes(lit))); lit.clear()
    while i<len(dst):
        best=(0,0); c=([i] if i<len(src) else [])+idx.get(dst[i:i+K],[])[:64]
        if out and out[-1][0] is not None: c.append(out[-1][0]+out[-1][1]+len(lit))      # carry on after a small change
        for p in c:
            n=0
            while i+n<len(dst) and p+n<len(src) and dst[i+n]==src[p+n]: n+=1
            if n>best[0]: best=(n,p)
        if best[0]>=K: flush(); out.append((best[1],best[0])); i+=best[0]
        else: lit.append(dst[i]); i+=1
    flush(); return out
print('// Made by tools/make_patches.py. Holds only our own bytes and positions in the original files.')
apply=lambda o,src:b''.join(x[1] if x[0] is None else src[x[0]:x[0]+x[1]] for x in o)
for name,src,dst in (('driver',A[0],A[1]),('driver_0409',A[5],A[6]),('firmware',A[2],A[3])):
    o=ops(src,dst); data=b''.join(x[1] for x in o if x[0] is None); assert apply(o,src)==dst
    if name=='firmware': assert apply(o,A[7])==A[8],'v10 needs its own steps'      # the same steps patch v9 and v10
    print(f'static const u8 {name}_new[]={{'+','.join(map(str,data))+'};')
    print(f'static const int {name}_ops[][2]={{'+','.join('{-1,%d}'%len(x[1]) if x[0] is None else '{%d,%d}'%x for x in o)+'};')
    print(f'{name}: {len(o)} steps, {len(data)} new bytes of {len(dst)}',file=sys.stderr)
print('enum { STOCK_DRIVER,PATCHED_DRIVER,STOCK_FW,PATCHED_FW,V8_FW,STOCK_DRIVER_0409,PATCHED_DRIVER_0409,STOCK_FW_10,PATCHED_FW_10,KINDS };')
print('static const struct { char name[20]; int size; u32 hash[8]; } KNOWN[KINDS]={')
for n,b in zip(('stock-driver','patched-driver','stock-firmware','patched-firmware','v8-firmware','stock-driver-0409','patched-driver-0409','stock-firmware-10','patched-firmware-10'),A): print(f' {{"{n}",{len(b)},{words(b)}}},')
print('};')
