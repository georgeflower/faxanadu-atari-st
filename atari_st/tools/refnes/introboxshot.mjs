// The intro's message box in the ROM: a new game, the hero walks right on the first screen until the intro script's box is up and its first
// page has been typed; writes the picture (PPM) and prints the box's tiles and the background palettes as JSON.
//   node introboxshot.mjs OUT.ppm [FRAMES]
import {newGame, BTN} from "./faxanadu.mjs";

const [out, frames = "260"] = process.argv.slice(2);
const g = newGame();
g.nes.buttonDown(1, BTN.RIGHT);
g.runUntil(() => g.rd("Player_PosX_Block") >= 100, 600);
g.nes.buttonUp(1, BTN.RIGHT);
g.run(Number(frames));
g.ppm(out);
const ppu = g.nes.ppu;
const nt = [];
for (let r = 0; r < 30; r++) { const row = []; for (let c = 0; c < 32; c++) row.push(ppu.vramMem[0x2000 + r * 32 + c]); nt.push(row); }
const pal = [];
for (let i = 0; i < 32; i++) pal.push(ppu.vramMem[0x3f00 + i]);
console.log(JSON.stringify({nt, pal, x: g.rd("Player_PosX_Block")}));
