| The STE build's Jaguar pads (the author, 6 Dec 2026; AGENTS.md section 8, "The STE joypads"). Only in the STE build (STE): viewer.s includes it
| after water.s, at the end of .text.late, where it costs .text no reach; input_poll (frame.s) calls ste_pad once a poll.

    .section .text.late,"ax"
    .even
| (STE) The Jaguar pads in the STE's enhanced joystick ports, read once a poll (input_poll, a1 = input_state, a2 = its keys). Four rows of a pad are
| selected one at a time by a 0 in the select lines ($FF9202 written: pad A bits 0-3, pad B bits 4-7; both pads' row together); each row gives two
| buttons at $FF9200 (pad A bits 0 and 1, pad B 2 and 3; a word access) and four lines at $FF9202 (pad A bits 8-11, pad B 12-15), 0 = down:
|   row 0: Pause, A, Up, Down, Left, Right    row 1: -, B, *, 7, 4, 1    row 2: -, C, 0, 8, 5, 2    row 3: -, Option, #, 9, 6, 3
| Both pads count as one. The bits made (1 = down) are six a row, row 0 in bits 0-5 in that order. A change of a button that has a key in ste_keys is
| that key going down or up in IN_KEYS, as the keyboard's would (so the stick, the keys and the pad all work at once, and everything that reads the keys
| sees the pad), and #'s press sets IN_QUIT as Esc's does (not while Esc is B: IN_ESCB). IN_STEA is $80 when A went down in this poll.
| With no pad every line reads 1: nothing is down. Clobbers d0-d3 and a0.
ste_pad:
    move.l %d4, -(%sp)
    movea.w #0x9200, %a0                    | $FF9200 (the short address is sign-extended)
    move.w #0xFF77, %d3                     | row 3 of both pads first: each row is shifted up by the next
    moveq #0, %d2
    moveq #3, %d4
1:  lsl.l #6, %d2
    move.w %d3, 2(%a0)
    move.w (%a0), %d0                       | the two buttons of each pad
    move.w %d0, %d1
    lsr.w #2, %d1
    and.w %d1, %d0                          | pad A's and pad B's (0 = down: down in either one)
    andi.w #3, %d0
    or.w %d0, %d2
    move.w 2(%a0), %d0                      | the four lines of each pad
    move.w %d0, %d1
    lsr.w #4, %d1
    and.w %d1, %d0
    lsr.w #6, %d0                           | bits 8-11 to 2-5
    andi.w #0x3C, %d0
    or.w %d0, %d2
    ror.b #1, %d3                           | $77, $BB, $DD, $EE: the next row
    dbra %d4, 1b
    not.l %d2
    andi.l #0xFFFFFF, %d2                   | 1 = down
    move.l IN_STEPAD(%a1), %d1
    move.l %d2, IN_STEPAD(%a1)
    eor.l %d2, %d1                          | what changed since the last poll
    clr.b IN_STEA(%a1)
    btst #1, %d1                            | A went down: a new A
    beq.s 2f
    btst #1, %d2
    beq.s 2f
    move.b #NES_A, IN_STEA(%a1)
2:  lea ste_keys(%pc), %a0
3:  moveq #0, %d0
    move.b (%a0)+, %d0                      | the bit
    bmi.s 9f                                | (the end)
    moveq #0, %d3
    move.b (%a0)+, %d3                      | its key
    btst %d0, %d1
    beq.s 3b                                | no change
    btst %d0, %d2
    sne (%a2,%d3.w)                         | down or up as a key (Scc leaves the flags)
    beq.s 3b
    cmpi.b #SCAN_ESC, %d3                   | #: Esc's press, as in the parser
    bne.s 3b
    tst.b IN_ESCB(%a1)
    bgt.s 3b
    st IN_QUIT(%a1)
    bra.s 3b
9:  move.l (%sp)+, %d4
    rts

ste_keys:                                   | the bit of ste_pad, the key
    .byte 2, 0x48                           | Up: the arrow keys (the stick)
    .byte 3, 0x50                           | Down
    .byte 4, 0x4B                           | Left
    .byte 5, 0x4D                           | Right
    .byte 1, SCAN_PADA                      | A: A (key_map), the jump (IN_STEA)
    .byte 7, 0x38                           | B: Alternate (the sword; back, no)
    .byte 13, 0x39                          | C: Space (the spell; choose, yes)
    .byte 0, 0x1C                           | Pause: Return (pause)
    .byte 19, 0x0F                          | Option: Tab (the player menu)
    .byte 20, SCAN_ESC                      | #: Esc (the Esc menu: save, quit; back, no)
    .byte 0xFF
    .even
    .text
