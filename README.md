Faxanadu for the Atari ST
=========================

A port of [Faxanadu](https://www.mobygames.com/game/7331/faxanadu/) (NES) to the
Atari ST, written in 68000 assembly with a Python asset pipeline. All game data
is read at build time from a ROM you supply; none of it is in this repository.
The repository also holds chipx86's documented disassembly of the NES game,
which the port uses as its specification.

Status
------

The whole game can be played from the title screen to the ending. What is left
is tweaking, testing and making the busiest rooms faster.

There are disks for a 520 STFM (PAL or NTSC), an ST with 1 MB, an ST with 1 MB
and a blitter, and an STE. What changed on each disk is in
[atari_st/CHANGELOG.md](atari_st/CHANGELOG.md).

Layout
------

| folder | what it holds |
| --- | --- |
| [atari_st/](atari_st) | the port: 68000 source (`src/`), Python tools (`tools/`), tests (`tests/`), the disk's README (`disk/`), detailed notes (`docs/`); start with [atari_st/README.md](atari_st/README.md) and [atari_st/AGENTS.md](atari_st/AGENTS.md) |
| [nes/](nes) | chipx86's disassembly of the US ROM: `src/` (ca65 source), `html/` (the same source as cross-linked web pages), `ghidra/`, `mesen/`, and a Makefile that builds the NES ROM |
| `ext/` | your ROMs, `Faxanadu_Europe.nes` and `Faxanadu_USA.nes` (gitignored, never committed) |
| [docs/](docs) | [ARCHITECTURE.md](docs/ARCHITECTURE.md): how the disassembly, the web pages, the tools, the 68000 code and the tests fit together, and the full tree |
| `.github/workflows/` | publishes `nes/html` to GitHub Pages |

Building
--------

You need Python 3, `make`, the GNU m68k binutils, cc65 (the tools assemble the
disassembly to learn its label names), Node with `npm install` run once in
`atari_st/tools/refnes` (the music is recorded from the ROM's own sound engine),
and the ROM in `ext/`. Details and other systems: [atari_st/README.md](atari_st/README.md#build).

    cd atari_st
    make                    # build/Fax###.st        520 STFM, 512 KB, Europe ROM, 50 Hz
    make NTSC=1             # build/Fax### NTSC.st   USA ROM, 60 Hz
    make MACHINE=st1m       # build/Fax### 1mb.st    an ST with 1 MB: no disk access after start-up
    make MACHINE=ste        # build/Fax### STE.st    an STE with 1 MB: blitter, STE colours, Jaguar pads
    make MACHINE=stblit     # build/Fax### 1mb blitter.st   an ST with 1 MB and a blitter: the STE disk's blitter drawing, ST colours
    make zip                # build/Fax###.zip       the same files as a .zip: the program beside DATA, for a hard disk
    make check              # the tests (make pcheck runs them in parallel)

`###` is the build number (the number of commits). `NTSC=1` combines with
both machines (`Fax### 1mb NTSC.st`, `Fax### STE NTSC.st`). `make -C nes` from
the top of the repository builds the NES ROM from the disassembly
(`nes/build/faxanadu.nes`).

Playing
-------

Write the `.st` image to a floppy, put it on a Gotek, or open it in Hatari, and
boot from it: the game is in the disk's `AUTO` folder and starts by itself. Keep
the disk in the drive and not write protected (saving writes `DATA\SAVE.SAV`).

`make zip` writes the same build's files into `build/Fax###.zip` with the
program at its root and no `AUTO` folder at all: a zip is unzipped and run by
hand, not booted. On a machine with a hard disk, unzip it into a folder of its
own and run `FAXANADU.PRG` there; `DATA` is beside it and `SAVE.SAV` goes into
that `DATA`. To put the game on a floppy, use the `.st` image above or make an
`AUTO` folder around `FAXANADU.PRG` yourself.

The stick or the arrow keys move; Up jumps, climbs, enters doors and talks.
Fire or Alternate is the sword, Down+fire uses an item, Space casts a spell,
Tab opens the player menu (its HELP entry lists all the keys), Return pauses,
Esc saves or quits. The full list is in [atari_st/disk/README.TXT](atari_st/disk/README.TXT),
which is also on the disk.

Credits
-------

The disassembly of the NES game in `nes/` is by chipx86 (Christian Hammond):

* [github.com/chipx86/faxanadu](https://github.com/chipx86/faxanadu)
* [Faxanadu Disassembly Notes](https://notes.chipx86.com/Projects/Reverse-Engineering+Projects/Faxanadu+Disassembly/-Overview-)
* [chipx86.com](https://chipx86.com)

Built with AI help.
