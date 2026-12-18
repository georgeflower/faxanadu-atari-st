"""Ladders between two screens, and the top of a ladder (the author's reports on Fax095).

1. "When going up or down a ladder the hero first moves down or up to where he should be; he should stay on the ladder." The port scrolled the
   picture 208 lines (13 steps of 16) with the hero drawn at once where the new screen puts him (y 0 going down, 192 going up), so on the old
   picture he jumped to the other end of the screen and the picture slid under him. The ROM does not scroll up and down at all (jsnes,
   `tools/refnes/ladderscroll.mjs`, `RomTests`): the last picture stays while Area_ScrollTo decodes the new screen, then the sprites go, the
   picture is black for 7 frames while Game_UpdateForScroll runs the whole scroll at once, and the new screen comes. The author keeps the
   scroll (a deliberate difference, AGENTS.md 8) with the hero carried by the old picture: drawn where he was on it, he moves with it, and
   the difference to his place on the new screen (8 to 16 lines) is made up a line or two a step (`vs_step` in src/blit.s).
2. "At the top of the ladder he should fall down to the ground": the ROM does what the port does. On Trunk 19's ladder (column 4, rows 10 to 12,
   with nothing beside its top) Up held takes him to y 128, where no ladder is at his head or feet: he drops 8 lines, the ladder catches him at
   136 and he climbs again, over and over; let go he hangs; he falls to the floor only when he steps off to the side. Checked frame by frame,
   the model in Python and the 68000 in Hatari against jsnes.

Needs the ROM, node and the harness; for the port Hatari, cc65, the m68k binutils and a TOS image (TOS).
"""
from __future__ import annotations

import json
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
import test_viewer as tv  # noqa: E402  (the TOS image)
import test_ladderjump as tl  # noqa: E402
from toolchain import tool as m68k  # noqa: E402

HARNESS = tl.HARNESS
HATARI = tl.HATARI

# name: (area, region, screen, x, y, buttons) on Trunk: down 19 to 18 and up 18 to 19 (the ladder of the author's video), up 3 to 4 and down 4 to 3,
# and the top of the ladder of screen 19 (up held, then left: off it and down to the floor)
RUNS = {"down19": (1, 1, 19, 64, 184, [[["DOWN"], 90]]),
        "up18": (1, 1, 18, 64, 16, [[["UP"], 100]]),
        "up3": (1, 1, 3, 144, 16, [[["UP"], 100]]),
        "down4": (1, 1, 4, 144, 184, [[["DOWN"], 90]]),
        "top19": (1, 1, 19, 64, 144, [[["UP"], 45], [["LEFT"], 20], [[], 10]])}
# the ROM's frames of the last picture (from the pass that goes over the edge) and of the old screen without sprites on these four ways
ROM_LENGTHS = {"down19": (16, 9), "up18": (16, 14), "up3": (13, 11), "down4": (13, 11)}
_golden: dict = {}


def golden(name: str) -> list:
    if name not in _golden:
        area, region, screen, x, y, seq = RUNS[name]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "seq.json").write_text(json.dumps(seq), encoding="utf-8")
            subprocess.run(["node", "ladderscroll.mjs", str(area), str(region), str(screen), str(x), str(y), str(Path(tmp) / "seq.json"),
                            str(Path(tmp) / "out.json")], cwd=ROOT / "tools" / "refnes", check=True, capture_output=True)
            _golden[name] = json.loads((Path(tmp) / "out.json").read_text())
    return _golden[name]


def phases(frames: list, start: int) -> str:
    """S: sprites on the picture (sprite 0, the HUD's split, left out), -: none, B: black."""
    return "".join("B" if f["black"] else ("S" if len(f["oam"]) > 1 else "-") for f in frames[start:])


def change(frames: list) -> int:
    """The frame of the pass that goes over the edge (the screen number changes in it)."""
    return next(i for i, f in enumerate(frames) if f["screen"] != frames[0]["screen"])


def flags_of(area: int, screen: int) -> tuple[list[int], list[int], tuple[int, int, int, int]]:
    import faxanadu_maps as fm
    import faxanadu_rom as fr
    import hero_physics as hp

    rom = fr.Rom(tl.ROM)
    a = fm.area(rom, area)
    props = fm.block_properties(rom, a)
    blocks = fm.decode_screen(rom, a, screen)
    return ([hp.IMPASSABLE[props[b] & 15] for b in blocks][:208], [hp.CLIMBABLE[props[b] & 15] for b in blocks][:208], fm.neighbours(rom, a, screen))


def model_run(frames: list, area: int) -> list[tuple]:
    """The model frame by frame from the first frame of the golden run, with the screen it is on (its neighbours' edge rows); after a change of
    screen the frames of the change are left out (the ROM's RAM is in the middle of Area_ScrollTo there) and the model goes on with the pass after
    it. Returns (frame, model's state, ROM's state) for every frame compared."""
    import hero_physics as hp

    f0 = frames[0]
    h = hp.Hero(x=f0["x"], frac=f0["frac"], y=f0["y"], acc=f0["acc"], flags=f0["flags"], tick=f0["tick"], title=f0["title"], jump=f0["jump"],
                climb=f0["climb"], status=f0["status"], invinc=f0["invinc"])
    screen = f0["screen"]
    out = []
    n = 1
    while n < len(frames):
        f = frames[n]
        imp, lad, (_, _, up, down) = flags_of(area, screen)
        edges = dict(ladder=lad, screen_above=up != 255, screen_below=down != 255,
                     above_row=flags_of(area, up)[0][192:208] + [0] if up != 255 else None,
                     below_row=flags_of(area, down)[0][0:16] + [0] if down != 255 else None)
        event = hp.step(h, f["joy"], f["changed"], imp, **edges)
        if event in ("scroll_up", "scroll_down"):
            screen = up if event == "scroll_up" else down
            n += 1
            while n < len(frames) and frames[n]["dir"] != 0xFF:
                n += 1                                              # the change: Area_ScrollTo and the scroll at once
            n += 1                                                  # (the frame black turns to the new picture: the next pass runs in it)
            continue
        out.append((n, (h.x, h.frac, h.y, h.flags, h.tick, h.jump, h.climb), (f["x"], f["frac"], f["y"], f["flags"], f["tick"], f["jump"], f["climb"])))
        n += 1
    return out


@unittest.skipUnless(HARNESS, "needs the ROM and the jsnes harness")
class RomTests(unittest.TestCase):
    def test_the_rom_does_not_scroll_up_and_down(self) -> None:
        """From the pass that goes over the edge: the last picture (the same sprites, the hero where he was) for some frames, the old screen
        without sprites, black for 7 frames, the new screen without sprites for 1, then the new screen with the hero at its bottom (up) or top."""
        for name, (a, b) in ROM_LENGTHS.items():
            with self.subTest(name):
                frames = golden(name)
                t = change(frames)
                self.assertEqual(phases(frames, t)[:a + b + 9], "S" * a + "-" * b + "B" * 7 + "-" + "S")
                self.assertTrue(all(frames[i]["oam"] == frames[t]["oam"] for i in range(t, t + a)), "the last picture stays as it was")
                new = frames[t + a + b + 8]
                self.assertEqual(frames[t + a + b + 7]["y"], 192 if name.startswith("up") else 0)
                hero_line = max(e[0] for e in new["oam"][1:])
                self.assertTrue(hero_line > 200 if name.startswith("up") else hero_line < 80, f"the hero's sprites at line {hero_line}")

    def test_the_model_matches_the_rom_frame_by_frame(self) -> None:
        """Climbing over the edge both ways, before and after the change, and the top of Trunk 19's ladder: up held he drops 8 lines at y 128 and
        climbs again; off the ladder to the left he falls to the floor."""
        for name in RUNS:
            with self.subTest(name):
                frames = golden(name)
                compared = model_run(frames, RUNS[name][0])
                for n, got, want in compared:
                    self.assertEqual(got, want, f"{name}: frame {n}")
                self.assertGreater(len(compared), 50)
        ys = [f["y"] for f in golden("top19")]
        self.assertIn(128, ys)
        self.assertEqual(ys[ys.index(128) + 1], 136, "at the top no ladder is at his head or feet: he drops 8 lines")
        self.assertEqual(ys[-1], 144, "off the ladder to the side he falls to the floor")


@unittest.skipUnless(HATARI, "needs the ROM, the jsnes harness, cc65, hatari, the m68k binutils and a TOS image (TOS)")
class PortTests(unittest.TestCase):
    def capture(self, name: str, first: int, last: int, joy: int) -> list[dict]:
        """The viewer (JOYPAD, no enemies) on the run's screen, the stick pushed at VBL `first`: every VBL to `last` the hero, the camera,
        the screen, the window's line in the two playfields (pending_vtop, -1 when not scrolling), late_frames and the picture on show."""
        import hatari_shot as hs

        area, _, screen, x, y, _ = RUNS[name]
        camera = 8 if y + 32 > 200 else 0                           # (the window where he is: no camera move before the change)
        subprocess.run(["make", "-C", str(ROOT), "viewer", "ALL=1", f"AREA={area}", f"SCREEN={screen}", f"CAMERA={camera}", f"HERO={x},{y},0,255,0,0,1",
                        "HUD=16,0,0,0,0", "VIEWER_DEFS=--defsym NO_ENEMIES=1 --defsym JOYPAD=1"], check=True, capture_output=True)
        nm = subprocess.run([m68k("nm"), str(ROOT / "build" / "viewer.elf")], check=True, capture_output=True, text=True).stdout.split("\n")
        sym = {line.split()[2]: int(line.split()[0], 16) for line in nm if len(line.split()) == 3}
        image = (ROOT / "build" / "viewer.bin").read_bytes()
        work = ROOT / "build" / f"shots_ladderscroll_{name}"
        work.mkdir(parents=True, exist_ok=True)
        prg, hatari = ROOT / "build" / "VIEWER.PRG", shutil.which("hatari")
        (work / "c0.ini").write_text(f"savebin {work / 'ram0.bin'} 0 $80000\ncont\n", encoding="utf-8")
        hs.run_hatari(hatari, tv.TOS, prg, work, 500, "0", f"b VBL > 499 :once :file {work / 'c0.ini'}\n", None)
        base = (work / "ram0.bin").read_bytes().find(image[sym["start"]:sym["start"] + 48]) - sym["start"]
        self.assertGreater(base, 0)
        (work / "go.ini").write_text(f"memwrite ${base + sym['input_state'] + 259:x} 0x{joy:02x}\ncont\n", encoding="utf-8")
        script = f"b VBL > {first} :once :file {work / 'go.ini'}\n"
        for v in range(first, last + 1):
            (work / f"c{v}.ini").write_text(f"savebin {work / f'r{v}.bin'} 0 $80000\nm $ff8200-$ff8204\ncont\n", encoding="utf-8")
            script += f"b VBL > {v} :once :file {work / f'c{v}.ini'}\n"
        log = hs.run_hatari(hatari, tv.TOS, prg, work, last + 2, "0", script, None)
        regs = re.findall(r"^00FF8200: ([0-9a-fA-F ]+)", log, re.M)
        self.assertEqual(len(regs), last - first + 1)
        out = []
        for i, v in enumerate(range(first, last + 1)):
            ram = (work / f"r{v}.bin").read_bytes()
            word = lambda name: int.from_bytes(ram[base + sym[name]:base + sym[name] + 2], "big", signed=True)
            b = [int(t, 16) for t in regs[i].split()]
            frame = word("hero_frame")
            flip = (word("hero_mtick") >> 4) & 1 if frame == 7 else word("hero_flip")      # (climbing: mirrored by the tick alone, draw_hero)
            out.append(dict(vbl=v, x=word("hero_x"), y=word("hero_y"), flags=word("hero_air") & 0xFF, climb=word("hero_climb"), cam=word("camera"),
                            frame=frame, flip=bool(flip),
                            screen=word("cur_screen"), top=word("pending_vtop"), late=int.from_bytes(ram[base + sym["late_frames"]:base + sym["late_frames"] + 4], "big"),
                            rows=hs.decode_screen(ram, (b[1] << 16) | (b[3] << 8))))
        return out

    def check(self, name: str, joy: int) -> None:
        """Every VBL from the change on: the wait shows the old screen with him where he was; every step of the scroll is the two playfields
        one above the other with him where the old picture carries him (`st_convert.vscroll_hero_y`), a line or two nearer his new place each
        step; the end is the new screen as the game has it. No late frame. Where he is before the change and after it is the ROM's."""
        import faxanadu_maps as fm
        import faxanadu_rom as fr
        import st_convert as sc

        area, _, screen, *_ = RUNS[name]
        rom_file = fr.Rom(tl.ROM)
        down = name.startswith("down")
        target = fm.neighbours(rom_file, fm.area(rom_file, area), screen)[3 if down else 2]
        port = self.capture(name, 600, 720, joy)
        state = dict(hp=16, mp=0, experience=0, gold=0, seconds=0)
        # the pass that goes over the edge: down his y passes 192 (climbing: 193), up it stays 0 (the 68000 keeps it there); it is his y on the
        # old screen through the wait (scroll_wait puts it back after the enemies' update) until the scroll sets the new one
        v0 = next(i for i, p in enumerate(port) if (p["y"] > 192 if down else p["y"] == 0))
        y_off, cam_old = port[v0]["y"], port[v0]["cam"]
        cam_new = 0 if down else sc.CAMERA_MAX
        first_top, last_top = (cam_old, 208 + cam_new) if down else (208 + cam_old, cam_new)
        hero = lambda y, p: sc.Hero(p["x"], y, 0, 255, 0, p["frame"], p["flip"])
        steps, lines = set(), []
        end = next(i for i in range(v0, len(port)) if port[i]["top"] == -1 and port[i]["screen"] != port[0]["screen"])
        for p in port[v0:end]:
            if p["top"] == -1:
                ok = [sc.expected_screen(rom_file, area, screen, cam_old, state=state, hero=hero(y, q)) for y in (y_off, y_off - 1 if down else 1)
                      for q in (p, port[v0 - 1])]
                self.assertTrue(p["rows"] in ok, f"{name}: VBL {p['vbl']}: the wait, the old screen with him where he was")
                continue
            y = sc.vscroll_hero_y(y_off, down, first_top, last_top, p["top"])
            expected = sc.expected_vscroll_screen(rom_file, area, screen, target, down, p["top"], cam_new, state=state, hero=hero(y, p))
            self.assertTrue(p["rows"] == expected, f"{name}: VBL {p['vbl']}, line {p['top']}: {sum(a != b for r, e in zip(p['rows'], expected) for a, b in zip(r, e))} pixels differ")
            steps.add(p["top"])
            lines.append(y - cam_new + p["top"] - (0 if down else 208))    # his line on the old screen's picture
        self.assertEqual(len(steps), 13, f"{name}: the steps seen: {sorted(steps)}")
        self.assertTrue(all(abs(b - a) <= 2 for a, b in zip(lines, lines[1:])), lines)
        self.assertEqual(lines, sorted(lines, reverse=not down), lines)
        self.assertLessEqual(abs(lines[0] - y_off), 2, lines)
        # (the new screen: at this VBL the last step's picture is still on show, the pose of the scroll; refresh_screens' has the tick cleared)
        want = [sc.expected_screen(rom_file, area, target, cam_new, state=state, hero=hero(0 if down else 192, p)) for p in (port[end - 1], port[end])]
        self.assertTrue(port[end]["rows"] in want, f"{name}: the new screen at VBL {port[end]['vbl']}")
        later = next(p for p in port[end:] if p["y"] != port[end]["y"] or p["vbl"] == port[end]["vbl"] + 4)
        self.assertTrue(later["rows"] == sc.expected_screen(rom_file, area, target, cam_new, state=state, hero=hero(later["y"], later)),
                        f"{name}: the new screen at VBL {later['vbl']}")
        self.assertEqual(port[end]["late"], port[0]["late"], "no late frame")
        # his pose (the author's video of Fax104: he turned to the side with his shield as the scroll began, and came in so): climbing from the pass
        # that goes over the edge through the wait and the scroll, not mirrored anew in them, and climbing on the new screen with the movement tick
        # cleared, as the ROM's first picture there has the climbing tiles, not mirrored
        self.assertEqual([p["frame"] for p in port[v0:end + 1]], [7] * (end + 1 - v0), f"{name}: the pose in the scroll")
        self.assertEqual({p["flip"] for p in port[v0:end]}, {port[v0]["flip"]}, f"{name}: mirrored in the scroll")
        self.assertFalse(port[end]["flip"], f"{name}: mirrored on the new screen")
        # where he is, pass by pass: up to the change as the ROM (the first move of each aligned), and after it from his first move on the new screen
        rom = golden(name)
        t = change(rom)
        arrive = next(f for f in rom[t:] if not f["black"] and len(f["oam"]) > 1 and f["dir"] == 0xFF)
        climbing = set(range(0x2C, 0x34))                                           # the climbing frame's tiles (with no armour)
        self.assertLessEqual({e[1] for e in rom[t - 1]["oam"][1:]}, climbing, f"{name}: the ROM climbs as it goes over")
        self.assertLessEqual({e[1] for e in arrive["oam"][1:]}, climbing, f"{name}: the ROM comes in climbing")
        self.assertTrue(all(e[2] & 0x40 == 0 for e in arrive["oam"][1:]), f"{name}: the ROM's arrival is not mirrored")
        r0 = next(i for i, f in enumerate(rom) if f["y"] != rom[0]["y"])
        p0 = next(i for i, p in enumerate(port) if p["y"] != port[0]["y"])
        before = [(f["x"], f["y"], f["flags"] & 0x9F, f["climb"]) for f in rom[r0:t]]
        self.assertEqual([(p["x"], p["y"], p["flags"] & 0x9F, p["climb"]) for p in port[p0:p0 + len(before)]], before, name)
        new_y = 0 if down else 192
        r1 = next(i for i in range(t, len(rom)) if rom[i]["dir"] == 0xFF and rom[i]["y"] != new_y)
        p1 = next(i for i in range(end, len(port)) if port[i]["y"] != new_y)
        after_rom = [(f["x"], f["y"], f["flags"] & 0x9F, f["climb"]) for f in rom[r1:r1 + 20]]
        self.assertEqual([(p["x"], p["y"], p["flags"] & 0x9F, p["climb"]) for p in port[p1:p1 + 20]], after_rom, f"{name}: on the new screen")

    def test_down_a_ladder_into_the_screen_below_as_the_rom(self) -> None:
        """Trunk 19 to 18 (the author's video): the stick held down."""
        self.check("down19", 2)

    def test_up_a_ladder_into_the_screen_above_as_the_rom(self) -> None:
        """Trunk 18 to 19: the stick held up (with the disk's controls Up is no jump on a ladder)."""
        self.check("up18", 1)

    def test_the_top_of_the_ladder_as_the_rom(self) -> None:
        """Trunk 19, the stick up for 45 frames (up to the top: he drops 8 lines at y 128, the ladder catches him, he climbs again), then left
        (off the ladder, down to the floor): frame by frame as the ROM (the stick's Up is no jump at a ladder)."""
        rom = golden("top19")
        port = tl.Port(1, 19, 64, 144, True).run(64, [(602, "joy", 1), (647, "joy", 4), (667, "joy", 0)])
        r0 = next(i for i, f in enumerate(rom) if f["y"] != rom[0]["y"])
        p0 = next(i for i, p in enumerate(port) if p["y"] != port[0]["y"])
        n = min(len(rom) - r0, len(port) - p0)
        self.assertGreater(n, 55)
        want = [(f["x"], f["frac"], f["y"], f["climb"], f["flags"] & 0x9F, bool(f["flags"] & 0x20)) for f in rom[r0:r0 + n]]
        got = [(p["x"], p["frac"], p["y"], p["climb"], p["flags"] & 0x9F, bool(p["moving"])) for p in port[p0:p0 + n]]
        self.assertEqual(got, want)
        self.assertIn(128, [p["y"] for p in port])


if __name__ == "__main__":
    unittest.main()
