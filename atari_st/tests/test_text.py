"""The text the port takes from the ROM (tools/faxanadu_text.py): the font and the messages."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"


@unittest.skipUnless(ROM.is_file(), "needs the ROM")
class TextTests(unittest.TestCase):
    def setUp(self) -> None:
        import faxanadu_rom as fr

        self.rom = fr.Rom(ROM)

    def test_the_font_is_96_glyphs_of_8_bytes_and_the_letters_are_drawn(self) -> None:
        import faxanadu_text as ft

        font = ft.font(self.rom)
        self.assertEqual(len(font), 96 * 8)
        self.assertEqual(font[:8], bytes(8), "the space is blank")
        glyph = lambda c: font[8 * (ord(c) - 32):8 * (ord(c) - 32) + 8]
        self.assertTrue(all(any(glyph(c)) for c in "AZaz09,?"))
        self.assertEqual(len({glyph(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"}), 62, "every letter and digit has its own")

    def test_the_death_message_has_five_lines_that_fit_the_box(self) -> None:
        import faxanadu_text as ft

        text = ft.message(self.rom, ft.MESSAGE_DEATH)
        lines = text.split("\n")
        self.assertEqual(len(lines), 5)
        self.assertTrue(all(0 < len(line) <= 16 for line in lines))
        self.assertIn("mantra", text)
        self.assertTrue(all(32 <= ord(c) < 128 for c in text.replace("\n", "")))

    def test_the_password_screen_has_its_two_lines(self) -> None:
        import faxanadu_text as ft

        wrong, ask = ft.password_lines(self.rom)
        self.assertIn("mantra", wrong.lower())
        self.assertIn("mantra", ask.lower())
        self.assertLessEqual(max(len(wrong), len(ask)), 23)

HARNESS = (ROOT / "tools" / "refnes" / "node_modules").is_dir()


@unittest.skipUnless(ROM.is_file() and HARNESS, "needs the ROM and the jsnes harness")
class RomBoxTests(unittest.TestCase):
    """The intro's message box in the ROM (the author's video of Fax104 at 0:39: the NES has a double frame in red and green with corners, the ST had a plain
    white one; the bolder letters of that video are the first US ROM's, PRG0: the Europe ROM and PRG1 have the font the port draws). jsnes,
    `tools/refnes/introboxshot.mjs`: the box is 20 by 8 tiles of the frame tiles 1 to 6 (TextBox_Open), in the HUD's palette, the text 16 columns by 4
    lines two tiles in, 8 lines apart, in the font of bank 13 pixel for pixel. src/text.s draw_box and src/town.s TB_* draw the same (the pictures:
    tests/test_town.py, tests/test_hints.py)."""

    def shot(self, rom: Path):
        import json
        import os
        import subprocess
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = subprocess.run(["node", "introboxshot.mjs", str(Path(tmp) / "box.ppm")], cwd=ROOT / "tools" / "refnes", check=True, capture_output=True,
                                 text=True, env=dict(os.environ, ROM=str(rom))).stdout
            raw = (Path(tmp) / "box.ppm").read_bytes()
        pixels = raw[raw.index(b"255\n") + 4:]
        return json.loads(out), lambda x, y: tuple(pixels[3 * (256 * y + x):3 * (256 * y + x) + 3])

    def test_the_rom_frames_its_text_box_with_tiles_1_to_6_and_writes_in_its_font(self) -> None:
        import faxanadu_rom as fr
        import faxanadu_text as ft

        for name in ("Faxanadu_Europe.nes", "Faxanadu_USA.nes"):
            path = ROOT.parent / "ext" / name
            if not path.is_file():
                continue
            with self.subTest(rom=name):
                got, pixel = self.shot(path)
                nt = got["nt"]
                self.assertEqual(nt[6][10:30], [1] + [2] * 18 + [3])
                self.assertTrue(all(nt[r][10] == 4 and nt[r][29] == 4 for r in range(7, 13)))
                self.assertEqual(nt[13][10:30], [5] + [2] * 18 + [6])
                self.assertEqual([got["pal"][4 * 3 + i] for i in range(4)], [0x0F, 0x15, 0x19, 0x30], "the HUD's palette (Eolis outside: background palette 3)")
                font = ft.font(fr.Rom(path))
                for n, text in enumerate(("I've been on", "a long journey.")):
                    for i, ch in enumerate(text):
                        glyph = font[8 * (ord(ch) - 32):8 * (ord(ch) - 32) + 8]
                        for dy in range(8):
                            lit = [bool(glyph[dy] >> (7 - dx) & 1) for dx in range(8)]
                            self.assertEqual([pixel(96 + 8 * i + dx, 64 + 8 * n + dy) != (0, 0, 0) for dx in range(8)], lit, f"{ch!r}, line {dy}")


if __name__ == "__main__":
    unittest.main()
