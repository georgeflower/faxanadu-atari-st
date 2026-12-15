"""The NTSC build (`make NTSC=1`): the USA ROM (ext/Faxanadu_USA.nes), 60 Hz on any ST, one game step and one sound tick a VBL; and the PAL game's hold of one
VBL in six at 60 Hz (HOLD_60HZ, the default disk).

Without Hatari: which ROM is which (`Rom.region`, `Rom.layout`), the build refuses the wrong ROM, the pitches with the NTSC clock, the sound bank from the US ROM's
own engine, the texts, the scripts and the title, the intro and the ending from the US ROM (tests/test_splash.py run again with it). In Hatari: the program
switches a 50 Hz ST to 60 Hz and back on the way out, a step and a tick each VBL, the first screen's picture equals the converter's from the US ROM, and the
hold. The 50 Hz runs need the German EmuTOS (`TOS_PAL`, or etos512de.img beside `TOS`). The USA ROM PRG0 (the disassembly's build, `make -C nes`)
is tested too when nes/build/faxanadu.nes is there.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
EU_ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"
US_ROM = ROOT.parent / "ext" / "Faxanadu_USA.nes"
PRG0 = ROOT.parent / "nes" / "build" / "faxanadu.nes"
US_REC = ROOT / "build" / "refnes" / "sound_us"

import test_flow as tf  # noqa: E402  (Shot)
import test_viewer as tv  # noqa: E402  (the TOS image)
from toolchain import tool as m68k  # noqa: E402

TOS_US = tv.TOS
TOS_DE = Path(os.environ.get("TOS_PAL") or (TOS_US.parent / "etos512de.img"))
HATARI = bool(US_ROM.is_file() and shutil.which("hatari") and shutil.which(m68k("as")) and shutil.which("ca65") and TOS_US.is_file())
ESC, DOWN_KEY, RETURN = 0x01, 0x50, 0x1C


@unittest.skipUnless(US_ROM.is_file() and EU_ROM.is_file() and shutil.which("ca65"), "needs both ROMs and cc65")
class RomTests(unittest.TestCase):
    def test_which_rom_is_which(self) -> None:
        """The sound engine (bank 5) says the region, where bank 12 has the start screen says the layout: the author's USA ROM (PRG1) is the Europe ROM's
        banks 12, 13 and 15 with the US sound engine."""
        import faxanadu_rom as fr

        self.assertEqual((fr.Rom(EU_ROM).region, fr.Rom(EU_ROM).layout), ("eu", "prg1"))
        self.assertEqual(fr.Rom(US_ROM).region, "us")
        if PRG0.is_file():
            self.assertEqual((fr.Rom(PRG0).region, fr.Rom(PRG0).layout), ("us", "prg0"))

    def test_the_build_refuses_the_other_rom(self) -> None:
        for rom, region in ((US_ROM, "eu"), (EU_ROM, "us")):
            done = subprocess.run([sys.executable, str(ROOT / "tools" / "build_assets.py"), "--rom", str(rom), "--region", region, "--out", str(ROOT / "build" / "ntsc_wrong")],
                                  capture_output=True, text=True)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("is not Faxanadu", done.stderr)

    def test_the_pitches_with_the_ntsc_clock(self) -> None:
        """The YM period of an NES period t is (t + 1) * 2 MHz / the CPU clock: 1,789,773 Hz for the US ROM (its A of 440 Hz, t = 253, is 284 on the YM)."""
        import build_sound as bs

        try:
            bs.use_clock("ntsc")
            self.assertEqual(bs.pulse_period(253), round(254 * 2e6 / 1789773))
            self.assertEqual(bs.pulse_period(253), 284)
            self.assertEqual(bs.triangle_period(253), round(2 * 254 * 2e6 / 1789773))
            self.assertEqual(bs.noise_period(202), round(202 * 2e6 / (16 * 1789773)))
            bs.use_clock("pal")
            self.assertEqual(bs.pulse_period(253), round(254 * 2e6 / 1662607))
        finally:
            bs.use_clock("pal")

    @unittest.skipUnless((US_REC / "m7.json").is_file(), "needs the US ROM's recordings (make NTSC=1 makes them)")
    def test_the_sound_bank_comes_from_the_us_engine(self) -> None:
        """The recordings of the US ROM are its own engine's (they differ from the Europe ROM's), the NTSC disk's sound.bin is them with the NTSC clock, and
        every song fits the player's buffer."""
        import build_sound as bs

        us = json.loads((US_REC / "m7.json").read_text())
        eu = json.loads((ROOT / "build" / "refnes" / "sound" / "m7.json").read_text())
        self.assertNotEqual(us["state"][:2000], eu["state"][:2000], "song 7 is the US engine's")
        try:
            bs.use_clock("ntsc")
            data, info = bs.build(US_REC)
            state = next(s for s in us["state"] if s[0][0] and s[0][1])            # the first frame pulse 1 sounds
            regs, _ = bs.ym_frame(state)
        finally:
            bs.use_clock("pal")
        self.assertTrue(all(size <= bs.SONG_MAX for name, (_, _, size) in info.items() if name.startswith("m")))
        self.assertEqual(regs[0] | (regs[1] & 15) << 8, round((state[0][0] + 1) * 2e6 / 1789773), "tone A from the NTSC clock")
        disk = ROOT / "build" / "obj" / "generated" / "sound.bin"
        if (ROOT / "build" / "speed.stamp").is_file() and (ROOT / "build" / "speed.stamp").read_text().strip() == "NTSC=1" and disk.is_file():
            self.assertEqual(disk.read_bytes(), bs.pack_songs(data))

    def test_the_texts_scripts_and_title_from_the_us_rom(self) -> None:
        """The font, the messages, the menus and the scripts of the US ROM; the author's PRG1 has the Europe ROM's banks 12 and 13, so they are the same.
        PRG0 has its scripts $4B lower and a font of its own: the relocated scripts are the same ones."""
        import faxanadu_rom as fr
        import faxanadu_text as ft
        import iscripts as isc
        import splash

        us, eu = fr.Rom(US_ROM), fr.Rom(EU_ROM)
        self.assertEqual(ft.font(us), us.prg(13)[:768])
        for f in (ft.password_lines, ft.menu_strings, ft.status_strings, ft.rank_names):
            self.assertEqual(f(us), f(eu), f.__name__)
        self.assertEqual(isc.build(us), isc.build(eu))
        self.assertEqual(ft.message(us, ft.MESSAGE_DEATH), ft.message(eu, ft.MESSAGE_DEATH))
        self.assertEqual(splash.outro_music_ticks(us), 2786)
        self.assertEqual(splash.outro_music_ticks(eu), 2331)
        if PRG0.is_file():
            p0 = fr.Rom(PRG0)
            self.assertEqual(isc.blob_start(p0), isc.BLOB_START - isc.US_SHIFT)
            self.assertNotEqual(ft.font(p0), ft.font(eu), "PRG0's own font")
            b0, b1 = isc.script_blob(p0), isc.script_blob(eu)
            self.assertEqual(isc.script_offsets(p0), isc.script_offsets(eu))
            for off in isc.script_offsets(eu):
                self.assertEqual(sorted(isc.walk(b0, off, isc.blob_start(p0))), sorted(isc.walk(b1, off)))
            self.assertEqual(splash.build_all(p0)["INTRO"].blob, splash.build_all(eu)["INTRO"].blob)

    def test_the_title_intro_and_ending_against_jsnes_with_the_us_rom(self) -> None:
        """tests/test_splash.py with the US ROM (its jsnes record is made with that ROM)."""
        if not (shutil.which("node") and (ROOT / "tools" / "refnes" / "node_modules" / "jsnes").is_dir()):
            self.skipTest("needs node and the harness")
        import test_splash as ts

        saved = ts.ROM, dict(ts._cache)
        try:
            for rom in (US_ROM,) + ((PRG0,) if PRG0.is_file() else ()):
                ts.ROM = rom
                ts._cache.clear()
                suite = unittest.TestSuite()
                for cls in (c for c in vars(ts).values() if isinstance(c, type) and issubclass(c, unittest.TestCase)):
                    suite.addTests(unittest.TestLoader().loadTestsFromTestCase(cls))
                result = unittest.TextTestRunner(stream=open(os.devnull, "w")).run(suite)
                self.assertTrue(result.wasSuccessful(), f"{rom.name}: {[str(t) for t, _ in result.failures + result.errors]}")
                self.assertGreater(result.testsRun, 20)
        finally:
            ts.ROM = saved[0]
            ts._cache.clear()
            ts._cache.update(saved[1])


class Run(tf.Run):
    """tests/test_flow.py's run with a TOS image of its own and the video state (`info video`: Hatari's refresh rate) at each capture."""

    def __init__(self, make_args, pokes, captures, name, tos):
        saved = tv.TOS
        tv.TOS = tos
        import hatari_shot as hs
        real = hs.run_hatari

        def run_hatari(hatari, tos_, prg, work, vbls, ram, script, trace, *a, **k):
            for f in work.glob("cap*.ini"):
                text = f.read_text()
                if "info video" not in text:
                    f.write_text(text.replace("cont\n", "info video\ncont\n"))
            return real(hatari, tos_, prg, work, vbls, ram, script, trace, *a, **k)

        hs.run_hatari = run_hatari
        try:
            super().__init__(make_args, pokes, captures, name)
        finally:
            hs.run_hatari = real
            tv.TOS = saved
        self.rates = [int(m) for m in re.findall(r"Refresh rate : (\d+) Hz", "".join(self.logs))]

    @staticmethod
    def sync(log: str) -> int:
        m = re.search(r"^00FF8200:(?: [0-9a-fA-F]{2}){10} ([0-9a-fA-F]{2})", log, re.M)
        assert m, "the dump has $FF820A"
        return int(m.group(1), 16)


ARGS = ["ALL=1", "AREA=0", "SCREEN=1", "HERO=40,144,0,255,0,0,1", "VIEWER_DEFS=--defsym FLOW=1 --defsym NO_ENEMIES=1"]


def esc_exit(vbl: int) -> list:
    """Esc, Down, Return: the Esc menu's Exit to GEMDOS (tests/test_esc.py)."""
    return [(vbl, "key", ESC << 8 | 1), (vbl, "b:input_state+262", 255), (vbl + 4, "key", ESC << 8),
            (vbl + 20, "key", DOWN_KEY << 8 | 1), (vbl + 24, "key", DOWN_KEY << 8), (vbl + 40, "key", RETURN << 8 | 1), (vbl + 44, "key", RETURN << 8)]


@unittest.skipUnless(HATARI, "needs the US ROM, cc65, hatari, the m68k binutils and a TOS image (TOS)")
class HatariTests(unittest.TestCase):
    def steps(self, shots, a: int, b: int) -> tuple[int, int, int]:
        """VBLs counted (frame_count), passes of the game (en_counter: SpriteUpdateCounter, one a pass) and frames of the song played (SND_MLEFT counts down)."""
        return (shots[b].at("frame_count", 0, 4) - shots[a].at("frame_count", 0, 4), shots[b].at("en_counter") - shots[a].at("en_counter"),
                shots[a].at("snd_state", 16) - shots[b].at("snd_state", 16))

    @unittest.skipUnless(TOS_DE.is_file(), "needs the German EmuTOS (50 Hz) or TOS_PAL")
    def test_a_50_hz_st_runs_the_ntsc_build_at_60_hz_and_gets_50_back(self) -> None:
        """TOS starts at 50 Hz; the program sets 60 Hz (bit 1 of $FF820A clear) and Hatari follows; a game step and a sound tick each VBL, no frame late;
        Exit to GEMDOS gives the 50 Hz back (and TOS's screen)."""
        run = Run(["NTSC=1"] + ARGS, esc_exit(760), [100, 600, 720, 900], "shots_ntsc_sync", TOS_DE)
        tos, a, b, gone = run.shots
        self.assertEqual(run.rates, [50, 60, 60, 50])
        self.assertTrue(Run.sync(run.logs[0]) & 2, "TOS: 50 Hz")
        self.assertFalse(Run.sync(run.logs[1]) & 2, "the game: 60 Hz")
        self.assertEqual(a.at("old_sync", 0, 1) & 2, 2, "what TOS had is kept")
        self.assertEqual(self.steps(run.shots, 1, 2), (120, 120, 120), "a step and a tick each of the 120 VBLs")
        self.assertEqual(b.at("late_frames", 0, 4), a.at("late_frames", 0, 4), "no frame late")
        self.assertTrue(Run.sync(run.logs[3]) & 2, "50 Hz again")
        self.assertEqual(gone.video, a.at("orig_screen", 0, 4, False), "TOS's own screen")       # (read while the program still owns its memory)

    def test_on_a_60_hz_st_a_step_each_vbl_and_the_first_screen_is_the_us_roms(self) -> None:
        """At 60 Hz (the US EmuTOS) it stays 60 Hz; the start screen with the HUD and the hero equals the converter's picture from the US ROM."""
        import faxanadu_rom as fr
        import st_convert as sc

        run = Run(["NTSC=1"] + ARGS[:-1] + ["VIEWER_DEFS=--defsym FLOW=1 --defsym NO_ENEMIES=1"], [], [600, 720], "shots_ntsc_us", TOS_US)
        self.assertEqual(run.rates, [60, 60])
        self.assertEqual(self.steps(run.shots, 0, 1), (120, 120, 120))
        expected = sc.expected_screen(fr.Rom(US_ROM), 0, 1, 0, state=dict(hp=16, mp=0, experience=0, gold=0, seconds=0), hero=sc.Hero(40, 144, 0, 255, 0, 0, True))
        self.assertEqual(tf.mismatch(run.shots[1].rows, expected), [])

    def test_the_pal_disk_holds_one_vbl_in_six_at_60_hz(self) -> None:
        """HOLD_60HZ (the PAL game's disk): at 60 Hz 100 of 120 VBLs count, the game makes 100 steps and the song 100 frames (the PAL speed)."""
        run = Run(ARGS[:-1] + ["VIEWER_DEFS=--defsym FLOW=1 --defsym NO_ENEMIES=1 --defsym HOLD_60HZ=1"], [], [600, 720], "shots_hold60", TOS_US)
        self.assertEqual(run.rates, [60, 60])
        self.assertEqual(self.steps(run.shots, 0, 1), (100, 100, 100))
        self.assertEqual(run.shots[1].at("late_frames", 0, 4), run.shots[0].at("late_frames", 0, 4))

    @unittest.skipUnless(TOS_DE.is_file(), "needs the German EmuTOS (50 Hz) or TOS_PAL")
    def test_the_pal_disk_holds_nothing_at_50_hz(self) -> None:
        run = Run(ARGS[:-1] + ["VIEWER_DEFS=--defsym FLOW=1 --defsym NO_ENEMIES=1 --defsym HOLD_60HZ=1"], [], [600, 720], "shots_hold50", TOS_DE)
        self.assertEqual(run.rates, [50, 50])
        self.assertEqual(self.steps(run.shots, 0, 1), (120, 120, 120))


if __name__ == "__main__":
    unittest.main()
