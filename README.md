Faxanadu for Atari ST
============================

This is a port of
[Faxanadu](https://www.mobygames.com/game/7331/faxanadu/) (NES) to the
**Atari ST** (520 STFM, 512 KB, 68000, PAL 50 Hz), written in 68000 assembly
with a Python asset pipeline. It builds a stock TOS `.PRG` (320x200, 16
colours, YM2149 sound).

All game data is read at build time from a ROM you supply
(`ext/Faxanadu_Europe.nes`); no ROM data is included in this repository.

**NTSC / 60 Hz:** with the USA ROM (`ext/Faxanadu_USA.nes`, PRG1 tested)
build with `make -C atari_st NTSC=1`. The game then switches the ST to 60 Hz,
a PAL one too (and back when it ends), the game and the music run at the
speed of the NTSC NES, one step a frame, and the music's pitches are
converted with the NTSC clock. The disk is `Fax### NTSC.st`. The default build
plays at the PAL speed everywhere (on a 60 Hz display it holds every sixth
frame back). In the busiest rooms both builds keep the game's speed and
draw fewer pictures instead. Give `NTSC=1` to every `make`; without it `make` builds the PAL
version again (the Makefile warns). Details in
[atari_st/README.md](atari_st/README.md#ntsc--60-hz-option). **1 MB ST and STE:** `make -C atari_st MACHINE=st1m` builds
`Fax### 1mb.st` for an ST with 1 MB, and `make -C atari_st MACHINE=ste`
builds `Fax### STE.st` for an STE with 1 MB and the blitter (with `NTSC=1`:
`Fax### 1mb NTSC.st`, `Fax### STE NTSC.st`). They read all the game's data into
memory once at start-up, so doors and areas never wait for the floppy.
The STE disk also has the STE's colours and takes Jaguar pads; the
blitter and the hardware scroll come later. Details in
[atari_st/README.md](atari_st/README.md#1-mb-st-and-ste). The
port lives in [atari_st](atari_st) (see `atari_st/AGENTS.md` and
`atari_st/PLAN.md`). Built with AI help.

# Status

Most of the work is done. The whole game can be played from the title
screen to the ending: every area, town, shop, boss, spell and item,
saving, the intro and the ending, with the music and sound effects. What is
left is tweaking, playing, testing and speeding things up. See
[atari_st/README.md](atari_st/README.md) for the details.

# Credits

The disassembly of the NES game, which is the rest of this repository and the
spec for the game's behaviour, is by chipx86 (Christian Hammond):

* [github.com/chipx86/faxanadu](https://github.com/chipx86/faxanadu)
* [Faxanadu Disassembly Notes](https://notes.chipx86.com/Projects/Reverse-Engineering+Projects/Faxanadu+Disassembly/-Overview-)
* [chipx86.com](https://chipx86.com)
