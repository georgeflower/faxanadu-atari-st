| Key hints (the author, 3 Dec 2026): the keys that answer a yes-or-no question, under its text (tb_hint, called by town.s's message printer), and the
| keys that use the Mattock, in the left margin while he stands in front of the wall it breaks (mattock_hint, from the main loop).
| First in .text.early after the playfield's code (viewer.s): code here moves everything behind it together and costs no reach (AGENTS.md 5i).

    .section .text.early,"ax"

    .ifdef STE_BLIT                         | (the STE: here; the other builds have it in .text.ste, blit.s)
| draw_box's work (src/text.s): a2 = the package's HUD tiles; the other registers as draw_box's. Keeps every register. At the start of .text.early with the hints: it costs no reach (draw_box is in .text, whose room is used up).
box_frame:
    movem.l %d0-%d7/%a0-%a6, -(%sp)
    mulu.w #STRIDE, %d1
    lsl.w #3, %d0
    lea (%a3,%d1.l), %a0
    adda.w %d0, %a0                         | the box's first line
    subq.w #2, %d2                          | the groups between the first and the last
    move.w %d3, %d1                         | the lines
    subq.w #8, %d3                          | the first line of the bottom tiles
    moveq #0, %d0                           | the line
1:  moveq #1, %d4                           | the tiles of this line (left, middle, right) and their line
    moveq #2, %d5
    moveq #3, %d6
    move.w %d0, %d7
    cmpi.w #8, %d0
    bcs.s 2f
    moveq #5, %d4
    moveq #6, %d6
    move.w %d0, %d7
    sub.w %d3, %d7
    bcc.s 2f
    moveq #4, %d4                           | the sides (tile 4 is the same on every line; tile 0 is blank)
    moveq #0, %d5
    moveq #4, %d6
    moveq #0, %d7
2:  lsl.w #2, %d7
    lsl.w #5, %d4
    lsl.w #5, %d5
    lsl.w #5, %d6
    add.w %d7, %d4
    add.w %d7, %d5
    add.w %d7, %d6
    lea (%a2,%d4.w), %a4                    | (a4 is saved)
    lea (%a2,%d5.w), %a5
    lea (%a2,%d6.w), %a6
    movea.l %a0, %a1
    exg %a5, %a6                            | (a6 the middle tile, a5 the right one)
    movea.l %a4, %a3                        | the first group: the left tile and the middle one
    bsr.s 5f
    move.l %d4, (%a1)+
    move.l %d5, (%a1)+
    movea.l %a6, %a3                        | the groups between: the middle tile twice
    bsr.s 5f
    move.w %d2, %d6
    bra.s 4f
3:  move.l %d4, (%a1)+
    move.l %d5, (%a1)+
4:  dbra %d6, 3b
    movea.l %a6, %a3                        | the last group: the middle tile and the right one
    movea.l %a5, %a6
    bsr.s 5f
    move.l %d4, (%a1)+
    move.l %d5, (%a1)
    lea STRIDE(%a0), %a0
    addq.w #1, %d0
    cmp.w %d1, %d0
    blt.s 1b
    movem.l (%sp)+, %d0-%d7/%a0-%a6
    rts
| a group's four plane words, the left byte of each from a3's tile line and the right from a6's: d4 = planes 0 and 1, d5 = planes 2 and 3.
5:  move.b (%a3), %d4
    lsl.w #8, %d4
    move.b (%a6), %d4
    swap %d4
    move.b 1(%a3), %d4
    lsl.w #8, %d4
    move.b 1(%a6), %d4
    move.b 2(%a3), %d5
    lsl.w #8, %d5
    move.b 2(%a6), %d5
    swap %d5
    move.b 3(%a3), %d5
    lsl.w #8, %d5
    move.b 3(%a6), %d5
    rts

    .endif
| The keys of a yes-or-no question (the author, 3 Dec 2026: the ROM shows only a question mark and wants A or B). When a question has been typed its
| fifth line says which keys answer: the box is the ROM's, 64 high, and under the text's four lines (16 to 47) a line of 8 is free above the frame's
| bottom (56). Drawn once (TB_HINT); tb_hint_off blanks the line again when the question is answered. The text above is not touched.
tb_hint:
    movem.l %d0-%d2/%a0, -(%sp)
    lea tb_vars(%pc), %a0
    tst.w TB_HINT(%a0)
    bne.s 9f
    move.w #1, TB_HINT(%a0)
    lea tb_hint_text(%pc), %a0
1:  moveq #0, %d1
    moveq #TB_ROWS, %d2                     | the fifth line of the text area
2:  move.b (%a0)+, %d0
    beq.s 9f
    bsr.w tb_cell_char
    addq.w #1, %d1
    bra.s 2b
9:  movem.l (%sp)+, %d0-%d2/%a0
    rts

tb_hint_off:
    movem.l %d0-%d2/%a0, -(%sp)
    lea tb_vars(%pc), %a0
    tst.w TB_HINT(%a0)
    beq.s 9b
    clr.w TB_HINT(%a0)
    lea tb_hint_blank(%pc), %a0
    bra.s 1b

tb_hint_text:                               | 16 characters at most, glyphs the ROM's font has (and the port's '=' and '+': tools/faxanadu_text.py ST_GLYPHS)
    .ifdef JOYPAD
    .asciz "YES=FIRE  NO=ALT"                  | the disk: in a box fire and Space are A, Alternate and Esc are B (src/frame.s)
    .else
    .asciz "YES=SPACE NO=ALT"                  | the test builds: Space is A, Alternate (and the stick's fire) B
    .endif
tb_hint_blank:
    .asciz "                "
    .even


| The Mattock's hint: while the Mattock is the item in hand and he stands on the ground in front of the block it breaks (use_mattock's test in items.s:
| the block beside him the way he faces, at his height, is the area's first Mattock block), "DOWN", "+" and "FIRE" are written in the left margin under
| the HUD (lines MH_LINE on, free of the bars, the time and the trainer's words), in the screen being drawn (a4), every pass; when that is no longer so the
| two screens are blanked there in the next two passes. The margin is never touched by the sprites, so nothing flickers; nothing waits. When the Mattock has
| been used it is no longer in hand, so the hint does not come again. Cost: a few compares a pass, and 12 glyphs (about 3,000 cycles) while it shows.
    .equ MH_LINE, 136
mattock_hint:
    movem.l %d0-%d6/%a0-%a3, -(%sp)
    bsr.s mh_test
    lea mh_count(%pc), %a0
    tst.w %d0
    beq.s 1f
    move.w #2, (%a0)
    bsr.w text_color
    lea mh_text(%pc), %a2
    bra.s 2f
1:  tst.w (%a0)
    beq.s 9f
    subq.w #1, (%a0)
    lea mh_blank(%pc), %a2
2:  moveq #0, %d6
    moveq #0, %d5                           | the cell: 0 to 11, four a line
3:  move.b (%a2,%d5.w), %d0
    move.w %d5, %d1
    andi.w #3, %d1                          | cells 0, 1 in group 0 (bytes 0, 1), 2, 3 in group 1 (bytes 8, 9)
    move.w %d1, %d2
    andi.w #1, %d2
    lsr.w #1, %d1
    lsl.w #3, %d1
    add.w %d2, %d1
    move.w %d5, %d2
    lsr.w #2, %d2
    mulu.w #10*STRIDE, %d2
    add.w %d2, %d1
    addi.w #MH_LINE*STRIDE, %d1
    lea (%a4,%d1.w), %a1
    bsr.w text_glyph
    addq.w #1, %d5
    cmpi.w #12, %d5
    bne.s 3b
9:  movem.l (%sp)+, %d0-%d6/%a0-%a3
    rts

| d0.w = 1 when the Mattock would break a block if it were used now (use_item and use_mattock: alive, on the ground, the block in front). Clobbers d0-d3, a0-a1.
mh_test:
    moveq #0, %d0
    move.b inv+INV_ITEM(%pc), %d1
    cmpi.b #9, %d1                          | the Mattock in hand (use_item)
    bne.s 9f
    move.w hero_dead(%pc), %d1
    bne.s 9f
    move.b hero_x+19(%pc), %d1              | not jumping (bit 0), not falling (bit 2)
    andi.b #5, %d1
    bne.s 9f
    move.w hero_x(%pc), %d1                 | use_mattock: the column in front of him
    move.w hero_flip(%pc), %d3
    beq.s 1f
    addi.w #16, %d1
    bra.s 2f
1:  subq.w #1, %d1
2:  andi.w #0xFF, %d1
    cmpi.w #0xF0, %d1
    bcc.s 9f
    lsr.w #4, %d1
    move.w hero_y(%pc), %d2
    andi.w #0xFF, %d2
    lsr.w #4, %d2
    cmpi.w #13, %d2                         | (rows 13 to 15 are zeros: use_mattock's block id 0, never the Mattock's)
    bcc.s 9f
    lsl.w #4, %d2
    add.w %d1, %d2
    move.w cur_screen(%pc), %d1
    mulu.w #208, %d1
    movea.l pkg_ptr+PKG_SCREENS(%pc), %a0
    adda.l %d1, %a0
    move.b (%a0,%d2.w), %d3
    move.w cur_area(%pc), %d1
    andi.w #7, %d1
    lsl.w #2, %d1
    lea game_start(%pc), %a1                | items_data is out of this code's reach
    adda.l #items_data+ITEMS_MATTOCK, %a1
    cmp.b (%a1,%d1.w), %d3
    bne.s 9f
    moveq #1, %d0
9:  rts

mh_text:
    .ascii "DOWN +  FIRE"                     | three lines of four (the font has no '+': ST_GLYPHS adds it)
mh_blank:
    .ascii "            "
    .even
mh_count:
    .word 0                                 | passes in which the margin is still to be blanked
