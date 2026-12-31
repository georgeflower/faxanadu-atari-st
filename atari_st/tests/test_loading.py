"""The start-up's LOADING screen (src/viewer.s, `loading_show`, `loading_hide`) in Hatari.

TOWN.DAT is read into TOS's own screen memory (`town_buf` = `orig_screen`). Before, the word LOADING was drawn on that screen and TOS's colours were put back
before TOWN.DAT was read, so the author saw the file arrive as coloured noise on a white screen. Now the word is on the program's own screen (`buf_a`) and
that is the screen on show while TOWN.DAT is read: the entry of `town_load` is stopped on, and the screen on show must be `buf_a`, black with only the word.

After the loading the start-up draws the first screen of the game (Eolis) while it is on show and starts its song, and then the title takes over. A tester
saw that town and heard a note or two of its song between LOADING and the title (Fax146, the 1 MB blitter build from a hard disk; Hatari shows it in every
build). In a build with the title (DARK_START in src/viewer.s) the colours stay black and the song silent until the title's own: each disk's program is run
from Hatari's hard drive and every VBL from the start to the title is captured."""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"

import test_viewer as tv  # noqa: E402  (the TOS image)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from toolchain import tool as m68k  # m68k-linux-gnu-*, m68k-elf-* or $TOOLCHAIN_PREFIX

NEEDS = ROM.is_file() and shutil.which("hatari") and shutil.which(m68k("as")) and shutil.which("ca65") and tv.TOS.is_file()


@unittest.skipUnless(NEEDS, "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class LoadingTests(unittest.TestCase):
    def test_the_screen_on_show_while_town_dat_is_read_is_the_programs_own_black_one_with_the_word(self) -> None:
        import hatari_shot as hs

        subprocess.run(["make", "-C", str(ROOT), "viewer", "ALL=1", "AREA=0", "SCREEN=1",
                        "VIEWER_DEFS=--defsym NEWGAME=1 --defsym MENU=1 --defsym NPCS=1 --defsym SPLASH=1"], check=True, capture_output=True)
        nm = subprocess.run([m68k("nm"), str(ROOT / "build" / "viewer.elf")], check=True, capture_output=True, text=True).stdout.split("\n")
        sym = {line.split()[2]: int(line.split()[0], 16) for line in nm if len(line.split()) == 3}
        image = (ROOT / "build" / "viewer.bin").read_bytes()
        work = ROOT / "build" / "shots_loading"
        work.mkdir(parents=True, exist_ok=True)
        prg = ROOT / "build" / "VIEWER.PRG"
        hatari = shutil.which("hatari")
        (work / "c0.ini").write_text(f"savebin {work / 'ram0.bin'} 0 $80000\ncont\n", encoding="utf-8")
        hs.run_hatari(hatari, tv.TOS, prg, work, 500, "0", f"b VBL > 499 :once :file {work / 'c0.ini'}\n", None)
        base = (work / "ram0.bin").read_bytes().find(image[sym["start"]:sym["start"] + 48]) - sym["start"]
        self.assertGreater(base, 0)
        (work / "cap.ini").write_text(f"savebin {work / 'ram1.bin'} 0 $80000\nm $ff8200-$ff8260\ncont\n", encoding="utf-8")
        log = hs.run_hatari(hatari, tv.TOS, prg, work, 600, "0", f"b pc = ${base + sym['town_load']:x} :once :file {work / 'cap.ini'}\n", None)
        chunks = re.split(r"(?m)^(?=00FF8200:)", log)[1:]
        self.assertEqual(len(chunks), 1, "the program reached town_load")
        ram = (work / "ram1.bin").read_bytes()
        video = hs.video_base(chunks[0])
        buf_a = int.from_bytes(ram[base + sym["buf_a"]:base + sym["buf_a"] + 4], "big")
        orig = int.from_bytes(ram[base + sym["orig_screen"]:base + sym["orig_screen"] + 4], "big")
        self.assertNotEqual(buf_a, orig)
        self.assertEqual(video, buf_a, "the program's own screen is on show while TOWN.DAT is read, not TOS's, which the file lands in")
        palette = hs.read_palette(chunks[0])
        self.assertEqual(palette[:15], [0] * 15, "black but for colour 15")
        self.assertEqual(palette[15], 0x777)
        rows = hs.decode_screen(ram, video)
        colours = {c for row in rows for c in row}
        self.assertEqual(colours, {0, 15}, "nothing on the screen but the word LOADING")
        self.assertGreater(sum(c == 15 for row in rows for c in row), 100, "the word is there")


    def dark_until_the_title(self, machine: str) -> None:
        import hatari_shot as hs

        work = ROOT / "build" / f"shots_dark_{machine}"
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
        subprocess.run(["make", "-C", str(ROOT), "disk", f"MACHINE={machine}", f"DISK={work / 'D.st'}"], check=True, capture_output=True)
        obj = ROOT / "build" / "obj"
        nm = subprocess.run([m68k("nm"), str(obj / "viewer.elf")], check=True, capture_output=True, text=True).stdout.split("\n")
        sym = {line.split()[2]: int(line.split()[0], 16) for line in nm if len(line.split()) == 3}
        image = (obj / "viewer.bin").read_bytes()
        size = hs.RAM_BYTES[machine]
        vbls = list(range(120, 300))
        script = ""
        for v in vbls:
            (work / f"c{v}.ini").write_text(f"savebin {work / f'ram{v}.bin'} 0 ${size:x}\nm $ff8200-$ff8260\ncont\n", encoding="utf-8")
            script += f"b VBL = {v} :once :file {work / f'c{v}.ini'}\n"
        log = hs.run_hatari(shutil.which("hatari"), tv.TOS, obj / "VIEWER.PRG", work, vbls[-1], "0", script, None, machine=machine)
        chunks = re.split(r"(?m)^(?=00FF8200:)", log)[1:]
        self.assertEqual(len(chunks), len(vbls))
        base, drawn, title = None, False, None
        for v, chunk in zip(vbls, chunks):
            ram = (work / f"ram{v}.bin").read_bytes()
            (work / f"ram{v}.bin").unlink()
            if base is None:
                found = ram.find(image[sym["start"]:sym["start"] + 48])
                if found < 0:
                    continue
                base = found - sym["start"]
            def long(name: str) -> int:
                return int.from_bytes(ram[base + sym[name]:base + sym[name] + 4], "big")
            video = hs.video_base(chunk)
            if not long("buf_a") or video not in (long("buf_a"), long("buf_b")):
                continue                                    # (TOS's screen: the desktop, before the program shows its own)
            palette = hs.read_palette(chunk)
            rows = hs.decode_screen(ram, video)
            shown = {c for row in rows for c in row if palette[c]}
            if any(palette[:15]) and long("sp_pal") and palette == [int.from_bytes(ram[long("sp_pal") + 2 * i:long("sp_pal") + 2 * i + 2], "big") for i in range(16)]:
                title = v                                   # the title's colours: the end of what is looked at
                break
            drawn = drawn or sum(1 for row in rows for c in row if c) > 10000
            with self.subTest(vbl=v):
                self.assertLessEqual(shown, {15}, "nothing shows but the word LOADING in white")
                if shown:
                    self.assertLess(sum(row.count(15) for row in rows), 1000, "only the word")
                out = base + sym["snd_state"] + 34                  # SND_OUT: what was written to the YM last
                self.assertEqual(ram[out + 8:out + 11], bytes(3), "the YM is silent")
        self.assertTrue(drawn, "the first screen was drawn meanwhile (in black)")
        self.assertIsNotNone(title, "the title came")

    def test_the_start_up_shows_nothing_and_plays_nothing_before_the_title_on_each_machine(self) -> None:
        for machine in ("st512", "st1m", "stblit", "ste"):
            with self.subTest(machine=machine):
                self.dark_until_the_title(machine)


if __name__ == "__main__":
    unittest.main()
