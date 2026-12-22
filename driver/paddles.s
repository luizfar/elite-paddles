// SPDX-License-Identifier: GPL-2.0-only
// Our additions to AYANEO's controller driver. Left paddle = Z, right paddle = C. A held paddle also keeps the controller being read at full speed.
// It asks the controller for value 0x89: low byte = right paddle, high byte = left paddle. On stock firmware 0x89 reads 0 and C/Z stay released.
// An older paddle firmware (bit 15, D-pad up+down) is still understood.
.text
// hook at 0x2a44, in mcu_joystick_dpad_init, just after the last stock button. x20 = input device
init_cz:
    mov  x0, x20
    mov  w1, #1
    mov  w2, #0x132            // BTN_C
    bl   input_set_capability
    mov  x0, x20
    mov  w1, #1
    mov  w2, #0x135            // BTN_Z
    bl   input_set_capability
    mov  x23, xzr              // the instruction the hook replaced
    b    back_init
// hook at 0x1488, in mcu_joystick_read_data. The stock lists hold 9 requests at sp+0x14 and 9 answers at sp; both have 2 spare bytes
ask_cz:
    mov  w8, #0x8082           // the stock ninth request
    movk w8, #0x8089, lsl #16  // and ours
    str  w8, [sp, #0x24]
    strh wzr, [sp, #0x12]
    b    back_ask
// hook at 0x1560, same function, reached only when the reading passed AYANEO's own checks
keep_cz:
    ldrh w9, [sp, #0x12]
    adrp x10, cz_state
    add  x10, x10, :lo12:cz_state
    strh w9, [x10, #2]
    ldrb w8, [x19, #0xdd]      // the instruction the hook replaced
    b    back_keep
// hook at 0x27ec, in dpad_irq_handler, just before the final sync event
// x8 = dpad struct, x19 = driver state. x20, x21 and x23 are finished with by now and restored by the stock epilogue
event_cz:
    ldr  x20, [x8, #0x58]      // input device
    adrp x12, cz_state
    add  x12, x12, :lo12:cz_state
    ldrh w16, [x12, #2]        // answer 0x89
    ldrb w9, [x12]             // bits 0-1 previous reading, 2-3 seen released, 4-5 reported
    ubfx w14, w9, #4, #2       // reported
    mov  w21, w14
    tst  w16, #0xfefefefe      // w16 is 16 bits wide: only 0, 1, 0x100 and 0x101 are valid
    b.ne 1f                    // anything else is a bad reading: change nothing
    ldrh w17, [x19, #0x68]     // button word
    lsr  w10, w17, #15         // left paddle, old signal
    orr  w10, w10, w16, lsr #8 // left paddle, new signal
    and  w11, w17, w17, lsr #1
    ubfx w11, w11, #4, #1      // right paddle, old signal
    orr  w11, w11, w16         // right paddle, new signal
    and  w11, w11, #1
    orr  w10, w10, w11, lsl #1 // now: bit 0 left, bit 1 right
    and  w13, w9, #3           // previous
    ubfx w15, w9, #2, #2       // seen released
    orr  w16, w10, w13         // pressed in either reading
    mvn  w9, w16
    and  w9, w9, #3
    orr  w17, w15, w9          // released in both readings: from now on this paddle may report
    and  w9, w10, w13          // pressed in both
    and  w14, w14, w16         // already reported and not yet released in both
    orr  w21, w9, w14
    and  w21, w21, w17         // w21 = new reported state
    orr  w9, w10, w17, lsl #2
    orr  w9, w9, w21, lsl #4
    strb w9, [x12]
1:  mov  x0, x20
    mov  w1, #1
    mov  w2, #0x135             // left paddle = BTN_Z
    and  w3, w21, #1
    bl   input_event
    mov  x0, x20
    mov  w1, #1
    mov  w2, #0x132             // right paddle = BTN_C
    ubfx w3, w21, #1, #1
    bl   input_event
    mov  x0, x20               // what the skipped stock instructions set up for the sync event
    mov  w1, wzr
    mov  w2, wzr
    mov  w3, wzr
    b    back_event
// hook at 0xf2c, in mcu_joystick_poll_work_handler: the last of the stock checks for "is anything pressed or moved".
// If all are zero AYANEO's driver reads less and less often, down to 10 times a second. Without this a paddle did not count.
poll_cz:
    ldurh w8, [x19, #-0xa6]    // the instruction the hook replaced
    adrp x10, cz_state
    add  x10, x10, :lo12:cz_state
    ldrh w10, [x10, #2]        // answer 0x89. w10 is overwritten next by the stock code
    orr  w8, w8, w10
    b    back_poll
