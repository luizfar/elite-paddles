// SPDX-License-Identifier: GPL-2.0-only
// Runs the real stock and patched driver code natively, from the SPI exchange to the input events, (Apple Silicon) with fake kernel functions, and compares every event.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <sys/mman.h>
#include <libkern/OSCacheControl.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;
typedef struct { u32 name,type; u64 flags,addr,off,size; u32 link,info; u64 align,ent; } Sh;
typedef struct { u32 name; u8 info,other; u16 shn; u64 value,size; } Sym;
typedef struct { u64 off,info; int64_t add; } Rela;
typedef struct { u64 dev; int t,c,v,x; } Ev;
static Ev L[4096]; static int nl; static char inputdev[4096];
#define LOG(d,a,b,c,e) (L[nl++]=(Ev){(u64)(d),a,b,c,e})
static void k_event(void*d,int t,int c,int v){ LOG((char*)d==inputdev,t,c,v,0); }
static void k_cap(void*d,int t,int c){ LOG((char*)d==inputdev,1000+t,c,0,0); }
static void k_abs(void*d,int a,int lo,int hi,int fu,int fl){ (void)fl; LOG((char*)d==inputdev,2000,a,lo^hi*3,fu); }
static int polling,delay; static u16 sent[64]; static u16 table[256]; static u8 reqs[64]; static int nreq,spifail,errs; static u8 pending; static u64 fake_task[512],*taskp=fake_task;
static int k_spi(void*d,void*m){ (void)d; if(spifail&&nreq==spifail) return -5; u64 t=*(u64*)m-0x70; u16 tx=**(u16**)t; *(u16*)*(u64*)(t+8)=table[pending]; if(*(u32*)(t+16)!=2||((u8*)t)[0x4a]!=16){puts("bad transfer");exit(1);} if(nreq<64){reqs[nreq]=(u8)tx;sent[nreq]=tx;} nreq++; pending=0; if(tx>>8==0x80)pending=(u8)tx; else if(tx&&!polling){puts("unexpected write");exit(1);} return 0; }
static void k_err(void){ errs++; }
static int k_reg(void*d){ LOG((char*)d==inputdev,3000,0,0,0); return 0; }
static void*k_alloc(void){ memset(inputdev,0,sizeof inputdev); return inputdev; }
static void*k_kmalloc(void*a,u32 b,u64 n){ (void)a;(void)b; return calloc(1,n); }
static u64 k_ms(u32 n){ return n; } static int k_queue(int c,void*q,void*w,u64 d){ (void)c;(void)q;(void)w; delay=(int)d; return 1; }
static void k_nop(void){} static void k_bad(void){ puts("unexpected kernel call"); exit(1); }
typedef struct { u8*text; u8*bss; void(*handler)(void*); int(*init)(void*); void(*read)(void*); void(*poll)(void*); int calls; } Mod;
static u8*slurp(const char*p){ FILE*f=fopen(p,"rb"); if(!f){perror(p);exit(1);} u8*b=malloc(1<<20); fread(b,1,1<<20,f); fclose(f); return b; }
static Mod load(const char*p){ Mod m={0}; u8*b=slurp(p); Sh*s=(Sh*)(b+*(u64*)(b+40)); int n=*(u16*)(b+60),si=*(u16*)(b+62),tx=0,sy=0,rl=0; char*sn=(char*)b+s[si].off; u64 at[64]={0};
  for(int i=0;i<n;i++){ if(!strcmp(sn+s[i].name,".text"))tx=i; if(s[i].type==2)sy=i; } for(int i=0;i<n;i++) if(s[i].type==4&&(int)s[i].info==tx)rl=i;
  u8*r=mmap(0,0x40000,3,MAP_PRIVATE|MAP_ANON,-1,0); memcpy(r,b+s[tx].off,s[tx].size); at[tx]=(u64)r; u32 ven=(u32)((s[tx].size+15)&~15ull); u64 data=0x10000;
  for(int i=0;i<n;i++) if((s[i].flags&2)&&i!=tx&&s[i].size&&(s[i].type==1||s[i].type==8)){ data=(data+63)&~63ull; if(s[i].type==1)memcpy(r+data,b+s[i].off,s[i].size); at[i]=(u64)r+data; if(!strcmp(sn+s[i].name,".bss"))m.bss=r+data; data+=s[i].size; if(data>0x3f000)exit(9); }
  Sym*y=(Sym*)(b+s[sy].off); char*st=(char*)b+s[s[sy].link].off; int ns=(int)(s[sy].size/24); u64*ext=calloc(ns,8); u8*zero=r+0x3f000;
  for(int i=0;i<ns;i++){ char*q=st+y[i].name; if(y[i].shn==tx){ if(!strcmp(q,"dpad_irq_handler"))m.handler=(void*)(r+y[i].value); if(!strcmp(q,"mcu_joystick_poll_work_handler"))m.poll=(void*)(r+y[i].value); if(!strcmp(q,"mcu_joystick_read_data"))m.read=(void*)(r+y[i].value); if(!strcmp(q,"mcu_joystick_dpad_init"))m.init=(void*)(r+y[i].value); } }
  Rela*R=(Rela*)(b+s[rl].off); for(u64 i=0;i<s[rl].size/24;i++){ u32 k=(u32)(R[i].info>>32),ty=(u32)R[i].info; u64 P=(u64)r+R[i].off; u32*w=(u32*)P; u64 v;
    if(y[k].shn) v=at[y[k].shn]+y[k].value; else { if(!ext[k]){ char*q=st+y[k].name; if(ty!=283&&ty!=282) ext[k]=(u64)zero; else { void*f=(void*)k_bad;
        if(!strcmp(q,"input_event"))f=(void*)k_event; else if(!strcmp(q,"input_set_capability"))f=(void*)k_cap; else if(!strcmp(q,"input_set_abs_params"))f=(void*)k_abs; else if(!strcmp(q,"input_register_device"))f=(void*)k_reg;
        else if(!strcmp(q,"input_allocate_device"))f=(void*)k_alloc; else if(!strcmp(q,"kmalloc_trace"))f=(void*)k_kmalloc; else if(!strcmp(q,"strnlen"))f=(void*)strnlen; else if(!strcmp(q,"memcpy"))f=(void*)memcpy; else if(!strcmp(q,"_dev_info")||!strcmp(q,"mutex_lock")||!strcmp(q,"mutex_unlock")||!strcmp(q,"usleep_range_state"))f=(void*)k_nop; else if(!strcmp(q,"__msecs_to_jiffies"))f=(void*)k_ms; else if(!strcmp(q,"queue_delayed_work_on"))f=(void*)k_queue; else if(!strcmp(q,"spi_sync"))f=(void*)k_spi; else if(!strcmp(q,"_dev_err"))f=(void*)k_err;
        u32*e=(u32*)(r+ven); e[0]=0x58000050; e[1]=0xd61f0200; memcpy(e+2,&f,8); ext[k]=(u64)e; ven+=16; if(ven>0x10000)exit(9); } } v=ext[k]; }
    v+=R[i].add; int64_t d; switch(ty){
      case 282: case 283: d=(int64_t)(v-P); *w=(*w&0xfc000000)|((u32)(d>>2)&0x3ffffff); break;
      case 275: d=(int64_t)((v&~4095ull)-(P&~4095ull))>>12; *w=(*w&0x9f00001f)|((u32)(d&3)<<29)|((u32)(d>>2&0x7ffff)<<5); break;
      case 277: case 278: *w|=(u32)(v&4095)<<10; break; case 284: *w|=(u32)(v&4095)>>1<<10; break; case 285: *w|=(u32)(v&4095)>>2<<10; break; case 286: *w|=(u32)(v&4095)>>3<<10; break;
      default: printf("relocation %u\n",ty); exit(1); } }
  *(u64*)(r+0xfff8)=(u64)taskp; for(u32 i=0;i<s[tx].size;i+=4){ u32*w=(u32*)(r+i); if((*w&~31u)==0xd5384100) *w=0x58000000|((0xfff8-i)/4)<<5|(*w&31); }   // current task: reads of SP_EL0 become loads of a fake one
  if(mprotect(r,0x10000,PROT_READ|PROT_EXEC)){perror("mprotect");exit(1);} sys_icache_invalidate(r,0x10000); m.text=r; return m; }
// calls f(a) with known values in x19-x28 and reports whether they all survive
__attribute__((naked)) static int guarded(void(*f)(void*),void*a){ __asm__("stp x29,x30,[sp,#-112]!\n stp x19,x20,[sp,#16]\n stp x21,x22,[sp,#32]\n stp x23,x24,[sp,#48]\n stp x25,x26,[sp,#64]\n stp x27,x28,[sp,#80]\n mov x29,sp\n"
  " mov x9,x0\n mov x0,x1\n mov x19,#19\n mov x20,#20\n mov x21,#21\n mov x22,#22\n mov x23,#23\n mov x24,#24\n mov x25,#25\n mov x26,#26\n mov x27,#27\n mov x28,#28\n blr x9\n"
  " cmp x19,#19\n ccmp x20,#20,#0,eq\n ccmp x21,#21,#0,eq\n ccmp x22,#22,#0,eq\n ccmp x23,#23,#0,eq\n ccmp x24,#24,#0,eq\n ccmp x25,#25,#0,eq\n ccmp x26,#26,#0,eq\n ccmp x27,#27,#0,eq\n ccmp x28,#28,#0,eq\n cset w0,eq\n"
  " ldp x19,x20,[sp,#16]\n ldp x21,x22,[sp,#32]\n ldp x23,x24,[sp,#48]\n ldp x25,x26,[sp,#64]\n ldp x27,x28,[sp,#80]\n ldp x29,x30,[sp],#112\n ret"); }
static Ev A[4096]; static int na;

static int fails; static void bad(const char*s,u32 w){ if(fails++<10) printf("FAIL %s %04x\n",s,w); }
static int H[2],Pv[2],O[2]; static u16 lw,ls;     // independent model
static void model(void){ if(ls&~0x101) return; int now[2]={lw>>15|ls>>8,(((lw>>4)&3)==3)|(ls&1)}; for(int i=0;i<2;i++){ int n=!!now[i]; if(n==Pv[i]){ if(!n){H[i]=1;O[i]=0;} else if(H[i])O[i]=1; } Pv[i]=n; } }
static Mod S,P; static u8 a[512] __attribute__((aligned(64))),b[512] __attribute__((aligned(64))); static long frames,rejected; static u8 want10[]={0x83,0x84,0x85,0x86,0x87,0x88,0x80,0x81,0x82,0x89,0};
static void frame(u16 w,u16 slot){ frames++; table[0x83]=w; table[0x89]=slot; errs=nreq=0; pending=0;
  if(!guarded(S.read,a))bad("stock read registers",w); int e=errs,n=nreq; if(n&&!spifail&&(n!=10||memcmp(reqs,want10,9)||reqs[9]))bad("stock requests",n);
  errs=nreq=0; pending=0; if(!guarded(P.read,b))bad("patched read registers",w); if(errs!=e)bad("error handling differs",w); if(!spifail&&(nreq!=11||memcmp(reqs,want10,11)))bad("patched requests",nreq);
  if(memcmp(a,b,512))bad("stored reading differs",w); if(!e){lw=w;ls=slot;} else rejected++;
  nl=0; if(!guarded(S.handler,a))bad("stock registers",w); na=nl; memcpy(A,L,nl*sizeof(Ev)); nl=0; if(!guarded(P.handler,b))bad("patched registers",w); model();
  if(nl!=na+2){bad("event count",w);return;} if(memcmp(L,A,(na-1)*sizeof(Ev))||memcmp(L+nl-1,A+na-1,sizeof(Ev)))bad("stock events changed",w);
  Ev c=L[na-1],z=L[na]; if(c.dev!=1||c.t!=1||c.c!=0x135||c.v!=O[0])bad("left is not Z",w); if(z.dev!=1||z.t!=1||z.c!=0x132||z.v!=O[1])bad("right is not C",w); if(L[nl-1].t||L[nl-1].c||L[nl-1].v)bad("sync",w); }
static void noise(void){ for(int i=0x84;i<=0x88;i++)table[i]=(u16)random(); if(!(random()&7))table[0x88]|=0xff; if(!(random()&7))table[0x88]|=0xff00; table[0x80]=0x4159;table[0x81]=0x414e;table[0x82]=0x454f; }
#define CZ (L[nl-3].v|L[nl-2].v<<1)
// one round of the real polling routine in both drivers: compares the chip traffic and the time until the next reading
static int ds,dp,idle,slowest; static void round_(u16 w,u16 slot,int others){ static u16 st[64]; int n; table[0x83]=w; table[0x89]=slot; polling=1;
  nl=nreq=errs=0; pending=0; delay=-1; if(!guarded(S.poll,a+0x110))bad("stock poll registers",w); ds=delay; n=nreq; memcpy(st,sent,sizeof st); int e=errs;
  nl=nreq=errs=0; pending=0; delay=-1; if(!guarded(P.poll,b+0x110))bad("patched poll registers",w); dp=delay; polling=0;
  if(errs!=e||nreq!=n+1||nreq>60)bad("poll traffic",nreq); else { int i=0; while(i<n&&st[i]==sent[i])i++; if(sent[i]!=0x8089||memcmp(st+i,sent+i+1,2*(n-i)))bad("poll traffic order",i); }
  idle=(w||slot||others)?0:idle<slowest?idle+1:slowest; int want=idle?idle+1:1; if(dp!=want)bad("patched wait",dp); if(!slot&&!others&&w&&ds!=1)bad("stock wait",ds); }
static void still(void){ for(int i=0x84;i<=0x88;i++)table[i]=0; table[0x80]=0x4159;table[0x81]=0x414e;table[0x82]=0x454f; }
static void poll_tests(void){ still(); *(u32*)(a+0xe0)=*(u32*)(b+0xe0)=1; *(u64*)(a+0x110)=*(u64*)(b+0x110)=0; *(u32*)(a+0xf8)=*(u32*)(b+0xf8)=0; round_(1,0,0);
  for(int i=0;i<300;i++){ round_(0,0,0); if(ds!=dp)bad("idle speed differs",i); } printf("idle: next reading after %d ms (stock %d)\n",dp,ds);
  for(int p=0;p<2;p++){ u16 v=p?1:0x100; round_(0,v,0); int first=dp,sfirst=ds; round_(0,v,0); printf("%s paddle alone: next reading after %d ms (stock logic %d)\n",p?"right":"left",first,sfirst); for(int i=0;i<150;i++)round_(0,v,0); round_(0,0,0); if(dp!=2)bad("slows down gradually after release",dp); for(int i=0;i<150;i++)round_(0,0,0); }
  for(int i=0;i<200000;i++){ still(); int o=0; if(!(random()&3)){ int k=0x84+(int)(random()%5); table[k]=(u16)random(); o=-1; } u16 w=(random()&3)?0:(u16)random(); u16 sl=(random()&1)?0:(u16)((random()&1)<<8|(random()&1)); if(o){ w=w?w:1; } round_(w,sl,0); } }
// harness STOCK PATCHED LIMIT   LIMIT = how many quiet readings AYANEO's driver counts before it stops slowing down: 100 in build 20260320, 10 in 20260409
int main(int c,char**v){ if(c!=4){ puts("usage: harness STOCK PATCHED 100|10"); return 2; } slowest=atoi(v[3]); S=load(v[1]); P=load(v[2]); static char dn[64]="x"; *(void**)(a+8)=dn; *(void**)a=dn; *(u32*)(a+0xe4)=0x40010428; memcpy(b,a,512); fake_task[0x620/8]=0x1234567890abcdefull; srandom(7);
  nl=0; int rs=S.init(a); na=nl; memcpy(A,L,nl*sizeof(Ev)); nl=0; int rp=P.init(b); if(rs||rp||nl!=na+2||L[13].c!=0x132||L[14].c!=0x135||memcmp(A,L,13*sizeof(Ev))||memcmp(L+15,A+13,(na-13)*sizeof(Ev)))bad("setup",nl);
  noise(); for(int k=0;k<30;k++){frame(0x30,0x101); if(CZ)bad("stuck at start",k);} frame(0,0);frame(0,0); noise();
  frame(0,0x100); if(CZ)bad("one-reading glitch",0); frame(0,0x100); if(CZ!=1)bad("left",0); frame(0,0x101);frame(0,0x101); if(CZ!=3)bad("both",0); frame(0,0x7a31);frame(0,0xffff);frame(0,0x4159); if(CZ!=3)bad("stray stick value changed a held paddle",0);
  frame(0,0);if(CZ!=3)bad("dropout",0);frame(0,0); if(CZ)bad("release",0); for(int k=0;k<9;k++){frame(0,0x0202+(u16)(k*4)); if(CZ)bad("stray value pressed a paddle",k);} frame(0x10,1);frame(0x10,1); if(CZ!=2)bad("Z",0); int up=0; for(int i=0;i<nl;i++)if(L[i].t==3&&L[i].c==17&&L[i].v==-1)up=1; if(!up)bad("D-pad up with right paddle",0);
  frame(0,0);frame(0,0); frame(0x8000,0);frame(0x8000,0); if(CZ!=1)bad("old left",0); frame(0x30,0);frame(0x30,0);frame(0x30,0); if(CZ!=2)bad("old right",0); frame(0,0);frame(0,0);
  for(int round=0;round<4;round++) for(u32 w=0;w<65536;w++){ noise(); u16 sl=(u16)((random()&1)<<8|(random()&1)); if(!(random()%9))sl=(u16)random(); if(!(random()%40))table[0x80+random()%3]=(u16)random(); if(!(random()%40))table[0x85]=table[0x84]=table[0x86]; if(!(random()%200))spifail=1+(int)(random()%9);
    u16 q=round<2?(u16)w:(u16)random(); int hold=1+(int)(random()%3); while(hold--)frame(q,sl); spifail=0; }
  poll_tests();
  printf("%ld readings compared (%ld rejected by AYANEO's checks in both), %d failures\n",frames,rejected,fails); return fails!=0; }
