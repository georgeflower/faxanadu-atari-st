// What a boss leaves, while the boss is on the screen: the hero walks from one screen into the next (AREA, FROM, X, Y, the d-pad RIGHT or LEFT) and for
// every frame after the scroll the slots (entity, flags) and whether a sprite of jsnes' OAM lies on the item's place (ITEM: its entity).
//   node itemshowprobe.mjs AREA FROM X Y RIGHT|LEFT ITEM FRAMES OUT.json
import {newOutside, BTN} from "./faxanadu.mjs";
import fs from "fs";

const [area, from, x, y] = process.argv.slice(2, 6).map(Number);
const dir = process.argv[6] === "LEFT" ? BTN.LEFT : BTN.RIGHT, item = Number(process.argv[7]), frames = Number(process.argv[8] ?? 200), out = process.argv[9];
const g = newOutside(area, 0, from, x, y);
g.wr("Player_PosX_Block", x); g.wr("Player_PosY", y);
g.wr("Player_HP_U", 80);
g.nes.buttonDown(1, dir);
const rec = [];
for (let f = 0; f < frames; f++) {
  g.run(1);
  g.wr("Player_HP_U", 80);
  const slots = [...Array(8).keys()].map((i) => [g.rd(g.addr("CurrentSprites_Entities") + i), g.rd(g.addr("CurrentSprites_Flags") + i),
    g.rd(g.addr("CurrentSprites_XPos_Full") + i), g.rd(g.addr("CurrentSprites_YPos") + i)]);
  const at = slots.find((s) => s[0] === item);
  const shown = at ? g.oam().filter((o) => o[0] < 239 && o[3] >= at[2] && o[3] < at[2] + 16 && o[0] + 1 >= at[3] && o[0] + 1 < at[3] + 16).length : 0;
  rec.push({f, screen: g.rd("Area_CurrentScreen"), scroll: g.rd("Screen_ScrollDirection"), slots, shown});
}
if (out) fs.writeFileSync(out, JSON.stringify(rec));
for (const r of rec) if (r.slots.some((s) => s[0] === item)) console.log(r.f, r.screen, r.scroll, r.shown, JSON.stringify(r.slots.filter((s) => s[0] !== 255)));
