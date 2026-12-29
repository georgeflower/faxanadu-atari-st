"""The STE build's colours (AGENTS.md 5d'): four bits a channel, the nearest STE colour to each NES colour of the jsnes table, the STE's nibble order, and the fades
on four-bit values. The conversion is checked on its own; the 68000's fade (src/ste.s) on machine68k against the model; and STE builds in Hatari (--machine ste)
against the converter's STE pictures: Eolis screen 1 with the HUD and the hero, the title, the King's room with his portrait, and the fades of a door and of a death.

The Hatari tests reuse the other tests' scenarios: `ste_mode` makes every `make viewer` of them an STE build (MACHINE=ste: --defsym STE=1, STE_ASSETS=--ste), every
Hatari run an STE with 1 MB (machine="ste") and the converter STE's (st_convert.set_ste), and puts all of that back afterwards.
"""
from __future__ import annotations

import contextlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
from toolchain import tool as m68k  # noqa: E402  m68k-linux-gnu-*, m68k-elf-* or $TOOLCHAIN_PREFIX

import st_convert as sc  # noqa: E402
from nes_palette import NES_RGB, NES_RGB_ST  # noqa: E402

ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"


@contextlib.contextmanager
def ste_mode(machine: str = "ste"):
    """The STE build for every `make ... viewer` (subprocess.run), the STE for every Hatari run (hatari_shot.run_hatari), the STE's colours in the converter.
    `machine` "stblit": the same for the ST with a blitter (MACHINE=stblit, Hatari's ST with its blitter on), in the ST's colours."""
    import hatari_shot as hs

    real_run, real_hatari = subprocess.run, hs.run_hatari

    def run(command, *args, **kwargs):
        if isinstance(command, list) and command[:1] == ["make"] and "viewer" in command:
            command = [*command, f"MACHINE={machine}"]                    # (--defsym STE=1, STE_ASSETS=--ste and the rest of the STE build, AGENTS.md 5l)
        return real_run(command, *args, **kwargs)

    def hatari(*args, **kwargs):
        kwargs["machine"] = machine                                   # (also over run_scenario's own machine, which is st512 by default)
        return real_hatari(*args, **kwargs)

    subprocess.run, hs.run_hatari = run, hatari
    sc.set_ste(machine == "ste")
    try:
        yield
    finally:
        subprocess.run, hs.run_hatari = real_run, real_hatari
        sc.set_ste(False)


class ConversionTests(unittest.TestCase):
    def tearDown(self) -> None:
        sc.set_ste(False)

    def test_a_channel_goes_to_the_nearest_of_the_sixteen_levels(self) -> None:
        for v in range(256):
            want = min(range(16), key=lambda k: (abs(v - 17 * k), k))
            self.assertEqual(sc.ste_level(v), want, v)

    def test_every_nes_colour_is_the_nearest_ste_colour_of_all_4096(self) -> None:
        """Nearest by st_convert.colour_distance (CIELAB, the hue weighted) to the colour FCEUX's table gives it, of all 4096 (the ST: of its 512)."""
        for ste, top in ((True, 15), (False, 7)):
            sc.set_ste(ste)
            grid = [((r, g, b), sc._lab(sc.level_rgb((r, g, b)))) for r in range(top + 1) for g in range(top + 1) for b in range(top + 1)]
            for n in range(0, 64, 5):
                want = sc._lab(NES_RGB_ST[n])
                best = min(grid, key=lambda e: sc.colour_distance(want, e[1]))[0]
                self.assertEqual(sc.st_rgb(n), best, f"NES colour {n:#04x}")
            self.assertEqual(sc.st_rgb(0x0F), (0, 0, 0))
            self.assertEqual(sc.st_rgb(0x30), (top,) * 3)

    def test_the_ste_nibble_order(self) -> None:
        """The register's nibble: 0, 8, 1, 9, 2, 10 ... for the values 0 to 15 (bit 0 of the value is bit 3 of the nibble)."""
        self.assertEqual([sc.ste_nibble(v) for v in range(16)], [0, 8, 1, 9, 2, 10, 3, 11, 4, 12, 5, 13, 6, 14, 7, 15])
        self.assertEqual([sc.ste_value(sc.ste_nibble(v)) for v in range(16)], list(range(16)))
        for v in range(8):                                                  # an ST value v is the STE value 2v: the same register bits
            self.assertEqual(sc.ste_nibble(2 * v), v)

    def test_the_words_white_and_the_scene_colours(self) -> None:
        self.assertEqual((sc.st_word((7, 7, 7)), sc.white_word()), (0x777, 0x777), "the ST as it was")
        self.assertEqual(sc.st_rgb(0x30), (7, 7, 7))
        sc.set_ste(True)
        self.assertEqual(sc.white_word(), 0xFFF)
        self.assertEqual(sc.st_word((15, 1, 14)), 0xF87)
        self.assertEqual(sc.rgb_of_word(0xF87), (15, 1, 14))
        self.assertEqual(sc.st_rgb(0x30), (15, 15, 15))
        self.assertEqual(sc.st_rgb(0x0F), (0, 0, 0))

    def test_the_fade_model(self) -> None:
        for ste in (False, True):
            top = 15 if ste else 7
            for word in ((0x777, 0x123, 0x707) if not ste else (0xFFF, 0x8F1, 0x9A3)):
                self.assertEqual(sc.fade_word(word, 0, ste), word)
                self.assertEqual(sc.fade_word(word, 4, ste), 0, "step 4 is black")
                steps = [sc.rgb_of_word(sc.fade_word(word, s, ste), ste) for s in range(5)]
                for a, b in zip(steps, steps[1:]):
                    self.assertTrue(all(x >= y for x, y in zip(a, b)), "darker each step")
                self.assertEqual(steps[2], tuple(v // 2 for v in sc.rgb_of_word(word, ste)))
                self.assertLessEqual(max(steps[0]), top)
        self.assertEqual(sc.fade_word(0x777, 1, False), 0x555, "the ST's death_fade")

    def test_the_st_build_is_the_default_and_its_hues_are_kept(self) -> None:
        """The author's video of Fax104: the intro's sky was purple and Trunk green on the ST. Every colour the game uses keeps its hue within 20 degrees
        (CIELAB, where it has colour) of FCEUX's on the ST, within 10 on the STE."""
        import math

        self.assertFalse(sc.STE)
        for ste, limit in ((False, 20), (True, 10)):
            sc.set_ste(ste)
            for n, rgb in enumerate(NES_RGB_ST):
                a, b = sc._lab(rgb), sc._lab(sc.level_rgb(sc.st_rgb(n)))
                if min(math.hypot(a[1], a[2]), math.hypot(b[1], b[2])) > 8:
                    dh = (math.degrees(math.atan2(b[2], b[1]) - math.atan2(a[2], a[1])) + 180) % 360 - 180
                    self.assertLess(abs(dh), limit, f"{'STE' if ste else 'ST'} colour {n:#04x}: {rgb} shown as {sc.st_rgb(n)}")

    @unittest.skipUnless(ROM.is_file(), "needs the ROM")
    def test_merges_of_the_palette_sets(self) -> None:
        """Every set fits 16 colours, and no NES colour is shown further from its own STE colour than 1,400 (`st_convert.perceptual`, about 37 in CIELAB; the worst is set 27's $0A as $19, 1,368;
        set 14's grey $10 shown as white is 582)."""
        import faxanadu_rom as fr

        rom = fr.Rom(ROM)
        sc.set_ste(True)
        for index in range(28):
            plan = sc.plan_for_set(rom, index)
            self.assertLessEqual(len(plan.colours), 16)
            for colour, slot in plan.slot.items():
                self.assertLessEqual(sc.perceptual(sc.st_rgb(colour), plan.colours[slot]), 1400, f"set {index} colour {colour:#04x}")


def fade_toolchain_ok() -> bool:
    try:
        import machine68k  # noqa: F401
    except ImportError:
        return False
    return all(shutil.which(m68k(t)) for t in ("as", "ld", "nm", "objcopy"))


@unittest.skipUnless(fade_toolchain_ok(), "needs the m68k binutils and machine68k")
class FadeCodeTests(unittest.TestCase):
    """src/ste.s's ste_fade on machine68k: every step of palettes that hold every nibble of every channel, against st_convert.fade_word."""
    LOAD, STACK, CALL, SRC = 0x10000, 0x7F000, 0x400, 0x20000

    def test_ste_fade_equals_the_model(self) -> None:
        import machine68k as m

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "t.s").write_text('    .equ PALETTE, 0xFF8240\n    .include "ste.s"\n', encoding="utf-8")
            subprocess.run([m68k("as"), "-m68000", "--defsym", "STE=1", "-I", str(ROOT / "src"), "-o", str(t / "t.o"), str(t / "t.s")], check=True, capture_output=True)
            subprocess.run([m68k("ld"), "-T", str(ROOT / "link.ld"), "-nostdlib", "-e", "0", "-o", str(t / "t.elf"), str(t / "t.o")], check=True, capture_output=True)
            subprocess.run([m68k("objcopy"), "-O", "binary", str(t / "t.elf"), str(t / "t.bin")], check=True)
            image = (t / "t.bin").read_bytes()
            names = subprocess.run([m68k("nm"), str(t / "t.elf")], check=True, capture_output=True, text=True).stdout.split("\n")
            sym = {line.split()[2]: int(line.split()[0], 16) + self.LOAD for line in names if len(line.split()) == 3}
        machine = m.Machine(m.CPUType.M68000, 16384)
        mem, cpu = machine.mem, machine.cpu
        mem.w_block(self.LOAD, image)
        palettes = [[(a << 8) | (b << 4) | c for a, b, c in zip(range(16), [(v * 5) & 15 for v in range(16)], [(v * 11 + 3) & 15 for v in range(16)])],
                    [0xFFF, 0x000, 0x888, 0x777, 0xF00, 0x0F0, 0x00F, 0x8F1, 0x9A3, 0x123, 0xE6C, 0x5B4, 0x111, 0x999, 0x7F7, 0xF8F]]
        for words in palettes:
            for step in range(5):
                for i, w in enumerate(words):
                    mem.w16(self.SRC + 2 * i, w)
                mem.w16(self.CALL, 0x4EB9)                                  # jsr ste_fade
                mem.w32(self.CALL + 2, sym["ste_fade"])
                mem.w16(self.CALL + 6, 0x60FE)                              # bra *
                cpu.set_instr_hook_callback(lambda pc: machine.abort_execute() if mem.r16(pc) == 0x60FE else None)
                cpu.w_sr(0x2700)
                cpu.w_sp(self.STACK)
                cpu.w_pc(self.CALL)
                cpu.w_reg(m.Register.A0, self.SRC)
                cpu.w_reg(m.Register.D1, step)
                machine.execute(100_000)
                got = [mem.r16(0xFF8240 + 2 * i) for i in range(16)]
                self.assertEqual(got, [sc.fade_word(w, step, True) for w in words], f"step {step}")
                self.assertEqual(cpu.r_reg(m.Register.A0), self.SRC, "keeps a0")


def _needs_hatari() -> bool:
    import os

    tos = Path(os.environ.get("TOS") or os.environ.get("TOS_PAL") or "")
    return ROM.is_file() and bool(shutil.which("hatari")) and bool(shutil.which(m68k("as"))) and tos.is_file()


@unittest.skipUnless(_needs_hatari(), "needs the ROM, hatari, the m68k binutils and a TOS image (TOS)")
class SteHatariTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import faxanadu_rom as fr

        cls.rom = fr.Rom(ROM)

    def tearDown(self) -> None:
        sc.set_ste(False)

    def shot(self, make_args: list[str], name: str) -> tuple[list[list[int]], list[int]]:
        """An STE build of the viewer captured at VBL 600 in Hatari's STE: (the picture's slots, the 16 palette words)."""
        import hatari_shot as hs
        import test_viewer as tv

        subprocess.run(["make", "-C", str(ROOT), "viewer", *make_args], check=True, capture_output=True)
        work = ROOT / "build" / name
        rows = work / "rows.bin"
        out = subprocess.run([sys.executable, str(ROOT / "tools" / "hatari_shot.py"), "--tos", str(tv.TOS), "--prg", str(ROOT / "build" / "VIEWER.PRG"), "--machine", "ste",
                              "--work", str(work), "--out", str(work / "shot.png"), "--rows", str(rows)], check=True, capture_output=True, text=True, timeout=600).stdout
        palette = [int(w, 16) for w in re.search(r"^PALETTE (.*)$", out, re.M).group(1).split()]
        data = rows.read_bytes()
        return [list(data[y * 320:y * 320 + 320]) for y in range(200)], palette

    def assert_rgb_equal(self, rows, palette, expected, plan) -> None:
        """Pixel for pixel in colour (the STE's four bits a channel): the screen through the hardware's palette against the converter's picture through its plan."""
        got = [[sc.rgb_of_word(palette[p], True) for p in row] for row in rows]
        want = [[plan.colours[p] if p < len(plan.colours) else (0, 0, 0) for p in row] for row in expected]
        bad = [(x, y) for y in range(200) for x in range(320) if got[y][x] != want[y][x]]
        self.assertEqual(bad[:5], [], f"{len(bad)} pixels differ in colour")

    def test_eolis_screen_1_with_the_hud_and_the_hero(self) -> None:
        with ste_mode():
            rows, palette = self.shot(["AREA=0", "SCREEN=1", "CAMERA=8", "HUD=35,13,4242,1234567,7", "VIEWER_DEFS=--defsym NO_PHYSICS=1"], "shots_ste_eolis")
            plan = sc.plan_for_set(self.rom, 0)
            expected = sc.expected_screen(self.rom, 0, 1, 8, state=dict(hp=35, mp=13, experience=4242, gold=1234567, seconds=7), hero=sc.Hero(144, 144, 0, 255, 0, 0, True))
            self.assertEqual(palette, [int.from_bytes(plan.words()[i:i + 2], "big") for i in range(0, 32, 2)], "the package's palette: four bits a channel")
            self.assertTrue(any(w & 0x888 for w in palette), "the STE's fourth bit is used")
            self.assertEqual([r[:320] for r in rows], expected)
            self.assert_rgb_equal(rows, palette, expected, plan)

    def test_the_title(self) -> None:
        import test_splash68 as t68

        with ste_mode():
            case = t68.SplashTests("test_the_title_the_cursor_and_the_flow_to_the_intro_and_the_game")
            case.setUpClass()
            case.ts._cache.pop("built", None)                               # the scenes made again, in the STE's colours (and again for the ST afterwards)
            self.addCleanup(case.ts._cache.pop, "built", None)
            run = t68.Run(["VIEWER_DEFS=--defsym SPLASH=1 --defsym MENU=1"], [], [340], "shots_ste_title")
            case.check_title(run.shots[0], 0)                                # the picture and the palette words of TITLE.DAT
            self.assertEqual(run.shots[0].palette[0], 0)
            self.assertTrue(any(w & 0x888 for w in run.shots[0].palette), "the STE's fourth bit is used")

    def test_the_kings_room_and_his_portrait(self) -> None:
        """The King's room (palette set 17): the room and the King as the converter draws them, with the people's palette (npc.bin) on the hardware; then his portrait while
        his message types, with the portrait's palette (portraits.bin) on the hardware and its text and frame white ($FFF)."""
        import hatari_shot as hs
        import iscripts as isc
        import test_town as tt

        with ste_mode():
            case = tt.TownTests("test_the_kings_portrait_is_drawn_and_blinks")
            case.setUpClass()
            case.test_the_king_stands_in_his_room()                          # the people and the room, slot for slot, in an STE build
            people, _, _ = isc.building_palettes(self.rom, isc.INSIDE_PALETTE_ENTRY)[0]
            ram, word, log = case.run_scenario(case.building_args(7, 128), case.RING + case.ENTER, 799, "shots_ste_king")
            self.assertEqual(hs.read_palette(log), [sc.st_word(c) for c in people], "the room with the people's colours")
            npc, por = case.town_files()
            plan = tt.pages(tt.raw_message(self.rom, 0x35))
            start = 720 + 20 + 2
            ram, word, log = case.run_scenario(case.building_args(7, 128), case.RING + case.talk_pokes(48, hero_y=112) + tt.presses(plan, start=start)[:2],
                                               start + plan[0]["frame"] + 20, "shots_ste_portrait")
            self.assertEqual(word("portrait_k"), 0)
            case.assert_portrait(ram, word, log, por, 0, 0)                  # the picture, slot for slot
            colours, _, _ = isc.building_palettes(self.rom, isc.PORTRAIT_PALETTE_ENTRY)[0]
            palette = hs.read_palette(log)
            self.assertEqual(palette, [sc.st_word(c) for c in colours], "the portrait's palette")
            got = hs.decode_screen(ram, hs.video_base(log))
            self.assertEqual(palette[got[113][50]], 0xFFF, "the frame's white line is the STE's white")

    def test_a_doors_fade_on_four_bit_values(self) -> None:
        """Screen_FadeToBlack (flow_fade_out, ste_fade): four steps of each four-bit value * (4 - step) / 4, black at the end, then the new screen in its full colours."""
        import test_flow as tf

        with ste_mode():
            run = tf.Run(["ALL=1", "SCREEN=0", "HERO=192,144,0,255,0,0,1", "VIEWER_DEFS=--defsym FLOW=1 --defsym NO_ENEMIES=1"],
                         [(599, "joy", tf.UP), (602, "joy", 0)], [590] + list(range(603, 660, 2)) + [800], "shots_ste_door")
        full = run.shots[0].palette
        self.assertEqual(full, [int.from_bytes(w, "big") for w in self._words(0)], "Eolis's palette")
        steps = [[sc.fade_word(w, n, True) for w in full] for n in range(5)]
        seen = [s.palette for s in run.shots[1:-1]]
        for n in (1, 2, 3, 4):
            self.assertIn(steps[n], seen, f"fade step {n} was on the screen")
        self.assertTrue(all(p in steps for p in seen), "nothing but the fade's steps")
        self.assertEqual(run.shots[-1].palette, full, "the next screen in its own colours")

    def test_the_deaths_fade_and_the_respawns(self) -> None:
        """death_fade on the STE (pass 80 on, four steps to black; the palette back at pass 256) and the respawn's flow_fade_out before the temple."""
        import test_flow as tf

        with ste_mode():
            case = tf.FlowTests("test_the_respawn_fades_the_picture_out_in_four_steps_before_the_temple")
            case.setUpClass()
            caps = [590] + list(range(640, 800, 2)) + [990] + list(range(1011, 1060, 3)) + [1250]
            run = case.die(0, "1", [], caps, "shots_ste_death")
        full = run.shots[0].palette
        steps = [[sc.fade_word(w, n, True) for w in full] for n in range(5)]
        death = [s.palette for s in run.shots[1:81]]
        for n in (1, 2, 3, 4):
            self.assertIn(steps[n], death, f"the death's fade step {n}")
        self.assertTrue(all(p in steps for p in death))
        self.assertEqual(death[-1], steps[4], "black at the end of the death's fade")
        self.assertEqual(run.shots[81].palette, full, "the palette back for the message")
        respawn = [s.palette for s in run.shots[82:-1]]
        for n in (1, 2, 3, 4):
            self.assertIn(steps[n], respawn, f"the respawn's fade step {n}")
        self.assertEqual((run.shots[-1].at("cur_area"), run.shots[-1].at("cur_music")), (4, 14), "and then the temple")

    def _words(self, index: int) -> list[bytes]:
        sc.set_ste(True)
        try:
            data = sc.plan_for_set(self.rom, index).words()
        finally:
            sc.set_ste(False)
        return [data[i:i + 2] for i in range(0, 32, 2)]


if __name__ == "__main__":
    unittest.main()
