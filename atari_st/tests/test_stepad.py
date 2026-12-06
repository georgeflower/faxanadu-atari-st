"""The STE build's Jaguar pads (src/stepad.s, the hook in src/frame.s's input_poll; AGENTS.md section 8, "The STE joypads").

Two parts. The register decoding and the merge into the pad run on machine68k with a fake register file at $FF9200/$FF9202 (the rows as the STE's
enhanced joystick ports give them, pad A and pad B): every button lands on its bit, both pads count, and the buttons act as the keys they stand for,
with the stick and the keyboard working at the same time (the model of tests/test_joypad.py with the pad's keys added). Then the STE test build in
Hatari (--machine ste): with no pad attached nothing is pressed, and (where Xvfb and libXtst are there to press Hatari's keys for its pad emulation,
--joy2 keys) the pad's Right walks the hero and its A makes him jump. Needs what tests/test_joypad.py needs.
"""
from __future__ import annotations

import ctypes
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import test_frame as tfr  # noqa: E402  (the machine68k helpers)
import test_joypad as tj  # noqa: E402  (the model of the JOYPAD mapping)
import test_viewer as tv  # noqa: E402  (the TOS image)
from toolchain import tool as m68k  # noqa: E402

N_A, N_B, N_SELECT, N_START, N_UP, N_DOWN, N_LEFT, N_RIGHT = tj.N_A, tj.N_B, tj.N_SELECT, tj.N_START, tj.N_UP, tj.N_DOWN, tj.N_LEFT, tj.N_RIGHT
IN_PAD, IN_PAD_NEW, IN_QUIT, IN_ESCB, IN_KEYS = 260, 261, 262, 263, 264
IN_STEPAD, IN_STEA = 396, 400
K_PADA = 0x7F
# the matrix: (row, what) for every button; what is "b0" (the first button line, only Pause), "b1" (the second) or the line 0-3 (bits 8-11 of $FF9202)
MATRIX = {"pause": (0, "b0"), "a": (0, "b1"), "up": (0, 0), "down": (0, 1), "left": (0, 2), "right": (0, 3),
          "b": (1, "b1"), "*": (1, 0), "7": (1, 1), "4": (1, 2), "1": (1, 3),
          "c": (2, "b1"), "0": (2, 0), "8": (2, 1), "5": (2, 2), "2": (2, 3),
          "option": (3, "b1"), "#": (3, 0), "9": (3, 1), "6": (3, 2), "3": (3, 3)}
# ste_pad's bits: six a row, row r from bit 6r: the first button line, the second, the four lines
BIT = {name: 6 * row + (0 if what == "b0" else 1 if what == "b1" else 2 + what) for name, (row, what) in MATRIX.items()}
# the keys the buttons are (src/stepad.s ste_keys)
KEY = {"up": tj.K_UP, "down": tj.K_DOWN, "left": tj.K_LEFT, "right": tj.K_RIGHT, "a": K_PADA, "b": tj.K_ALT, "c": tj.K_SPACE, "pause": tj.K_RETURN,
       "option": tj.K_TAB, "#": tj.K_ESC}


class FakePorts:
    """The STE's enhanced joystick ports with a Jaguar pad in each: the select lines written at $FF9202 (pad A bits 0-3, pad B 4-7, 0 selects a row),
    the two button lines read at $FF9200 (pad A bits 0-1, pad B 2-3) and the four lines at $FF9202 (pad A bits 8-11, pad B 12-15), 0 = down."""

    def __init__(self) -> None:
        self.down: list[set[str]] = [set(), set()]
        self.select = 0xFFFF
        self.reads: list[tuple[int, int]] = []

    def rows(self, pad: int) -> list[int]:
        sel = (self.select >> (4 * pad)) & 15
        return [r for r in range(4) if not sel & (1 << r)]

    def read(self, addr: int) -> int:
        self.reads.append((addr, self.select))
        if addr == 0xFF9200:
            value = 0xFFFF
            for pad in (0, 1):
                for name in self.down[pad]:
                    row, what = MATRIX[name]
                    if row in self.rows(pad) and what in ("b0", "b1"):
                        value &= ~(1 << (2 * pad + (0 if what == "b0" else 1)))
            return value
        if addr == 0xFF9202:
            value = 0xFFFF
            for pad in (0, 1):
                for name in self.down[pad]:
                    row, what = MATRIX[name]
                    if row in self.rows(pad) and isinstance(what, int):
                        value &= ~(1 << (8 + 4 * pad + what))
            return value
        return 0xFFFF

    def write(self, addr: int, value: int) -> None:
        if addr == 0xFF9202:
            self.select = value & 0xFFFF


class PadModel(tj.Model):
    """test_joypad's model with the pad's A: a key that is A in the pad (key_map), and in the game a new A in the poll it goes down (the jump)."""

    def poll(self, game: bool, joy: int, keys: set[int], a_new: bool = False) -> tuple[int, int]:
        pad = 0
        for bit, flag in ((tj.UP, N_UP), (tj.DOWN, N_DOWN), (tj.LEFT, N_LEFT), (tj.RIGHT, N_RIGHT)):
            if joy & bit:
                pad |= flag
        for scan, flag in ((tj.K_UP, N_UP), (tj.K_DOWN, N_DOWN), (tj.K_LEFT, N_LEFT), (tj.K_RIGHT, N_RIGHT), (tj.K_RETURN, N_START),
                           (tj.K_TAB, N_SELECT), (K_PADA, N_A)):
            if scan in keys:
                pad |= flag
        fire, space, alt = bool(joy & tj.FIRE), tj.K_SPACE in keys, tj.K_ALT in keys
        if not game:
            if fire or space:
                pad |= N_A
            if alt:
                pad |= N_B
        else:
            if fire or alt:
                pad |= N_B
            self.count = min(self.count + 1, 4) if pad & N_UP else 0
            if space:
                pad |= N_UP | N_B
            elif pad & N_B and not self.pad & N_B and pad & N_UP:
                pad = (pad & ~N_UP) | N_A
            if pad & N_UP:
                pad |= N_A
        new = pad & ~self.pad & 0xFF
        if int(game) != self.mode:
            self.mode = int(game)
            new = 0
            if game and self.count:
                self.count = 4
        elif game:
            new &= ~(N_UP | N_A) & 0xFF
            if a_new:
                new |= N_A
            if self.count == 1:
                new |= N_UP
        self.pad, self.new = pad, new
        return pad, new


@unittest.skipUnless(tfr.toolchain_ok(), "needs the m68k binutils and machine68k")
class DecodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import machine68k as m

        cls.m = m
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        (tmp / "t.s").write_text('    .text\n    .include "frame.s"\n    .include "stepad.s"\n', encoding="utf-8")
        subprocess.run([m68k("as"), "-m68000", "--defsym", "JOYPAD=1", "--defsym", "STE=1", "-I", str(ROOT / "src"), "-o", str(tmp / "t.o"), str(tmp / "t.s")],
                       check=True, capture_output=True)
        subprocess.run([m68k("ld"), "-T", str(ROOT / "link.ld"), "-nostdlib", "-e", "0", "-o", str(tmp / "t.elf"), str(tmp / "t.o")], check=True, capture_output=True)
        subprocess.run([m68k("objcopy"), "-O", "binary", str(tmp / "t.elf"), str(tmp / "t.bin")], check=True)
        cls.image = (tmp / "t.bin").read_bytes()
        names = subprocess.run([m68k("nm"), str(tmp / "t.elf")], check=True, capture_output=True, text=True).stdout.split("\n")
        cls.sym = {line.split()[2]: int(line.split()[0], 16) + tfr.LOAD for line in names if len(line.split()) == 3}
        cls.helper = tfr.InputTests("test_joystick_one_makes_the_pad")
        cls.helper.m, cls.helper.image, cls.helper.sym = m, cls.image, cls.sym

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def setUp(self) -> None:
        m = self.m
        self.mc = m.Machine(m.CPUType.M68000, 1024)                     # 1 MB of RAM: $FF0000 on is the fake register page
        self.mc.mem.w_block(tfr.LOAD, self.image)
        self.ports = FakePorts()
        self.funcs = (self.ports.read, self.ports.write)                 # (kept: machine68k does not hold a reference to them)
        for width in (0, 1, 2):
            self.mc.mem.set_special_range_read_func(0xFF0000, width, self.funcs[0])
            self.mc.mem.set_special_range_write_func(0xFF0000, width, self.funcs[1])
        self.model = PadModel()
        self.joy = 0
        self.keys: set[int] = set()
        self.pad_keys: set[int] = set()
        self.before = 0

    def state(self, offset: int, size: int = 1) -> int:
        a = self.sym["input_state"] + offset
        return self.mc.mem.r32(a) if size == 4 else self.mc.mem.r8(a)

    def press(self, *names: str, pad: int = 0) -> None:
        self.ports.down[pad] |= set(names)

    def release(self, *names: str, pad: int = 0) -> None:
        self.ports.down[pad] -= set(names)

    def poll(self, game: bool = False, joy: int | None = None, down: tuple[int, ...] = (), up: tuple[int, ...] = ()) -> tuple[int, int]:
        data: list[int] = []
        if joy is not None:
            self.joy = joy
            data += [0xFF, joy]
        for k in down:
            self.keys.add(k)
            data.append(k)
        for k in up:
            self.keys.discard(k)
            data.append(k | 0x80)
        self.helper.feed(self.mc, data)
        self.helper.call(self.mc, "input_poll_game" if game else "input_poll")
        return self.state(IN_PAD), self.state(IN_PAD_NEW)

    def bits(self) -> int:
        return self.state(IN_STEPAD, 4)

    # ------------------------------------------------------------------------------------------------------ the registers
    def test_no_pad_reads_nothing(self) -> None:
        for game in (False, True, True, False):
            self.assertEqual(self.poll(game), (0, 0))
        self.assertEqual(self.bits(), 0)
        self.assertEqual(self.state(IN_STEA), 0)
        self.assertEqual(self.state(IN_QUIT), 0)
        self.assertFalse(any(self.state(IN_KEYS + k) for k in KEY.values()), "no key made")

    def test_each_button_of_each_pad_is_its_bit(self) -> None:
        for pad in (0, 1):
            for name, bit in BIT.items():
                self.ports.down = [set(), set()]
                self.press(name, pad=pad)
                self.poll()
                self.assertEqual(self.bits(), 1 << bit, f"pad {'AB'[pad]} {name}")
        self.ports.down = [{"up", "a"}, {"c", "#", "3"}]
        self.poll()
        self.assertEqual(self.bits(), (1 << BIT["up"]) | (1 << BIT["a"]) | (1 << BIT["c"]) | (1 << BIT["#"]) | (1 << BIT["3"]), "both pads count as one")

    def test_one_row_of_each_pad_at_a_time_and_word_accesses(self) -> None:
        self.press("right")
        self.ports.reads.clear()
        self.poll()
        selects = sorted({sel for _, sel in self.ports.reads})
        self.assertEqual(selects, [0xFF77, 0xFFBB, 0xFFDD, 0xFFEE], "the four rows, the same row of both pads")
        self.assertEqual(len(self.ports.reads), 8, "two reads a row")

    # ------------------------------------------------------------------------------------------------------ the merge
    def test_the_pad_in_the_menus(self) -> None:
        self.poll()
        self.press("a")
        self.assertEqual(self.poll(), (N_A, N_A), "A chooses")
        self.release("a")
        self.assertEqual(self.poll(), (0, 0))
        self.press("c")
        self.assertEqual(self.poll(), (N_A, N_A), "C is Space: it chooses too")
        self.release("c")
        self.press("b")
        self.assertEqual(self.poll(), (N_B, N_B), "B goes back")
        self.release("b")
        self.press("pause", "option", "down")
        self.assertEqual(self.poll(), (N_START | N_SELECT | N_DOWN,) * 2, "Pause is Start (Return), Option Select (Tab), the d-pad the arrows")
        self.release("pause", "option", "down")
        self.assertEqual(self.poll(), (0, 0))

    def test_the_pad_in_the_game(self) -> None:
        self.poll(True)
        self.press("a")
        self.assertEqual(self.poll(True), (N_A, N_A), "A pressed: a new A, the jump")
        self.assertEqual(self.poll(True), (N_A, 0), "held: A held (the wing boots), not new")
        self.release("a")
        self.assertEqual(self.poll(True), (0, 0))
        self.press("b")
        self.assertEqual(self.poll(True), (N_B, N_B), "B: the sword")
        self.release("b")
        self.poll(True)
        self.press("c")
        self.assertEqual(self.poll(True), (N_UP | N_B | N_A, N_B), "C is Space: Up and B held, the spell")
        self.release("c")
        self.poll(True)
        self.press("up")
        self.assertEqual(self.poll(True), (N_UP | N_A, N_UP), "the d-pad's Up is the stick's: a new Up (door, person, the jump of the stick)")
        self.release("up")
        self.poll(True)
        self.press("a")
        self.poll(False)
        self.assertEqual(self.poll(True), (N_A, 0), "A still down after a box: no jump (a change of mode makes no button new)")

    def test_hash_is_esc(self) -> None:
        self.poll(True)
        self.press("#")
        self.poll(True)
        self.assertEqual(self.state(IN_QUIT), 0xFF, "the Esc menu")
        self.assertTrue(self.state(IN_KEYS + tj.K_ESC))
        self.release("#")
        self.poll(True)
        self.assertEqual(self.state(IN_KEYS + tj.K_ESC), 0, "let go: the key is up (the Esc menu waits for that)")
        self.mc.mem.w8(self.sym["input_state"] + IN_QUIT, 0)
        self.mc.mem.w8(self.sym["input_state"] + IN_ESCB, 1)             # a box of the game: Esc is B there
        self.poll()
        self.press("#")
        self.assertEqual(self.poll(), (N_B, N_B), "in a box # is B: back, no")
        self.assertEqual(self.state(IN_QUIT), 0)

    def test_the_stick_and_the_keys_work_beside_the_pad(self) -> None:
        self.poll(True)
        self.press("right")
        self.assertEqual(self.poll(True, joy=tj.FIRE), (N_RIGHT | N_B, N_RIGHT | N_B))
        self.assertEqual(self.poll(True, down=(tj.K_LEFT,)), (N_RIGHT | N_B | N_LEFT, N_LEFT))
        self.release("right")
        self.assertEqual(self.poll(True, joy=0, up=(tj.K_LEFT,)), (0, 0))

    def test_the_model_and_the_code_agree_on_random_play(self) -> None:
        """The pad's buttons are keys in the model (test_joypad's), A a key of its own; stick, keys and pad pressed at random. (A key held on the
        keyboard and on the pad at once is up when either lets go: the pad makes key presses and releases. The play leaves that out.)"""
        rng = random.Random(7)
        names = ["up", "down", "left", "right", "a", "b", "c", "pause", "option", "#", "5"]
        last: set[str] = set()
        for _ in range(500):
            game = rng.random() < 0.75
            joy = rng.choice((0, 0, tj.UP, tj.FIRE, tj.DOWN | tj.FIRE, tj.LEFT)) if rng.random() < 0.4 else None
            held = {KEY[n] for n in self.ports.down[0] | self.ports.down[1] if n in KEY}
            toggles = [k for k in (tj.K_UP, tj.K_DOWN, tj.K_RIGHT, tj.K_SPACE, tj.K_ALT) if rng.random() < 0.1 and k not in held]
            down = tuple(k for k in toggles if k not in self.keys)
            up = tuple(k for k in toggles if k in self.keys)
            for name in names:
                if rng.random() < 0.12 and KEY.get(name) not in self.keys | set(down) | set(up):
                    self.ports.down[rng.randrange(2)] ^= {name}
            now = self.ports.down[0] | self.ports.down[1]
            if joy is not None:
                self.joy = joy
            keys = (self.keys | set(down)) - set(up)
            pad_keys = {KEY[n] for n in now if n in KEY and n != "#"}
            a_new = "a" in now and "a" not in last
            last = now
            self.mc.mem.w8(self.sym["input_state"] + IN_QUIT, 0)
            got = self.poll(game, joy, down, up)
            want = self.model.poll(game, self.joy, keys | pad_keys, a_new)
            self.assertEqual(got, want, f"game={game} joy={self.joy:#x} keys={sorted(keys)} pad={sorted(now)}")


# ---------------------------------------------------------------------------------------------------------- Hatari
NEEDS = tj.NEEDS
DEFS = "--defsym JOYPAD=1 --defsym NO_ENEMIES=1"                  # with MACHINE=ste (STE=1 and the rest of the STE build)


def x_ok() -> bool:
    if not shutil.which("Xvfb"):
        return False
    try:
        ctypes.cdll.LoadLibrary("libX11.so.6")
        ctypes.cdll.LoadLibrary("libXtst.so.6")
    except OSError:
        return False
    return True


class XKeys:
    """Key presses through XTest on an Xvfb display: what Hatari's keyboard emulation of the pad (--joy2 keys: the arrow keys, right Control = A) reads."""

    def __init__(self, display: str) -> None:
        self.X = ctypes.cdll.LoadLibrary("libX11.so.6")
        self.T = ctypes.cdll.LoadLibrary("libXtst.so.6")
        self.X.XOpenDisplay.restype = ctypes.c_void_p
        self.X.XOpenDisplay.argtypes = [ctypes.c_char_p]
        self.X.XStringToKeysym.restype = ctypes.c_ulong
        self.X.XStringToKeysym.argtypes = [ctypes.c_char_p]
        self.X.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        self.X.XKeysymToKeycode.restype = ctypes.c_ubyte
        self.X.XFlush.argtypes = [ctypes.c_void_p]
        self.X.XCloseDisplay.argtypes = [ctypes.c_void_p]
        self.T.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        self.T.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
        self.d = None
        for _ in range(50):
            self.d = self.X.XOpenDisplay(display.encode())
            if self.d:
                break
            time.sleep(0.1)
        assert self.d, "Xvfb did not start"
        self.T.XTestFakeMotionEvent(self.d, -1, 40, 40, 0)                # the pointer over Hatari's window (no window manager: the focus follows it)
        self.X.XFlush(self.d)

    def key(self, name: str, down: bool) -> None:
        code = self.X.XKeysymToKeycode(self.d, self.X.XStringToKeysym(name.encode()))
        self.T.XTestFakeKeyEvent(self.d, code, 1 if down else 0, 0)
        self.X.XFlush(self.d)

    def close(self) -> None:
        self.X.XCloseDisplay(self.d)


@unittest.skipUnless(NEEDS, "needs the ROM, cc65, hatari, the m68k binutils and a TOS image (TOS or TOS_PAL)")
class HatariTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        subprocess.run(["make", "-C", str(ROOT), "viewer", "ALL=1", "AREA=0", "SCREEN=1", f"VIEWER_DEFS={DEFS}", "MACHINE=ste"], check=True, capture_output=True)
        nm = subprocess.run([m68k("nm"), str(ROOT / "build" / "viewer.elf")], check=True, capture_output=True, text=True).stdout.split("\n")
        cls.sym = {line.split()[2]: int(line.split()[0], 16) for line in nm if len(line.split()) == 3}
        cls.image = (ROOT / "build" / "viewer.bin").read_bytes()
        cls.work = ROOT / "build" / "shots_stepad"
        if cls.work.exists():
            shutil.rmtree(cls.work)
        cls.work.mkdir(parents=True)
        cls.prg = cls.work / "VIEWER.PRG"
        shutil.copy(ROOT / "build" / "VIEWER.PRG", cls.prg)
        for data in (ROOT / "build").glob("*.DAT"):
            shutil.copy(data, cls.work / data.name)

    def script(self, work: Path, captures: list[int]) -> str:
        text = ""
        for i, vbl in enumerate(captures):
            (work / f"cap{i}.ini").write_text(f"savebin {work / f'ram_{i}.bin'} 0 $80000\ncont\n", encoding="utf-8")
            text += f"b VBL > {vbl} :once :file {work / f'cap{i}.ini'}\n"
        return text

    def rams(self, work: Path, n: int) -> list[dict[str, int]]:
        out = []
        for i in range(n):
            ram = (work / f"ram_{i}.bin").read_bytes()
            start = self.sym["start"]
            base = ram.find(self.image[start:start + 48]) - start
            self.assertGreater(base, 0)

            def at(name: str, offset: int = 0, size: int = 2, ram=ram, base=base) -> int:
                a = base + self.sym[name] + offset
                return int.from_bytes(ram[a:a + size], "big", signed=size == 2)
            out.append({"x": at("hero_x"), "y": at("hero_y") if "hero_y" in self.sym else at("hero_x", 2), "pad": at("input_state", IN_PAD, 1),
                        "bits": at("input_state", IN_STEPAD, 4), "quit": at("input_state", IN_QUIT, 1),
                        "keys": sum(at("input_state", IN_KEYS + k, 1) != 0 for k in KEY.values())})
        return out

    def test_with_no_pad_attached_nothing_is_pressed(self) -> None:
        import hatari_shot as hs

        work = self.work / "nopad"
        work.mkdir(exist_ok=True)
        captures = [600, 700, 800]
        hs.run_hatari(shutil.which("hatari"), tv.TOS, self.prg, work, max(captures) + 1, "0", self.script(work, captures), None,
                      extra=["--joy2", "none", "--joy3", "none"], machine="ste")
        for state in self.rams(work, len(captures)):
            self.assertEqual(state, {"x": 144, "y": 144, "pad": 0, "bits": 0, "quit": 0, "keys": 0})

    def run_x(self, name: str, presses: list[tuple[float, str, bool]], captures: list[int]) -> list[dict[str, int]]:
        """Hatari at real speed on an Xvfb display, pad A emulated with the keyboard; presses = (seconds after the start, X key name, down)."""
        import hatari_shot as hs

        work = self.work / name
        (work / "hd" / "DATA").mkdir(parents=True, exist_ok=True)
        shutil.copy(self.prg, work / "hd" / self.prg.name)
        for data in self.work.glob("*.DAT"):
            shutil.copy(data, work / "hd" / "DATA" / data.name)
        (work / "dbg.ini").write_text(self.script(work, captures), encoding="utf-8")
        display = f":{90 + os.getpid() % 100}"
        xvfb = subprocess.Popen(["Xvfb", display, "-screen", "0", "800x600x24"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            keys = XKeys(display)
            env = {k: v for k, v in os.environ.items() if not k.startswith("SDL_")} | {"DISPLAY": display, "SDL_AUDIODRIVER": "dummy"}
            hatari = subprocess.Popen([shutil.which("hatari"), "--tos", str(tv.TOS), *hs.machine_args("ste", "0"), "--fast-boot", "true",
                                       "--fast-forward", "false", "--sound", "off", "--joy2", "keys", "--joy3", "none", "--harddrive", str(work / "hd"),
                                       "--auto", f"C:\\{self.prg.name}", "--parse", str(work / "dbg.ini"), "--run-vbls", str(max(captures) + 30)],
                                      env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            t0 = time.monotonic()

            def press() -> None:
                for at, key, down in presses:
                    time.sleep(max(0.0, t0 + at - time.monotonic()))
                    keys.key(key, down)
            thread = threading.Thread(target=press)
            thread.start()
            hatari.wait(timeout=300)
            thread.join()
            for _, key, _ in presses:
                keys.key(key, False)
            keys.close()
        finally:
            xvfb.terminate()
            xvfb.wait()
        return self.rams(work, len(captures))

    @unittest.skipUnless(x_ok(), "needs Xvfb and libXtst to press Hatari's keys for its pad")
    def test_the_pads_right_walks_the_hero(self) -> None:
        (state,) = self.run_x("right", [(2.0, "Right", True)], [800])
        self.assertEqual(state["bits"], 1 << BIT["right"], "the pad's Right, read from Hatari's STE joypad A")
        self.assertGreater(state["x"], 144, "he walked right")
        self.assertEqual(state["pad"], N_RIGHT)

    @unittest.skipUnless(x_ok(), "needs Xvfb and libXtst to press Hatari's keys for its pad")
    def test_the_pads_a_jumps(self) -> None:
        captures = list(range(560, 1200, 4))
        states = self.run_x("jump", [(13.0, "Control_R", True), (13.3, "Control_R", False)], captures)
        ys = [s["y"] for s in states]
        self.assertTrue(any(s["bits"] == 1 << BIT["a"] for s in states), "A was read")
        self.assertLess(min(ys), 144 - 30, f"he jumped: {ys}")
        self.assertEqual(ys[0], 144)
        self.assertEqual(ys[-1], 144, "and landed")
        self.assertTrue(all(s["x"] == 144 for s in states))


if __name__ == "__main__":
    unittest.main()
