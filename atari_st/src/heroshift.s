| The hero's images shifted in advance (HERO_SHIFT: the 1 MB ST build only, make MACHINE=st1m; AGENTS.md 5l, PLAN.md H3). Assembled only in that build.
| In .text.late, behind machine.s: it reaches no variable of .data (its own are here), so it costs the code in front of it nothing.
|
| en_blit shifts every line of a tile while it draws it (two byte columns, about 2,400 cycles a tile that is not on a byte boundary). Here a cell of the
| hero (one tile, or two tiles side by side as his body has them in every row) is kept already shifted for one of the seven pixel offsets in a byte:
| three byte columns (two for one tile) of 8 lines, each line a long that says what stays of the screen (the mask in each plane's byte) and a long of the
| pixels (the four planes' bytes, as movep.l reads and writes a byte column). Drawing it is `movep.l / and.l / or.l / movep.l` a column and line.
|
| All of his images at every offset do not fit the memory a 1 MB machine has left (up to 99 cells an equipment, 7 offsets, 198 bytes: 137 KB), so the
| cells are kept in slots that are made when a cell is first drawn at an offset and given to another cell when the memory is full:
|   - the index: a word for every image and offset (the cell's left tile), 0 or the slot that holds it;
|   - a slot: the index entry it belongs to, the image of the right tile (-1: one tile), when it was last drawn, and the 192 bytes of the columns;
|   - a cell that has no slot takes one that was never used, else the one of 8 slots (the next 8 each time) that was not drawn for the longest time. A
|     single tile (the weapon, the shield) only takes a slot that was not drawn for HS_OLD calls: the pairs of the body save three times as much.
| The start-up (hs_room) gives the slots the memory that is left, HS_MIN_SLOTS at least (else the program says it needs more memory) and
| HS_MAX_SLOTS at most. hero_sync gives them all back when it makes the images again (hs_flush).
|
| The picture is en_blit's in every case. Left to en_blit (and bh_tile): a tile on a byte boundary, a tile cut at the top or the bottom of the window,
| a tile that starts outside the playfield or whose right neighbour does, the parts behind the background and the dissolving hero.

    .ifndef MEM1M
    .error "HERO_SHIFT is for the 1 MB build (MEM1M): the start-up check and its message are machine.s's"
    .endif
    .ifdef STE
    .error "HERO_SHIFT is for the 1 MB ST build only: the STE build draws with the blitter"
    .endif

    .equ HS_KEY, 0                          | a slot: the offset of its index entry
    .equ HS_PARTNER, 2                      | the image of the right tile, -1 for a cell of one tile
    .equ HS_STAMP, 4                        | hs_now when it was last drawn
    .equ HS_DATA, 6                         | three columns of 8 lines: what stays (a long), the pixels (a long)
    .equ HS_SLOT_BYTES, HS_DATA+3*8*8
    .equ HS_INDEX_BYTES, 256*7*2            | a word for each image and offset 1 to 7
    .equ HS_MIN_SLOTS, 64                   | the fewest the build starts with (16 KB with the index)
    .ifdef HS_SLOTS                         | (tests: --defsym HS_SLOTS=n keeps n slots at most, so that slots change hands)
    .equ HS_MAX_SLOTS, HS_SLOTS
    .else
    .equ HS_MAX_SLOTS, 648                  | a slot's number in the index is its offset / 2 + 1, a word
    .endif
    .equ HS_KEEP_BYTES, 2048                | left free of what TOS gave the program
    .equ HS_SAMPLE, 8                       | the slots looked at for the one to give away
    .equ HS_OLD, 512                        | a single tile takes a slot not drawn for this many calls of hs_part (three or four seconds)
    .equ HS_EVERY, 3                        | a cell is made in every third call of hs_part at most (about one a frame): making a pair costs about 3,300 cycles,
                                            | 1,000 more than drawing it the old way would have, and a pass near the frame's end must not come late for it
    .if HS_MAX_SLOTS < HS_SAMPLE
    .error "HS_SLOTS: at least HS_SAMPLE slots"
    .endif
    .if HS_MAX_SLOTS < HS_MIN_SLOTS
    .equ HS_NEED_SLOTS, HS_MAX_SLOTS
    .else
    .equ HS_NEED_SLOTS, HS_MIN_SLOTS        | what the start-up asks for: HS_INDEX_BYTES + HS_NEED_SLOTS * HS_SLOT_BYTES
    .endif
    .if (HS_MAX_SLOTS*HS_SLOT_BYTES)/2+1 > 0xFFFF
    .error "HS_MAX_SLOTS: a slot's number no longer fits a word"
    .endif

    .section .text.late,"ax"
    .even
hs_vars:
    .equ HS_INDEX, 0
hs_index:
    .long 0                                 | the index, less 2 (the entry of image i and offset p is at (i * 7 + p) * 2)
    .equ HS_SLOTS_AT, 4
hs_slots:
    .long 0                                 | the first slot, less 2 (a slot's number * 2 from here is the slot)
    .equ HS_END, 8
hs_end:
    .long 0                                 | the end of the slots
    .equ HS_FREE, 12
hs_free:
    .long 0                                 | the first slot that was never used (hs_end: none)
    .equ HS_HAND, 16
hs_hand:
    .long 0                                 | where the next 8 slots are looked at
    .equ HS_IMAGES, 20
hs_images:
    .long 0                                 | the hero's images (hero_ram + HERO_IMAGES_AT)
    .equ HS_X, 24
hs_x:
    .word 0                                 | the part's x and line on the screen (the pose's offsets are from them)
hs_y:
    .word 0
    .equ HS_NOW, 28
hs_now:
    .word 0                                 | counts the calls of hs_part
    .equ HS_CLEARED, 32
    .equ HS_CREDIT, 30
hs_credit:
    .word 0                                 | calls of hs_part since a cell was made (HS_EVERY at most): a cell is made only at HS_EVERY
hs_cleared:
    .word 0                                 | not 0: the index was cleared (hs_flush, once)

| (the start-up, after mach_check) a3 = the basepage. Out: d0 = what the program keeps of the memory from the basepage on (the start-up's Mshrink): the
| image, the basepage, the buffers, the package's room, the people's pictures and the store as in the other 1 MB build, then the index and the slots,
| as many as the memory has (HS_KEEP_BYTES stay free), HS_MAX_SLOTS at most; with less than HS_MIN_SLOTS the program says it needs more memory and
| ends (mach_fail). Keeps every other register.
hs_room:
    movem.l %d1-%d2/%a0-%a2, -(%sp)
    move.l #image_size+0x100+BUFFER_BYTES+PACKAGE_SPAN+NPC_RAM_BYTES+STORE_BYTES+1, %d0
    bclr #0, %d0                            | (the store ends below this: the buffers start at the first 256-byte boundary behind the image)
    move.l 4(%a3), %d1                      | p_hitpa
    sub.l %a3, %d1
    sub.l %d0, %d1                          | what is left
    subi.l #HS_INDEX_BYTES+HS_NEED_SLOTS*HS_SLOT_BYTES, %d1
    bpl.s 1f
    lea mach_no_memory(%pc), %a2
    bra.w mach_fail
1:  moveq #HS_NEED_SLOTS, %d2
    .if HS_MAX_SLOTS > HS_NEED_SLOTS
    subi.l #HS_KEEP_BYTES, %d1
    bmi.s 3f                                | (the fewest: nothing is kept free)
    cmpi.l #(HS_MAX_SLOTS-HS_NEED_SLOTS)*HS_SLOT_BYTES, %d1
    bcs.s 2f
    move.l #(HS_MAX_SLOTS-HS_NEED_SLOTS)*HS_SLOT_BYTES, %d1
2:  divu.w #HS_SLOT_BYTES, %d1
    add.w %d1, %d2
    .endif
3:  lea hs_vars(%pc), %a0
    lea (%a3,%d0.l), %a1
    subq.l #2, %a1
    move.l %a1, HS_INDEX(%a0)
    lea HS_INDEX_BYTES(%a1), %a1
    move.l %a1, HS_SLOTS_AT(%a0)
    addq.l #2, %a1
    move.l %a1, HS_FREE(%a0)
    move.l %a1, HS_HAND(%a0)
    mulu.w #HS_SLOT_BYTES, %d2
    adda.l %d2, %a1
    move.l %a1, HS_END(%a0)
    addi.l #HS_INDEX_BYTES, %d0
    add.l %d2, %d0
    movem.l (%sp)+, %d1-%d2/%a0-%a2
    rts

| The images were made again (hero_sync: other equipment or other colours): no cell is kept. The first time (the start-up) the index is cleared; after
| that only the slots are given back, which takes no time in a door: an index entry counts only while its slot is in use and names it (hs_find).
| Keeps every register.
hs_flush:
    movem.l %d0-%d1/%a0-%a1, -(%sp)
    lea hs_vars(%pc), %a1
    movea.l HS_SLOTS_AT(%a1), %a0
    addq.l #2, %a0
    move.l %a0, HS_FREE(%a1)
    move.l %a0, HS_HAND(%a1)
    tst.w HS_CLEARED(%a1)
    bne.s 2f
    st HS_CLEARED(%a1)
    movea.l HS_INDEX(%a1), %a0
    addq.l #2, %a0
    moveq #0, %d1
    move.w #HS_INDEX_BYTES/16-1, %d0
1:  move.l %d1, (%a0)+
    move.l %d1, (%a0)+
    move.l %d1, (%a0)+
    move.l %d1, (%a0)+
    dbra %d0, 1b
2:  movem.l (%sp)+, %d0-%d1/%a0-%a1
    rts

    .macro HS_COLUMN                        | a0 = the byte column's first line on the screen, a1 = the column's 8 lines in the slot (moved on)
    .set hs_n, 0
    .rept 8
    movep.l hs_n*STRIDE(%a0), %d0
    and.l (%a1)+, %d0
    or.l (%a1)+, %d0
    movep.l %d0, hs_n*STRIDE(%a0)
    .set hs_n, hs_n + 1
    .endr
    .endm

| A part of the hero that is all in front of the background, drawn whole (hero_draw_part jumps here): a3 = en_blit's table, a4 = the screen, a6 = the
| pose's list of tiles (x, line, image: words, ended by -1), d6 = -1. Clobbers d0-d7, a0-a2, a5, a6. The hero's place and images are read from .data
| through the image's start (as WATER_BASE, water.s: hero.s has no reach to spare for loading them). In the loop d4 to d7 are en_blit's constants as
| it keeps them from tile to tile (d6 = -1: not made), for the tiles that go its way.
hs_part:
    lea 77f(%pc), %a2
77: suba.l #77b, %a2                        | where the image starts
    lea hs_vars(%pc), %a5
    move.w hero_x(%a2), HS_X(%a5)
    move.w hero_y(%a2), %d0
    sub.w camera(%a2), %d0
    move.w %d0, HS_X+2(%a5)
    movea.l hero_ram(%a2), %a2
    lea HERO_IMAGES_AT(%a2), %a2
    move.l %a2, HS_IMAGES(%a5)
    addq.w #1, HS_NOW(%a5)
    cmpi.w #HS_EVERY, HS_CREDIT(%a5)
    bcc.s hs_next
    addq.w #1, HS_CREDIT(%a5)
hs_next:
    move.w (%a6)+, %d0
    bmi.w hs_done
    add.w hs_x(%pc), %d0
    move.w (%a6)+, %d1
    add.w hs_y(%pc), %d1
    move.w (%a6)+, %d3                      | the image
    moveq #7, %d2
    and.w %d0, %d2                          | p, the pixel in the byte
    beq.s hs_old                            | on a byte boundary: en_blit does not shift
    cmpi.w #LEFT_BYTES*2, %d0
    blt.s hs_old                            | (not drawn)
    cmpi.w #288, %d0
    bge.s hs_old
    cmpi.w #WIN_TOP, %d1
    blt.s hs_old                            | cut at the top or the bottom
    cmpi.w #SCREEN_LINES-8, %d1
    bgt.s hs_old
    movea.w #-1, %a2                        | the right tile: none
    tst.w (%a6)                             | the next tile of the list makes a pair with this one when it is on the same line 8 pixels to the right, or to
    bmi.s hs_find                           | the left (the poses that face the other way list a row's right tile first)
    movea.w 2(%a6), %a0
    cmpa.w -4(%a6), %a0
    bne.s hs_find
    movea.w (%a6), %a0
    suba.w -6(%a6), %a0
    cmpa.w #8, %a0
    beq.s 1f
    cmpa.w #-8, %a0
    bne.s hs_find
    cmpi.w #LEFT_BYTES*2+8, %d0
    blt.s hs_old                            | (the left tile starts outside the playfield and is not drawn: this one alone, as en_blit draws it)
    movea.w %d3, %a2                        | this one is the right tile
    move.w 4(%a6), %d3
    subq.w #8, %d0
    addq.l #6, %a6
    bra.s hs_find
1:  cmpi.w #288-8, %d0
    bge.s hs_old                            | (the right tile starts in the margin and is not drawn)
    movea.w 4(%a6), %a2
    addq.l #6, %a6
    bra.s hs_find
hs_both_old:                                | the cell as it was drawn before: the left tile, and the right one (a2) when there is one
    move.l %a2, %d2
    bmi.s hs_old
    movem.w %d0-%d2, -(%sp)
    mulu.w #SPRITE_IMAGE_BYTES, %d3
    movea.l hs_images(%pc), %a1
    adda.l %d3, %a1
    bsr.w en_blit
    movem.w (%sp)+, %d0-%d1/%d3
    addq.w #8, %d0
hs_old:                                     | the tile as it was drawn before: d0 = x, d1 = line, d3 = the image
    mulu.w #SPRITE_IMAGE_BYTES, %d3
    movea.l hs_images(%pc), %a1
    adda.l %d3, %a1
    bsr.w en_blit
    bra.w hs_next
hs_find:                                    | d0 = x, d1 = line, d2 = p, d3 = the left tile's image, a2 = the right one's or -1
    lsl.w #3, %d3
    add.w %d3, %d2
    lsr.w #3, %d3
    sub.w %d3, %d2
    add.w %d2, %d2                          | (image * 7 + p) * 2
    movea.l hs_index(%pc), %a5
    adda.w %d2, %a5                         | the cell's index entry
    moveq #0, %d2
    move.w (%a5), %d2
    beq.w hs_miss
    add.l %d2, %d2
    movea.l hs_slots(%pc), %a1
    adda.l %d2, %a1                         | its slot
    cmpa.l hs_free(%pc), %a1
    bcc.w hs_miss                           | (an entry from before hs_flush: the slot is not in use)
    move.l %a5, %d2
    sub.l hs_index(%pc), %d2
    cmp.w HS_KEY(%a1), %d2
    bne.w hs_miss                           | (or another cell has it since)
    cmpa.w HS_PARTNER(%a1), %a2
    beq.s hs_draw
    lea hs_credit(%pc), %a0                 | the same left tile with another right one: made again in this slot
    cmpi.w #HS_EVERY, (%a0)
    bcs.s hs_both_old
    clr.w (%a0)
    bra.w hs_fill
hs_draw:                                    | d0 = x, d1 = line, a2 = the right tile or -1, a1 = the slot
    move.w hs_now(%pc), HS_STAMP(%a1)
    mulu.w #STRIDE, %d1
    lea (%a4,%d1.l), %a0
    lsr.w #3, %d0                           | the byte column c: the group is c >> 1 (8 bytes), the byte in its words c & 1
    moveq #1, %d2
    and.w %d0, %d2
    eor.w %d2, %d0
    lsl.w #2, %d0
    add.w %d2, %d0
    adda.w %d0, %a0
    addq.l #HS_DATA, %a1
    moveq #1, %d3                           | to the next byte column: 1 (the same word of each plane), then 7 (the next group); 7, then 1 from an odd byte
    tst.w %d2
    beq.s 1f
    moveq #7, %d3
1:  HS_COLUMN
    adda.w %d3, %a0
    HS_COLUMN
    move.l %a2, %d2
    bmi.w hs_next                           | one tile: two columns
    eori.w #6, %d3
    adda.w %d3, %a0
    HS_COLUMN
    bra.w hs_next
hs_done:
    rts

| The cell has no slot: a5 = its index entry, d3 = the left image, a2 = the right one or -1 (d0 and d1 are kept for hs_draw).
hs_miss:
    moveq #HS_EVERY, %d2
    cmp.w hs_credit(%pc), %d2
    bhi.w hs_both_old                       | a cell was made a moment ago: this one the old way, and a slot another time
    movea.l hs_free(%pc), %a1
    cmpa.l hs_end(%pc), %a1
    bcc.s 1f
    lea hs_free(%pc), %a0                   | a slot that was never used
    addi.l #HS_SLOT_BYTES, (%a0)
    bra.s 7f
1:  moveq #-1, %d6                          | (d4 and d5 are used here: en_blit's constants are gone)
    movea.l hs_hand(%pc), %a0               | of the next HS_SAMPLE slots the one that was not drawn for the longest time
    movea.l %a0, %a1
    move.w hs_now(%pc), %d4
    sub.w HS_STAMP(%a0), %d4
    moveq #HS_SAMPLE-2, %d5
2:  bsr.s hs_step
    move.w hs_now(%pc), %d2
    sub.w HS_STAMP(%a0), %d2
    cmp.w %d4, %d2
    bls.s 3f
    move.w %d2, %d4
    movea.l %a0, %a1
3:  dbra %d5, 2b
    bsr.s hs_step
    move.l %a0, %d5
    lea hs_hand(%pc), %a0
    move.l %d5, (%a0)
    move.l %a2, %d2
    bpl.s 4f
    cmpi.w #HS_OLD, %d4
    bcs.w hs_old                            | one tile does not take a slot that is in use
4:  move.w HS_KEY(%a1), %d2
    movea.l hs_index(%pc), %a0
    clr.w (%a0,%d2.w)                       | the cell that had the slot has none now
7:  lea hs_credit(%pc), %a0
    clr.w (%a0)
    move.l %a5, %d2
    sub.l hs_index(%pc), %d2
    move.w %d2, HS_KEY(%a1)
    move.l %a1, %d2
    sub.l hs_slots(%pc), %d2
    lsr.l #1, %d2
    move.w %d2, (%a5)
hs_fill:
    move.w %a2, HS_PARTNER(%a1)
    bsr.s hs_make
    bra.w hs_draw

hs_step:                                    | a0 = a slot: the next one, the first after the last
    lea HS_SLOT_BYTES(%a0), %a0
    cmpa.l hs_end(%pc), %a0
    bcs.s 1f
    movea.l hs_slots(%pc), %a0
    addq.l #2, %a0
1:  rts

| Makes the columns of a cell: a1 = the slot, d3 = the left image, a2 = the right one or -1, d0 = x, a3 = en_blit's table (a mask byte to the long that
| has it inverted in every byte). The same arithmetic as en_blit's lines: a column of the left tile is (L >> p) with what stays (~m >> p) and the top p
| bits, the next (L << 8 - p) with (~m << 8 - p) and the low 8 - p bits; the right tile's first column falls on the left one's second.
| Keeps d0, d1, a1 to a4, a6; d4 to d7 are en_blit's constants for p afterwards.
hs_make:
    movem.l %d0-%d1/%a1-%a2/%a4/%a6, -(%sp)
    moveq #7, %d6
    and.w %d0, %d6
    EN_MASKS                                | d7 = 8 - p, d4 = the low 8 - p bits of every byte, d5 = the top p bits
    lea HS_DATA(%a1), %a5
    movea.l hs_images(%pc), %a0
    mulu.w #SPRITE_IMAGE_BYTES, %d3
    adda.l %d3, %a0                         | the left image's 8 mask bytes
    lea 8(%a0), %a1                         | and its lines (the four plane bytes)
    movea.l %a1, %a6                        | (where the mask bytes end)
    move.l %a2, %d2
    bmi.w hs_make_one
    mulu.w #SPRITE_IMAGE_BYTES, %d2
    movea.l hs_images(%pc), %a2
    adda.l %d2, %a2
    lea 8(%a2), %a4
1:  moveq #0, %d0
    move.b (%a0)+, %d0
    add.w %d0, %d0
    add.w %d0, %d0
    move.l (%a3,%d0.w), %d0
    move.l %d0, %d1
    lsr.l %d6, %d0
    or.l %d5, %d0
    move.l %d0, (%a5)+                      | column 0: what stays
    lsl.l %d7, %d1
    or.l %d4, %d1                           | (column 1, the left tile's part)
    move.l (%a1)+, %d0
    move.l %d0, %d2
    lsr.l %d6, %d0
    and.l %d4, %d0
    move.l %d0, (%a5)+                      | column 0: the pixels
    lsl.l %d7, %d2
    and.l %d5, %d2
    moveq #0, %d0
    move.b (%a2)+, %d0
    add.w %d0, %d0
    add.w %d0, %d0
    move.l (%a3,%d0.w), %d0
    move.l %d0, %d3
    lsr.l %d6, %d0
    or.l %d5, %d0
    and.l %d1, %d0
    move.l %d0, 64-8(%a5)                   | column 1: what stays
    lsl.l %d7, %d3
    or.l %d4, %d3
    move.l %d3, 128-8(%a5)                  | column 2: what stays
    move.l (%a4)+, %d0
    move.l %d0, %d3
    lsr.l %d6, %d0
    and.l %d4, %d0
    or.l %d2, %d0
    move.l %d0, 64-4(%a5)                   | column 1: the pixels
    lsl.l %d7, %d3
    and.l %d5, %d3
    move.l %d3, 128-4(%a5)                  | column 2: the pixels
    cmpa.l %a6, %a0
    bne.s 1b
    bra.s 9f
hs_make_one:
2:  moveq #0, %d0
    move.b (%a0)+, %d0
    add.w %d0, %d0
    add.w %d0, %d0
    move.l (%a3,%d0.w), %d0
    move.l %d0, %d1
    lsr.l %d6, %d0
    or.l %d5, %d0
    move.l %d0, (%a5)+
    lsl.l %d7, %d1
    or.l %d4, %d1
    move.l (%a1)+, %d0
    move.l %d0, %d2
    lsr.l %d6, %d0
    and.l %d4, %d0
    move.l %d0, (%a5)+
    move.l %d1, 64-8(%a5)
    lsl.l %d7, %d2
    and.l %d5, %d2
    move.l %d2, 64-4(%a5)
    cmpa.l %a6, %a0
    bne.s 2b
9:  movem.l (%sp)+, %d0-%d1/%a1-%a2/%a4/%a6
    rts
    .text
