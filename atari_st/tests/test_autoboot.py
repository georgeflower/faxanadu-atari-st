"""The game's disk boots: Hatari starts from the floppy image `make disk` writes (no hard drive, nothing started by hand), TOS runs
A:\\AUTO\\FAXANADU.PRG, and the program finds its data files in the disk's DATA folder (the start-up makes it the current folder: `data_dirs` in
src/viewer.s tries DATA, then \\DATA, then \\): the first package and TOWN.DAT are loaded and the program's own VBL counts. The disk holds the program in
AUTO, README.TXT in the root and every other file in DATA. `make zip` writes those files into a .zip besides the image with the program at its root and
no AUTO folder (a zip is unzipped and run by hand, not booted): the unzipped folder still holds every byte of the game, and a floppy with its program put
back into AUTO boots the same way. Two more floppies start the program through a small launcher in AUTO that does what the desktop does (Dsetpath to the
program's folder, Pexec; Hatari's own hard drive does not follow Dsetpath for Pexec, so it is a floppy): the program in a folder of its own with the data
in \\DATA (double clicked in A:\\AUTO), and the zip's own layout, the program and DATA side by side in one game folder, as on a hard disk."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
ROM = ROOT.parent / "ext" / "Faxanadu_Europe.nes"
OBJ = ROOT / "build" / "obj"          # where `make disk` builds the program (build/ itself gets only the image)

import test_viewer as tv  # noqa: E402  (the TOS image)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from toolchain import tool as m68k  # m68k-linux-gnu-*, m68k-elf-* or $TOOLCHAIN_PREFIX

NEEDS = ROM.is_file() and shutil.which("hatari") and shutil.which(m68k("as")) and shutil.which("ca65") and tv.TOS.is_file()

LAUNCHER = """
    .text
start:
    movea.l 4(%sp), %a0
    move.l #0x400, -(%sp)
    move.l %a0, -(%sp)
    clr.w -(%sp)
    move.w #0x4A, -(%sp)
    trap #1                         | Mshrink: room for the game
    lea 12(%sp), %sp
    pea path(%pc)
    move.w #0x3B, -(%sp)
    trap #1                         | Dsetpath("\\\\GAME"), as the desktop does for a program in a folder
    addq.l #6, %sp
    pea env(%pc)
    pea env(%pc)
    pea name(%pc)
    clr.w -(%sp)
    move.w #0x4B, -(%sp)
    trap #1                         | Pexec(0, "FAXANADU.PRG")
    lea 16(%sp), %sp
    clr.w -(%sp)
    trap #1
path: .asciz "\\\\GAME"
name: .asciz "FAXANADU.PRG"
env:  .byte 0, 0
    .even
"""


def hatari(image: Path, script: Path, vbls: int) -> None:
    command = [shutil.which("hatari"), "--tos", str(tv.TOS), "--machine", "st", "--memsize", "0", "--fast-forward", "true", "--fastfdc", "true",
               "--sound", "off", "--disable-video", "true", "--disk-a", str(image), "--parse", str(script), "--run-vbls", str(vbls)]
    subprocess.run(command, capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL,
                   env=dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy"))


@unittest.skipUnless(NEEDS, "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class AutoBootTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import make_disk
        import make_zip

        cls.work = ROOT / "build" / "shots_autoboot"
        if cls.work.exists():
            shutil.rmtree(cls.work)
        cls.work.mkdir(parents=True)
        cls.image = cls.work / "BOOT.st"
        cls.zip = cls.work / "BOOT.zip"           # `make zip` builds the disk and writes the .zip of its files
        subprocess.run(["make", "-C", str(ROOT), "zip", f"DISK={cls.image}", f"ZIP={cls.zip}"], check=True, capture_output=True)
        cls.files = make_disk.read_disk(cls.image.read_bytes())
        cls.in_zip = {make_zip.zip_name(n): b for n, b in cls.files.items()}      # the zip's names: the disk's, AUTO left out
        nm = subprocess.run([m68k("nm"), str(OBJ / "viewer.elf")], check=True, capture_output=True, text=True).stdout.split("\n")
        cls.sym = {line.split()[2]: int(line.split()[0], 16) for line in nm if len(line.split()) == 3}
        cls.program = (OBJ / "viewer.bin").read_bytes()

    def base(self, ram: bytes) -> int:
        start = self.program[self.sym["start"]:self.sym["start"] + 48]
        return ram.find(start) - self.sym["start"]

    def long(self, ram: bytes, base: int, name: str) -> int:
        return int.from_bytes(ram[base + self.sym[name]:base + self.sym[name] + 4], "big")

    def launched(self, name: str, files: dict[str, bytes]) -> tuple[bytes, int]:
        """The RAM at VBL 2500 of a floppy with `files` and the launcher in AUTO, and where the program is in it."""
        import make_disk

        work = self.work / name
        work.mkdir()
        (work / "launch.s").write_text(LAUNCHER, encoding="utf-8")
        subprocess.run([m68k("as"), "-m68000", "-o", str(work / "launch.o"), str(work / "launch.s")], check=True)
        subprocess.run([m68k("objcopy"), "-O", "binary", str(work / "launch.o"), str(work / "launch.bin")], check=True)
        subprocess.run([sys.executable, str(ROOT / "tools" / "make_prg.py"), str(work / "launch.bin"), str(work / "LAUNCH.PRG")], check=True)
        files = dict(files, **{"AUTO/LAUNCH.PRG": (work / "LAUNCH.PRG").read_bytes()})
        floppy = work / "LAUNCH.st"
        floppy.write_bytes(make_disk.build_disk(list(files.items())))
        (work / "c0.ini").write_text(f"savebin {work / 'ram0.bin'} 0 $80000\ncont\n", encoding="utf-8")
        script = work / "dbg.ini"
        script.write_text(f"b VBL = 2500 :once :file {work / 'c0.ini'}\n", encoding="utf-8")
        hatari(floppy, script, 2550)
        ram = (work / "ram0.bin").read_bytes()
        return ram, self.base(ram)

    def test_the_disk_holds_the_program_in_auto_the_readme_in_the_root_and_the_rest_in_data(self) -> None:
        self.assertIn("AUTO/FAXANADU.PRG", self.files)
        self.assertEqual(sorted(n for n in self.files if "/" not in n), ["README.TXT"], "nothing but README.TXT in the root")
        self.assertEqual([n for n in self.files if n.startswith("AUTO/")], ["AUTO/FAXANADU.PRG"])
        data = sorted(n[5:] for n in self.files if n.startswith("DATA/"))
        self.assertEqual(len(data) + 2, len(self.files), "every other file is in DATA")
        for name in ("TOWN.DAT", "TITLE.DAT", "INTRO.DAT", "OUTRO.DAT", "A0P00.DAT"):
            self.assertIn(name, data)
        self.assertEqual(sorted(p.name for p in OBJ.glob("*.DAT")), data, "the build's data files, all of them")

    def boots(self, image: Path, name: str) -> None:
        """Hatari starts from `image` with nothing else in it: the program is in memory (TOS ran A:\\AUTO\\FAXANADU.PRG), TOWN.DAT was found in the
        disk's DATA folder and the program's own VBL counts."""
        work = self.work / name
        work.mkdir()
        caps = (2400, 2500)
        for n, vbl in enumerate(caps):
            (work / f"c{n}.ini").write_text(f"savebin {work / f'ram{n}.bin'} 0 $80000\ncont\n", encoding="utf-8")
        script = work / "dbg.ini"
        script.write_text("".join(f"b VBL = {vbl} :once :file {work / f'c{n}.ini'}\n" for n, vbl in enumerate(caps)), encoding="utf-8")
        hatari(image, script, caps[-1] + 50)
        rams = [(work / f"ram{n}.bin").read_bytes() for n in range(len(caps))]
        base = self.base(rams[0])
        self.assertGreater(base, 0, "the program is in memory: TOS ran it from AUTO")
        self.assertNotEqual(self.long(rams[1], base, "town_ptr"), 0, "TOWN.DAT was found in DATA and loaded")
        self.assertGreater(self.long(rams[1], base, "frame_count"), self.long(rams[0], base, "frame_count"), "the program runs (its VBL counts)")

    def test_the_disk_boots_into_the_game_from_its_auto_folder(self) -> None:
        self.boots(self.image, "boot")

    def test_the_zip_of_the_disk_holds_its_files_with_the_program_at_the_root_and_boots_from_a_floppy(self) -> None:
        """`make zip` writes the image's files into a .zip with the program at the root beside DATA and no AUTO folder: that is the layout a hard disk
        wants, and the game folder test below runs it. For a floppy the program has to go back into AUTO, which is the one thing the player moves by
        hand; a floppy written from the unzipped files with that done boots into the game, so the zip lost nothing but the folder."""
        import make_disk

        with zipfile.ZipFile(self.zip) as zf:
            self.assertEqual(sorted(zf.namelist()), sorted(self.in_zip), "the disk's files, AUTO left out")
            self.assertEqual({n: zf.read(n) for n in zf.namelist()}, self.in_zip, "the same bytes")
            self.assertFalse([n for n in zf.namelist() if n.startswith("AUTO/")], "no AUTO folder in the zip")
            self.assertIn("FAXANADU.PRG", zf.namelist(), "the program at the root, beside DATA")
            unzipped = self.work / "unzipped"
            zf.extractall(unzipped)
        tree = {str(p.relative_to(unzipped)).replace(os.sep, "/"): p.read_bytes() for p in sorted(unzipped.rglob("*")) if p.is_file()}
        self.assertEqual(tree, self.in_zip, "unzipped, the names and the folders are the zip's")
        floppy = self.work / "UNZIP.st"
        floppy.write_bytes(make_disk.build_disk([("AUTO/" + n if n == "FAXANADU.PRG" else n, b) for n, b in tree.items()]))
        self.boots(floppy, "unzipped_boot")

    def test_the_program_started_in_a_folder_of_its_own_finds_its_data_in_the_disks_data_folder(self) -> None:
        """Double clicked on the desktop the program starts with its own folder (A:\\AUTO) as the current one (the author saw "The package file ... is
        missing" once); there is no DATA in it, so the start-up takes \\DATA."""
        files = dict(self.files)
        files["GAME/FAXANADU.PRG"] = files.pop("AUTO/FAXANADU.PRG")
        ram, base = self.launched("desk", files)
        self.assertGreater(base, 0, "the program is running")
        self.assertNotEqual(self.long(ram, base, "town_ptr"), 0, "TOWN.DAT was found in \\DATA and loaded")

    def test_the_program_in_a_game_folder_finds_the_data_folder_beside_it(self) -> None:
        """The zip's layout on a hard disk: \\GAME\\FAXANADU.PRG and \\GAME\\DATA side by side, nothing else in the root: the start-up takes DATA in the
        current folder."""
        files = {"GAME/" + n: b for n, b in self.in_zip.items()}
        self.assertIn("GAME/FAXANADU.PRG", files)
        self.assertFalse(any(n.startswith("DATA/") for n in files))
        ram, base = self.launched("folder", files)
        self.assertGreater(base, 0, "the program is running")
        self.assertNotEqual(self.long(ram, base, "town_ptr"), 0, "TOWN.DAT was found in \\GAME\\DATA and loaded")


if __name__ == "__main__":
    unittest.main()
