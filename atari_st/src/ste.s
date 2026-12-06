| The STE build's colours (STE=1; AGENTS.md 5d'). A palette register of the STE has four bits a channel, but the fourth bit is the nibble's bit 3 and
| the value's lowest bit: a nibble n is the value ((n & 7) << 1) | (n >> 3), so the ST's eight values keep their meaning. The fades work on the values:
| a nibble is turned into its value, darkened, and turned back. In .text.late, behind water.s: it reaches only its own tables.
    .section .text.late,"ax"

| a0 = 16 palette words, d1.w = the step (0 to 4; 4 is black): the colours at (4 - d1) quarters of their brightness (each value * (4 - d1) / 4, rounded
| down, as the ST's death_fade does with three bits) on the hardware. Keeps every register.
ste_fade:
    movem.l %d0-%d5/%a0-%a2, -(%sp)
    movea.l #PALETTE, %a1
    lea ste_values(%pc), %a2                | the nibbles' values, then the values' nibbles
    moveq #4, %d4
    sub.w %d1, %d4                          | the brightness in quarters
    moveq #15, %d3
1:  move.w (%a0)+, %d0
    moveq #0, %d1
    moveq #2, %d5                           | blue, green, red
2:  move.w %d0, %d2
    andi.w #15, %d2
    move.b (%a2,%d2.w), %d2                 | the value, 0 to 15
    mulu.w %d4, %d2
    lsr.w #2, %d2
    move.b 16(%a2,%d2.w), %d2               | and its nibble
    lsr.w #4, %d1
    lsl.w #8, %d2
    or.w %d2, %d1                           | the channels come in from the top: red ends at bits 8-11
    lsr.w #4, %d0
    dbra %d5, 2b
    move.w %d1, (%a1)+
    dbra %d3, 1b
    movem.l (%sp)+, %d0-%d5/%a0-%a2
    rts

ste_values:                                 | nibble -> value
    .byte 0, 2, 4, 6, 8, 10, 12, 14, 1, 3, 5, 7, 9, 11, 13, 15
                                            | value -> nibble
    .byte 0, 8, 1, 9, 2, 10, 3, 11, 4, 12, 5, 13, 6, 14, 7, 15
    .even
