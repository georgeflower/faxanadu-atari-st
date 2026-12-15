Part of the port's briefing, moved out of [`AGENTS.md`](../AGENTS.md) (read that first). Section numbers are the same as before, so "AGENTS 5i" in the code still means section 5i, now in its own file.

## 5. Facts read from the disassembly (US)

- **Scrolling is between screens** [verified in the ROM, `tools/refnes/scroll_probe.mjs`]. In normal play the camera is still. Leaving a screen costs 14 frames of preparation and then exactly 64 frames of 4 pixels (`Game_MainLoop` runs `Screen_HandleScroll` four times a frame, one pixel each), 256 pixels in all, with nothing else going on. The Europe ROM and the US build do the same. Up and down the ROM does not scroll: the picture goes black and the new screen comes (measured; the port scrolls, a deliberate difference: 5d, Up and down, and 8). `Screen_HandleScroll` has two more callers that are not read yet.
- **The picture is a 32-line HUD on top of a 256x208 playfield** (NES screen 256x240) [verified in a jsnes screenshot; the HUD is split from the playfield with a sprite-0 hit]. 208 lines do not fit 200: the ST shows 200 of them and puts the HUD in the side margins (7b, 5c').
- The hero starts on a first screen with no neighbouring screens (`Area_ScreenToTheLeft/Right/Above/Below` all `$FF`); the castle door at x 192 (Up) leads to Eolis, screen 1, which has screens on both sides. Eolis is area 0.
- Interaction scripts: a script language runs all NPC and item interactions (`IScripts_*`, `IScriptAction_*`). The port should run the ROM's own scripts through a small interpreter, not hand-code each dialogue.
- Passwords: `IScriptAction_ShowPassword`; the format is in chipx86's notes.
