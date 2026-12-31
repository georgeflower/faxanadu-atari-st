# AGENTS.md - the briefing for anyone working on the port

Read this before researching anything. It holds the rules, the ROM, the disassembly, the tools and the pitfalls; the detailed notes of each part of the game (sections 5 to 5l and 8) are in `docs/`, one file a section, listed in the index after section 4: read the ones for the part you work on. When you learn something durable, add it here or to that section's file. `CLAUDE.md` in the repository root only points here. How the whole repository fits together (the disassembly, its web pages, the label extraction, the asset pipeline, the disk): `docs/ARCHITECTURE.md` at the top of the repository.

## 1. What this is

A native **Atari ST (520 STFM, 512 KB, 68000, PAL 50 Hz)** port of **Faxanadu (NES)**, in 68000 assembly (GNU as syntax) with a Python asset pipeline that reads graphics, maps, palettes, text and music from **a ROM you supply** (`ext/Faxanadu_Europe.nes`, gitignored, never committed; `make NTSC=1` builds from the USA ROM, `ext/Faxanadu_USA.nes`, at 60 Hz: section 3). The result is a stock TOS `.PRG`: 320x200, 16 colours, YM2149 sound. `make MACHINE=st1m`, `make MACHINE=ste` and `make MACHINE=stblit` build it for an ST with 1 MB, an STE with 1 MB and the blitter, and an ST with 1 MB and a blitter (5l).

It follows the Zelda 1 port (`georgeflower/zelda1-atarist`): same method, same tools, same rules.

The `nes/` folder of the repository is chipx86's labelled disassembly of the **US** version (`nes/src/*.asm`, builds with `make -C nes`; the same source as cross-linked web pages in `nes/html`, see `docs/ARCHITECTURE.md` at the top of the repository). It is the **spec for every behaviour**: when you need a number (speed, timer, damage, tile id, table), read it there, never guess.

Status: the whole game plays from start to finish on every build; the work now is playing, fixing what testers find and speed. What changed on each disk is in `CHANGELOG.md`; what is left is in `PLAN.md`.

## 2. Rules

1. **The ROM is the reference for behaviour.** Read values from the disassembly, then check them in the ROM. The port "improving" on the ROM is a bug report later; match first, change only when asked, and write deliberate differences down in section 8 (`docs/8-differences-from-rom.md`).
2. **All game data comes from the user's ROM.** Nothing from the ROM (images, tables, music) is committed. Tests keep sizes and hashes. If the ROM is missing the build stops; no stand-in art.
3. **Build and test headlessly, always.** Assemble, run in Hatari, compare frames with golden hashes, run the unit tests. A disk image the user has not seen built and run is not delivered.
4. **The 16-bit branch limit wraps silently** in GNU as and ld. `tools/check_reach.py` runs on every link; do not disable it.
5. **Budget first.** An STFM has no blitter and no hardware scroll; a frame is about 160,000 cycles at 50 Hz. Estimate the cycles of anything per-frame before writing it and measure afterwards.
6. **`CHANGELOG.md` has one section per disk** (the author, 31 Dec 2026; this replaces the old "no changelog" rule). A section is headed by the disk's build number (`## Fax147 (31 Dec 2026)`), newest first, and lists in plain words what a player notices. Add one with every commit that changes the game; commits that only change tools, tests or docs get none. No other version numbers (no VERSION file, no version line in the program).
7. **Commit straight to `main` and push; no pull requests** (the author's decision, Nov 2026; stacked pull requests had merged into their base branches and never reached `main`). Run `make check` first (`make pcheck` runs the same tests in parallel, `JOBS=n`, about half the time on two cores). Disk images are named `Fax###.st`, ### = the build number = the number of commits (`git rev-list --count HEAD`, three digits), `Fax### NTSC.st` for the NTSC build (`make NTSC=1`, section 3), and `Fax### 1mb.st`, `Fax### STE.st` and `Fax### 1mb blitter.st` (with NTSC=1 `Fax### 1mb NTSC.st`, `Fax### STE NTSC.st`, `Fax### 1mb blitter NTSC.st`) for the 1 MB ST, the STE and the 1 MB ST with a blitter (`make MACHINE=st1m`, `MACHINE=ste`, `MACHINE=stblit`, 5l). Disks sent before 31 Dec 2026 were numbered by hand; `CHANGELOG.md` maps them to build numbers: `make disk`, and plain `make`, builds the game's disk and leaves only the image in `build/` (`make viewerdisk` is the same target under its old name; what is on it and what it costs: 5i). `make zip` writes the same build's files as `Fax###.zip`, `Fax### NTSC.zip`, ...: the disk's files with the program at the root beside `DATA` and no `AUTO` folder, for a machine with a hard disk (5i). Commits end with the `Co-Authored-By` line and no session link.
8. Docs are short and plain, in the author's voice, and never name him: write "the author". One line on the AI help, no details of what was tested by hand.

## 3. Which ROM

The ROM the port reads is **Faxanadu (Europe)**, PAL, because the author's ST is PAL and runs at 50 Hz like the PAL NES: one game tick per VBL. That is plain `make`. **`make NTSC=1`** is the build for **Faxanadu (USA)** (`ext/Faxanadu_USA.nes`, or `ROM_FILE=...`), at the speed of the NTSC NES: 60 Hz, one tick per VBL (below, "The NTSC build").

The disassembly is the USA ROM's first revision, **PRG0** (`make -C nes` builds it, `nes/build/faxanadu.nes`; `ext/` is not needed for it). The USA ROM the author has is **PRG1** ("Faxanadu (U) (PRG1)", SHA-1 of the file c01f1019626519187290d9dea1e7a1af57273cfd). They match closely (`tools/rom_diff.py A B`, counts only):

| bank | what | Europe versus PRG0 | PRG1 versus PRG0 | PRG1 versus Europe |
| --- | --- | --- | --- | --- |
| 0-4, 6-11, 14 | area data, area metadata, sprites, CHR RAM tiles, sprite info and palettes, game logic | identical | identical | identical |
| 5 | audio logic and music data | 13,371 bytes differ (the PAL sound engine: other tempos and a note table for the PAL clock) | identical | 13,371 |
| 12 | game logic, interaction scripts, start screen, password | 5,774 bytes differ (texts and the start screen's code) | 5,774 | identical |
| 13 | strings and font | 397 bytes differ (the font is redrawn) | 397 | identical |
| 15 | fixed bank | 12 bytes differ: the bank-call code's zero-page variables move by four, three far-call pointers change (the start screen's code moved in bank 12), and a stray padding byte and two bytes at the end of the ROM | 12 | identical |

So **PRG1 is the Europe ROM with the US sound engine** (bank 5 of PRG0), and the disassembly is a valid spec for nearly all logic. For data, **search the ROM for what is needed; do not trust the labels' addresses in banks 12, 13 and 15** for the Europe ROM and PRG1 (the Zelda port learned this with Rev 1). Where bank 5, 12 or 13 are involved, check the ROM itself.

`tools/faxanadu_rom.py` tells them apart from the ROM itself: `Rom.region` is the sound engine, "eu" or "us" (bank 5 starts with `JMP SoundEffects_Init`, at its label in the US ROMs, elsewhere in Europe), `Rom.layout` is banks 12, 13 and 15, "prg1" (Europe and PRG1) or "prg0" (the word START of the start screen is at `TEXT_TILES_START` in PRG0, $44 bytes on in the others). The tools that read banks 12 and 13 at fixed addresses take the Europe ones for "prg1" and the labels for "prg0" (`Rom.pick`; in PRG0 the scripts, the intro's and the ending's tables and their palettes are $4B lower, the title's strings and palette $44, and the copyright line is three tiles further right). PRG0 builds and is tested (`tests/test_ntsc.py`) but the author's ROM is PRG1. The headers: Europe NES 2.0, PAL timing; PRG1 iNES; both mapper 1 (MMC1), 16 PRG banks (256 KB), no CHR (CHR RAM), horizontal-mirroring flag set (the disassembly's header says vertical; MMC1 sets mirroring at run time, so which one the game uses is [to check]).

**The NTSC build** (`make NTSC=1`, the author, 2 Dec 2026: "the same way as in the Zelda repo"; `SPEED_NTSC` in the assembly). The Makefile takes `ext/Faxanadu_USA.nes`, checks that its sound engine is the US one (`build_assets.py --region us`; the PAL build refuses a US ROM the same way), records the sounds from it (`build/refnes/sound_us`, 12,000 frames a song: its song 5 repeats only after about 5,400) and converts their pitches with the NTSC clock (`MUSIC_CLOCK=ntsc`, 5f). The program saves the sync mode ($FF820A) after Setscreen at start-up and clears bit 1 (60 Hz), so a PAL ST runs at 60 Hz for everything (the loading, title, intro, game, ending), and `viewer_quit`, the only way out after that (Esc on the title, Exit to GEMDOS, a missing package), puts the byte back. Hatari follows the switch (its `info video` says 60 Hz; `tests/test_ntsc.py`). One game step and one sound tick a VBL, as on the NTSC NES. With PRG1 every data file on the disk (packages, TOWN.DAT, TITLE, INTRO, OUTRO) is the Europe build's byte for byte: only the program (its sound data, the ending's song length without sound, `OUTRO_MUSIC_TICKS` 2786 instead of 2331, and the switch) differs. Its disk is `Fax### NTSC.st`. A plain `make` after `make NTSC=1` builds the PAL disk again and the Makefile warns (`build/speed.stamp`); the viewer and the test builds rebuild everything each time anyway. The mantra: PRG1's password code is the Europe ROM's; PRG0's `Password_Load` does not refuse an unset armour, a spell over 4 or an unknown item, which the port refuses in every build (a deliberate difference for PRG0; a real game's mantra is never one of those).

**At 60 Hz the PAL build holds one VBL in six** (`HOLD_60HZ`, in the game's disk, `DISK_DEFS`; `make HOLD=` leaves it out): when the sync mode's bit 1 is clear (an NTSC ST, or a PAL ST set to 60 Hz), `vbl_isr` counts every sixth VBL as nothing: no `frame_count`, no sound tick. Every wait of the program counts `frame_count`, so the game, the title, the menus and the music keep the PAL speed (50 steps a second). It was not done before (the plan said so here, the code did not). The test builds never have it: they run in Hatari on the US EmuTOS at 60 Hz, one step a VBL, and their captures are at fixed VBLs (Timing, 5i). The default PAL build without the hold (`make HOLD=`) is byte for byte what it was.

## 4. The disassembly

- Build: `make -C nes` (from the top of the repository) needs `cc65` (`ca65`, `ld65`); it writes `nes/build/faxanadu.nes`. The file `nes/src/HEADER.asm` is named in capitals because `faxanadu.asm` includes it that way (a lower-case name broke the build on Linux).
- Banks (`DEFS.asm`): 0-2 area data (maps), 3 area metadata, 5 audio logic, 6-8 sprites, 9 unused, 10 CHR RAM (tile data), 11 sprite info and palettes, 12 logic, 13 strings, 14 logic, 15 the fixed bank at `$C000`, the biggest (about 30,000 lines).
- Areas (chipx86's notes, "Levels"): Eolis, Forepaw, Mascon in bank 0; Apolune, Conflate in bank 1; Daybreak, Victim, Evil Fortress in bank 2. The current screen's block data is at `$0600-$06FF`. Blocks have 16 kinds (air, solid, ladder, door, transition up/down/left/right ...). Block data is compressed [format to read in the disassembly].
- Notes by chipx86: <https://notes.chipx86.com/Projects/Reverse-Engineering+Projects/Faxanadu+Disassembly/-Overview-> (Levels, Sprites, Palettes, Music Scripts, Interaction Scripts, Passwords, Strings, Memory). Tools: <https://github.com/chipx86/faxanatools/>, level editor and format doc <https://github.com/kaimitai/faxedit/>, interaction script tools <https://github.com/kaimitai/FaxIScripts>. Not all of these could be fetched from the cloud session; ask the author to attach what is needed.

## 5 to 5l and 8. The detailed notes, in docs/

These sections were moved out of this file, word for word with their headings and numbers, so "AGENTS 5i" or "5l" in the code, the tests and the other docs still finds them: section 5i is in `docs/5i-memory-disk-cycles.md`, and so on.

| section | file | read it when you work on |
| --- | --- | --- |
| 5. Facts read from the disassembly (US) | [docs/5-disassembly-facts.md](docs/5-disassembly-facts.md) | anything: the scroll between screens, the HUD split, the first screen, the scripts, in short |
| 5b. The map data, decoded | [docs/5b-map-data.md](docs/5b-map-data.md) | maps, blocks, screens, `tools/faxanadu_map.py` |
| 5c. The HUD | [docs/5c-hud.md](docs/5c-hud.md) | the HUD's tiles and values as the ROM draws them |
| 5c'. The HUD in the side margins | [docs/5c-prime-hud-in-margins.md](docs/5c-prime-hud-in-margins.md) | `src/hud.s`, the HUD's places on the ST |
| 5d. Colours and the first picture on the ST | [docs/5d-colours-picture-gameplay.md](docs/5d-colours-picture-gameplay.md) | colours, the frame loop, the two screens, the catch-up, scrolling, walking, jumping, ladders, attack, magic, being hit, every enemy, boss rewards, respawn, springs, sprites behind the background, items, LOADING, doors (the biggest file) |
| 5d'. The STE's colours | [docs/5d-prime-ste-colours.md](docs/5d-prime-ste-colours.md) | `src/ste.s`, the STE's 4096 colours and fades |
| 5e. The hero's sprites | [docs/5e-hero-sprites-scripts-town.md](docs/5e-hero-sprites-scripts-town.md) | the hero's tiles and frames, the mantra and text boxes, the interaction scripts, the town people, portraits and shops |
| 5f. Sound | [docs/5f-sound.md](docs/5f-sound.md) | the YM player, the recorded songs and effects, which song plays when |
| 5h. Game flow | [docs/5h-game-flow.md](docs/5h-game-flow.md) | `src/flow.s`: new game, death and respawn, boss rooms, the ending |
| 5i. Memory, disk, code reach and cycles | [docs/5i-memory-disk-cycles.md](docs/5i-memory-disk-cycles.md) | the memory map, the disk's layout (AUTO, DATA), code reach, the cycle budget, timing in Hatari, 60 Hz, the catch-up |
| 5j. The save file | [docs/5j-save-file.md](docs/5j-save-file.md) | `src/save.s`, SAVE.SAV, the Esc menu |
| 5k. The ROM and the port side by side | [docs/5k-side-by-side.md](docs/5k-side-by-side.md) | `tools/sidebyside.py`, comparing a played route pass by pass |
| 5l. The machine builds: 1 MB ST, 1 MB ST with a blitter, STE | [docs/5l-machine-builds.md](docs/5l-machine-builds.md) | `MACHINE=st1m`, `MACHINE=stblit` and `MACHINE=ste`: `src/machine.s`, the data in memory, the blitter, the STE scroll, `src/heroshift.s` |
| 8. Deliberate differences from the ROM | [docs/8-differences-from-rom.md](docs/8-differences-from-rom.md) | anything the port does on purpose differently from the NES game: controls, the title, pads, hints and HELP, the HUD, the trainer, sound |

Section 5g does not exist (it never did). Sections 6, 7 and 7b follow here.

## 6. Tools and layout

```
../nes/src/*.asm        the US disassembly (spec); ../nes/html the same as web pages
../ext/                 your ROM (gitignored)
docs/                   the detailed sections of this briefing, one file a section (5 to 5l, 8; index above)
Makefile, link.ld       build: as -> ld -> objcopy -> PRG; `make` = `make disk` (the game's disk, built in build/obj), `make viewerdisk` (the same, old name), `make zip` (the disk's files as a .zip, 5i), `make all` (the start-up check), `make check`
src/main.s              the start-up check (will become the game)
src/steblit.s           the STE build's blitter: the copies, the sprite cache, sprites behind the background, the scroll between screens (5l; its own section, .text.ste)
tests/test_steblit.py   the STE's blitter: pictures against the 68000's, the scroll frame by frame, the cycle budget
src/machine.s           the 1 MB and STE builds (`MEM1M`, `STE`): the start-up's machine and memory checks, the data files in memory (5l)
src/heroshift.s         the 1 MB ST build (`HERO_SHIFT`): the hero's tiles kept shifted for each pixel offset, drawn without shifting (5l)
tests/test_machine.py   the 1 MB and STE builds: disk names, the checks, doors with no GEMDOS call, each disk boots and plays (5l)
tests/test_heroshift.py the 1 MB ST's shifted hero: every offset, way, frame, equipment, the edges and the pillar give the old blitter's picture (5l)
src/blit.s              `en_tiles` and `en_blit`, the sprite blitter of the enemies and the hero (`.text.late`)
src/overscan_test.s     the overscan test: a 240-line screen with the bottom border open (`make overscan`)
tools/make_prg.py       the .PRG header (a flat image, no relocation: PC-relative code only; with `--elf` and `--bss-from SYMBOL` the zero tail of the image (the song buffer and the stack) is left out of the file)
tools/make_disk.py      a 720 KB .st image for the Gotek (`NAME=PATH` stores a file under another name, `FOLDER/NAME` in a folder, folders in folders too, `.TXT` files get CRLF, it lists every file with its size; `--game` is the game's layout, `game_files`)
tools/make_zip.py       the files of a disk image as a .zip (`make zip`: README.TXT, DATA and, at the root beside it, the program out of AUTO; no AUTO folder: unzipped it is a folder to run by hand)
tests/test_camera.py    the camera (0 or 8): a jump onto a higher ledge keeps it, a flight and a walk move it, a door picks it
tests/test_ladderscroll.py up and down between screens (the ROM cuts to black, the port scrolls with the hero carried) and the top of a ladder: ROM, model and 68000
tests/test_hud.py       the HUD in the side margins: every tile has a place inside a margin, the bars upright, the table of the program, the 200-line window
tests/test_ste.py       the STE's colours: the conversion, `ste_fade`, STE pictures and fades in Hatari's STE (5d')
tests/test_trainer.py   T: no damage, the area and the screen under the HUD in the left margin, T again takes both away
tests/test_catchup.py   the catch-up (5d): an update a VBL in overloaded scenes at 50 and 60 Hz (Shadow Eura with the Deluge, Mist 38 in the NTSC build), an update without a picture draws nothing, a press of one VBL is one stroke, a scroll and a message that start in such an update
tests/test_screenbank.py the two screens in one 64 KB bank wherever TOS puts the program (a resident program in AUTO moves it), and every VBL of long runs shows one of them (5d)
tests/test_cycles.py    the cycle budget: a scroll with enemies, a door and Mist 64 with no late frame (profile_scene.py in Hatari, a 50 Hz TOS)
tests/test_ntsc.py      the NTSC build (make NTSC=1) and the hold: which ROM is which, the wrong ROM refused, the NTSC pitches, the US sound bank, texts and scripts, test_splash.py with the US ROM; in Hatari 60 Hz set and put back, a step and a tick a VBL, the first screen from the US ROM, the PAL disk's hold (100 of 120 VBLs at 60 Hz)
src/trainer.s           the trainer (T)
tests/test_autoboot.py  the game's disk: its layout, Hatari boots it (TOS runs AUTO\FAXANADU.PRG, it loads its data from DATA), started from a folder of its own and from a game folder
tests/test_zip.py       the zip of the disk: the image's names, bytes and folders, 8.3 names and DOS line ends, the Makefile's `zip` target (5i)
disk/README.TXT         the text on the disk: controls and what to expect
CHANGELOG.md            what changed on each disk, newest first (rule 6)
tests/test_save.py      the save file: the text round-trips through the model; a Guru saves, a write protected drive, CONTINUE loads, refuses a damaged file
tests/test_music.py     which song plays when: the ROM's door rule against the port's for every door, and doors and the Start press in jsnes
tests/test_springs.py   the springs, the fountain and the way to Mascon (jsnes and Hatari)
tests/test_spawn.py     where the hero comes back after a death, every spawn point against the ROM
tests/test_pause.py     the Start pause: the ROM in jsnes, and the ST (the game stands, the song stands and is silent, an effect goes on, Esc in it)
tests/test_boxes.py     the enemies stay on the screen when a box goes (a message, the player menu, the Esc menu, a person's script)
tests/test_align.py     no instruction or word at an odd address in the disk's program, every section even (an address error crashed a locked door)
tests/test_time.py      the HUD's time (T:, the Wing Boots' seconds) in the ROM: counted on the global counter, 00 after a screen set-up (`tools/refnes/timeprobe.mjs`)
tests/test_deathbox.py  the death box has no portrait, in the ROM's script and in jsnes
tests/test_bossmagic.py a spell in a boss room: Ripasheiku's bolt is the ROM's tiles (jsnes, tools/refnes/boltprobe.mjs), the hero, the bolt and the Deluge on the screen on show in every VBL, nothing drawn into the screen on show in the boss rooms
tests/test_bossreward.py what each boss gives (experience, its four coins) in jsnes and on the ST pass for pass; the item a boss leaves is not drawn beside it
tests/test_loading.py   the screen on show while TOWN.DAT is read at start-up is the program's own, black with the word LOADING
tools/sidebyside.py     the ROM and the port with the same pads, compared pass for pass, pictures side by side (5k); tools/refnes/botplay.mjs the ROM side, src/replay.s the port's
tests/test_sidebyside.py a fight on Eolis screen 4 equal in the ROM and the port in every pass
tests/test_disk.py      what is on the game's disk (fast, no Hatari): every package a door, edge, temple or the King's room names exists, sizes, the 720 KB limit
tools/profile_scene.py  cycles of each per-frame routine in a scene, from Hatari's profiler (5i); `--poke VBL:kind:value` also takes a symbol of the program (`VBL:symbol:value`)
tools/lz.py             the packer for the area packages (the 68000 side is `unpack` in src/viewer.s)
tools/check_reach.py    the 16-bit reach check (`--text-base SYMBOL`: `.data` is linked before `.text`, so the viewer uses `start`; `.text.early` is checked from `early_base`)
tools/hatari_shot.py    runs a PRG headless (--trace for Hatari trace flags, --lines 240 for the overscan screen, --machine st1m, stblit or ste, or FAX_MACHINE: 5l) in Hatari and renders the screen to a PNG; prints a frame hash
tools/rom_diff.py       Europe ROM against the US build, counts only
tools/ram_labels.py     the disassembly's RAM labels as JSON (names and addresses only)
tools/faxanadu_rom.py   tables by label name from your ROM (labels cached, no ROM data)
tools/faxanadu_maps.py  areas, screens, blocks, neighbours, block properties, doors from the ROM
tools/faxanadu_gfx.py   the HUD and letter tiles
tools/dump_graphics.py  every tile of the ROM as PNG sheets in build/graphics (banks, tilesets in their palettes, labelled sprite groups); needs Pillow
tools/render_screen.py  draw a screen from the ROM's data; compare with a jsnes picture
tools/nes_palette.py    the 64 NES colours as jsnes shows them (NES_RGB, for comparing with jsnes) and as FCEUX shows them (NES_RGB_ST, what the ST's and STE's colours are made from: 5d)
tools/faxanadu_sprites.py the hero: tiles, frames, positions (checked against jsnes)
tools/st_convert.py     NES to ST: the perceptually nearest ST colour of each NES colour, one 16-colour palette per palette set (merges that keep shading), planar block images, sprite images; the STE's colours with `set_ste` (5d')
src/ste.s               the STE build's fade on four-bit values (`ste_fade`, 5d')
tools/build_assets.py   the ST data of one screen from the ROM, for the viewer
src/frame.s             50 Hz VBL counter, IKBD ring and pad (`wait_vbl`, `input_poll`)
src/sound.s             songs and sound effects on the YM2149, played from the VBL (included by frame.s)
src/unpack.s            the unpacker for tools/lz.py's data (packages, songs)
tools/record_sounds.py  has the ROM play every song and sound effect in jsnes and records the sound channels (`soundrec.mjs`)
tools/build_sound.py    the recordings as YM2149 frames: sound.bin
src/password.s          the mantra: encode and decode (`pw_encode`, `pw_decode`), position independent, no hardware
src/save.s              the save file: Save to disk or Show mantra at a Guru, Load game or Enter mantra on the title (`.text`, after text.s)
src/text.s              the font, boxes of text, the death message, the mantra shown and entered, the start menu
src/town.s              the script interpreter and the message printer (`iscript_run`), TOWN.DAT loading
src/splash68.s          the title, the intro and the ending players (`SPLASH=1`, in `.text.early`)
src/water.s             the springs, the fountain and the way to Mascon (the stone pushed, the ladder)
src/stepad.s            the STE build's Jaguar pads (`STE`, in `.text.late`, last; section 8); tests/test_stepad.py
src/flow.s              the game's flow: new game, temple respawn, boss rooms, the ending, door fade (`FLOW=1`, in `.text.early`)
tools/password_model.py the Europe ROM's password in Python (checked against the ROM in jsnes)
tools/faxanadu_text.py  the font and messages of the Europe ROM
tools/iscripts.py       the interaction scripts, messages, portraits and town people as iscript.bin, portraits.bin, npc.bin (and the people's behaviour scripts, npcwalk.bin)
tools/npc_model.py      the town people's behaviour in Python (the enemies' engine with their kinds; checked against jsnes by tests/test_npc.py, `tools/refnes/npcprobe.mjs`; also `doorpersonprobe.mjs`, `insidepalette.mjs`, `ladderprobe.mjs`, `deathprobe.mjs`)
tools/splash.py         TITLE.DAT, INTRO.DAT, OUTRO.DAT and splash.inc: the title, the intro and the ending (`emit`)
tools/splash_model.py   the intro's and the ending's sprite engines in Python, frame by frame as the ROM (checked against jsnes)
src/viewer.s            draws one screen with the HUD and a hero who walks with the stick (`make viewer HERO=x,y,armour,shield,weapon,frame,left`)
tools/bench.py          cycles of the hero draw in Hatari (PAL TOS image)
tools/behind.py         the package part `behind` (the masks of the blocks that sprites go behind and of the blocks round them) and the picture rules the tests use
tools/refnes/           the jsnes ROM harness: read RAM by label, press buttons, take pictures, probes (see its README); heroshot.mjs and herowalk.mjs record the hero, scrollshot.mjs the scroll; behindprobe.mjs, behindspots.mjs and magicbehind.mjs the attribute bit "behind the background" of the hero's parts, the enemies and the spells
tests/                  unit tests; test_magic2.py (death by magic, Tilte's explosion, respawn), test_behind.py (sprites behind blocks); test_start.py runs main.s on machine68k with GEMDOS stubs
build/                  output (gitignored)
```

ROM harness: `cd tools/refnes && npm install`, `python3 tools/ram_labels.py`, then `node scroll_probe.mjs RIGHT`. The labels were checked against the running ROM: player position and screen, area, scroll direction, scroll X and the neighbour screens all read right. In the Europe ROM the bank-call variables in zero page sit four bytes higher than in the disassembly (`BankedCallSetup_Saved*`); nothing else in zero page or RAM was seen to differ.

Toolchain: the GNU m68k binutils, `m68k-linux-gnu-*` (Debian, Ubuntu, WSL) or `m68k-elf-*` (Arch, hand-built): the Makefile takes the first one installed (`TOOLCHAIN_PREFIX=...` picks another) and exports it, and the Python tools and tests use `tools/toolchain.py` (`m68k("as")`; never write a tool's full name), so both work, as in the Zelda port (`as -m68000`); `cc65`, Hatari (2.4 and up), `pip install machine68k`, Python 3. A TOS image is needed for Hatari: EmuTOS 512k works (`--tos etos512us.img`, or the `TOS` environment variable). The German image (`etos512de.img`, `TOS_PAL` for the overscan test) starts at 50 Hz like a PAL machine; the US one starts at 60 Hz. **Never commit a TOS image.**

Run: `make` (the disk), `make NTSC=1` (the USA ROM's disk at 60 Hz, section 3), `make zip` (the disk's files as `Fax###.zip`, 5i), `make check`, `python3 tools/hatari_shot.py --tos etos512us.img` (captures at VBL 600; TOS takes about 300 to boot). Hatari is run with `--memsize 0` = 512 KB, like the author's 520 STFM (the 1 MB and STE builds: 5l). `make MACHINE=st1m`, `make MACHINE=ste` and `make MACHINE=stblit` build their disks (5l).

## 7. 68000 and GNU as pitfalls (from the Zelda port)

- A `bsr`/`bra`/`Bcc` or `(label,pc)` that does not reach wraps silently: `check_reach.py`.
- `(label,pc)` cannot be a destination: load the address with `lea label(%pc),%aN` and store through it.
- Odd addresses fault on word and long accesses.
- A routine that clobbers `a0`/`a1` inside the caller's loop: save what the callee uses.
- Hardware registers and `$0-$7FF` need supervisor mode (`Super(0)`); restore everything TOS had (palette, video base, the keyboard vector, **the resolution**) before `Pterm0`. The game switches to low resolution with Setscreen; it keeps the desktop's (`Getrez`, `old_rez`) and gives it back in `viewer_quit`. Without that a desktop in medium resolution (the usual one on a colour monitor, and Steem's) came back drawn in medium on a low resolution screen: yellow letters, half the width (the author, Fax076). Hatari's EmuTOS starts in low, so `test_esc` sets `old_rez` to 1 and checks $FF8260 after the exit.
- **The VT52 cursor**: leave it as TOS had it. ESC e shows it whatever was before (it sets the hide count to 0), so the old way out (ESC f at start, ESC e at the end) left a blinking cursor on the desktop of TOS 2.06 and EmuTOS (a tester's report on Fax144). The start-up keeps the Line-A word at -$15A (`LINEA_CURSOR_HIDE`: the hide count, ESC f adds one; found the same in TOS 2.06 and EmuTOS 1.4) and `viewer_quit` sends ESC e only when it was 0, else puts the count back. The start-up's messages (memory, machine) come before ESC f and touch nothing. `tests/test_esc.py` (`FAX_TOS_IMAGES` names more TOS images to try, never committed).
- `|` starts a comment in GNU as for m68k. Register names are `%d0`, `%a0`.
- **Word data at an odd address is an address error** (three bombs, TOS ends the program, the game's palette stays on the screen: yellow letters in GEMDOS). A table of words behind a table of bytes needs `.even` between them: `key_hints` (the hint of a locked door) came after the three bytes of `ring_masks`, was even in some builds and odd in others, and the gate of Eolis, which needs the Jack key, crashed the author's game (the build before had it). `tests/test_align.py` reads the listing of the disk configuration and fails on any instruction or `.word`/`.long` at an odd offset, and on a section that may be placed at an odd address; start a new section with `.even`.
- **A numbered local label in a helper put in the middle of a routine captures that routine's references**: `water_frame` (in `draw_enemies`) ended with `1: rts`, and the `blt.w 1b` at the bottom of `draw_enemies` then jumped there: the program ran off into TOS at the first enemy drawn. Give such a helper labels no routine around it uses (66 and up in `enemy.s`).
- More in the Zelda port's `AGENTS.md`; copy what applies.

## 7b. Display decision (the author, 3 Nov 2026, replaces the overscan idea)

A normal 320x200 screen, no overscan. **Changed (the author, 17 Nov 2026: "not all of the screen is shown, so when going up it scrolls"):** the playfield has all 200 lines, a **window of 200 of the 208 lines**, 256 pixels wide, centred, and the HUD stands in the two 32-pixel margins beside it (5c'). The window follows the hero inside the 208 lines with a camera of 0 or 8 lines, only when he would leave it (5d, Camera): camera 0 shows lines 0-199, which is what most TVs showed of the NES (they hid the last 8 lines; the bottom row of blocks is the ground and its top half stays in view), camera 8 shows lines 8-207 when his feet go below line 199 (a pit, a ladder down). Horizontal scrolling between screens and the vertical ones work as in the ROM (256 pixels in 64 frames at 4 pixels). Before this the HUD sat on top (32 lines) over a window of 168 lines with a camera of 0 to 40.

The overscan test (`src/overscan_test.s`, `make overscan`, bottom border opened in Hatari with a timer B interrupt) is shelved. It worked in Hatari and was never tried on the real machine; the notes are kept here in case: timer B (event count, data 199) fires at the end of line 261; write 0 to `$FF820A` at once and 2 about 500 cycles later (Hatari wants 60 Hz on line 262 before cycle 502 and 50 Hz only after it). It is not part of `make check`.
