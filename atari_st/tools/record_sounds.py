#!/usr/bin/env python3
"""Have the ROM play every song and sound effect in the headless NES and record the sound chip (tools/refnes/soundrec.mjs).

    record_sounds.py [--out build/refnes/sound] [--music-frames 9000] [--jobs 4] [--rom ext/Faxanadu_Europe.nes]

Writes m1.json .. m16.json (songs) and s1.json .. s28.json (sound effects); tools/build_sound.py turns them into the ST's sound data.
Needs node, `npm install` in tools/refnes, the RAM labels (tools/ram_labels.py) and the ROM. Takes a few minutes; files that exist are kept
(a sound effect recorded before the engine's priority note, `handler`, was added is recorded again).
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def record(out: Path, music_frames: int | None = None, sfx_frames: int = 300, jobs: int = 4, rom: Path | None = None) -> None:
    """Record what is not in out yet (from `rom`, default the harness's: the Europe ROM; keep the recordings of each ROM in a folder of their own).
    The songs get 9000 frames from the Europe ROM and 12000 from the US one (its song 5 repeats only after about 5,400). Raises when node, the harness
    or the ROM is missing."""
    if not (ROOT / "tools" / "refnes" / "node_modules" / "jsnes").is_dir():
        raise RuntimeError("npm install in tools/refnes first")
    labels = ROOT / "build" / "refnes" / "ram_labels.json"
    if not labels.is_file():                    # the harness needs the RAM labels; a clean build has none yet
        subprocess.run([sys.executable, str(ROOT / "tools" / "ram_labels.py"), str(labels)], check=True)
    env = dict(os.environ)
    if rom is not None:
        if not Path(rom).is_file():
            raise RuntimeError(f"{rom} is missing")
        env["ROM"] = str(Path(rom).resolve())
    if music_frames is None:
        import faxanadu_rom as fr

        music_frames = 12000 if fr.Rom(Path(env["ROM"]) if "ROM" in env else fr.DEFAULT_ROM).region == "us" else 9000
    out = Path(out).resolve()                   # (node runs in tools/refnes)
    out.mkdir(parents=True, exist_ok=True)
    work = [("music", i, music_frames, out / f"m{i}.json") for i in range(1, 17)]
    work += [("sfx", i, sfx_frames, out / f"s{i}.json") for i in range(1, 29)]

    def run(job):
        kind, i, frames, path = job
        if path.is_file() and (kind == "music" or '"handler"' in path.read_text()):
            return
        for _ in range(2):                  # (a second try: a run that failed once under load, out of memory, did not fail again)
            done = subprocess.run(["node", "soundrec.mjs", kind, str(i), str(frames), str(path)], cwd=ROOT / "tools" / "refnes",
                                  capture_output=True, text=True, env=env)
            if not done.returncode:
                break
        if done.returncode:
            raise RuntimeError(next((l for l in done.stderr.splitlines() if "Error" in l), done.stderr.strip()[-300:] or "soundrec.mjs failed"))
        print(path.name, flush=True)

    with ThreadPoolExecutor(jobs) as pool:
        list(pool.map(run, work))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "refnes" / "sound")
    parser.add_argument("--music-frames", type=int, default=None, help="long enough to see every song repeat twice (9000 for the Europe ROM, 12000 for the US one)")
    parser.add_argument("--sfx-frames", type=int, default=300)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--rom", type=Path, default=None, help="the ROM (default the Europe ROM; the US ROM's recordings go to a folder of their own)")
    args = parser.parse_args()
    record(args.out, args.music_frames, args.sfx_frames, args.jobs, args.rom)
    return 0


if __name__ == "__main__":
    sys.exit(main())
