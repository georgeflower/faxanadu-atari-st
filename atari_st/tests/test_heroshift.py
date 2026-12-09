"""The hero's images shifted in advance (`src/heroshift.s`, HERO_SHIFT: the 1 MB ST build, `make MACHINE=st1m`; AGENTS.md 5l, PLAN.md H3).

The picture must be the old blitter's (`en_blit`, `bh_tile`) in every case. In Hatari (`--machine st --memsize 1024`) the hero is put at one place after
another (his x, y, the way he faces, the body frame and what he wears are poked into the program, built with NO_PHYSICS so that he stays) and the screen on
show is read each time:

- every pixel offset 0 to 15 in both directions and in every body frame, with a sword and a shield, then in other equipment (hero_sync makes the images
  again and empties the slots);
- at the window's left and right edges (tiles that start outside the playfield are not drawn, the right margin is put back) and cut at the top;
- walking through the pillar of Eolis screen 4, where halves of his parts are behind the background;
- the same steps as the street on Mist screen 38, where nearly every block is fog: his pairs behind the background are drawn from the slots with the
  window of the background's masks (hs_behind; on a byte boundary from the images, hs_behind0), single tiles behind go the old way (bh_tile).

Each picture is compared with the 512 KB build's at the same step (the old blitter) and, where the converter's model holds (it cuts pixel by pixel at the
left edge, the program leaves out a tile that starts left of the playfield), with `st_convert.expected_screen`. The same steps run once more with eight slots
(`HS_SLOTS=8`), so that every cell takes a slot from another. The scenes of `tests/test_behind.py` (the converter's picture with the pixels behind the
pillar dropped) and the cut hero of `tests/test_viewer.py` run on the 1 MB machine as well."""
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

import test_behind as tb  # noqa: E402
import test_viewer as tv  # noqa: E402
from toolchain import tool as m68k  # noqa: E402  (m68k-linux-gnu-*, m68k-elf-* or $TOOLCHAIN_PREFIX)

NEEDS = tv.ROM.is_file() and shutil.which("hatari") and shutil.which(m68k("as")) and shutil.which("ca65") and tv.TOS.is_file()
FIRST = 420                # the first poke (the frame loop runs by then on both machines)
STEP = 6                   # VBLs from a poke to its capture, and to the next poke
SYNC = 40                  # the same after a change of equipment (hero_sync makes the images again)
INV_ARMOUR, INV_SHIELD = 34, 35
FIELDS = {"x": "hero_x", "y": "hero_y", "flip": "hero_flip", "frame": "hero_frame", "weapon": "hero_weapon"}


def steps_of(places, gear=None):
    """[(pokes, wait)] for (x, flip, frame) places, the first with a change of equipment when `gear` is (armour, shield, weapon)."""
    out = []
    for n, (x, flip, frame) in enumerate(places):
        pokes = {"x": x, "flip": flip, "frame": frame}
        if gear and n == 0:
            pokes.update(armour=gear[0], shield=gear[1], weapon=gear[2])
        out.append((pokes, SYNC if gear and n == 0 else STEP))
    return out


@unittest.skipUnless(NEEDS, "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class HeroShiftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import faxanadu_rom as fr

        cls.rom = fr.Rom(tv.ROM)

    def play(self, make_args: list[str], machine: str, steps, first_pokes, name: str, keep: bool = False):
        """Builds the viewer for `machine`, runs it once in Hatari, pokes each step's values (and `first_pokes`: (symbol + offset, byte) at FIRST - 10) and
        captures after the step's wait: [(rows, word)], word(name) a word of the program by its symbol, word.long(name) a long."""
        import hatari_shot as hs

        args = [*make_args] + ([f"MACHINE={machine}"] if machine != "st512" else [])
        subprocess.run(["make", "-C", str(ROOT), "viewer", *args], check=True, capture_output=True)
        nm = subprocess.run([m68k("nm"), str(ROOT / "build" / "viewer.elf")], check=True, capture_output=True, text=True).stdout.split("\n")
        sym = {line.split()[2]: int(line.split()[0], 16) for line in nm if len(line.split()) == 3}
        image = (ROOT / "build" / "viewer.bin").read_bytes()
        work = ROOT / "build" / name
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
        prg = ROOT / "build" / "VIEWER.PRG"
        hatari = shutil.which("hatari")
        (work / "c0.ini").write_text(f"savebin {work / 'ram0.bin'} 0 $80000\ncont\n", encoding="utf-8")
        hs.run_hatari(hatari, tv.TOS, prg, work, 400, "0", f"b VBL > 399 :once :file {work / 'c0.ini'}\n", None, machine=machine)
        base = (work / "ram0.bin").read_bytes().find(image[sym["start"]:sym["start"] + 48]) - sym["start"]
        self.assertGreater(base, 0)

        def write(symbol: str, offset: int, value: int, size: int) -> str:
            data = " ".join(f"0x{b:02x}" for b in value.to_bytes(size, "big"))
            return f"memwrite ${base + sym[symbol] + offset:x} {data}\n"

        script = ""
        text = "".join(write(s, o, v, 1) for s, o, v in first_pokes)
        (work / "first.ini").write_text(text + "cont\n", encoding="utf-8")
        script += f"b VBL > {FIRST - 10} :once :file {work / 'first.ini'}\n"
        vbl = FIRST
        for i, (pokes, wait) in enumerate(steps):
            text = ""
            for key, value in pokes.items():
                if key == "armour":
                    text += write("inv", INV_ARMOUR, value, 1)
                elif key == "shield":
                    text += write("inv", INV_SHIELD, value, 1)
                else:
                    text += write(FIELDS[key], 0, value, 2)
            (work / f"poke{i}.ini").write_text(text + "cont\n", encoding="utf-8")
            (work / f"cap{i}.ini").write_text(f"savebin {work / f'ram{i + 1}.bin'} 0 $80000\nm $ff8200-$ff8260\ncont\n", encoding="utf-8")
            script += f"b VBL > {vbl} :once :file {work / f'poke{i}.ini'}\n"
            vbl += wait
            script += f"b VBL > {vbl - 1} :once :file {work / f'cap{i}.ini'}\n"
        log = hs.run_hatari(hatari, tv.TOS, prg, work, vbl + 1, "0", script, None, machine=machine)
        bases = [(int(m.group(2), 16) << 16) | (int(m.group(4), 16) << 8)
                 for m in re.finditer(r"^00FF8200: ([0-9a-fA-F]{2}) ([0-9a-fA-F]{2}) ([0-9a-fA-F]{2}) ([0-9a-fA-F]{2})", log, re.M)]
        self.assertEqual(len(bases), len(steps), "every capture was made")
        out = []
        for i in range(len(steps)):
            path = work / f"ram{i + 1}.bin"
            ram = path.read_bytes()
            path.unlink()
            if keep:
                self.last_ram = ram

            def word(name: str, ram=ram) -> int:
                return int.from_bytes(ram[base + sym[name]:base + sym[name] + 2], "big", signed=True)
            word.long = lambda name, ram=ram: int.from_bytes(ram[base + sym[name]:base + sym[name] + 4], "big")
            word.has = lambda name: name in sym
            word.at = lambda name: base + sym[name]
            out.append((hs.decode_screen(ram, bases[i]), word))
        return out

    def both(self, make_args, defs, steps, first_pokes, name, slots=""):
        """The steps on the 1 MB ST build (with `slots`: HS_SLOTS) and on the 512 KB build; every picture of the first is the second's. Returns the 1 MB captures."""
        new = self.play([*make_args, f"VIEWER_DEFS={defs}{' --defsym HS_SLOTS=' + slots if slots else ''}"], "st1m", steps, first_pokes, name)
        old = self.play([*make_args, f"VIEWER_DEFS={defs}"], "st512", steps, first_pokes, name + "_512")
        self.assertTrue(new[0][1].has("hs_part"), "the 1 MB ST build has the shifted images")
        self.assertFalse(old[0][1].has("hs_part"), "the 512 KB build has not")
        for n, ((rows, word), (ref, ref_word)) in enumerate(zip(new, old)):
            pokes = steps[n][0]
            for key in ("x", "flip", "frame"):
                self.assertEqual(word(FIELDS[key]), pokes[key], f"step {n}: {key} stays as poked")
                self.assertEqual(ref_word(FIELDS[key]), pokes[key], f"step {n}: {key} stays as poked (512 KB)")
            bad = [(x, y) for y in range(200) for x in range(320) if rows[y][x] != ref[y][x]]
            self.assertEqual(bad[:5], [], f"step {n} {pokes}: {len(bad)} pixels differ from the 512 KB build's picture")
        return new

    def slots_used(self, word) -> tuple[int, int]:
        """(slots that hold a cell or held one, all slots)."""
        first = word.long("hs_slots") + 2
        return (word.long("hs_free") - first) // 198, (word.long("hs_end") - first) // 198

    def against_the_converter(self, shots, steps, area: int, screen: int, gear, y: int = 144) -> int:
        """Each capture whose hero is all inside the playfield is the converter's picture; returns how many were compared."""
        import st_convert as sc

        compared = 0
        state = dict(hp=16, mp=0, experience=0, gold=0, seconds=0)
        for n, (rows, word) in enumerate(shots):
            pokes = steps[n][0]
            if "armour" in pokes:
                gear = (pokes["armour"], pokes["shield"], pokes["weapon"])
            if pokes["frame"] == 7:
                continue                                    # (climbing: the picture is mirrored by the tick, not by the way he faces)
            if not 24 <= pokes["x"] <= 215:
                continue                                    # (a tile may start outside the playfield: the program leaves it out whole, the model cuts or wraps it)
            hero = sc.Hero(pokes["x"], word("hero_y"), *gear, pokes["frame"], bool(pokes["flip"]))
            expected = sc.expected_screen(self.rom, area, screen, word("camera"), state=state, hero=hero)
            bad = [(x, y) for y in range(200) for x in range(320) if rows[y][x] != expected[y][x]]
            self.assertEqual(bad[:5], [], f"step {n} {pokes}: {len(bad)} pixels differ from the converter's picture")
            compared += 1
        return compared

    GEAR = (2, 2, 3)

    def street_steps(self):
        """Eolis screen 1: all 16 offsets, both ways, every frame; other equipment; the left and the right edge; the top."""
        steps = steps_of([(100 + k, flip, (k + 3 * flip) % 8) for flip in (0, 1) for k in range(16)])
        steps += steps_of([(100 + k, flip, f) for k, flip, f in ((3, 0, 4), (5, 1, 5), (6, 0, 6), (7, 1, 6), (9, 0, 3), (12, 1, 0), (14, 0, 1), (15, 1, 2), (1, 1, 4), (2, 0, 5))])
        for gear in ((0, 255, 0), (1, 1, 1), (3, 0, 2), (0, 255, 255), (3, 2, 3)):
            steps += steps_of([(130 + 5 * k, k & 1, (0, 6, 5, 3, 1, 6)[k]) for k in range(6)], gear)
        steps += steps_of([(x, flip, 6 if x & 1 else 0) for flip in (0, 1) for x in (0, 1, 3, 6, 9, 13, 17, 21, 23, 26)])
        steps += steps_of([(x, flip, 6 if x & 1 else 0) for flip in (0, 1) for x in (225, 229, 233, 236, 239, 240, 241, 243, 246, 250, 253, 255)])
        for y in (2, 5, 9, 144):                            # (the camera stays: at 2, 5 and 9 his head is above the window's top)
            steps += [(dict(x=77 + y, flip=y & 1, frame=0, y=y), STEP), (dict(x=83 + y, flip=1 - (y & 1), frame=6), STEP)]
        return steps

    def street(self, slots: str, name: str):
        steps = self.street_steps()
        args = ["AREA=0", "SCREEN=1", "CAMERA=8", f"HERO=100,144,{self.GEAR[0]},{self.GEAR[1]},{self.GEAR[2]},0,0", "HUD=16,0,0,0,0"]
        shots = self.both(args, "--defsym NO_PHYSICS=1", steps, [], name, slots)
        compared = self.against_the_converter(shots, steps, 0, 1, self.GEAR)
        self.assertGreater(compared, 70)
        return shots

    def test_every_offset_way_frame_and_equipment_and_the_edges_draw_the_old_blitters_picture(self) -> None:
        shots = self.street("", "shots_heroshift")
        used, slots = self.slots_used(shots[-1][1])
        self.assertEqual(slots, 648, "a small build has room for every slot")
        self.assertGreater(used, 20, "the last equipment's cells are kept")
        used, _ = self.slots_used(shots[41][1])
        self.assertGreater(used, 100, "the first equipment's cells at every offset are kept")
        used, _ = self.slots_used(shots[42][1])
        self.assertLess(used, 12, "other equipment: the slots were emptied")

    def test_with_eight_slots_every_cell_takes_a_slot_from_another_and_the_picture_is_the_same(self) -> None:
        shots = self.street("8", "shots_heroshift_8")
        self.assertEqual(self.slots_used(shots[-1][1]), (8, 8))
        self.assertEqual(self.slots_used(shots[3][1]), (8, 8), "all eight are in use after a few steps")

    def test_walking_through_the_pillar_the_parts_behind_it_and_in_front_of_it_are_the_old_blitters(self) -> None:
        """Eolis screen 4 (the pillar at x 176 to 207), the Zozuras taken away: every x from 158 to 213 facing one way and from 213 back the other, in the
        frames of a walk and of a swing (the arm piece, the sword and the shield are behind by their own places)."""
        places = [(x, 0, (0, 5, 6, 1)[x % 4]) for x in range(158, 214)] + [(x, 1, (6, 2, 5, 3)[x % 4]) for x in range(213, 157, -1)]
        steps = steps_of(places)
        args = ["ALL=1", "AREA=0", "SCREEN=4", "WORLD=1", "CAMERA=8", "HERO=150,144,0,0,1,0,0", "HUD=16,0,0,0,0"]
        gone = [("enemies", 180, 255), ("enemies", 210, 255)]
        for slots, name in (("", "shots_heroshift_pillar"), ("8", "shots_heroshift_pillar_8")):
            with self.subTest(slots=slots):
                shots = self.both(args, "--defsym NO_PHYSICS=1", steps, gone, name, slots)
                self.assertGreater(self.slots_used(shots[-1][1])[0], 7)
        import behind
        import faxanadu_maps as fm

        hidden = sum(1 for x, _, _ in places if behind.halves(self.rom, fm.area(self.rom, 0), 4, x, 144))
        self.assertGreater(hidden, 60, "places with a half of his body behind the pillar")

    def mist(self, slots: str, name: str):
        """Mist screen 38, where nearly every block is fog (property 4): the steps of the street (every offset, way, frame and equipment, the edges, cut at
        the top), the enemies taken away. His parts are behind the background nearly everywhere, and those are drawn from the slots too (hs_behind)."""
        steps = self.street_steps()
        args = ["ALL=1", "AREA=2", "SCREEN=38", "WORLD=1", "CAMERA=8", f"HERO=100,144,{self.GEAR[0]},{self.GEAR[1]},{self.GEAR[2]},0,0", "HUD=16,0,0,0,0"]
        gone = [("enemies", 30 * i, 255) for i in range(8)]
        shots = self.both(args, "--defsym NO_PHYSICS=1", steps, gone, name, slots)
        import behind
        import faxanadu_maps as fm

        hidden = sum(1 for pokes, _ in steps if behind.halves(self.rom, fm.area(self.rom, 2), 38, pokes["x"], 144))
        self.assertGreater(hidden, 100, "places with his body behind the fog")
        return shots

    def test_behind_the_fog_of_mist_38_every_offset_way_frame_and_equipment_draw_the_old_blitters_picture(self) -> None:
        shots = self.mist("", "shots_heroshift_mist")
        used, _ = self.slots_used(shots[41][1])
        self.assertGreater(used, 60, "the pairs behind the fog are kept in the slots as well (a single tile behind goes the old way)")

    def test_behind_the_fog_with_eight_slots(self) -> None:
        shots = self.mist("8", "shots_heroshift_mist_8")
        self.assertEqual(self.slots_used(shots[-1][1]), (8, 8))


    def test_a_package_from_the_store_is_attached_unharmed(self) -> None:
        """store_package (src/machine.s) cleared pkg_result through a6 after pkg_attach, whose behind_expand does not keep a6: in a package with masks to
        make (Mist) the 0 went into the package, in the build of Ripasheiku's room into the table of the enemies' poses, and the fight ended in an address
        error. The 1 MB ST build sets a6 again: the poses, kinds and scripts in memory are the file's."""
        import lz

        args = ["ALL=1", "AREA=2", "SCREEN=51", "WORLD=1", "HERO=43,128,2,2,3,0,1", "HUD=80,80,0,0,0", "VIEWER_DEFS=--defsym MAGIC=0 --defsym JOYPAD=1 --defsym FLOW=1 --defsym NPCS=1"]      # (tests/test_bossmagic.py's build)
        shots = self.play(args, "st1m", steps_of([(43, 1, 0)]), [], "shots_heroshift_store", keep=True)
        word, ram = shots[0][1], self.last_ram
        packed = (ROOT / "build" / f"A2P{word('cur_pal'):02d}.DAT").read_bytes()
        package = lz.unpack(packed)
        at = lambda part: int.from_bytes(package[part:part + 4], "big")
        start = word.long("pkg_buf")
        self.assertEqual(word.long("pkg_ptr") - start, at(0), "the parts' addresses are the file's offsets from pkg_buf")
        made = (36, 40, 56, 60, 80, 96)                     # (the HUD's tiles, the spells', the enemies' images and the masks are changed or made by the program)
        for part in range(0, 104, 4):
            first, last = at(part), at(part + 4) if part < 100 else len(package)
            if part not in made:
                self.assertEqual(ram[start + first:start + last], package[first:last], f"the package part at {part} in memory")
        self.assertEqual(word.long("pkg_result"), 0)


@unittest.skipUnless(NEEDS, "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class OldScenesOnTheOneMegabyteStTests(unittest.TestCase):
    """Scenes of test_behind.py and test_viewer.py against the converter's picture, built and run for the 1 MB ST (MACHINE and FAX_MACHINE in the environment
    are what the Makefile and `hatari_shot` take when a scene names no machine)."""

    def setUp(self) -> None:
        self.before = {k: os.environ.get(k) for k in ("MACHINE", "FAX_MACHINE")}
        os.environ.update(MACHINE="st1m", FAX_MACHINE="st1m")

    def tearDown(self) -> None:
        for key, value in self.before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    scene = tb.BehindOnTheStTests.scene
    hero_parts_at = staticmethod(tb.BehindOnTheStTests.hero_parts_at)
    check = tv.ViewerTests.check
    run_viewer = tv.ViewerTests.run_viewer

    def test_the_hero_and_a_zozura_behind_the_pillar(self) -> None:
        self.assertEqual(self.scene(184, 200), [3, 1])
        self.assertEqual(self.scene(200, 180), [1, 3])

    def test_the_arm_piece_the_weapon_and_the_shield_behind_the_pillar_by_their_own_places(self) -> None:
        for hero_x, flip, frame, shield, weapon, vbl in ((150, 1, 6, 0, 1, 214), (168, 0, 6, 1, 2, 214), (184, 1, 6, 0, 1, 214)):
            halves = self.scene(hero_x, None, shield, weapon, frame, flip, vbl, 10)
            self.assertGreater(len(set(halves)), 1, halves)

    def test_the_hero_cut_at_the_top_at_the_bottom_and_at_the_right_edge(self) -> None:
        self.check(0, 1, 8, "147,4,1,1,1,0,1")
        self.check(0, 1, 0, "149,170,3,3,3,0,0")
        self.check(0, 1, 0, "239,144,2,2,3,0,1", hud="35,13,4242,1234567,7")
        self.check(0, 1, 8, "236,170,1,1,1,1,1", hud="80,80,65535,16777215,99")


if __name__ == "__main__":
    unittest.main()
