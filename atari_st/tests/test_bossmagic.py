"""A spell in a boss room (the author's report on Fax089: "When fighting the first boss, Ripasheiku, and I send Deluge magic the player became invisible. Also,
it looked like Ripasheiku sent Deluge and not a fire ball").

What the ROM does (jsnes, `tools/refnes/boltprobe.mjs`): Ripasheiku's bolt (entity $0A, PPU offset $80 from `Sprite_CastMagic`) is drawn with the common
sprite tiles $80 to $85 (sprite pattern table, the half at $0000), in sprite palette 0: a fireball with a flame behind it (frame 0, tiles $80 to $83) and a
smaller one (frame 1, $84 and $85 and the same upside down). The Deluge is the common tiles $50 to $57, also palette 0: its last picture is a fireball with a
flame as well, so in the ROM too the bolt looks much like a Deluge flying the other way. The port's bolt is that picture (`enemy_data.kind_tiles`).

What made the hero vanish: the room is the dearest scene of the game (Ripasheiku is about 30 tiles; with his bolt, the spell and the hero a pass took more than
the 160,256 cycles of a frame). A pass that ends after the VBL wrote the screen address too late for that VBL, and the old `wait_vbl` did not wait (the VBL it
waited for had come), so the next pass erased and drew into the screen on show for a whole frame: the beam showed the hero erased (he is drawn last). It stayed
so frame after frame, never counted in `late_frames`. Now `present_swap` waits for the VBL after the address is written (`wait_shown`), and the spells are
drawn with the enemies' blitter (`en_blit`, about half the cycles of `blit_tile`).

The tests: jsnes (the bolt's sprites and tiles are the model's in every frame, `kind_tiles`); Hatari (a fight in Ripasheiku's room with the Deluge: in every VBL
the screen on show is not drawn into until the next VBL, and in every VBL where the pass is done it holds the whole hero, the bolt as the ROM draws it and the
Deluge's picture); the boss rooms with the spells (nothing drawn into the screen on show). A pass that is late makes one more update before its picture is
shown (the catch-up, AGENTS.md 5d), so the hero is checked as that picture drew him (`pic_hero`), and the bolt and the spell only in pictures that show the
latest update (`pic_upd`)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"

import test_mattock as tm  # noqa: E402
import test_viewer as tv  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from toolchain import tool as m68k  # m68k-linux-gnu-*, m68k-elf-* or $TOOLCHAIN_PREFIX

E_BOLT, E_RIPASHEIKU = 0x0A, 0x2D
GEAR = (2, 2, 3)                                            # large shield, chain mail... (armour, shield, weapon) as the side-by-side segments of the bosses
DEFS = "--defsym JOYPAD=1 --defsym FLOW=1 --defsym NPCS=1"   # the disk build's game controls and boss room flow (Space casts)
SPACE = 0x39


def casts(vbls, jumps=()):
    """Space (the spell) at each VBL, the stick up (a jump) at each of `jumps`; the hero cannot be hurt (the bolts and the boss would kill him)."""
    pokes = [(250, "w:hero_invinc", 30000)]
    for v in vbls:
        pokes += [(v, "key", SPACE << 8 | 1), (v + 3, "key", SPACE << 8)]
    for v in jumps:
        pokes += [(v, "joy", 0x01), (v + 6, "joy", 0)]
    return sorted(pokes)


@unittest.skipUnless(ROM.is_file() and shutil.which("node") and (ROOT / "tools" / "refnes" / "node_modules").is_dir()
                     and (ROOT / "build" / "refnes" / "ram_labels.json").is_file(), "needs the ROM, node and the harness (tools/refnes)")
class BoltInTheRomTests(unittest.TestCase):
    def test_the_bolt_is_the_common_tiles_from_80_in_every_frame(self) -> None:
        import enemy_data as ed
        import faxanadu_rom as fr
        import faxanadu_sprites as fs

        rom = fr.Rom(ROM)
        out = ROOT / "build" / "boltprobe.json"
        subprocess.run(["node", "boltprobe.mjs", "0", "300", str(out)], cwd=ROOT / "tools" / "refnes", check=True, capture_output=True)
        data = json.loads(out.read_text())
        tiles = ed.kind_tiles(rom, E_BOLT)
        self.assertEqual(ed.TILES_FROM[E_BOLT], ("common", 0x80))
        for n in range(6):                                  # the pattern table holds the common tiles there, as the port takes them
            self.assertEqual(bytes(data["tiles"][(0x80 + n) * 16:(0x81 + n) * 16]), tiles[n], f"tile {0x80 + n:#x}")
        base = rom.byte("SPRITE_APPEARANCE_PHASE_OFFSETS", E_BOLT)
        apps = [fs.appearance(rom, base + k, "TILEINFO_ENTITY_ADDRS") for k in range(2)]
        seen = 0
        for before, now in zip(data["frames"], data["frames"][1:]):
            self.assertEqual(now["half"], 0, "the sprites use the pattern table at $0000")
            bolts = [s for s in before["slots"] if s[0] == E_BOLT]
            oam = sorted((o[3], o[0], o[1], o[2]) for o in now["oam"] if 0x80 <= o[1] < 0x86 and o[0] < 239)
            if not bolts or not oam:
                continue
            self.assertEqual(len(bolts), 1)
            _, x, y, offset = bolts[0]
            self.assertEqual(offset, 0x80, "Sprite_CastMagic's PPU offset")
            wanted = [sorted((sp.x, sp.y, sp.tile + 0x80, sp.attr) for sp in fs.place(app, x, y, flip)) for app in apps for flip in (0, 0x40)]
            self.assertIn(oam, wanted, f"frame {now['f']}")       # (the sprites of a frame are drawn from the place before its update)
            seen += 1
        self.assertGreater(seen, 100, "bolts in flight")
        self.assertGreater(sum(1 for f in data["frames"] if f["spell"][0] == 0), 30, "the Deluge was cast")


@unittest.skipUnless(tm.ROM.is_file() and shutil.which("hatari") and shutil.which(m68k("as")) and shutil.which("ca65") and tv.TOS.is_file(),
                     "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class BossMagicTests(unittest.TestCase):
    run_multi = tm.MattockTests.run_multi

    @classmethod
    def setUpClass(cls) -> None:
        import faxanadu_rom as fr

        cls.rom = fr.Rom(tm.ROM)

    def fight(self, area: int, screen: int, hero: str, spell: int, pokes, first: int, last: int, name: str):
        """One Hatari run, a capture at every VBL from `first` to `last`: [(rows, word, done)], done when the pass that drew the screen on show is over (the
        program waits for the next VBL: the slot it draws into next is not toggled yet, so the screen on show is the slot's), and the count of VBLs in which the
        screen on show was drawn into before the next VBL."""
        import hatari_shot as hs
        import st_convert as sc

        args = ["ALL=1", f"AREA={area}", f"SCREEN={screen}", f"HERO={hero},{GEAR[0]},{GEAR[1]},{GEAR[2]},0,1", "WORLD=1", "HUD=80,80,0,0,0", f"VIEWER_DEFS=--defsym MAGIC={spell} {DEFS}"]
        shots = self.run_multi(args, pokes, list(range(first, last + 1)), name)
        rams, bases = self.last_rams, self.last_bases
        out, drawn = [], []
        for n, (rows, word) in enumerate(shots):
            buf = int.from_bytes(word.raw("buf_b" if word("slot_index") == 0 else "buf_a", 4), "big")
            out.append((rows, word, bases[n] == buf))
            if n + 1 < len(shots):
                after = hs.decode_screen(rams[n + 1], bases[n])
                if any(after[y][x] != rows[y][x] for y in range(sc.ST_TOP, 200) for x in range(sc.ST_LEFT, sc.ST_LEFT + 256)):
                    drawn.append(first + n)
        return out, drawn

    def test_ripasheiku_and_the_deluge_the_hero_on_every_frame_the_bolt_and_the_spell_as_in_the_rom(self) -> None:
        import enemy_data as ed
        import faxanadu_maps as fm
        import faxanadu_sprites as fs
        import st_convert as sc

        rom = self.rom
        pal = fm.area(rom, 2).palette_index
        plan = sc.plan_for_set(rom, pal)
        palettes = sc.sprite_palettes(rom, pal)
        common = fs.common_tiles(rom)
        bolt_tiles = ed.kind_tiles(rom, E_BOLT)
        bolt_apps = [fs.appearance(rom, rom.byte("SPRITE_APPEARANCE_PHASE_OFFSETS", E_BOLT) + k, "TILEINFO_ENTITY_ADDRS") for k in range(2)]
        deluge_apps = [fs.appearance(rom, sc.MAGIC_FIRST_APPEARANCE + k, "TILEINFO_ENTITY_ADDRS") for k in range(4)]

        def screen_layer(layer, camera):
            return {(x + sc.ST_LEFT, line + sc.SPRITE_DY - camera): plan.slot[c & 0x3F] for (x, line), c in layer.items()
                    if sc.ST_TOP <= line + sc.SPRITE_DY - camera < 200 and 0 <= x < 256}

        def box(points, grow=0):
            xs, ys = [x for x, _ in points], [y for _, y in points]
            return (min(xs) - grow, max(xs) + grow, min(ys) - grow, max(ys) + grow) if points else None

        def inside(p, boxes):
            return any(b and b[0] <= p[0] <= b[1] and b[2] <= p[1] <= b[3] for b in boxes)

        def matches(rows, candidates, covered):
            """One of the candidate pictures is on the screen in every pixel that no other sprite covers (and at least 40 such pixels)."""
            for layer in candidates:
                own = [(p, c) for p, c in layer.items() if not inside(p, covered)]
                if len(own) >= 40 and all(rows[y][x] == c for (x, y), c in own):
                    return True
            return False

        shots, drawn = self.fight(2, 51, "40,128", 0, casts((300, 340, 380, 420, 445), jumps=(358, 400)), 296, 470, "shots_bossmagic_ripa")
        self.assertEqual(drawn, [], "VBLs in which the screen on show was drawn into")
        done = hero_ok = bolts = spells = 0
        for n, (rows, word, finished) in enumerate(shots):
            if not finished:
                continue
            done += 1
            camera = word("pic_hero+8")                     # (the hero as the picture on show drew him: a pass that came late made one more update before showing it)
            hero = sc.hero_layer(rom, sc.Hero(word("pic_hero"), word("pic_hero+2"), *GEAR, word("pic_hero+6"), bool(word("pic_hero+4"))), pal, plan)
            hero = {(x, line + sc.SPRITE_DY - camera): c for (x, line), c in hero.items() if sc.ST_TOP <= line + sc.SPRITE_DY - camera < 200 and sc.ST_LEFT <= x < sc.ST_LEFT + 256}
            with self.subTest(vbl=296 + n, what="hero"):
                if word("pic_hero+6") != 7:                     # (climbing: the picture is mirrored by the tick)
                    self.assertGreater(len(hero), 100)
                    missing = [p for p, c in hero.items() if rows[p[1]][p[0]] != c]
                    self.assertEqual(missing[:5], [], f"{len(missing)} of his {len(hero)} pixels are not on the screen on show")
                    hero_ok += 1
            if word.raw("upd_count", 4) != word.raw("pic_upd", 4):
                continue                                    # the enemies and the spell are an update ahead of the picture (caught up): only the hero is checked
            slots = word.raw("enemies", 8 * 30)
            boss = [box([(slots[i * 30 + 2] + sc.ST_LEFT + dx, slots[i * 30 + 4] + sc.SPRITE_DY + 32 - camera + dy) for dx in (-8, 40) for dy in (-8, 56)])
                    for i in range(8) if slots[i * 30] == E_RIPASHEIKU]
            spell = word("spell_state")
            sx, sy, sflip = word("spell_state+4"), word("spell_state+8"), 0x40 if word.raw("spell_state", 4)[3] & 0x40 else 0
            spell_box = box([(sx + sc.ST_LEFT + dx, sy + sc.SPRITE_DY + 32 - camera + dy) for dx in (-8, 24) for dy in (-8, 24)]) if spell >= 0 else None
            bolt_boxes = []
            for i in range(8):
                if slots[i * 30] != E_BOLT:
                    continue
                x, y = slots[i * 30 + 2], slots[i * 30 + 4]
                bolt_boxes.append(box([(x + sc.ST_LEFT + dx, y + sc.SPRITE_DY + 32 - camera + dy) for dx in (-8, 24) for dy in (-8, 24)]))
                candidates = [screen_layer(fs.sprite_layer(fs.place(app, x, y, flip), bolt_tiles, palettes), camera) for app in bolt_apps for flip in (0, 0x40)]
                covered = [box(list(hero), 1), spell_box, *boss]
                if all(len([p for p in c if not inside(p, covered)]) >= 40 for c in candidates):
                    with self.subTest(vbl=296 + n, what="bolt"):
                        self.assertTrue(matches(rows, candidates, covered), f"the bolt at {x},{y} is not the ROM's picture")
                        bolts += 1
            if spell == 0:
                candidates = [screen_layer(fs.sprite_layer(fs.place(app, sx, sy, sflip), common, palettes), camera) for app in deluge_apps]
                covered = [box(list(hero), 1), *boss, *bolt_boxes]
                if all(len([p for p in c if not inside(p, covered)]) >= 40 for c in candidates):
                    with self.subTest(vbl=296 + n, what="Deluge"):
                        self.assertTrue(matches(rows, candidates, covered), f"the Deluge at {sx},{sy} is not one of its pictures")
                        spells += 1
        self.assertGreater(done, 100, "VBLs with the pass done")
        self.assertGreater(hero_ok, 100)
        self.assertGreater(bolts, 20, "the bolt checked")
        self.assertGreater(spells, 20, "the Deluge checked")

    BOSS_ROOMS = ((2, 51, "40,128"), (6, 18, "16,144"), (6, 22, "16,144"), (7, 7, "16,144"), (6, 30, "144,144"), (7, 0, "144,144"), (7, 1, "16,144"), (7, 5, "16,144"))

    def test_the_boss_rooms_with_the_spells_never_draw_into_the_screen_on_show(self) -> None:
        """Ripasheiku with each of the five spells, then Borabohra, King Grieve, Pakukame, Rokusutahn, Shadow Eura, Zoradohna and Zorugeriru with the spells in turn
        (Thunder, Fire, Death, Tilte, Deluge, Thunder, Fire), each cast three times and a jump between."""
        scenes = [(self.BOSS_ROOMS[0], spell) for spell in range(5)] + [(room, (k + 1) % 5) for k, room in enumerate(self.BOSS_ROOMS[1:])]
        for (area, screen, hero), spell in scenes:
            with self.subTest(area=area, screen=screen, spell=spell):
                shots, drawn = self.fight(area, screen, hero, spell, casts((300, 325, 350), jumps=(338,)), 298, 368, "shots_bossmagic_rooms")
                self.assertEqual(drawn, [], "VBLs in which the screen on show was drawn into")
                self.assertGreater(sum(1 for _, _, done in shots if done), 20)

if __name__ == "__main__":
    unittest.main()
