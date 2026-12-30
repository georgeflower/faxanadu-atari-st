"""The zip of a build (`make zip`): the files of the disk image, read back by tools/make_zip.py and written into a .zip with the program at its root
beside DATA and no AUTO folder at all, so that unzipping gives a folder the player runs by hand: FAXANADU.PRG, README.TXT with its DOS line ends, and
every other file in DATA. That those files run is in tests/test_autoboot.py, which unzips the real disk's zip and starts the program in that layout;
here the image is a synthetic one from make_disk.game_files, so no ROM, no Hatari and no build is needed."""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import make_disk  # noqa: E402
import make_zip  # noqa: E402

WORK = ROOT / "build" / "zip_test"
DATA = {"A0P00.DAT": bytes(range(256)) * 7, "TOWN.DAT": b"town town town", "TITLE.DAT": b"t" * 300}


class ZipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if WORK.exists():
            shutil.rmtree(WORK)
        WORK.mkdir(parents=True)
        cls.files = make_disk.game_files(b"\x60\xfe" + bytes(900), (ROOT / "disk" / "README.TXT").read_bytes(),
                                         sorted(DATA.items()))
        cls.image = WORK / "DISK.st"
        cls.image.write_bytes(make_disk.build_disk(cls.files))
        cls.out = WORK / "Fax001.zip"
        subprocess.run([sys.executable, str(ROOT / "tools" / "make_zip.py"), str(cls.out), str(cls.image)], check=True, capture_output=True)

    def test_the_zip_holds_the_disks_files_at_its_root_with_the_program_and_no_auto_folder(self) -> None:
        in_image = list(make_disk.read_disk(self.image.read_bytes()))
        want = [make_zip.zip_name(name) for name in in_image]
        self.assertEqual(want[:1], ["FAXANADU.PRG"], "the program of AUTO sits at the zip's root")
        with zipfile.ZipFile(self.out) as zf:
            self.assertEqual(zf.namelist(), want, "the same files in the same order as in the image, nothing added (no folder of its own)")
            self.assertNotIn("AUTO", [name.split("/")[0] for name in zf.namelist()], "no AUTO folder in the zip")
            self.assertEqual(sorted(zf.namelist()), sorted(["FAXANADU.PRG", "README.TXT"] + ["DATA/" + name for name in DATA]))
            for name, data in self.files:
                self.assertEqual(zf.read(make_zip.zip_name(name)), data, name)

    def test_a_name_clash_at_the_root_stops_the_tool(self) -> None:
        """Two of the disk's files that would land on one name once AUTO is left out (AUTO\\DATA\\D.DAT and DATA\\D.DAT) is an error, not one file
        quietly replacing the other."""
        clash = WORK / "CLASH.st"
        clash.write_bytes(make_disk.build_disk([("AUTO/FAXANADU.PRG", b"\x60\xfe" + bytes(900)), ("AUTO/DATA/D.DAT", b"one" * 100),
                                                ("DATA/D.DAT", b"two" * 100), ("README.TXT", b"readme")]))
        with self.assertRaises(ValueError) as got:
            make_zip.zip_disk(clash, WORK / "CLASH.zip")
        self.assertIn("DATA/D.DAT", str(got.exception))

    def test_the_names_stay_8_3_and_the_readme_keeps_dos_line_ends(self) -> None:
        with zipfile.ZipFile(self.out) as zf:
            for name in zf.namelist():
                make_disk.short_name(name.split("/")[-1])          # raises for anything TOS would not show
            readme = zf.read("README.TXT")
        self.assertIn(b"\r\n", readme)
        self.assertEqual(readme.count(b"\r\n"), readme.count(b"\n"), "no bare line end")

    def test_the_makefile_builds_the_zip_after_the_disk_and_names_it_like_it(self) -> None:
        """`make zip` = the disk build (the program, the sounds from the ROM, the data) and then tools/make_zip.py over the image it wrote; its name
        follows the disk's, so NTSC=1 and MACHINE=... give Fax### NTSC.zip, Fax### 1mb.zip, Fax### STE.zip."""
        text = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^ZIP := \$\(DISK:\.st=\.zip\)$")
        self.assertIn(" zip ", " " + re.search(r"(?m)^\.PHONY: (all disk[^\n]*)", text).group(1) + " ")
        recipe = re.search(r"(?m)^zip: disk\n((?:\t.*\n)+)", text).group(1)
        self.assertIn('make_zip.py "$(ZIP)" "$(DISK)"', recipe)


if __name__ == "__main__":
    unittest.main()
