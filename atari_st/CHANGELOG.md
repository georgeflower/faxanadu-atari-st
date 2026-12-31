# Changelog

One section per disk, newest first. A disk is named after its build
number, the number of commits in the repository when it was built:
`Fax147.st` is built from commit 147. The versions of one build
share its number: `Fax147.st` (512 KB ST, PAL), `Fax147 NTSC.st`,
`Fax147 1mb.st`, `Fax147 STE.st` and `Fax147 1mb blitter.st`, and
`make zip` gives the same files as a .zip for a hard disk.

Only builds that change the game are listed. Commits that only
change the tools, the tests or the documents are counted in the
number but get no section.

Disks sent before 31 December 2026 were numbered by hand. Up to
Fax100 the hand number was the build number less 34 (Fax098 was
build 132); Fax101, Fax102 and Fax103 were builds 141, 142 and 144.
This file uses build numbers throughout, with the old name in
brackets where it differs.

## Fax147 (31 Dec 2026)

- After LOADING, nothing is shown or played before the title. A
  screen of Eolis and a note of its music used to come first.
- The Magic and Power bars have their bottom edge, as on the NES.
- Quitting leaves TOS's text cursor as it was: no blinking cursor
  on the desktop.
- STE and 1 MB blitter: the hero keeps one pose through the
  sideways scroll, as on the ST, instead of a fast walk loop.
- `make zip`: the game as a .zip for a hard disk, with the program
  beside `DATA` (by krs).

## Fax144 (sent as Fax103, 29 Dec 2026)

- New: a version for an ST with 1 MB and a blitter
  (`Fax### 1mb blitter.st`). It uses the blitter for sprites and
  scrolls 4 pixels every frame, with the ST's 512 colours.
- The start-up messages fit the 40 columns of the screen; their
  ends were cut off.

## Fax142 (sent as Fax102, 19 Dec 2026)

- 1 MB ST and STE: the program keeps out of TOS's screen memory.
  When TOS gave it memory over its own screen, the Guru and the
  building colours could go missing.

## Fax141 (sent as Fax101, 18 Dec 2026)

- Colours from a standard NES palette in every scene, matched to
  the ST's 512 and the STE's 4096 colours by how they look. The
  intro sky is blue again, not purple.
- Where a screen has more than 16 colours, the merged colours keep
  the shading (the green marble in Trunk).
- Message boxes have the NES's red and green frame and size.
- The plain ST scrolls between screens 8 pixels every 2 frames
  instead of 16 every 4.
- The hero keeps the climbing pose through an up or down scroll.

## Fax135 (sent as Fax100, 10 Dec 2026)

- Disk names say what they are: `Fax### 1mb`, `NTSC`, `STE`.

## Fax134 (sent as Fax100, 9 Dec 2026)

- 1 MB ST: the hero is drawn faster behind the scenery, as in the
  fog of Mist.

## Fax133 (sent as Fax099, 8 Dec 2026)

- STE: the sideways scroll fits a 60 Hz frame, so the NTSC STE
  version scrolls every frame too.

## Fax132 (sent as Fax098, 7 Dec 2026)

- STE: the blitter draws the sprites, and the screen scrolls 4
  pixels every frame between screens, as on the NES.
- 1 MB ST: the hero's pictures are kept pre-shifted, so drawing him
  takes about a third less time.
- 1 MB versions: fixed a crash while reading the game into memory.

## Fax131 (sent as Fax097, 6 Dec 2026)

- New: versions for an ST with 1 MB (the whole game in memory, no
  waits at doors) and for an STE (4096 colours, Jaguar pads).
- The title screen says PORTED TO ATARI ST BY Q.

## Fax129 (sent as Fax095, 5 Dec 2026)

- Yes/no questions say YES=FIRE NO=ALT.
- Esc goes back in boxes and menus. Tab closes the player menu.
- HELP in the player menu lists the keys.
- A hint for the Mattock at the wall in Trunk.
- The glove, ointment and hourglass timers in the left margin;
  experience and gold shortened to fit (1.0K, 1.00M).
- Smooth up and down scroll, with the hero kept on the ladder.
- Fixed a frame of noise now and then.
- Fixed an item in Trunk showing for a moment after it was taken.

## Fax128 (sent as Fax094, 3 Dec 2026)

- Sound again: two disks had been built without it.

## Fax127 (sent as Fax093, 3 Dec 2026)

- In heavy rooms the game keeps the NES's speed and skips a
  picture instead of slowing down.

## Fax126 (2 Dec 2026)

- New: an NTSC version from the US ROM, which switches the ST to
  60 Hz.
- The whole game can be played from start to finish.

## Fax123 (29 Nov 2026)

- Boss rooms keep the hero visible (he could vanish in Ripasheiku's
  room when casting).
- Left and right choose on the title screen.
- The data files are in a `DATA` folder.

## Fax122 (27 Nov 2026)

- No dropped frames at the start of a scroll between screens.

## Fax121 (23 Nov 2026)

- Trunk's two ways up and down between screens without a ladder.
- Enemies carry on through a scroll.

## Fax120 (18 Nov 2026)

- The status bar is in the side margins, so 200 of the 208 lines of
  a screen are on show.
- No clicks in the music.
- Fixes to how far spells fly and to being knocked back off the
  side of a screen.

## Fax119 (15 Nov 2026)

- The camera moves only when it must, and slides.
- A straight jump with Up held catches a ladder.

## Fax118 (13 Nov 2026)

- The game starts when double-clicked in the AUTO folder.

## Fax117 (13 Nov 2026)

- White text in every box. T turns on a trainer.

## Fax115 (12 Nov 2026)

- The disk boots straight into the game.

## Fax114 (12 Nov 2026)

- Ripasheiku starts his pattern as on the NES. The shield stops
  enemy magic.

## Fax113 (12 Nov 2026)

- Controls: Up jumps at once, Fire is always the sword, Space casts.
- Fixes to the scroll and to coins.

## Fax112 (11 Nov 2026)

- The player menu takes every sprite off while it is open.

## Fax111 (11 Nov 2026)

- Enemies stay on the screen when a box closes.

## Fax110 (11 Nov 2026)

- The desktop gets its resolution back when you quit.

## Fax109 (11 Nov 2026)

- Return pauses. The springs, the fountain and the way to Mascon
  work. The time limit is kept through doors.

## Fax108 (10 Nov 2026)

- Fixed a crash at a locked door.
- LOADING on the game's own screen. The intro and ending in the
  NES's colours.

## Fax107 (10 Nov 2026)

- Joystick controls: Up jumps, goes through doors and talks; Space
  casts; Alternate goes back.

## Fax106 (9 Nov 2026)

- About 28 KB of memory freed.

## Fax105 (9 Nov 2026)

- Fixed the endless death. The Esc menu: save, continue or exit.

## Fax104 (9 Nov 2026)

- Sprites behind pillars for the hero and spells. Mist drawn
  faster. Songs and sound effects start and stop as on the NES.

## Fax103 (9 Nov 2026)

- People walking in towns. Saving at the Guru, and CONTINUE.

## Fax102 (9 Nov 2026)

- The first disk that plays the game: towns, shops, the title, the
  intro, the ending, a new game and the temple after dying.

## Fax94 to Fax101 (8 Nov 2026)

- Bosses: Rokusutahn, Borabohra, Ripasheiku, King Grieve,
  Zoradohna, Pakukame with Lilith, Zorugeriru and Shadow Eura.
- Items, the glove, ointment, pendant and Black Onyx, the player
  menu and equipment, using items, ranks, spells against enemies.

## Fax83 to Fax91 (7 and 8 Nov 2026)

- Every ordinary enemy, from the Snowman to Ishiisu.
- The areas packed so Mist fits on the disk.

## Fax60 to Fax82 (6 Nov 2026)

- The first disk images. Scrolling between screens, walking,
  jumping, ladders, the sword, being hit, magic, music and sound
  effects, whole areas with their doors, the mantra, and the first
  enemies.

## Before Fax60 (3 to 5 Nov 2026)

- The first screen of Eolis on the ST, the status bar, the hero and
  the frame loop. No disk yet.
