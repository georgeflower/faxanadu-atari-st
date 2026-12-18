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

| ---------------------------------------------------------------------------------------------------------------------- .text.ste in the ST builds
    .ifndef STE_BLIT
    .section .text.ste,"ax"
    .even
ste_base:                                   | (tools/check_reach.py checks this section's branches from here; the STE build's is in steblit.s)
    .macro H8_CALL sym                      | a call of \sym in .text, which is out of a branch's reach from .text.ste: through the image's start (clobbers a0)
    lea 771f(%pc), %a0
771: adda.l #\sym-771b, %a0
    jsr (%a0)
    .endm
| ---------------------------------------------------------------------------------------------- the plain ST's scroll to the side: 8 pixels a step
| (do_scroll, the ST builds; the STE blits, src/steblit.s. In .text.ste, behind the tables, where the STE build's blitter code is: no other section had the room (link.ld).) A step of 8 pixels every 2 frames, 64 frames as before (16 every 4 did it before; the
| author's video of Fax104: "the scrolling from one area to the next is much smoother on the NES"). The window shows the strip of the two playfields
| side by side from pixel S (going right S = the offset, left 256 - offset; the left playfield of the strip is the old one going right, the new one
| going left). On a step of 16 the screen's groups are the strip's (the copies of before, scroll_copy_half). Between them the window starts in the
| middle of a group: each of its groups is the low byte of one of the strip's groups and the high byte of the next in every plane, two movep.l
| reads and two writes (96 cycles a group: a whole window is about 330,000 cycles, two frames). So the first such step (8 pixels) is made in four
| pieces of 50 lines, two in the last two frames of the wait and two in the step (h8_chunk), and every later one from the picture two steps before
| in the same screen (the screens take turns): that picture shifted by one group in place (h8_shift, about 115,000), then (h8_fix) the hero's
| box of two steps before, shifted with it, and the column that comes in are made from the strip as above, and the hero is drawn (scroll_hero).
| The context (a6, on do_scroll's stack: the variables are out of this section's reach): the left playfield's line at the camera, the right one's,
| the way (1 right, 0 left), and the addresses of pf_ptr (next_ptr follows it), camera, rect_slots, slot_index and pending_offset.
    .equ H8_L, 0
    .equ H8_R, 4
    .equ H8_DIR, 8
    .equ H8_RECTS, 12
    .equ H8_SLOT, 16
    .equ H8_PF, 20
    .equ H8_CAM, 24
    .equ H8_PEND, 28
    .equ H8_BYTES, 32

| The context's playfields: d1 = the way. Keeps every register.
h8_ctx:
    movem.l %d0/%d2-%d3/%a0, -(%sp)
    movea.l H8_CAM(%a6), %a0
    move.w (%a0), %d0
    lsl.w #7, %d0                           | * PF_STRIDE
    movea.l H8_PF(%a6), %a0
    move.l (%a0)+, %d2                      | pf_ptr: the old one
    move.l (%a0), %d3                       | next_ptr: the new one
    tst.w %d1
    bne.s 1f
    exg %d2, %d3                            | going left the new one is the strip's left one
1:  ext.l %d0
    add.l %d0, %d2
    add.l %d0, %d3
    move.l %d2, H8_L(%a6)
    move.l %d3, H8_R(%a6)
    move.w %d1, H8_DIR(%a6)
    movem.l (%sp)+, %d0/%d2-%d3/%a0
    rts

| The steps (do_scroll): a4 = the screen to draw into (the wait made half of the first step in it), a6 = the context. a4 comes back as present_swap
| leaves it. Clobbers d0-d1, d7, a0.
h8_steps:
    moveq #1, %d7                           | the step: 1 to 32
2:  btst #0, %d7
    bne.w 3f
    move.w %d7, %d0                         | a multiple of 16: the window from the playfields as before, half a frame each
    lsr.w #1, %d0
    moveq #0, %d1
    H8_CALL scroll_copy_half
    H8_CALL wait_vbl
    move.w %d7, %d0
    lsr.w #1, %d0
    moveq #1, %d1
    H8_CALL scroll_copy_half
    bra.w 5f
3:  cmpi.w #1, %d7
    bne.w 4f
    moveq #2, %d0                           | the first step of 8: the last two pieces (the wait made the first two)
    bsr.w h8_chunk
    H8_CALL wait_vbl
    moveq #3, %d0
    bsr.w h8_chunk
    bra.w 5f
4:  bsr.w h8_shift                          | the others: the picture of two steps before moved one group, then his old box and the new column
    H8_CALL wait_vbl
    bsr.w h8_fix
5:  move.w %d7, %d0
    lsl.w #3, %d0
    H8_CALL scroll_hero
    move.w %d7, %d0
    lsl.w #3, %d0
    movea.l H8_PEND(%a6), %a0
    move.w %d0, (%a0)
    H8_CALL present_swap
    addq.w #1, %d7
    cmpi.w #33, %d7
    blt.w 2b
    rts

| The window's groups j0 to j1 - 1 on d3 lines (d3 > 0), the window starting 8 pixels into the strip's group G: a0 = the left playfield's first line, a2 = the
| right one's, a1 = the screen's (the window's left: + LEFT_BYTES), d0 = G (0 to 15), d1 = j0, d2 = j1. Clobbers d0-d7, a0-a3, a5.
h8_copy:
    movem.l %a4/%a6, -(%sp)
    lea -16(%sp), %sp                       | 0 the left run's entry, 4 its source and destination offsets, 8 the right run's entry, 12 its offsets
    moveq #15, %d4
    sub.w %d0, %d4                          | jS = 15 - G: the group of the seam (the low byte the left playfield's last group, the high byte the right one's first)
    move.w %d2, %d5                         | the left run: j0 to min(j1, jS)
    cmp.w %d4, %d5
    ble.s 1f
    move.w %d4, %d5
1:  sub.w %d1, %d5                          | its groups
    move.w %d0, %d6
    add.w %d1, %d6
    lsl.w #3, %d6                           | its source: 8 (G + j0)
    move.w %d1, %d7
    lsl.w #3, %d7                           | and its destination
    lea h8_blk_end(%pc), %a6
    clr.l (%sp)
    tst.w %d5
    ble.s 2f
    lsl.w #4, %d5
    suba.w %d5, %a6
    move.l %a6, (%sp)
2:  move.w %d6, 4(%sp)
    move.w %d7, 6(%sp)
    move.w %d4, %d5                         | the seam: -1 when it is not in j0 .. j1 - 1, else its destination
    lsl.w #3, %d5
    cmp.w %d1, %d4
    blt.s 3f
    cmp.w %d2, %d4
    blt.s 4f
3:  moveq #-1, %d5
4:  addq.w #1, %d4                          | the right run: max(j0, 16 - G) to j1
    cmp.w %d1, %d4
    bge.s 5f
    move.w %d1, %d4
5:  move.w %d2, %d6
    sub.w %d4, %d6                          | its groups
    move.w %d0, %d7
    add.w %d4, %d7
    subi.w #16, %d7
    lsl.w #3, %d7                           | its source: 8 (G + jR0 - 16)
    lsl.w #3, %d4                           | and its destination
    lea h8_blk_end(%pc), %a6
    clr.l 8(%sp)
    tst.w %d6
    ble.s 6f
    lsl.w #4, %d6
    suba.w %d6, %a6
    move.l %a6, 8(%sp)
6:  move.w %d7, 12(%sp)
    move.w %d4, 14(%sp)
    move.w %d3, %d6
    subq.w #1, %d6
7:  move.l (%sp), %d0                       | each line
    beq.s 8f
    movea.l %a0, %a3
    adda.w 4(%sp), %a3
    movea.l %a1, %a5
    adda.w 6(%sp), %a5
    movea.l %d0, %a6
    jsr (%a6)
8:  tst.w %d5
    bmi.s 9f
    lea (%a1,%d5.w), %a5
    movep.l 121(%a0), %d7
    movep.l %d7, 0(%a5)
    movep.l 0(%a2), %d7
    movep.l %d7, 1(%a5)
9:  move.l 8(%sp), %d0
    beq.s 10f
    movea.l %a2, %a3
    adda.w 12(%sp), %a3
    movea.l %a1, %a5
    adda.w 14(%sp), %a5
    movea.l %d0, %a6
    jsr (%a6)
10: lea 128(%a0), %a0
    lea 128(%a2), %a2
    lea 160(%a1), %a1
    dbra %d6, 7b
    lea 16(%sp), %sp
    movem.l (%sp)+, %a4/%a6
    rts
| A run of groups (entered 16 bytes a group from the end: the last ones of the list are the first groups): a3 = the strip's group of the run's first, a5 = the screen's.
h8_blk:
    movep.l 121(%a3), %d7
    movep.l %d7, 120(%a5)
    movep.l 128(%a3), %d7
    movep.l %d7, 121(%a5)
    movep.l 113(%a3), %d7
    movep.l %d7, 112(%a5)
    movep.l 120(%a3), %d7
    movep.l %d7, 113(%a5)
    movep.l 105(%a3), %d7
    movep.l %d7, 104(%a5)
    movep.l 112(%a3), %d7
    movep.l %d7, 105(%a5)
    movep.l 97(%a3), %d7
    movep.l %d7, 96(%a5)
    movep.l 104(%a3), %d7
    movep.l %d7, 97(%a5)
    movep.l 89(%a3), %d7
    movep.l %d7, 88(%a5)
    movep.l 96(%a3), %d7
    movep.l %d7, 89(%a5)
    movep.l 81(%a3), %d7
    movep.l %d7, 80(%a5)
    movep.l 88(%a3), %d7
    movep.l %d7, 81(%a5)
    movep.l 73(%a3), %d7
    movep.l %d7, 72(%a5)
    movep.l 80(%a3), %d7
    movep.l %d7, 73(%a5)
    movep.l 65(%a3), %d7
    movep.l %d7, 64(%a5)
    movep.l 72(%a3), %d7
    movep.l %d7, 65(%a5)
    movep.l 57(%a3), %d7
    movep.l %d7, 56(%a5)
    movep.l 64(%a3), %d7
    movep.l %d7, 57(%a5)
    movep.l 49(%a3), %d7
    movep.l %d7, 48(%a5)
    movep.l 56(%a3), %d7
    movep.l %d7, 49(%a5)
    movep.l 41(%a3), %d7
    movep.l %d7, 40(%a5)
    movep.l 48(%a3), %d7
    movep.l %d7, 41(%a5)
    movep.l 33(%a3), %d7
    movep.l %d7, 32(%a5)
    movep.l 40(%a3), %d7
    movep.l %d7, 33(%a5)
    movep.l 25(%a3), %d7
    movep.l %d7, 24(%a5)
    movep.l 32(%a3), %d7
    movep.l %d7, 25(%a5)
    movep.l 17(%a3), %d7
    movep.l %d7, 16(%a5)
    movep.l 24(%a3), %d7
    movep.l %d7, 17(%a5)
    movep.l 9(%a3), %d7
    movep.l %d7, 8(%a5)
    movep.l 16(%a3), %d7
    movep.l %d7, 9(%a5)
    movep.l 1(%a3), %d7
    movep.l %d7, 0(%a5)
    movep.l 8(%a3), %d7
    movep.l %d7, 1(%a5)
h8_blk_end:
    rts

| G for the step d7 (an odd number of 8 pixels): S = 8 d7 going right, 256 - 8 d7 left; G = S / 16. a6 = the context. Out: d0 = G.
h8_g:
    move.w %d7, %d0
    lsl.w #3, %d0
    tst.w H8_DIR(%a6)
    bne.s 1f
    neg.w %d0
    addi.w #256, %d0
1:  lsr.w #4, %d0
    rts

| The first step of 8 pixels, piece d0 (0 to 3: lines 50 d0 to 50 d0 + 49 of the window) into the screen a4. a6 = the context. Keeps every register.
h8_chunk:
    movem.l %d0-%d7/%a0-%a3/%a5, -(%sp)
    mulu.w #50, %d0
    move.w %d0, %d1
    lsl.w #7, %d1                           | * 128: the playfields' lines
    movea.l H8_L(%a6), %a0
    adda.w %d1, %a0
    movea.l H8_R(%a6), %a2
    adda.w %d1, %a2
    mulu.w #160, %d0
    lea 16(%a4,%d0.l), %a1                  | (WIN_TOP is 0, LEFT_BYTES 16)
    move.w %d7, -(%sp)
    moveq #1, %d7
    bsr.s h8_g
    move.w (%sp)+, %d7
    moveq #0, %d1
    moveq #16, %d2
    moveq #50, %d3
    bsr.w h8_copy
    movem.l (%sp)+, %d0-%d7/%a0-%a3/%a5
    rts

| The picture of two steps before in the screen a4 moved one group the way of the scroll (going right the window's groups 1 to 15 to 0 to 14, left 0 to 14 to
| 1 to 15), 200 lines. a6 = the context. Keeps every register.
h8_shift:
    movem.l %d0-%d7/%a0-%a3/%a5, -(%sp)
    lea 16(%a4), %a1
    lea 200*160(%a1), %a5
    tst.w H8_DIR(%a6)
    beq.s 2f
1:  movem.l 8(%a1), %d0-%d7/%a2-%a3     | right: the picture goes left
    movem.l %d0-%d7/%a2-%a3, (%a1)
    movem.l 48(%a1), %d0-%d7/%a2-%a3
    movem.l %d0-%d7/%a2-%a3, 40(%a1)
    movem.l 88(%a1), %d0-%d7/%a2-%a3
    movem.l %d0-%d7/%a2-%a3, 80(%a1)
    lea 160(%a1), %a1
    cmpa.l %a5, %a1
    bne.s 1b
    bra.s 9f
2:  movem.l 80(%a1), %d0-%d7/%a2-%a3     | left: it goes right (from the end of the line, the copies overlap)
    movem.l %d0-%d7/%a2-%a3, 88(%a1)
    movem.l 40(%a1), %d0-%d7/%a2-%a3
    movem.l %d0-%d7/%a2-%a3, 48(%a1)
    movem.l (%a1), %d0-%d7/%a2-%a3
    movem.l %d0-%d7/%a2-%a3, 8(%a1)
    lea 160(%a1), %a1
    cmpa.l %a5, %a1
    bne.s 2b
9:  movem.l (%sp)+, %d0-%d7/%a0-%a3/%a5
    rts

| After h8_shift, step d7 (odd, 3 or more): the hero's box of two steps before (rect_slots of this screen, moved one group with the picture) and the column that
| came in (going right the window's last group, left its first) made from the strip. a6 = the context, a4 = the screen. Keeps every register.
h8_fix:
    movem.l %d0-%d7/%a0-%a3/%a5, -(%sp)
    bsr.w h8_g
    move.w %d0, -(%sp)                      | G (h8_copy clobbers d7, the step)
    movea.l H8_SLOT(%a6), %a0
    move.w (%a0), %d0
    lsl.w #4, %d0
    movea.l H8_RECTS(%a6), %a0
    movem.w (%a0,%d0.w), %d0-%d3            | x0, x1, y0, y1 (screen pixels and lines, x1 and y1 not included)
    moveq #-16, %d4
    tst.w H8_DIR(%a6)
    bne.s 1f
    moveq #16, %d4
1:  add.w %d4, %d0
    add.w %d4, %d1
    subi.w #32, %d0                         | in the window
    subi.w #33, %d1                         | (the last pixel)
    bmi.s 8f                                | (all of it left of the window)
2:  tst.w %d0
    bpl.s 3f
    moveq #0, %d0
3:  asr.w #4, %d0                           | j0
    asr.w #4, %d1
    addq.w #1, %d1                          | j1
    cmpi.w #16, %d1
    ble.s 4f
    moveq #16, %d1
4:  tst.w %d2
    bpl.s 5f
    moveq #0, %d2
5:  cmpi.w #200, %d3
    ble.s 6f
    move.w #200, %d3
6:  sub.w %d2, %d3                          | lines
    ble.s 8f
    cmp.w %d0, %d1
    ble.s 8f
    move.w %d0, %d5
    move.w %d1, %d6
    move.w %d2, %d1
    lsl.w #7, %d1
    movea.l H8_L(%a6), %a0
    adda.w %d1, %a0
    movea.l H8_R(%a6), %a2
    adda.w %d1, %a2
    mulu.w #160, %d2
    lea 16(%a4,%d2.l), %a1
    move.w (%sp), %d0
    move.w %d5, %d1
    move.w %d6, %d2
    bsr.w h8_copy
8:  movea.l H8_L(%a6), %a0                 | the column that came in, all 200 lines
    movea.l H8_R(%a6), %a2
    lea 16(%a4), %a1
    move.w (%sp), %d0
    moveq #15, %d1
    moveq #16, %d2
    tst.w H8_DIR(%a6)
    bne.s 9f
    moveq #0, %d1
    moveq #1, %d2
9:  move.w #200, %d3
    bsr.w h8_copy
    addq.l #2, %sp
    movem.l (%sp)+, %d0-%d7/%a0-%a3/%a5
    rts

| draw_box's work (src/text.s): a2 = the package's HUD tiles; the other registers as draw_box's. Keeps every register. In .text.ste in the ST builds (behind the tables; .text and .text.early had no room), in .text.early with the hints in the STE's.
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

    .text
    .endif
