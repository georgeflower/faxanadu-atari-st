| The STE build's blitter (STE=1, make MACHINE=ste; AGENTS.md 5l, "The blitter"). Assembled only in that build.
|
| The code is in a section of its own, .text.ste, behind all the other code and tables (link.ld): .text.late has under 3,000 bytes of room before it
| pushes .rodata out of the reach of .text. Nothing here is within a branch of the main code's first half, so:
|   - the main code jumps here through a gate (STE_GATE in viewer.s: the address is worked out from the gate's own place), or with a bsr.w from the code
|     that lies near enough (draw_enemies, hero_draw_part);
|   - the variables in .data are reached through a6 = where the image starts (STE_IMAGE): their link addresses are offsets from it, and .data lies in
|     the image's first 32 KB (as WATER_BASE in water.s).
|
| ste_restore     restore_rect: the background back into a rectangle of the screen, from the playfield and the right margin's clean copy
| ste_clear_box   clear_box: the right margin's first group back from its clean copy
| ste_window_half copy_window_half: half the window from view_src
| ste_tiles       en_tiles (the enemies), ste_hero_tiles (a part of the hero), ste_spell_tiles (a spell), ste_npc_tiles (a person): a pose drawn as one
|                 picture, kept in the sprite cache, in eight blits or fewer instead of a tile at a time
|
| The blitter runs in HOG mode (the 68000 stands still while it works, interrupts too), so no blit is longer than about 6,000 cycles (0.75 ms): the
| long copies are cut into pieces of a few lines (ste_run), and an interrupt (the keyboard's bytes come 1.28 ms apart; the VBL's sound tick) waits
| for the end of a piece at most. Only what the documentation of the chip says is used: no blit of one word a line with NFSR.

    .section .text.ste,"ax"
    .even
ste_base:                                   | (tools/check_reach.py checks this section's branches from here)

    .equ BLT, 0x8A20                        | $FFFF8A20 (movea.w sign-extends): the registers from the source's x increment on
    .equ B_SXINC, 0x00
    .equ B_SYINC, 0x02
    .equ B_SRC, 0x04
    .equ B_EM1, 0x08
    .equ B_EM2, 0x0A
    .equ B_EM3, 0x0C
    .equ B_DXINC, 0x0E
    .equ B_DYINC, 0x10
    .equ B_DST, 0x12
    .equ B_XCNT, 0x16
    .equ B_YCNT, 0x18
    .equ B_HOP, 0x1A
    .equ B_LOP, 0x1B
    .equ B_CTRL, 0x1C
    .equ B_SKEW, 0x1D
    .equ B_GO, 0xC0                         | busy and HOG
    .equ B_FXSR, 0x80
    .equ B_NFSR, 0x40

    .ifndef STE_POOL_BYTES
    .equ STE_POOL_BYTES, 16384
    .endif
    .equ STE_SLOTS, 256                     | the cache's table: a long a slot (and one more: a key looks in its slot and the next)
    .equ STE_TABLE, 4*(STE_SLOTS+1)
    .equ STE_MAX, 4096                      | the biggest picture kept, in bytes
    .equ STE_SCRATCH, 3584                  | the pool's last bytes: the picture of a sprite that is behind the background, as it lies on the screen (ste_behind)
    .equ STE_ROOM, STE_POOL_BYTES-STE_SCRATCH | the table and the entries
    .equ HALFTONE, -0x20                    | the 16 halftone words, from BLT
    .equ SC_KEY, 0                          | an entry: the key (the pose's list), ...
    .equ SC_W16, 4                          | ... the words a line and a plane (0: a pose the 68000 draws, nothing else of the entry is there)
    .equ SC_H, 6                            | the lines
    .equ SC_OX, 8                           | where the picture's first pixel is from the pose's origin
    .equ SC_OY, 10
    .equ SC_W8, 12                          | its columns of 8 pixels
    .equ SC_PLANES, 14                      | bit p: plane p has pixels set (else only the mask's pass is made for it)
    .equ SC_DATA, 16                        | then the lines: for each 16 pixels the mask and the four planes (10 bytes)
    .equ NPC_END_WORD, 0x7FFF               | (town.s: NPC_END, the end of a person's list)

    .macro STE_IMAGE reg                    | \reg = where the image starts (game_start): the link addresses of .data are offsets from it
    lea ste_base(%pc), \reg
    suba.l #ste_base, \reg
    .endm

| ---------------------------------------------------------------------------------------------------------------------------- the copies
| d3 = lines to go, d4 = the lines of a piece: runs the blit that is set up, a piece at a time (the addresses go on by themselves). a5 = BLT.
| Clobbers d3, d5.
ste_run:
1:  move.w %d4, %d5
    cmp.w %d3, %d5
    ble.s 2f
    move.w %d3, %d5
2:  move.w %d5, B_YCNT(%a5)
    move.b #B_GO, B_CTRL(%a5)               | (the 68000 goes on when the piece is done)
    sub.w %d5, %d3
    bgt.s 1b
    rts

| A plain copy of whole words: source and destination step 2 a word, no shift, no masks. a5 = BLT.
ste_copy_mode:
    moveq #2, %d5
    move.w %d5, B_SXINC(%a5)
    move.w %d5, B_DXINC(%a5)
    moveq #-1, %d5
    move.w %d5, B_EM1(%a5)
    move.w %d5, B_EM2(%a5)
    move.w %d5, B_EM3(%a5)
    move.w #0x0203, B_HOP(%a5)              | the source as it is
    clr.b B_SKEW(%a5)
    rts

| restore_rect (viewer.s): a0 = the rectangle (x0, x1, y0, y1 as words, the end exclusive), a4 = the screen. The same groups and lines as the 68000's:
| whole 16-pixel groups from the playfield at the camera's line, the right margin's first group from its clean copy. Keeps every register.
ste_restore:
    movem.l %d0-%d5/%a0-%a1/%a5-%a6, -(%sp)
    STE_IMAGE %a6
    movem.w (%a0), %d0-%d3                  | x0, x1, y0, y1
    cmpi.w #LEFT_BYTES*2, %d0
    bge.s 1f
    moveq #LEFT_BYTES*2, %d0
1:  cmpi.w #320-LEFT_BYTES*2+16, %d1
    ble.s 2f
    move.w #320-LEFT_BYTES*2+16, %d1
2:  cmpi.w #WIN_TOP, %d2
    bge.s 3f
    move.w #WIN_TOP, %d2
3:  cmpi.w #SCREEN_LINES, %d3
    ble.s 4f
    move.w #SCREEN_LINES, %d3
4:  cmp.w %d0, %d1
    ble.w 9f
    sub.w %d2, %d3                          | lines
    ble.w 9f
    subq.w #1, %d1
    lsr.w #4, %d1                           | last group (2 to 18)
    lsr.w #4, %d0                           | first group (2 to 18)
    movea.w #BLT, %a5
    bsr.s ste_copy_mode
    cmpi.w #18, %d1
    blt.s 5f
    bsr.w ste_margin                        | group 18: from the clean copy
    moveq #17, %d1
5:  sub.w %d0, %d1                          | the picture's groups - 1
    bmi.s 9f
    addq.w #1, %d1
    move.w camera(%a6), %d4                 | the screen's line y is the playfield's line y - WIN_TOP + camera
    add.w %d2, %d4
    subi.w #WIN_TOP, %d4
    lsl.w #7, %d4                           | * PF_STRIDE
    movea.l pf_ptr(%a6), %a0
    adda.w %d4, %a0
    mulu.w #STRIDE, %d2
    lea (%a4,%d2.l), %a1
    lsl.w #3, %d0
    adda.w %d0, %a1
    lea -2*8(%a0,%d0.w), %a0
    move.l %a0, B_SRC(%a5)
    move.l %a1, B_DST(%a5)
    moveq #64, %d4                          | the lines of a piece: 512 words at most (4,096 cycles)
    move.w %d1, %d5
    subq.w #1, %d5
    lsr.w #1, %d5
    beq.s 7f
6:  lsr.w #1, %d4
    lsr.w #1, %d5
    bne.s 6b
7:  lsl.w #2, %d1                           | the words of a line
    move.w %d1, B_XCNT(%a5)
    add.w %d1, %d1
    moveq #2, %d0
    sub.w %d1, %d0                          | from a line's last word to the next line's first
    move.w %d0, %d1
    addi.w #PF_STRIDE, %d1
    move.w %d1, B_SYINC(%a5)
    addi.w #STRIDE, %d0
    move.w %d0, B_DYINC(%a5)
    bsr.w ste_run
9:  movem.l (%sp)+, %d0-%d5/%a0-%a1/%a5-%a6
    rts

| clear_box (viewer.s): the box d0-d3 (x0, x1, y0, y1) reaches into the right margin: its first group (x 288 to 303) is put back from the clean
| copy in the box's lines. a4 = the screen. Keeps every register (the 68000's clobbers d0-d3, a0-a1).
ste_clear_box:
    cmpi.w #320-LEFT_BYTES*2, %d1
    ble.s 9f
    movem.l %d2-%d5/%a5-%a6, -(%sp)
    cmpi.w #WIN_TOP, %d2
    bge.s 2f
    move.w #WIN_TOP, %d2
2:  cmpi.w #SCREEN_LINES, %d3
    ble.s 3f
    move.w #SCREEN_LINES, %d3
3:  sub.w %d2, %d3
    ble.s 8f
    STE_IMAGE %a6
    movea.w #BLT, %a5
    bsr.w ste_copy_mode
    bsr.s ste_margin
8:  movem.l (%sp)+, %d2-%d5/%a5-%a6
9:  rts

| The right margin's first group in d3 lines from line d2 of the screen a4, from its clean copy (8 bytes a line). a5 = BLT in ste_copy_mode, a6 = the
| image. Keeps d0-d3; clobbers d4-d5.
ste_margin:
    movem.l %d2-%d3/%a0, -(%sp)
    movea.l margin_ptr(%a6), %a0
    move.w %d2, %d4
    lsl.w #3, %d4
    adda.w %d4, %a0
    move.l %a0, B_SRC(%a5)
    mulu.w #STRIDE, %d2
    lea (%a4,%d2.l), %a0
    lea 18*8(%a0), %a0
    move.l %a0, B_DST(%a5)
    move.w #4, B_XCNT(%a5)
    move.w #2, B_SYINC(%a5)
    move.w #STRIDE-6, B_DYINC(%a5)
    moveq #100, %d4
    bsr.w ste_run
    movem.l (%sp)+, %d2-%d3/%a0
    rts

| copy_window_half (viewer.s): d0 = 0: the top half of the window (100 lines), 1: the bottom half, from view_src to the screen a4; the margins are
| not touched. Keeps every register. Before the frame loop runs (the start-up's first picture; old_vbl is 0 until frame_init) the 68000 copies it, in
| the time the other builds take: the loop then starts at the same VBL in every build, and the tests' fixed VBLs hold for this one too.
ste_window_half:
    movem.l %d3-%d5/%a0-%a1/%a5-%a6, -(%sp)
    STE_IMAGE %a6
    movea.l view_src(%a6), %a0
    lea WIN_TOP*STRIDE+LEFT_BYTES(%a4), %a1
    tst.w %d0
    beq.s 1f
    adda.l #(WINDOW_LINES/2)*PF_STRIDE, %a0
    adda.l #(WINDOW_LINES/2)*STRIDE, %a1
1:  moveq #WINDOW_LINES/2, %d3
    tst.l old_vbl(%a6)
    beq.s 2f
    bsr.s ste_window
    movem.l (%sp)+, %d3-%d5/%a0-%a1/%a5-%a6
    rts
2:  subq.w #1, %d3
3:  .rept PF_STRIDE/4
    move.l (%a0)+, (%a1)+
    .endr
    lea STRIDE-PF_STRIDE(%a1), %a1
    dbra %d3, 3b
    movem.l (%sp)+, %d3-%d5/%a0-%a1/%a5-%a6
    rts

| d3 lines of the window (its 256 pixels) from the playfield line a0 to the screen at a1 (the window's first word in its line). Clobbers d3-d5, a5.
ste_window:
    movea.w #BLT, %a5
    bsr.w ste_copy_mode
    move.l %a0, B_SRC(%a5)
    move.l %a1, B_DST(%a5)
    move.w #PF_STRIDE/2, B_XCNT(%a5)
    move.w #2, B_SYINC(%a5)                 | (the playfield's lines follow each other)
    move.w #STRIDE-PF_STRIDE+2, B_DYINC(%a5)
    moveq #8, %d4                           | 512 words a piece
    bra.w ste_run

| ---------------------------------------------------------------------------------------------------------------------------- the scroll
| The scroll between screens (AGENTS.md 5l, "The scroll"): the picture moves SCROLL_PX pixels (to the side) or lines (up and down) in every frame,
| not 16 every fourth. The shifter's own scroll would move the HUD in the side margins with the picture, so the two screens are kept and the whole
| window is blitted into the one not on show from the two playfields, at the offset; the hero is drawn over it and the screen shown.
    .ifndef SCROLL_PX
    .equ SCROLL_PX, 4
    .endif

| do_scroll's steps (viewer.s): scroll_dir, scroll_x0 are set, the screen scrolled to is in next_ptr; a4 = the screen to draw into. Each frame: the
| window at the offset, the hero where the picture has moved him to (he stays in the world: x = where he ran off + 20 - offset to the right,
| offset - 20 to the left: the ROM's places) in walk frame 1, as the ST builds show him (the ROM's frame changes every 4 pixels), pending_offset, the screen shown.
| a4 comes back as present_swap leaves it; clobbers d0-d7, a0-a3, a5-a6 (do_scroll has them saved).
ste_hscroll:
    STE_IMAGE %a6
    moveq #SCROLL_PX, %d7
1:  moveq #1, %d6                           | the walk frame: 1 in every step, as the ST builds have him (scroll_hero; the ROM changes it every 4 pixels, which
                                            | at 4 pixels a frame looped his walk in every frame: the tester's report on Fax146)
    lea ste_sb(%pc), %a3
    clr.w SB_MERGE(%a3)
    cmpi.w #16, %d7
    bcs.s 12f
    move.w #1, SB_MERGE(%a3)                | from 16 pixels on a column of the old playfield is out of sight: the seam's word lies there (ste_seam)
12: tst.w SB_OK(%a3)
    beq.s 14f
    cmp.w SB_LAST(%a3), %d6
    beq.s 13f
    move.w %d6, SB_LAST(%a3)                | the hero's other picture into the playfield (ste_scroll_prep): the window's blit carries him
    move.w %d6, %d0
    addq.w #1, %d0
    moveq #0, %d1
    bsr.w ste_box
    lea ste_sb(%pc), %a3
    tst.w SB_MERGE(%a3)
    beq.s 14f
    cmpi.w #16, %d7
    beq.s 14f
    move.w SB_L0(%a3), %d0                  | and the seam's column again in his lines
    move.w SB_NL(%a3), %d3
    bsr.w ste_seam
13:
14: cmpi.w #16, %d7
    bne.s 15f
    move.w camera(%a6), %d0
    move.w #WINDOW_LINES, %d3
    bsr.w ste_seam                          | the seam's column, once
15: move.w %d6, -(%sp)
    move.w %d7, %d0
    bsr.w ste_hwindow
    lea hero_x(%a6), %a0
    move.w (%sp)+, 6(%a0)                   | hero_frame
    move.w %d7, %d0
    tst.w scroll_dir(%a6)
    beq.s 2f
    neg.w %d0
    add.w scroll_x0(%a6), %d0
    addi.w #20, %d0
    move.w %d0, (%a0)
    move.w #1, 4(%a0)                       | facing right: flipped
    bra.s 3f
2:  subi.w #20, %d0
    move.w %d0, (%a0)
    clr.w 4(%a0)
3:  move.w %d7, -(%sp)
    move.w ste_sb+SB_OK(%pc), %d0
    bne.s 4f
    jsr draw_hero(%a6)                      | (no pictures of him were made: drawn over the window)
4:  move.w (%sp), pending_offset(%a6)
    jsr present_swap(%a6)
    STE_IMAGE %a6
    move.w (%sp)+, %d7
    addq.w #SCROLL_PX, %d7
    cmpi.w #256, %d7
    ble.w 1b
    lea ste_sb(%pc), %a3
    tst.w SB_OK(%a3)
    beq.s 5f
    clr.w SB_OK(%a3)
    moveq #0, %d0                           | the playfield without him again
    moveq #0, %d1
    bsr.w ste_box
5:  lea ste_sb(%pc), %a3
    move.l SB_SPOT(%a3), %d0
    beq.s 6f
    movea.l %d0, %a0
    move.l SB_SAVE(%a3), (%a0)+             | the 8 bytes the seam's column wrote over at a playfield's end
    move.l SB_SAVE+4(%a3), (%a0)
    clr.l SB_SPOT(%a3)
6:  rts

| The hero in the sideways scroll. He stays where he is in the world while the picture moves, so in the two playfields side by side he does not
| move at all: his walk frame 1 (the ST builds' pose in the scroll) is made once, as the piece of the playfields with him on it, and copied into the
| playfields at the first step (a plain copy of 3 to 5 groups); the window's blit then brings him to the screen with the picture, cut at the window's edges pixel by
| pixel as the NES's sprites are. (Until Fax146 both walk frames were made and the one due was copied in at every change: every frame at 4 pixels.) (Drawn over the window in every frame he cost 15,500 cycles and the scroll did not fit a frame of 60 Hz.)
| Called by scroll_wait (viewer.s) in two of the wait's last frames, which are idle, with a4 = the screen not on show (the scroll's first step draws
| all of it again): d0 = 1, his box (both walk frames drawn there once: that is where the cache gets their pictures) and the piece of the playfields
| under it kept; d0 = 2, he is drawn at a place 144 pixels into the scroll, where the playfields' groups are the screen's, over that piece, in walk
| frame 1, and that piece is kept (piece 2; piece 1, walk frame 0, is no longer made). (Both in one frame took about 133,000 cycles with a shield and a sword: a whole frame of 60 Hz.) The pieces are in the sprite cache's room, from its end down (the
| cache has no other use during a scroll); when they do not fit, he is drawn over the window in every frame as before. A sprite's halves are not
| drawn behind the background in the scroll (the test for it would be made at the place he is drawn at here). Keeps every register.
    .equ SB_OK, 0                           | the pieces are made
    .equ SB_LAST, 2                         | the walk frame that is in the playfields (-1: none)
    .equ SB_SG, 4                           | the piece's first group in the two playfields side by side (0 to 31)
    .equ SB_NG, 6                           | its groups
    .equ SB_L0, 8                           | its first line in the playfield
    .equ SB_NL, 10                          | its lines
    .equ SB_SIZE, 12                        | the bytes of a piece (a long)
    .equ SB_BUF, 16                         | the three pieces: without him, (walk frame 0: no longer made), with him in walk frame 1
    .equ SB_SPOT, 20                        | where the seam's column can write over 8 bytes behind (or before) a playfield, 0: not saved
    .equ SB_SAVE, 24                        | those 8 bytes
    .equ SB_MERGE, 32                       | this step's window has the seam's word in the old playfield's dead column
    .equ SB_SEAM, 34                        | ste_hwindow: the seam's word has a blit of its own
    .equ SB_RN, 36                          | the right playfield's words
    .equ SB_RDST, 38                        | and where they go in the window's line
    .equ SB_G0, 40                          | (ste_scroll_prep) the piece on the screen: its first group and line
    .equ SB_Y0, 42
    .equ SB_READY, 44                       | the first half of ste_scroll_prep is done
ste_sb:
    .space 46
    .equ PREP_AT, 144                       | the offset he is drawn at for the pieces: a multiple of 16, and he is well inside the window

ste_scroll_prep:
    movem.l %d0-%d7/%a0-%a6, -(%sp)
    STE_IMAGE %a6
    lea ste_sb(%pc), %a3
    cmpi.w #1, %d0
    beq.s 0f
    tst.w SB_READY(%a3)
    beq.w 20f                               | (the first half found no room or no box: nothing to do)
    clr.w SB_READY(%a3)
    bsr.w ste_prep_place
    moveq #1, %d6                           | (walk frame 1 only: the one ste_hscroll shows)
    bra.w 11f
0:  clr.w SB_OK(%a3)
    clr.w SB_READY(%a3)
    move.w #-1, SB_LAST(%a3)
    bsr.w ste_sides                         | a0 = the left playfield, a1 = the right one
    lea -8(%a1), %a2                        | going left the seam's column is written from the line before the window's first
    tst.w scroll_dir(%a6)
    beq.s 1f
    movea.l %a1, %a2                        | going right to the line behind its last: 8 bytes that can be the other playfield's
1:  move.l %a2, SB_SPOT(%a3)
    move.l (%a2)+, SB_SAVE(%a3)
    move.l (%a2), SB_SAVE+4(%a3)
    bsr.w ste_prep_place
    jsr draw_hero(%a6)                      | once in each frame for his box (and the cache has his pictures)
    bsr.w ste_slot
    movem.w (%a0), %d4-%d7                  | x0, x1, y0, y1
    lea hero_x(%a6), %a0
    move.w #1, 6(%a0)
    jsr draw_hero(%a6)
    bsr.w ste_slot
    movem.w (%a0), %d0-%d3
    cmp.w %d0, %d4
    ble.s 3f
    move.w %d0, %d4
3:  cmp.w %d1, %d5
    bge.s 4f
    move.w %d1, %d5
4:  cmp.w %d2, %d6
    ble.s 5f
    move.w %d2, %d6
5:  cmp.w %d3, %d7
    bge.s 6f
    move.w %d3, %d7
6:  tst.w %d6
    bpl.s 7f
    moveq #0, %d6
7:  cmpi.w #SCREEN_LINES, %d7
    ble.s 8f
    move.w #SCREEN_LINES, %d7
8:  sub.w %d6, %d7                          | lines
    ble.w 19f
    cmpi.w #LEFT_BYTES*2, %d4
    blt.w 19f                               | (he is in the window there by design)
    cmpi.w #288, %d5
    bgt.w 19f
    lsr.w #4, %d4                           | the first group on the screen
    subq.w #1, %d5
    lsr.w #4, %d5
    sub.w %d4, %d5
    addq.w #1, %d5                          | groups
    lea ste_sb(%pc), %a3
    move.w %d4, SB_G0(%a3)
    move.w %d6, SB_Y0(%a3)
    move.w %d5, SB_NG(%a3)
    move.w %d7, SB_NL(%a3)
    add.w camera(%a6), %d6
    move.w %d6, SB_L0(%a3)
    addq.w #(256-PREP_AT)/16-2, %d4         | the group in the two playfields: going left the window starts at pixel 256 - PREP_AT of them
    tst.w scroll_dir(%a6)
    beq.s 9f
    addq.w #(2*PREP_AT-256)/16, %d4         | going right at PREP_AT
9:  move.w %d4, SB_SG(%a3)
    lsl.w #3, %d5
    mulu.w %d7, %d5                         | the bytes of a piece
    move.l %d5, SB_SIZE(%a3)
    move.l %d5, %d0
    add.l %d0, %d0
    add.l %d5, %d0
    cmpi.l #8000, %d0
    bhi.w 19f
    move.l ste_pool(%pc), %d1
    beq.w 19f
    addi.l #STE_ROOM, %d1
    sub.l %d0, %d1                          | the pieces: the last bytes of the cache's entries
    move.l %d1, SB_BUF(%a3)
    cmp.l ste_free(%pc), %d1
    bcc.s 10f
    bsr.w ste_flush                         | (the cache is in the way: emptied)
    lea ste_sb(%pc), %a3
10: moveq #0, %d0                           | the piece of the playfields as it is
    moveq #1, %d1
    bsr.w ste_box
    lea ste_sb(%pc), %a3
    move.w #1, SB_READY(%a3)
    bra.s 19f
11: moveq #0, %d0                           | onto the screen, him over it, and that kept
    moveq #0, %d1
    bsr.w ste_box_screen
    lea hero_x(%a6), %a0
    move.w %d6, 6(%a0)
    jsr draw_hero(%a6)
    move.w %d6, %d0
    addq.w #1, %d0
    moveq #1, %d1
    bsr.w ste_box_screen
    addq.w #1, %d6
    cmpi.w #2, %d6
    bne.s 11b
    lea ste_sb(%pc), %a3
    move.l SB_BUF(%a3), %d0
    cmp.l ste_free(%pc), %d0
    bcs.s 19f                               | (the cache grew into them: not used)
    move.w #1, SB_OK(%a3)
19: movea.l pkg_ptr+PKG_BEHIND(%a6), %a1
    move.w (%sp)+, (%a1)
    lea hero_x(%a6), %a0
    move.w (%sp)+, 6(%a0)
    move.w (%sp)+, 4(%a0)
    move.w (%sp)+, (%a0)
20: movem.l (%sp)+, %d0-%d7/%a0-%a6
    rts

| (ste_scroll_prep) His place and frame and the package's word of the blocks he can be behind are kept on the stack under the return address (19:
| puts them back), and he is put where the pieces are made: PREP_AT pixels into the scroll, walk frame 0, behind nothing. Clobbers d0-d1, a0-a1.
ste_prep_place:
    move.l (%sp)+, %d1                      | (the return address)
    lea hero_x(%a6), %a0
    move.w (%a0), -(%sp)
    move.w 4(%a0), -(%sp)
    move.w 6(%a0), -(%sp)
    movea.l pkg_ptr+PKG_BEHIND(%a6), %a1
    move.w (%a1), -(%sp)
    clr.w (%a1)                             | (behind_set finds no block to be behind)
    move.l %d1, -(%sp)
    move.w #PREP_AT-20, %d0
    moveq #0, %d1
    tst.w scroll_dir(%a6)
    beq.s 1f
    move.w scroll_x0(%a6), %d0
    addi.w #20-PREP_AT, %d0
    moveq #1, %d1
1:  move.w %d0, (%a0)
    move.w %d1, 4(%a0)
    clr.w 6(%a0)
    rts

| a0 = the hero's box in the slot of the screen being drawn into (rect_slots).
ste_slot:
    lea rect_slots(%a6), %a0
    move.w slot_index(%a6), %d0
    lsl.w #4, %d0
    adda.w %d0, %a0
    rts

| a0 = the left one of the two playfields of a sideways scroll, a1 = the right one (the left one is the lower in memory: do_scroll sees to that).
ste_sides:
    movea.l pf_ptr(%a6), %a0
    movea.l next_ptr(%a6), %a1
    tst.w scroll_dir(%a6)
    bne.s 1f
    exg %a0, %a1
1:  rts

| A plain copy of a rectangle of whole words: a0 = from, a1 = to, d0 = the words of a line, d1 and d2 = the bytes from a line to the next there,
| d3 = lines. Clobbers d0-d5, a5.
ste_rc:
    movea.w #BLT, %a5
    bsr.w ste_copy_mode
    move.l %a0, B_SRC(%a5)
    move.l %a1, B_DST(%a5)
    move.w %d0, B_XCNT(%a5)
    move.w %d0, %d4
    add.w %d4, %d4
    subq.w #2, %d4
    sub.w %d4, %d1
    move.w %d1, B_SYINC(%a5)
    sub.w %d4, %d2
    move.w %d2, B_DYINC(%a5)
    move.l #512, %d4
    divu.w %d0, %d4                         | 512 words a piece
    bra.w ste_run

| The piece d0 (0 without him, 1 and 2 his walk frames) into the two playfields (d1 = 0), or out of them (d1 = 1). The piece can lie over both: its
| groups up to the left playfield's last, then the right one's. Clobbers d0-d5, a0-a3, a5.
ste_box:
    lea ste_sb(%pc), %a3
    movea.l SB_BUF(%a3), %a2
    mulu.w SB_SIZE+2(%a3), %d0
    adda.l %d0, %a2                         | the piece
    move.w %d1, -(%sp)
    moveq #16, %d0
    sub.w SB_SG(%a3), %d0                   | its groups in the left playfield
    bpl.s 1f
    moveq #0, %d0
1:  cmp.w SB_NG(%a3), %d0
    ble.s 2f
    move.w SB_NG(%a3), %d0
2:  move.w %d0, -(%sp)                      | (sp) = the left one's groups, 2(sp) = the way
    beq.s 4f
    bsr.s ste_sides
    move.w SB_SG(%a3), %d1
    lsl.w #3, %d1
    adda.w %d1, %a0
    move.w SB_L0(%a3), %d1
    mulu.w #PF_STRIDE, %d1
    adda.l %d1, %a0                         | the playfield's place
    movea.l %a0, %a1
    movea.l %a2, %a0
    lsl.w #2, %d0
    bsr.s 8f
4:  lea ste_sb(%pc), %a3
    move.w SB_NG(%a3), %d0
    sub.w (%sp), %d0                        | the groups in the right one
    beq.s 6f
    bsr.w ste_sides
    move.w SB_SG(%a3), %d1
    add.w (%sp), %d1
    subi.w #16, %d1
    lsl.w #3, %d1
    adda.w %d1, %a1
    move.w SB_L0(%a3), %d1
    mulu.w #PF_STRIDE, %d1
    adda.l %d1, %a1
    move.w (%sp), %d1
    lsl.w #3, %d1
    lea (%a2,%d1.w), %a0
    lsl.w #2, %d0
    bsr.s 8f
6:  addq.l #4, %sp
    rts
8:  move.w SB_NG(%a3), %d1                  | a0 = the piece's words, a1 = the playfield's, d0 = the words of a line
    lsl.w #3, %d1
    move.w #PF_STRIDE, %d2
    move.w SB_NL(%a3), %d3
    tst.w 4+2(%sp)
    beq.w ste_rc
    exg %a0, %a1
    exg %d1, %d2
    bra.w ste_rc

| The piece d0 onto the screen a4 where ste_scroll_prep draws him (d1 = 0), or kept from there (d1 = 1). Clobbers d0-d5, a0-a3, a5.
ste_box_screen:
    lea ste_sb(%pc), %a3
    movea.l SB_BUF(%a3), %a0
    mulu.w SB_SIZE+2(%a3), %d0
    adda.l %d0, %a0
    move.w SB_Y0(%a3), %d0
    mulu.w #STRIDE, %d0
    lea (%a4,%d0.l), %a1
    move.w SB_G0(%a3), %d0
    lsl.w #3, %d0
    adda.w %d0, %a1
    move.w %d1, -(%sp)
    move.w SB_NG(%a3), %d0
    move.w %d0, %d1
    lsl.w #3, %d1
    lsl.w #2, %d0
    move.w #STRIDE, %d2
    move.w SB_NL(%a3), %d3
    tst.w (%sp)+
    beq.w ste_rc
    exg %a0, %a1
    exg %d1, %d2
    bra.w ste_rc

| The seam's column for d3 lines from the playfield's line d0. The word of the window that has pixels of both playfields needs the left one's last
| group and the right one's first; once the picture has moved 16 pixels the old playfield has a group that is out of sight for good, next to the
| place the blitter reads on to: going right its group 0 in the next line takes the new one's group 0 of this line (the left playfield's words
| then run on into it), going left its group 15 in the line before takes the new one's group 15 (the right playfield's words start from it). The
| seam's word is then one of the left or the right playfield's blit: a word less read in every line and plane, and four blits less a frame.
| Clobbers d0-d5, a0-a1, a5.
ste_seam:
    mulu.w #PF_STRIDE, %d0
    bsr.w ste_sides
    adda.l %d0, %a0
    adda.l %d0, %a1
    tst.w scroll_dir(%a6)
    beq.s 1f
    exg %a0, %a1                            | going right: from the right one's group 0 to the left one's, a line on
    lea PF_STRIDE(%a1), %a1
    bra.s 2f
1:  lea 15*8(%a0), %a0                      | going left: from the left one's group 15 to the right one's, a line back
    lea 15*8-PF_STRIDE(%a1), %a1
2:  moveq #4, %d0
    move.w #PF_STRIDE, %d1
    move.w %d1, %d2
    bra.w ste_rc

| The window in the screen a4 with the picture moved d0 pixels (1 to 256): the old playfield (pf_ptr) and the new one (next_ptr) side by side from
| the camera's line, the new one on the right when scroll_dir is 1. The line of the two starts at pixel s (d0, or 256 - d0 to the left); with s a
| multiple of 16 the four planes of each part are one plain copy. Else each plane is three blits of whole words, the shift made by the skew with FXSR
| (every word of the screen needs two of the source): the left playfield's words, the one word that has pixels of both (its two source words are the
| left one's last and the right one's first: the source's x increment is the distance between them), and the right playfield's. From 16 pixels on
| (SB_MERGE) the word of both is in the old playfield's dead column (ste_seam), and it is the last word of the left one's blit (going right) or the
| first of the right one's (going left): two blits a plane. No masks, so nothing of the screen is read. Clobbers d0-d6, a0-a3, a5.
ste_hwindow:
    move.w camera(%a6), %d2
    mulu.w #PF_STRIDE, %d2
    movea.l pf_ptr(%a6), %a0                | the left one: the old one going right
    movea.l next_ptr(%a6), %a1
    tst.w scroll_dir(%a6)
    bne.s 1f
    exg %a0, %a1
    neg.w %d0
    addi.w #256, %d0
1:  adda.l %d2, %a0
    adda.l %d2, %a1
    lea WIN_TOP*STRIDE+LEFT_BYTES(%a4), %a2
    movea.w #BLT, %a5
    move.w %d0, %d6
    lsr.w #4, %d6                           | m: the left one's first group
    andi.w #15, %d0                         | r
    bne.s 4f
    bsr.w ste_copy_mode                     | no shift: the groups m to 15 of the left one, then the groups 0 to m - 1 of the right one
    moveq #16, %d1
    sub.w %d6, %d1
    beq.s 2f
    move.w %d6, %d0
    lsl.w #3, %d0
    lea (%a0,%d0.w), %a3
    move.l %a3, B_SRC(%a5)
    move.l %a2, B_DST(%a5)
    bsr.s 3f
2:  move.w %d6, %d1
    beq.s 9f
    move.l %a1, B_SRC(%a5)
    moveq #16, %d0
    sub.w %d6, %d0
    lsl.w #3, %d0
    lea (%a2,%d0.w), %a3
    move.l %a3, B_DST(%a5)
3:  lsl.w #2, %d1                           | d1 groups: the words of a line
    move.w %d1, B_XCNT(%a5)
    add.w %d1, %d1
    moveq #2, %d0
    sub.w %d1, %d0
    move.w %d0, %d1
    addi.w #PF_STRIDE, %d1
    move.w %d1, B_SYINC(%a5)
    addi.w #STRIDE, %d0
    move.w %d0, B_DYINC(%a5)
    move.w #WINDOW_LINES, %d3
    moveq #8, %d4
    bra.w ste_run
9:  rts
4:  moveq #8, %d1                           | shifted: a plane at a time
    move.w %d1, B_DXINC(%a5)
    moveq #-1, %d1
    move.w %d1, B_EM1(%a5)
    move.w %d1, B_EM2(%a5)
    move.w %d1, B_EM3(%a5)
    move.w #0x0203, B_HOP(%a5)
    moveq #16+B_FXSR-256, %d1
    sub.b %d0, %d1
    move.b %d1, B_SKEW(%a5)                 | to the left by r: a skew of 16 - r, and two source words for the first word of a line
    move.w %d6, %d0
    lsl.w #3, %d0
    adda.w %d0, %a0                         | the left one's group m
    moveq #15, %d2
    sub.w %d6, %d2                          | its whole words on the screen: 15 - m
    lea ste_sb(%pc), %a3
    move.w #1, SB_SEAM(%a3)                 | the seam's word a blit of its own; then the right one's m words
    move.w %d6, SB_RN(%a3)
    move.w %d2, %d0
    addq.w #1, %d0
    lsl.w #3, %d0
    move.w %d0, SB_RDST(%a3)
    tst.w SB_MERGE(%a3)
    beq.s 50f
    clr.w SB_SEAM(%a3)                      | the seam's word is in the old playfield's dead column (ste_seam):
    tst.w scroll_dir(%a6)
    beq.s 49f
    addq.w #1, %d2                          | going right the left one's blit goes a word further
    bra.s 50f
49: subq.l #8, %a1                          | going left the right one's starts a word earlier
    addq.w #1, SB_RN(%a3)
    subq.w #8, SB_RDST(%a3)
50: moveq #3, %d1
5:  tst.w %d2
    beq.s 6f
    move.w #8, B_SXINC(%a5)                 | the left one: 15 - m words from its groups m to 15
    move.w %d2, B_XCNT(%a5)
    move.w %d2, %d0
    lsl.w #3, %d0
    neg.w %d0
    addi.w #PF_STRIDE, %d0
    move.w %d0, B_SYINC(%a5)
    addi.w #STRIDE-PF_STRIDE+8, %d0
    move.w %d0, B_DYINC(%a5)
    move.l %a0, B_SRC(%a5)
    move.l %a2, B_DST(%a5)
    move.w #WINDOW_LINES, %d3
    moveq #40, %d4
    bsr.w ste_run
6:  move.w ste_sb+SB_SEAM(%pc), %d0
    beq.w 61f
    move.l %a1, %d0                         | the word of both: the left one's group 15, then the right one's group 0
    sub.l %a0, %d0
    move.w %d6, %d3
    lsl.w #3, %d3
    add.w %d3, %d0                          | (a0 is at group m)
    subi.w #15*8, %d0
    move.w %d0, B_SXINC(%a5)
    neg.w %d0
    addi.w #PF_STRIDE, %d0
    move.w %d0, B_SYINC(%a5)
    move.w #1, B_XCNT(%a5)
    move.w #STRIDE, B_DYINC(%a5)
    lea 15*8(%a0), %a3
    suba.w %d3, %a3
    move.l %a3, B_SRC(%a5)
    move.w %d2, %d0
    lsl.w #3, %d0
    lea (%a2,%d0.w), %a3
    move.l %a3, B_DST(%a5)
    move.w #WINDOW_LINES, %d3
    move.w %d3, %d4
    bsr.w ste_run
61: move.w ste_sb+SB_RN(%pc), %d0
    beq.s 7f
    move.w #8, B_SXINC(%a5)                 | the right one: its words from its group 0 on (or from the seam's column before it)
    move.w %d0, B_XCNT(%a5)
    lsl.w #3, %d0
    neg.w %d0
    addi.w #PF_STRIDE, %d0
    move.w %d0, B_SYINC(%a5)
    addi.w #STRIDE-PF_STRIDE+8, %d0
    move.w %d0, B_DYINC(%a5)
    move.l %a1, B_SRC(%a5)
    move.w ste_sb+SB_RDST(%pc), %d0
    lea (%a2,%d0.w), %a3
    move.l %a3, B_DST(%a5)
    move.w #WINDOW_LINES, %d3
    moveq #40, %d4
    bsr.w ste_run
7:  addq.l #2, %a0                          | the next plane
    addq.l #2, %a1
    addq.l #2, %a2
    dbra %d1, 5b
    rts

| do_vscroll's steps (viewer.s), entered where the 68000's loop is: d3 = the window's top line in the two playfields at the end, d4 = now, d5 = at
| the start, d6 = 1 down, 0 up, d7 = his y on the old screen, a2 = the lower playfield, a4 = the screen to draw into. Each frame: SCROLL_PX lines
| further (the last step what is left), the window copied from that line (the playfields follow each other in memory), the hero where the old picture
| carries him (vs_step's rule, blit.s: the difference to where the new screen puts him made up over the scroll), pending_vtop, the screen shown.
ste_vscroll:
    STE_IMAGE %a6
    jsr wait_vbl(%a6)                       | (the first step gets a frame of its own: right behind the wait's last poll it came to 133,000 cycles, a whole
                                            | frame of 60 Hz; a step is about 128,000: the window 103,500, him 19,000 with a shield and a sword)
1:  move.w %d3, %d0
    sub.w %d4, %d0
    beq.w 9f
    cmpi.w #SCROLL_PX, %d0
    ble.s 2f
    moveq #SCROLL_PX, %d0
2:  cmpi.w #-SCROLL_PX, %d0
    bge.s 3f
    moveq #-SCROLL_PX, %d0
3:  add.w %d0, %d4
    move.w %d3, %d1
    sub.w %d4, %d1                          | the lines still to go (signed)
    move.w %d1, %d0
    bpl.s 4f
    neg.w %d0
4:  move.w %d7, %d2                         | his line in the two playfields, less the new screen's: down y - 208, up y + 16
    addi.w #16, %d2
    tst.w %d6
    beq.s 5f
    subi.w #208+16, %d2
5:  muls.w %d2, %d0
    move.w %d3, %d2
    sub.w %d5, %d2
    bpl.s 6f
    neg.w %d2
6:  divs.w %d2, %d0                         | that difference, scaled down with the lines still to go
    add.w %d0, %d1
    tst.w %d6
    bne.s 7f
    addi.w #192, %d1                        | up: the new screen puts him at 192
7:  move.w %d4, %d0
    mulu.w #PF_STRIDE, %d0
    add.l %a2, %d0
    move.l %d0, view_src(%a6)
    movem.l %d1/%d3-%d7/%a2, -(%sp)
    movea.l %d0, %a0
    lea WIN_TOP*STRIDE+LEFT_BYTES(%a4), %a1
    move.w #WINDOW_LINES, %d3
    bsr.w ste_window
    move.l (%sp), %d1
    move.w hero_y(%a6), -(%sp)
    move.w %d1, hero_y(%a6)
    jsr draw_hero(%a6)
    move.w (%sp)+, hero_y(%a6)
    move.w 2*4+2(%sp), pending_vtop(%a6)    | (d4)
    jsr present_swap(%a6)
    STE_IMAGE %a6
    movem.l (%sp)+, %d1/%d3-%d7/%a2
    bra.w 1b
9:  rts

| ---------------------------------------------------------------------------------------------------------------------------- the sprites
| A pose (a list of 8x8 tiles) is made once into one picture, a mask and four planes for each 16 pixels of a line, and kept in the cache, a pool of
| STE_POOL_BYTES behind the store: a table of slots found from the key (the address of the pose's list), then the entries, one after the other; when
| the pool is full, or the package or the hero's equipment changes (the lists and images of the keys are made again in the same places), it is
| emptied. The picture is drawn with the blitter, a plane at a time: the mask's pass (the picture's pixels cleared) and the plane's (its pixels
| set), with the skew doing the shift. The pixels are the 68000's (en_blit, blit_tile): a tile that starts outside the playfield (x under 32, or 288
| and more) is left out, which is a whole column of 8 pixels of the picture, and the lines outside the screen are cut.
| A pose is left to the 68000 (the entry says so) when its tiles are not all a multiple of 8 pixels apart, when it is so sparse that the blits would
| cost more than the tiles (the pieces of a dying boss), or when it is too big to keep.
ste_pool:
    .long 0                                 | the pool (0: not made yet)
ste_free:
    .long 0                                 | its next free byte
ste_pkg:
    .long -1                                | cur_area and cur_pal of the package the entries are of
ste_hero_key:
    .long -1, -1, -1, -1                    | hero_img_key and hero_pose_key the hero's entries are of
ste_stats:
    .long 0, 0, 0, 0                        | (for the tests) poses drawn from the cache, pictures made, poses left to the 68000, times the pool was emptied

| en_tiles (blit.s) for the STE: the same arguments (a6 = the pose's list, on the stack the x, the line and the images, a3 = en_blit's table, a4 =
| the screen), the same pixels. Clobbers everything but a4.
ste_tiles:
    move.l %a6, -(%sp)
    movea.l %a6, %a0
    move.l %a6, %d2                         | the key
    moveq #0, %d3                           | the list's form: bytes, the image's offset
    move.w 8(%sp), %d0
    move.w 10(%sp), %d1
    movea.l 12(%sp), %a1
    STE_IMAGE %a6
    bsr.w ste_draw
    beq.s 9f
    tst.w behind_v(%a6)                     | not a pose for the blitter: the tiles one by one
    movea.l (%sp)+, %a6                     | (the flags stay)
    bne.w en_tiles_behind
    bra.w en_tiles
9:  movea.l (%sp)+, %a6
    rts

| A part of the hero (hero_draw_part, hero.s): a6 = the pose's list (words: x, line, image number), a4 = the screen. Z set: drawn. Z clear: not
| (he dissolves, or the pose is not one for the blitter): the caller draws the tiles. Keeps a2, a4, a6.
ste_hero_tiles:
    movem.l %a2/%a6, -(%sp)
    movea.l %a6, %a0
    move.l %a6, %d2
    STE_IMAGE %a6
    tst.w hero_dead(%a6)
    bne.s 9f
    lea hero_img_key(%a6), %a1              | what he wears, or his colours, changed: his lists and images are others now
    lea ste_hero_key(%pc), %a2
    moveq #3, %d0
1:  cmpm.l (%a1)+, (%a2)+
    dbne %d0, 1b
    beq.s 3f
    lea hero_img_key(%a6), %a1
    lea ste_hero_key(%pc), %a2
    moveq #3, %d0
2:  move.l (%a1)+, (%a2)+
    dbra %d0, 2b
    bsr.w ste_flush
3:  moveq #4, %d3                           | the list's form: words, the image's number
    move.w hero_x(%a6), %d0
    move.w hero_y(%a6), %d1
    sub.w camera(%a6), %d1
    movea.l hero_ram(%a6), %a1
    lea HERO_IMAGES_AT(%a1), %a1
    bsr.s ste_draw
9:  movem.l (%sp)+, %a2/%a6                 | (the flags stay)
    rts

| A spell (draw_spell, viewer.s): a5 = the pose's list (words), a4 = the screen. Z set: drawn; Z clear: the caller draws the tiles. Keeps a2-a6.
ste_spell_tiles:
    movem.l %a2-%a3/%a5-%a6, -(%sp)
    movea.l %a5, %a0
    move.l %a5, %d2
    STE_IMAGE %a6
    moveq #4, %d3
    move.w spell_state+4(%a6), %d0
    move.w spell_state+8(%a6), %d1
    sub.w camera(%a6), %d1
    movea.l pkg_ptr+PKG_MAGIC_IMAGES(%a6), %a1
    bsr.s ste_draw
    movem.l (%sp)+, %a2-%a3/%a5-%a6
    rts

    .ifdef NPCS
| A person (npc_draw, town.s): a5 = the pose's list (words: x, line, image number, ended by NPC_END), a6 = the images (blit_tile's form: a mask byte
| and four plane bytes a line), d4 = the person's x, d5 = the line, a4 = the screen. Their pictures change with the screen, so the picture is made
| each time and not kept. Z set: drawn. Keeps a2-a6 and d7.
ste_npc_tiles:
    movem.l %d7/%a2-%a3/%a5-%a6, -(%sp)
    movea.l %a5, %a0
    movea.l %a6, %a1
    move.w %d4, %d0
    move.w %d5, %d1
    moveq #8, %d3
    STE_IMAGE %a6
    bsr.s ste_draw
    movem.l (%sp)+, %d7/%a2-%a3/%a5-%a6
    rts
    .endif

| d0 = the x of the pose's origin on the screen, d1 = its line, a0 = the list, a1 = the images, d2 = the key, d3 = the list's form (0: bytes x and
| line, a word the image's offset, ended by a negative x; 4: words x, line and image number, ended by a negative x; 8: as 4 but ended by NPC_END, the
| images in blit_tile's form, and nothing kept), a4 = the screen, a6 = the image's start. Z set: drawn (or nothing of it is on the screen). Z clear:
| the 68000 must draw it. Keeps a3, a4, a6.
ste_draw:
    cmpi.l #1, upd_count(%a6)               | the main loop's first pass is the 68000's: it starts between two VBLs, and making the pictures in it could
    bhi.s 0f                                | take it over the next one, a VBL later than the other builds (the tests' VBLs are theirs: AGENTS.md 5i, Timing)
    moveq #1, %d4                           | Z clear
    rts
0:  movem.l %a3-%a4, -(%sp)
    movem.w %d0-%d1, -(%sp)                 | (sp) = x, 2(sp) = line
    move.l ste_pool(%pc), %d4
    bne.s 1f
    movea.l npc_buf(%a6), %a2               | the pool: the last STE_POOL_BYTES of the store's room (machine.s)
    adda.l #NPC_RAM_BYTES+STORE_BYTES-STE_POOL_BYTES, %a2
    lea ste_pool(%pc), %a5
    move.l %a2, (%a5)
    bsr.w ste_flush
1:  move.l cur_area(%a6), %d4               | (and cur_pal) another package: its lists and images lie where the last one's did
    lea ste_pkg(%pc), %a2
    cmp.l (%a2), %d4
    beq.s 2f
    move.l %d4, (%a2)
    bsr.w ste_flush
2:  suba.l %a2, %a2                         | (no slot)
    cmpi.w #8, %d3
    beq.s 5f
    move.w %d2, %d4                         | the key's slot
    lsr.w #1, %d4
    move.w %d4, %d5
    lsr.w #6, %d5
    eor.w %d5, %d4
    andi.w #STE_SLOTS-1, %d4
    lsl.w #2, %d4
    movea.l ste_pool(%pc), %a2
    adda.w %d4, %a2
    move.l (%a2), %d4
    beq.s 5f                                | free: the entry goes here
    movea.l %d4, %a5
    cmp.l (%a5), %d2
    beq.s 6f
    move.l 4(%a2), %d4                      | the next slot
    beq.s 4f
    movea.l %d4, %a5
    cmp.l (%a5), %d2
    beq.s 6f
    bra.s 5f                                | both taken by others: the first one's is forgotten
4:  addq.l #4, %a2
5:  bsr.w ste_make                          | a5 = the entry
    bra.s 7f
6:  lea ste_stats(%pc), %a2
    addq.l #1, (%a2)
7:  tst.w SC_W16(%a5)
    bne.s ste_blit
    lea ste_stats+8(%pc), %a2
    addq.l #1, (%a2)
    addq.l #4, %sp
    movem.l (%sp)+, %a3-%a4
    moveq #1, %d0                           | Z clear
    rts

| The picture a5 at the place on the stack, into the screen a4.
ste_blit:
    move.w (%sp), %d0
    add.w SC_OX(%a5), %d0                   | X: the screen's x of the picture's first pixel
    lea ste_geo(%pc), %a1
    move.w %d0, G_X(%a1)
    move.w 2(%sp), %d1
    add.w SC_OY(%a5), %d1                   | Y
    moveq #0, %d2                           | the picture's first line on the screen
    tst.w %d1
    bpl.s 1f
    move.w %d1, %d2
    neg.w %d2
1:  move.w #SCREEN_LINES, %d3
    sub.w %d1, %d3
    cmp.w SC_H(%a5), %d3
    ble.s 2f
    move.w SC_H(%a5), %d3                   | and the line behind its last
2:  sub.w %d2, %d3                          | lines
    ble.w ste_blit_done
    moveq #0, %d4                           | the first column of 8 pixels that starts in the playfield (x 32 and more) ...
    moveq #LEFT_BYTES*2, %d5
    sub.w %d0, %d5
    ble.s 3f
    addq.w #7, %d5
    lsr.w #3, %d5
    move.w %d5, %d4
3:  move.w #288+7, %d5                      | ... and the one behind the last that does (x under 288)
    sub.w %d0, %d5
    bmi.w ste_blit_done
    lsr.w #3, %d5
    cmp.w SC_W8(%a5), %d5
    ble.s 4f
    move.w SC_W8(%a5), %d5
4:  cmp.w %d4, %d5
    ble.w ste_blit_done
    lsl.w #3, %d4                           | cl: the picture's first pixel drawn
    lsl.w #3, %d5                           | cr: and the one behind the last
    move.w %d0, %d6
    add.w %d4, %d6                          | xl: the screen's x of the first
    move.w %d0, %d7
    add.w %d5, %d7
    subq.w #1, %d7                          | and of the last
    add.w %d2, %d1
    move.w %d1, G_YT(%a1)
    mulu.w #STRIDE, %d1
    lea (%a4,%d1.l), %a3
    move.w %d6, %d1
    lsr.w #4, %d1                           | the screen's first group
    move.w %d1, G_XLG(%a1)
    move.w %d7, %d0
    lsr.w #4, %d0
    sub.w %d1, %d0
    addq.w #1, %d0                          | nd: the screen's words a line and a plane
    lsl.w #3, %d1
    adda.w %d1, %a3                         | a3 = plane 0's first word on the screen
    move.w SC_W16(%a5), %d1
    mulu.w #10, %d1                         | the bytes of a line of the picture
    mulu.w %d1, %d2
    lea SC_DATA(%a5,%d2.l), %a2
    move.w %d4, %d2
    lsr.w #4, %d2                           | the picture's first word
    subq.w #1, %d5
    lsr.w #4, %d5
    sub.w %d2, %d5
    addq.w #1, %d5                          | ns: the picture's words
    mulu.w #10, %d2
    adda.w %d2, %a2                         | a2 = the mask's first word
    movea.w #BLT, %a0
    move.l %a2, G_SRC(%a1)
    move.l %a3, G_DST(%a1)
    move.w %d0, G_ND(%a1)
    move.w %d3, G_LINES(%a1)
    andi.w #15, %d6                         | b: the first pixel's place in its word on the screen
    andi.w #15, %d4                         | a: and in the picture's (0 or 8)
    andi.w #15, %d7
    moveq #-1, %d2
    lsr.w %d6, %d2                          | the first word's mask
    moveq #15, %d1
    sub.w %d7, %d1
    moveq #-1, %d7
    lsl.w %d1, %d7                          | the last word's
    cmpi.w #1, %d0
    bne.s 5f
    and.w %d7, %d2                          | one word: both
5:  move.w %d2, G_EM1(%a1)
    move.w %d7, G_EM3(%a1)
    move.w %d0, %d7                         | the words read in a line: nd ...
    sub.w %d4, %d6                          | the skew: b - a to the right ...
    bpl.s 6f
    addi.w #16+B_FXSR, %d6                  | ... or to the left: the line's first word needs two of the picture's (FXSR)
    addq.w #1, %d7                          | ... and one more
6:  cmp.w %d5, %d7
    ble.s 7f
    cmpi.w #1, %d0
    beq.s 7f                                | (a line of one word reads the word behind the picture's last, which the mask cuts: no NFSR there)
    ori.w #B_NFSR, %d6                      | the line's last word has nothing new from the picture (NFSR)
    subq.w #1, %d7
7:  subq.w #1, %d7
    mulu.w #10, %d7
    move.w SC_W16(%a5), %d1
    mulu.w #10, %d1
    sub.w %d7, %d1                          | from the last word read to the next line's first
    subq.w #1, %d0
    lsl.w #3, %d0
    move.w #STRIDE, %d5
    sub.w %d0, %d5                          | and on the screen
    move.w SC_PLANES(%a5), %d2
    move.w %d2, G_PLANES(%a1)
    tst.w behind_v(%a6)
    bne.w ste_behind                        | a half of the sprite is behind the background
    move.b %d6, B_SKEW(%a0)
    move.w %d1, B_SYINC(%a0)
    move.w #10, B_SXINC(%a0)
ste_blit_planes:                            | a2 = the mask, a3 = the screen, d2 = the planes, d3 = the lines, d5 = the screen's step to the next line; the source is set
    move.w G_ND(%a1), B_XCNT(%a0)
    move.w G_EM1(%a1), B_EM1(%a0)
    move.w #-1, B_EM2(%a0)
    move.w G_EM3(%a1), B_EM3(%a0)
    move.w %d5, B_DYINC(%a0)
    move.w #8, B_DXINC(%a0)
    move.b #2, B_HOP(%a0)
    lea 2(%a2), %a1                         | the plane's first word
    moveq #B_GO-256, %d7
    moveq #3, %d4
8:  move.l %a2, B_SRC(%a0)                  | the mask: its pixels cleared in the plane
    move.l %a3, B_DST(%a0)
    move.w %d3, B_YCNT(%a0)
    move.b #4, B_LOP(%a0)
    move.b %d7, B_CTRL(%a0)
    lsr.w #1, %d2
    bcc.s 9f                                | (no pixel of the picture is set in this plane)
    move.l %a1, B_SRC(%a0)                  | the plane: its pixels set
    move.l %a3, B_DST(%a0)
    move.w %d3, B_YCNT(%a0)
    move.b #7, B_LOP(%a0)
    move.b %d7, B_CTRL(%a0)
9:  addq.l #2, %a1
    addq.l #2, %a3
    dbra %d4, 8b
ste_blit_done:
    addq.l #4, %sp
    movem.l (%sp)+, %a3-%a4
    moveq #0, %d0                           | Z set
    rts

| A sprite with a half behind the background (behind_v, behind_ox: enemy.s behind_set; the 68000's is bh_tile, blit.s): the tiles of its columns that
| are behind (every other column of 8 pixels from behind_ox, bit 0 of behind_v the first) lose the pixels that lie over a block's pixel that is not
| colour 0. The package has a mask for each such block, 16 words (a bit set where the sprite shows), and the blocks' columns are the screen's words. So:
| the picture is copied, shifted, to where it lies on the screen (the scratch at the pool's end: its mask and planes, 10 bytes a word, as the entries
| are); every block under it that has a mask takes the hidden pixels out of the five, a blit with the block's mask as the halftone pattern and the
| columns that are behind as the masks of the words; the result is drawn without a shift.
| Here: a0 = BLT, a1 = ste_geo (filled), a2 = the picture's mask, a3 = the screen, a5 = the entry, d1 = the source's step to the next line, d2 = the
| planes, d3 = the lines, d5 = the screen's step, d6 = the skew.
ste_behind:
    move.w G_ND(%a1), %d0
    mulu.w #10, %d0                         | the bytes of a line of the copy
    move.w %d0, %d4
    mulu.w %d3, %d4
    cmpi.l #STE_SCRATCH, %d4
    bls.s 1f
    lea ste_stats+8(%pc), %a2               | too big for the scratch: the 68000 draws it
    addq.l #1, (%a2)
    addq.l #4, %sp
    movem.l (%sp)+, %a3-%a4
    moveq #1, %d0                           | Z clear
    rts
1:  move.w %d5, G_DYINC(%a1)
    move.w %d0, G_RB(%a1)
    movea.l ste_pool(%pc), %a4
    adda.l #STE_ROOM, %a4                   | a4 = the copy
    | the picture, shifted, into the copy: the mask and the planes that have pixels
    move.b %d6, B_SKEW(%a0)
    move.w %d1, B_SYINC(%a0)
    moveq #10, %d0
    move.w %d0, B_SXINC(%a0)
    move.w %d0, B_DXINC(%a0)
    move.w %d0, B_DYINC(%a0)                | (the copy's lines follow each other)
    moveq #-1, %d0
    move.w %d0, B_EM1(%a0)
    move.w %d0, B_EM2(%a0)
    move.w %d0, B_EM3(%a0)
    move.w G_ND(%a1), B_XCNT(%a0)
    move.w #0x0203, B_HOP(%a0)
    move.w %d2, %d4
    add.w %d4, %d4
    addq.w #1, %d4                          | the mask, then the planes
    movea.l %a4, %a3
    moveq #4, %d7
2:  lsr.w #1, %d4
    bcc.s 3f
    move.l %a2, B_SRC(%a0)
    move.l %a3, B_DST(%a0)
    move.w %d3, B_YCNT(%a0)
    move.b #B_GO, B_CTRL(%a0)
3:  addq.l #2, %a2
    addq.l #2, %a3
    dbra %d7, 2b
    | the columns that are behind, as a pattern of 16 pixels: the picture's columns of 8 pixels start at X, and the column at behind_ox + 16 k is bit 0's
    move.w G_X(%a1), %d0
    move.w %d0, %d4
    sub.w behind_ox(%a6), %d4
    asr.w #3, %d4                           | the first column's number from behind_ox
    neg.w %d0
    andi.w #15, %d0
    move.w #0xFF00, %d7
    rol.w %d0, %d7                          | the pixels of the picture's even columns in a word of the screen
    btst #0, %d4
    beq.s 4f
    not.w %d7                               | ... which are the odd ones from behind_ox
4:  moveq #0, %d6
    move.w behind_v(%a6), %d0
    btst #0, %d0
    beq.s 5f
    move.w %d7, %d6
5:  btst #1, %d0
    beq.s 6f
    not.w %d7
    or.w %d7, %d6                           | d6 = the pixels of a word that are in a column behind the background
6:  move.w #0x0101, B_HOP(%a0)              | the halftone pattern alone, and-ed into the copy
    clr.b B_SKEW(%a0)
    move.w #5, B_XCNT(%a0)
    move.w #2, B_DXINC(%a0)
    move.w G_RB(%a1), %d0
    subq.w #8, %d0
    move.w %d0, B_DYINC(%a0)
    move.w G_XLG(%a1), %d7                  | the screen's group: block column + 2 (the table has a column before the screen's)
    subq.w #1, %d7
    add.w %d7, %d7                          | the block's place in a row of the table
    move.w G_ND(%a1), %d4
    subq.w #1, %d4                          | the words of a line - 1: the column counter
    movea.l %a4, %a3                        | the copy's column
    move.w G_EM1(%a1), %d0                  | the first word's pixels
7:  tst.w %d4
    bne.s 8f
    and.w G_EM3(%a1), %d0                   | the last word's
8:  and.w %d6, %d0
    beq.w 14f                               | nothing of this word is behind
    move.w %d0, B_EM1(%a0)
    move.w %d0, B_EM2(%a0)
    move.w %d0, B_EM3(%a0)
    move.w G_YT(%a1), %d0
    add.w camera(%a6), %d0
    subi.w #WIN_TOP, %d0                    | the world's line of the copy's first
    move.w %d3, %d5                         | the lines to go
    movea.l %a3, %a2
9:  move.w %d0, %d1
    andi.w #15, %d1                         | the line in its block
    moveq #16, %d2
    sub.w %d1, %d2
    cmp.w %d5, %d2
    ble.s 10f
    move.w %d5, %d2                         | the lines of the copy in this block
10: move.l %d0, -(%sp)
    asr.w #4, %d0
    addq.w #1, %d0                          | the table's row
    mulu.w #36, %d0
    add.w %d7, %d0
    lea behind_tab(%a6), %a5
    move.w (%a5,%d0.w), %d0
    beq.s 12f                               | a block without a mask: the sprite shows
    movea.l bh_part(%a6), %a5
    adda.w %d0, %a5                         | the block's mask
    lea HALFTONE(%a0), %a1
    .rept 8
    move.l (%a5)+, (%a1)+
    .endr
    move.l %a2, B_DST(%a0)
    move.w %d2, B_YCNT(%a0)
    ori.b #B_GO, %d1
    move.b %d1, B_CTRL(%a0)                 | (the pattern's first line is the block's)
12: move.l (%sp)+, %d0
    add.w %d2, %d0
    move.w %d2, %d1
    lea ste_geo(%pc), %a1
    mulu.w G_RB(%a1), %d1
    adda.l %d1, %a2
    sub.w %d2, %d5
    bgt.s 9b
14: moveq #-1, %d0                          | (the words between the first and the last: every pixel)
    lea 10(%a3), %a3
    addq.w #2, %d7
    dbra %d4, 7b
    | the copy onto the screen, no shift
    lea ste_geo(%pc), %a1
    movea.l %a4, %a2
    movea.l G_DST(%a1), %a3
    move.w G_PLANES(%a1), %d2               | (a5 is not the entry any more)
    move.w G_DYINC(%a1), %d5
    moveq #10, %d0
    move.w %d0, B_SXINC(%a0)
    move.w %d0, B_SYINC(%a0)                | (the copy's lines follow each other)
    bra.w ste_blit_planes

    .equ G_SRC, 0                           | ste_blit's numbers for ste_behind
    .equ G_DST, 4
    .equ G_ND, 8                            | the screen's words a line and a plane
    .equ G_LINES, 10
    .equ G_EM1, 12
    .equ G_EM3, 14
    .equ G_X, 16                            | the screen's x of the picture's first pixel
    .equ G_YT, 18                           | the screen's line of the first line drawn
    .equ G_XLG, 20                          | the screen's first group
    .equ G_DYINC, 22
    .equ G_RB, 24                           | the bytes of a line of the copy
    .equ G_PLANES, 26
ste_geo:
    .space 28

| The table is emptied and the pool is free again. Clobbers d4, a2, a5.
ste_flush:
    movea.l ste_pool(%pc), %a2
    move.l %a2, %d4
    beq.s 9f
    move.w #STE_SLOTS, %d4
1:  clr.l (%a2)+
    dbra %d4, 1b
    lea ste_free(%pc), %a5
    move.l %a2, (%a5)
    lea ste_stats+12(%pc), %a5
    addq.l #1, (%a5)
9:  rts

| Makes the entry of a pose: a0 = the list, a1 = the images, d2 = the key, d3 = the list's form, a2 = the slot (0: none, the picture is not kept).
| Out: a5 = the entry (SC_W16 0: the 68000 draws this pose). Keeps d3, a4, a6 and the stack's x and line; clobbers the rest.
ste_make:
    movem.l %d2-%d3/%a0-%a2/%a4, -(%sp)     | 0 key, 4 form, 8 list, 12 images, 16 slot, 20 the screen
    move.w #0x7FFF, %d4                     | the box of the tiles' places: x from d4 to d5, lines from d6 to d7
    move.w #-0x7FFF, %d5
    move.w %d4, %d6
    move.w %d5, %d7
    moveq #0, %d2                           | the tiles
1:  tst.w %d3
    bne.s 2f
    moveq #0, %d0
    move.b (%a0)+, %d0
    bmi.s 6f
    moveq #0, %d1
    move.b (%a0)+, %d1
    bra.s 4f
2:  move.w (%a0)+, %d0
    cmpi.w #8, %d3
    beq.s 3f
    tst.w %d0
    bmi.s 6f
    bra.s 31f
3:  cmpi.w #NPC_END_WORD, %d0
    beq.s 6f
31: move.w (%a0)+, %d1
4:  addq.l #2, %a0
    cmp.w %d4, %d0
    bge.s 41f
    move.w %d0, %d4
41: cmp.w %d5, %d0
    ble.s 42f
    move.w %d0, %d5
42: cmp.w %d6, %d1
    bge.s 43f
    move.w %d1, %d6
43: cmp.w %d7, %d1
    ble.s 44f
    move.w %d1, %d7
44: addq.w #1, %d2
    bra.s 1b
6:  movea.l ste_free(%pc), %a5              | the entry's head: SC_W16 0 until the picture is made
    lea ste_stats+4(%pc), %a0
    addq.l #1, (%a0)
    tst.w %d2
    beq.w ste_make_no                       | (nothing in it)
    sub.w %d4, %d5
    addq.w #8, %d5                          | the width
    sub.w %d6, %d7
    addq.w #8, %d7                          | the height
    move.w %d5, %d0
    addi.w #15, %d0
    lsr.w #4, %d0                           | the words a line
    move.w %d0, %d1
    mulu.w #10, %d1
    mulu.w %d7, %d1                         | the picture's bytes
    cmpi.l #STE_MAX, %d1
    bhi.w ste_make_no
    movea.l %d1, %a3                        | (kept)
    move.w %d0, %d1
    addq.w #1, %d1
    mulu.w %d7, %d1
    mulu.w #96, %d1
    addi.l #1500, %d1                       | what the blits cost: 24 cycles a word and a plane, both passes ...
    mulu.w #2300, %d2                       | ... and the tiles one by one
    cmp.l %d2, %d1
    bcc.w ste_make_no                       | sparse: the 68000 is quicker
    move.l %a3, %d1
    moveq #SC_DATA+2+1, %d2                 | the head, and a word the blitter may read behind the last line
    add.l %d1, %d2
    bclr #0, %d2
    add.l %a5, %d2
    movea.l ste_pool(%pc), %a0
    adda.l #STE_ROOM, %a0
    cmp.l %a0, %d2
    bls.s 7f
    sub.l %a5, %d2
    movem.l %d4/%a2, -(%sp)
    bsr.w ste_flush                         | full: everything goes (the slot is free again)
    movem.l (%sp)+, %d4/%a2
    movea.l ste_free(%pc), %a5
    add.l %a5, %d2
7:  lea ste_free(%pc), %a0
    move.l %d2, (%a0)
    move.l (%sp), SC_KEY(%a5)
    move.w %d0, SC_W16(%a5)
    move.w %d7, SC_H(%a5)
    move.w %d4, SC_OX(%a5)
    move.w %d6, SC_OY(%a5)
    lsr.w #3, %d5
    move.w %d5, SC_W8(%a5)
    | the picture cleared (the blitter writes zeros: 4 cycles a word)
    movea.w #BLT, %a0
    lea SC_DATA(%a5), %a1
    move.l %a1, B_DST(%a0)
    moveq #2, %d1
    move.w %d1, B_DXINC(%a0)
    move.w %d1, B_DYINC(%a0)
    moveq #-1, %d1
    move.w %d1, B_EM1(%a0)
    move.w %d1, B_EM2(%a0)
    move.w %d1, B_EM3(%a0)
    clr.b B_LOP(%a0)
    clr.b B_SKEW(%a0)
    mulu.w #5, %d0
    move.w %d0, B_XCNT(%a0)                 | the words of a line
    add.w %d0, %d0
    move.w %d0, %d5                         | d5 = the bytes of a line
8:  moveq #16, %d1
    cmp.w %d7, %d1
    ble.s 81f
    move.w %d7, %d1
81: move.w %d1, B_YCNT(%a0)
    move.b #B_GO, B_CTRL(%a0)
    sub.w %d1, %d7
    bgt.s 8b
    | the tiles into it, each at its byte column: the mask byte and, with one movep.l, the four plane bytes
    movea.l 8(%sp), %a0
    movea.l 12(%sp), %a3
    moveq #0, %d4                           | the plane bytes of all the tiles, or-ed
10: tst.w %d3
    bne.s 11f
    moveq #0, %d0
    move.b (%a0)+, %d0
    bmi.w 30f
    moveq #0, %d1
    move.b (%a0)+, %d1
    moveq #0, %d2
    move.w (%a0)+, %d2
    bra.s 14f
11: move.w (%a0)+, %d0
    cmpi.w #8, %d3
    beq.s 12f
    tst.w %d0
    bmi.w 30f
    bra.s 13f
12: cmpi.w #NPC_END_WORD, %d0
    beq.w 30f
13: move.w (%a0)+, %d1
    move.w (%a0)+, %d2
    mulu.w #SPRITE_IMAGE_BYTES, %d2
14: lea (%a3,%d2.l), %a1                    | the image
    sub.w SC_OX(%a5), %d0
    move.w %d0, %d2
    andi.w #7, %d2
    bne.w ste_make_odd                      | not a whole byte column from the first: not a pose for the blitter
    sub.w SC_OY(%a5), %d1
    mulu.w %d5, %d1
    lea SC_DATA(%a5,%d1.l), %a4
    lsr.w #3, %d0
    move.w %d0, %d2
    lsr.w #1, %d2
    mulu.w #10, %d2
    andi.w #1, %d0
    add.w %d0, %d2
    adda.w %d2, %a4                         | the mask byte of the tile's first line; its plane bytes are 2, 4, 6 and 8 further
    moveq #7, %d7
    cmpi.w #8, %d3
    beq.s 20f
    lea 8(%a1), %a2                         | en_blit's form: 8 mask bytes, then a long of the four plane bytes a line
15: move.b (%a1)+, %d2
    beq.s 17f
    move.l (%a2), %d0
    tst.b (%a4)
    beq.s 16f
    bsr.w ste_merge                         | (pixels of another tile are there)
16: or.b %d2, (%a4)
    movep.l %d0, 2(%a4)
    or.l %d0, %d4
17: addq.l #4, %a2
    adda.w %d5, %a4
    dbra %d7, 15b
    bra.w 10b
20: move.b (%a1)+, %d2                      | blit_tile's form: a mask byte and four plane bytes a line
    bne.s 21f
    addq.l #4, %a1
    bra.s 23f
21: move.b (%a1)+, %d0
    lsl.w #8, %d0
    move.b (%a1)+, %d0
    swap %d0
    move.b (%a1)+, %d0
    lsl.w #8, %d0
    move.b (%a1)+, %d0
    tst.b (%a4)
    beq.s 22f
    bsr.w ste_merge
22: or.b %d2, (%a4)
    movep.l %d0, 2(%a4)
    or.l %d0, %d4
23: adda.w %d5, %a4
    dbra %d7, 20b
    bra.w 10b
30: moveq #0, %d0                           | the planes that have pixels set
    moveq #3, %d1
31: rol.l #8, %d4
    tst.b %d4
    beq.s 32f
    bset %d1, %d0
32: dbra %d1, 31b
    moveq #0, %d1                           | (plane 0 is the long's first byte: bit 3 so far; the bits turned round)
    moveq #3, %d2
33: lsr.w #1, %d0
    addx.w %d1, %d1
    dbra %d2, 33b
    move.w %d1, SC_PLANES(%a5)
    bra.s ste_make_end
ste_make_odd:
    lea SC_DATA(%a5), %a0                   | the room is given back
    lea ste_free(%pc), %a1
    move.l %a0, (%a1)
    clr.w SC_W16(%a5)
    bra.s ste_make_end
ste_make_no:                                | a5 = the free place: an entry that is only its head
    lea SC_DATA(%a5), %a0
    movea.l ste_pool(%pc), %a1
    adda.l #STE_ROOM, %a1
    cmpa.l %a1, %a0
    bls.s 1f
    move.l %a2, -(%sp)
    bsr.w ste_flush
    movea.l (%sp)+, %a2
    movea.l ste_free(%pc), %a5
    lea SC_DATA(%a5), %a0
1:  lea ste_free(%pc), %a1
    move.l %a0, (%a1)
    move.l (%sp), SC_KEY(%a5)
    clr.w SC_W16(%a5)
ste_make_end:
    movea.l 16(%sp), %a2                    | the slot knows the entry (a picture that is not kept has none: the room is free again)
    move.l %a2, %d0
    bne.s 1f
    lea ste_free(%pc), %a1
    move.l %a5, (%a1)
    bra.s 2f
1:  move.l %a5, (%a2)
2:  movem.l (%sp)+, %d2-%d3/%a0-%a2/%a4
    rts

| A tile's line over pixels that are in the picture already: d2 = its mask byte, d0 = its plane bytes, a4 = the picture's mask byte. Out: d0 = the
| plane bytes there with the tile's over them. Clobbers d1.
ste_merge:
    move.l %d2, -(%sp)
    move.b %d2, %d1
    lsl.w #8, %d1
    move.b %d2, %d1
    move.w %d1, %d2
    swap %d1
    move.w %d2, %d1                         | the mask in each of the four plane bytes
    not.l %d1
    movep.l 2(%a4), %d2
    and.l %d1, %d2
    or.l %d2, %d0
    move.l (%sp)+, %d2
    rts
