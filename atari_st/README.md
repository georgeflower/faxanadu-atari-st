# Faxanadu for the Atari ST

A native port of Faxanadu (NES) for the Atari 520 STFM, written in 68000 assembly. It reads everything from a ROM you supply yourself; no game data is in this repository. Claude helps me write the code.

## Status

A lot of progress: the game is complete and can be played from start to finish. The work now is tweaking, playing, testing and making it faster.

Done:

- All areas, towns, buildings, doors, ladders and scrolling, with the camera showing 200 of the NES's 208 lines.
- The hero's moves, sword, spells, items, rings, keys, shops, gurus, the mantra and saving to disk (`DATA\SAVE.SAV`).
- All enemy kinds and all eight bosses, checked against the NES game frame by frame in an emulator.
- The title screen, intro, ending, death and the fades.
- All the music and sound effects on the YM2149, with a click-free write order.
- The status bar in the side margins, a pause, an Esc menu, a trainer mode (T) and joystick or keyboard controls.
- A disk image that boots by itself: `AUTO\FAXANADU.PRG`, `README.TXT` and a `DATA` folder.
- About 460 automated tests, run in Hatari and against the NES game in an emulator, including side-by-side runs where bots play both versions.

Still being worked on:

- Speed: the busiest boss rooms (King Grieve, Shadow Eura) can still slow down at times.
- Small differences from the NES that turn up in play, and checks on a real 520 STFM.

The plan is in `PLAN.md`, and `AGENTS.md` has everything else.

## Build

You need `binutils-m68k-linux-gnu`, Python 3 and `make`.

    cd atari_st
    make            # build/Fax###.st, the game's 720 KB disk image for a Gotek (the same as make disk)
    make all        # build/FAXANADU.PRG, the start-up check
    make check      # unit tests

The game will read the Europe ROM from `ext/Faxanadu_Europe.nes` (not in the repository). To run it in Hatari you also need a TOS image, for example EmuTOS 512k:

    python3 tools/hatari_shot.py --tos etos512us.img

That writes `build/screen.png` from the running program.

The disassembly in the rest of the repository is chipx86's, and builds with `make` in the root (needs `cc65`).
