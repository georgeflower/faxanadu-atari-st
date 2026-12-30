BUILD_DIR := build
SRC_DIR := src
TOOLS_DIR := tools
# Python 3: python3 where it has that name, else python (Windows, MSYS2). PYTHON=... picks another.
PYTHON ?= $(or $(if $(shell command -v python3 2>/dev/null),python3),$(if $(shell command -v python 2>/dev/null),python),python3)

# The m68k GNU binutils: Debian/Ubuntu/WSL call them m68k-linux-gnu-*, Arch (m68k-elf-binutils, AUR) and
# most hand-built cross tools m68k-elf-*. The first one installed is taken; TOOLCHAIN_PREFIX=... picks another.
# Exported, so the Python tools and the tests use the same ones (tools/toolchain.py).
TOOLCHAIN_PREFIX ?= $(or $(if $(shell command -v m68k-linux-gnu-as 2>/dev/null),m68k-linux-gnu-),$(if $(shell command -v m68k-elf-as 2>/dev/null),m68k-elf-),m68k-linux-gnu-)
export TOOLCHAIN_PREFIX
AS := $(TOOLCHAIN_PREFIX)as
LD := $(TOOLCHAIN_PREFIX)ld
OBJCOPY := $(TOOLCHAIN_PREFIX)objcopy
NM := $(TOOLCHAIN_PREFIX)nm

ASFLAGS := -m68000 -I $(SRC_DIR)
LDFLAGS := -T link.ld -nostdlib -e _start

ELF := $(BUILD_DIR)/faxanadu_st.elf
BIN := $(BUILD_DIR)/faxanadu_st.bin
PRG := $(BUILD_DIR)/FAXANADU.PRG
OBJ := $(BUILD_DIR)/faxanadu_st.o
LISTING := $(BUILD_DIR)/faxanadu_st.lst
# Disk images are named Fax###.st, ### = the build number = the number of commits on this branch (git rev-list --count HEAD), three digits.
BUILD_NUMBER := $(shell printf '%03d' $$(git rev-list --count HEAD))

# NTSC=1: the build for the USA ROM (ext/Faxanadu_USA.nes, or ROM_FILE=...), played at the speed of the NTSC NES. The program switches the ST to
# 60 Hz when it starts (a PAL ST too) and puts the old frequency back when it ends, the game and the music make one step a VBL, and the music's pitches
# are converted with the NTSC CPU clock (MUSIC_CLOCK=ntsc). Its disk is "Fax### NTSC.st". Without NTSC=1 it is the Europe ROM at the PAL speed: one step a
# VBL at 50 Hz, and on a 60 Hz display (an NTSC ST, or a PAL ST set to 60 Hz) the game's disk holds every sixth VBL back (HOLD_60HZ), so the game and
# the music keep the PAL speed. HOLD= leaves the hold out (the test builds never have it: they run in Hatari at 60 Hz, one step a VBL).
# MACHINE: the machine the build is for (AGENTS.md 5l). st512 (the default) is the 520 STFM with 512 KB; st1m an ST with 1 MB (MEM1M: every data file is read
# into memory at start-up, no disk access after that but the save), its disk "Fax### 1mb.st"; ste an STE with 1 MB and the blitter (STE, which implies MEM1M),
# "Fax### STE.st"; stblit an ST with 1 MB and a blitter fitted (BLITTER, which implies MEM1M; the STE's blitter code with the ST's colours), "Fax### 1mb blitter.st".
# With NTSC=1 they are "Fax### 1mb NTSC.st", "Fax### STE NTSC.st" and "Fax### 1mb blitter NTSC.st". The program checks at start-up that it has the
# machine and the memory it needs.
# st1m also has HERO_SHIFT: the hero's images are kept shifted for each pixel offset in the memory that is left (src/heroshift.s); not on the STE, which
# draws with its blitter.
empty :=
space := $(empty) $(empty)
MACHINE ?= st512
ifeq ($(MACHINE),st512)
MACHINE_DEFS :=
MACHINE_TAG :=
else ifeq ($(MACHINE),st1m)
MACHINE_DEFS := --defsym MEM1M=1 --defsym HERO_SHIFT=1
MACHINE_TAG := $(space)1mb
else ifeq ($(MACHINE),ste)
# The STE's sprite cache (src/steblit.s) is STE_POOL bytes behind the store. SCROLL_PX: the pixels (and lines) a frame of the scroll between screens:
# 4 (the NES's: 64 frames to the side), 2 or 1.
STE_POOL := 16384
SCROLL_PX ?= 4
ifeq ($(filter $(SCROLL_PX),1 2 4),)
$(error SCROLL_PX=$(SCROLL_PX): 4 (the default), 2 or 1)
endif
MACHINE_DEFS := --defsym STE=1 --defsym STE_POOL_BYTES=$(STE_POOL) --defsym SCROLL_PX=$(SCROLL_PX)
MACHINE_TAG := $(space)STE
STE_ASSETS := --ste
else ifeq ($(MACHINE),stblit)
# An ST with 1 MB and a blitter fitted (BLITTER: a Mega ST, or an STFM made so): the STE build's blitter, sprite cache and scroll, the ST's colours
# and no STE pads. SCROLL_PX as for the STE.
STE_POOL := 16384
SCROLL_PX ?= 4
ifeq ($(filter $(SCROLL_PX),1 2 4),)
$(error SCROLL_PX=$(SCROLL_PX): 4 (the default), 2 or 1)
endif
MACHINE_DEFS := --defsym BLITTER=1 --defsym STE_POOL_BYTES=$(STE_POOL) --defsym SCROLL_PX=$(SCROLL_PX)
MACHINE_TAG := $(space)1mb blitter
else
$(error MACHINE=$(MACHINE): st512 (the default), st1m, stblit or ste)
endif
NTSC ?=
HOLD ?= 1
ifeq ($(NTSC),1)
ROM_FILE ?= ../ext/Faxanadu_USA.nes
REGION := us
MUSIC_CLOCK ?= ntsc
SOUND_REC := build/refnes/sound_us
SPEED_DEFS := --defsym SPEED_NTSC=1
DISK := $(BUILD_DIR)/Fax$(BUILD_NUMBER)$(MACHINE_TAG) NTSC.st
else
ROM_FILE ?= ../ext/Faxanadu_Europe.nes
REGION := eu
MUSIC_CLOCK ?= pal
SOUND_REC := build/refnes/sound
SPEED_DEFS :=
DISK := $(BUILD_DIR)/Fax$(BUILD_NUMBER)$(MACHINE_TAG).st
endif
# The zip of the same build (tools/make_zip.py): the disk's files with the program at the root beside DATA, named like the image with .zip.
ZIP := $(DISK:.st=.zip)

# The last disk's setting: a plain `make` after `make NTSC=1` builds the PAL version (build/obj is the same folder), which the Makefile says.
SPEED_STAMP := build/speed.stamp
MACHINE_STAMP := build/machine.stamp
ifneq ($(filter disk viewerdisk,$(or $(MAKECMDGOALS),disk)),)
ifneq ($(NTSC),1)
ifeq ($(shell cat $(SPEED_STAMP) 2>/dev/null),NTSC=1)
$(warning The last disk was NTSC=1: this one is the PAL version (Europe ROM). For the NTSC one: make NTSC=1)
endif
endif
ifneq ($(shell cat $(MACHINE_STAMP) 2>/dev/null),MACHINE=$(MACHINE))
ifneq ($(wildcard $(MACHINE_STAMP)),)
$(warning The last disk was $(shell cat $(MACHINE_STAMP)): this one is for MACHINE=$(MACHINE))
endif
endif
endif

MAIN_SRC := $(SRC_DIR)/main.s
# main.s .includes the other modules, so one assembler run covers them all.
SOURCES := $(wildcard $(SRC_DIR)/*.s)

# `make` with no target builds the game's disk (below); `make all` builds the start-up check, build/FAXANADU.PRG.
.DEFAULT_GOAL := disk
.PHONY: all disk viewerdisk diskbuild startdisk zip check pcheck clean

all: $(PRG)

$(OBJ): $(SOURCES)
	@mkdir -p $(BUILD_DIR)
	$(AS) $(ASFLAGS) -al=$(LISTING) -o $@ $(MAIN_SRC)

# The reach check runs on every link: a branch that does not reach wraps silently in GNU as and ld.
$(ELF): $(OBJ) link.ld
	$(LD) $(LDFLAGS) -o $@ $(OBJ)
	$(PYTHON) $(TOOLS_DIR)/check_reach.py --nm $(NM) --listing $(LISTING) $@ $(SOURCES)

$(BIN): $(ELF)
	$(OBJCOPY) -O binary $< $@

$(PRG): $(BIN) $(TOOLS_DIR)/make_prg.py
	$(PYTHON) $(TOOLS_DIR)/make_prg.py $< $@

# The game's disk: a 720 KB floppy image for a Gotek, a real drive or an emulator, and the only thing `make` and `make disk` leave in build/: the
# program, its data and what they are made from go to build/obj/ (a viewer build of its own, so the test builds' build/VIEWER.PRG is not touched).
# The program (AUTO\FAXANADU.PRG on the disk, which starts with the title screen) is in AUTO, README.TXT in the root and every other file in DATA
# (make_disk.py --game). Every area (WORLD: all of them, the buildings come with the doors) and every package the doors, edges and temples ask for goes on it.
# `make disk` and `make viewerdisk` are the same thing (viewerdisk is the old name); tests/test_disk.py checks what is on it.
DISK_WORLD := 1,2,3,5,6,7
DISK_DEFS := --defsym MENU=1 --defsym SPLASH=1 --defsym NPCS=1 --defsym NEWGAME=1 --defsym JOYPAD=1 $(if $(filter 1,$(NTSC)),,$(if $(HOLD),--defsym HOLD_60HZ=1))
DISK_OBJ := $(BUILD_DIR)/obj
diskbuild:
	@mkdir -p $(dir $(SPEED_STAMP))
	@printf 'NTSC=%s\n' '$(NTSC)' > $(SPEED_STAMP)
	@printf 'MACHINE=%s\n' '$(MACHINE)' > $(MACHINE_STAMP)
	$(MAKE) --no-print-directory viewer BUILD_DIR=$(DISK_OBJ) ALL=1 WORLD=$(DISK_WORLD) VIEWER_DEFS="$(VIEWER_DEFS) $(DISK_DEFS)" SOUND_REQUIRE=--require
disk viewerdisk: diskbuild
	$(PYTHON) $(TOOLS_DIR)/make_disk.py --game "$(DISK)" $(DISK_OBJ)/VIEWER.PRG disk/README.TXT $(wildcard $(DISK_OBJ)/*.DAT)
	@echo "The disk image: $(DISK)"

# The same game as a .zip, for a machine with a hard disk or a partition instead of a floppy: the archive holds the image's files, read back with
# tools/make_disk.py's read_disk, but with no AUTO folder (a zip is unzipped and run by hand, not booted): FAXANADU.PRG at the root, README.TXT and
# DATA\*.DAT beside it. Unzipped into a folder of its own, run FAXANADU.PRG there: it takes the DATA beside it (data_dirs). Built from the image, so
# the two hold the same bytes.
zip: disk
	$(PYTHON) $(TOOLS_DIR)/make_zip.py "$(ZIP)" "$(DISK)"
	@echo "The zip of the disk's files: $(ZIP)"

# the start-up check (src/main.s, 16 colour bars) on a disk
startdisk: all
	$(PYTHON) $(TOOLS_DIR)/make_disk.py $(BUILD_DIR)/Start$(BUILD_NUMBER).st $(PRG)

# the same tests, run at the same time in copies of the tree (JOBS=n workers, default the number of cores)
pcheck: all
	$(PYTHON) $(TOOLS_DIR)/pcheck.py
	$(PYTHON) $(TOOLS_DIR)/make_prg.py --check $(PRG)

check: all
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py'
	$(PYTHON) $(TOOLS_DIR)/make_prg.py --check $(PRG)

clean:
	rm -rf $(BUILD_DIR)

# The overscan test program (a second PRG from src/overscan_test.s). TB_LINE and TB_NOPS tune the timed writes:
#   make overscan TB_LINE=199 TB_NOPS=0 TB_WAIT=50
TB_LINE ?= 199
TB_NOPS ?= 0
TB_WAIT ?= 50
OVERSCAN_PRG := $(BUILD_DIR)/OVERSCAN.PRG
# make overscan OVERSCAN_DEFS="--defsym AUTOEXIT=100" builds a test program that leaves by itself after 100 frames.
OVERSCAN_DEFS ?=
.PHONY: overscan
overscan:
	@mkdir -p $(BUILD_DIR)
	$(AS) -m68000 --defsym TB_LINE=$(TB_LINE) --defsym TB_NOPS=$(TB_NOPS) --defsym TB_WAIT=$(TB_WAIT) $(OVERSCAN_DEFS) -al=$(BUILD_DIR)/overscan.lst -o $(BUILD_DIR)/overscan.o $(SRC_DIR)/overscan_test.s
	$(LD) $(LDFLAGS) -o $(BUILD_DIR)/overscan.elf $(BUILD_DIR)/overscan.o
	$(OBJCOPY) -O binary $(BUILD_DIR)/overscan.elf $(BUILD_DIR)/overscan.bin
	$(PYTHON) $(TOOLS_DIR)/make_prg.py $(BUILD_DIR)/overscan.bin $(OVERSCAN_PRG)

# The viewer: one screen of the game on the ST, from your ROM (ext/Faxanadu_Europe.nes; with NTSC=1 ext/Faxanadu_USA.nes).
#   make viewer AREA=0 SCREEN=1 CAMERA=0
AREA ?= 0
SCREEN ?= 1
CAMERA ?= 0
# the hero: x,y,armour,shield,weapon,frame,faces-left (default: after the castle door, start equipment)
HERO ?= 144,144,0,255,0,0,1
# the HUD drawn first and the state drawn over it: power,magic,experience,gold,seconds
HUD ?= 16,0,0,0,0
HUD2 ?=
VIEWER_DEFS ?=
# STE_ASSETS=--ste: the asset tools make the STE build's colours (four bits a channel, AGENTS.md 5d'); MACHINE=ste sets it (with --defsym STE=1)
STE_ASSETS ?=
# ALL=1: every screen of the area (scrolling and doors anywhere in it), not only those around SCREEN
ALL ?=
WORLD ?=
GENERATED := $(BUILD_DIR)/generated
VIEWER_PRG := $(BUILD_DIR)/VIEWER.PRG
.PHONY: viewer sound
# The songs and sound effects come from recording the ROM's own sound engine in the headless NES (tools/refnes; node and npm install
# there). Without them a test viewer is built without sound; the disk build stops instead.
# The recordings of each ROM are kept in a folder of their own (SOUND_REC); MUSIC_CLOCK is the NES CPU clock the pitches are converted with.
# The game's disk never goes out silent: diskbuild passes --require, which stops the build when the sounds cannot be made.
SOUND_ARGS = --record $(SOUND_REQUIRE) --rom $(ROM_FILE) --rec $(SOUND_REC) --clock $(MUSIC_CLOCK) --out $(GENERATED)/sound.bin
# MEM1M (MACHINE=st1m, stblit, ste): the room for the data files the start-up reads into memory (src/machine.s, store_load): every .DAT but TOWN.DAT (read once
# into TOS's screen memory as in every build), 18 bytes of name and length and the file (made even) each, and a 0 at the end.
STORE_BYTES = for f in $(GENERATED)/*.DAT; do case $$f in */TOWN.DAT) ;; *) wc -c < $$f ;; esac; done | awk '{ s += 18 + $$1 + $$1 % 2 } END { print s + 2 + $(or $(STE_POOL),0) }'
sound:
	$(PYTHON) $(TOOLS_DIR)/build_sound.py $(SOUND_ARGS)
viewer:
	@mkdir -p $(BUILD_DIR)
	$(PYTHON) $(TOOLS_DIR)/build_sound.py $(SOUND_ARGS)
	rm -f $(GENERATED)/*.DAT
	$(PYTHON) $(TOOLS_DIR)/build_assets.py --rom $(ROM_FILE) --region $(REGION) --area $(AREA) --screen $(SCREEN) --camera $(CAMERA) $(if $(ALL),--all) $(if $(WORLD),--world $(WORLD)) --hero $(HERO) --hud $(HUD) --hud2 '$(HUD2)' $(STE_ASSETS) --out $(GENERATED)
	$(AS) -m68000 -I $(GENERATED) -I $(SRC_DIR) $(VIEWER_DEFS) $(SPEED_DEFS) $(MACHINE_DEFS) $(if $(MACHINE_DEFS),--defsym STORE_BYTES=$$($(STORE_BYTES))) -al=$(BUILD_DIR)/viewer.lst -o $(BUILD_DIR)/viewer.o $(SRC_DIR)/viewer.s
	$(LD) $(LDFLAGS) -o $(BUILD_DIR)/viewer.elf $(BUILD_DIR)/viewer.o
	$(PYTHON) $(TOOLS_DIR)/check_reach.py --nm $(NM) --text-base start --listing $(BUILD_DIR)/viewer.lst $(BUILD_DIR)/viewer.elf $(SRC_DIR)/viewer.s
	$(OBJCOPY) -O binary $(BUILD_DIR)/viewer.elf $(BUILD_DIR)/viewer.bin
	$(PYTHON) $(TOOLS_DIR)/make_prg.py $(BUILD_DIR)/viewer.bin $(VIEWER_PRG) --nm $(NM) --elf $(BUILD_DIR)/viewer.elf --bss-from sound_song
	rm -f $(BUILD_DIR)/*.DAT
	cp $(GENERATED)/*.DAT $(BUILD_DIR)/
