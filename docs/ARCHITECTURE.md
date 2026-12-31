# How the repository fits together

The repository has two parts. `nes/` is chipx86's disassembly of the NES game
(US ROM, first revision PRG0), as assembler source and as web pages. `atari_st/`
is the Atari ST port. The port does not copy any code from the disassembly; it
uses it in three ways:

1. as the specification: when the port needs a speed, a timer, a table or a
   rule, it is read in the disassembly and checked in the ROM;
2. as a source of names: the port's tools assemble the disassembly to learn the
   address of every label, so they can read ROM tables and NES RAM by name;
3. as a reference while reading the port's code: the 68000 source names the
   NES routines it follows (`Player_Equip`, `Sprites_UpdateAll`, ...), and those
   names can be looked up in the web pages.

All game data (graphics, maps, text, music) comes from a ROM the user supplies
in `ext/`, at build time. Nothing from the ROM is committed.

## Data flow

```
 nes/src/*.asm ──ca65/ld65──> nes/build/faxanadu.nes       (make -C nes; not needed by the port)
      │
      ├─ tools/ram_labels.py ──> build/refnes/ram_labels.json   (RAM labels, $0000-$07FF)
      └─ tools/faxanadu_rom.py ─> build/refnes/rom_labels.json  (ROM labels: bank, address, file offset)
                                        │
 ext/Faxanadu_Europe.nes ───────────────┤  (or ext/Faxanadu_USA.nes with NTSC=1)
                                        │
      ┌─────────────────────────────────┼──────────────────────────────┐
      │                                 │                              │
 tools/refnes (jsnes, Node)      tools/build_assets.py           tools/build_sound.py
 plays the ROM headless;         reads maps, tiles, palettes,    record_sounds.py has the ROM's
 soundrec.mjs records the        enemies, scripts, text, title,  own sound engine play every song
 sound chip, probes and          intro and ending from the ROM   and effect in jsnes; this turns
 golden runs for the tests                │                      them into YM2149 frames
                                          │                              │
                       build/obj/generated/: A?P??.DAT, TOWN.DAT,   sound.bin
                       TITLE/INTRO/OUTRO.DAT, *.bin, assets.inc,         │
                       iscript.inc, splash.inc                          │
                                          │                              │
                 src/viewer.s + the files it includes ──as/ld/objcopy──> VIEWER.PRG
                 (the .bin and .inc files go in with .incbin/.include)   (make_prg.py adds the TOS header;
                                          │                              check_reach.py checks every branch)
                                          v
                 tools/make_disk.py --game ──> build/Fax###.st (720 KB)
                       AUTO\FAXANADU.PRG   (= VIEWER.PRG)
                       README.TXT          (= disk/README.TXT)
                       DATA\*.DAT          (the packages, TOWN, TITLE, INTRO, OUTRO; SAVE.SAV is written here by the game)
```

Paths under `build/` are in `atari_st/build/`. `make` (the same as `make disk`)
does all of this and leaves only the disk image in `build/`; the program, the
data files and what they are made from are in `build/obj/`.

## The disassembly: nes/src

`nes/src/faxanadu.asm` includes the other files: `DEFS.asm` (constants),
`ZEROPAGE.asm` and `RAM.asm` (the RAM's variables), `PPU.asm` and `APU_IO.asm`
(the hardware registers), `HEADER.asm` (the iNES header), `PRG0.asm` to
`PRG14.asm` (the switchable 16 KB banks), `PRG15_MIRROR.asm` (the fixed bank at
`$C000`) and `END_OF_ROM.asm`. `macros.inc` has the macros and `ld65.cfg` the
memory map. `make -C nes` (cc65 needed) assembles them into
`nes/build/faxanadu.nes` (the US ROM, revision PRG0) and prints its sha256.

`nes/ghidra/` and `nes/mesen/` are chipx86's project file for Ghidra and his
label file for the Mesen emulator's debugger. The port does not use them.

What the banks hold, and how PRG0, PRG1 (the US ROM the author has) and the
Europe ROM differ: [atari_st/AGENTS.md](../atari_st/AGENTS.md), sections 3 and 4.

## The web pages: nes/html

`nes/html/` is the same source as static HTML: one page a source file
(`PRG12.html`, `RAM.html`, ...), with chipx86's comments, the bytes of each
instruction and its address. Every label is an anchor, and every use of a label
is a link to it, so a `JSR` can be followed with a click. `REFERENCES.html`
lists every symbol with the page and address where it is defined.

To browse them:

- open `nes/html/index.html` in a browser from a clone (no server needed), or
- the GitHub Pages site: `.github/workflows/static.yml` publishes `nes/html` on
  every push to `main`. With Pages on in the repository's settings, the site is
  at `https://georgeflower.github.io/faxanadu-atari-st/`.

Anchors are the label names: `PRG12.html#Player_Equip`, `RAM.html#Game_PausedState`.
Lines also have anchors by address (`PRG12.html#8bbe`).

**Looking up a label named in the port.** The 68000 source and the docs name the
NES routine or variable they follow, for example `menu.s`: "choosing one wears
it (Player_Equip ...)". To read it:

1. find the page: search `REFERENCES.html` for the name (it says
   `PRG12::8ca9`), or `grep -n 'Player_Equip:' nes/src/*.asm`;
2. open `PRG12.html#Player_Equip`.

The pages are chipx86's output and are not rebuilt by this repository; the
Makefile only deletes a set of generated mirror files (`cleanup_generated`).

## Labels: from the disassembly to the port's tools

The port never hard-codes an address it can take from the disassembly.

- `atari_st/tools/ram_labels.py` runs ca65 and ld65 on `nes/src` in a scratch
  folder and reads ld65's label file. It writes the RAM labels (below `$0800`)
  to `atari_st/build/refnes/ram_labels.json`. The jsnes harness
  (`tools/refnes/faxanadu.mjs`) reads it, so a probe or a test can say
  `g.rd("Player_PosX_Block")` instead of an address.
- `atari_st/tools/faxanadu_rom.py` does the same with ld65's debug file and
  keeps every ROM label with its bank, CPU address and file offset in
  `atari_st/build/refnes/rom_labels.json`. Its `Rom` class reads the user's ROM by
  label (`rom.at("Label", n)`, `rom.byte(...)`, `rom.word(...)`), and tells the ROMs apart:
  `Rom.region` ("eu" or "us" sound engine) and `Rom.layout` ("prg0" or "prg1":
  where banks 12, 13 and 15 have their tables). The harness uses the same file
  to call ROM routines by name (`g.call(...)`).

Only names and addresses come out of the disassembly; the bytes are always read
from the ROM in `ext/`. Both JSON files are caches in `build/`; delete them to
make them again.

## From the ROM to the ST's data

All tools are in `atari_st/tools/` and are run by the Makefile (`make viewer`,
which `make disk` calls with the disk's settings).

| tool | reads | writes (in `build/obj/generated/`) |
| --- | --- | --- |
| `build_sound.py` (with `record_sounds.py` and `tools/refnes/soundrec.mjs`) | the ROM's sound engine, run in jsnes; recordings kept in `build/refnes/sound` (`sound_us` for NTSC) | `sound.bin`: every song and sound effect as YM2149 register frames |
| `build_assets.py` | the ROM, through the modules below | everything else: |
| ` faxanadu_maps.py`, `st_convert.py`, `faxanadu_gfx.py`, `behind.py`, `enemy_data.py`, `lz.py` | maps, blocks, tiles, palettes, sprites, enemies | `A<area>P<palette>.DAT`: one LZ-packed package for each area and palette (screens, block images, the hero's and the enemies' images, HUD tiles, doors, edges), 22 of them on the disk |
| ` iscripts.py`, `faxanadu_text.py` | the interaction scripts, messages, portraits, town people, the font | `TOWN.DAT`, `iscript.inc`, `npcwalk.bin`, `text.bin` |
| ` splash.py` | the title, the intro and the ending | `TITLE.DAT`, `INTRO.DAT`, `OUTRO.DAT`, `splash.inc` |
| ` itempics.py`, `st_convert.py` | the item pictures, the hero's equipment, the HUD | `items.bin`, `hero_equip.bin`, `hud_layout.bin`, `hud_places.bin`, `hud_states.bin`, `title_table.bin`, `random.bin`, `assets.inc` |

Then:

- `as` assembles `src/viewer.s` with `-I build/obj/generated -I src`: the `.inc`
  files give the assembler the numbers (sizes, counts, offsets) and the small
  `.bin` files go into the program with `.incbin`. The `.DAT` files stay outside
  the program and are read from the disk while the game runs.
- `ld` links with `link.ld` (one flat section; the order of the sections
  matters for the 68000's 16-bit branch reach), `tools/check_reach.py` checks
  that no branch wraps, `objcopy` makes a flat binary and `tools/make_prg.py`
  puts a TOS header on it: `build/obj/VIEWER.PRG`.
- `tools/make_disk.py --game` writes the FAT12 floppy image.

The make variables that change the build: `NTSC=1` (USA ROM, 60 Hz),
`MACHINE=st512|st1m|ste` (the machine), `HOLD=` (no 60 Hz hold in the PAL build).
Each is passed to the assembler as `--defsym` flags; see `atari_st/Makefile` and
[atari_st/docs/5l-machine-builds.md](../atari_st/docs/5l-machine-builds.md).

## The 68000 source: atari_st/src

The game is `viewer.s` and the files it includes (the name is from when it drew
one screen). `main.s` is a separate small program, the start-up check that
`make all` builds as `build/FAXANADU.PRG`; it is not the game.

| file | what it does |
| --- | --- |
| `viewer.s` | the game's main file: start-up, the playfield, screens, scrolling, doors, the hero's movement and the main loop; includes all the others |
| `frame.s` | the VBL interrupt and frame counter, the keyboard and joystick read as an NES pad; includes `replay.s`, `unpack.s`, `sound.s` |
| `sound.s` | the YM2149 player for songs and sound effects, run from the VBL |
| `unpack.s` | the unpacker for `tools/lz.py`'s format (the area packages and the songs) |
| `replay.s` | tests only (`REPLAY=n`): plays a recorded stream of pad presses and writes a trace, for `tools/sidebyside.py` |
| `hud.s` | the HUD, drawn into the side margins |
| `hero.s` | the hero's images, made for the worn armour, weapon and shield |
| `heroshift.s` | 1 MB ST build only: the hero's images kept shifted for each pixel offset |
| `blit.s` | the sprite drawing of the enemies and the hero (`en_tiles`, `en_blit`) |
| `enemy.s` | the ROM's sprite engine in 68000: every enemy kind and boss |
| `items.s` | the items that lie on screens, picking them up, the inventory |
| `menu.s` | the player menu (Tab): equipment, spells, items |
| `help.s` | HELP, the player menu's last entry: the keys on three or four pages |
| `hint.s` | key hints under yes-or-no questions and next to the wall the Mattock breaks |
| `text.s` | the font, text boxes, the mantra screens and the start menu |
| `password.s` | the mantra (the ROM's password), made and read as the Europe ROM does |
| `save.s` | the save file `DATA\SAVE.SAV` (the mantra as text) and the Esc menu |
| `town.s` | the interaction script interpreter: people, shops, Gurus, the King; reads `TOWN.DAT` |
| `water.s` | the springs, the fountain and the way to Mascon |
| `flow.s` | the game's flow: new game, respawn in a temple, boss rooms, the ending |
| `splash68.s` | the title screen, the intro and the ending players |
| `trainer.s` | the trainer (T): no damage, area and screen numbers shown |
| `machine.s` | 1 MB and STE builds: the machine and memory checks, all data files read into memory at start-up |
| `ste.s` | STE build: the STE's colours and fades |
| `steblit.s` | STE build: drawing and the scroll between screens with the blitter |
| `stepad.s` | STE build: Jaguar pads in the enhanced joystick ports |
| `main.s` | the start-up check (16 colour bars), `make all` |
| `overscan_test.s` | a shelved test of a 240-line screen with the bottom border open, `make overscan` |

Which file is in which linker section, and why that matters for branch reach:
[atari_st/docs/5i-memory-disk-cycles.md](../atari_st/docs/5i-memory-disk-cycles.md).

## Tests and the two harnesses

`make check` runs every `atari_st/tests/test_*.py` with Python's `unittest`;
`make pcheck` (`tools/pcheck.py`) runs them in parallel, each worker in its own
copy of `atari_st/`. `tools/pcheck.py -k NAME` runs only the tests whose id
contains NAME.

The tests compare the port with the NES game, so they use two emulators:

- **jsnes** (`atari_st/tools/refnes/`, Node, `npm install` once): runs the ROM
  headless. `faxanadu.mjs` is the harness: read and write NES RAM by label,
  press buttons, run frames, take pictures, call ROM routines. The `*.mjs`
  probes record what the real game does (a scroll, a jump, an enemy, a sound)
  frame by frame. Tests run a probe and compare the result with a Python model
  of the same logic (`hero_physics.py`, `enemy_model.py`, `password_model.py`,
  ...), and the model with the 68000 code.
- **Hatari** (an ST emulator) with a TOS image (the `TOS` environment variable,
  for example EmuTOS `etos512us.img`): the tests build the program with test
  settings, and `tools/hatari_shot.py` runs a `.PRG` headless, and takes screenshots, RAM dumps and
  traces at fixed frames. Tests compare these pictures and values with the
  jsnes ones, check timing and cycle budgets, and boot the disk images.

Some tests need neither: `test_start.py` runs `main.s` in a 68000 emulator in
Python with GEMDOS stubs, and others check the tools' output (sizes, hashes,
the disk layout). Tests that need the ROM, Node or a TOS image skip when it is
missing.

`tools/sidebyside.py` plays the same button presses in jsnes and in Hatari
and lists where the two games part
([atari_st/docs/5k-side-by-side.md](../atari_st/docs/5k-side-by-side.md)).

## Build outputs and the disk

| command (in `atari_st/`) | output |
| --- | --- |
| `make`, `make disk` | `build/Fax###.st`; the program and data in `build/obj/` |
| `make NTSC=1`, `make MACHINE=st1m`, `make MACHINE=ste` | `build/Fax### NTSC.st`, `build/Fax### 1mb.st`, `build/Fax### STE.st` (and `... 1mb NTSC.st`, `... STE NTSC.st`) |
| `make viewer AREA=a SCREEN=s` | `build/VIEWER.PRG` and its data: one area, for tests and trying things |
| `make all` | `build/FAXANADU.PRG`, the start-up check |
| `make -C nes` (top of the repository) | `nes/build/faxanadu.nes` |

`###` is the number of commits (`git rev-list --count HEAD`). The disk image is
a 720 KB FAT12 floppy:

```
AUTO\FAXANADU.PRG    the game (TOS runs it at boot)
README.TXT           the keys and what to expect (from atari_st/disk/README.TXT)
DATA\A?P??.DAT       22 area packages, one is read when a door or an edge leads to another
DATA\TOWN.DAT        scripts, messages, portraits, town people (read once)
DATA\TITLE.DAT, INTRO.DAT, OUTRO.DAT   the title, the intro, the ending
DATA\SAVE.SAV        written by the game when you save
```

The program makes `DATA` its current folder at start-up, so the game also runs
from a folder on a hard disk with `DATA` beside it. The 512 KB build reads a
package from the floppy at every door; the 1 MB and STE builds read every file
into memory once at start-up.

## Full tree (two levels)

```
.
├── README.md                 what this is, building, playing, credits
├── CLAUDE.md                 points AI assistants to atari_st/AGENTS.md
├── .github/workflows/        static.yml: publishes nes/html to GitHub Pages
├── docs/                     this file
├── ext/                      your ROMs (gitignored)
├── nes/                      chipx86's NES disassembly
│   ├── Makefile              builds nes/build/faxanadu.nes (cc65)
│   ├── src/                  the ca65 source, ld65.cfg
│   ├── html/                 the source as cross-linked web pages
│   ├── ghidra/               Ghidra project file
│   └── mesen/                Mesen debugger labels
└── atari_st/                 the Atari ST port
    ├── README.md             status, playing, building, the machine builds
    ├── AGENTS.md             the briefing: rules, ROMs, tools, pitfalls; index of docs/
    ├── PLAN.md               the plan, step by step, and what is done
    ├── CHANGELOG.md          what changed on each disk, newest first
    ├── Makefile              builds the disks, the test programs, runs the tests
    ├── link.ld               linker script: section order of the program
    ├── src/                  the 68000 source (GNU as)
    ├── tools/                Python tools; refnes/ (the jsnes harness), segments/ (start states of the side-by-side runs)
    ├── tests/                unittest tests (jsnes, Hatari, models)
    ├── docs/                 the briefing's detailed sections 5 to 5l and 8, one file each
    ├── disk/                 README.TXT for the disk
    └── build/                output (gitignored)
```
