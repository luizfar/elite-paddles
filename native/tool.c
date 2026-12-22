// Runs on the Elite. Recognises AYANEO's original files, makes the patched ones from them and flashes the controller chip.
//   tool identify FILE                       print which known file it is (never touches the chip)
//   tool make driver|firmware ORIGINAL OUT   write the patched file; refuses any other original, checks the result
//   tool flash patched|stock FILE READY GO   create READY once update mode is reached, write only if GO appears
// Every block must be acknowledged exactly. Nothing is resent. If writing stops halfway, the chip is left in
// update mode: no "leave" packet is sent, because the firmware in it would be incomplete.
// The update mode and block format were worked out from slimpdev's konkr-mcu-flasher (MIT) and our own tests.
typedef unsigned char u8; typedef unsigned int u32; typedef long long i64;
#include "patches.h"
#define SIZE 58592
#define BLOCKS ((SIZE+57)/58)
enum { OK=0, BAD_FILE=2, CANNOT_WRITE=3, NO_MESSAGE=10, NORMAL_START=11, PORT_ERROR=12, LEFT_BY_ITSELF=13, BAD_PORT=16, NOT_ALLOWED=20, NOT_ALLOWED_STUCK=21,
       WRITE_STOPPED=30, NO_RESTART=31 };   // 30 and up: the chip's firmware was changed and is not confirmed good
static const char BOOT[]="firmware updata mode runing", NORMAL[]="osKernel Start...";
#ifdef HOST
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
static i64 ms(void){ struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec*1000LL+t.tv_nsec/1000000; }
static int ready(int fd,int out,int wait){ struct pollfd p={fd,out?POLLOUT:POLLIN,0}; return poll(&p,fd<0?0:1,wait); }
static long get(int fd,void*b,long n){ return read(fd,b,n); }
static long put(int fd,const void*b,long n){ return write(fd,b,n); }
static int open_(const char*p,int create){ return open(p,create==2?O_WRONLY|O_CREAT|O_TRUNC:create?O_WRONLY|O_CREAT|O_EXCL:O_RDONLY,0600); }
static void shut(int fd){ close(fd); }
#else
static long sc(long n,long a,long b,long c,long d,long e){
  register long x8 asm("x8")=n,x0 asm("x0")=a,x1 asm("x1")=b,x2 asm("x2")=c,x3 asm("x3")=d,x4 asm("x4")=e;
  asm volatile("svc 0":"+r"(x0):"r"(x8),"r"(x1),"r"(x2),"r"(x3),"r"(x4):"memory","cc"); return x0; }
void *memset(void*p,int c,unsigned long n){ volatile u8*q=p; while(n--)*q++=c; return p; }
void *memcpy(void*d,const void*s,unsigned long n){ volatile u8*a=d; const u8*b=s; while(n--)*a++=*b++; return d; }
static i64 ms(void){ i64 t[2]; sc(113,1,(long)t,0,0,0); return t[0]*1000+t[1]/1000000; }
static int ready(int fd,int out,int wait){ struct{int fd;short ev,re;}p={fd,out?4:1,0}; i64 ts[2]={wait/1000,wait%1000*1000000LL};
  return (int)sc(73,(long)&p,fd<0?0:1,(long)ts,0,0); }
static long get(int fd,void*b,long n){ return sc(63,fd,(long)b,n,0,0); }
static long put(int fd,const void*b,long n){ return sc(64,fd,(long)b,n,0,0); }
static int open_(const char*p,int create){ return (int)sc(56,-100,(long)p,create==2?01|0100|01000:create?01|0100|0200:0,0600,0); }
static void shut(int fd){ sc(57,fd,0,0,0,0); }
#endif
static void say(const char*s){ long n=0; while(s[n])n++; put(1,s,n); }
static void num(i64 v){ char b[24]; int i=23; b[23]=0; do b[--i]='0'+v%10; while(v/=10); say(b+i); }
static int eq(const char*a,const char*b){ while(*a&&*a==*b)a++,b++; return *a==*b; }
static i64 began; static void note(const char*s){ num(ms()-began); say(" ms  "); say(s); say("\n"); }
static int again(long n){ return n==-4||n==-11; }
static void pause_(int t){ i64 end=ms()+t,l; while((l=end-ms())>0) ready(-1,0,(int)l); }

static const u32 K[64]={0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
#define R(x,n) ((x)>>(n)|(x)<<(32-(n)))
#define BIG 143280                                       // the largest known file
static u8 img[BIG+1],made[BIG];
static int is(const u8*b,long n,int k){                    // SHA-256 of b, compared with known file k
  u32 h[8]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19},w[64]; if(n!=KNOWN[k].size) return 0;
  for(long o=0;o<(n+9+63)/64*64;o+=64){ u8 p[64]; u32 v[8]; for(int i=0;i<8;i++)v[i]=h[i];
    for(int i=0;i<64;i++){ long q=o+i; p[i]=q<n?b[q]:q==n?128:0; }
    if(o+64==(n+9+63)/64*64) for(int i=0;i<4;i++) p[63-i]=(u8)((u32)n*8>>8*i);
    for(int i=0;i<64;i++){ if(i<16){ const u8*c=p+4*i; w[i]=(u32)c[0]<<24|(u32)c[1]<<16|(u32)c[2]<<8|c[3]; }
      else { u32 x=w[i-15],y=w[i-2]; w[i]=w[i-16]+(R(x,7)^R(x,18)^x>>3)+w[i-7]+(R(y,17)^R(y,19)^y>>10); }
      u32 a=v[7]+(R(v[4],6)^R(v[4],11)^R(v[4],25))+((v[4]&v[5])^(~v[4]&v[6]))+K[i]+w[i], d=(R(v[0],2)^R(v[0],13)^R(v[0],22))+((v[0]&v[1])^(v[0]&v[2])^(v[1]&v[2]));
      for(int j=7;j;j--)v[j]=v[j-1]; v[4]+=a; v[0]=a+d; }
    for(int i=0;i<8;i++)h[i]+=v[i]; }
  for(int i=0;i<8;i++) if(h[i]!=KNOWN[k].hash[i]) return 0; return 1; }
static int load(const char*path){ int f=open_(path,0); long n=0,r; if(f<0) return -1;   // which known file, or -1
  while(n<=BIG&&((r=get(f,img+n,BIG+1-n))>0||again(r))) if(r>0) n+=r; shut(f);
  for(int k=0;k<KINDS;k++) if(is(img,n,k)) return k; return -1; }
static int build(const int(*op)[2],int count,const u8*ours,int want){ long n=0,used=0;
  for(int i=0;i<count;i++) for(int j=0;j<op[i][1];j++){ if(n>=KNOWN[want].size) return 0; made[n++]=op[i][0]<0?ours[used++]:img[op[i][0]+j]; }
  return is(made,n,want); }
static int make(const char*what,const char*from,const char*to){ int d=eq(what,"driver"),k=load(from),n9=k==STOCK_DRIVER_0409,want=!d?k==STOCK_FW_10?PATCHED_FW_10:PATCHED_FW:n9?PATCHED_DRIVER_0409:PATCHED_DRIVER;   // n9: the driver from Android build 20260409
  if(!d&&!eq(what,"firmware")) return BAD_FILE;
  if(d?k!=STOCK_DRIVER&&!n9:k!=STOCK_FW&&k!=STOCK_FW_10){ say(k<0?"unknown file":KNOWN[k].name); say(": not the original file this patch is for\n"); return BAD_FILE; }
  int ok=n9?build(driver_0409_ops,sizeof driver_0409_ops/sizeof*driver_0409_ops,driver_0409_new,want):d?build(driver_ops,sizeof driver_ops/sizeof*driver_ops,driver_new,want):build(firmware_ops,sizeof firmware_ops/sizeof*firmware_ops,firmware_new,want);
  if(!ok){ say("the patched file came out wrong, nothing written\n"); return BAD_FILE; }
  int f=open_(to,2); long n=0,r=0; if(f>=0){ while(n<KNOWN[want].size&&((r=put(f,made+n,KNOWN[want].size-n))>0||again(r))) if(r>0) n+=r; shut(f); }
  if(f<0||load(to)!=want){ say("cannot save the patched file\n"); return CANNOT_WRITE; }
  say("made "); say(KNOWN[want].name); say("\n"); return OK; }

static char win[64]; static int wn;
static int tail(const char*s,int n){ if(wn<n) return 0; for(int i=0;i<n;i++) if(win[wn-n+i]!=s[i]) return 0; return 1; }
static int listen_for(int fd,int wait,int want){ i64 end=ms()+wait; u8 b[256];   // same as in the update mode test
  for(;;){ i64 left=end-ms(); if(left<=0) return 0;
    int r=ready(fd,0,(int)left); if(r<0) return -1; if(!r) return 0;
    long n=get(fd,b,sizeof b); if(again(n)) continue; if(n<=0) return -1;
    int seen=0;
    for(long i=0;i<n;i++){ if(wn==64){ for(int k=1;k<64;k++) win[k-1]=win[k]; wn--; } win[wn++]=b[i];
      if(tail(BOOT,sizeof BOOT-1)) seen=1; else if(tail(NORMAL,sizeof NORMAL-1)) seen=2; }
    if(seen&&(seen==want||want==0)) return seen; } }
static int send64(int fd,const u8*p){ i64 end=ms()+2000; int n=0;
  while(n<64){ i64 l=end-ms(); if(l<=0||ready(fd,1,(int)l)!=1) return 0; long r=put(fd,p+n,64-n); if(again(r)) continue; if(r<=0) return 0; n+=r; } return 1; }
static int leave(int fd){ u8 p[64]; for(int i=0;i<64;i++)p[i]=0; p[3]=3; return send64(fd,p); }

typedef struct { int entry,settle,go,pre,ack,start,gap; } times;
static int flash(int fd,const char*rp,const char*gp,times t){
  note("listening, nothing sent");
  int r=listen_for(fd,t.entry,0);
  if(r!=1){ note(r<0?"RESULT port error, nothing sent":r?"RESULT normal start, not update mode, nothing sent":"RESULT no message from the chip, nothing sent"); return r<0?PORT_ERROR:r?NORMAL_START:NO_MESSAGE; }
  note("UPDATE MODE REACHED");
  r=listen_for(fd,t.settle,2);
  if(r){ note(r<0?"RESULT port error, nothing sent":"RESULT chip left update mode by itself, nothing sent"); return r<0?PORT_ERROR:LEFT_BY_ITSELF; }
  int f=open_(rp,1),go=0; if(f>=0){ shut(f); i64 end=ms()+t.go; while(!go&&ms()<end){ int g=open_(gp,0); if(g>=0){ shut(g); go=1; } else pause_(50); } }
  if(go){ r=listen_for(fd,t.pre,2); if(r){ note("RESULT chip changed state before writing, no firmware sent"); return r<0?PORT_ERROR:LEFT_BY_ITSELF; } }
  else { note("not allowed to write, leaving update mode");
    if(leave(fd)&&listen_for(fd,t.start,2)==2){ note("RESULT chip started normally, no firmware sent"); return NOT_ALLOWED; }
    note("RESULT no normal start, no firmware sent"); return NOT_ALLOWED_STUCK; }
  note("WRITING, do not touch the Elite");
  for(int i=0;i<BLOCKS;i++){ u8 p[64],a[64],x[64]; int n=SIZE-58*i,sum=0,got=0; if(n>58)n=58;
    for(int j=0;j<64;j++)p[j]=a[j]=0;
    for(int j=0;j<n;j++) sum+=p[6+j]=img[58*i+j];
    p[0]=(u8)sum;p[1]=(u8)(sum>>8); a[2]=p[2]=(u8)n; a[3]=p[3]=2; a[4]=p[4]=(u8)i; a[5]=p[5]=(u8)(i>>8);
    const char*why=0; if(!send64(fd,p)) why="block not fully sent";
    i64 end=ms()+t.ack;                                   // erasing can make the chip slow to answer, so wait long
    while(!why&&got<64){ i64 l=end-ms(); int q=l>0?ready(fd,0,(int)l):0; if(q==0){ why="no answer"; break; } if(q<0){ why="port error"; break; }
      long m=get(fd,x+got,64-got); if(again(m)) continue; if(m<=0){ why="port error"; break; } got+=m; }
    if(!why) for(int j=0;j<64;j++) if(x[j]!=a[j]) why="wrong answer";
    if(why){ num(ms()-began); say(" ms  RESULT STOPPED at block "); num(i); say(" of "); num(BLOCKS); say(": "); say(why); say(". Chip left in update mode\n"); return WRITE_STOPPED; }
    if(i==0||i%200==199||i==BLOCKS-1){ num(ms()-began); say(" ms  confirmed blocks "); num(i+1); say(" of "); num(BLOCKS); say("\n"); }
    if(t.gap) pause_(t.gap); }
  if(!leave(fd)){ note("RESULT all blocks confirmed, but the leave packet was not sent"); return NO_RESTART; }
  if(listen_for(fd,t.start,2)!=2){ note("RESULT all blocks confirmed, but no normal start"); return NO_RESTART; }
  note("RESULT PASS all blocks confirmed and the chip started normally"); return OK; }

static int begin(int c,char**v,int*f){ began=ms();
  *f=-1;
  if(c==3&&eq(v[1],"identify")){ int k=load(v[2]); say(k<0?"unknown":KNOWN[k].name); say("\n"); return k<0?BAD_FILE:OK; }
  if(c==5&&eq(v[1],"make")) return make(v[2],v[3],v[4]);
  int p=c>=3&&eq(v[2],"patched"); if(c<6||!eq(v[1],"flash")||(!p&&!eq(v[2],"stock"))){ say("usage: tool identify FILE | make driver|firmware ORIGINAL OUT | flash patched|stock FILE READY GO\n"); return BAD_FILE; }
  int k=load(v[3]); if(p?k!=PATCHED_FW&&k!=PATCHED_FW_10:k!=STOCK_FW&&k!=STOCK_FW_10){ say("RESULT wrong firmware file, nothing sent\n"); return BAD_FILE; }
  say("file checked: "); say(KNOWN[k].name); say("\n"); *f=0; return OK; }
#ifdef HOST
int main(int c,char**v){ signal(SIGPIPE,SIG_IGN); int f=0,r=begin(c,v,&f); if(f<0) return r;
  times t={atoi(v[7]),atoi(v[8]),atoi(v[9]),30,atoi(v[10]),atoi(v[11]),0}; return flash(atoi(v[6]),v[4],v[5],t); }
#else
struct term { unsigned in,out,ctl,local; u8 line,cc[19]; };
static int port_ok(int fd){ struct term t; if(sc(29,fd,0x5401,(long)&t,0,0)<0) return 0;
  return (t.ctl&0x117f)==0x1032 && (t.ctl&0x80) && !(t.in&0x15e8) && !(t.out&1) && !(t.local&0x4b); }
static void done(int r){ sc(93,r,0,0,0,0); for(;;); }
void run(long*sp){ int f=0,r=begin((int)sp[0],(char**)(sp+1),&f); if(f<0) done(r);
  int fd=(int)sc(56,-100,(long)"/dev/ttyHS1",02|0400|04000,0,0); if(fd<0){ say("RESULT cannot open the serial port, nothing sent\n"); done(PORT_ERROR); }
  if(!port_ok(fd)){ say("RESULT unexpected serial settings, nothing sent\n"); done(BAD_PORT); }
  times t={90000,1500,15000,2000,10000,10000,18}; r=flash(fd,((char**)sp)[5],((char**)sp)[6],t); shut(fd); done(r); }
asm(".globl _start\n_start: mov x0,sp\n bl run\n");
#endif
