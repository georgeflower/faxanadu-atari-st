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
| The picture is en_blit's (bh_tile's behind the background) in every case. Left to en_blit and bh_tile: a tile on a byte boundary in front, a tile cut at
| the top or the bottom of the window, a tile that starts outside the playfield or whose right neighbour does,
| and the dissolving hero (hero_draw_part); a single tile that is behind is drawn by en_blit_h with a kept window (hs_bsingle). A pair that is behind is drawn from its slot with the background's masks
| applied at draw time (hs_behind; on a byte boundary from the images, hs_behind0).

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
    .equ HS_BV, 34
hs_bv:
    .word 0                                 | behind_v of the part being drawn (0: all of it in front)
    .equ HS_BASE, 36
hs_base:
    .long 0                                 | where the image starts (the variables of .data are reached from it)
    .equ HS_PKEY, 40
hs_pkey:
    .long 0                                 | the package: cur_area and cur_pal (a part with a half behind the background)
    .equ HS_BPART, 44
hs_bpart:
    .long 0                                 | and bh_part, where its masks are
hs_wnext:
    .long 0                                 | the window that is made next (hs_wget; 0: the first)

| (the start-up, after mach_check) a3 = the basepage. Out: d0 = what the program keeps of the memory from the basepage on (the start-up's Mshrink): the
| image, the basepage, the buffers, the package's room, the people's pictures and the store as in the other 1 MB build, then the index and the slots,
| as many as the memory has (HS_KEEP_BYTES stay free), HS_MAX_SLOTS at most; with less than HS_MIN_SLOTS the program says it needs more memory and
| ends (mach_fail). Keeps every other register.
hs_room:
    movem.l %d1-%d2/%a0-%a2, -(%sp)
    move.l #image_size+0x100+BUFFER_BYTES+PACKAGE_SPAN+NPC_RAM_BYTES+STORE_BYTES+1, %d0
    bclr #0, %d0                            | (the store ends below this: the buffers start at the first 256-byte boundary behind the image)
    move.l mach_top(%pc), %d1               | p_hitpa, or TOS's screen when the memory given reaches into it (mach_check: TOWN.DAT lies there)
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

| A part of the hero (hero_draw_part jumps here unless he is dissolving; behind_set has set behind_v): a3 = en_blit's table, a4 = the screen, a6 = the
| pose's list of tiles (x, line, image: words, ended by -1), d6 = -1. Clobbers d0-d7, a0-a2, a5, a6. The hero's place and images, behind_v and bh_cache
| are read from .data through the image's start (as WATER_BASE, water.s: hero.s has no reach to spare for loading them). In the loop d4 to d7 are en_blit's constants as
| it keeps them from tile to tile (d6 = -1: not made), for the tiles that go its way.
hs_part:
    lea 77f(%pc), %a2
77: suba.l #77b, %a2                        | where the image starts
    lea hs_vars(%pc), %a5
    move.l %a2, HS_BASE(%a5)
    move.w behind_v(%a2), HS_BV(%a5)
    move.w hero_x(%a2), HS_X(%a5)
    move.w hero_y(%a2), %d0
    sub.w camera(%a2), %d0
    move.w %d0, HS_X+2(%a5)
    movea.l hero_ram(%a2), %a2
    lea HERO_IMAGES_AT(%a2), %a2
    move.l %a2, HS_IMAGES(%a5)
    addq.w #1, HS_NOW(%a5)
    cmpi.w #HS_EVERY, HS_CREDIT(%a5)
    bcc.s 1f
    addq.w #1, HS_CREDIT(%a5)
1:  tst.w HS_BV(%a5)
    beq.s hs_next0
    movea.l HS_BASE(%a5), %a0               | a half of the part is behind the background: the loop's second copy, and what the windows are checked with
    move.w cur_area(%a0), %d0
    swap %d0
    move.w cur_pal(%a0), %d0
    move.l %d0, HS_PKEY(%a5)
    move.l bh_cache+BH_PART(%a0), HS_BPART(%a5)
    bra.w hs_next1

| The loop over the part's tiles, twice: b = 0 for a part that is all in front, b = 1 for one with a half behind the background, whose tiles that go the
| old way go through bh_tile, whose tiles on a byte boundary go to hs_behind0, whose single tiles that are behind go the old way, and whose pairs are drawn by
| hs_behind. The two share hs_front (it goes on at a5), hs_miss and hs_make.
    .macro HS_LOOP b
hs_next\b:
    move.w (%a6)+, %d0
    bmi.w hs_done
    add.w hs_x(%pc), %d0
    move.w (%a6)+, %d1
    add.w hs_y(%pc), %d1
    move.w (%a6)+, %d3                      | the image
    moveq #7, %d2
    and.w %d0, %d2                          | p, the pixel in the byte
    .if \b == 0
    beq.s hs_old\b                          | on a byte boundary: en_blit does not shift
    .endif
    cmpi.w #LEFT_BYTES*2, %d0
    blt.s hs_old\b                          | (not drawn)
    cmpi.w #288, %d0
    bge.s hs_old\b
    cmpi.w #WIN_TOP, %d1
    blt.s hs_old\b                          | cut at the top or the bottom
    cmpi.w #SCREEN_LINES-8, %d1
    bgt.s hs_old\b
    movea.w #-1, %a2                        | the right tile: none
    tst.w (%a6)                             | the next tile of the list makes a pair with this one when it is on the same line 8 pixels to the right, or to
    bmi.s hs_one\b                          | the left (the poses that face the other way list a row's right tile first)
    movea.w 2(%a6), %a0
    cmpa.w -4(%a6), %a0
    bne.s hs_one\b
    movea.w (%a6), %a0
    suba.w -6(%a6), %a0
    cmpa.w #8, %a0
    beq.s 1f
    cmpa.w #-8, %a0
    bne.s hs_one\b
    cmpi.w #LEFT_BYTES*2+8, %d0
    blt.s hs_old\b                          | (the left tile starts outside the playfield and is not drawn: this one alone, as en_blit draws it)
    movea.w %d3, %a2                        | this one is the right tile
    move.w 4(%a6), %d3
    subq.w #8, %d0
    addq.l #6, %a6
    bra.s hs_pair\b
1:  cmpi.w #288-8, %d0
    bge.s hs_old\b                          | (the right tile starts in the margin and is not drawn)
    movea.w 4(%a6), %a2
    addq.l #6, %a6
    bra.s hs_pair\b
hs_both_old\b:                              | the cell as it was drawn before: the left tile, and the right one (a2) when there is one
    move.l %a2, %d2
    bmi.s hs_old\b
    movem.w %d0-%d2, -(%sp)
    mulu.w #SPRITE_IMAGE_BYTES, %d3
    movea.l hs_images(%pc), %a1
    adda.l %d3, %a1
    .if \b
    bsr.w hs_blit
    .else
    bsr.w en_blit
    .endif
    movem.w (%sp)+, %d0-%d1/%d3
    addq.w #8, %d0
hs_old\b:                                   | the tile as it was drawn before: d0 = x, d1 = line, d3 = the image
    mulu.w #SPRITE_IMAGE_BYTES, %d3
    movea.l hs_images(%pc), %a1
    adda.l %d3, %a1
    .if \b
    bsr.w hs_blit
    .else
    bsr.w en_blit
    .endif
    bra.w hs_next\b
hs_one\b:                                   | one tile
    .if \b
    movea.l hs_base(%pc), %a0               | its column behind the background: en_blit_h with the kept window (hs_bsingle); the shifted columns gain nothing there
    move.w %d0, %d2
    sub.w behind_ox(%a0), %d2
    asr.w #3, %d2
    andi.w #1, %d2
    btst %d2, behind_v+1(%a0)
    bne.w hs_bsingle
    moveq #7, %d2
    and.w %d0, %d2
    beq.s hs_old\b                          | (in front on a byte boundary)
    .endif
hs_pair\b:                                  | d0 = x, d1 = line, d2 = p, d3 = the left tile's image, a2 = the right one's or -1
    .if \b
    tst.w %d2
    beq.w hs_behind0                        | (a pair on a byte boundary)
    .endif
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
    beq.s hs_draw\b
    lea hs_credit(%pc), %a0                 | the same left tile with another right one: made again in this slot
    cmpi.w #HS_EVERY, (%a0)
    bcs.w hs_both_old\b
    clr.w (%a0)
    bra.w hs_fill
hs_draw\b:                                  | d0 = x, d1 = line, a2 = the right tile or -1, a1 = the slot
    move.w hs_now(%pc), HS_STAMP(%a1)
    .if \b
    move.l %a2, %d2
    bpl.w hs_behind                         | (a pair; one tile here is in front)
    .endif
    lea hs_next\b(%pc), %a5
    bra.w hs_front
    .endm

    HS_LOOP 0
    HS_LOOP 1

hs_blit:                                    | bh_tile (the part has a half behind the background: as hero_draw_part's loop, behind_tile)
    movea.l hs_base(%pc), %a5
    move.w camera(%a5), %d2
    lea bh_cache(%a5), %a5
    bra.w bh_tile
hs_front:                                   | d0 = x, d1 = line, a2 = the right tile or -1, a1 = the slot; goes on at a5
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
    bmi.s 2f                                | one tile: two columns
    eori.w #6, %d3
    adda.w %d3, %a0
    HS_COLUMN
2:  jmp (%a5)
hs_done:
    rts

| A pair of a part that has a half behind the background (behind_v, behind_ox; bh_tile is the old way): the same three columns from the slot, and on each line
| the bytes of the background's masks under it (bh_cache's window, as bh_tile makes it: set where the sprite shows) taken out of what is drawn. A column's byte
| B of the window becomes, through en_blit's table (a3: a byte to the long with it inverted in every byte), t = ~B in each plane's byte: what stays is S | t,
| and the column is scr ^ ((scr ^ P) & ~(S | t)), skipped when nothing of it is drawn (about half of them in the fog). That is en_blit_h's picture: it draws
| with the mask m & B and the pixels and-ed with it. The tile whose column is in front counts as B = $FF. d0 = x, d1 = line, a1 = the slot, a2 = the right
| tile; on a byte boundary (hs_behind0) a1 and a2 are the two images, which need no shifting: each tile's mask byte is and-ed with its byte of the window, one
| lookup a tile and line. The window comes from hs_wget (kept from frame to frame). A single tile behind is not drawn here (hs_bsingle: en_blit_h): its two
| columns with a lookup each cost more than en_blit_h, which has one lookup for both.
| Afterwards d6 = -1 (en_blit makes its constants again); goes on at hs_next1.
hs_behind0:                                 | (a pair)
    move.l %a2, %d2
    mulu.w #SPRITE_IMAGE_BYTES, %d2
    movea.l hs_images(%pc), %a1
    lea (%a1,%d2.l), %a2
    mulu.w #SPRITE_IMAGE_BYTES, %d3
    adda.l %d3, %a1
    bra.s hs_behind
hs_bfront:                                  | nothing of the cell is hidden: drawn as in front
    movea.l (%sp)+, %a6                     | (the pose's list)
    moveq #-1, %d6                          | (d4, d5 and d7 are not en_blit's constants now)
    moveq #7, %d2
    and.w %d0, %d2
    beq.s 1f
    lea hs_next1(%pc), %a5
    bra.w hs_front
1:  movem.l %d0-%d1/%a2, -(%sp)             | (on a byte boundary: the two images by en_blit, which does not shift there)
    bsr.w en_blit
    movem.l (%sp)+, %d0-%d1/%a1
    addq.w #8, %d0
    bsr.w en_blit
    bra.w hs_next1
    .macro HS_BCOL o, an, n                 | d2 = t, a1 = the slot's line, n = the line (0 or 1)
    move.l \o+\n*8(%a1), %d4
    or.l %d2, %d4                           | what stays
    not.l %d4                               | what is drawn
    beq.s 5f                                | (nothing: in the fog about half of the columns)
    movep.l \n*STRIDE(\an), %d0
    move.l \o+\n*8+4(%a1), %d2
    eor.l %d0, %d2
    and.l %d4, %d2
    eor.l %d2, %d0                          | the pixels where they are drawn, the screen's elsewhere
    movep.l %d0, \n*STRIDE(\an)
5:
    .endm
    .macro HS_BLINE n                       | the pair's three columns on line n of two (a6 = the window's word)
    moveq #0, %d1
    move.w (%a6)+, %d1
    or.w %d5, %d1
    lsl.l %d7, %d1                          | the three bytes of the line, times 4
    move.w %d1, %d2
    andi.w #0x3FC, %d2
    move.l (%a3,%d2.w), %d2
    HS_BCOL 128, %a2, \n
    move.l %d1, %d2
    lsr.l #8, %d2
    andi.w #0x3FC, %d2
    move.l (%a3,%d2.w), %d2
    HS_BCOL 64, %a5, \n
    swap %d1
    andi.w #0x3FC, %d1
    move.l (%a3,%d1.w), %d2
    HS_BCOL 0, %a0, \n
    .endm
hs_behind:
    movea.l hs_base(%pc), %a5
    move.w camera(%a5), %d4
    lea bh_cache(%a5), %a5
    move.w %d0, %d3
    sub.w BH_OX(%a5), %d3
    asr.w #3, %d3
    andi.w #1, %d3                          | the column of the left tile, counted from behind_ox (as bh_tile)
    moveq #0, %d5                           | the bytes of the window that count as $FF (the tile in front)
    btst %d3, BH_V+1(%a5)
    bne.s 1f
    move.w #0xFF00, %d5
1:  eori.w #1, %d3
    btst %d3, BH_V+1(%a5)
    bne.s 3f
    move.b #0xFF, %d5
3:  move.w %d0, %d3
    subi.w #LEFT_BYTES*2, %d3               | the window's place in the world: x (at the left tile)
    add.w %d1, %d4
    subi.w #WIN_TOP, %d4                    | and line
    move.l %a6, -(%sp)
    moveq #32, %d7                          | (a window of 32 lines: the pairs below in the same column of the body find it too)
    bsr.w hs_wget                           | a6 = the cell's 8 words
    move.w (%a6), %d6                       | the AND of the 8 words, or F: all ones when nothing is hidden, and the cell is drawn as in front
    .set hs_n, 2
    .rept 7
    and.w hs_n(%a6), %d6
    .set hs_n, hs_n + 2
    .endr
    or.w %d5, %d6
    addq.w #1, %d6
    beq.w hs_bfront
    moveq #7, %d6
    and.w %d0, %d6
    moveq #10, %d7
    sub.w %d6, %d7                          | the shift of a line's word: 8 - p, and 2 for the table's offsets
    mulu.w #STRIDE, %d1
    lea (%a4,%d1.l), %a0
    lsr.w #3, %d0                           | the byte column (as hs_draw)
    moveq #1, %d3
    and.w %d0, %d3
    eor.w %d3, %d0
    lsl.w #2, %d0
    add.w %d3, %d0
    adda.w %d0, %a0                         | column 0
    moveq #1, %d0
    tst.w %d3
    beq.s 1f
    moveq #7, %d0
1:  lea (%a0,%d0.w), %a5                    | column 1
    eori.w #6, %d0
    moveq #7, %d3
    tst.w %d6
    beq.w hs_behind_al
    addq.l #HS_DATA, %a1
    lea (%a5,%d0.w), %a2                    | column 2
    moveq #3, %d3                           | (two lines a time)
2:  HS_BLINE 0
    HS_BLINE 1
    lea 16(%a1), %a1
    lea 2*STRIDE(%a0), %a0
    lea 2*STRIDE(%a5), %a5
    lea 2*STRIDE(%a2), %a2
    dbra %d3, 2b
    bra.s 9f
hs_behind_al:                               | on a byte boundary: a1 = the left image, a2 = the right one, a0 and a5 the two columns
    move.l %a2, %d7
    sub.l %a1, %d7                          | (the right image from the left one)
    lea 8(%a1), %a2                         | the left image's lines
2:  move.w (%a6)+, %d1
    or.w %d5, %d1
    moveq #0, %d2
    move.b (%a1,%d7.w), %d2                 | the right tile's mask byte
    and.b %d1, %d2
    beq.s 3f                                | (nothing of it on this line)
    add.w %d2, %d2
    add.w %d2, %d2
    move.l (%a3,%d2.w), %d2                 | what stays
    movep.l 0(%a5), %d0
    and.l %d2, %d0
    move.l (%a2,%d7.w), %d4
    or.l %d2, %d4
    eor.l %d2, %d4
    or.l %d4, %d0
    movep.l %d0, 0(%a5)
3:  lsr.w #8, %d1
    moveq #0, %d2
    move.b (%a1)+, %d2                      | the left tile's
    and.b %d1, %d2
    beq.s 4f
    add.w %d2, %d2
    add.w %d2, %d2
    move.l (%a3,%d2.w), %d2
    movep.l 0(%a0), %d0
    and.l %d2, %d0
    move.l (%a2), %d4
    or.l %d2, %d4
    eor.l %d2, %d4
    or.l %d4, %d0
    movep.l %d0, 0(%a0)
4:  addq.l #4, %a2
    lea STRIDE(%a0), %a0
    lea STRIDE(%a5), %a5
    dbra %d3, 2b
9:  movea.l (%sp)+, %a6
    moveq #-1, %d6
    bra.w hs_next1

| A single tile whose column is behind the background (the loop's second copy): en_blit_h (bh_draw) with its window from hs_wget, which keeps it from frame
| to frame. d0 = x, d1 = line, d3 = the image; the tile is in the playfield and not cut.
hs_bsingle:
    mulu.w #SPRITE_IMAGE_BYTES, %d3
    movea.l hs_images(%pc), %a1
    adda.l %d3, %a1
    move.l %a6, -(%sp)
    move.w %d0, %d3
    subi.w #LEFT_BYTES*2, %d3
    movea.l hs_base(%pc), %a0
    move.w camera(%a0), %d4
    add.w %d1, %d4
    subi.w #WIN_TOP, %d4
    moveq #8, %d7
    bsr.w hs_wget                           | a6 = the tile's 8 words: their first bytes are its pixels
    bsr.w bh_draw
    movea.l (%sp)+, %a6
    bra.w hs_next1

| The windows of the background's masks the hero's parts lie over (behind the background), kept from frame to frame: HS_WC_N windows of up to 32 lines
| of 16 pixels, the words as bh_tile makes them (bh_cache: a bit set where the sprite shows), each with the world's x and first line, the lines it has,
| what it was made from (the package: cur_area, cur_pal and bh_part; the long of behind_tab's two entries A, B in each of the three block rows it can
| cover, and where they are) and the words. A window is found when its x is the cell's, the cell's 8 lines are in it, and all that it was made from is
| as it is now: so a new screen (behind_load) or package needs nothing to throw them away. Else the next one in turn is made again (hs_wbuild).
    .equ HS_WC_N, 4
    .equ HS_WC_X, 0
    .equ HS_WC_Y, 2
    .equ HS_WC_LAST, 4                      | the lines it has, less 8: the last line a cell can start at, from its first
    .equ HS_WC_PKEY, 6
    .equ HS_WC_BPART, 10
    .equ HS_WC_TAB, 14                      | where its first row's A and B are in behind_tab
    .equ HS_WC_SNAP, 18                     | those and the two rows below (three longs)
    .equ HS_WC_WORDS, 30
    .equ HS_WC_BYTES, HS_WC_WORDS+32*2
hs_wc:
    .rept HS_WC_N
    .word 0x7FFF                            | (none)
    .space HS_WC_BYTES-2
    .endr
hs_wc_end:

| d3 = the world's x of the window's first pixel, d4 = the cell's first line, d7 = the lines a new window gets (8 or 32). Out: a6 = the cell's 8 words.
| Clobbers d2, d6, d7, a0, a5; keeps the rest.
hs_wget:
    lea hs_wc(%pc), %a5
1:  cmp.w HS_WC_X(%a5), %d3
    bne.s 3f
    move.w %d4, %d6
    sub.w HS_WC_Y(%a5), %d6
    bmi.s 3f
    cmp.w HS_WC_LAST(%a5), %d6
    bhi.s 3f
    move.l hs_pkey(%pc), %d2
    cmp.l HS_WC_PKEY(%a5), %d2
    bne.s 3f
    move.l hs_bpart(%pc), %d2
    cmp.l HS_WC_BPART(%a5), %d2
    bne.s 3f
    movea.l HS_WC_TAB(%a5), %a0
    move.l (%a0), %d2
    cmp.l HS_WC_SNAP(%a5), %d2
    bne.s 3f
    move.l 36(%a0), %d2
    cmp.l HS_WC_SNAP+4(%a5), %d2
    bne.s 3f
    move.l 72(%a0), %d2
    cmp.l HS_WC_SNAP+8(%a5), %d2
    bne.s 3f
    add.w %d6, %d6
    lea HS_WC_WORDS(%a5,%d6.w), %a6
    rts
3:  lea HS_WC_BYTES(%a5), %a5
    lea hs_wc_end(%pc), %a0
    cmpa.l %a0, %a5
    bcs.s 1b
    lea hs_wnext(%pc), %a0                  | none: the next one in turn is made
    movea.l (%a0), %a5
    move.l %a5, %d2
    bne.s 4f
    lea hs_wc(%pc), %a5
4:  lea HS_WC_BYTES(%a5), %a6
    lea hs_wc_end(%pc), %a0
    cmpa.l %a0, %a6
    bcs.s 5f
    lea hs_wc(%pc), %a6
5:  lea hs_wnext(%pc), %a0
    move.l %a6, (%a0)
    movem.l %d0-%d1/%d3-%d5/%a1-%a5, -(%sp)
    bsr.s hs_wbuild
    movem.l (%sp)+, %d0-%d1/%d3-%d5/%a1-%a5
    lea HS_WC_WORDS(%a5), %a6
    rts

| Makes the window a5 at x d3, first line d4, d7 lines (no further than the table's last row: the frame below the screen). bh_tile's arithmetic (its label 2),
| a block row at a time. Clobbers d0-d7, a0-a2, a6.
hs_wbuild:
    move.w #224, %d2
    sub.w %d4, %d2
    cmp.w %d2, %d7
    ble.s 1f
    move.w %d2, %d7
1:  cmpi.w #8, %d7
    bge.s 2f
    moveq #8, %d7
2:  move.w %d3, HS_WC_X(%a5)
    move.w %d4, HS_WC_Y(%a5)
    move.w %d7, %d2
    subq.w #8, %d2
    move.w %d2, HS_WC_LAST(%a5)
    move.l hs_pkey(%pc), HS_WC_PKEY(%a5)
    movea.l hs_bpart(%pc), %a2
    move.l %a2, HS_WC_BPART(%a5)
    movea.l hs_base(%pc), %a0
    lea bh_cache+BH_TAB(%a0), %a0
    move.w %d3, %d0
    asr.w #4, %d0
    add.w %d0, %d0                          | 2 c, c the block column of the window's start (-1 to 15)
    andi.w #15, %d3                         | o, the pixel in the block
    move.w %d4, %d1
    asr.w #4, %d1
    addq.w #1, %d1                          | r + 1 (the table has a row above the screen)
    move.w %d1, %d5
    lsl.w #5, %d1
    lsl.w #2, %d5
    add.w %d5, %d1
    add.w %d0, %d1
    lea 2(%a0,%d1.w), %a0                   | A of the first row (B behind it)
    move.l %a0, HS_WC_TAB(%a5)
    move.l (%a0), HS_WC_SNAP(%a5)
    move.l 36(%a0), HS_WC_SNAP+4(%a5)
    move.l 72(%a0), HS_WC_SNAP+8(%a5)
    lea HS_WC_WORDS(%a5), %a6
    andi.w #15, %d4                         | the line in the first block row
    move.w %d7, %d1                         | the lines still to make
6:  moveq #16, %d7
    sub.w %d4, %d7
    cmp.w %d1, %d7
    ble.s 7f
    move.w %d1, %d7
7:  sub.w %d7, %d1
    add.w %d4, %d4
    move.l %a0, %d0
    move.w (%a0), %d6
    add.w %d4, %d6
    move.w 2(%a0), %d2
    add.w %d4, %d2
    lea (%a2,%d6.w), %a1
    lea (%a2,%d2.w), %a0
    subq.w #1, %d7
    moveq #-1, %d5
    BH_ROWS
    movea.l %d0, %a0
    lea 36(%a0), %a0
    moveq #0, %d4
    tst.w %d1
    bne.s 6b
    rts

| The cell has no slot: a5 = its index entry, d3 = the left image, a2 = the right one or -1 (d0 and d1 are kept for hs_draw).
hs_miss:
    moveq #HS_EVERY, %d2
    cmp.w hs_credit(%pc), %d2
    bhi.w hs_both_old_m                     | a cell was made a moment ago: this one the old way, and a slot another time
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
    bcs.w hs_old_m                          | one tile does not take a slot that is in use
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
    move.w hs_bv(%pc), %d2
    beq.w hs_draw0
    bra.w hs_draw1
hs_both_old_m:                              | (the two copies of the loop: the part in front, or with a half behind the background)
    move.w hs_bv(%pc), %d2
    beq.w hs_both_old0
    bra.w hs_both_old1
hs_old_m:
    move.w hs_bv(%pc), %d2
    beq.w hs_old0
    bra.w hs_old1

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
