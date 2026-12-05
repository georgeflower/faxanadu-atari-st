| Drawing a sprite tile of the enemies and of the hero (en_tiles, en_blit). In .text.late, behind all the other code: it reaches no variable, so it costs
| the code in front of it nothing of its reach to .data (AGENTS.md, 5i).

    .section .text.late,"ax"
    .even                                   | the section starts on an even address whatever the size of what is in front of it
late_base:                                  | (tools/check_reach.py checks this section's branches from here)
| The tiles of the pose a6 points at (x and line as bytes, the image offset as a word, ended by a byte of -1) into screen a4; a3 = the table of en_blit. On the stack
| (above the return address): the x the pose's offsets are from (a word), the line (a word), the address the images' offsets are from (a long). Clobbers everything but a4.
en_tiles:
    moveq #-1, %d6                          | (the constants d4-d7 that en_blit keeps from tile to tile are not made yet)
1:  moveq #0, %d0
    move.b (%a6)+, %d0
    bmi.s 9f
    add.w 4(%sp), %d0
    moveq #0, %d1
    move.b (%a6)+, %d1
    add.w 6(%sp), %d1
    moveq #0, %d2
    move.w (%a6)+, %d2
    movea.l 8(%sp), %a1
    adda.l %d2, %a1
    bsr.s en_blit
    bra.s 1b
9:  rts

| One enemy tile over the picture: d0 = x, d1 = line (signed), a1 = the image (8 mask bytes, then 8 longs of the four plane bytes), a3 = the table
| (en_nm_table), a4 = screen. The same pixels as blit_tile (a tile that starts outside the playfield is not drawn, the top of the window and the bottom
| of the screen cut it) but a tile is two byte columns, and `movep.l` reads and writes the four planes of one byte column at once: a column's mask and data
| are the tile's, shifted by the pixel in the byte (p, d6; k = 8 - p, d7) in each of four byte lanes of a long, the bits that come in from the next lane
| cleared by the lane masks lm1 (d4: the low 8 - p bits) and hi1 (d5, the top p bits); the mask is looked up (a byte to the long that has it, inverted, in
| every lane) and rotated, which is a shift of every lane because all four are the same. Column 1 is (L >> p) & lm1 with the mask (R | hi1), column 2
| (L << k) & hi1 with (R | lm1). The constants stay in d4-d7 for the next tile while its p is the same (d6 = -1: none yet; a tile that is cut leaves -1).
| Clobbers d0-d3, a0-a2, a5 (and d4-d7 when p changes).
    .macro EN_LINE n
    moveq #0, %d2
    move.l (%a2)+, %d3                      | the line's four plane bytes (the flags come from the mask byte)
    move.b (%a1)+, %d2
    beq.s 6f                                | nothing of this line is drawn
    add.w %d2, %d2
    add.w %d2, %d2
    move.l (%a3,%d2.w), %d2
    movep.l \n*STRIDE(%a0), %d0
    ror.l %d6, %d2
    move.l %d2, %d1
    or.l %d5, %d1
    and.l %d1, %d0
    move.l %d3, %d1
    lsr.l %d6, %d1
    and.l %d4, %d1
    or.l %d1, %d0
    movep.l %d0, \n*STRIDE(%a0)
    movep.l \n*STRIDE(%a5), %d0
    or.l %d4, %d2
    and.l %d2, %d0
    lsl.l %d7, %d3
    and.l %d5, %d3
    or.l %d3, %d0
    movep.l %d0, \n*STRIDE(%a5)
6:
    .endm
    .macro EN_LINE0 n
    moveq #0, %d2
    move.l (%a2)+, %d3
    move.b (%a1)+, %d2
    beq.s 6f
    add.w %d2, %d2
    add.w %d2, %d2
    movep.l \n*STRIDE(%a0), %d0
    and.l (%a3,%d2.w), %d0
    or.l %d3, %d0
    movep.l %d0, \n*STRIDE(%a0)
6:
    .endm
    .macro EN_COLUMN                        | a0 = the line's first byte (a4 + line * STRIDE), d0 = x: a0 to the byte column, d3 = p (0 to 7), d2 = the column's parity
    move.w %d0, %d3
    andi.w #7, %d3
    lsr.w #3, %d0                           | the byte column c: the group is c >> 1 (8 bytes), the byte in its words c & 1
    move.w %d0, %d2
    andi.w #1, %d2
    andi.w #0xFE, %d0
    lsl.w #2, %d0
    add.w %d2, %d0
    adda.w %d0, %a0
    .endm
    .macro EN_MASKS                         | d6 = p (not 0): d7 = 8 - p, d4 = lm1, d5 = hi1
    moveq #8, %d7
    sub.w %d6, %d7
    move.w #0xFF, %d5
    lsr.w %d6, %d5
    add.w %d5, %d5
    add.w %d5, %d5
    move.l (%a3,%d5.w), %d5                 | the inverted mask of the top p bits: hi1
    move.l %d5, %d4
    not.l %d4
    .endm
    .macro EN_SECOND                        | a5 = the second byte column (the next byte, or the next group's first)
    lea 1(%a0), %a5
    tst.w %d2
    beq.s 5f
    lea 7(%a0), %a5
5:
    .endm
en_blit:
    cmpi.w #LEFT_BYTES*2, %d0
    blt.w 98f
    cmpi.w #288, %d0
    bge.w 98f
    lea 8(%a1), %a2
    cmpi.w #WIN_TOP, %d1
    blt.w en_clip
    cmpi.w #SCREEN_LINES-8, %d1
    bgt.w en_clip
    mulu.w #STRIDE, %d1
    lea (%a4,%d1.l), %a0
    EN_COLUMN
    tst.w %d3
    beq.w en_aligned
    cmp.w %d6, %d3
    beq.s 1f
    move.w %d3, %d6
    EN_MASKS
1:  EN_SECOND
    EN_LINE 0
    EN_LINE 1
    EN_LINE 2
    EN_LINE 3
    EN_LINE 4
    EN_LINE 5
    EN_LINE 6
    EN_LINE 7
98: rts
en_aligned:
    EN_LINE0 0
    EN_LINE0 1
    EN_LINE0 2
    EN_LINE0 3
    EN_LINE0 4
    EN_LINE0 5
    EN_LINE0 6
    EN_LINE0 7
    rts
en_clip:                                    | a tile that is cut: n lines from the line s of its image, drawn in a loop
    move.w %d0, -(%sp)                      | (every register but d0-d3 holds something)
    moveq #8, %d3
    moveq #0, %d2
    cmpi.w #WIN_TOP, %d1
    bge.s 1f
    move.w #WIN_TOP, %d2
    sub.w %d1, %d2                          | lines above the window
    sub.w %d2, %d3
    ble.w 97f
    move.w #WIN_TOP, %d1
1:  move.w #SCREEN_LINES, %d0
    sub.w %d1, %d0                          | lines left to the bottom of the screen
    ble.w 97f
    cmp.w %d0, %d3
    ble.s 2f
    move.w %d0, %d3
2:  adda.w %d2, %a1
    lsl.w #2, %d2
    adda.w %d2, %a2
    move.w %d3, -(%sp)                      | the line count
    mulu.w #STRIDE, %d1
    lea (%a4,%d1.l), %a0
    move.w 2(%sp), %d0
    EN_COLUMN
    move.w %d3, %d6
    bne.s 3f
    moveq #-1, %d4                          | (p = 0: lm1 is all ones and hi1 none; the second column stays as it was)
    moveq #0, %d5
    moveq #8, %d7
    bra.s 4f
3:  EN_MASKS
4:  EN_SECOND
5:  EN_LINE 0
    lea STRIDE(%a0), %a0
    lea STRIDE(%a5), %a5
    subq.w #1, (%sp)
    bne.w 5b
    addq.l #2, %sp
    moveq #-1, %d6
97: addq.l #2, %sp
    rts

| ---- Sprites behind the background (src/enemy.s: behind_tile, behind_set, behind_load; the package part is tools/behind.py's) ----
| A tile whose column is behind the background is drawn without the pixels that lie over background pixels that are not colour 0. bh_tile finds, for each of the tile's 8
| lines, a byte of the part's masks (a bit set where the sprite shows) under it: the tile covers parts of four blocks at most, A (top left), B (top right), C and D (the row below);
| they come from the screen's table (18 entries a row, a row and a column round the screen are all-ones masks), so there are no range tests. It finds 16 pixels a line, the
| tile's and its neighbour's (8 pixels to the right or left on the same lines, the next tile of a pose), and keeps them (bh_cache in src/enemy.s: the world's x and
| line, the AND of all the words, the 8 words), so that the next tile only has to look. en_blit_h draws a tile with those bytes. A tile cut at the top or the bottom of the
| window is drawn from a copy of its image that has the pixels taken out (rare: bh_clipped).
| In: d0 = x, d1 = line, d2 = the camera, a1 = the image, a3, a4 as en_blit, a5 = bh_cache (src/enemy.s: also behind_v, behind_ox, the part and the screen's table follow it),
| a6 = the pose's list of tiles after this tile (dx, dy, image: bh_tile looks at the next tile, -6(a6) is the dx of this one). Keeps a6; d6 = -1 afterwards.
    .equ BH_V, 24
    .equ BH_OX, 26
    .equ BH_PART, 28
    .equ BH_TAB, 32
    .macro BH_ROWS                          | d7 = the number of lines - 1, d3 = o, a1 and a0 = the masks of A and B at the first line, a6 = where the words go, d5 = the AND
1:  move.w (%a1)+, %d6
    swap %d6
    move.w (%a0)+, %d6
    lsl.l %d3, %d6
    swap %d6
    move.w %d6, (%a6)+
    and.w %d6, %d5
    dbra %d7, 1b
    .endm
bh_tile:
    move.w %d0, %d3
    sub.w BH_OX(%a5), %d3
    asr.w #3, %d3
    andi.w #1, %d3
    btst %d3, BH_V+1(%a5)
    beq.w en_blit                           | this column is in front
    cmpi.w #LEFT_BYTES*2, %d0
    blt.w en_blit                           | (nothing of these is drawn)
    cmpi.w #288, %d0
    bge.w en_blit
    cmpi.w #WIN_TOP-7, %d1
    blt.w en_blit
    cmpi.w #SCREEN_LINES, %d1
    bge.w en_blit
    move.w %d0, %d3
    subi.w #LEFT_BYTES*2, %d3               | the tile's place in the world: x
    move.w %d1, %d4
    add.w %d2, %d4
    subi.w #WIN_TOP, %d4                  | and its first line
    cmp.w 2(%a5), %d4
    bne.s 1f
    move.w %d3, %d5
    sub.w (%a5), %d5
    beq.s 6f
    subq.w #8, %d5
    bne.s 1f
    moveq #1, %d5
6:  cmpi.b #-1, 4(%a5,%d5.w)                | a tile the cache has the bytes of: the first byte of each word, or the second
    bne.s 9f
    moveq #-1, %d6                          | nothing of it is hidden (d4 and d5 are not en_blit's constants any more)
    bra.w en_blit
9:    move.l %a6, -(%sp)
    lea 8(%a5,%d5.w), %a6
    bsr.w bh_draw
    movea.l (%sp)+, %a6
    rts
1:  movem.l %d0-%d1/%a1/%a6, -(%sp)
    move.w (%a6), %d5                       | the pose's next tile: when it is 8 pixels to the left on the same line the window starts there
    bmi.s 2f
    move.w 2(%a6), %d6
    cmp.w -4(%a6), %d6
    bne.s 2f
    sub.w -6(%a6), %d5
    cmpi.w #-8, %d5
    bne.s 2f
    subq.w #8, %d3
2:  move.w %d3, (%a5)
    move.w %d4, 2(%a5)
    lea 8(%a5), %a6                         | the words go here
    movea.l BH_PART(%a5), %a2
    lea BH_TAB(%a5), %a0
    move.w %d3, %d0
    asr.w #4, %d0
    add.w %d0, %d0                          | 2 c, c the block column of the window's start (-1 to 15)
    andi.w #15, %d3                         | o, the pixel in the block
    move.w %d4, %d1
    asr.w #4, %d1
    addq.w #1, %d1                          | r + 1, r the block row (the table has a row above the screen)
    move.w %d1, %d5
    lsl.w #5, %d1
    lsl.w #2, %d5
    add.w %d5, %d1
    add.w %d0, %d1
    adda.w %d1, %a0                         | the table: A is 2(a0), B 4(a0), C 38(a0), D 40(a0)
    tst.w 2(%a0)
    bne.s 8f
    tst.w 4(%a0)
    bne.s 8f
    tst.w 38(%a0)
    bne.s 8f
    tst.w 40(%a0)
    bne.s 8f
    move.w #-1, 4(%a5)                      | none of the four blocks hides anything of the 16 pixels
    movem.l (%sp), %d0-%d1/%a1
    bra.w 7f
8:  andi.w #15, %d4                         | the line in its block
    moveq #16, %d7
    sub.w %d4, %d7                          | the lines of the tile in its first block row (the rest are in the next)
    cmpi.w #8, %d7
    ble.s 3f
    moveq #8, %d7
3:  move.w %d7, %d0                         | (n1)
    subq.w #1, %d7
    add.w %d4, %d4                          | the line's offset in a mask
    moveq #-1, %d5                          | (the AND of the words: all ones when nothing is hidden)
    move.w 38(%a0), %d1
    move.w 40(%a0), %d2
    move.w 2(%a0), %d6
    add.w %d4, %d6
    lea (%a2,%d6.w), %a1
    move.w 4(%a0), %d6
    add.w %d4, %d6
    lea (%a2,%d6.w), %a0
    BH_ROWS
    moveq #7, %d7
    sub.w %d0, %d7                          | the lines in the row below
    bmi.s 4f
    lea (%a2,%d1.w), %a1
    lea (%a2,%d2.w), %a0
    BH_ROWS
4:  move.w %d5, 4(%a5)
    movem.l (%sp), %d0-%d1/%a1
    move.w %d0, %d4
    subi.w #LEFT_BYTES*2, %d4
    sub.w (%a5), %d4
    lsr.w #3, %d4                           | which byte of the words is this tile's: 0 or 1
    cmpi.b #-1, 4(%a5,%d4.w)
    beq.s 7f
    lea 8(%a5,%d4.w), %a6
    bsr.w bh_draw
5:  movea.l 12(%sp), %a6
    lea 16(%sp), %sp
    rts
7:  moveq #-1, %d6                          | (d4-d7 are not en_blit's constants any more)
    bsr.w en_blit                           | no pixel of the tile is hidden
    bra.s 5b

| d0 = x, d1 = line, a1 = the image, a6 = the bytes of the tile: en_blit_h, or when the tile is cut at the top or bottom of the window the image without the hidden pixels in
| 40 bytes on the stack, drawn by en_blit. d6 = -1 afterwards.
bh_draw:
    moveq #-1, %d6
    cmpi.w #WIN_TOP, %d1
    blt.s bh_clipped
    cmpi.w #SCREEN_LINES-8, %d1
    bgt.s bh_clipped
    bra.w en_blit_h
bh_clipped:
    lea -40(%sp), %sp
    movea.l %sp, %a0
    lea 8(%a1), %a2
    lea 8(%a0), %a5
    moveq #7, %d7
1:  moveq #0, %d2
    move.b (%a1)+, %d2
    and.b (%a6), %d2
    addq.l #2, %a6
    move.b %d2, (%a0)+
    add.w %d2, %d2
    add.w %d2, %d2
    move.l (%a3,%d2.w), %d2
    not.l %d2                               | the mask in each of the four plane bytes
    and.l (%a2)+, %d2
    move.l %d2, (%a5)+
    dbra %d7, 1b
    movea.l %sp, %a1
    bsr.w en_blit
    lea 40(%sp), %sp
    rts

| en_blit for a tile that is not cut at the top or the bottom of the window, with a6 = its 8 bytes (every other byte of a table of words): the pixels whose bit is clear are not
| drawn (the mask byte is and-ed with it and so is the tile's data, which `or` and `eor` do with the long that the table gives for the new mask: its inverse in each of four
| bytes). Clobbers as en_blit.
    .macro EN_LINEH n
    moveq #0, %d2
    move.l (%a2)+, %d3
    move.b (%a1)+, %d2
    and.b \n*2(%a6), %d2
    beq.s 6f
    add.w %d2, %d2
    add.w %d2, %d2
    move.l (%a3,%d2.w), %d2
    or.l %d2, %d3
    eor.l %d2, %d3                          | d3 and not d2
    movep.l \n*STRIDE(%a0), %d0
    ror.l %d6, %d2
    move.l %d2, %d1
    or.l %d5, %d1
    and.l %d1, %d0
    move.l %d3, %d1
    lsr.l %d6, %d1
    and.l %d4, %d1
    or.l %d1, %d0
    movep.l %d0, \n*STRIDE(%a0)
    movep.l \n*STRIDE(%a5), %d0
    or.l %d4, %d2
    and.l %d2, %d0
    lsl.l %d7, %d3
    and.l %d5, %d3
    or.l %d3, %d0
    movep.l %d0, \n*STRIDE(%a5)
6:
    .endm
en_blit_h:
    lea 8(%a1), %a2
    mulu.w #STRIDE, %d1
    lea (%a4,%d1.l), %a0
    EN_COLUMN
    tst.w %d3
    beq.w en_aligned_h
    move.w %d3, %d6
    EN_MASKS
    EN_SECOND
    EN_LINEH 0
    EN_LINEH 1
    EN_LINEH 2
    EN_LINEH 3
    EN_LINEH 4
    EN_LINEH 5
    EN_LINEH 6
    EN_LINEH 7
    rts
en_aligned_h:                               | (a loop: an aligned tile is one in eight, and the unrolled lines cost 280 bytes; d7 is free while d6 is -1)
    moveq #7, %d7
1:  moveq #0, %d2
    move.l (%a2)+, %d3
    move.b (%a1)+, %d2
    and.b (%a6), %d2
    addq.l #2, %a6
    beq.s 2f
    add.w %d2, %d2
    add.w %d2, %d2
    move.l (%a3,%d2.w), %d2
    or.l %d2, %d3
    eor.l %d2, %d3
    movep.l 0(%a0), %d0
    and.l %d2, %d0
    or.l %d3, %d0
    movep.l %d0, 0(%a0)
2:  lea STRIDE(%a0), %a0
    dbra %d7, 1b
    rts

| The next step of a scroll up or down (do_vscroll): d3 = the window's top line in the two playfields at the end, d4 = now, d5 = at the start,
| d6 = 1 down, 0 up, d7 = his y on the old screen, a2 = the lower playfield. Z set: the scroll is over. Else d4 has moved 16 lines (or what is left),
| d0 = the window's first line in memory, and d1 = the y to draw him with (the new screen's camera): he goes with the old picture, and the
| difference to where the new screen puts him (y 0 down, 192 up: 8 to 16 lines) is made up a little at each step (a deliberate difference, AGENTS.md 8).
vs_step:
    move.w %d3, %d0
    sub.w %d4, %d0
    beq.s 9f
    cmpi.w #16, %d0
    ble.s 1f
    moveq #16, %d0
1:  cmpi.w #-16, %d0
    bge.s 2f
    moveq #-16, %d0
2:  add.w %d0, %d4
    move.l %d2, -(%sp)
    move.w %d3, %d1
    sub.w %d4, %d1                          | the lines still to go (signed)
    move.w %d1, %d0
    bpl.s 3f
    neg.w %d0
3:  move.w %d7, %d2                         | his line in the two playfields, less the new screen's: down y - 208, up y + 16
    addi.w #16, %d2
    tst.w %d6
    beq.s 4f
    subi.w #208+16, %d2
4:  muls.w %d2, %d0
    move.w %d3, %d2
    sub.w %d5, %d2
    bpl.s 5f
    neg.w %d2
5:  divs.w %d2, %d0                         | that difference, scaled down with the lines still to go
    add.w %d0, %d1
    tst.w %d6
    bne.s 6f
    addi.w #192, %d1                        | up: the new screen puts him at 192
6:  move.w %d4, %d0
    mulu.w #PF_STRIDE, %d0
    add.l %a2, %d0                          | (not 0: Z clear)
    movem.l (%sp)+, %d2                     | (movem keeps the flags)
9:  rts

    .section .text.early,"ax"
    .even
| The enemy images the package leaves to the program (tools/enemy_data.py, derive_images: an image that is another one mirrored is zeros in the file). In: a1 =
| the pointer to the part PKG_ENEMY_IMAGES (in pkg_ptr), which is moved to the images. The part: a word n, a word the offset of the first image to make, n words (a kept image's offset + how it is mirrored: bit 0 left-right, bit 1
| upside down), then the images; the n images from that offset on are made in order. Called by pkg_attach. Keeps every register. It is in .text.early:
| in .text.late it pushed .rodata out of the reach of .text (.text.late lies between them), and .herodata is out of pkg_attach's reach.
flips_expand:
    movem.l %d0-%d7/%a0-%a6, -(%sp)
    movea.l %a1, %a4                        | (the pointer)
    movea.l (%a1), %a0
    lea -256(%sp), %sp
    movea.l %sp, %a3                        | the 256 bytes with their bits reversed
    moveq #0, %d0
70: move.b %d0, %d1
    moveq #7, %d2
71: lsr.b #1, %d1
    roxl.b #1, %d3
    dbra %d2, 71b
    move.b %d3, (%a3,%d0.w)
    addq.w #1, %d0
    cmpi.w #256, %d0
    bne.s 70b
    move.w (%a0)+, %d7                      | n
    moveq #0, %d6
    move.w (%a0)+, %d6                      | where the first one to make goes
    movea.l %a0, %a1                        | the recipe
    moveq #0, %d0
    move.w %d7, %d0
    add.l %d0, %d0
    adda.l %d0, %a0                         | the images
    lea (%a0,%d6.l), %a2
    subq.w #1, %d7
    bmi.s 79f
72: moveq #0, %d0
    move.w (%a1)+, %d0
    moveq #3, %d5
    and.w %d0, %d5                          | how
    sub.w %d5, %d0
    lea (%a0,%d0.l), %a5                    | the kept image
    moveq #40-1, %d1
    btst #0, %d5
    beq.s 74f
73: moveq #0, %d2                           | left-right: every byte (mask and planes) with its bits reversed
    move.b (%a5)+, %d2
    move.b (%a3,%d2.w), (%a2)+
    dbra %d1, 73b
    bra.s 75f
74: move.b (%a5)+, (%a2)+
    dbra %d1, 74b
75: btst #1, %d5
    beq.s 78f
    lea -40(%a2), %a5                       | upside down: the 8 mask bytes and the 8 longs of the lines in reverse order
    lea 8(%a5), %a6
    moveq #3, %d1
76: move.b (%a5), %d2
    move.b -(%a6), (%a5)+
    move.b %d2, (%a6)
    dbra %d1, 76b
    lea -32(%a2), %a5
    movea.l %a2, %a6
    moveq #3, %d1
77: move.l (%a5), %d2
    move.l -(%a6), (%a5)+
    move.l %d2, (%a6)
    dbra %d1, 77b
78: dbra %d7, 72b
79: move.l %a0, (%a4)                       | the images
    lea 256(%sp), %sp
    movem.l (%sp)+, %d0-%d7/%a0-%a6
    rts

    .section .herodata
en_nm_table:                                | for a mask byte m: the long with ~m in each of its four bytes (en_blit)
    .set en_m, 0
    .rept 256
    .long (~(en_m * 0x01010101)) & 0xFFFFFFFF
    .set en_m, en_m + 1
    .endr
    .text
