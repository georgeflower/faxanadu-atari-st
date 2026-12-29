| The builds for the bigger machines (AGENTS.md 5l): MEM1M (make MACHINE=st1m, and MACHINE=ste) and STE (make MACHINE=ste). Assembled only in those
| builds, so the 512 KB disk is what it was. In .text.late, behind blit.s and water.s (the code in .text has no reach to spare); .data is reached
| through a6 = the image's start (WATER_BASE, water.s).
|
| mach_check      at the very start: the machine and the memory the build needs, else a message and the program ends
| store_load      the start-up reads every data file of the data folder but TOWN.DAT into memory (the store), with LOADING on the screen
| store_package   load_package's package from the store (no disk access): unpacked into the package's room and attached
| store_splash    splash_load's file (TITLE, INTRO, OUTRO) from the store
|
| The store: one record a file, its name (14 bytes, as the DTA has it), its length (a long) and the packed file (made even), and a 0 at the end.
| STORE_BYTES (the Makefile: the build's .DAT files but TOWN.DAT) is its room. A file that is not in it (it did not fit, or could not be read) is
| read from the disk as in the 512 KB build.

    .ifndef STORE_BYTES
    .equ STORE_BYTES, 2
    .endif
    .ifndef STE_POOL_BYTES                  | (the STE build: the last bytes of the store's room are the sprite cache of src/steblit.s; the Makefile adds them to STORE_BYTES)
    .equ STE_POOL_BYTES, 0
    .endif

    .section .text.late,"ax"
    .even
store_base:
    .long 0                                 | the store's first record (0 before store_load)
mach_top:
    .long 0                                 | (mach_check) the end of the memory the program may use: p_hitpa, or TOS's screen if that lies below it

| a3 = the basepage. The STE build first: the _MCH cookie says an STE or a later machine and Blitmode says a blitter is there; the build of the ST with a
| blitter (BLITTER) asks the chip itself (mach_blit_probe). Then the memory: the
| image, the basepage, the screens and buffers, the package's room, the people's pictures and the store must fit what TOS gave the program.
mach_check:
    movem.l %d0-%d2/%a0-%a2, -(%sp)
    .ifdef STE                              | (a2, the message, is set after each call: TOS's traps may change d0-d2 and a0-a2)
    pea mach_cookie(%pc)
    move.w #38, -(%sp)
    trap #14                                | Supexec: d0 = the _MCH cookie, -1 with no cookie jar (TOS before 1.06: not an STE)
    addq.l #6, %sp
    lea mach_no_ste(%pc), %a2
    tst.l %d0
    bmi.s mach_fail
    cmpi.l #0x00010000, %d0                 | 0 ST, $10000 STE, $10010 Mega STE, $20000 TT, $30000 Falcon
    bcs.s mach_fail
    move.w #-1, -(%sp)
    move.w #64, -(%sp)
    trap #14                                | Blitmode(-1): bit 1 set when a blitter is there
    addq.l #4, %sp
    lea mach_no_ste(%pc), %a2
    btst #1, %d0
    beq.s mach_fail
    .endif
    .ifdef BLITTER                          | the ST with a blitter: the chip itself is asked (a TOS before 1.02 has no Blitmode, and a blitter fitted by hand
    pea mach_blit_probe(%pc)                | may not be one TOS looked for): a read of its halftone RAM is a bus error without one
    move.w #38, -(%sp)
    trap #14                                | Supexec: d0 = 0 with a blitter, -1 without
    addq.l #6, %sp
    lea mach_no_blitter(%pc), %a2
    tst.l %d0
    bmi.s mach_fail
    .endif
    move.w #2, -(%sp)
    trap #14                                | Physbase: TOS's screen, where TOWN.DAT will lie (town_buf)
    addq.l #2, %sp
    move.l 4(%a3), %d1                      | p_hitpa: the end of the memory the program was given
    cmp.l %a3, %d0
    bls.s 1f                                | (the screen below the program: not in its memory)
    cmp.l %d1, %d0
    bcc.s 1f                                | (the screen at or above the end: the usual case)
    move.l %d0, %d1                         | the memory given reaches into TOS's screen: use it only up to the screen (the hero's slots, heroshift.s,
1:  lea mach_top(%pc), %a0                  | take what is left and ran into TOWN.DAT there: its people and building colours went)
    move.l %d1, (%a0)
    lea mach_no_memory(%pc), %a2
    move.l #image_size+0x100+BUFFER_BYTES+PACKAGE_SPAN+NPC_RAM_BYTES+STORE_BYTES, %d0
    sub.l %a3, %d1
    cmp.l %d0, %d1
    bcs.s mach_fail
    movem.l (%sp)+, %d0-%d2/%a0-%a2
    rts
mach_fail:                                  | a2 = the message
    move.l %a2, -(%sp)
    move.w #9, -(%sp)
    trap #1                                 | Cconws
    addq.l #6, %sp
    move.w #8, -(%sp)
    trap #1                                 | Cnecin
    addq.l #2, %sp
    clr.w -(%sp)
    trap #1                                 | Pterm0

    .ifdef BLITTER
mach_blit_probe:                            | (supervisor mode, Supexec) d0 = 0 when the blitter's registers answer, -1 on a bus error
    move.w %sr, -(%sp)
    ori.w #0x0700, %sr                      | (nothing else may run while the bus error vector is ours)
    move.l 0x8, %a1                         | the bus error vector
    movea.l %sp, %a2
    lea 1f(%pc), %a0
    move.l %a0, 0x8
    moveq #-1, %d0
    tst.w 0xFFFF8A00                        | the first word of the halftone RAM
    moveq #0, %d0
1:  movea.l %a2, %sp                        | (a bus error left its 14 bytes on the stack)
    move.l %a1, 0x8
    move.w (%sp)+, %sr
    rts
    .endif

    .ifdef STE
mach_cookie:                                | (supervisor mode, Supexec) d0 = the value of the cookie _MCH, -1 when there is none
    moveq #-1, %d0
    move.l 0x5A0, %d1                       | _p_cookies
    beq.s 9f
    movea.l %d1, %a0
1:  move.l (%a0)+, %d1
    beq.s 9f
    cmpi.l #0x5F4D4348, %d1                 | "_MCH"
    beq.s 2f
    addq.l #4, %a0
    bra.s 1b
2:  move.l (%a0), %d0
9:  rts
    .endif

| (the start-up, before the first package: the palette is saved, TOS's VBL is in use) Every file *.DAT of the data folder but TOWN.DAT goes into the
| store, behind the people's pictures, while the word LOADING is on the program's own screen (it stays for the first package and TOWN.DAT). The DTA
| is in the package's room, which is free until the first package. Keeps every register.
store_load:
    movem.l %d0-%d7/%a0-%a6, -(%sp)
    bsr.w loading_show
    WATER_BASE
    movea.l npc_buf(%a6), %a4
    adda.l #NPC_RAM_BYTES, %a4              | a4 = where the next record goes
    lea store_base(%pc), %a0
    move.l %a4, (%a0)
    movea.l %a4, %a5
    adda.l #STORE_BYTES-STE_POOL_BYTES-2, %a5 | a5 = the end of the room for records (the 0 at the end comes behind it)
    clr.b (%a4)
    move.w #0x2F, -(%sp)
    trap #1                                 | Fgetdta: given back at the end
    addq.l #2, %sp
    move.l %d0, %d7
    movea.l pkg_buf(%a6), %a3               | a3 = the DTA
    move.l %a3, -(%sp)
    move.w #0x1A, -(%sp)
    trap #1                                 | Fsetdta
    addq.l #6, %sp
    clr.w -(%sp)                            | ordinary files
    pea store_pattern(%pc)
    move.w #0x4E, -(%sp)
    trap #1                                 | Fsfirst("*.DAT")
    addq.l #8, %sp
1:  tst.l %d0
    bne.w 8f                                | no more files
    lea 30(%a3), %a0                        | the name
    lea store_town(%pc), %a1
    bsr.w store_same
    beq.s 5f                                | TOWN.DAT: town_load reads it once, into TOS's screen memory, as in every build
    move.l 26(%a3), %d6                     | the length
    move.l %d6, %d0
    addq.l #1, %d0
    bclr #0, %d0
    addi.l #18, %d0
    move.l %a5, %d1
    sub.l %a4, %d1
    cmp.l %d0, %d1
    bcs.s 5f                                | no room left for it: it stays on the disk
    movea.l %a4, %a1
    moveq #13, %d1
2:  move.b (%a0)+, (%a1)+
    dbra %d1, 2b
    move.l %d6, (%a1)
    clr.w -(%sp)                            | Fopen(name, read)
    pea 30(%a3)
    move.w #0x3D, -(%sp)
    trap #1
    addq.l #8, %sp
    tst.l %d0
    bmi.s 5f
    move.w %d0, %d5                         | the handle (the traps keep d3-d7 and a3-a6)
    pea 18(%a4)                             | Fread(handle, length, the record's data)
    move.l %d6, -(%sp)
    move.w %d5, -(%sp)
    move.w #0x3F, -(%sp)
    trap #1
    lea 12(%sp), %sp
    move.l %d0, %d4
    move.w %d5, -(%sp)                      | Fclose
    move.w #0x3E, -(%sp)
    trap #1
    addq.l #4, %sp
    cmp.l %d4, %d6
    bne.s 5f                                | not read whole: not kept
    move.l %d6, %d0
    addq.l #1, %d0
    bclr #0, %d0
    lea 18(%a4,%d0.l), %a4                  | the record is kept
5:  clr.b (%a4)                             | the end
    move.w #0x4F, -(%sp)
    trap #1                                 | Fsnext
    addq.l #2, %sp
    bra.w 1b
8:  move.l %d7, -(%sp)
    move.w #0x1A, -(%sp)
    trap #1                                 | Fsetdta: TOS's DTA back
    addq.l #6, %sp
    movem.l (%sp)+, %d0-%d7/%a0-%a6
    rts

| a0 = a name. Out: Z clear and a0 = the packed file in the store, d0.l = its length; Z set (a0 kept) when it is not there.
store_find:
    movem.l %d1/%a1, -(%sp)
    move.l store_base(%pc), %d0
    beq.s 8f
    movea.l %d0, %a1
1:  tst.b (%a1)
    beq.s 8f
    bsr.s store_same
    beq.s 3f
    move.l 14(%a1), %d0
    addq.l #1, %d0
    bclr #0, %d0
    lea 18(%a1,%d0.l), %a1
    bra.s 1b
3:  move.l 14(%a1), %d0
    lea 18(%a1), %a0
    moveq #1, %d1                           | Z clear
    bra.s 9f
8:  moveq #0, %d0                           | Z set
9:  movem.l (%sp)+, %d1/%a1
    rts

| The names a0 and a1 (ended by a 0): Z set when they are the same, letters of either case alike. Keeps every register.
store_same:
    movem.l %d0-%d1/%a0-%a1, -(%sp)
1:  move.b (%a0)+, %d0
    cmpi.b #'a', %d0
    bcs.s 2f
    cmpi.b #'z', %d0
    bhi.s 2f
    subi.b #32, %d0
2:  move.b (%a1)+, %d1
    cmpi.b #'a', %d1
    bcs.s 3f
    cmpi.b #'z', %d1
    bhi.s 3f
    subi.b #32, %d1
3:  cmp.b %d0, %d1
    bne.s 9f
    tst.b %d0
    bne.s 1b
9:  movem.l (%sp)+, %d0-%d1/%a0-%a1
    rts

| The screen on show as a load from the disk leaves it (loading_show and loading_hide: cleared, colour 15 white, the others black), without the
| word, which would only flash: the store takes a few frames, not the seconds of a floppy. Before the frame loop (the first package) nothing changes:
| the start-up's LOADING stays. Keeps every register.
store_blank:
    movem.l %d0-%d1/%a0/%a3/%a6, -(%sp)
    WATER_BASE
    tst.l old_vbl(%a6)
    beq.s 9f
    bsr.w loading_screen
    bsr.w loading_clear
    movea.l #PALETTE, %a0
    moveq #14, %d0
1:  clr.w (%a0)+
    dbra %d0, 1b
    move.w #WHITE, (%a0)
9:  movem.l (%sp)+, %d0-%d1/%a0/%a3/%a6
    rts

| load_package's name a0 (pkg_name, cur_area and cur_pal set): Z clear when the package was in the store and is now the package in use (unpacked
| into pkg_buf and attached, pkg_result 0), Z set when it is not in the store (load_package reads it from the disk). The song goes on meanwhile:
| no disk, so the YM is not silenced and our VBL keeps running. Keeps every register.
store_package:
    movem.l %d0/%a0-%a1/%a6, -(%sp)
    bsr.w store_find
    beq.s 9f
    bsr.s store_blank
    WATER_BASE
    movea.l pkg_buf(%a6), %a1
    bsr.w unpack
    movea.l pkg_buf(%a6), %a0
    bsr.w pkg_attach
    WATER_BASE                              | (pkg_attach's behind_expand does not keep a6: without this a zero long went into the package, a crash in rooms whose package makes masks)
    clr.l pkg_result(%a6)
    moveq #1, %d0                           | Z clear
9:  movem.l (%sp)+, %d0/%a0-%a1/%a6
    rts

    .ifdef SPLASH
| splash_load's name a3: Z clear and d3 = 0 when the file was in the store and is now unpacked at next_ptr (sp_base its end), Z set when it is not
| there (splash_load reads it from the disk). The screen on show is left as a load leaves it (store_blank; splash_load's loading_hide follows).
| Keeps every register but d0 and d3.
store_splash:
    movem.l %a0-%a1/%a6, -(%sp)
    movea.l %a3, %a0
    bsr.w store_find
    beq.s 9f
    bsr.s store_blank
    WATER_BASE
    movea.l next_ptr(%a6), %a1
    bsr.w unpack
    move.l %a1, sp_base(%a6)                | (as splash_load: the file's first byte)
    moveq #0, %d3
    moveq #1, %d0
9:  movem.l (%sp)+, %a0-%a1/%a6
    rts
    .endif

store_pattern:
    .asciz "*.DAT"
store_town:
    .asciz "TOWN.DAT"
mach_no_memory:
    .ifdef STE
    .asciz "\r\nNot enough memory: this version\r\nof the game needs an Atari STE\r\nwith 1 MB.\r\nPress a key.\r\n"
    .else
    .ifdef BLITTER
    .asciz "\r\nNot enough memory: this version\r\nof the game needs an Atari ST\r\nwith a blitter and 1 MB.\r\nPress a key.\r\n"
    .else
    .asciz "\r\nNot enough memory: this version\r\nof the game needs an Atari ST\r\nwith 1 MB.\r\nPress a key.\r\n"
    .endif
    .endif
    .ifdef BLITTER
mach_no_blitter:
    .asciz "\r\nThis version of the game needs an\r\nAtari ST with a blitter.\r\nPress a key.\r\n"
    .endif
    .ifdef STE
mach_no_ste:
    .asciz "\r\nThis version of the game needs an\r\nAtari STE (or a later machine)\r\nwith its blitter.\r\nPress a key.\r\n"
    .endif
    .even
    .text
