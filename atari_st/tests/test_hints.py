"""The key hints and Esc in the boxes (the author, 3 Dec 2026), in Hatari with the disk's controls (JOYPAD):

- a yes-or-no question (MSG_QUESTION) grows its box by a line, which says which keys answer (src/hint.s `tb_hint`: "YES=FIRE  NO=ALT"); the line goes when it is
  answered; fire is yes, Alternate and Esc are no (the meat salesman of Eolis, building 0, script $0B);
- Esc is B in every box of the game (IN_ESCB, src/frame.s): it skips a message, answers no, leaves a shop and closes the player menu, and the Esc menu does not
  follow;
- Tab closes the player menu again; HELP, the menu's seventh entry (src/help.s), shows the controls on three pages;
- the Mattock's hint in the left margin while he stands at the wall it breaks (Trunk screen 12), only then (src/hint.s `mattock_hint`).

The expected text comes from the font as the program has it (`faxanadu_text.st_font`) and the pages of tests/test_town.py's model. Needs the ROM, Hatari, the m68k
binutils and a TOS image (TOS)."""
from __future__ import annotations

import os
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"

import test_mattock as tm  # noqa: E402  (run_multi: one Hatari run, many captures)
import test_town as tt  # noqa: E402  (the message printer's model, the buildings)
import test_viewer as tv  # noqa: E402  (the scene runner and the picture helpers)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from toolchain import tool as m68k  # m68k-linux-gnu-*, m68k-elf-* or $TOOLCHAIN_PREFIX

ESC, TAB, UP_KEY = 0x01, 0x0F, 0x48
FIRE = 0x80
JOYPAD = "--defsym JOYPAD=1"
HINT = "YES=FIRE  NO=ALT"
BOX_X, BOX_Y, BOX_W = 112, 128, 160                   # the box of a script with a portrait (src/town.s), 64 lines, the ROM's; the hint is its fifth line
TALK = 742                                            # the VBL at which the salesman's message starts (test_town.talk_pokes(64): Up at 740)
STREET = ["ALL=1", "AREA=0", "SCREEN=1", "HERO=144,144,0,255,0,0,1", "WORLD=1", "HUD=80,80,0,0,0", f"VIEWER_DEFS={JOYPAD} --defsym NO_ENEMIES=1"]
HELP_SHOT = Path(os.environ.get("HINT_PICTURE", str(ROOT / "build" / "hint_question.png")))    # the question with its hint, 3x (and .1x.png)


def help_lines(page: int, ste: bool = False) -> list[str]:
    """The lines of a HELP page as src/help.s has them (14 .ascii lines a page, the last ended by a 0 byte), in the ST builds or (`ste`) the STE build:
    `.ifdef STE` ... `.else` ... `.endif` take the branch of that build."""
    import re

    kept, stack = [], []
    for line in (ROOT / "src" / "help.s").read_text(encoding="utf-8").split("\n"):
        word = line.split("|")[0].strip()
        if word == ".ifdef STE":
            stack.append(ste)
        elif word.startswith((".ifdef", ".ifndef", ".if ")):
            stack.append(True)                                       # (other conditions: kept)
        elif word == ".else" and stack:
            stack[-1] = not stack[-1]
        elif word == ".endif" and stack:
            stack.pop()
        elif all(stack):
            kept.append(line)
    text = "\n".join(kept)
    block = text.split(f"help_page_{page}:", 1)[1].split("help_page_", 1)[0]
    return [m.group(1) for m in re.finditer(r'\.ascii "([^"\\]*)\\[n0]"', block)]


def key(vbl: int, scan: int, up: int = 4) -> list:
    return [(vbl, "key", scan << 8 | 1), (vbl + up, "key", scan << 8)]


def press(vbl: int, bits: int) -> list:
    return [(vbl, "joy", bits), (vbl + 3, "joy", 0)]


@unittest.skipUnless(ROM.is_file() and shutil.which("hatari") and shutil.which(m68k("as")) and shutil.which("ca65") and tv.TOS.is_file(),
                     "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class HintTests(unittest.TestCase):
    run_scenario = tv.ViewerTests.run_scenario
    run_multi = tm.MattockTests.run_multi
    text_layer = staticmethod(tv.ViewerTests.text_layer)
    box_layer = staticmethod(tv.ViewerTests.box_layer)

    def talk_pokes(self, hero_x: int, at: int = 720) -> list:
        """test_town's talk_pokes for run_multi: the hero at `hero_x` in the building, then Up."""
        return [(v, "w:hero_x" if what == "x" else what, val) for v, what, val in tt.TownTests.talk_pokes(self, hero_x, at)]
    ENTER = tt.TownTests.ENTER
    NPC_DEFS = tt.TownTests.NPC_DEFS

    @classmethod
    def setUpClass(cls) -> None:
        import faxanadu_rom as fr
        import faxanadu_text as ft

        cls.rom = fr.Rom(ROM)
        cls.font = ft.st_font(cls.rom)
        cls.ask = tt.pages(tt.raw_message(cls.rom, 7))            # "Dried meat to bring energy for 50 Golds." (3 lines)

    def meat_args(self, gold: int = 100) -> list[str]:
        return tt.TownTests.building_args(self, 1, 48, gold, JOYPAD)

    def same_in(self, got, want, x0: int, x1: int, y0: int, y1: int, what: str) -> None:
        bad = [(x, y) for y in range(y0, y1) for x in range(x0, x1) if got[y][x] != want[y][x]]
        self.assertEqual(bad[:5], [], f"{what}: {len(bad)} pixels differ")

    def question_box(self, got, slot: int, hint: bool, palette_set: int):
        """The box of the question as the program draws it: 64 lines, the ROM's frame, the text 8 lines apart from 16 down, the hint in the fifth line;
        the arrow's cell (x 256, line BOX_Y + 40) is taken from `got` (it blinks: blank or the question mark)."""
        want = [[0] * 320 for _ in range(200)]
        self.box_layer(want, palette_set, BOX_X // 16, BOX_Y, BOX_W // 16, 64)
        rows = self.ask[-1]["rows"] + ([HINT] if hint else [])
        self.text_layer(want, self.font, slot, [(128 + 8 * c, BOX_Y + 16 + 8 * n, ch, False) for n, row in enumerate(rows) for c, ch in enumerate(row)])
        q = [[slot if self.font[8 * (ord("?") - 32) + y] >> (7 - x) & 1 else 0 for x in range(8)] for y in range(8)]
        arrow = BOX_Y + 16 + 3 * 8
        cell = [got[arrow + y][256:264] for y in range(8)]
        self.assertIn(cell, ([[0] * 8] * 8, q), "the arrow's cell is blank or the question mark")
        for y in range(8):
            want[arrow + y][256:264] = cell[y]
        return want

    # ------------------------------------------------------------------------------------------------------------------ the question
    def test_the_question_shows_the_keys_and_fire_answers_yes(self) -> None:
        """The salesman's question, typed: the box (the ROM's, 64 lines) has the keys "YES=FIRE  NO=ALT" in its fifth line (the text above it as before); fire (A in a box)
        is yes: the hint goes at once (the line is blank, the box as it was), the 50 gold are paid and the power and magic come."""
        import hatari_shot as hs

        done = TALK + self.ask[-1]["frame"]
        caps = [730, done + 20, done + 34, done + 400]
        shots = self.run_multi(self.meat_args(), self.talk_pokes(64) + press(done + 30, FIRE), caps, "shots_hint_yes")
        (room, _), (asked, w1), (answered, w2), (_, w3) = shots
        self.assertEqual((w1("building_id"), w1("tb_vars+22"), w1("tb_vars+16")), (0, 1, 1), "building 0, the hint is up, a question")
        pal = hs.read_palette(self.last_log)
        slot = next(i for i in range(1, 16) if pal[i] & 0x777 == 0x777)       # the text's colour: the first white (text_color_at, the portrait's palette)
        self.same_in(asked, self.question_box(asked, slot, True, w1("cur_pal")), BOX_X, BOX_X + BOX_W, BOX_Y, BOX_Y + 64, "the question with the hint")
        self.same_in(asked, room, BOX_X, BOX_X + BOX_W, BOX_Y + 64, 200, "the lines under the box are the room's")
        hs.write_png(HELP_SHOT.with_suffix(".1x.png"), asked, pal)
        scaled = [[c for c in row for _ in range(3)] for row in asked for _ in range(3)]
        hs.write_png(HELP_SHOT, scaled, pal)
        self.assertEqual(w2("tb_vars+22"), 0, "the hint has gone")
        want = self.question_box(answered, slot, False, w1("cur_pal"))
        self.same_in(answered, want, BOX_X, BOX_X + BOX_W, BOX_Y + 48, BOX_Y + 64, "the hint's line blank again, the box's own bottom")
        state = tt.TownTests.hud(w3)
        self.assertEqual((state["gold"], state["hp"]), (50, 46), "yes: paid, and the power (16 + 30)")

    def no_answer(self, pokes: list, name: str):
        done = TALK + self.ask[-1]["frame"]
        caps = [730, done + 20, done + 60, done + 160]
        shots = self.run_multi(self.meat_args(), self.talk_pokes(64) + [(p[0] + done, p[1], p[2]) for p in pokes] + press(done + 80, 8)[:1] + [(done + 140, "joy", 0)],
                               caps, name)
        (room, _), (_, w1), (after, w2), (_, w3) = shots
        self.assertEqual(w1("tb_vars+22"), 1, "the hint is up")
        self.assertEqual(w2("tb_vars+22"), 0, "the hint has gone")
        self.assertEqual(tt.TownTests.hud(w2)["gold"], 100, "no: nothing is paid")
        self.same_in(after, room, 32, 288, 0, 200, "the box has gone: the room as before the talk")
        self.assertEqual(w2.raw("input_state", 264)[262:264], b"\0\0", "no IN_QUIT, no box flag left")
        self.assertGreater(w3("hero_x"), w2("hero_x"), "the stick moves him afterwards: the Esc menu did not open")

    def test_esc_answers_no_and_the_esc_menu_does_not_follow(self) -> None:
        self.no_answer(key(30, ESC), "shots_hint_esc")

    def test_alternate_answers_no(self) -> None:
        self.no_answer([(30, "b", 1), (34, "b", 0)], "shots_hint_alt")

    # ------------------------------------------------------------------------------------------------------------------ Esc in the other boxes
    def test_esc_skips_a_message_while_it_is_typed(self) -> None:
        """The King's words to a hero with gold (script $08 by the test hook, message $36, a MSG): Esc while it is typed ends the script as B does; the stick moves him
        afterwards (no Esc menu)."""
        args = ["HUD=16,0,0,1,0", f"VIEWER_DEFS=--defsym SCRIPT=8 {JOYPAD}"]
        shots = self.run_multi(args, key(tt.START + 30, ESC) + [(tt.START + 100, "joy", 8), (tt.START + 140, "joy", 0)], [tt.START + 20, tt.START + 90, tt.START + 160], "shots_esc_msg")
        (typing, w0), (after, w1), (_, w2) = shots
        self.assertEqual(w0("tb_vars+12"), 0, "the message is being typed")
        self.assertEqual(w1.raw("input_state", 264)[262:264], b"\0\0")
        self.assertNotEqual(after, typing, "the box has gone")
        self.assertGreater(w2("hero_x"), w1("hero_x"), "no Esc menu: he walks")

    def test_esc_leaves_a_shop(self) -> None:
        """The tools salesman (Eolis screen 3, building 4): the greeting, then Esc in the Buy / Sell choice: the script ends with nothing bought, and he walks afterwards."""
        greet = tt.pages(tt.raw_message(self.rom, 0x0F))
        start = 742
        pokes = self.talk_pokes(64) + [(v, "key", 0x39 << 8 | val) for v, _, val in tt.presses(greet, start=start)]
        t = start + greet[-1]["press"] + 2
        pokes += key(t + 20, ESC) + [(t + 80, "joy", 8), (t + 120, "joy", 0)]
        shots = self.run_multi(tt.TownTests.building_args(self, 3, 160, 1500, JOYPAD), pokes, [t + 10, t + 70, t + 140], "shots_esc_shop")
        (_, w0), (_, w1), (_, w2) = shots
        self.assertEqual(w0("building_id"), 4)
        self.assertEqual(tt.TownTests.hud(w1)["gold"], 1500)
        self.assertEqual(w1.raw("input_state", 264)[262:264], b"\0\0")
        self.assertGreater(w2("hero_x"), w1("hero_x"), "the script has ended and no Esc menu came: he walks")

    # ------------------------------------------------------------------------------------------------------------------ the player menu
    def plain(self, word):
        import st_convert as sc

        return sc.expected_screen(self.rom, 0, 1, word("camera"), state=dict(hp=80, mp=80, experience=0, gold=0, seconds=0), hero=sc.Hero(144, 144, 0, 255, 0, 0, True))

    def menu_closes(self, close: list, name: str) -> None:
        shots = self.run_multi(STREET, key(600, TAB) + close + [(700, "joy", 8), (730, "joy", 0)], [630, 690, 760], name)
        (menu, w0), (closed, w1), (_, w2) = shots
        plain = self.plain(w1)
        self.assertNotEqual([r[48:128] for r in menu[48:176]], [r[48:128] for r in plain[48:176]], "the menu is up")
        self.same_in(closed, plain, 32, 288, 0, 200, "the menu has gone")
        self.assertEqual(w1.raw("input_state", 264)[262:264], b"\0\0")
        self.assertGreater(w2("hero_x"), w1("hero_x"), "the game goes on (no Esc menu, no menu again)")

    def test_esc_closes_the_player_menu_and_the_esc_menu_does_not_follow(self) -> None:
        self.menu_closes(key(650, ESC), "shots_esc_menu")

    def test_tab_closes_the_player_menu(self) -> None:
        self.menu_closes(key(650, TAB), "shots_tab_menu")

    def test_the_menu_has_help_with_three_pages(self) -> None:
        """Tab, Up (from WEAPON to the last entry, HELP), fire: the pages one after the other (fire turns them), each a box of 14 lines (group 4, line 28, 160 by 164)
        with the page's text; after the third fire closes the menu."""
        pokes = key(600, TAB) + press(620, 1) + press(640, FIRE) + press(700, FIRE) + press(760, FIRE) + press(820, FIRE)
        shots = self.run_multi(STREET, pokes, [632, 690, 750, 810, 880], "shots_help")
        top, w0 = shots[0]
        slot = tv.ViewerTests.bright_slot(self.rom, 0)
        want = [[0] * 320 for _ in range(200)]
        self.box_layer(want, 0, 3, 48, 5, 128)
        import faxanadu_text as ft

        names = ft.menu_strings(self.rom)["top"] + ["HELP"]
        self.text_layer(want, self.font, slot, [(72 + 8 * i, 56 + 16 * k, c, False) for k, n in enumerate(names) for i, c in enumerate(n)] + [(56, 56 + 16 * 6, ">", False)])
        self.same_in(top, want, 48, 128, 48, 176, "the top menu with HELP, the arrow on it")
        for page, (rows, _) in enumerate(shots[1:4]):
            want = [[0] * 320 for _ in range(200)]
            self.box_layer(want, 0, 4, 28, 10, 164)
            self.text_layer(want, self.font, slot, [(80 + 8 * i, 40 + 10 * n, c, False) for n, line in enumerate(help_lines(page)) for i, c in enumerate(line)])
            self.same_in(rows, want, 64, 224, 28, 192, f"page {page + 1}")
        closed, w4 = shots[4]
        self.same_in(closed, self.plain(w4), 32, 288, 0, 200, "the menu has gone")

    # ------------------------------------------------------------------------------------------------------------------ the Guru's save
    def test_after_game_saved_the_gurus_box_does_not_come_back(self) -> None:
        """A Guru (script $1C by the test hook): Save to disk, "Game saved.", A: the box goes and the script ends; at no VBL after that is the script's box (no portrait in the
        test build) drawn again (it was, for about half a second, before its END took it away: the author, Fax095)."""
        import test_save as ts

        t = tt.pages(tt.raw_message(self.rom, 0x22))[-1]["press"]
        pokes = tt.presses(tt.pages(tt.raw_message(self.rom, 0x22))) + [(tt.START + t + 20, "key", 0x39 << 8 | 1), (tt.START + t + 22, "key", 0x39 << 8),
                                                                        (tt.START + t + 80, "key", 0x39 << 8 | 1), (tt.START + t + 82, "key", 0x39 << 8)]
        pokes = [(v, "key", 0x39 << 8 | val) if what == "space" else (v, what, val) for v, what, val in pokes]
        caps = [tt.START + t + 70] + list(range(tt.START + t + 84, tt.START + t + 130))
        with ts.drive():
            shots = self.run_multi(["VIEWER_DEFS=--defsym SCRIPT=28"], pokes, caps, "shots_hint_saved")
        saved_box, w0 = shots[0]
        self.assertEqual(w0("sv_status"), 0, "saved")
        slot = saved_box[91][85]
        self.assertNotEqual(slot, 0, 'the "Game saved." box is up')
        edge = [x for x in range(BOX_X, BOX_X + BOX_W)]
        top = w0("tb_vars+18")                                                    # the script box's y (at the bottom here: the hero stands high enough)
        boxed = [caps[i + 1] - tt.START - t for i, (rows, _) in enumerate(shots[1:]) if all(rows[top][x] == slot for x in edge) and all(rows[top + 1][x] == slot for x in edge)]
        self.assertEqual(boxed, [], "VBLs (after the A) at which the script's box is drawn again")
        self.assertEqual(shots[-1][1]("tb_vars+12"), 1, "the script has ended")

    # ------------------------------------------------------------------------------------------------------------------ the Mattock
    def margin(self, rows, text: str | None, slot: int) -> None:
        want = [[0] * 32 for _ in range(30)]
        if text:
            for n in range(3):
                for c in range(4):
                    g = self.font[8 * (ord(text[4 * n + c]) - 32):8 * (ord(text[4 * n + c]) - 32) + 8]
                    for y in range(8):
                        for x in range(8):
                            want[10 * n + y][8 * c + x] = slot if g[y] >> (7 - x) & 1 else 0
        got = [r[0:32] for r in rows[136:166]]
        self.assertEqual(got, want, f"the left margin under the HUD shows {text!r}")

    def test_the_mattock_hint_shows_only_at_the_wall_and_not_after_it_is_used(self) -> None:
        """Trunk screen 12 (tests/test_mattock.py): at x 40 facing the wall with the Mattock in hand "DOWN", "+" and "FIRE" are in the left margin; facing away (Left
        pressed for a moment) and walking off it goes; back at the wall it comes again; used (Down and fire, the message, the crumble), it does not come back."""
        import st_convert as sc

        args = tm.TRUNK[:-1] + [f"VIEWER_DEFS=--defsym NO_ENEMIES=1 {JOYPAD}"]
        item = [(380, "inv", 36 << 8 | 9)]
        pokes = item + [(640, "joy", 4), (643, "joy", 0), (680, "joy", 8), (720, "joy", 0)]      # faces left (and steps), then back to the wall
        pokes += [(800, "joy", 2), (801, "joy", 2 | FIRE), (804, "joy", 0), (830, "b", 1), (833, "b", 0)]   # Down and fire: the Mattock; B takes the message away
        shots = self.run_multi(args, pokes, [600, 660, 760, 960], "shots_mattock_hint")
        slot = shots[0][0][16][0] or 15
        text = None
        for rows, _ in shots[:1]:
            for y in range(136, 144):
                for x in range(32):
                    if rows[y][x]:
                        text = rows[y][x]
        self.assertIsNotNone(text, "something is written in the margin at the wall")
        self.margin(shots[0][0], "DOWN +  FIRE", text)
        self.assertEqual(shots[1][1]("hero_flip"), 0, "he faces left")
        self.margin(shots[1][0], None, text)
        self.assertEqual(shots[2][1]("hero_flip"), 1)
        self.margin(shots[2][0], "DOWN +  FIRE", text)
        self.assertEqual(shots[3][1].raw("inv", 37)[36], 255, "the Mattock is used up")
        self.margin(shots[3][0], None, text)

    def test_no_mattock_hint_elsewhere(self) -> None:
        """Without the Mattock in hand at the wall, and with it on another spot of the screen (x 120), the margin stays blank."""
        args = tm.TRUNK[:-1] + [f"VIEWER_DEFS=--defsym NO_ENEMIES=1 {JOYPAD}"]
        (rows, _), = self.run_multi(args, [], [620], "shots_mattock_hint_none")
        self.margin(rows, None, 1)
        args2 = [a if not a.startswith("HERO=") else "HERO=120,160,0,255,0,0,1" for a in args]
        (rows, _), = self.run_multi(args2, [(380, "inv", 36 << 8 | 9)], [620], "shots_mattock_hint_away")
        self.margin(rows, None, 1)


if __name__ == "__main__":
    unittest.main()
