"""The STE build's blitter (src/steblit.s, AGENTS.md 5l): the pictures are the 68000's, pixel for pixel.

Each scene is built twice for the STE, with the blitter and without it (`--defsym NO_BLITTER=1`: the same build drawn by the 68000 as the ST builds are),
and both run in Hatari's STE (`--machine ste`, 1 MB). The game makes one update a VBL in both, so the picture on show at a VBL must be the same in both: every
VBL of a window is captured and the screens on show are compared (the playfield with the sprites and the right margin's first group, which sprites reach into) wherever the two builds are at the
same update (`frame_count`, `upd_count`, `pic_upd`). The scenes: enemies small and big, a boss and what he leaves, the hero in every pixel phase with a weapon and a shield, cut at the top and
the bottom and at the right margin, a spell, sprites behind the background, the people of a town, a message box, the Deluge in a
boss's room. A scene the 68000 cannot draw in a frame is run with the enemies standing still (the Hour Glass's counter), so that both builds show the same
states. The sprite cache's counts (`ste_stats`) say that the blitter really drew.

The models' pictures in the STE's colours (tests/test_ste.py's way) are compared too for the hero.
"""
from __future__ import annotations

import collections
import dataclasses
import os
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
from toolchain import tool as m68k  # noqa: E402  m68k-linux-gnu-*, m68k-elf-* or $TOOLCHAIN_PREFIX

import st_convert as sc  # noqa: E402

ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"


def _needs_hatari() -> bool:
    tos = Path(os.environ.get("TOS") or os.environ.get("TOS_PAL") or "")
    return ROM.is_file() and bool(shutil.which("hatari")) and bool(shutil.which(m68k("as"))) and bool(shutil.which("ca65")) and tos.is_file()


def ste_run(make_args: list[str], pokes: list, captures: list[int], name: str, blitter: bool = True, machine: str = "ste"):
    """test_flow.Run of an STE build in Hatari's STE; `blitter` False builds it with NO_BLITTER=1 (the 68000 draws). `machine` "stblit": the build of the
    ST with a blitter, in Hatari's ST with its blitter."""
    import test_flow as tf
    import test_ste as ts

    args = list(make_args)
    if not blitter:
        defs = [a for a in args if a.startswith("VIEWER_DEFS=")]
        args = [a for a in args if not a.startswith("VIEWER_DEFS=")] + [(defs[0] if defs else "VIEWER_DEFS=") + " --defsym NO_BLITTER=1"]
    with ts.ste_mode(machine):
        return tf.Run(args, pokes, captures, name)


def stats(shot) -> list[int]:
    """The sprite cache's counts: poses drawn from the cache, pictures made, poses left to the 68000, times the pool was emptied."""
    raw = shot.raw("ste_stats", 16)
    return [int.from_bytes(raw[i:i + 4], "big") for i in range(0, 16, 4)]


def u32(shot, name: str) -> int:
    return int.from_bytes(shot.raw(name, 4), "big")


@unittest.skipUnless(_needs_hatari(), "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS)")
class BlitterPictureTests(unittest.TestCase):
    MACHINE = "ste"

    def same_pictures(self, make_args: list[str], pokes: list, first: int, last: int, name: str, least: int = 10, drawn: int = 1, step: int = 1, still: bool = False) -> list:
        """Every VBL from first to last of the scene with the blitter and without: the screens on show at the same VBL and the same update are the same,
        pixel for pixel, and at least `least` of them are compared. `still` (a scene the 68000 cannot draw in a frame, the enemies standing still and no
        box, scroll or camera move): the 68000's picture of the same update, at whatever VBL it came. `drawn`: the least number of poses the blitter drew from its cache in the window."""
        captures = list(range(first, last + 1, step))
        name += "" if self.MACHINE == "ste" else "_" + self.MACHINE
        with_blitter = ste_run(make_args, pokes, captures, name, True, self.MACHINE)
        without = ste_run(make_args, pokes, captures, name + "_68k", False, self.MACHINE)
        self.assertNotIn("ste_stats", without.sym, "the build without the blitter has none of its code")
        compared = 0
        key = lambda shot: (u32(shot, "frame_count"), u32(shot, "upd_count"), u32(shot, "pic_upd"), shot.at("cur_screen"), shot.at("camera"))
        # (a pass that ends after the VBL has counted its picture, pic_upd, but shows it a VBL later: such a capture, where late_frames goes up by the next one, is left out)
        def shown(shots):
            late = [u32(shot, "late_frames") for shot in shots]
            return [shot if i + 1 < len(shots) and late[i + 1] == late[i] else None for i, shot in enumerate(shots)]
        by_update = {}
        for other in shown(without.shots):
            if other is not None:
                by_update.setdefault(key(other)[2:], other)
        for vbl, shot, other in zip(captures, shown(with_blitter.shots), shown(without.shots)):
            if shot is None:
                continue
            if other is None or key(shot) != key(other):                # (one of the two was late: not the same moment)
                other = by_update.get(key(shot)[2:]) if still else None  # (`still`: nothing but the main loop's passes makes pictures: the picture of the same update)
                if other is None:
                    continue
            compared += 1
            bad = [(x, y, shot.rows[y][x], other.rows[y][x]) for y in range(200) for x in range(32, 304) if shot.rows[y][x] != other.rows[y][x]]      # (the playfield and the right margin's first group, which sprites reach into; the HUD's other tiles change a VBL apart when one build is late)
            self.assertEqual(bad[:6], [], f"VBL {vbl}, update {u32(shot, 'pic_upd')}: {len(bad)} pixels differ from the 68000's picture (x, y, blitter, 68000)")
            self.assertEqual(shot.palette, other.palette)
        self.assertGreaterEqual(compared, least, "updates seen in both builds")
        before, after = stats(with_blitter.shots[0]), stats(with_blitter.shots[-1])
        self.assertGreaterEqual(after[0] - before[0], drawn, f"poses drawn by the blitter in the window: {before} to {after}")
        if not still:
            self.assertEqual(u32(with_blitter.shots[0], "late_frames"), u32(with_blitter.shots[-1], "late_frames"), "no late frame with the blitter")
        return with_blitter.shots

    def scene(self, area: int, screen: int, hero: str, defs: str = "") -> list[str]:
        return ["ALL=1", f"AREA={area}", f"SCREEN={screen}", f"HERO={hero}", "WORLD=1", "HUD=80,80,0,0,0"] + ([f"VIEWER_DEFS={defs}"] if defs else [])

    def test_small_enemies_and_the_hero_walking(self) -> None:
        """Eolis screen 4: two Zozuras walk, the hero walks left through them (invincible), his sword swung."""
        pokes = [(300, "w:hero_invinc", 0x7FFF), (330, "joy", 4), (360, "joy", 0x84), (362, "joy", 4), (380, "joy", 8), (400, "joy", 0)]
        self.same_pictures(self.scene(0, 4, "240,144,0,255,0,0,1"), pokes, 320, 420, "shots_blit_eolis4", least=80, drawn=200)

    def test_big_enemies(self) -> None:
        """Mist screen 64 (two big enemies, the dearest scene of the 68000) and screen 38, the enemies standing still so that the 68000 keeps up."""
        for screen, hero in ((64, "64,144"), (38, "16,144")):
            with self.subTest(screen=screen):
                self.same_pictures(self.scene(2, screen, hero + ",2,1,2,0,1"), [(300, "w:hourglass", 0x7FFF), (300, "w:hero_invinc", 0x7FFF)], 320, 350, f"shots_blit_mist{screen}", drawn=60, still=True)

    def test_the_enemies_of_many_screens(self) -> None:
        """A few frames of screens with other kinds: Trunk 29 (three Yuinarus), 26 (Charron and his fireball), Branch 25, Dartmoor 15, the fortress 0."""
        for area, screen, hero in ((1, 29, "16,144"), (1, 26, "64,144"), (5, 25, "16,144"), (6, 23, "16,144"), (7, 15, "208,144"), (7, 0, "240,144")):
            with self.subTest(area=area, screen=screen):
                self.same_pictures(self.scene(area, screen, hero + ",0,255,0,0,1"), [(280, "w:hourglass", 0x7FFF), (280, "w:hero_invinc", 0x7FFF)], 300, 320, "shots_blit_many", drawn=16, still=True)

    def test_the_hero_at_every_pixel_and_cut_at_the_edges(self) -> None:
        """NO_PHYSICS (the stick moves him two pixels a frame anywhere): from the left edge to the right one, where his tiles reach into the right margin, and
        up over the top and down under the bottom of the window, with the Giant Blade and a shield."""
        defs = "--defsym NO_PHYSICS=1"
        self.same_pictures(self.scene(0, 1, "8,100,2,1,2,0,1", defs), [(600, "joy", 8), (740, "joy", 0)], 600, 745, "shots_blit_hero_x", least=120, drawn=200, step=1)
        self.same_pictures(self.scene(0, 1, "100,40,2,1,2,0,0", defs), [(600, "joy", 1), (640, "joy", 2), (760, "joy", 0)], 600, 770, "shots_blit_hero_y", least=70, drawn=100, step=2)

    def test_a_spell_flies(self) -> None:
        """The Deluge and Tilte cast in Eolis screen 4: the spell's pictures, then the explosion (which stays the 68000's)."""
        for magic in (0, 4):
            with self.subTest(magic=magic):
                pokes = [(300, "w:hero_invinc", 0x7FFF), (330, "joy", 0x81), (333, "joy", 0)]
                self.same_pictures(self.scene(0, 4, "200,144,0,255,0,0,0", f"--defsym MAGIC={magic}"), pokes, 325, 380, f"shots_blit_spell{magic}", least=30, drawn=40, still=magic == 4)      # (Tilte's explosion and the HUD's change make late frames at 60 Hz)

    def test_sprites_behind_the_background(self) -> None:
        """Eolis screen 4's pillar: the hero walks behind it and out of it again, then back with the Zozuras about (ste_behind: the blocks' masks take the
        hidden pixels out of the picture)."""
        self.same_pictures(self.scene(0, 4, "120,144,2,1,2,0,1", "--defsym NO_ENEMIES=1"), [(320, "joy", 8), (420, "joy", 0)], 320, 425, "shots_blit_behind", least=80, drawn=100)
        self.same_pictures(self.scene(0, 4, "200,144,0,255,0,0,1"), [(300, "w:hero_invinc", 0x7FFF), (320, "joy", 4), (420, "joy", 0)], 320, 425, "shots_blit_behind2", least=80, drawn=100)

    def test_the_people_of_a_town_and_a_message_box(self) -> None:
        """Eolis screen 1 with its people (one walks); he talks to one: the box, the text and the picture behind it; the box goes."""
        import test_town as tt

        defs = "--defsym NPCS=1 --defsym NO_ENEMIES=1"
        shots = self.same_pictures(["ALL=1", "AREA=0", "SCREEN=1", "HERO=100,144,0,255,0,0,1", "WORLD=1", f"VIEWER_DEFS={defs}"],
                                   [(620, "joy", 8), (660, "joy", 0), (700, "joy", 1), (703, "joy", 0), (760, "joy", 0x80), (763, "joy", 0), (800, "joy", 0x80), (803, "joy", 0)],
                                   600, 860, "shots_blit_town", least=100, drawn=0, step=2)
        self.assertGreater(stats(shots[-1])[1], stats(shots[0])[1] + 50, "the people's pictures are made by the blitter's code each frame")

    def test_a_boss_room_with_the_deluge(self) -> None:
        """Ripasheiku's room (Trunk 21), the Deluge cast at him; he stands still (the Hour Glass's counter), so the 68000 shows the same updates."""
        pokes = [(300, "w:hourglass", 0x7FFF), (300, "w:hero_invinc", 0x7FFF), (330, "joy", 0x81), (333, "joy", 0)]
        self.same_pictures(self.scene(1, 21, "64,144,0,255,0,0,1", "--defsym MAGIC=0"), pokes, 325, 365, "shots_blit_boss", least=10, drawn=40, still=True)


@unittest.skipUnless(_needs_hatari(), "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS)")
class StBlitterPictureTests(BlitterPictureTests):
    """The same scenes in the build of the ST with a blitter fitted (make MACHINE=stblit: BLITTER, the ST's colours, no pads), in Hatari's ST with its blitter on."""
    MACHINE = "stblit"


def scroll_check(way: str, px: int, verbose: bool = False, hz: int = 50, gear: str = "0,255,0") -> dict:
    """A scroll between screens in an STE build with SCROLL_PX=px, every VBL captured. To the side (`right`, `left`: Eolis screen 1, as test_viewer's
    scroll_test): each picture is the two screens side by side at the offset the program reports (`pending_offset`) with the hero at the ROM's place (where
    he ran off + 20 - offset to the right, offset - 20 to the left) in walk frame 1, as the ST builds show him (the ROM changes it every 4 pixels); `up`, `down` (Trunk 3 and 4, as
    vscroll_test): the two playfields one above the other from the line reported (`pending_vtop`), the hero carried by the old picture
    (`st_convert.vscroll_hero_y`). Returns what was seen: the offsets (or lines) in order, the pixels that differ, the late frames, the pixels of a screen
    on show that changed while it was shown, the end state."""
    import faxanadu_maps as fm
    import faxanadu_rom as fr
    import hatari_shot as hs

    rom = fr.Rom(ROM)
    side = way in ("right", "left")
    frames = (256 if side else 208) // px
    captures = list(range(598, 600 + 24 + frames + 12))
    if side:
        right = way == "right"
        args = ["VIEWER_DEFS=--defsym NO_ENEMIES=1", f"SCROLL_PX={px}", f"HERO=144,144,{gear},0,1"] + (["NTSC=1"] if hz == 60 else [])      # (60 Hz: the NTSC build, the USA ROM: the same pictures)
        pokes = [(599, "w:hero_x", 0xF1 if right else 0), (599, "joy", 8 if right else 4), (602, "joy", 0)]
    else:
        down = way == "down"
        start, target = (4, 3) if down else (3, 4)
        args = ["AREA=1", f"SCREEN={start}", f"CAMERA={8 if down else 0}", f"HERO=144,{192 if down else 0},0,255,0,0,1", "VIEWER_DEFS=--defsym NO_PHYSICS=1", f"SCROLL_PX={px}"] + (["NTSC=1"] if hz == 60 else [])
        pokes = [(599, "joy", 2 if down else 1), (602, "joy", 0)]
    import test_cycles as tc
    import test_viewer as tv

    usual = tv.TOS
    if hz == 50:
        tv.TOS = tc.pal_tos()                                           # (the German EmuTOS: 50 Hz, as the author's machine)
    try:
        run = ste_run(args, pokes, captures, f"shots_blit_scroll_{way}{px}")
    finally:
        tv.TOS = usual
    shots = run.shots
    first = shots[0].at("cur_screen")
    seen, bad, drawn_into, poses = [], [], [], set()
    state = dict(hp=16, mp=0, experience=0, gold=0, seconds=0)
    if side:
        left, right_screen = fm.neighbours(rom, fm.area(rom, 0), 1)[:2]
        target = right_screen if right else left
        pal = fm.area(rom, 0).palette_index
        plan = sc.plan_for_set(rom, pal)
    sc.set_ste(True)                                                    # (the models' pictures in the STE's colours: the slots of a set can differ from the ST's)
    for i, shot in enumerate(shots):
        if i + 1 < len(shots):                                           # the playfield of the screen on show is not drawn into before the next VBL
            after = hs.decode_screen(shots[i + 1].ram, shot.video)
            changed = sum(1 for y in range(200) for x in range(32, 288) if after[y][x] != shot.rows[y][x])
            if changed:
                drawn_into.append((captures[i], changed))
        cur = shot.at("cur_screen")
        if side:
            offset = shot.at("pending_offset")
            if cur != first or offset == 0:
                continue
            seen.append(offset)
            x = (shot.at("scroll_x0") + 20 - offset) if right else offset - 20
            hero = sc.Hero(x, 144, *(int(v) for v in gear.split(",")), 1, right)     # walk frame 1 in every step, as the ST builds (scroll_hero)
            poses.add(shot.at("hero_frame"))
            expected = sc.expected_scroll_screen(rom, 0, 1, target, offset, right, 0, hero=hero)
            whole = 16 <= x <= 224                                       # (the port cuts him at the window's edges pixel by pixel; the model wraps an x past 255 round to the left
            his = set() if whole else {line + sc.SPRITE_DY for (_, line) in sc.hero_layer(rom, hero._replace(x=128) if hasattr(hero, '_replace') else dataclasses.replace(hero, x=128), pal, plan)}      # edge, as the ROM's bytes do: there his lines, which his x does not change, are left out)
            wrong = [(px_, y) for y in range(200) for px_ in range(320) if shot.rows[y][px_] != expected[y][px_] and y not in his]
        else:
            top = shot.at("pending_vtop")
            if top == -1:
                continue
            seen.append(top)
            last = 208 if down else sc.CAMERA_MAX
            begin = 8 if down else 208
            hero = sc.Hero(144, sc.vscroll_hero_y(192 if down else 0, down, begin, last, top), 0, 255, 0, 0, True)
            expected = sc.expected_vscroll_screen(rom, 1, start, target, down, top, 0 if down else sc.CAMERA_MAX, state=state, hero=hero)
            wrong = [(px_, y) for y in range(200) for px_ in range(320) if shot.rows[y][px_] != expected[y][px_]]
        if wrong:
            bad.append((captures[i], seen[-1], len(wrong), wrong[:4], sorted(collections.Counter(y for _, y in wrong).items())[:6]))
        if verbose:
            print(captures[i], seen[-1], len(wrong), u32(shot, "late_frames"))
    sc.set_ste(False)
    end = shots[-1]
    return dict(seen=seen, bad=bad, poses=poses, late=u32(end, "late_frames") - u32(shots[0], "late_frames"), drawn_into=drawn_into,
                end=(end.at("cur_screen") != first, end.at("pending_offset"), end.at("pending_vtop"), end.at("hero_x"), end.at("hero_y"), end.at("camera")))


@unittest.skipUnless(_needs_hatari(), "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS)")
class ScrollTests(unittest.TestCase):
    """The STE's scroll between screens (ste_hscroll, ste_vscroll): SCROLL_PX pixels or lines in every frame, every frame's picture the model's, no late
    frame, no screen on show drawn into, and the end state the ST builds'."""

    def side(self, way: str, px: int, hz: int = 50, gear: str = "0,255,0") -> None:
        result = scroll_check(way, px, hz=hz, gear=gear)
        steps = list(range(px, 257, px))
        self.assertEqual(result["bad"][:3], [], "pictures that differ from the model (VBL, offset, pixels)")
        self.assertEqual([o for i, o in enumerate(result["seen"]) if i == 0 or o != result["seen"][i - 1]], steps, "every step, in order")
        self.assertEqual(len(result["seen"]), len(steps), "a step every VBL: 256 / SCROLL_PX VBLs, at 50 and at 60 Hz")
        self.assertEqual(result["late"], 0)
        self.assertEqual(result["drawn_into"], [])
        self.assertEqual(result["end"], (True, 0, -1, 1 if way == "right" else 240, 144, 0))
        self.assertEqual(result["poses"], {1}, "one pose through the scroll, walk frame 1, as on the plain ST (the tester's report on Fax146: his walk looped in every frame)")

    def updown(self, way: str, px: int, hz: int = 50) -> None:
        result = scroll_check(way, px, hz=hz)
        steps = list(range(8 + px, 209, px)) if way == "down" else list(range(208 - px, 7, -px))
        self.assertEqual(result["bad"][:3], [], "pictures that differ from the model (VBL, line, pixels)")
        self.assertEqual([o for i, o in enumerate(result["seen"]) if i == 0 or o != result["seen"][i - 1]], steps, "every step, in order")
        self.assertEqual(result["late"], 0)
        self.assertEqual(result["drawn_into"], [])
        self.assertEqual(result["end"][0:3] + result["end"][4:], (True, 0, -1, 0 if way == "down" else 192, 0 if way == "down" else 8))

    def test_to_the_right_4_pixels_a_frame(self) -> None:
        self.side("right", 4)

    def test_to_the_left_4_pixels_a_frame(self) -> None:
        self.side("left", 4)

    def test_to_the_right_2_pixels_a_frame(self) -> None:
        self.side("right", 2)

    def test_to_the_left_1_pixel_a_frame(self) -> None:
        self.side("left", 1)

    @unittest.skipUnless((ROOT.parent / "ext" / "Faxanadu_USA.nes").is_file(), "needs the USA ROM (ext/Faxanadu_USA.nes)")
    def test_at_60_hz_every_vbl_is_a_step_in_the_ntsc_build(self) -> None:
        """A frame of 60 Hz is 133,600 cycles: the scroll's frame is about 124,000 (the hero's walk frames are pieces of the playfields; the seam's word is
        in the old playfield's dead column). With a shield, armour and the long sword, both ways."""
        self.side("right", 4, hz=60, gear="2,2,3")
        self.side("left", 4, hz=60, gear="2,2,3")

    def test_up_and_down_at_60_hz(self) -> None:
        self.updown("up", 4, hz=60)
        self.updown("down", 4, hz=60)

    def test_up_and_down_4_lines_a_frame(self) -> None:
        self.updown("up", 4)
        self.updown("down", 4)

    def test_down_1_line_a_frame(self) -> None:
        self.updown("down", 1)


@unittest.skipUnless(_needs_hatari(), "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS)")
class CycleTests(unittest.TestCase):
    """The STE's cycle budget (tools/profile_scene.py: Hatari's profiler counts the blitter's bus time with the instruction that started it, so the busy
    cycles of a VBL hold it): Mist 64, a boss's room and the scroll have no late frame at 50 Hz (a frame is 160,256 cycles); at 60 Hz (133,600) the scenes
    have none either, nor has the scroll (about 124,000 cycles a frame)."""

    def frames(self, make_args: list[str], start: int, end: int, pokes: list, name: str, hz: int) -> tuple[list[int], int]:
        import profile_scene as ps
        import test_cycles as tc
        import test_viewer as tv

        old = os.environ.get("FAX_MACHINE")
        os.environ["FAX_MACHINE"] = "ste"
        try:
            sym = ps.build([*make_args, "MACHINE=ste"])
            pieces, late, _ = ps.run(tc.pal_tos() if hz == 50 else tv.TOS, sym, start, end, 1, pokes, ROOT / "build" / name)
        finally:
            if old is None:
                del os.environ["FAX_MACHINE"]
            else:
                os.environ["FAX_MACHINE"] = old
        def busy(r: dict, total: int) -> int:
            # (Hatari's profiler sometimes puts present_swap's wait for the VBL into present_swap's own time instead of wait_shown's: its own work is
            # about 130 cycles, so what is over 200 there is the wait; such a frame looked a whole frame long though its work was like the others')
            return total - ps.waited(r) - max(r.get("present_swap", [0, 0, 0])[2] - 200, 0)
        return [busy(p["routines"], p["total"]) for p in pieces], late[-1] - late[0]

    MIST64 = ["ALL=1", "AREA=2", "SCREEN=64", "HERO=64,144,0,255,0,0,1", "WORLD=1", "HUD=80,80,0,0,0"]
    BOSS = ["ALL=1", "AREA=2", "SCREEN=51", "HERO=40,128,2,2,3,0,1", "WORLD=1", "HUD=80,80,0,0,0"]
    SCROLL = ["VIEWER_DEFS=--defsym NO_ENEMIES=1"]
    SCROLL_POKES = [(599, "x", 0xF1), (599, "joy", 8), (602, "joy", 0)]

    def test_no_late_frame_at_50_hz(self) -> None:
        import test_cycles as tc

        if not tc.pal_tos():
            self.skipTest("needs a 50 Hz TOS image (TOS_PAL, or etos...de.img beside TOS)")
        for name, args, window, pokes, limit in (("mist64", self.MIST64, (430, 480), [], 0.85), ("boss", self.BOSS, (430, 480), [(250, "hero_invinc", 30000)], 0.85),
                                                 ("scroll", self.SCROLL, (600, 700), self.SCROLL_POKES, 0.95)):
            with self.subTest(scene=name):
                busy, late = self.frames(args, *window, pokes, f"shots_blit_cycles_{name}", 50)
                self.assertEqual(late, 0)
                self.assertLess(max(busy), limit * 160_256, sorted(busy)[-5:])

    def test_no_late_frame_at_60_hz(self) -> None:
        for name, args, window, pokes in (("mist64", self.MIST64, (430, 480), []), ("boss", self.BOSS, (430, 480), [(250, "hero_invinc", 30000)])):
            with self.subTest(scene=name):
                busy, late = self.frames(args, *window, pokes, f"shots_blit_cycles60_{name}", 60)
                self.assertEqual(late, 0, sorted(busy)[-5:])
        busy, late = self.frames(self.SCROLL, 620, 700, self.SCROLL_POKES, "shots_blit_cycles60_scroll", 60)
        self.assertEqual(late, 0, sorted(busy)[-5:])
        self.assertLess(max(busy), 128_000, sorted(busy)[-5:])


@unittest.skipUnless(_needs_hatari(), "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS)")
class BlitterModelTests(unittest.TestCase):
    """The converter's pictures in the STE's colours, as tests/test_ste.py compares them: the hero in other equipment at every pixel phase of a group, cut at the
    top and the bottom, at the right margin."""

    def reuse(self, name: str) -> None:
        import test_ste as ts
        import test_viewer as tv

        old = os.environ.get("FAX_MACHINE")
        os.environ["FAX_MACHINE"] = "ste"                                 # (the picture is taken by tools/hatari_shot.py in a process of its own)
        try:
            with ts.ste_mode():
                getattr(tv.ViewerTests(name), name)()
        finally:
            if old is None:
                del os.environ["FAX_MACHINE"]
            else:
                os.environ["FAX_MACHINE"] = old

    def test_the_hero_at_every_pixel_phase(self) -> None:
        self.reuse("test_the_hero_in_other_equipment_and_at_every_pixel_phase_of_a_group")

    def test_the_hero_cut_at_the_top_and_the_bottom(self) -> None:
        self.reuse("test_the_hero_is_cut_at_the_top_and_at_the_bottom_of_the_screen")

    def test_the_hero_at_the_right_margin(self) -> None:
        self.reuse("test_the_hero_at_the_right_edge_leaves_the_hud_in_the_right_margin_whole")


if __name__ == "__main__":
    unittest.main()
