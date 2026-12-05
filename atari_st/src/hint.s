| Key hints (the author, 3 Dec 2026): the keys that answer a yes-or-no question, under its text (tb_hint, called by town.s's message printer), and the
| keys that use the Mattock, in the left margin while he stands in front of the wall it breaks (mattock_hint, from the main loop).
| First in .text.early after the playfield's code (viewer.s): code here moves everything behind it together and costs no reach (AGENTS.md 5i).

    .section .text.early,"ax"
| The keys of a yes-or-no question (the author, 3 Dec 2026: the ROM shows only a question mark and wants A or B). When a question has been typed the box
| grows by 8 lines at the bottom (to 56: 144 + 56 is the window's last line) and its fifth line says which keys answer; the text above is not touched. Drawn once
| (TB_HINT); tb_hint_off puts the box back when it is answered: the 8 lines under it from the other screen (the scene without the box), the box's own bottom again.
tb_hint:
    movem.l %d0-%d2/%a0/%a3, -(%sp)
    lea tb_vars(%pc), %a0
    tst.w TB_HINT(%a0)
    bne.s 9f
    move.w #1, TB_HINT(%a0)
    bsr.w shown_screen
    movea.l %a3, %a0
    moveq #0, %d0                           | the top edge's two lines are the new bottom edge
    moveq #TB_HEIGHT+6, %d1
    bsr.w tb_copy_line
    moveq #1, %d0
    moveq #TB_HEIGHT+7, %d1
    bsr.w tb_copy_line
    moveq #TB_HEIGHT-6, %d0                 | a line of the inside (under the text, beside it the two edges)
    moveq #TB_HEIGHT-5, %d1
1:  bsr.w tb_copy_line
    addq.w #1, %d1
    cmpi.w #TB_HEIGHT+6, %d1
    bne.s 1b
    lea tb_hint_text(%pc), %a0
    moveq #0, %d1
    moveq #TB_ROWS, %d2                     | the fifth line of the text area
2:  move.b (%a0)+, %d0
    beq.s 9f
    bsr.w tb_cell_char
    addq.w #1, %d1
    bra.s 2b
9:  movem.l (%sp)+, %d0-%d2/%a0/%a3
    rts

tb_hint_off:
    movem.l %d0-%d1/%a0/%a3, -(%sp)
    lea tb_vars(%pc), %a0
    tst.w TB_HINT(%a0)
    beq.s 9f
    clr.w TB_HINT(%a0)
    bsr.w shown_screen
    movea.l buf_a(%pc), %a0                 | the other screen: the scene as it was before the box
    cmpa.l %a0, %a3
    bne.s 1f
    movea.l buf_b(%pc), %a0
1:  moveq #TB_HEIGHT, %d0
2:  move.w %d0, %d1
    bsr.w tb_copy_line
    addq.w #1, %d0
    cmpi.w #TB_HEIGHT+8, %d0
    bne.s 2b
    movea.l %a3, %a0
    moveq #TB_HEIGHT-6, %d0                 | the inside under the fourth line again, and the bottom edge
    moveq #TB_HEIGHT-5, %d1
3:  bsr.w tb_copy_line
    addq.w #1, %d1
    cmpi.w #TB_HEIGHT-2, %d1
    bne.s 3b
    moveq #0, %d0
    bsr.w tb_copy_line
    moveq #1, %d0
    moveq #TB_HEIGHT-1, %d1
    bsr.w tb_copy_line
9:  movem.l (%sp)+, %d0-%d1/%a0/%a3
    rts

| d0 = a line of the box (counted from its top) in the screen a0, d1 = a line of the box in the screen a3: the box's 160 pixels of it copied. Keeps every register.
tb_copy_line:
    movem.l %d0-%d2/%a0-%a1, -(%sp)
    move.w tb_vars+TB_Y(%pc), %d2
    add.w %d2, %d0
    add.w %d2, %d1
    mulu.w #STRIDE, %d0
    mulu.w #STRIDE, %d1
    adda.l %d0, %a0
    lea TB_GROUP*8(%a0), %a0
    lea (%a3,%d1.l), %a1
    lea TB_GROUP*8(%a1), %a1
    moveq #TB_GROUPS*2-1, %d2
1:  move.l (%a0)+, (%a1)+
    dbra %d2, 1b
    movem.l (%sp)+, %d0-%d2/%a0-%a1
    rts

tb_hint_text:                               | 16 characters at most, glyphs the ROM's font has (and the port's '=' and '+': tools/faxanadu_text.py ST_GLYPHS)
    .ifdef JOYPAD
    .asciz "YES=FIRE  NO=ALT"                  | the disk: in a box fire and Space are A, Alternate and Esc are B (src/frame.s)
    .else
    .asciz "YES=SPACE NO=ALT"                  | the test builds: Space is A, Alternate (and the stick's fire) B
    .endif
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
