"""What a boss gives (the author's report on Fax095: "I got too little gold from Ripasheiku, it should yield 720 gold and 90 experience points. Check
against the ROM for all bosses"), and what it leaves while it is on the screen (Trunk screen 21: the item showed for a moment beside Ripasheiku).

The ROM: the kill adds `ENEMY_EXPERIENCE[entity]` (`Player_AddExperienceFromSprite`); the boss becomes the boss death effect (entity $64,
`SpriteBehavior_BossDeath`), which jumps ten times, 8 updates apart, and at the first four jumps leaves a drop (`Sprite_HandleDeathDropIfPossible`, the
highest free slot) of `SPRITE_DROP_VALUES[SPRITE_ENTITY_DROP_VALUES_INDEX[entity]]`: a coin for an index under $30. A coin gives its value in gold.
So Ripasheiku is 90 experience and four coins of 180: 720. A coin is gone after 256 updates, and one that falls below the floor (a boss killed low: the
jumps go 32 lines down) cannot be reached; that is the ROM's too.

`tools/refnes/botplay.mjs` with the policy "boss": the boss has 1 hit point and is held at a place, the hero beside it swings or casts until it dies,
then he is put on each drop in turn; what it writes into the RAM each pass is written to `pokes.bin`, and the port replays it at the same pass
(`--defsym REPLAY_POKES=1`, src/replay.s), so both are compared pass for pass by `tools/sidebyside.py`."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sidebyside as sb  # noqa: E402
from toolchain import tool as m68k  # noqa: E402

ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"
TOS = Path(os.environ.get("TOS", ""))
HARNESS = shutil.which("node") and (ROOT / "tools" / "refnes" / "node_modules").is_dir() and (ROOT / "build" / "refnes" / "ram_labels.json").is_file()

# entity: (name, area, screen, experience, gold): the ROM's tables, checked against the game below
BOSSES = {
    0x11: ("Rokusutahn", 6, 30, 120, 4 * 120),
    0x2D: ("Ripasheiku", 2, 51, 90, 4 * 180),
    0x2E: ("Zoradohna", 6, 18, 158, 4 * 220),
    0x2F: ("Borabohra", 1, 58, 75, 4 * 56),
    0x30: ("Pakukame", 7, 7, 85, 4 * 128),
    0x31: ("Zorugeriru", 7, 5, 80, 4 * 20),
}
NOTHING = {0x32: "King Grieve", 0x33: "Shadow Eura"}       # no experience and no drop in the ROM's tables


def segment(area: int, screen: int, how: str, x: int = 120, y: int = 96, item: int = 0) -> dict:
    start = 144 if (area, screen) == (6, 30) else 16                 # (Rokusutahn stands at x 33: at 16 he hurts the hero before the first pass in the ROM)
    return {"area": area, "screen": screen, "x": start, "y": 144, "left": 1, "hp": 80, "mp": 80, "exp": 0, "gold": 0, "title": 12, "weapon": 3, "armour": 2,
            "shield": 2, "magic": 0, "policy": "boss", "frames": 400, "heal": 1, "kill": {"x": x, "y": y, "how": how, "item": item}}


def summary(recs: list[dict]) -> dict:
    """The experience of the kill, the drops (slot, x, y when they appear) and the gold of each pick-up."""
    kills, drops, picks = [], [], []
    for a, b in zip(recs, recs[1:]):
        if b["exp"] != a["exp"]:
            kills.append(b["exp"] - a["exp"])
        if b["gold"] != a["gold"]:
            picks.append(b["gold"] - a["gold"])
        drops += [(i, b[f"s{i}_x"], b[f"s{i}_y"]) for i in range(8) if b[f"s{i}_ent"] == 2 and a[f"s{i}_ent"] != 2]
    return {"kills": kills, "drops": drops, "picks": picks, "exp": recs[-1]["exp"], "gold": recs[-1]["gold"]}


def run_rom(seg: dict, out: Path) -> tuple[bytes, list[dict]]:
    out.mkdir(parents=True, exist_ok=True)
    (out / "segment.json").write_text(json.dumps(seg), encoding="utf-8")
    return sb.run_rom(out / "segment.json", out / "rom")


@unittest.skipUnless(ROM.is_file() and HARNESS, "needs the ROM, node and the harness (tools/refnes)")
class RewardInTheRomTests(unittest.TestCase):
    def test_the_tables_give_what_the_author_says_for_ripasheiku(self) -> None:
        import enemy_data as ed
        import faxanadu_rom as fr

        rom = fr.Rom(ROM)
        for ent, (name, _, _, exp, gold) in BOSSES.items():
            k = ed.kind_info(rom, ent)
            self.assertEqual(k["category"], 7, name)
            self.assertEqual((k["exp"], k["drop"]), (exp, (2, gold // 4)), name)
        for ent, name in NOTHING.items():
            k = ed.kind_info(rom, ent)
            self.assertEqual((k["exp"], k["drop"]), (0, None), name)
        self.assertEqual(BOSSES[0x2D][3:], (90, 720))

    def test_each_boss_gives_its_experience_and_four_coins_by_sword_and_by_spell(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for ent, (name, area, screen, exp, gold) in BOSSES.items():
                for how in ("sword", "spell"):
                    with self.subTest(boss=name, how=how):
                        _, rom = run_rom(segment(area, screen, how), Path(tmp) / f"{ent}_{how}")
                        s = summary(rom)
                        self.assertEqual(s["kills"], [exp])
                        self.assertEqual(len(s["drops"]), 4, "a coin at each of the first four jumps")
                        self.assertEqual(s["picks"], [gold // 4] * 4)
                        self.assertEqual((s["exp"], s["gold"]), (exp, gold))

    def test_the_item_a_boss_leaves_is_never_on_the_screen_while_the_boss_is(self) -> None:
        """Trunk screen 21: Ripasheiku and what he leaves (entity $5B), walked into from screen 20: no OAM sprite on the item's place until he is gone."""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "show.json"
            subprocess.run(["node", "itemshowprobe.mjs", "1", "20", "230", "112", "RIGHT", "0x5b", "200", str(out)], cwd=ROOT / "tools" / "refnes",
                           check=True, capture_output=True)
            recs = json.loads(out.read_text())
        after = [r for r in recs if r["scroll"] == 255 and r["screen"] == 21]
        self.assertGreater(len(after), 50)
        self.assertTrue(all(any(s[0] == 0x2D for s in r["slots"]) for r in after), "the boss is there all the while")
        self.assertEqual(sum(r["shown"] for r in after), 0)


@unittest.skipUnless(ROM.is_file() and HARNESS and shutil.which("hatari") and shutil.which(m68k("as")) and TOS.is_file(),
                     "needs the ROM, the harness, hatari, the m68k binutils and a TOS image (TOS)")
class RewardOnTheStTests(unittest.TestCase):
    def side(self, seg: dict) -> tuple[list[dict], list[dict]]:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            pads, rom = run_rom(seg, out)
            port, _ = sb.Port(seg, pads, out / "hatari").trace()
        c = sb.compare(rom, port)
        self.assertEqual(c["first"], {}, sb.report(rom, port, pads))
        return rom, port

    def test_each_boss_gives_on_the_st_what_it_gives_in_the_rom(self) -> None:
        """Every field of every pass agrees (the kill, the death effect's jumps, the drops, the pick-ups), and the gold and experience are the table's."""
        for ent, (name, area, screen, exp, gold) in BOSSES.items():
            with self.subTest(boss=name):
                seg = segment(area, screen, "sword")
                if (area, screen) == (2, 51):
                    seg["ram"] = "1"        # (its REPLAY build is over 512 KB since the 8-pixel scroll's code, 17 Dec 2026)
                rom, port = self.side(seg)
                self.assertEqual((port[-1]["exp"], port[-1]["gold"]), (exp, gold))

    def test_ripasheiku_by_the_deluge_high_up_and_at_the_right_edge(self) -> None:
        """The death effect's jumps from the top of the screen and over its right edge (x wraps as a byte, in the ROM too)."""
        for x, y, how in ((208, 24, "spell"), (232, 24, "sword"), (24, 24, "spell")):
            with self.subTest(x=x, y=y, how=how):
                rom, port = self.side(dict(segment(2, 51, how, x, y), ram="1"))     # (its REPLAY build with these pokes is over 512 KB since the 8-pixel scroll's code, 17 Dec 2026)
                self.assertEqual((port[-1]["exp"], port[-1]["gold"]), (90, 720))

    def test_trunk_21_the_item_first_then_the_coins(self) -> None:
        rom, port = self.side(dict(segment(1, 21, "sword", item=1), world="1,2,3,5,6,7", defs="--defsym NPCS=1 --defsym FLOW=1", ram="1"))   # (the REPLAY build of every area needs more than 512 KB)
        self.assertEqual((port[-1]["exp"], port[-1]["gold"]), (90, 720))
        self.assertTrue(any(r["s7_ent"] == 0x5B for r in rom) and rom[-1]["s7_ent"] != 0x5B, "the item was picked up")

    def test_the_item_a_boss_leaves_is_not_drawn_after_the_scroll_into_its_room(self) -> None:
        """Trunk 20 to 21 (the author's report on Fax095): the pass that scrolls draws the new screen's slots before their first update; the item was
        drawn there as loaded (not hidden). Now an item is hidden from its load until its first update (enemies_load): its box is never in enemy_rects."""
        import test_mattock as tm

        t = tm.MattockTests("run_multi")
        caps = list(range(340, 380, 2))
        shots = t.run_multi(["ALL=1", "AREA=1", "SCREEN=20", "HERO=236,112,0,255,0,0,1", "WORLD=1", "HUD=80,80,0,0,0"], [(290, "joy", 0x08)], caps,
                            "bossreward_item")
        seen = 0
        for _, word in shots:
            slots = word.raw("enemies", 8 * 30)
            if slots[7 * 30] != 0x5B:
                continue
            seen += 1
            rects = word.raw("enemy_rects", 128)
            for half in (0, 1):
                self.assertEqual(rects[half * 64 + 7 * 8:half * 64 + 8 * 8], bytes(8), "the item's box in a screen")
        self.assertGreater(seen, 5, "the hero got into screen 21")


if __name__ == "__main__":
    unittest.main()
