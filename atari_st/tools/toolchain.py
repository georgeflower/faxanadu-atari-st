"""The m68k GNU binutils the build and the tests use.

Debian/Ubuntu (and WSL) call them m68k-linux-gnu-*, Arch Linux (m68k-elf-binutils, AUR) and most
hand-built cross tools m68k-elf-*. TOOLCHAIN_PREFIX in the environment picks one (the Makefile
exports the one it uses); otherwise the first one installed is taken, as in the Makefile.
"""
from __future__ import annotations

import os
import shutil

PREFIXES = ("m68k-linux-gnu-", "m68k-elf-")


def prefix() -> str:
    chosen = os.environ.get("TOOLCHAIN_PREFIX")
    if chosen:
        return chosen
    for p in PREFIXES:
        if shutil.which(p + "as"):
            return p
    return PREFIXES[0]


def tool(name: str) -> str:
    """The full name of one binutils program: tool("as") -> "m68k-linux-gnu-as"."""
    return prefix() + name
