"""The builds for the bigger machines (AGENTS.md 5l): `make MACHINE=st1m` (an ST with 1 MB, disk "Fax### 1mb.st") and `make MACHINE=ste` (an STE with 1 MB and
the blitter, "Fax### STE.st"); plain `make` is the 512 KB disk as before.

- The Makefile: the disk names (also with NTSC=1: "Fax### 1mb NTSC.st", "Fax### STE NTSC.st") and the defsyms (MEM1M=1 and the store's size for st1m, STE=1 for ste).
- The start-up's checks (src/machine.s, `mach_check`): the 1 MB build on a 512 KB ST and the STE build on an ST say so and wait for a key; on their own
  machines they start.
- No disk after the start-up (MEM1M): every .DAT file but TOWN.DAT is in memory (the store), and a door into a building and a way out to another area make no
  GEMDOS call at all (Hatari's GEMDOS trace, switched on just before the stick is pushed) and show the new screen this many VBLs after the push.
- Each disk boots in Hatari on its machine (no hard drive), the title starts a new game and the hero walks.

`machine` in `hatari_shot.run_hatari` and `test_viewer.ViewerTests.run_scenario` (or FAX_MACHINE) runs any scene on st512, st1m or ste."""
from __future__ import annotations

import os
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
from toolchain import tool as m68k  # noqa: E402  m68k-linux-gnu-*, m68k-elf-* or $TOOLCHAIN_PREFIX

NEEDS = ROM.is_file() and shutil.which("hatari") and shutil.which(m68k("as")) and shutil.which("ca65") and tv.TOS.is_file()
UP, RIGHT, FIRE = 1, 8, 0x80
# The VBLs from the push (Up at the building's door; B at the gate of Eolis, which takes the key) to the first VBL that shows the new screen (its
# colours on): the package from memory, unpacked and attached, and the drawing (these builds have no FLOW, so no fade). The 512 KB build takes 40 and
# 68 in the same scenes with Hatari's hard drive, whose reads cost no time; on a floppy the reads are seconds.
DOOR_VBLS = {"building": 38, "area": 66}
DOOR_VBLS_STE = {"building": 38, "area": 67}      # (the STE: a VBL more into another area since the blitter, src/steblit.s: the package's work ends just behind a VBL)


def build_number() -> str:
    count = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return f"{int(count or 0):03d}"


def symbols(elf: Path) -> dict[str, int]:
    nm = subprocess.run([m68k("nm"), str(elf)], check=True, capture_output=True, text=True).stdout.split("\n")
    return {line.split()[2]: int(line.split()[0], 16) for line in nm if len(line.split()) == 3}


class MachineMakeTests(unittest.TestCase):
    """What the Makefile does with MACHINE (make -n: nothing is built)."""

    def dry(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["make", "-n", "-C", str(ROOT), "disk", *args], capture_output=True, text=True)

    def test_each_machine_and_speed_has_its_own_disk_name(self) -> None:
        n = build_number()
        for args, tag in (((), ""), (("MACHINE=st512",), ""), (("MACHINE=st1m",), " 1mb"), (("MACHINE=ste",), " STE"),
                          (("NTSC=1",), " NTSC"), (("NTSC=1", "MACHINE=st1m"), " 1mb NTSC"), (("NTSC=1", "MACHINE=ste"), " STE NTSC")):
            with self.subTest(args=args):
                out = self.dry(*args).stdout
                self.assertIn(f"build/Fax{n}{tag}.st", out)

    def test_the_defsyms_of_each_machine(self) -> None:
        plain = self.dry().stdout
        self.assertNotIn("MEM1M", plain)
        self.assertNotIn("STE=1", plain)
        self.assertNotIn("STORE_BYTES", plain)
        st1m = self.dry("MACHINE=st1m").stdout
        self.assertIn("--defsym MEM1M=1", st1m)
        self.assertIn("--defsym STORE_BYTES=", st1m)
        self.assertIn("--defsym HERO_SHIFT=1", st1m)               # (the hero's images shifted in advance: the 1 MB ST only, src/heroshift.s)
        self.assertNotIn("HERO_SHIFT", plain)
        ste = self.dry("MACHINE=ste").stdout
        self.assertIn("--defsym STE=1", ste)                       # (STE implies MEM1M in src/viewer.s)
        self.assertIn("--defsym STORE_BYTES=", ste)
        self.assertNotIn("HERO_SHIFT", ste)

    def test_an_unknown_machine_stops_the_build(self) -> None:
        result = self.dry("MACHINE=falcon")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("st512", result.stderr)


@unittest.skipUnless(NEEDS, "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class MachineStartTests(unittest.TestCase):
    """mach_check: the message on the wrong machine (the program waits for a key, the game does not start), the game on the right one."""

    def start(self, build: str, machine: str, name: str) -> tuple[dict, int, bytes, str]:
        """The build with the disk's world (every package: a small build would fit 512 KB) on `machine`, to VBL 700 with Hatari's GEMDOS trace."""
        import hatari_shot as hs

        subprocess.run(["make", "-C", str(ROOT), "viewer", "ALL=1", "AREA=0", "SCREEN=1", "WORLD=1,2,3,5,6,7", f"MACHINE={build}"], check=True,
                       capture_output=True)
        sym = symbols(ROOT / "build" / "viewer.elf")
        image = (ROOT / "build" / "viewer.bin").read_bytes()
        work = ROOT / "build" / name
        work.mkdir(parents=True, exist_ok=True)
        (work / "c0.ini").write_text(f"savebin {work / 'ram0.bin'} 0 ${hs.RAM_BYTES[machine]:x}\ncont\n", encoding="utf-8")
        log = hs.run_hatari(shutil.which("hatari"), tv.TOS, ROOT / "build" / "VIEWER.PRG", work, 700, "0",
                            f"b VBL > 699 :once :file {work / 'c0.ini'}\n", "gemdos", machine=machine)
        ram = (work / "ram0.bin").read_bytes()
        base = ram.find(image[sym["start"]:sym["start"] + 48]) - sym["start"]
        self.assertGreater(base, 0, "the program is in memory")
        return sym, base, ram, log

    def said(self, log: str, base: int, sym: dict, message: str) -> None:
        shown = [int(m, 16) for m in re.findall(r"Cconws\(0x([0-9a-fA-F]+)\)", log)]
        self.assertIn(base + sym[message], shown, f"the program wrote {message}")
        self.assertIn("Cnecin", log.split(f"Cconws(0x{base + sym[message]:X})")[-1], "and waits for a key")

    def frames(self, ram: bytes, base: int, sym: dict) -> int:
        return int.from_bytes(ram[base + sym["frame_count"]:base + sym["frame_count"] + 4], "big")

    def test_the_1_mb_build_on_a_512_kb_st_says_it_needs_1_mb(self) -> None:
        sym, base, ram, log = self.start("st1m", "st512", "shots_machine_st1m_on_512")
        self.said(log, base, sym, "mach_no_memory")
        self.assertEqual(self.frames(ram, base, sym), 0, "the game did not start")

    def test_the_ste_build_on_an_st_with_1_mb_says_it_needs_an_ste(self) -> None:
        sym, base, ram, log = self.start("ste", "st1m", "shots_machine_ste_on_st")
        self.said(log, base, sym, "mach_no_ste")
        self.assertEqual(self.frames(ram, base, sym), 0, "the game did not start")

    def test_each_build_starts_on_its_own_machine(self) -> None:
        for machine in ("st1m", "ste"):
            with self.subTest(machine=machine):
                sym, base, ram, log = self.start(machine, machine, f"shots_machine_{machine}_start")
                self.assertNotIn("Cnecin", log, "no message")
                self.assertGreater(self.frames(ram, base, sym), 0, "the game runs")


@unittest.skipUnless(NEEDS, "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class MachineDoorTests(unittest.TestCase):
    """MEM1M: the packages come from memory. The scenes of test_viewer's building door and the gate of Eolis, on the 1 MB machines."""

    SCENES = {
        "building": (["ALL=1", "AREA=0", "SCREEN=1", "HERO=48,144,0,255,0,0,1", "WORLD=1", "VIEWER_DEFS=--defsym NO_ENEMIES=1"],
                     [(599, "joy", UP), (602, "joy", 0)], (4, 24, 0)),
        "area": (["ALL=1", "AREA=0", "SCREEN=8", "HERO=192,144,0,255,0,0,1", "WORLD=1", "VIEWER_DEFS=--defsym NO_ENEMIES=1 --defsym ITEM=7"],
                 [(599, "joy", UP), (602, "joy", 0), (620, "b", 1), (623, "b", 0)], (1, 6, 0)),
    }

    def run_door(self, scene: str, machine: str) -> tuple[dict, int, bytes, str, list[list[int]]]:
        """The scene with Hatari's GEMDOS trace switched on at VBL 590 (after the start-up) and the colours of every VBL from the push to 120 after it."""
        import hatari_shot as hs

        args, pokes, _ = self.SCENES[scene]
        make_args = [*args, f"MACHINE={machine}"]
        subprocess.run(["make", "-C", str(ROOT), "viewer", *make_args], check=True, capture_output=True)
        sym = symbols(ROOT / "build" / "viewer.elf")
        image = (ROOT / "build" / "viewer.bin").read_bytes()
        work = ROOT / "build" / f"shots_machine_{scene}_{machine}"
        work.mkdir(parents=True, exist_ok=True)
        prg = ROOT / "build" / "VIEWER.PRG"
        hatari = shutil.which("hatari")
        size = hs.RAM_BYTES[machine]
        (work / "c0.ini").write_text(f"savebin {work / 'ram0.bin'} 0 ${size:x}\ncont\n", encoding="utf-8")
        hs.run_hatari(hatari, tv.TOS, prg, work, 500, "0", f"b VBL > 499 :once :file {work / 'c0.ini'}\n", None, machine=machine)
        base = (work / "ram0.bin").read_bytes().find(image[sym["start"]:sym["start"] + 48]) - sym["start"]
        self.assertGreater(base, 0)
        delay = tv.START_DELAY
        script = ""
        (work / "trace.ini").write_text("trace gemdos\ncont\n", encoding="utf-8")
        script += f"b VBL > {590 + delay} :once :file {work / 'trace.ini'}\n"
        for i, (vbl, what, value) in enumerate(pokes):
            at = base + sym["input_state"] + (259 if what == "joy" else 264 + 0x38)
            (work / f"poke{i}.ini").write_text(f"memwrite ${at:x} 0x{value:02x}\ncont\n", encoding="utf-8")
            script += f"b VBL > {vbl + delay} :once :file {work / f'poke{i}.ini'}\n"
        push = pokes[-2][0] if scene == "area" else pokes[0][0]
        last = push + delay + 120
        for vbl in range(push + delay, last):
            (work / f"pal{vbl}.ini").write_text("m $ff8240-$ff8260\ncont\n", encoding="utf-8")
            script += f"b VBL > {vbl} :once :file {work / f'pal{vbl}.ini'}\n"
        (work / "cap.ini").write_text(f"savebin {work / 'ram1.bin'} 0 ${size:x}\nm $ff8200-$ff8260\ncont\n", encoding="utf-8")
        script += f"b VBL > {last} :once :file {work / 'cap.ini'}\n"
        log = hs.run_hatari(hatari, tv.TOS, prg, work, last + 1, "0", script, None, machine=machine)
        palettes = [hs.read_palette(chunk) for chunk in re.split(r"(?m)^(?=00FF8240:)", log)[1:]]
        return sym, base, (work / "ram1.bin").read_bytes(), log, palettes

    def check(self, scene: str, machine: str) -> None:
        sym, base, ram, log, palettes = self.run_door(scene, machine)
        word = lambda name: int.from_bytes(ram[base + sym[name]:base + sym[name] + 2], "big", signed=True)
        self.assertEqual((word("cur_area"), word("cur_pal"), word("cur_screen")), self.SCENES[scene][2], "through the door")
        self.assertIn("trace gemdos", log)
        calls = re.findall(r"^GEMDOS 0x\w+ \w+\(.*$", log, re.M)
        self.assertEqual(calls, [], "no GEMDOS call after the start-up")
        self.assertEqual(len(palettes), 121)
        black = next(i for i, p in enumerate(palettes) if not any(p))
        shown = next(i for i, p in enumerate(palettes) if i > black and any(p[:15]))
        self.assertEqual(shown, (DOOR_VBLS_STE if machine == "ste" else DOOR_VBLS)[scene], f"the new screen {shown} VBLs after the push (black from {black})")

    def test_a_door_into_a_building_reads_nothing_from_the_disk(self) -> None:
        for machine in ("st1m", "ste"):
            with self.subTest(machine=machine):
                self.check("building", machine)

    def test_a_way_out_to_another_area_reads_nothing_from_the_disk(self) -> None:
        for machine in ("st1m", "ste"):
            with self.subTest(machine=machine):
                self.check("area", machine)


@unittest.skipUnless(NEEDS, "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class MachineDiskTests(unittest.TestCase):
    """The disk of each machine boots from the floppy (TOS runs AUTO\\FAXANADU.PRG), reads every data file into memory, and plays."""

    def boot(self, machine: str) -> None:
        import hatari_shot as hs
        import make_disk

        work = ROOT / "build" / f"shots_machine_disk_{machine}"
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
        image = work / "BOOT.st"
        subprocess.run(["make", "-C", str(ROOT), "disk", f"MACHINE={machine}", f"DISK={image}"], check=True, capture_output=True)
        files = make_disk.read_disk(image.read_bytes())
        obj = ROOT / "build" / "obj"
        sym = symbols(obj / "viewer.elf")
        program = (obj / "viewer.bin").read_bytes()
        caps = (2400, 2500, 4390, 4600)
        size = hs.RAM_BYTES[machine]
        script = ""
        for n, vbl in enumerate(caps):
            (work / f"c{n}.ini").write_text(f"savebin {work / f'ram{n}.bin'} 0 ${size:x}\ncont\n", encoding="utf-8")
            script += f"b VBL = {vbl} :once :file {work / f'c{n}.ini'}\n"
        # the stick's byte is found from the first capture's base: a second run with the pokes (fire on the title at 2600, right from 4400)
        (work / "dbg.ini").write_text(script, encoding="utf-8")
        command = [shutil.which("hatari"), "--tos", str(tv.TOS), *hs.machine_args(machine, "0"), "--fast-forward", "true", "--fastfdc", "true",
                   "--sound", "off", "--disable-video", "true", "--disk-a", str(image), "--parse", str(work / "dbg.ini"), "--run-vbls", "2450"]
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        subprocess.run(command, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL, env=env)
        ram = (work / "ram0.bin").read_bytes()
        base = ram.find(program[sym["start"]:sym["start"] + 48]) - sym["start"]
        self.assertGreater(base, 0, "TOS ran the program from AUTO")
        joy = base + sym["input_state"] + 259
        for n, (vbl, value) in enumerate(((2600, FIRE), (2604, 0), (4400, RIGHT))):
            (work / f"p{n}.ini").write_text(f"memwrite ${joy:x} 0x{value:02x}\ncont\n", encoding="utf-8")
            script += f"b VBL = {vbl} :once :file {work / f'p{n}.ini'}\n"
        (work / "dbg.ini").write_text(script, encoding="utf-8")
        command[command.index("--run-vbls") + 1] = str(caps[-1] + 50)
        subprocess.run(command, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL, env=env)
        rams = [(work / f"ram{n}.bin").read_bytes() for n in range(len(caps))]

        def at(n: int, name: str, size: int = 4, offset: int = 0) -> int:
            a = base + sym[name] + offset
            return int.from_bytes(rams[n][a:a + size], "big", signed=size == 2)

        self.assertNotEqual(at(1, "town_ptr"), 0, "TOWN.DAT was loaded")
        self.assertGreater(at(1, "frame_count"), at(0, "frame_count"), "the program runs")
        store, kept = at(1, "store_base"), []
        while rams[1][store]:
            name = rams[1][store:store + 14].split(b"\0")[0].decode()
            length = int.from_bytes(rams[1][store + 14:store + 18], "big")
            self.assertEqual(rams[1][store + 18:store + 18 + length], files["DATA/" + name], name)
            kept.append(name)
            store += 18 + length + (length & 1)
        self.assertEqual(sorted(kept), sorted(n[5:] for n in files if n.startswith("DATA/") and n != "DATA/TOWN.DAT"),
                         "every data file but TOWN.DAT is in memory")
        self.assertEqual((at(2, "cur_area", 2), at(2, "cur_screen", 2), at(2, "hero_x", 2)), (0, 0, 16), "a new game: Eolis screen 0, x 16")
        self.assertGreater(at(3, "hero_x", 2), 16, "he walks right")
        self.assertEqual(at(3, "hero_dead", 2), 0)
        self.assertGreater(at(3, "frame_count"), at(2, "frame_count"), "still running")

    def test_the_1_mb_st_disk_boots_and_plays(self) -> None:
        self.boot("st1m")

    def test_the_ste_disk_boots_and_plays(self) -> None:
        self.boot("ste")


if __name__ == "__main__":
    unittest.main()
