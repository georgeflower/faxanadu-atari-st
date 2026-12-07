/*
 * A TOS .PRG is a flat image, so everything lands in one output section.
 *
 * The order matters: .data (the variables) comes right behind the boot jump, so PC-relative references to it from
 * the first 32 KB of code stay inside the 68000's signed 16-bit displacement however large the code grows.
 * .sounddata (the songs, 150 KB) and .stack go last: nothing reaches them with a displacement. The program finds the sounds from
 * its first byte plus sound_start.
 *
 * .text.ste (the STE build's blitter code, src/steblit.s; nothing in the other builds) lies behind the tables: in .text.late it would push
 * .rodata out of the reach of .text.
 *
 * image_size is the length of the whole image, for Mshrink.
 */
SECTIONS
{
  . = 0;

  .text :
  {
    *(.text.boot)
    *(.text.early)
    *(.data*)
    *(.text)
    *(.text.late)
    *(.rodata*)
    *(.herodata)
    *(.batchdata)
    *(.text.ste)
    sound_start = ABSOLUTE(.);
    *(.sounddata)
    *(.stack*)
    image_size = ABSOLUTE(.);
  }

  /DISCARD/ :
  {
    *(.comment*)
    *(.note*)
    *(.eh_frame*)
  }
}
