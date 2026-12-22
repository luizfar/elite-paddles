@ KR02 v9 and v10, whose code is the same: unmapped paddles report in SPI value 0x89 (low byte right, high byte left). Mapped paddles behave as stock.
@ Three in-place edits, same file size. r4 = button records, then packet struct; r5 = button flags.
.syntax unified
.thumb
.section .text,"ax"
.macro route code,state,own       @ 46 bytes. r0 = function (not 2 or 3). Function 1 = mapped; anything else = unmapped, use the paddle's own flag
cmp    r0,#1
ite    eq
ldrbeq.w r0,[r4,#\code]
movne  r0,#\own
movw   r2,#0x1a2                  @ previous states; the flags are 0x7a further on
movt   r2,#0x2000
mov.w  r3,#0                      @ mapped: release the paddle's own flag, in case it was remapped while held
it     eq
strbeq.w r3,[r2,#0x7a+\own]
add    r2,r0
ldrb.w r1,[r4,#\state]
ldrb   r3,[r2]
orrs   r3,r1
strb.w r3,[r2,#0x7a]
strb   r1,[r2]
nop
.endm
@ --- edit L, 0x0800da6a, left paddle
route 0xe5,0xef,0x17
@ --- edit R, 0x0800dac8, right paddle
route 0xf1,0xfb,0x16
@ --- edit P, 0x08017010, 50 bytes. D-pad packing as stock, made shorter to fit the two new instructions
ldrb r0,[r5,#7]
ldrb r1,[r5,#8]
ldrb r2,[r5,#9]
ldrb r3,[r5,#10]
ldrh r6,[r5,#0x16]                @ both paddle flags
strb r0,[r4,#8]
strb r1,[r4,#9]
strb r2,[r4,#10]
strb r3,[r4,#11]
strh.w r6,[r4,#0x262]             @ 0x200004ce = answer table entry 0x89
ldrb.w r7,[r4,#0x5e]
and r7,r7,#0xf
orr.w r7,r7,r0,lsl #4
orr.w r7,r7,r1,lsl #5
orr.w r7,r7,r2,lsl #6
orr.w r7,r7,r3,lsl #7
strb.w r7,[r4,#0x5e]
