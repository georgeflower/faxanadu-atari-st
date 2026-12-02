"""Catching up (AGENTS.md 5d, "A pass that comes late"; `catch_top`, `catch_skip`, `catch_late` at the start of .text.early in src/viewer.s).

A pass of the main loop that is late (the VBL its picture was meant for has passed when its drawing is done) makes one more update of the game, without a
picture, before it shows its picture, in the time it would have waited for the next VBL; two at most (`CATCH_MAX`). So the game keeps one update a VBL in
the heavy rooms, as the NES does, and the picture comes less often there. Before this a late pass cost the game an update: Shadow Eura's room with the
Deluge ran at 64% of the speed at 50 Hz, Mist screen 38 at half speed at 60 Hz.

In Hatari (each scene its own build, as `tests/test_bossmagic.py` makes them; the 50 Hz runs need the German EmuTOS, `TOS_PAL` or etos512de.img beside
`TOS`; the 60 Hz runs the US one in `TOS`):
- an overloaded scene (a boss room with the Deluge cast again and again, Mist 38 in the NTSC build) has as many updates as VBLs, within `CATCH_MAX`, and
  many of them without a picture, at 50 and at 60 Hz;
- an update without a picture draws nothing: both screens, the boxes to erase in them and `slot_index` are the same at its end as at its start, and the
  game has moved on;
- the input: a press that lasts one VBL is seen in an update without a picture as in any other (one sword stroke a press, none lost and none doubled);
- something that waits and starts in an update without a picture starts as in any pass (a scroll: the screen on show is never drawn into, the scroll
  ends on the next screen with the hero on show; a message from the items' update: afterwards the screens are whole and the hero on show)."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from toolchain import tool as m68k  # noqa: E402  m68k-linux-gnu-*, m68k-elf-* or $TOOLCHAIN_PREFIX

import test_viewer as tv  # noqa: E402

ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"
US_ROM = ROOT.parent / "ext" / "Faxanadu_USA.nes"
CATCH_MAX = 2
GEAR = "2,2,3"                                                  # large shield, chain mail, the long sword (as tests/test_bossmagic.py)
BOSS_DEFS = "--defsym MAGIC=0 --defsym JOYPAD=1 --defsym FLOW=1 --defsym NPCS=1"   # the Deluge, cast with Space (the disk's controls)
EURA = ["ALL=1", "AREA=7", "SCREEN=0", f"HERO=144,144,{GEAR},0,1", "WORLD=1", "HUD=80,80,0,0,0"]
MIST38 = ["ALL=1", "AREA=2", "SCREEN=38", "HERO=16,144,0,255,0,0,1", "WORLD=1", "HUD=80,80,0,0,0"]   # (over a frame of 60 Hz in every pass)
SPACE, ALTERNATE = 0x39, 0x38


def pal_tos() -> Path | None:
    if os.environ.get("TOS_PAL") and Path(os.environ["TOS_PAL"]).is_file():
        return Path(os.environ["TOS_PAL"])
    tos = tv.TOS
    if tos.is_file() and tos.name.startswith("etos") and (tos.parent / (tos.name[:-6] + "de.img")).is_file():
        return tos.parent / (tos.name[:-6] + "de.img")
    return None


def casts(vbls, jumps=()):
    """Space (the Deluge) at each VBL, the stick up (a jump) at each of `jumps`; the hero cannot be hurt."""
    pokes = [(250, "w:hero_invinc", 30000)]
    for v in vbls:
        pokes += [(v, "key", SPACE << 8 | 1), (v + 3, "key", SPACE << 8)]
    for v in jumps:
        pokes += [(v, "joy", 0x01), (v + 6, "joy", 0)]
    return sorted(pokes)


class Run:
    """One build of the viewer and one Hatari run. `pokes` are (VBL, kind, value) as in tests/test_mattock.py (VBLs from the start of the game, the
    hero's data made: tv.START_DELAY is added); `dumps` are (name, condition, start, length): RAM saved to name.bin when the condition holds (a Hatari
    breakpoint: "VBL n" is that VBL, "pc label" the program at a label; " && label+k.b != v" more conditions on the program's bytes)."""

    def __init__(self, make_args, pokes, dumps, last, name, tos):
        import hatari_shot as hs

        subprocess.run(["make", "-C", str(ROOT), "viewer", *make_args], check=True, capture_output=True)
        nm = subprocess.run([m68k("nm"), str(ROOT / "build" / "viewer.elf")], check=True, capture_output=True, text=True).stdout.split("\n")
        self.sym = sym = {line.split()[2]: int(line.split()[0], 16) for line in nm if len(line.split()) == 3}
        image = (ROOT / "build" / "viewer.bin").read_bytes()
        self.work = work = ROOT / "build" / name
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
        prg = ROOT / "build" / "VIEWER.PRG"
        hatari = shutil.which("hatari")
        (work / "c0.ini").write_text(f"savebin {work / 'ram0.bin'} 0 $80000\ncont\n", encoding="utf-8")
        hs.run_hatari(hatari, tos, prg, work, 500, "0", f"b VBL > 499 :once :file {work / 'c0.ini'}\n", None)
        self.base = base = (work / "ram0.bin").read_bytes().find(image[sym["start"]:sym["start"] + 48]) - sym["start"]
        assert base > 0, "the program was not found in RAM"

        def at(text: str) -> int:
            label, _, offset = text.partition("+")
            return base + sym[label] + int(offset or 0)

        script = ""
        for i, (vbl, what, value) in enumerate(pokes):
            if what == "joy":
                text = f"memwrite ${at('input_state') + 259:x} 0x{value:02x}\ncont\n"
            elif what == "key":
                text = f"memwrite ${at('input_state') + 264 + (value >> 8):x} 0x{value & 255:02x}\ncont\n"
            elif what.startswith("w:"):
                text = f"memwrite ${at(what[2:]):x} 0x{(value >> 8) & 255:02x} 0x{value & 255:02x}\ncont\n"
            else:
                raise ValueError(what)
            (work / f"poke{i}.ini").write_text(text, encoding="utf-8")
            script += f"b VBL > {vbl + tv.START_DELAY} :once :file {work / f'poke{i}.ini'}\n"
        for i, (dname, condition, start, length) in enumerate(dumps):
            first, *more = condition.split(" && ")
            kind, _, where = first.partition(" ")
            cond = f"VBL > {int(where) + tv.START_DELAY}" if kind == "VBL" else f"pc = ${at(where):x}"
            for extra in more:
                m = re.match(r"([\w+]+)\.([bwl]) (!|=) (\d+)$", extra)
                cond += f" && (${at(m.group(1)):x}).{m.group(2)} {m.group(3)} {m.group(4)}"
            shifter = "m $ff8200-$ff8210\n" if kind == "VBL" and length == 0x80000 else ""      # (the screen on show: self.bases, in the order of the VBLs)
            (work / f"dump{i}.ini").write_text(f"savebin {work / (dname + '.bin')} {at(start) if start != '0' else 0:#x} {length:#x}\n{shifter}cont\n", encoding="utf-8")
            script += f"b {cond} :once :file {work / f'dump{i}.ini'}\n"
        self.log = hs.run_hatari(hatari, tos, prg, work, last + tv.START_DELAY + 1, "0", script, None)
        self.bases = [(int(m.group(2), 16) << 16) | (int(m.group(4), 16) << 8)
                      for m in re.finditer(r"^00FF8200: ([0-9a-fA-F]{2}) ([0-9a-fA-F]{2}) ([0-9a-fA-F]{2}) ([0-9a-fA-F]{2})", self.log, re.M)]

    def ram(self, name: str) -> bytes | None:
        path = self.work / (name + ".bin")
        return path.read_bytes() if path.is_file() else None

    def long(self, ram: bytes, label: str, offset: int = 0) -> int:
        at = self.base + self.sym[label] + offset
        return int.from_bytes(ram[at:at + 4], "big")

    def word(self, ram: bytes, label: str, offset: int = 0) -> int:
        at = self.base + self.sym[label] + offset
        return int.from_bytes(ram[at:at + 2], "big", signed=True)


@unittest.skipUnless(ROM.is_file() and shutil.which("hatari") and shutil.which(m68k("as")) and shutil.which("ca65") and tv.TOS.is_file(),
                     "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class CatchUpTests(unittest.TestCase):
    COUNTERS = ("frame_count", "upd_count", "pic_count", "skip_count")

    def counted(self, make_args, pokes, first, last, name, tos):
        """VBLs, updates, pictures and updates without a picture from VBL `first` to `last`."""
        dumps = [(f"at{i}", f"VBL {v}", "0", 0x80000) for i, v in enumerate((first, last))]
        run = Run(make_args, pokes, dumps, last, name, tos)
        a, b = run.ram("at0"), run.ram("at1")
        self.assertIsNotNone(a)
        self.assertIsNotNone(b)
        return [run.long(b, c) - run.long(a, c) for c in self.COUNTERS]

    def check_counts(self, counts, wanted_skips):
        vbls, updates, pictures, skips = counts
        self.assertEqual(vbls, 200)
        self.assertLessEqual(abs(updates - vbls), CATCH_MAX, f"{updates} updates in {vbls} VBLs")
        self.assertGreaterEqual(skips, wanted_skips, "updates without a picture: the scene is overloaded")
        self.assertLessEqual(abs(updates - pictures - skips), 1)      # (the counts are read in the middle of a pass)

    @unittest.skipUnless(pal_tos(), "needs a 50 Hz TOS image (TOS_PAL, or etos...de.img beside TOS)")
    def test_shadow_eura_with_the_deluge_keeps_an_update_a_vbl_at_50_hz(self) -> None:
        counts = self.counted(EURA + [f"VIEWER_DEFS={BOSS_DEFS}"], casts(range(300, 500, 25), (338, 388, 438)), 300, 500, "shots_catchup_eura50", pal_tos())
        self.check_counts(counts, 40)

    def test_shadow_eura_with_the_deluge_keeps_an_update_a_vbl_at_60_hz(self) -> None:
        counts = self.counted(EURA + [f"VIEWER_DEFS={BOSS_DEFS}"], casts(range(300, 500, 25), (338, 388, 438)), 300, 500, "shots_catchup_eura60", tv.TOS)
        self.check_counts(counts, 60)

    @unittest.skipUnless(US_ROM.is_file(), "needs the USA ROM (ext/Faxanadu_USA.nes)")
    def test_mist_38_in_the_ntsc_build_keeps_an_update_a_vbl(self) -> None:
        # (every pass of this screen is over a frame of 60 Hz: it ran at half speed, 30 updates a second)
        counts = self.counted(["NTSC=1", *MIST38], [], 300, 500,
                              "shots_catchup_mist38", tv.TOS)
        self.check_counts(counts, 80)

    def test_an_update_without_a_picture_draws_nothing(self) -> None:
        dumps = []
        for n in range(4, 12):                              # the 4th to the 11th update without a picture: at its start and at its end
            dumps.append((f"start{n}", f"pc catch_top && catching.b ! 0 && skip_count+3.b = {n}", "0", 0x80000))
            dumps.append((f"end{n}", f"pc catch_late && catching.b ! 0 && skip_count+3.b = {n}", "0", 0x80000))
        run = Run(EURA + [f"VIEWER_DEFS={BOSS_DEFS}"], casts(range(300, 450, 25), (338,)), dumps, 460, "shots_catchup_nodraw", tv.TOS)
        seen = 0
        for n in range(4, 12):
            a, b = run.ram(f"start{n}"), run.ram(f"end{n}")
            if a is None or b is None:
                continue                                    # (an update in which something waited goes on as an ordinary pass)
            seen += 1
            with self.subTest(update=n):
                for screen in ("buf_a", "buf_b"):
                    at = run.long(a, screen)
                    self.assertEqual(run.long(b, screen), at)
                    self.assertTrue(a[at:at + 32000] == b[at:at + 32000], f"{screen} was drawn into")
                for label, size in (("rect_slots", 32), ("enemy_rects", 128), ("slot_index", 2)):
                    at = run.base + run.sym[label]
                    self.assertEqual(a[at:at + size], b[at:at + size], label)
                self.assertEqual(run.long(b, "upd_count"), run.long(a, "upd_count") + 1, "one update")
                self.assertEqual(run.long(b, "pic_count"), run.long(a, "pic_count"), "no picture")
                at = run.base + run.sym["enemies"]
                self.assertNotEqual((a[at:at + 240], run.word(a, "hero_x"), run.word(a, "hero_y")), (b[at:at + 240], run.word(b, "hero_x"), run.word(b, "hero_y")),
                                    "the game moved on")
        self.assertGreaterEqual(seen, 6)

    def test_a_press_of_one_vbl_is_one_sword_stroke(self) -> None:
        # Mist 38 at 60 Hz: many passes are late, so many updates have no picture. Alternate (B, the sword) is down for one VBL, then for four, ten
        # presses; the hero's flags (hero_x + 18) are read at every VBL. Some presses fall into an update without a picture; each must be one stroke:
        # none lost, none twice. (Before, a pass took two VBLs and a press of one VBL between its polls was lost.)
        presses = [(310 + 24 * k, 1 if k % 2 == 0 else 4) for k in range(10)]
        pokes = [(250, "w:hero_invinc", 30000)]
        for v, length in presses:
            pokes += [(v, "key", ALTERNATE << 8 | 1), (v + length, "key", ALTERNATE << 8)]
        dumps = [(f"v{v}", f"VBL {v}", "hero_x", 64) for v in range(305, 560)]
        dumps += [(f"c{v}", f"VBL {v}", "skip_count", 4) for v in (305, 559)]
        run = Run(MIST38, sorted(pokes), dumps, 560, "shots_catchup_press", tv.TOS)
        attacking = [run.ram(f"v{v}")[19] & 0x80 != 0 for v in range(305, 560)]        # (Player_Flags bit 7, the low byte of hero_air: attacking)
        strokes = [305 + i for i in range(1, len(attacking)) if attacking[i] and not attacking[i - 1]]
        self.assertEqual(len(strokes), len(presses), f"strokes began at VBLs {strokes}")
        for (v, _), s in zip(presses, strokes):
            self.assertLessEqual(v, s)
            self.assertLess(s, v + 6, f"the press at VBL {v}")
        skips = int.from_bytes(run.ram("c559"), "big") - int.from_bytes(run.ram("c305"), "big")
        self.assertGreater(skips, 30, "updates without a picture")

    def test_a_scroll_that_starts_in_an_update_without_a_picture_starts_cleanly(self) -> None:
        # Mist 38 at 60 Hz; the stick right from VBL 300 walks him off the right side to screen 39. From places a pixel apart the step that runs him off
        # falls into one kind of update or the other. In every VBL the screen on show is not drawn into until the next VBL; at the end he is on screen 39
        # and on show where the last picture drew him.
        import faxanadu_maps as fm
        import faxanadu_rom as fr
        import hatari_shot as hs
        import st_convert as sc

        rom = fr.Rom(ROM)
        pal = fm.area(rom, 2).palette_index
        plan = sc.plan_for_set(rom, pal)
        started_in_catch = 0
        window = list(range(320, 450))                      # (he runs off at about VBL 345; the scroll is over at about 430)
        for x in (210, 211, 212, 213):
            with self.subTest(x=x):
                dumps = [("scroll", "pc scroll_wait && catching.b ! 0", "catching", 2)]
                dumps += [(f"v{v}", f"VBL {v}", "0", 0x80000) for v in window]
                run = Run(["ALL=1", "AREA=2", "SCREEN=38", f"HERO={x},144,0,255,0,0,1", "WORLD=1", "HUD=80,80,0,0,0"],
                          [(250, "w:hero_invinc", 30000), (300, "joy", 0x08)], dumps, window[-1] + 1, "shots_catchup_scroll", tv.TOS)
                started_in_catch += run.ram("scroll") is not None
                rams = [run.ram(f"v{v}") for v in window]
                self.assertEqual(len(run.bases), len(window))
                drawn = []
                for n in range(len(window) - 1):
                    rows, after = hs.decode_screen(rams[n], run.bases[n]), hs.decode_screen(rams[n + 1], run.bases[n])
                    if any(after[y][x0] != rows[y][x0] for y in range(sc.ST_TOP, 200) for x0 in range(sc.ST_LEFT, sc.ST_LEFT + 256)):
                        drawn.append(window[n])
                self.assertEqual(drawn, [], "VBLs in which the screen on show was drawn into")
                end = rams[-1]
                self.assertEqual(run.word(end, "cur_screen"), 39, "the scroll ended on screen 39")
                done = [n for n in range(len(window)) if run.bases[n] == run.long(rams[n], "buf_b" if run.word(rams[n], "slot_index") == 0 else "buf_a")]
                self.assertTrue(done)
                n = done[-1]                                # the last VBL at which a pass was done: its picture holds the hero as pic_hero says
                rows, ram = hs.decode_screen(rams[n], run.bases[n]), rams[n]
                camera = run.word(ram, "pic_hero", 8)
                layer = sc.hero_layer(rom, sc.Hero(run.word(ram, "pic_hero"), run.word(ram, "pic_hero", 2), 0, 255, 0, run.word(ram, "pic_hero", 6),
                                                   bool(run.word(ram, "pic_hero", 4))), pal, plan)
                pixels = [(px, line + sc.SPRITE_DY - camera) for (px, line) in layer
                          if sc.ST_TOP <= line + sc.SPRITE_DY - camera < 200 and sc.ST_LEFT <= px < sc.ST_LEFT + 256]
                self.assertGreater(len(pixels), 100)
                present = [(px, py) for px, py in pixels if rows[py][px] == layer[(px, py - sc.SPRITE_DY + camera)]]
                self.assertGreaterEqual(len(present), 80, "the hero is on show")      # (on screen 39 he walks behind the background in part: about half of him)
        self.assertGreaterEqual(started_in_catch, 1, "a scroll that started in an update without a picture")

    def test_a_message_from_an_update_without_a_picture_leaves_the_screens_whole(self) -> None:
        # Mist 38 at 60 Hz with the Hour Glass running out: its message comes from items_tick, the update of the items, so in an update without a picture it
        # comes after the update has erased nothing (catch_waited then erases, and the main loop draws the pass). item_ticks is set so that the message
        # comes 1 to 4 updates later, in one kind of update or the other; Return closes it. Afterwards the screen on show is never drawn into and holds the hero.
        import hatari_shot as hs
        import faxanadu_maps as fm
        import faxanadu_rom as fr
        import st_convert as sc

        rom = fr.Rom(ROM)
        pal = fm.area(rom, 2).palette_index
        plan = sc.plan_for_set(rom, pal)
        RETURN = 0x1C
        in_catch = 0
        window = list(range(350, 390))
        for j in range(4):
            with self.subTest(ticks=63 - j):
                dumps = [("box", "pc message_box && catching.b ! 0", "catching", 2)]
                dumps += [(f"v{v}", f"VBL {v}", "0", 0x80000) for v in window]
                pokes = [(250, "w:hero_invinc", 30000), (300, "w:hourglass", 0), (300, "w:item_ticks", 63 - j),
                         (330, "key", RETURN << 8 | 1), (334, "key", RETURN << 8)]
                run = Run(MIST38, pokes, dumps, window[-1] + 1, "shots_catchup_box", tv.TOS)
                in_catch += run.ram("box") is not None
                rams = [run.ram(f"v{v}") for v in window]
                self.assertEqual(run.word(rams[0], "hourglass"), -1, "the Hour Glass ran out")
                drawn = []
                for n in range(len(window) - 1):
                    rows, after = hs.decode_screen(rams[n], run.bases[n]), hs.decode_screen(rams[n + 1], run.bases[n])
                    if any(after[y][x0] != rows[y][x0] for y in range(sc.ST_TOP, 200) for x0 in range(sc.ST_LEFT, sc.ST_LEFT + 256)):
                        drawn.append(window[n])
                self.assertEqual(drawn, [], "VBLs in which the screen on show was drawn into")
                done = [n for n in range(len(window)) if run.bases[n] == run.long(rams[n], "buf_b" if run.word(rams[n], "slot_index") == 0 else "buf_a")]
                self.assertTrue(done)
                for n in done[-3:]:
                    rows, ram = hs.decode_screen(rams[n], run.bases[n]), rams[n]
                    camera = run.word(ram, "pic_hero", 8)
                    layer = sc.hero_layer(rom, sc.Hero(run.word(ram, "pic_hero"), run.word(ram, "pic_hero", 2), 0, 255, 0, run.word(ram, "pic_hero", 6),
                                                       bool(run.word(ram, "pic_hero", 4))), pal, plan)
                    pixels = [(px, line + sc.SPRITE_DY - camera) for (px, line) in layer
                              if sc.ST_TOP <= line + sc.SPRITE_DY - camera < 200 and sc.ST_LEFT <= px < sc.ST_LEFT + 256]
                    missing = [(px, py) for px, py in pixels if rows[py][px] != layer[(px, py - sc.SPRITE_DY + camera)]]
                    self.assertEqual(len(pixels), 270)
                    self.assertLessEqual(len(missing), 70, f"VBL {window[n]}: {len(missing)} of the hero's pixels are not on the screen")   # (70 are behind the background at 16,144, with or without the catch-up)
        self.assertGreaterEqual(in_catch, 1, "a message that came in an update without a picture")

if __name__ == "__main__":
    unittest.main()
