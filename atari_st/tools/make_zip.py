#!/usr/bin/env python3
"""The game's disk as a .zip: the same files in the same folders, so unzipping gives the disk's root and the game runs from there.

The files are read back out of the image `make disk` wrote (`make_disk.read_disk`), not out of `build/obj`: the archive and the disk hold the same
bytes, one list, no drift. Their names stay upper-case 8.3, README.TXT keeps its DOS line ends, and nothing is added, no folder of its own: the zip
is the disk. To run it unzipped, the program needs the `DATA` of its own folder or the `DATA` of the drive's root (`data_dirs` in `src/viewer.s`):
put `FAXANADU.PRG` beside `DATA`, out of AUTO, and run it there, or unzip at the root of a hard disk's partition and run `AUTO\FAXANADU.PRG` (the
desktop makes AUTO the current folder, so the start-up takes `\DATA`). Unzipped onto a floppy, or written onto one with a TOS copier: boot from it and
the AUTO folder starts the game as on the image. Either way `SAVE.SAV` goes into that `DATA`, which must not be write protected.

    make_zip.py OUT.zip DISK.st
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_disk  # noqa: E402


def compression() -> int:
    """ZIP_DEFLATED where zlib is there (the .DAT files are packed already, the .PRG a third off, the .DATs a fifth), ZIP_STORED where it is not."""
    try:
        import zlib  # noqa: F401
    except ImportError:
        return zipfile.ZIP_STORED
    return zipfile.ZIP_DEFLATED


def zip_disk(image: Path, out: Path) -> list[tuple[str, int, int]]:
    """Write the files of the `image` into a new zip at `out`; the rows it prints: name, bytes in, bytes in the archive."""
    rows = []
    with zipfile.ZipFile(out, "w", compression()) as zf:
        for name, data in make_disk.read_disk(image.read_bytes()).items():
            zf.writestr(name, data)
            rows.append((name, len(data), zf.getinfo(name).compress_size))
    return rows


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    out, image = Path(argv[1]), Path(argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = zip_disk(image, out)
    in_all = sum(r[1] for r in rows)
    print(f"Wrote {out}: {len(rows)} files, {in_all // 1024} KB of data, {out.stat().st_size // 1024} KB in the zip")
    for name, size, stored in rows:
        print(f"  {name:<18}{size:>8} bytes" + (f" -> {stored:>8} packed" if stored < size else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
