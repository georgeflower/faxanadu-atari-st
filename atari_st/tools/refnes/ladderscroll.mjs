// The hero on a ladder (or anywhere: x, y, the flags $48) with the buttons of SEQ, frame by frame: where the game keeps him (x, y, flags, screen ...),
// the sprites on the screen (jsnes' OAM: sprite 0 is the HUD's split) and whether the picture is black. For the ways up and down between screens
// (tests/test_ladderscroll.py): the ROM does not scroll there (AGENTS.md 5d).
//   node ladderscroll.mjs AREA REGION SCREEN X Y SEQ.json OUT.json      SEQ: [[buttons, frames], ...], buttons are names of BTN
// PICS=dir writes the picture of every frame there (fNNN.ppm). The enemies are taken away, those of a screen gone to too (KEEP=1 keeps them).
import {newOutside, BTN} from "./faxanadu.mjs";
import fs from "fs";

const [area, region, screen, x, y, seqFile, out = "/tmp/ladderscroll.json"] = process.argv.slice(2);
const g = newOutside(+area, +region, +screen, +x, +y);
g.wr("Player_InvincibilityPhase", 0);
if (!process.env.KEEP) for (let i = 0; i < 8; i++) g.wr(g.addr("CurrentSprites_Entities") + i, 0xff);
g.run(2);
g.wr("Player_PosX_Block", +x); g.wr("Player_PosX_Frac", 0); g.wr("Player_PosY", +y); g.wr("Player_Flags", 0x48);
g.wr("Player_JumpCurveIndex", 0); g.wr("Player_ClimbFlySpeedModifier", 0);
const frames = [];
const snap = () => {
  const oam = g.oam().filter((e, i) => e[0] < 0xef);
  frames.push({x: g.rd("Player_PosX_Block"), frac: g.rd("Player_PosX_Frac"), y: g.rd("Player_PosY"), flags: g.rd("Player_Flags"),
    tick: g.rd("Player_MovementTick"), jump: g.rd("Player_JumpCurveIndex"), climb: g.rd("Player_ClimbFlySpeedModifier"), joy: g.rd("Joy1_ButtonMask"),
    changed: g.rd("Joy1_ChangedButtonMask"), acc: g.rd("Player_MoveAcceleration") | g.rd("Player_MoveAcceleration_U") << 8, status: g.rd("Player_StatusFlag"),
    title: g.rd("PlayerTitle"), screen: g.rd("Area_CurrentScreen"), invinc: g.rd("Player_InvincibilityPhase"),
    scrollY: g.rd("PPU_ScrollY"), scrollV: g.rd("PPU_ScrollScreenVert"), dir: g.rd("Screen_ScrollDirection"), oam, black: !g.pixels.some(p => (p & 0xffffff) > 0x101010)});
};
g.run(2); snap();
for (const [buttons, n] of JSON.parse(fs.readFileSync(seqFile, "utf8"))) {
  for (const b of buttons) g.nes.buttonDown(1, BTN[b]);
  for (let i = 0; i < n; i++) {
    if (!process.env.KEEP && g.rd("Screen_ScrollDirection") === 0xff)    // (those of a screen gone to too, once it is there: loading their pictures is part of the change)
      for (let k = 0; k < 8; k++) g.wr(g.addr("CurrentSprites_Entities") + k, 0xff);
    g.run(1); snap(); if (process.env.PICS) g.ppm(`${process.env.PICS}/f${String(frames.length - 1).padStart(3, "0")}.ppm`); }
  for (const b of buttons) g.nes.buttonUp(1, BTN[b]);
}
fs.writeFileSync(out, JSON.stringify(frames));
console.log(frames.length, "frames");
