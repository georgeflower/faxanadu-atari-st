#!/usr/bin/env python3
"""The game's disk as a .zip, for a machine with a hard disk or a partition instead of a floppy: the same files, with `FAXANADU.PRG` at the root beside
`DATA` and no AUTO folder at all.

The files are read back out of the image `make disk` wrote (`make_disk.read_disk`), not out of `build/obj`: the archive and the disk hold the same
bytes, one list, no drift. Their names stay upper-case 8.3, README.TXT keeps its DOS line ends, and nothing is added, no folder of its own. The disk
holds the program in `AUTO` because TOS starts the AUTO programs of a floppy it boots; a zip is not booted but unzipped and run by hand, and the
program wants the `DATA` of its own folder or the `\\DATA` of the drive (`data_dirs` in `src/viewer.s`) -- so AUTO is left out and its program sits at
the root next to DATA: unzip into a folder of its own and run `FAXANADU.PRG` there. `SAVE.SAV` goes into the `DATA` beside it, which must not be write
protected. For a floppy take the image `make disk` wrote, or make the `AUTO` folder by hand: the disk boots as ever.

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


AUTO = "AUTO/"


def zip_name(name: str) -> str:
    """The name of the disk's `name` in the zip: what the AUTO folder holds loses that folder (the archive is unzipped and run, not booted), everything
    else keeps its place."""
    return name[len(AUTO):] if name.startswith(AUTO) else name


def zip_disk(image: Path, out: Path) -> list[tuple[str, int, int]]:
    """Write the files of the `image` into a new zip at `out`; the rows it prints: name, bytes in, bytes in the archive. Two of the disk's files landing
    on one name at the root is an error, not a silent overwrite."""
    rows = []
    written: set[str] = set()
    with zipfile.ZipFile(out, "w", compression()) as zf:
        for name, data in make_disk.read_disk(image.read_bytes()).items():
            leaf = zip_name(name)
            if leaf in written:
                raise ValueError(f"{leaf}: two files of the disk have that name once AUTO is left out")
            written.add(leaf)
            zf.writestr(leaf, data)
            rows.append((leaf, len(data), zf.getinfo(leaf).compress_size))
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
