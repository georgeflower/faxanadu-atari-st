"""NES to Atari ST: colours and tiles.

The ST shows 16 colours at once; a Faxanadu screen has four background palettes and four sprite palettes of four NES colours
each, 9 to 19 different colours after rounding to the ST's 3 bits a channel. `palette_plan` makes one 16-colour palette per palette set (the colours of the
set's background and sprite palettes, with the closest pairs merged when there are more than 16). Block images are
ST planar: a 16x16 block is 16 lines of four plane words, 128 bytes. The STE build's colours (four bits a channel): `set_ste` (AGENTS.md 5d').
"""
from __future__ import annotations

from dataclasses import dataclass

import faxanadu_gfx as gfx
import faxanadu_maps as fm
import faxanadu_rom as fr
import faxanadu_sprites as fs
import render_screen as rs
from nes_palette import NES_RGB, NES_RGB_ST

BLOCK_BYTES = 128
NO_IMAGE = 0xFFFF


# The STE build (`build_assets.py --ste`, the assembly's STE): four bits a channel (4096 colours), and a palette register holds a channel as
# (v >> 1) | (v & 1) << 3: the STE added its fourth bit as bit 3 of the nibble, so the ST's eight values keep their meaning.
STE = False


def set_ste(on: bool = True) -> None:
    """Colours of the STE build (four bits a channel) from here on, or of the ST again."""
    global STE
    STE = bool(on)


def channel_max() -> int:
    """The brightest value of a channel: 7 on the ST, 15 on the STE."""
    return 15 if STE else 7


def ste_level(value: int) -> int:
    """An 8-bit channel as the nearest of the STE's 16 levels (level k is k * 17)."""
    return (value + 8) // 17


def ste_nibble(value: int) -> int:
    """A 4-bit channel value as the STE's palette register holds it: bits 3-1 of the value in bits 2-0, bit 0 in bit 3."""
    return (value >> 1) | ((value & 1) << 3)


def ste_value(nibble: int) -> int:
    """The other way: a register's nibble as the channel value 0-15."""
    return ((nibble & 7) << 1) | ((nibble >> 3) & 1)


def _lab(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    """sRGB (0-255) as CIELAB (D65)."""
    def lin(c: float) -> float:
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    x, y, z = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, 0.2126 * r + 0.7152 * g + 0.0722 * b, (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def level_rgb(rgb: tuple[int, int, int], ste: bool | None = None) -> tuple[float, float, float]:
    """What a colour of the machine's levels (0-7, the STE 0-15) shows, as 8-bit RGB: the levels evenly from black to full."""
    top = 15 if (STE if ste is None else ste) else 7
    return tuple(v * 255.0 / top for v in rgb)


def colour_distance(a_lab: tuple[float, float, float], b_lab: tuple[float, float, float]) -> float:
    """The perceptual distance the conversion uses: CIELAB's, with the hue counted double where both colours have colour in them (so a dark blue
    does not become a purple or a grey of the same lightness: the ST has only eight levels a channel, and in the dark ones the steps are coarse)."""
    import math
    dl = a_lab[0] - b_lab[0]
    c1, c2 = math.hypot(a_lab[1], a_lab[2]), math.hypot(b_lab[1], b_lab[2])
    da, db = a_lab[1] - b_lab[1], a_lab[2] - b_lab[2]
    dc = c1 - c2
    dh2 = max(0.0, da * da + db * db - dc * dc)                     # the hue part of the difference
    return dl * dl + dc * dc + 4.0 * dh2 * min(1.0, min(c1, c2) / 10.0) + dh2 * (1 - min(1.0, min(c1, c2) / 10.0))


_NEAREST: dict = {}


def nearest_level(rgb: tuple[int, int, int], ste: bool | None = None) -> tuple[int, int, int]:
    """The machine's colour (levels) that looks nearest to an 8-bit RGB colour (`colour_distance`)."""
    ste = STE if ste is None else ste
    key = (tuple(rgb), ste)
    if key not in _NEAREST:
        top = 15 if ste else 7
        want = _lab(rgb)
        if not hasattr(nearest_level, "_grid"):
            nearest_level._grid = {}
        if top not in nearest_level._grid:
            nearest_level._grid[top] = [((r, g, b), _lab(level_rgb((r, g, b), ste))) for r in range(top + 1) for g in range(top + 1) for b in range(top + 1)]
        _NEAREST[key] = min(nearest_level._grid[top], key=lambda e: colour_distance(want, e[1]))[0]
    return _NEAREST[key]


def st_rgb(nes_colour: int, scene: bool = False) -> tuple[int, int, int]:
    """A NES master colour as the ST's three bits a channel (the STE's four in the STE build): the ST colour that looks nearest to the NES
    colour as common emulators show it (`nes_palette.NES_RGB_ST`, FCEUX's table). `scene` is kept for the callers (the intro's and the ending's
    colours once had their own values; the table now gives them)."""
    return nearest_level(NES_RGB_ST[nes_colour & 0x3F])


_JSNES_INDEX = {}
for _n, _rgb in enumerate(NES_RGB):
    _JSNES_INDEX.setdefault(tuple(_rgb), _n)


def st_from_jsnes(rgb: tuple[int, int, int], scene: bool = False) -> tuple[int, int, int]:
    """The ST colour for a pixel of jsnes' picture (what the tests compare the ST's picture with): the NES colour jsnes shows that way, converted
    as `st_rgb` does."""
    return st_rgb(_JSNES_INDEX[tuple(rgb)], scene)


def st_word(rgb: tuple[int, int, int]) -> int:
    """The palette register's word for a colour (in the STE build the STE's nibble order)."""
    if STE:
        return (ste_nibble(rgb[0]) << 8) | (ste_nibble(rgb[1]) << 4) | ste_nibble(rgb[2])
    return (rgb[0] << 8) | (rgb[1] << 4) | rgb[2]


def rgb_of_word(word: int, ste: bool | None = None) -> tuple[int, int, int]:
    """A palette register's word as (r, g, b): 0-7 on the ST, 0-15 on the STE (`ste`: which; default the build's)."""
    if STE if ste is None else ste:
        return ste_value(word >> 8 & 15), ste_value(word >> 4 & 15), ste_value(word & 15)
    return word >> 8 & 7, word >> 4 & 7, word & 7


def rgb8_of_word(word: int, ste: bool | None = None) -> tuple[int, int, int]:
    """A palette register's word as 8-bit (r, g, b), for pictures."""
    top = 15 if (STE if ste is None else ste) else 7
    return tuple(v * 255 // top for v in rgb_of_word(word, ste))


def white_word() -> int:
    """White in a palette register: $777 on the ST, $FFF on the STE (the text colour, src/text.s)."""
    return st_word((channel_max(),) * 3)


def fade_word(word: int, step: int, ste: bool | None = None) -> int:
    """A palette word after `step` quarter steps to black (death_fade, flow_fade_out; 4 is black): each channel's value * (4 - step) // 4."""
    r, g, b = (v * (4 - step) // 4 for v in rgb_of_word(word, ste))
    if STE if ste is None else ste:
        return (ste_nibble(r) << 8) | (ste_nibble(g) << 4) | ste_nibble(b)
    return (r << 8) | (g << 4) | b


@dataclass
class PalettePlan:
    colours: list[tuple[int, int, int]]          # the 16 ST colours (r, g, b 0-7; 0-15 in the STE build), slot 0 is black
    slot: dict[int, int]                         # NES colour number -> slot
    merged: list[tuple[int, int, int]]           # (nes colour, nes colour it was merged into, distance squared)

    def words(self) -> bytes:
        padded = self.colours + [(0, 0, 0)] * (16 - len(self.colours))
        return b"".join(st_word(c).to_bytes(2, "big") for c in padded)


def palette_set(rom: fr.Rom, index: int, sprites: str = "outside") -> tuple[list[list[int]], list[list[int]]]:
    """(four background palettes, four sprite palettes) of NES colour numbers, as the game loads them (bank 11)."""
    b11 = rom.prg(11)
    bg = [list(b11[index * 16 + 4 * i:index * 16 + 4 * i + 4]) for i in range(4)]
    base = {"outside": 0x1C0, "inside": 0x1D0}[sprites]
    sp = [list(b11[base + 4 * i:base + 4 * i + 4]) for i in range(4)]
    return bg, sp


def palette_plan(nes_colours: set[int], scene: bool = False, palettes: list[list[int]] | None = None) -> PalettePlan:
    """One slot for each different ST colour; black first. Over 16, two colours are merged until 16 are left: the closest two, and of the merges
    that are as close, the one that costs the NES palettes (`palettes`, the four-colour palettes of the set) the least of their shading. A merge
    that puts two colours of one palette (a block's dark and light green) on top of each other, or next to each other, loses what the picture
    shows of that palette; one between colours of different palettes keeps every palette's steps (the HUD's green $19 and the marble's $1B in
    Trunk's set 6). The cost of a merge is its distance plus that loss (`contrast_loss`); a tie goes to the colour used by fewer NES entries
    going into the other, as before."""
    by_rgb: dict[tuple[int, int, int], list[int]] = {}
    for c in sorted(nes_colours):
        by_rgb.setdefault(st_rgb(c, scene), []).append(c)
    black = st_rgb(0x0F)
    white = (channel_max(),) * 3
    by_rgb.setdefault(black, [])
    merged: list[tuple[int, int, int]] = []

    def neutral(c: tuple[int, int, int]) -> bool:
        import math
        lab = _lab(level_rgb(c))
        return math.hypot(lab[1], lab[2]) < 8

    pals = [sorted({c & 0x3F for c in p}) for p in (palettes or [])]

    def dist(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
        return perceptual(a, b)

    def colour_of(groups: dict) -> dict[int, tuple[int, int, int]]:
        return {c: k for k, cs in groups.items() for c in cs}

    def loss(small: tuple[int, int, int], big: tuple[int, int, int]) -> int:
        before = colour_of(by_rgb)
        after = dict(before)
        for c in by_rgb[small]:
            after[c] = big
        return contrast_loss(pals, before, after)

    while len(by_rgb) > 16:
        keys = [k for k in by_rgb if k != black]
        best = None
        for i, x in enumerate(keys):
            for y in keys[i + 1:]:
                small, big = (x, y) if len(by_rgb[x]) <= len(by_rgb[y]) else (y, x)
                d = dist(x, y)
                if neutral(x) != neutral(y):
                    d *= 2                                          # a grey turned into a colour, or the other way, shows more than its distance
                for order, (s_, b_) in enumerate(((small, big), (big, small))):
                    if s_ == white:
                        continue                                    # white stays: the text, the HUD's letters and the frames are white
                    cost = (d + loss(s_, b_), d, order)
                    if best is None or cost < best[0]:
                        best = (cost, s_, b_)
        _, small, big = best
        merged.append((by_rgb[small][0] if by_rgb[small] else -1, by_rgb[big][0], dist(small, big)))
        by_rgb[big] += by_rgb.pop(small)
    order = [black] + sorted(k for k in by_rgb if k != black)
    slot = {c: i for i, k in enumerate(order) for c in by_rgb[k]}
    return PalettePlan(order, slot, merged)


def perceptual(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
    """How far apart two of the machine's colours look (`colour_distance`, rounded): what the merges of `palette_plan` go by."""
    return round(colour_distance(_lab(level_rgb(a)), _lab(level_rgb(b))))


def contrast_loss(palettes: list[list[int]], before: dict, after: dict) -> int:
    """What a merge costs the palettes' shading: for each palette the distance of its two closest different colours (0 when two become one), summed
    over the palettes where that gets smaller (below `near`), as the drop (`perceptual` distances, as `palette_plan`'s)."""
    def closest(p: list[int], colours: dict) -> int:
        rgbs = sorted({colours[c] for c in p})
        if len(rgbs) < len({before[c] for c in p}):
            return 0
        return min((perceptual(u, v) for i, u in enumerate(rgbs) for v in rgbs[i + 1:]), default=9999)
    near = 1200                                                         # (two colours this far apart, about 35 in CIELAB, are told apart well: a drop above it costs nothing)
    return sum(max(0, min(near, closest(p, before)) - min(near, closest(p, after))) for p in palettes)


def plan_for_set(rom: fr.Rom, index: int, sprites: str = "outside") -> PalettePlan:
    bg, sp = palette_set(rom, index, sprites)
    return palette_plan({c for row in bg + sp for c in row}, palettes=bg + sp)


def planar_line(pixels: list[int]) -> bytes:
    """Sixteen slot numbers (0-15) as four plane words, plane 0 first, leftmost pixel in the top bit."""
    out = bytearray()
    for plane in range(4):
        word = 0
        for px in pixels:
            word = (word << 1) | ((px >> plane) & 1)
        out += word.to_bytes(2, "big")
    return bytes(out)


def block_pixels(rom: fr.Rom, a: fm.Area, tiles: dict, bg: list[list[int]], plan: PalettePlan, block: int, corner: int) -> list[list[int]]:
    """A block's 16x16 pixels as slot numbers, drawn with the palette of the given corner."""
    attr = rom.prg(3)[a.attributes + block]
    palette = bg[(attr >> (2 * corner)) & 3]
    out = [[0] * 16 for _ in range(16)]
    for q, tile_id in enumerate(fm.block_tiles(rom, a, block)):
        px = tiles.get(tile_id, rs.BLANK_TILE)
        for y in range(8):
            for x in range(8):
                out[(q >> 1) * 8 + y][(q & 1) * 8 + x] = plan.slot[palette[px[y][x]] & 0x3F]
    return out


def block_image(pixels: list[list[int]]) -> bytes:
    return b"".join(planar_line(row) for row in pixels)


def used_block_corners(rom: fr.Rom, a: fm.Area, screens: list[int] | None = None) -> list[tuple[int, int]]:
    """The (block id, corner) pairs the area's screens use (the corner is the parity of the block's column and row)."""
    used = set()
    for s in screens if screens is not None else range(fm.screen_count(rom, a)):
        blocks = fm.decode_screen(rom, a, s)
        for r in range(fm.SCREEN_ROWS):
            for c in range(fm.SCREEN_COLS):
                used.add((blocks[r * 16 + c], (c & 1) | ((r & 1) << 1)))
    return sorted(used)


def build_area_blocks(rom: fr.Rom, area_index: int, palette_index: int | None = None, screens: list[int] | None = None,
                      tiles_index: int | None = None, extra: tuple[int, ...] | list[int] = ()):
    """(plan, image table, images): `images` is the list of different 128-byte block images, `table[id * 4 + corner]` the number of the
    image or NO_IMAGE. `extra`: block ids that no screen shows but the game puts there (the Mattock's), made for all four corners."""
    a = fm.area(rom, area_index)
    pal = a.palette_index if palette_index is None else palette_index
    bg, _ = palette_set(rom, pal)
    plan = plan_for_set(rom, pal)
    tiles = rs.tileset(rom, a.tiles_index if tiles_index is None else tiles_index)
    table = [NO_IMAGE] * 1024
    images: list[bytes] = []
    seen: dict[bytes, int] = {}                  # blocks that look alike (most do) share one image
    for block, corner in sorted(set(used_block_corners(rom, a, screens)) | {(b, c) for b in extra for c in range(4)}):
        image = block_image(block_pixels(rom, a, tiles, bg, plan, block, corner))
        if image not in seen:
            seen[image] = len(images)
            images.append(image)
        table[block * 4 + corner] = seen[image]
    return plan, table, images


def expected_window(rom: fr.Rom, area_index: int, screen: int, camera: int, lines: int, palette_index: int | None = None,
                    screens: list[int] | None = None, tiles_index: int | None = None, patch: dict[int, int] | None = None) -> list[list[int]]:
    """What the ST should show of a screen: `lines` lines of the 208-line playfield from line `camera`, 256 pixels wide, as slot numbers."""
    a = fm.area(rom, area_index)
    pal = a.palette_index if palette_index is None else palette_index
    bg, _ = palette_set(rom, pal)
    plan = plan_for_set(rom, pal)
    tiles = rs.tileset(rom, a.tiles_index if tiles_index is None else tiles_index)
    blocks = list(fm.decode_screen(rom, a, screen))
    for place, block in (patch or {}).items():        # block ids put on the screen (the Mattock's)
        blocks[place] = block
    rows = []
    for y in range(lines):
        line = camera + y
        r, ly = line >> 4, line & 15
        row: list[int] = []
        for c in range(16):
            px = block_pixels(rom, a, tiles, bg, plan, blocks[r * 16 + c], (c & 1) | ((r & 1) << 1))
            row += px[ly]
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------------------------------------------------- HUD
HUD_TILES_ST = 66                   # the 60 of the ROM, the item box's four ($3C-$3F), the point ($40) and the bars' foot ($41)
HUD_DOT, HUD_K, HUD_M = 0x40, 0x1A, 0x1C    # "." (the message font's, not among the ROM's HUD tiles), "K" and "M" (the HUD's own letters: A is $10)
HUD_FOOT, HUD_COLON = 0x41, 0x0A    # the bars' foot: the colon tile of "M:" and "P:" has the bar's left edge in its last column (the ROM's bar tiles have only
                                    # the top and bottom lines); the colons are left out on the ST, so that column alone, turned upright, closes each bar at the bottom


def short_number(value: int) -> str:
    """Experience and gold as the ST's HUD shows them, in four characters (one line of four tiles in the right margin), right-aligned and rounded down
    (never more than he has): 0-999 the number, 1,000-9,999 "1.0K" to "9.9K", 10,000-999,999 "10K" to "999K", 1,000,000-9,999,999 "1.0M" to "9.9M", and from
    10,000,000 "10M" on (gold reaches 16,777,215: "16M"). "99.9K" and "1.00M" would take five tiles."""
    if value < 1000:
        text = str(value)
    elif value < 10_000:
        text = f"{value // 1000}.{value % 1000 // 100}K"
    elif value < 1_000_000:
        text = f"{value // 1000}K"
    elif value < 10_000_000:
        text = f"{value // 1_000_000}.{value % 1_000_000 // 100_000}M"
    else:
        text = f"{value // 1_000_000}M"
    assert len(text) <= 4, text
    return text.rjust(4)


def short_tiles(value: int) -> list[int]:
    """The four HUD tile ids of `short_number` (a blank is tile 0)."""
    ids = {" ": 0, ".": HUD_DOT, "K": HUD_K, "M": HUD_M}
    return [ids[c] if c in ids else gfx.DIGIT_0 + int(c) for c in short_number(value)]


def st_hud_layout(hp: int, mp: int, experience: int, gold: int, seconds: int) -> list[list[int]]:
    """The HUD's 128 tile ids as the ST makes them (src/hud.s hud_build): the game's (faxanadu_gfx.hud_layout), but experience and gold in four tiles each
    (`short_tiles`: row 2 columns 17-20 and row 3 columns 19-22; the other digit columns stay blank and have no place)."""
    rows = gfx.hud_layout(hp, mp, experience, gold, seconds)
    rows[2][16:21] = [0] + short_tiles(experience)
    rows[3][16:23] = [0, 0, 0] + short_tiles(gold)
    rows[2][2] = rows[3][2] = HUD_FOOT                                  # the colons of "M:" and "P:" become the bars' foot (HUD_FOOT)
    return rows


def dot_tile(rom: fr.Rom) -> bytes:
    """The point of the message font (bank 13, character 46) as a HUD tile of 16 bytes: both planes, colour 3, as the HUD's own letters."""
    import faxanadu_text as ft

    glyph = ft.font(rom)[(ord(".") - 32) * 8:(ord(".") - 31) * 8]
    return bytes(glyph) + bytes(glyph)


def foot_tile(rom: fr.Rom) -> bytes:
    """The bars' foot as a NES tile of 16 bytes (turned upright with the bar tiles, BAR_TILES): the last column of the colon tile ($0A), the left edge of the
    ROM's bars (the colon itself is left out on the ST)."""
    raw = rom.at("HUD_TILES_START", gfx.HUD_TILE_COUNT * 16)[HUD_COLON * 16:HUD_COLON * 16 + 16]
    return bytes(b & 0x01 for b in raw)
HUD_START = dict(hp=16, mp=0, experience=0, gold=0, seconds=0)     # the game's state at the start of a new game
BAR_TILES = {0x07, 0x08, 0x09, 0x0B, 0x0C, 0x0D, HUD_FOOT}         # empty, full (power, magic), the end, partial (power, magic), the foot: turned upright


def _hud_places() -> dict[tuple[int, int], tuple[int, int]]:
    """Where each tile of the NES HUD (row 2 or 3, column 0-31) goes on the ST: (column 0-39, tile row 0-24) of the 320x200 screen. The
    playfield fills all 200 lines between x 32 and 287, so the HUD stands in the two margins of four columns: on the left the magic and the
    power bars upright (columns 0 and 2) under "M" and "P" (filling from the bottom, the end tile on top) and the time "T:00" under them; on the right the item box,
    "E:" and "G:", each with its value on one line of four tiles under it (`short_number`). Tiles not named are not drawn (the
    NES's blanks). src/hud.s has the same table (hud_places)."""
    places: dict[tuple[int, int], tuple[int, int]] = {}
    places[(2, 1)] = (0, 2)                                             # M over the magic bar (the colons are left out: they would touch the
    places[(3, 1)] = (2, 2)                                             # P over the power bar   playfield's edge)
    for k in range(11):                                                 # the bars: the first tile at the bottom (row 13), the end on top (row 3)
        places[(2, 3 + k)] = (0, 13 - k)
        places[(3, 3 + k)] = (2, 13 - k)
    places[(2, 2)], places[(3, 2)] = (0, 14), (2, 14)                   # under each its foot (HUD_FOOT, in the colon's place of the layout): the bottom edge
    for k in range(4):                                                  # T: and two digits
        places[(2, 22 + k)] = (k, 15)
    for k in range(4):                                                  # the item box
        places[(2, 27 + k)] = (36 + k, 2)
        places[(3, 27 + k)] = (36 + k, 3)
    places[(2, 14)], places[(2, 15)] = (36, 5), (37, 5)                 # E: and the experience in four tiles under it (short_number)
    for k in range(4):
        places[(2, 17 + k)] = (36 + k, 6)
    places[(3, 14)], places[(3, 15)] = (36, 8), (37, 8)                 # G: and the gold likewise
    for k in range(4):
        places[(3, 19 + k)] = (36 + k, 9)
    return places


HUD_PLACES = _hud_places()
TIMER_LINES = (131, 147, 163)       # the timers of the Glove, the Ointment and the Hour Glass (src/hud.s hud_timers), under "T:" in the left margin
TRAINER_LINES = (182, 191)          # the trainer's two words (src/trainer.s), at x 0 in the left margin, under the timers


def _timer_places() -> dict[tuple[int, int], tuple[int, int]]:
    """Where the six tiles of each timer go: (timer, tile) -> (x, first line). Tiles 0-3 the item's picture (2x2 tiles at x 0 to 15: top left, top right,
    bottom left, bottom right), 4 and 5 the two digits of its seconds (x 16 to 31), halfway down the picture. Drawn only while the timer runs."""
    places = {}
    for k, line in enumerate(TIMER_LINES):
        for j in range(4):
            places[(k, j)] = (8 * (j & 1), line + 8 * (j >> 1))
        places[(k, 4)], places[(k, 5)] = (16, line + 4), (24, line + 4)
    return places


TIMER_PLACES = _timer_places()


def ui_palette_row(rom: fr.Rom, palette_index: int) -> int:
    """Which of the four background palettes the HUD is drawn with (`PALETTE_INDEX_TO_UI_BG_ATTRIBUTE_INDEX`, bank 11)."""
    return rom.prg(11)[0x1F0 + palette_index]


def st_tile_image(raw: bytes, palette: list[int], plan: PalettePlan) -> bytes:
    """A background tile (16 bytes) for the ST: 8 lines of four plane bytes (32 bytes), drawn with a palette of NES colours."""
    px = rs.decode_tile(raw)
    out = bytearray()
    for y in range(8):
        slots = [plan.slot[palette[v] & 0x3F] for v in px[y]]
        for plane in range(4):
            byte = 0
            for slot in slots:
                byte = (byte << 1) | ((slot >> plane) & 1)
            out.append(byte)
    return bytes(out)


def rotate_bar_tile(img: bytes) -> bytes:
    """A bar tile (32 bytes, 8 lines of four plane bytes) turned a quarter left: the bar that fills from the left fills from the bottom, its end
    (on the right) is on top. The bars stand in the left margin (HUD_PLACES)."""
    px = [[sum(((img[y * 4 + p] >> (7 - x)) & 1) << p for p in range(4)) for x in range(8)] for y in range(8)]
    out = bytearray()
    for y in range(8):
        slots = [px[x][7 - y] for x in range(8)]         # new (x, y) = old (7 - y, x)
        for plane in range(4):
            byte = 0
            for slot in slots:
                byte = (byte << 1) | ((slot >> plane) & 1)
            out.append(byte)
    return bytes(out)


def hud_tile_images(rom: fr.Rom, palette_index: int, plan: PalettePlan, hp: int, mp: int) -> bytes:
    """The HUD tiles for the ST: 8 lines of four plane bytes (32 bytes a tile), in the set's HUD palette. The 60 tiles of bank 10 are
    followed by four blank ones: the item box uses tiles $3C-$3F for the item's picture, which is blank when no item is selected. The bar
    tiles (BAR_TILES) are turned a quarter left: the bars stand upright in the left margin."""
    bg, _ = palette_set(rom, palette_index)
    palette = bg[ui_palette_row(rom, palette_index)]
    out = [st_tile_image(raw, palette, plan) for raw in gfx.hud_tile_data(rom, hp, mp)]
    out = [rotate_bar_tile(img) if n in BAR_TILES else img for n, img in enumerate(out)]
    out += [bytes(32)] * (HUD_DOT - gfx.HUD_TILE_COUNT) + [st_tile_image(dot_tile(rom), palette, plan)]
    out += [rotate_bar_tile(st_tile_image(foot_tile(rom), palette, plan))]
    assert len(out) == HUD_TILES_ST
    return b"".join(out)


def hud_partial_images(rom: fr.Rom, palette_index: int, plan: PalettePlan) -> bytes:
    """The partial bar tile for every value & 7 (8 of 32 bytes), first of the power bar, then of the magic bar (its halves swapped)."""
    bg, _ = palette_set(rom, palette_index)
    palette = bg[ui_palette_row(rom, palette_index)]
    return b"".join(rotate_bar_tile(st_tile_image(gfx.partial_tile(rom, v, bar), palette, plan)) for bar in (0, 1) for v in range(8))


def hud_state_bytes(state: dict) -> bytes:
    """The viewer's state block: power, magic (bytes), experience (word), gold (long), seconds (byte), a pad byte."""
    return (bytes([state["hp"], state["mp"]]) + state["experience"].to_bytes(2, "big") + state["gold"].to_bytes(4, "big")
            + bytes([state["seconds"], 0]))


def title_table_bytes(rom: fr.Rom) -> bytes:
    """PLAYER_TITLE_EXP_NEEDED then PLAYER_TITLE_GOLD (15 words each, big endian): what a rank starts a life with (Player_SetInitialExpAndGold)."""
    words = [rom.word("PLAYER_TITLE_EXP_NEEDED", i) for i in range(15)] + [rom.word("PLAYER_TITLE_GOLD", i) for i in range(15)]
    return b"".join(w.to_bytes(2, "big") for w in words)


def hud_tile_pixels(rom: fr.Rom, palette_index: int, plan: PalettePlan, state: dict | None = None) -> dict[int, list[list[int]]]:
    """The ST pictures of the HUD's tiles (as slot numbers) for a state: {tile: 8x8}, the bar tiles upright, the item box's inner tiles the
    item's picture when the state has one."""
    state = state or HUD_START
    bg, _ = palette_set(rom, palette_index)
    palette = bg[ui_palette_row(rom, palette_index)]
    tiles = [rs.decode_tile(t) for t in gfx.hud_tile_data(rom, state["hp"], state["mp"])]
    if state.get("item") is not None:
        import iscripts as isc

        picture_tiles, pictures = isc.item_pictures(rom)
        tiles += [rs.decode_tile(picture_tiles[n]) for n in pictures[isc.ITEM_FIRST[4] + state["item"]]]
    tiles += [rs.BLANK_TILE] * (HUD_DOT - len(tiles)) + [rs.decode_tile(dot_tile(rom))]
    tiles += [rs.decode_tile(foot_tile(rom))]
    out = {}
    for n, px in enumerate(tiles):
        img = [[plan.slot[palette[v] & 0x3F] for v in row] for row in px]
        if n in BAR_TILES:
            img = [[img[x][7 - y] for x in range(8)] for y in range(8)]
        out[n] = img
    return out


def draw_hud(out: list[list[int]], rom: fr.Rom, palette_index: int, plan: PalettePlan, state: dict | None = None) -> None:
    """The HUD into a 320x200 picture (slot numbers): its tiles at their places in the side margins (HUD_PLACES)."""
    state = state or HUD_START
    layout = st_hud_layout(state["hp"], state["mp"], state["experience"], state["gold"], state["seconds"])
    tiles = hud_tile_pixels(rom, palette_index, plan, state)
    for (r, c), (col, row) in HUD_PLACES.items():
        px = tiles.get(layout[r][c], rs.BLANK_TILE)
        for y in range(8):
            out[row * 8 + y][col * 8:col * 8 + 8] = px[y]
    draw_timers(out, rom, palette_index, plan, state.get("timers"))


def draw_timers(out: list[list[int]], rom: fr.Rom, palette_index: int, plan: PalettePlan, timers) -> None:
    """The timers (a deliberate difference: the NES shows only the wing boots' seconds): `timers` = the seconds left of the Glove, the Ointment and the
    Hour Glass, None or a negative number for one not running (nothing drawn). The picture is the item's in the HUD's colours, the seconds two digits."""
    if not timers:
        return
    import itempics

    bg, _ = palette_set(rom, palette_index)
    palette = bg[ui_palette_row(rom, palette_index)]
    raw, numbers = itempics.timer_pictures(rom)
    digits = [rs.decode_tile(t) for t in gfx.hud_tile_data(rom, 0, 0)]
    for k, value in enumerate(timers):
        if value is None or value < 0:
            continue
        tiles = [rs.decode_tile(raw[n]) for n in numbers[k]] + [digits[gfx.DIGIT_0 + value // 10 % 10], digits[gfx.DIGIT_0 + value % 10]]
        for j, px in enumerate(tiles):
            x, line = TIMER_PLACES[(k, j)]
            for y in range(8):
                out[line + y][x:x + 8] = [plan.slot[palette[v] & 0x3F] for v in px[y]]


def hud_margins(rom: fr.Rom, palette_index: int, plan: PalettePlan, state: dict | None = None) -> list[list[int]]:
    """The whole screen with only the HUD on it (the margins; the playfield black)."""
    out = [[0] * 320 for _ in range(200)]
    draw_hud(out, rom, palette_index, plan, state)
    return out


# -------------------------------------------------------------------------------------------------------------------- hero
SPRITE_IMAGE_BYTES = 40     # 8 lines of: mask, plane 0, plane 1, plane 2, plane 3 (one byte each, leftmost pixel in the top bit)
ST_LEFT = 32                # the playfield's left edge on the 320-pixel screen
ST_TOP = 0                  # the screen line of the window's first line (the HUD is in the side margins: the playfield has all 200 lines)
WINDOW_LINES = 200          # the playfield's lines on show: 200 of 208, from line `camera`
CAMERA_MAX = 8              # the camera: 0 (lines 0-199) or 8 (lines 8-207)
SPRITE_DY = ST_TOP - fs.HUD_LINES   # a sprite's ST line is its NES screen line (the 32-line HUD included) + this - the camera


@dataclass(frozen=True)
class Hero:
    """Where and how the hero stands: his position (`Player_PosX_Block`, `Player_PosY`), equipment (armour 0-3, shield 0-2 or 255,
    weapon 0-3 or 255), the frame (0-7) and which way he faces."""
    x: int = 144
    y: int = 144
    armor: int = 0
    shield: int = 255
    weapon: int = 0
    frame: int = 0
    left: bool = True        # the flip bit ($40 in Player_Flags, tiles mirrored): set when he faces RIGHT (the tiles are drawn facing left)

    def sprites(self, rom: fr.Rom) -> list[fs.Sprite]:
        return fs.hero_sprites(rom, self.x, self.y, self.armor, self.shield, self.weapon, self.frame, self.left, attacking_frame=2 if self.frame == 6 else -1)


def sprite_palettes(rom: fr.Rom, palette_index: int) -> list[list[int]]:
    return palette_set(rom, palette_index)[1]


def hero_layer(rom: fr.Rom, hero: Hero, palette_index: int, plan: PalettePlan) -> dict[tuple[int, int], int]:
    """The hero as {(ST x, ST line before the camera): slot}: x already moved to the 320-pixel screen, lines still as on the NES screen."""
    tiles = fs.pattern_tiles(rom, hero.armor, hero.shield, hero.weapon)
    layer = fs.sprite_layer(hero.sprites(rom), tiles, sprite_palettes(rom, palette_index))
    return {(x + ST_LEFT, line): plan.slot[c & 0x3F] for (x, line), c in layer.items()}


def sprite_image(raw: bytes, hflip: bool, palette: list[int], plan: PalettePlan, vflip: bool = False) -> bytes:
    """One 8x8 sprite tile for the ST: 8 lines of mask and four plane bytes in the sprite palette (colour 0 is see-through)."""
    px = fs.tile_pixels(raw, hflip)
    if vflip:
        px = px[::-1]
    out = bytearray()
    for row in px:
        mask, planes = 0, [0, 0, 0, 0]
        for v in row:
            mask <<= 1
            for p in range(4):
                planes[p] <<= 1
            if v:
                mask |= 1
                slot = plan.slot[palette[v] & 0x3F]
                for p in range(4):
                    planes[p] |= (slot >> p) & 1
        out += bytes([mask, *planes])
    return bytes(out)


def hero_assets(rom: fr.Rom, hero: Hero, palette_index: int, plan: PalettePlan, camera: int) -> tuple[bytes, bytes]:
    """(sprite list, images) for the viewer. The list is 6 bytes a sprite: ST x, ST line (word, signed), image number (word), ended by
    a word of -1; the images are 40 bytes each, made for each different (tile, palette, flip) the pose uses."""
    tiles = fs.pattern_tiles(rom, hero.armor, hero.shield, hero.weapon)
    palettes = sprite_palettes(rom, palette_index)
    images: list[bytes] = []
    index: dict[tuple, int] = {}
    entries = bytearray()
    for s in hero.sprites(rom):
        key = (s.tile, s.attr & 3, bool(s.attr & 0x40))
        if key not in index:
            index[key] = len(images)
            images.append(sprite_image(tiles.get(s.tile, bytes(16)), key[2], palettes[key[1]], plan))
        entries += (s.x + ST_LEFT).to_bytes(2, "big") + (s.y + 1 + SPRITE_DY - camera).to_bytes(2, "big", signed=True) + index[key].to_bytes(2, "big")
    entries += b"\xff\xff"
    return bytes(entries), b"".join(images)


ANIM_BASE = 128             # the pose lists are made with the hero here, so that no sprite coordinate wraps at 8 bits


POSE_FRAMES = tuple(range(8))      # the ROM's body frames: 0-2 walking, 3 in the air, 4-6 attacking, 7 climbing


def hero_colours(rom: fr.Rom, palette_index: int, plan: PalettePlan) -> bytes:
    """The ST colour (palette slot) of each colour of the two sprite palettes the hero uses: four bytes a palette, colour 0 (see-through) as 0."""
    palettes = sprite_palettes(rom, palette_index)
    return bytes(b for pal in (0, 1) for b in [0] + [plan.slot[palettes[pal][v] & 0x3F] for v in (1, 2, 3)])


def _pose_table(poses: list[list[tuple[int, int, int]]]) -> bytes:
    """A table of sixteen words (the offset of each pose from the table's start), then the poses: (x, line, image) words ended by -1."""
    records = [b"".join(v.to_bytes(2, "big", signed=True) for e in pose for v in e) + b"\xff\xff" for pose in poses]
    offsets, at = [], 2 * len(records)
    for record in records:
        offsets.append(at)
        at += len(record)
    return b"".join(o.to_bytes(2, "big") for o in offsets) + b"".join(records)


HERO_DIRECTORY = (8, 4, 3, 8, 8, 8, 3, 9)         # entries: armour tile records, weapon tile records, shield tile records, body poses, arm poses, weapon poses,
                                                   # shield poses, weapon places and reaches (the last for none); then one more offset: the end of the blob


def hero_equip_assets(rom: fr.Rom) -> bytes:
    """What the hero looks like in every equipment, independent of the palette (the program makes the images from the tiles in the colours of
    the package in use, when the equipment or the colours change). The blob is a directory of long offsets from its start (HERO_DIRECTORY gives the
    order: the tile records of the 8 body combinations (armour * 2 + 1 with a shield), the 4 weapons and the 3 shields; the pose tables of the body
    and of its arm piece for the 8 combinations, of the weapon for (weapon * 2 + 1 with a shield), of the 3 shields; the weapon's place and reach for
    the 8 (weapon, shield) and for none; the end of the blob, so that every entry's length is the next offset minus its own), then the things they point at. A tile record is the first tile
    number and the count (words) and the 16 bytes of each tile; a pose table is made by `_pose_table` for the sixteen poses (the ROM's body frame
    0-7 + 8 * the flip bit), the images numbered tile * 4 + palette * 2 + mirrored."""
    blobs: list[bytes] = []

    def tile_record(tiles: dict[int, bytes]) -> bytes:
        first = min(tiles)
        assert sorted(tiles) == list(range(first, first + len(tiles)))
        return first.to_bytes(2, "big") + len(tiles).to_bytes(2, "big") + b"".join(tiles[first + n] for n in range(len(tiles)))

    def poses(part: int, armor: int, shield: int, weapon: int) -> bytes:
        table = []
        for left in (False, True):
            for frame in POSE_FRAMES:
                sprites = fs.hero_parts(rom, ANIM_BASE, ANIM_BASE, armor, shield, weapon, frame, left, attacking_frame=2 if frame == 6 else -1)[part]
                entries = []
                for sp in sprites:
                    assert sp.attr & 3 < 2 and not sp.attr & 0xBC and sp.tile < 64, sp
                    entries.append((sp.x - ANIM_BASE + ST_LEFT, sp.y + 1 - ANIM_BASE + SPRITE_DY, sp.tile * 4 + (sp.attr & 3) * 2 + (1 if sp.attr & 0x40 else 0)))
                table.append(entries)
        return _pose_table(table)

    def shield_of(with_shield: int) -> int:
        return 0 if with_shield else 255

    for lookup in range(8):
        blobs.append(tile_record(fs.armor_tiles(rom, lookup >> 1, shield_of(lookup & 1))))
    for weapon in range(4):
        blobs.append(tile_record(fs.weapon_tiles(rom, weapon)))
    for shield in range(3):
        blobs.append(tile_record(fs.shield_tiles(rom, shield)))
    for lookup in range(8):
        blobs.append(poses(0, lookup >> 1, shield_of(lookup & 1), fs.NO_ITEM))
    for lookup in range(8):
        blobs.append(poses(1, lookup >> 1, shield_of(lookup & 1), fs.NO_ITEM))
    for weapon in range(4):
        for with_shield in (0, 1):
            blobs.append(poses(2, 0, shield_of(with_shield), weapon))
    for shield in range(3):
        blobs.append(poses(3, 0, shield, fs.NO_ITEM))
    for weapon in range(4):
        for with_shield in (0, 1):
            blobs.append(hero_weapon_assets(rom, Hero(0, 0, 0, shield_of(with_shield), weapon)))
    blobs.append(bytes(128))
    assert len(blobs) == sum(HERO_DIRECTORY)
    head = 4 * (len(blobs) + 1)
    offsets, at = [], head
    for blob in blobs:
        offsets.append(at)
        at += len(blob)
    offsets.append(at)
    return b"".join(o.to_bytes(4, "big") for o in offsets) + b"".join(blobs)


def hero_pose_bytes(blob: bytes) -> int:
    """The room the program keeps the pose tables of what the hero wears in (src/hero.s: the body, the arm piece, the weapon and the shield tables
    of one equipment, and the weapon's places), the biggest of any: the rest of the blob is only unpacked while the equipment or the colours change."""
    first = {name: sum(HERO_DIRECTORY[:i]) for i, name in enumerate(("armour", "weapon_tiles", "shield_tiles", "body", "arm", "weapon", "shield", "place"))}
    offsets = [int.from_bytes(blob[4 * i:4 * i + 4], "big") for i in range(sum(HERO_DIRECTORY) + 1)]

    def size(kind: str, n: int) -> int:
        return offsets[first[kind] + n + 1] - offsets[first[kind] + n]

    biggest = 0
    for lookup in range(8):                           # armour * 2 + 1 with a shield
        for weapon in range(5):                       # 4 weapons, 4 for none (the weapon's own tables are 0 then)
            for shield in (range(3) if lookup & 1 else (3,)):     # 3 shields, 3 for none (the lookup says whether he has one)
                total = size("body", lookup) + size("arm", lookup)
                total += size("weapon", weapon * 2 + (lookup & 1)) if weapon < 4 else 0
                total += size("shield", shield) if shield < 3 else 0
                total += size("place", weapon * 2 + (lookup & 1)) if weapon < 4 else size("place", 8)
                biggest = max(biggest, total)
    return biggest + -biggest % 4


MAGIC_FIRST_APPEARANCE, MAGIC_APPEARANCES = 0x95, 16      # the spells' pictures: Deluge 4, Thunder 2, Fire 2, Death 4, Tilte 4 (tools/magic_model.FIRST_APPEARANCE)
MAGIC_BURST = 4              # and after them, as poses 32 to 35, the four pieces of the Tilte explosion (appearances $A5 to $A8, `CastMagic_FinishHandler_TilteAfterFirstHit`)


def column_image(image: bytes) -> bytes:
    """A sprite image (`sprite_image`: a mask byte and four plane bytes a line) in the layout `en_blit` draws: the 8 mask bytes, then for each line the four
    plane bytes as one long (plane 0 first), so that a byte column of the four planes is one `movep.l` (the same as `enemy_data.column_image`)."""
    return bytes(image[5 * line] for line in range(8)) + b"".join(image[5 * line + 1:5 * line + 5] for line in range(8))


def magic_anim_assets(rom: fr.Rom, palette_index: int, plan: PalettePlan, burst_poses: bool = True) -> tuple[bytes, bytes]:
    """(poses, images) for the spells, made like the hero's poses (`hero_equip_assets`): 32 poses, pose = the appearance number - 0x95 + 16 * the flip bit (set when the
    spell flies right and its tiles are mirrored), all x relative to the spell's x and y to its y (`Arg_DrawSprite_PosX/Y`, the HUD and the one-line
    shift of the sprites in it), the tiles from the common sprite tiles, the colours from the sprite palettes of the palette set. Poses 32 to 35 are the four
    pieces of the Tilte explosion (never mirrored; the program puts each at its place by the counter): the same 16x16 picture (tiles $6E to $71) mirrored left-right,
    upside down or both, so the images start with its four tiles and the entries of poses 32 to 35 say 4 * piece + place, the number of the image that `burst_make`
    (src/viewer.s) makes of them when the package is attached. `burst_poses` False (a building: nothing there can be hit by a spell, so there is no explosion) leaves the
    four images and the poses 32 to 35 out. The images are in the enemies' layout (`column_image`: the 8 mask bytes, then the four plane bytes of each line as a
    long), because the spells are drawn with the enemies' blitter (`en_blit`), which costs about half of `blit_tile`'s (Ripasheiku's room with a Deluge, the
    author's Fax089: the pass went over the frame)."""
    tiles = fs.common_tiles(rom)
    palettes = sprite_palettes(rom, palette_index)
    images: list[bytes] = []
    index: dict[tuple, int | None] = {}
    kept: dict[bytes, int] = {}
    records = []
    burst = [fs.appearance(rom, MAGIC_FIRST_APPEARANCE + MAGIC_APPEARANCES + k, "TILEINFO_ENTITY_ADDRS") for k in range(MAGIC_BURST)]
    first = fs.place(burst[0], ANIM_BASE, ANIM_BASE, 0)                 # (the picture itself: its four tiles, top left first)
    assert all(sp.attr == 0 for sp in first) and len(first) == 4
    for sp in first if burst_poses else []:
        images.append(column_image(sprite_image(tiles.get(sp.tile, bytes(16)), False, palettes[0], plan, False)))
    for flip, n in [(f, n) for f in (0, 0x40) for n in range(MAGIC_APPEARANCES)] + [(0, MAGIC_APPEARANCES + k) for k in range(MAGIC_BURST if burst_poses else 0)]:
        app = fs.appearance(rom, MAGIC_FIRST_APPEARANCE + n, "TILEINFO_ENTITY_ADDRS")
        entries = []
        for q, sp in enumerate(fs.place(app, ANIM_BASE, ANIM_BASE, flip)):
            if n >= MAGIC_APPEARANCES:
                piece = n - MAGIC_APPEARANCES
                flags = (sp.attr >> 6) & 3                                 # (burst_make's: bit 0 left-right, the attribute's bit 6; bit 1 upside down, bit 7)
                assert sp.tile == first[q ^ flags].tile and not sp.attr & 3 and flags == (0, 2, 1, 3)[piece]
                entries.append((sp.x - ANIM_BASE + ST_LEFT, sp.y + 1 - ANIM_BASE + SPRITE_DY, 4 * piece + q))
                continue
            key = (sp.tile, sp.attr & 3, bool(sp.attr & 0x40), bool(sp.attr & 0x80))
            if key not in index:
                picture = column_image(sprite_image(tiles.get(sp.tile, bytes(16)), key[2], palettes[key[1]], plan, key[3]))
                if not any(picture[:8]):                                     # nothing in it: not drawn, so not kept
                    index[key] = None
                else:
                    if picture not in kept:                                  # the same picture twice is kept once
                        kept[picture] = len(images)
                        images.append(picture)
                    index[key] = kept[picture]
            entries.append((sp.x - ANIM_BASE + ST_LEFT, sp.y + 1 - ANIM_BASE + SPRITE_DY, index[key]))
        x0, y0 = min(e[0] for e in entries), min(e[1] for e in entries)
        box = (x0, max(e[0] for e in entries) + 8, y0, max(e[1] for e in entries) + 8)
        record = b"".join(v.to_bytes(2, "big", signed=True) for v in box)
        for e in entries:
            if e[2] is not None:
                record += b"".join(v.to_bytes(2, "big", signed=True) for v in e)
        records.append(record + b"\xff\xff")
    offsets, at = [], 2 * len(records)
    for record in records:
        offsets.append(at)
        at += len(record)
    return b"".join(o.to_bytes(2, "big") for o in offsets) + b"".join(records), b"".join(images)


def hero_weapon_assets(rom: fr.Rom, hero: Hero) -> bytes:
    """Where the weapon is and how far it reaches, for the sixteen poses (the ROM's body frame 0-7 + 8 * the flip bit) of `hero`: four words a pose,
    dx and dy from the hero's x and y (signed) and the range in x and y (`Player_DrawWeapon`, `MAYBE_WEAPON_RANGES`; 0 and 0 without a weapon)."""
    out = bytearray()
    for left in (False, True):
        for frame in POSE_FRAMES:
            if hero.weapon == fs.NO_ITEM:
                values = (0, 0, 0, 0)
            else:
                dx, dy = fs.weapon_offset(rom, hero.armor, hero.shield, hero.weapon, frame, left)
                values = (dx, dy - 256 if dy > 127 else dy, *fs.weapon_range(rom, hero.weapon))
            out += b"".join(v.to_bytes(2, "big", signed=True) for v in values)
    return bytes(out)


def _put_hero(out: list[list[int]], rom: fr.Rom, hero: Hero | None, pal: int, plan: PalettePlan, camera: int) -> None:
    if hero is not None:
        for (x, line), slot in hero_layer(rom, hero, pal, plan).items():
            y = line + SPRITE_DY - camera
            if ST_TOP <= y < 200 and ST_LEFT <= x < ST_LEFT + 256:
                out[y][x] = slot


def expected_scroll_screen(rom: fr.Rom, area_index: int, from_screen: int, to_screen: int, offset: int, to_the_right: bool, camera: int,
                           state: dict | None = None, hero: Hero | None = None, tiles_index: int | None = None) -> list[list[int]]:
    """The ST screen while the picture has moved `offset` pixels (0-256, a multiple of 16) from one screen to the one on its right or left:
    the HUD as it is, the playfield window cut out of the two screens side by side, the hero over it."""
    a = fm.area(rom, area_index)
    pal = a.palette_index
    plan = plan_for_set(rom, pal)
    old = expected_window(rom, area_index, from_screen, camera, WINDOW_LINES)
    new = expected_window(rom, area_index, to_screen, camera, WINDOW_LINES)
    out = expected_screen(rom, area_index, from_screen, camera, state=state)
    for y in range(WINDOW_LINES):
        row = old[y] + new[y] if to_the_right else new[y] + old[y]
        start = offset if to_the_right else 256 - offset
        out[ST_TOP + y][32:288] = row[start:start + 256]
    _put_hero(out, rom, hero, pal, plan, camera)
    return out


def vscroll_hero_y(y_off: int, going_down: bool, first: int, last: int, top: int) -> int:
    """The y the hero is drawn with (with the new screen's camera) while the picture scrolls up or down, the window's top at line `top` of the
    416 (from `first` to `last`): he goes with the old picture (he was at `y_off` on it), and the difference to where the new screen puts him
    (y 0 down, 192 up) is made up a little at each step (`vs_step` in src/blit.s; a deliberate difference, AGENTS.md 8)."""
    left = last - top
    diff = y_off - 208 if going_down else y_off + 16
    scaled = int(diff * abs(left) / abs(last - first))            # (divs: towards zero)
    return left + scaled + (0 if going_down else 192)


def expected_vscroll_screen(rom: fr.Rom, area_index: int, from_screen: int, to_screen: int, going_down: bool, top: int, camera: int,
                            state: dict | None = None, hero: Hero | None = None, tiles_index: int | None = None) -> list[list[int]]:
    """The ST screen while the picture scrolls up or down between two screens: the playfields one above the other (going up the new one
    on top), the window cut out of them from line `top` of the 416, the HUD as it is. `camera` is the new screen's camera (the hero is
    drawn with it)."""
    a = fm.area(rom, area_index)
    pal = a.palette_index
    plan = plan_for_set(rom, pal)
    old = expected_window(rom, area_index, from_screen, 0, 208)
    new = expected_window(rom, area_index, to_screen, 0, 208)
    both = old + new if going_down else new + old
    out = expected_screen(rom, area_index, from_screen, camera, state=state)
    for y in range(WINDOW_LINES):
        out[ST_TOP + y][32:288] = both[top + y]
    _put_hero(out, rom, hero, pal, plan, camera)
    return out


def expected_screen(rom: fr.Rom, area_index: int, screen: int, camera: int, palette_index: int | None = None,
                    state: dict | None = None, hero: Hero | None = None, tiles_index: int | None = None, patch: dict[int, int] | None = None) -> list[list[int]]:
    """The whole 320x200 ST screen as slot numbers: the playfield window of 200 lines from line `camera`, 256 wide and 32 pixels from the
    left, and the HUD in the two side margins (HUD_PLACES)."""
    a = fm.area(rom, area_index)
    pal = a.palette_index if palette_index is None else palette_index
    plan = plan_for_set(rom, pal)
    window = expected_window(rom, area_index, screen, camera, WINDOW_LINES, palette_index, tiles_index=tiles_index, patch=patch)
    out = [[0] * 320 for _ in range(200)]
    draw_hud(out, rom, pal, plan, state)
    for y in range(WINDOW_LINES):
        out[ST_TOP + y][32:288] = window[y]
    _put_hero(out, rom, hero, pal, plan, camera)
    return out
