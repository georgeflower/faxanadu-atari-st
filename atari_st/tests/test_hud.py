"""The HUD in the side margins (src/hud.s, `st_convert.HUD_PLACES`): the playfield has all 200 lines of the screen, so the HUD's tiles stand in
the 32-pixel margins left and right of it. Pure Python, apart from the ROM for the tiles; the pictures in Hatari are in tests/test_viewer.py
(`test_the_hud_is_drawn_from_its_state...`, `test_a_hud_change_during_play_reaches_both_screens`) and tests/test_camera.py.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"

import faxanadu_gfx as gfx  # noqa: E402
import st_convert as sc  # noqa: E402


class LayoutTests(unittest.TestCase):
    def test_every_tile_of_the_hud_has_a_place_strictly_inside_a_margin(self) -> None:
        """Every non-blank tile the NES's HUD draws (its static symbols, the bars with their foot in the place of the colons after M and P, the
        digits, the item box) has a place, every place is in columns 0-3 (x 0-31) or 36-39 (x 288-319), and no two share one."""
        layout = sc.st_hud_layout(80, 80, 65535, 9999999, 99)
        layout[2][17:21] = layout[3][19:23] = [0x30] * 4                 # (every place of the values, a blank too)
        drawn = {(r, c) for r in (2, 3) for c in range(32) if layout[r][c]}
        self.assertEqual(drawn - set(sc.HUD_PLACES), set(), "every tile has a place")
        self.assertEqual((layout[2][2], layout[3][2]), (sc.HUD_FOOT, sc.HUD_FOOT), "the colons after M and P are the bars' foot")
        places = list(sc.HUD_PLACES.values())
        self.assertEqual(len(places), len(set(places)))
        for col, row in places:
            self.assertTrue(col < 4 or col >= 36, (col, row))
            self.assertTrue(0 <= row < 25, (col, row))

    def test_the_bars_stand_upright_and_the_numbers_read_from_top_to_bottom(self) -> None:
        places = sc.HUD_PLACES
        for r, col in ((2, 0), (3, 2)):                                  # magic in column 0, power in column 2, the label on top
            self.assertEqual(places[(r, 1)], (col, 2))
            self.assertEqual([places[(r, 3 + k)] for k in range(11)], [(col, 13 - k) for k in range(11)], "the first tile at the bottom, the end on top")
        for label, first in ((2, 17), (3, 19)):                           # E: and G:, the value on one line of four tiles under its label
            row = places[(label, 14)][1]
            self.assertEqual((places[(label, 14)], places[(label, 15)]), ((36, row), (37, row)))
            self.assertEqual([places[(label, first + k)] for k in range(4)], [(36 + k, row + 1) for k in range(4)])
            self.assertNotIn((label, first - 1), places, "the other digit columns have no place")

    def test_experience_and_gold_are_four_characters_rounded_down(self) -> None:
        """The author asked for "99.9K" and "1.00M": five characters, one more than the four tiles of a line, so one decimal below 10 and none above."""
        cases = {0: "   0", 999: " 999", 1000: "1.0K", 1099: "1.0K", 1999: "1.9K", 9999: "9.9K", 10000: " 10K", 99999: " 99K", 999999: "999K",
                 1000000: "1.0M", 1099999: "1.0M", 9999999: "9.9M", 10000000: " 10M", 16777215: " 16M", 65535: " 65K"}
        for value, text in cases.items():
            self.assertEqual(sc.short_number(value), text, value)
        self.assertEqual(sc.short_tiles(1099), [0x31, sc.HUD_DOT, 0x30, sc.HUD_K])
        self.assertEqual(sc.short_tiles(1000000), [0x31, sc.HUD_DOT, 0x30, sc.HUD_M])
        self.assertEqual(sc.short_tiles(7), [0, 0, 0, 0x37])
        for value in range(0, 17_000_000, 997):                           # never more than he has: the number the text stands for is at most the value
            text = sc.short_number(value).strip()
            unit = {"K": 1000, "M": 1_000_000}.get(text[-1], 1)
            shown = float(text[:-1] if unit > 1 else text) * unit
            self.assertLessEqual(shown, value, (value, text))

    def test_the_trainer_words_do_not_touch_the_hud(self) -> None:
        hud_lines = {row * 8 + y for col, row in sc.HUD_PLACES.values() if col < 4 for y in range(8)}
        hud_lines |= {line + y for _, line in sc.TIMER_PLACES.values() for y in range(8)}
        trainer = {line + y for line in sc.TRAINER_LINES for y in range(8)}
        self.assertFalse(hud_lines & trainer)
        self.assertLessEqual(max(trainer), 199)

    def test_the_timers_stand_in_the_left_margin_under_t_and_nothing_overlaps(self) -> None:
        """Three timers (Glove, Ointment, Hour Glass), each a 16x16 picture at x 0 and two digits at x 16 and 24 halfway down it, between the "T:" line
        (120-127) and the trainer's words; no pixel of one tile is another's, of the HUD's or of the trainer's."""
        self.assertEqual(len(sc.TIMER_PLACES), 18)
        pixels: dict[tuple[int, int], object] = {}
        for key, (col, row) in sc.HUD_PLACES.items():
            for y in range(8):
                for x in range(8):
                    pixels[(col * 8 + x, row * 8 + y)] = key
        for line in sc.TRAINER_LINES:
            for y in range(8):
                for x in range(32):
                    self.assertNotIn((x, line + y), pixels)
                    pixels[(x, line + y)] = "trainer"
        t_line = sc.HUD_PLACES[(2, 22)][1] * 8
        for key, (x, line) in sc.TIMER_PLACES.items():
            self.assertTrue(0 <= x <= 24 and x % 8 == 0, key)
            self.assertTrue(t_line + 8 <= line and line + 8 <= min(sc.TRAINER_LINES), key)
            for y in range(8):
                for dx in range(8):
                    self.assertNotIn((x + dx, line + y), pixels, key)
                    pixels[(x + dx, line + y)] = key
        for k, line in enumerate(sc.TIMER_LINES):
            self.assertEqual([sc.TIMER_PLACES[(k, j)] for j in range(6)], [(0, line), (8, line), (0, line + 8), (8, line + 8), (16, line + 4), (24, line + 4)])

    def test_the_timers_fit_two_digits(self) -> None:
        """The longest timers: the Glove 20 seconds, the Ointment 30, the Hour Glass 15 (Player_PickUpGlove, _PickUpOintment, Player_UseHourGlass)."""
        items = (ROOT / "src" / "items.s").read_text(encoding="utf-8")
        self.assertIn("move.b #20, INV_GLOVE(%a2)", items)
        self.assertIn("move.b #30, INV_OINTMENT(%a2)", items)
        self.assertIn("move.w #15, (%a0)", items)
        self.assertIn(".equ TIMER_LINE0, 131", (ROOT / "src" / "hud.s").read_text(encoding="utf-8"))
        self.assertEqual(sc.TIMER_LINES, (131, 147, 163))

    def test_a_turned_bar_tile_is_the_tile_turned_a_quarter_left(self) -> None:
        img = bytearray(32)
        img[0] = 0x80                                                    # plane 0 of the top left pixel (x 0, y 0), and plane 1 of x 7, y 0
        img[1] = 0x01
        turned = sc.rotate_bar_tile(bytes(img))
        self.assertEqual(turned[7 * 4], 0x80, "top left goes to bottom left")
        self.assertEqual(turned[0 * 4 + 1], 0x80, "top right goes to top left")
        self.assertEqual(sum(turned), 0x100)

    @unittest.skipUnless(ROM.is_file(), "needs the ROM")
    def test_the_bars_are_closed_at_the_bottom_as_in_the_rom(self) -> None:
        """The tester's report on Fax146: "the Magic and Power bars are slightly cut off on the bottom, there is no white line at the bottom part like there
        is on the three other sides". The ROM's bar tiles have only their top and bottom lines (rows 1 and 6); the bar's left edge is the last column of the
        colon tile before it (rows 1 to 6), which the ST left out with the colon. The foot (HUD_FOOT) is that column alone, turned upright under each bar: in the
        model's HUD the line under each bar has the frame's colour from the bar's left side to its right, as its top end has."""
        import faxanadu_rom as fr

        rom = fr.Rom(ROM)
        raw = rom.at("HUD_TILES_START", gfx.HUD_TILE_COUNT * 16)
        def pixels(tile: int) -> set[tuple[int, int]]:
            t = raw[tile * 16:tile * 16 + 16]
            return {(x, y) for y in range(8) for x in range(8) if (t[y] | t[y + 8]) >> (7 - x) & 1}
        lines = {y for _, y in pixels(0x07)}
        self.assertEqual(lines, {1, 6}, "the empty bar tile: its top and bottom lines")
        self.assertEqual({(x, y) for x, y in pixels(sc.HUD_COLON) if x == 7}, {(7, y) for y in range(1, 7)}, "the colon's last column: the bar's left edge")
        plan = sc.plan_for_set(rom, 0)
        out = [[0] * 320 for _ in range(200)]
        sc.draw_hud(out, rom, 0, plan)
        foot = 14 * 8                                                       # the foot's line: right under the bar's first tile (lines 104 to 111)
        for r, col in ((2, 0), (3, 2)):
            x0 = col * 8
            side = out[100][x0 + 1]
            self.assertNotEqual(side, 0, "the bar's side")
            self.assertEqual(out[foot - 1][x0 + 1:x0 + 7:5], [side, side], "the bar's two sides end on the line above (open at the bottom before)")
            self.assertEqual(out[foot][x0:x0 + 8], [0] + [side] * 6 + [0], "the bottom closed from side to side")
            top = sc.HUD_PLACES[(r, 13)][1] * 8 + 7                        # the end tile on top closes it the same way (its last line)
            self.assertEqual(out[top][x0:x0 + 8], [0] + [side] * 6 + [0], "as the top is")
            self.assertEqual([out[y][x0:x0 + 8] for y in range(foot + 1, foot + 8)], [[0] * 8] * 7, "nothing else in the foot")

    def test_the_places_table_of_the_program_matches(self) -> None:
        import build_assets as ba

        table = ba.hud_places_bytes()
        self.assertEqual(len(table), 64 * 4)
        for n in range(64, 128):
            screen, margin = (int.from_bytes(table[4 * (n - 64) + k:4 * (n - 64) + k + 2], "big") for k in (0, 2))
            place = sc.HUD_PLACES.get((n >> 5, n & 31))
            if place is None:
                self.assertEqual((screen, margin), (0xFFFF, 0xFFFF))
                continue
            col, row = place
            self.assertEqual(screen, row * 8 * 160 + (col >> 1) * 8 + (col & 1))
            self.assertEqual(margin, row * 64 + (col & 1) if col in (36, 37) else 0xFFFF)

    def test_the_camera_is_0_to_8_and_the_window_200_lines(self) -> None:
        self.assertEqual((sc.WINDOW_LINES, sc.CAMERA_MAX, sc.ST_TOP), (200, 8, 0))
        self.assertEqual(sc.WINDOW_LINES + sc.CAMERA_MAX, 208, "camera 8 shows the playfield's last line")


@unittest.skipUnless(ROM.is_file(), "needs the ROM")
class TimerPictureTests(unittest.TestCase):
    def test_the_pictures_are_the_glove_the_ointment_and_the_hour_glass(self) -> None:
        """items.bin ends with the four tile numbers of each picture: the Glove's and the Ointment's are the sprites of the things on the floor (entities $5F, $60),
        centred in 16x16 (the Glove is 8 pixels wide; the Ointment's right half is its left half mirrored), the Hour Glass's is the item's picture of the menus."""
        import faxanadu_rom as fr
        import faxanadu_sprites as fs
        import itempics

        rom = fr.Rom(ROM)
        parsed = itempics.parse(itempics.item_file(rom))
        self.assertEqual(parsed["timers"][2], parsed["pictures"][itempics.FIRST[4] + 13])
        self.assertEqual(len(parsed["tiles"]) - 8, parsed["timers"][0][0])

        def picture(k):
            tl, tr, bl, br = (fs.tile_pixels(parsed["tiles"][n]) for n in parsed["timers"][k])
            return [a + b for a, b in zip(tl, tr)] + [a + b for a, b in zip(bl, br)]

        glove, ointment = picture(0), picture(1)
        self.assertTrue(all(row[:4] == [0] * 4 and row[12:] == [0] * 4 for row in glove), "the Glove in the middle")
        tiles = __import__("enemy_data").kind_tiles(rom, 0x5F)
        self.assertEqual([row[4:12] for row in glove], fs.tile_pixels(tiles[0]) + fs.tile_pixels(tiles[1]))
        self.assertEqual([row[8:] for row in ointment], [row[:8][::-1] for row in ointment], "mirrored")


@unittest.skipUnless(ROM.is_file(), "needs the ROM")
class PictureTests(unittest.TestCase):
    def test_the_expected_screen_has_the_whole_playfield_and_the_hud_only_in_the_margins(self) -> None:
        import faxanadu_rom as fr

        rom = fr.Rom(ROM)
        state = dict(hp=35, mp=13, experience=4242, gold=1234567, seconds=7)
        full = sc.expected_screen(rom, 0, 1, 0, state=state)
        window = sc.expected_window(rom, 0, 1, 0, 200)
        self.assertEqual([row[32:288] for row in full], window, "lines 0-199 of the playfield")
        low = sc.expected_screen(rom, 0, 1, 8, state=state)
        self.assertEqual([row[32:288] for row in low], sc.expected_window(rom, 0, 1, 8, 200), "camera 8: lines 8-207")
        margins = sc.hud_margins(rom, 0, sc.plan_for_set(rom, 0), state)
        self.assertEqual([row[:32] + row[288:] for row in full], [row[:32] + row[288:] for row in margins])
        self.assertTrue(any(margins[y][x] for y in range(16, 24) for x in range(0, 8)), "the M")
        self.assertTrue(any(margins[y][x] for y in range(96, 104) for x in range(0, 8)), "the magic bar's bottom tile")
        self.assertTrue(any(margins[y][x] for y in range(48, 56) for x in range(288, 320)), "the experience (4.2K)")

    def test_build_assets_refuses_a_camera_over_8(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, str(ROOT / "tools" / "build_assets.py"), "--rom", str(ROM), "--camera", "9", "--out", tmp],
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("0 to 8", r.stderr)


if __name__ == "__main__":
    unittest.main()


sys.path.insert(0, str(ROOT / "tests"))


def _flow():
    import test_flow as tf

    return tf


def timer_box(rows) -> list[list[int]]:
    """The left margin between "T:" and the trainer's words (x 0 to 31, lines 128 to 181)."""
    return [row[:32] for row in rows[128:182]]


class TimerHatariTests(unittest.TestCase):
    """The timers in Hatari (`make viewer`, Eolis screen 1): the Glove, the Ointment and the Hour Glass put in force through the debugger, the picture against
    st_convert.draw_timers, the seconds counting down with items_tick (every 64th frame), and the place black again when a timer runs out."""

    @classmethod
    def setUpClass(cls) -> None:
        tf = _flow()
        if not tf.NEEDS:
            raise unittest.SkipTest("needs the ROM, cc65, hatari, the m68k binutils and a TOS image")

    def expected(self, shot, timers) -> list[list[int]]:
        import faxanadu_rom as fr

        rom = fr.Rom(ROM)
        pal = shot.at("cur_pal")
        out = [[0] * 320 for _ in range(200)]
        sc.draw_timers(out, rom, pal, sc.plan_for_set(rom, pal), timers)
        return timer_box(out)

    def test_the_timers_show_count_down_and_go(self) -> None:
        tf = _flow()
        glove, ointment = "b:inv+31", "b:inv+32"
        pokes = [(300, glove, 20), (300, ointment, 30), (300, "w:hourglass", 15), (300, "b:hud_dirty", 1),
                 (600, glove, 1),                                                              # the Glove runs out within two seconds
                 (780, "key", 0x38 << 8 | 1), (784, "key", 0x38 << 8)]   # Alternate (B): its message goes
        run = tf.Run(["AREA=0", "SCREEN=1", "HUD=80,80,0,0,0"], pokes, [290, 310, 310 + 64, 310 + 128, 900, 932], "shots_hud_timers")
        before, first, second, third = run.shots[:4]
        self.assertNotEqual(run.shots[4].at("item_ticks"), run.shots[5].at("item_ticks"), "the message has gone and the game goes on")
        gone = next(s for s in run.shots[4:] if 3 <= s.at("item_ticks") % 64 <= 60)   # (not one just after a second: the HUD is drawn in the pass after)
        self.assertEqual(timer_box(before.rows), self.expected(before, None), "nothing before")
        self.assertTrue(all(not any(row) for row in timer_box(before.rows)))
        seen = []
        for shot in (first, second, third):
            inv = shot.raw("inv", 38)
            timers = (inv[31], inv[32], shot.at("hourglass"))
            seen.append(timers)
            self.assertTrue(all(0 <= t <= 30 for t in timers), timers)
            self.assertEqual(timer_box(shot.rows), self.expected(shot, timers), timers)
        self.assertEqual([t[0] for t in seen], [seen[0][0] - k for k in range(3)], "a second every 64 frames")
        self.assertEqual([t[2] for t in seen], [seen[0][2] - k for k in range(3)])
        inv = gone.raw("inv", 38)
        self.assertEqual(inv[31], 255, "the Glove has run out")
        timers = (-1, inv[32], gone.at("hourglass"))
        self.assertTrue(timers[1] >= 0 and timers[2] >= 0, timers)
        self.assertEqual(timer_box(gone.rows), self.expected(gone, timers), "its place is black, the others go on")
        self.assertFalse(any(any(row[:32]) for row in gone.rows[131:147]))
