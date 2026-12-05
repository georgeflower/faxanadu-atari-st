| The HUD, drawn from a state block (rows 2 and 3 of the game's 32x4 tile HUD) into the side margins of the screen: the playfield has all 200
| lines (x 32 to 287), so each tile of the NES's HUD has its own place in the margins (hud_places, made by tools/build_assets.py from
| st_convert.HUD_PLACES): on the left the magic and power bars upright (their tiles are turned a quarter left in the package) under "M" and "P"
| and "T:00" under them, on the right the item box, "E:" and "G:", each with its value in four tiles under it (hud_short).
|
| hud_state is what the game keeps: power (HP) and magic (MP) 0-80, experience 0-65535, gold 0-16777215, seconds 0-99. hud_update
| builds the 128 tile ids of the HUD from it, the way the game's own routines do (tools/faxanadu_gfx.py is the reference), and draws
| the tiles that are not already shown: the bars' partial tiles change their picture with the value, so they are always drawn.
|
| In: a4 = the screen. Keeps every register. Position independent: our own data only through (label,pc).
|
|   hud_tiles:    65 tile images of 32 bytes (8 lines of four plane bytes), tiles $0C and $0D are filled in from hud_partial; $40 is the point of hud_short
|   hud_partial:  2 bars x 8 values x 32 bytes: the partial tile of the power bar, then of the magic bar
|   hud_layout:   the 128 tile ids the game draws at the start (the static symbols; the bars and numbers are overwritten)
|   hud_places:   for tiles 64 to 127 two words: the byte offset of the tile's first line in a screen, and in the clean copy of the right margin's first
|                 group (margin_ptr, 8 bytes a line: sprites that reach over the playfield's right edge draw into it and clear_box puts it back); $FFFF none

    .equ HUD_STRIDE, 160
    .equ HUD_FIRST, 64                      | the first tile drawn: row 2
    .equ HUD_END, 128                       | the tiles drawn are 64 to 127: rows 2 and 3

    .text
hud_update:
    movem.l %d0-%d7/%a0-%a6, -(%sp)
    bsr.s hud_build
    lea hud_shown(%pc), %a2
    bsr.w hud_draw
    movem.l (%sp)+, %d0-%d7/%a0-%a6
    rts

| hud_update for the three pictures of the frame loop: both screens and the clean background (a4 is kept).
hud_update_all:
    movem.l %d0-%d7/%a0-%a6, -(%sp)
    bsr.s hud_build
    movea.l buf_a(%pc), %a4
    lea hud_shown(%pc), %a2
    bsr.w hud_draw
    movea.l buf_b(%pc), %a4
    lea hud_shown_b(%pc), %a2
    bsr.w hud_draw
    movem.l (%sp)+, %d0-%d7/%a0-%a6
    rts

| After the first picture is copied to the other screen and the background: what they show is what the first one shows.
hud_copy_shown:
    movem.l %d0/%a0-%a1, -(%sp)
    lea hud_shown(%pc), %a0
    lea hud_shown_b(%pc), %a1
    moveq #31, %d0
1:  move.l (%a0)+, (%a1)+
    dbra %d0, 1b
    movem.l (%sp)+, %d0/%a0-%a1
    rts

| Makes the tile ids (hud_buffer) and the partial tiles' pictures from hud_state. Clobbers d0-d5, a0-a3, a5, a6.
hud_build:
    lea hud_state(%pc), %a5
    movea.l pkg_ptr+PKG_HUD_TILES(%pc), %a3
    movea.l pkg_ptr+PKG_HUD_PARTIAL(%pc), %a0

    | The partial tiles' pictures for the two values.
    moveq #0, %d0
    move.b (%a5), %d0                       | power
    bsr.w hud_bar_value
    andi.w #7, %d0
    lsl.w #5, %d0
    lea (%a0,%d0.w), %a1
    lea 0x0C*32(%a3), %a2
    moveq #7, %d1
1:  move.l (%a1)+, (%a2)+
    dbra %d1, 1b
    moveq #0, %d0
    move.b 1(%a5), %d0                      | magic
    bsr.w hud_bar_value
    andi.w #7, %d0
    lsl.w #5, %d0
    lea (%a0,%d0.w), %a1
    lea 256(%a1), %a1
    lea 0x0D*32(%a3), %a2
    moveq #7, %d1
2:  move.l (%a1)+, (%a2)+
    dbra %d1, 2b

    | The tile ids: the layout of a new game, then the bars and the numbers over it.
    lea hud_layout(%pc), %a0
    lea hud_buffer(%pc), %a6
    movea.l %a6, %a1
    moveq #31, %d1
3:  move.l (%a0)+, (%a1)+
    dbra %d1, 3b

    moveq #0, %d0
    move.b (%a5), %d0                       | power: row 3, column 3
    lea 96+3(%a6), %a1
    moveq #0x08, %d2
    moveq #0x0C, %d3
    bsr.w hud_bar
    moveq #0, %d0
    move.b 1(%a5), %d0                      | magic: row 2, column 3
    lea 64+3(%a6), %a1
    moveq #0x09, %d2
    moveq #0x0D, %d3
    bsr.w hud_bar

    moveq #0, %d0
    move.w 2(%a5), %d0                      | experience: row 2, columns 17-20, four tiles (hud_short; column 16 stays blank)
    lea 64+17(%a6), %a1
    bsr.w hud_short
    move.l 4(%a5), %d0                      | gold: row 3, columns 19-22 (16-18 stay blank)
    lea 96+19(%a6), %a1
    bsr.w hud_short
    moveq #0, %d0
    move.b 8(%a5), %d0                      | seconds: row 2, columns 24-25
    lea 64+24(%a6), %a1
    moveq #2, %d4
    bsr.w hud_digits
    bsr.w hud_item_picture                  | the item in hand into the item box's tiles $3C-$3F (src/menu.s)

    rts

| Draws the tiles of hud_buffer that are not shown yet at their places in the margins, and those of the right margin's first group into its clean copy
| too. a4 = the screen, a2 = what is shown on it (128 bytes). Clobbers d0-d4, a0-a3, a5, a6.
hud_draw:
    lea hud_buffer(%pc), %a6
    movea.l pkg_ptr+PKG_HUD_TILES(%pc), %a3
    lea hud_places-4*HUD_FIRST(%pc), %a5
    moveq #HUD_FIRST, %d1
4:  moveq #0, %d0
    move.b (%a6,%d1.w), %d0
    cmpi.b #0x0C, %d0
    beq.s 5f
    cmpi.b #0x0D, %d0
    beq.s 5f
    cmpi.b #0x3C, %d0                       | the item box's picture: always drawn (it changes with the item in hand)
    bcs.s 8f
    cmpi.b #0x3F, %d0
    bls.s 5f
8:  cmp.b (%a2,%d1.w), %d0
    beq.s 6f
5:  move.b %d0, (%a2,%d1.w)
    move.w %d1, %d2
    lsl.w #2, %d2
    move.w (%a5,%d2.w), %d4                 | its place in the screen
    bmi.s 6f                                | (none: a blank of the NES's HUD)
    lsl.w #5, %d0
    lea (%a3,%d0.w), %a1                    | the tile's 32 bytes
    lea (%a4,%d4.w), %a0
    moveq #7, %d3
7:  move.b (%a1)+, (%a0)                    | plane 0
    move.b (%a1)+, 2(%a0)
    move.b (%a1)+, 4(%a0)
    move.b (%a1)+, 6(%a0)
    lea HUD_STRIDE(%a0), %a0
    dbra %d3, 7b
    move.w 2(%a5,%d2.w), %d4                | and in the right margin's clean copy
    bmi.s 6f
    lea -32(%a1), %a1
    movea.l margin_ptr(%pc), %a0
    adda.w %d4, %a0
    moveq #7, %d3
3:  move.b (%a1)+, (%a0)
    move.b (%a1)+, 2(%a0)
    move.b (%a1)+, 4(%a0)
    move.b (%a1)+, 6(%a0)
    addq.l #8, %a0
    dbra %d3, 3b
6:  addq.w #1, %d1
    cmpi.w #HUD_END, %d1
    blt.w 4b
    bra.w hud_timers                        | and the timers under "T:" (.text.early)

| d0 = a bar's value; returns it cut to 80.
hud_bar_value:
    cmpi.w #80, %d0
    bls.s 1f
    moveq #80, %d0
1:  rts

| The 11 tiles of a bar: d0 = value, a1 = where, d2 = full tile, d3 = partial tile (ten tiles, one of them partial unless the bar is
| full, then the end tile $0B).
hud_bar:
    bsr.s hud_bar_value
    lsr.w #3, %d0                           | full tiles
    moveq #0, %d4
1:  cmp.w %d0, %d4
    bcs.s 2f
    beq.s 3f
    move.b #0x07, (%a1)+                    | empty
    bra.s 4f
2:  move.b %d2, (%a1)+
    bra.s 4f
3:  move.b %d3, (%a1)+
4:  addq.w #1, %d4
    cmpi.w #10, %d4
    blt.s 1b
    move.b #0x0B, (%a1)
    rts

| d0 = a number (0 to 16,777,215), d4 = how many digits, a1 = the first digit's place: the digits as tiles $30-$39, low digit last.
hud_digits:
    adda.w %d4, %a1
    subq.w #1, %d4
1:  move.l %d0, %d1                         | d0 / 10: the high word first, so the quotient may be wider than 16 bits
    clr.w %d1
    swap %d1
    divu.w #10, %d1
    move.w %d1, %d5                         | quotient, high word
    clr.w %d1
    swap %d1                                | the remainder
    swap %d1
    move.w %d0, %d1
    divu.w #10, %d1                         | (remainder << 16 | low word) / 10
    swap %d5
    move.w %d1, %d5                         | quotient, low word
    swap %d1                                | the digit
    addi.b #0x30, %d1
    move.b %d1, -(%a1)
    move.l %d5, %d0
    dbra %d4, 1b
    rts

    .section .text.early,"ax"               | (.text has no room for it)
| Experience or gold in four tiles, right-aligned and rounded down (st_convert.short_number): 0-999 as it is, then "1.0K"-"9.9K", "10K"-"999K", "1.0M"-"9.9M",
| "10M" and up. In: d0.l = the value (below 65,536,000), a1 = the place of the first tile. A blank is tile 0, "." $40, "K" $1A, "M" $1C. Clobbers d0-d3, a1.
hud_short:
    divu.w #1000, %d0                       | the thousands (low word) and the rest
    moveq #0x1A, %d3                        | K
    move.l %d0, %d1
    swap %d1                                | the rest, 0-999
    tst.w %d0
    bne.s 1f
    clr.b (%a1)+                            | below 1,000: a blank and the number in three
    move.w %d1, %d0
    bra.s hud_three
1:  cmpi.w #1000, %d0
    bcs.s 2f
    andi.l #0xFFFF, %d0
    divu.w #1000, %d0                       | millions and the thousands left
    move.l %d0, %d1
    swap %d1
    moveq #0x1C, %d3                        | M
2:  cmpi.w #10, %d0
    bcc.s 3f
    addi.b #0x30, %d0                       | one digit, the point, the next digit (the rest's hundreds), the letter
    move.b %d0, (%a1)+
    move.b #0x40, (%a1)+
    andi.l #0xFFFF, %d1
    divu.w #100, %d1
    addi.b #0x30, %d1
    move.b %d1, (%a1)+
    move.b %d3, (%a1)
    rts
3:  bsr.s hud_three                         | 10 to 999 and the letter
    move.b %d3, (%a1)
    rts
| d0.w = 0-999: three tiles at (a1)+, the leading zeros blank (the last digit always). Clobbers d0, d2.
hud_three:
    andi.l #0xFFFF, %d0
    divu.w #100, %d0
    move.w %d0, %d2                         | the hundreds
    clr.w %d0
    swap %d0
    divu.w #10, %d0                         | the tens (low word), the ones (high word)
    tst.w %d2
    beq.s 1f
    addi.b #0x30, %d2
    move.b %d2, (%a1)+
    bra.s 2f
1:  clr.b (%a1)+
    tst.w %d0
    beq.s 3f
2:  addi.b #0x30, %d0
    move.b %d0, (%a1)+
    bra.s 4f
3:  clr.b (%a1)+
4:  swap %d0
    addi.b #0x30, %d0
    move.b %d0, (%a1)+
    rts

| The timers (a deliberate difference: the NES shows only the wing boots' seconds, "T:"): while the Glove, the Ointment or the Hour Glass is in force its
| picture (2x2 tiles, the HUD's colours) and its seconds (two digits) stand under "T:" in the left margin, one line of 16 pixels each (TIMER_LINE0 + 16 * timer,
| st_convert.TIMER_PLACES); when it is not, the place is black. hud_draw ends here (a4 = the screen, a2 = what it shows; bytes 32 to 34 of that list are the
| seconds each timer shows, $FE none, $FF not known after a reset). Only a change is drawn: the digits, the picture too when it was not there, the 16 lines
| cleared when it goes (or after a reset, only when this screen has had a picture since it was last cleared). Clobbers d0-d5, a0, a1, a3, a5.
    .equ TIMER_LINE0, 131
hud_timers:
    moveq #0, %d5                           | the timer: 0 the Glove, 1 the Ointment, 2 the Hour Glass
1:  lea inv+INV_GLOVE(%pc), %a0
    move.b (%a0,%d5.w), %d0                 | (INV_OINTMENT is the next byte)
    cmpi.w #2, %d5
    bne.s 2f
    move.b hourglass+1(%pc), %d0            | (a word: -1, or 15 to 0)
2:  tst.b %d0
    bpl.s 3f
    moveq #-2, %d0                          | not in force
3:  move.b 32(%a2,%d5.w), %d1               | what the screen shows
    cmp.b %d1, %d0
    beq.w 8f
    move.b %d0, 32(%a2,%d5.w)
    lea timer_drawn(%pc), %a5               | this screen's byte of pictures drawn (bit = timer)
    lea hud_shown(%pc), %a0
    cmpa.l %a0, %a2
    beq.s 4f
    addq.l #1, %a5
4:  move.w %d5, %d2
    mulu #16*HUD_STRIDE, %d2
    lea TIMER_LINE0*HUD_STRIDE(%a4), %a3
    adda.w %d2, %a3
    cmpi.b #-2, %d0
    bne.s 5f
    cmpi.b #-1, %d1                         | gone: clear the 16 lines (after a reset only when a picture was drawn here)
    bne.s 41f
    btst %d5, (%a5)
    beq.w 8f
41: bclr %d5, (%a5)
    moveq #15, %d2
42: clr.l (%a3)+
    clr.l (%a3)+
    clr.l (%a3)+
    clr.l (%a3)+
    lea HUD_STRIDE-16(%a3), %a3
    dbra %d2, 42b
    bra.w 8f
5:  cmpi.b #100, %d1                        | a number shown: the picture is there
    bcs.s 6f
    bset %d5, (%a5)
    move.w %d5, %d2
    add.w %d2, %d2
    lea timer_pal(%pc), %a0
    move.w cur_pal(%pc), %d1
    cmp.w (%a0,%d2.w), %d1
    beq.s 51f
    move.w %d1, (%a0,%d2.w)                 | made in this palette set's colours once
    movem.l %d0/%a1, -(%sp)
    move.w %d5, %d0
    bsr.w timer_tiles_at
    pea 52f(%pc)                            | timer_picture (src/menu.s) is out of a branch's reach
    lea game_start(%pc), %a0
    adda.l #timer_picture, %a0
    jmp (%a0)
52: movem.l (%sp)+, %d0/%a1
51: bsr.w timer_tiles_at
    movem.l %d0/%a3, -(%sp)
    bsr.s timer_tile                        | top left
    lea 1-8*HUD_STRIDE(%a3), %a3
    bsr.s timer_tile                        | top right
    movem.l (%sp), %d0/%a3
    lea 8*HUD_STRIDE(%a3), %a3
    bsr.s timer_tile                        | bottom left
    lea 1-8*HUD_STRIDE(%a3), %a3
    bsr.s timer_tile                        | bottom right
    movem.l (%sp)+, %d0/%a3
6:  andi.l #0xFF, %d0                       | the two digits, x 16 to 31, four lines down
    divu #10, %d0
    movea.l pkg_ptr+PKG_HUD_TILES(%pc), %a0
    lea 4*HUD_STRIDE+8(%a3), %a3
    move.w %d0, %d1
    bsr.s timer_digit
    lea 1-8*HUD_STRIDE(%a3), %a3
    swap %d0
    move.w %d0, %d1
    bsr.s timer_digit
8:  addq.w #1, %d5
    cmpi.w #3, %d5
    bne.w 1b
    rts

| d1.w = a digit, a0 = the HUD's tiles, a3 = its place: the tile $30 + d1 there. Clobbers d1, d3, a1; a3 ends 8 lines down.
timer_digit:
    addi.w #0x30, %d1
    lsl.w #5, %d1
    lea (%a0,%d1.w), %a1
| a1 = a tile (32 bytes), a3 = its place in the screen: the tile there. Clobbers d3; a1 and a3 move on (a3 by 8 lines).
timer_tile:
    moveq #7, %d3
1:  move.b (%a1)+, (%a3)
    move.b (%a1)+, 2(%a3)
    move.b (%a1)+, 4(%a3)
    move.b (%a1)+, 6(%a3)
    lea HUD_STRIDE(%a3), %a3
    dbra %d3, 1b
    rts

| d5.w = a timer: a1 = its picture's four tiles in the buffers (behind the right margin's copy, viewer.s TIMER_TILE_BYTES).
timer_tiles_at:
    movea.l margin_ptr(%pc), %a1
    lea MARGIN_BYTES(%a1), %a1
    move.w %d5, %d3
    lsl.w #7, %d3
    adda.w %d3, %a1
    rts

timer_pal:                                  | the palette set each timer's picture was made in ($8000: not made yet)
    .word 0x8000, 0x8000, 0x8000
timer_drawn:                                | per screen (hud_shown, hud_shown_b), a bit per timer: its picture was drawn and is not cleared yet
    .byte 0, 0

    .section .data
hud_dirty:                                  | set (non-zero) when hud_state changed: the loop calls hud_update_all
    .byte 0
    .even
hud_state:                                  | power, magic, experience, gold, seconds (+ a pad byte)
    .space 10
hud_buffer:
    .space 128
hud_shown:                                  | (bytes 32 to 34: what hud_timers shows of the three timers, $FE none; the resets to $FF mean "not known")
    .space 32
    .byte 0xFE, 0xFE, 0xFE
    .space 93
hud_shown_b:
    .space 32
    .byte 0xFE, 0xFE, 0xFE
    .space 93
hud_shown_bg:
    .space 128
    .text
