// Ripasheiku's room (Mist, area 2 screen 51) with the hero on the floor at x 40 facing the boss and a spell chosen: Up and B every 40 frames cast it,
// and every frame records the eight slots (entity, x, y, PPU offset), the spell (CastMagic_Type, x, y), the sprites jsnes shows (OAM) and which half of
// the pattern table the sprites use; at the end the sprite tiles in the pattern table. tests/test_bossmagic.py compares the bolt Ripasheiku shoots (entity
// $0A) and the spell with the port's pictures.
//   node boltprobe.mjs SPELL FRAMES OUT.json
import {newOutside, BTN} from "./faxanadu.mjs";
import fs from "fs";

const spell = +(process.argv[2] ?? 0), frames = +(process.argv[3] ?? 300), out = process.argv[4] ?? "boltprobe.json";
const g = newOutside(2, 0, 51, 40, 144);
g.wr("SelectedMagic", spell);
g.wr("Player_PosX_Block", 40); g.wr("Player_PosY", 128); g.wr("Player_Flags", 0x40);
g.call("Player_SetMP", {a: 80});
const slot = (i, n) => g.rd(g.addr("CurrentSprites_" + n) + i);
const rec = [];
for (let f = 0; f < frames; f++) {
  g.wr("Player_HP_U", 80);
  g.wr("Player_MP", 80);
  const cast = f % 40 >= 37;
  for (const b of [BTN.UP, BTN.B]) (cast ? g.nes.buttonDown : g.nes.buttonUp).call(g.nes, 1, b);
  g.run(1);
  rec.push({f, half: g.nes.ppu.f_spPatternTable, size: g.nes.ppu.f_spriteSize,
    slots: [...Array(8).keys()].map((i) => [slot(i, "Entities"), slot(i, "XPos_Full"), slot(i, "YPos"), slot(i, "PPUOffsets")]),
    spell: [g.rd("CastMagic_Type"), g.rd("CastMagic_XPos_Full"), g.rd("CastMagic_YPos_Full")], oam: g.oam()});
}
const half = g.nes.ppu.f_spPatternTable ? 0x1000 : 0;
fs.writeFileSync(out, JSON.stringify({frames: rec, tiles: [...g.nes.ppu.vramMem.slice(half, half + 0x1000)]}));
console.log(JSON.stringify({frames, bolts: rec.filter((r) => r.slots.some((s) => s[0] === 10)).length, casts: rec.filter((r) => r.spell[0] !== 255).length}));
