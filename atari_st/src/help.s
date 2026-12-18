| HELP, the player menu's seventh entry (the author, 3 Dec 2026; not in the ROM): the disk's controls on three pages in a box over the menu, in the
| message font (16 characters a line, 14 lines); the STE build has a fourth page, the Jaguar pad (STE). Fire or Space (A) and Down turn to the next page (the last closes), Up to the one before; Alternate,
| Esc and Tab (B, src/menu.s menu_input) close the whole menu, as in the PLAYER box. The texts are the disk's keys (JOYPAD) in every build.
| Code and texts are in .herodata, behind .rodata (AGENTS.md 5i): in menu.s they pushed hero.s out of its reach to the variables, in .text.late death_step's
| message in .rodata out of its reach (the JOYPAD and NPCS test build). From there the code reaches menu.s and text.s backwards (the linker checks it).

    .ifdef STE
    .equ HELP_PAGES, 4
    .else
    .equ HELP_PAGES, 3
    .endif
    .section .herodata
    .even
| a3 = the screen on show (player_menu's).
menu_help:
    movem.l %d0-%d4/%d6/%a0, -(%sp)
    moveq #0, %d4                           | the page
1:  moveq #4, %d0                           | the box: group 4 (x 64), from line 28, 10 groups, 164 lines (the frame and 4 above, 14 lines of text, 4 and the frame below)
    moveq #28, %d1
    moveq #10, %d2
    move.w #164, %d3
    bsr.w draw_box
    lea help_pages(%pc), %a0
    move.w %d4, %d0
    add.w %d0, %d0
    adda.w (%a0,%d0.w), %a0
    moveq #80, %d0
    moveq #40, %d1
    moveq #0, %d6
    bsr.w text_string
2:  bsr.w menu_input
    btst #8, %d0                            | (Esc outside IN_ESCB) or B: the menu closes
    bne.s 9f
    btst #6, %d0
    bne.s 9f
    moveq #11, %d1
    exg %d0, %d1
    bsr.w menu_sound
    exg %d0, %d1
    btst #3, %d0                            | Up: the page before
    beq.s 3f
    subq.w #1, %d4
    bpl.s 1b
    moveq #0, %d4
    bra.s 1b
3:  addq.w #1, %d4                          | A or Down: the next page, after the last the menu closes
    cmpi.w #HELP_PAGES, %d4
    bne.s 1b
9:  movem.l (%sp)+, %d0-%d4/%d6/%a0
    rts

help_pages:                                 | offsets from help_pages
    .word help_page_0-help_pages, help_page_1-help_pages, help_page_2-help_pages
    .ifdef STE
    .word help_page_3-help_pages
    .endif
help_page_0:
    .ifdef STE
    .ascii "CONTROLS     1-4\n"
    .else
    .ascii "CONTROLS     1-3\n"
    .endif
    .ascii "STICK  WALK AND\n"
    .ascii "       CLIMB\n"
    .ascii "UP     JUMP,DOOR\n"
    .ascii "       AND TALK\n"
    .ascii "FIRE   SWORD\n"
    .ascii "ALT    SWORD\n"
    .ascii "SPACE  MAGIC\n"
    .ascii "DOWN+FIRE  USE\n"
    .ascii "       THE ITEM\n"
    .ascii "TAB    THIS MENU\n"
    .ascii "RETURN PAUSE\n"
    .ascii "ESC    SAVE,QUIT\n"
    .ascii "FIRE=ON  ALT=END\0"
help_page_1:
    .ifdef STE
    .ascii "ITEMS        2-4\n"
    .else
    .ascii "ITEMS        2-3\n"
    .endif
    .ascii "TAB, THEN ITEM,\n"
    .ascii "  PICKS THE ITEM\n"
    .ascii "  TO HOLD.\n"
    .ascii "DOWN+FIRE OR\n"
    .ascii "DOWN+ALT ON THE\n"
    .ascii "  GROUND USES IT\n"
    .ascii "  E.G. A POTION\n"
    .ascii "  OR WING BOOTS.\n"
    .ascii "THE MATTOCK\n"
    .ascii "  BREAKS A WALL\n"
    .ascii "  IN TRUNK. FACE\n"
    .ascii "  IT AND USE IT.\n"
    .ascii "FIRE=ON  ALT=END\0"
help_page_2:
    .ifdef STE
    .ascii "MENUS        3-4\n"
    .else
    .ascii "MENUS        3-3\n"
    .endif
    .ascii "STICK  MOVE THE\n"
    .ascii "       ARROW\n"
    .ascii "FIRE   CHOOSE,\n"
    .ascii "SPACE  YES, MORE\n"
    .ascii "ALT    BACK, NO\n"
    .ascii "ESC    BACK, NO\n"
    .ascii "TAB    CLOSES\n"
    .ascii "       THIS MENU\n"
    .ascii "\n"
    .ascii "\n"
    .ascii "\n"
    .ascii "\n"
    .ifdef STE
    .ascii "FIRE=ON  ALT=END\0"
help_page_3:                                | (STE) the Jaguar pad; the font has no '#'
    .ascii "STE PAD      4-4\n"
    .ascii "D-PAD  AS THE\n"
    .ascii "       STICK\n"
    .ascii "A      JUMP\n"
    .ascii "B      SWORD\n"
    .ascii "C      MAGIC\n"
    .ascii "OPTION THIS MENU\n"
    .ascii "PAUSE  PAUSE\n"
    .ascii "HASH   SAVE,QUIT\n"
    .ascii "IN MENUS A AND C\n"
    .ascii "  CHOOSE, B AND\n"
    .ascii "  HASH GO BACK.\n"
    .ascii "\n"
    .endif
    .ascii "FIRE,ALT=END\0"
    .even
    .text
