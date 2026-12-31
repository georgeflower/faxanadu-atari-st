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
- A disk image that boots by itself: `AUTO\FAXANADU.PRG`, `README.TXT` and a `DATA` folder, and the same files as a .zip for a hard disk (`make zip`).
- Disks for a 520 STFM (PAL, or NTSC at 60 Hz), an ST with 1 MB, an ST with 1 MB and a blitter, and an STE with 1 MB (its colours, blitter, smooth scroll and Jaguar pads).
- About 600 automated tests, run in Hatari and against the NES game in an emulator, including side-by-side runs where bots play both versions.

Still being worked on:

- Speed: the busiest boss rooms (King Grieve, Shadow Eura) keep the NES's speed now, but the picture there can drop to about 30 frames a second.
- Small differences from the NES that turn up in play, and checks on real machines (the 1 MB, blitter and STE disks have been run in emulators and by one tester).

What changed on each disk is in `CHANGELOG.md`. The plan is in `PLAN.md`, and `AGENTS.md` has everything else.

## Playing

The keys are in `disk/README.TXT` and in the game: Tab opens the player menu, whose last entry, HELP, lists them. In every box and menu fire or Space choose, Alternate or Esc go back; a yes-or-no question says which key is which. Tab closes the menu again.

Using items: select it with Tab > Items, then Down+Fire (or Down+Alt) on the ground. The Mattock breaks one wall in Trunk: stand facing it (the left margin then says DOWN + FIRE).

## Build

You need Python 3, `make` and the GNU m68k binutils (`as`, `ld`, `objcopy`, `nm`). The Makefile finds them by itself under either name they come with, and the tools and tests use the same ones:

- **Debian, Ubuntu, and Windows with WSL**: `sudo apt install make python3 binutils-m68k-linux-gnu` (`m68k-linux-gnu-*`). On Windows, install WSL with Ubuntu once (`wsl --install -d Ubuntu` in PowerShell), then work in its shell; clone the repository inside WSL, not under `/mnt/c`.
- **Arch Linux**: `m68k-elf-binutils` from the AUR (`m68k-elf-*`).
- **Any other m68k GNU binutils** (built by hand, macOS, another distribution): give the prefix, for example `make TOOLCHAIN_PREFIX=m68k-elf-` or `make TOOLCHAIN_PREFIX=/opt/cross/bin/m68k-elf-`. The `m68k-atari-mint` binutils 2.30 are too old (they refuse the source's `.section` lines).

Python is `python3`, or `python` where only that exists; `make PYTHON=...` picks another. The build runs in a Unix shell (Linux, WSL, macOS): the Makefile uses `mkdir -p`, `cmp` and `git`, which PowerShell and `cmd.exe` do not have.

    cd atari_st
    make            # build/Fax###.st, the game's 720 KB disk image for a Gotek (the same as make disk)
    make MACHINE=st1m  # build/Fax### 1mb.st, the same for an ST with 1 MB; MACHINE=ste for an STE (below)
    make zip        # build/Fax###.zip, the game for a hard disk: FAXANADU.PRG beside DATA, no AUTO folder
    make all        # build/FAXANADU.PRG, the start-up check
    make check      # unit tests

`make zip` builds the disk first and writes its files into the .zip with the program at its root: `FAXANADU.PRG`, `README.TXT` and `DATA`, and no `AUTO` folder at all (a zip is unzipped and run by hand, not booted). Unzip it into a folder of its own and run `FAXANADU.PRG` there — the game needs the `DATA` of its own folder or the `\DATA` of the drive, and writes `SAVE.SAV` into the `DATA` beside it. To get the game onto a floppy, use the image `make disk` wrote, or put `FAXANADU.PRG` into an `AUTO` folder yourself. The .zip's name follows the disk's (`Fax### NTSC.zip`, `Fax### 1mb.zip`, ...).

The game will read the Europe ROM from `ext/Faxanadu_Europe.nes` (not in the repository). On a 60 Hz display (an NTSC ST, or a PAL ST set to 60 Hz) the game's disk holds every sixth frame back, so the game and the music keep the PAL speed (`make HOLD=` leaves that out).

### NTSC / 60 Hz option

    make NTSC=1     # build/Fax### NTSC.st, from the USA ROM, played at the speed of the NTSC NES

`NTSC=1` is for the USA ROM, `ext/Faxanadu_USA.nes` (*Faxanadu (USA)*, PRG1 tested; PRG0, which `make -C nes` builds from the disassembly, works too; `ROM_FILE=...` takes another path):

- the game switches the ST to 60 Hz when it starts, a PAL ST too, and puts it back when it ends (the screen must take 60 Hz: most colour monitors and TVs an ST is used with do)
- the game and the music make one step per frame, as on an NTSC NES
- the music is recorded from the USA ROM's own sound engine and its pitches are converted with the NTSC CPU clock (`MUSIC_CLOCK=ntsc`). With the wrong clock every note is about a semitone off.

Give `NTSC=1` to every `make` you run: without it `make` builds the PAL version again (the Makefile warns). The build stops if the ROM is not the one it is for. At 60 Hz a frame has about 133,600 cycles instead of 160,000, so in the busiest rooms (some boss rooms, the Mist screens with big enemies) a frame is not enough more often than at 50 Hz: the game then catches up (it moves on without drawing a picture now and then), so it keeps its speed and the picture comes at 30 to 55 frames a second there. To run it in Hatari you also need a TOS image, for example EmuTOS 512k:

    python3 tools/hatari_shot.py --tos etos512us.img

That writes `build/screen.png` from the running program.

### 1 MB ST and STE

    make MACHINE=st1m   # build/Fax### 1mb.st, for an ST with 1 MB (or more)
    make MACHINE=ste    # build/Fax### STE.st, for an STE with 1 MB and the blitter
    make MACHINE=stblit # build/Fax### 1mb blitter.st, for an ST with 1 MB and a blitter fitted (a Mega ST, or an STFM made so)
    make MACHINE=ste SCROLL_PX=2   # the STE's scroll between screens at 2 pixels a frame (4 is the default, the NES's speed; 1 is the slowest)

Both read every data file into memory at start-up (one longer LOADING), so doors, areas and the ending never touch the floppy and the music goes on through a door; saving still writes `DATA\SAVE.SAV`. Each checks at start-up that it has the machine it needs and says so if not (the STE disk also wants an STE or later with a blitter). The STE disk also has the STE's colours (each NES colour the nearest of the STE's 4096) and takes Jaguar pads in the enhanced joystick ports; its sprites and copies are drawn by the blitter, and the picture scrolls between screens 4 pixels in every frame, as the NES does (`AGENTS.md` 5l; tested in Hatari only: the author has no STE). `NTSC=1` works with both (`Fax### 1mb NTSC.st`, `Fax### STE NTSC.st`). The ST-with-a-blitter disk draws with the blitter and scrolls as the STE disk does, but in the ST's colours and without the Jaguar pads; it checks the chip itself at start-up and says so if there is none (`NTSC=1`: `Fax### 1mb blitter NTSC.st`; Hatari: `--machine st --memsize 1024 --blitter true`, `tools/hatari_shot.py --machine stblit`). Plain `make` is the 520 STFM's disk as before. In Hatari: `--machine st --memsize 1024` and `--machine ste --memsize 1024` (`tools/hatari_shot.py --machine st1m` or `ste`). The 1 MB ST disk also keeps the hero's pictures shifted in advance in the memory that is left, so drawing him takes about a third less time (not in the fog of Mist).

The disassembly in `nes/` is chipx86's, and builds with `make -C nes` from the top of the repository (needs `cc65`).
