"""The two screens start in one 64 KB bank wherever TOS puts the program (`buffers_place` in src/viewer.s), so no frame shows anything but buf_a or buf_b.

The author saw a frame of colourful noise now and then on Fax095 (a real ST and Steem). The screen address is two registers, the high byte ($FF8201) and the
middle one ($FF8203), and `show_screen` writes them one after the other. The shifter takes the address at the end of the vertical sync, where the VBL
comes: when that falls between the two writes it shows the new middle byte with the old high byte for a whole frame, 64 KB away from both screens. That
can only happen when the two screens' high bytes differ, which depended on where TOS put the program: the screens simply followed the image. In Hatari a
resident program in AUTO (a Ptermres of `keep` bytes) moves the program up as another TOS or an AUTO program would; with 16 KB the old layout put buf_a
at $39500 and buf_b at $41200, and Mist 38 at 60 Hz (passes over a frame, the catch-up at work) showed $49500 for one frame at VBL 8909: the VBL came
between the middle byte's write (frame cycle 133,636) and the high byte's.

- The placement: for keeps that put the first free byte at every kind of place in a 64 KB bank (the screens first, the playfields first, the hero's data
  first with a gap), buf_a and buf_b share their high byte, the playfields are one behind the other, nothing overlaps and all of it fits BUFFER_BYTES.
- Every VBL of long runs shows buf_a or buf_b (Hatari's latched address, `info video`), with the hero hit and knocked back by the enemies of Mist 38,
  at 60 Hz where nearly every pass catches up, with the program where the old layout split the screens."""
from __future__ import annotations

import re
import shutil
import struct
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from toolchain import tool as m68k  # noqa: E402

import test_viewer as tv  # noqa: E402

MIST38 = ["ALL=1", "AREA=2", "SCREEN=38", "HERO=16,144,0,255,0,0,1", "WORLD=1", "HUD=80,80,0,0,0", "VIEWER_DEFS=--defsym JOYPAD=1 --defsym NPCS=1"]


def keep_prg(n: int) -> bytes:
    """A program for AUTO that stays resident with n bytes: the programs started after it are put about n bytes higher."""
    code = struct.pack(">HHHLHHH", 0x3F3C, 0, 0x2F3C, n, 0x3F3C, 0x31, 0x4E41)        # Ptermres(n, 0)
    return struct.pack(">HLLLLLLH", 0x601A, len(code), 0, 0, 0, 0, 0, 1) + code


@unittest.skipUnless(tv.ROM.is_file() and shutil.which("hatari") and shutil.which(m68k("as")) and shutil.which("ca65") and tv.TOS.is_file(),
                     "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS)")
class ScreenBankTests(unittest.TestCase):
    built = None

    def build(self, args) -> dict:
        if ScreenBankTests.built != args:
            subprocess.run(["make", "-C", str(ROOT), "viewer", *args], check=True, capture_output=True)
            ScreenBankTests.built = args
        nm = subprocess.run([m68k("nm"), str(ROOT / "build" / "viewer.elf")], check=True, capture_output=True, text=True).stdout.split("\n")
        return {line.split()[2]: int(line.split()[0], 16) for line in nm if len(line.split()) == 3}

    def run_keep(self, sym, keep, ram, name, last, pokes=(), every=None):
        """Starts the build with `keep` bytes resident before it; returns (the RAM at VBL 300, the program's place, the address shown at each VBL of
        `every` (first, last) or [])."""
        import hatari_shot as hs

        work = ROOT / "build" / name
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
        files = {"AUTO/KEEP.PRG": keep_prg(keep)} if keep else None
        prg = ROOT / "build" / "VIEWER.PRG"
        (work / "c0.ini").write_text(f"savebin {work / 'ram0.bin'} 0 ${0x80000 if ram == '0' else 0x100000:x}\ncont\n", encoding="utf-8")
        hs.run_hatari("hatari", tv.TOS, prg, work, 300, ram, f"b VBL > 299 :once :file {work / 'c0.ini'}\n", None, files=files)
        image = (ROOT / "build" / "viewer.bin").read_bytes()
        ram0 = (work / "ram0.bin").read_bytes()
        base = ram0.find(image[sym["start"]:sym["start"] + 48]) - sym["start"]
        self.assertGreater(base, 0, "the program is in memory")
        if not every:
            return ram0, base, []
        script = f"b VBL > {every[0]} :once :quiet :file {work / 's.ini'}\n"
        (work / "s.ini").write_text(f"b VBL ! VBL :quiet :file {work / 'v.ini'}\ncont\n", encoding="utf-8")
        (work / "v.ini").write_text("info video\ncont\n", encoding="utf-8")
        for i, (vbl, label, value) in enumerate(pokes):
            (work / f"p{i}.ini").write_text(f"memwrite ${base + sym[label]:x} 0x{(value >> 8) & 255:02x} 0x{value & 255:02x}\ncont\n", encoding="utf-8")
            script += f"b VBL > {vbl} :once :quiet :file {work / f'p{i}.ini'}\n"
        log = hs.run_hatari("hatari", tv.TOS, prg, work, last, ram, script, None, files=files)
        return ram0, base, [int(x, 16) for x in re.findall(r"^Video base   : 0x([0-9a-f]+)", log, re.M)]

    @staticmethod
    def long(ram, base, sym, label) -> int:
        return int.from_bytes(ram[base + sym[label]:base + sym[label] + 4], "big")

    def test_the_two_screens_start_in_one_64k_bank_wherever_the_program_is(self) -> None:
        sym = self.build(MIST38)
        ram0, base, _ = self.run_keep(sym, 0, "1", "shots_bank_0", 300)
        first = (base + sym["image_size"] + 255) & ~255                     # (base is the image's first byte, behind the basepage)
        orders = set()
        for target in (0x0000, 0x4000, 0x8100, 0x8400, 0xB000, 0xB400, 0xC800, 0xF800):    # (where the first free byte comes in its 64 KB bank)
            keep = (target - first) % 0x10000
            keep += 0x10000 if keep < 0x1000 else 0
            with self.subTest(target=hex(target)):
                ram, base, _ = self.run_keep(sym, keep, "1", "shots_bank", 300)
                at = {label: self.long(ram, base, sym, label) for label in ("buf_a", "buf_b", "pf_ptr", "next_ptr", "hero_ram", "margin_ptr")}
                start = (base + sym["image_size"] + 255) & ~255
                self.assertEqual(at["buf_a"] >> 16, at["buf_b"] >> 16, f"buf_a {at['buf_a']:#x}, buf_b {at['buf_b']:#x}")
                self.assertEqual(at["buf_b"], at["buf_a"] + sym["SCREEN_BYTES"])
                self.assertEqual(at["next_ptr"], at["pf_ptr"] + sym["REGION_BYTES"])
                self.assertEqual(at["margin_ptr"], at["hero_ram"] + sym["HERO_RAM_BYTES"])
                self.assertEqual(at["buf_a"] & 255, 0)
                spans = sorted([(at["buf_a"], 2 * sym["SCREEN_BYTES"]), (at["pf_ptr"], 2 * sym["REGION_BYTES"]),
                                (at["hero_ram"], sym["HM_BYTES"])])   # the hero, the margin copy, the timers' pictures
                for (a, n), (b, _) in zip(spans, spans[1:]):
                    self.assertLessEqual(a + n, b, "nothing overlaps")
                self.assertGreaterEqual(spans[0][0], start)
                self.assertLessEqual(spans[-1][0] + spans[-1][1], start + sym["BUFFER_BYTES"] - 256, "it fits BUFFER_BYTES")
                pkg = self.long(ram, base, sym, "pkg_buf")
                self.assertEqual(pkg, spans[-1][0] + spans[-1][1], "the package room follows")
                orders.add(min(at, key=at.get))
        self.assertEqual(orders, {"buf_a", "pf_ptr", "hero_ram"}, "every order was used")

    def test_every_frame_shows_one_of_the_two_screens(self) -> None:
        # Mist 38 at 60 Hz with 16 KB resident in AUTO (the old layout: buf_a $39500, buf_b $41200), 12,000 VBLs with the hero invincible; then 600
        # VBLs in which the enemies hit him and knock him back (he dies at the end of them). The address the shifter takes is read at every VBL.
        sym = self.build(MIST38)
        for name, last, pokes in (("long", 12300, [(270, "hero_invinc", 30000)]), ("hit", 800, [])):
            with self.subTest(run=name):
                ram, base, shown = self.run_keep(sym, 16384, "0", f"shots_bank_{name}", last, pokes, (300, last))
                screens = {self.long(ram, base, sym, "buf_a"), self.long(ram, base, sym, "buf_b")}
                self.assertGreater(len(shown), last - 300 - 10)
                other = [(300 + i, hex(a)) for i, a in enumerate(shown) if a not in screens]
                self.assertEqual(other[:5], [], f"{len(other)} frames showed another address")
                self.assertGreater(min(shown.count(s) for s in screens), (last - 300) // 4, "both screens were shown")


if __name__ == "__main__":
    unittest.main()
