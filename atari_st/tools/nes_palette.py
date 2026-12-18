"""The 64 NES master colours as jsnes shows them (R, G, B), the emulator the port is checked against.

Use one table everywhere and check it against the reference emulator, not a "standard" table: the Zelda port found a
popular table gave the wrong hues for some levels.
"""
NES_RGB = (
    (82,82,82), (0,0,180), (0,0,160), (61,0,177), (105,0,116), (91,0,0), (95,0,0), (64,24,0),
    (16,47,0), (8,74,8), (0,103,0), (0,66,18), (0,40,109), (0,0,0), (0,0,0), (0,0,0),
    (231,213,196), (0,64,255), (34,14,220), (107,71,255), (159,0,215), (215,10,104), (188,25,0), (177,84,0),
    (91,106,0), (3,140,0), (0,171,0), (0,136,44), (0,114,164), (0,0,0), (0,0,0), (0,0,0),
    (248,248,248), (60,171,255), (129,121,255), (197,91,255), (242,72,255), (255,73,223), (255,109,71), (247,180,0),
    (255,224,0), (117,227,0), (43,244,3), (46,184,120), (24,226,229), (120,120,120), (0,0,0), (0,0,0),
    (255,255,255), (190,242,255), (184,184,248), (216,184,248), (255,182,255), (255,195,255), (255,209,199), (255,218,154),
    (248,237,136), (221,255,131), (184,248,184), (172,248,245), (176,255,255), (248,216,248), (0,0,0), (0,0,0),
)

# The colours the ST and the STE builds are made from (`st_convert.st_rgb`): the NES palette of FCEUX (its classic default table), which is what most NES
# players and longplays show (the author's reference video of Fax104 matches it: the intro's sky (19, 56, 94) is $0C (24, 60, 92), the ground (254, 156, 49) $27
# (252, 152, 56), the trunk (204, 90, 7) $17 (200, 76, 12); Trunk's bricks $18 are gold (136, 112, 0), where jsnes has an olive green). jsnes' own table
# (NES_RGB above) stays the one for everything compared with jsnes' pictures.
NES_RGB_ST = tuple(((v >> 16) & 255, (v >> 8) & 255, v & 255) for v in (
    0x747474, 0x24188C, 0x0000A8, 0x44009C, 0x8C0074, 0xA80010, 0xA40000, 0x7C0800,
    0x402C00, 0x004400, 0x005000, 0x003C14, 0x183C5C, 0x000000, 0x000000, 0x000000,
    0xBCBCBC, 0x0070EC, 0x2038EC, 0x8000F0, 0xBC00BC, 0xE40058, 0xD82800, 0xC84C0C,
    0x887000, 0x009400, 0x00A800, 0x009038, 0x008088, 0x000000, 0x000000, 0x000000,
    0xFCFCFC, 0x3CBCFC, 0x5C94FC, 0xCC88FC, 0xF478FC, 0xFC74B4, 0xFC7460, 0xFC9838,
    0xF0BC3C, 0x80D010, 0x4CDC48, 0x58F898, 0x00E8D8, 0x787878, 0x000000, 0x000000,
    0xFCFCFC, 0xA8E4FC, 0xC4D4FC, 0xD4C8FC, 0xFCC4FC, 0xFCC4D8, 0xFCBCB0, 0xFCD8A8,
    0xFCE4A0, 0xE0FCA0, 0xA8F0BC, 0xB0FCCC, 0x9CFCF0, 0xC4C4C4, 0x000000, 0x000000,
))
