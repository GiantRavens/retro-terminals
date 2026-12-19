#!/usr/bin/env python3
"""Draw the Designers machines' boot splashes as braille dot art.

Each splash is a small, quiet drawing in braille dots, the way banners/next.txt
and roci.txt are drawn: a shape or two in the object's own colours, a
wordmark, and a line or two of plain text. Each is drawn here from geometry
(discs, rings, rules, set type) on one mask, converted by
tools/braille-layers.py, then coloured shape by shape with retro-banner's
`#: box` rules: braille paint rules go by glyph, and a red circle and dark
letters share full-cell glyphs, so a rectangle is the only way to tell them
apart.

Braille dots are square (a cell is 2 dots wide and 4 tall, and twice as tall
as it is wide), so geometry works in dots: a disc of radius r dots is round
on screen. Column c of a line is dots 2c and 2c+1; row r is dots 4r to 4r+3.
A coloured shape should own whole cells: keep shapes of different colours
in different cells, or the later box wins the shared one.

    uv run --with pillow tools/dot-splash.py            # all four
    uv run --with pillow tools/dot-splash.py taliesin   # just one
    tools/retro-banner taliesin                         # look at it

Needs ImageMagick (`magick`, used by braille-layers.py) and the macOS system
fonts Futura (Wright) and Helvetica Neue (the nearest system face to the
Akzidenz-Grotesk Braun set its type in). Colours are the measured ones from
build_profiles.DESIGN (see MACHINES.md). The Braun and Wright Foundation
logos are not drawn: they are live trademarks. The drawings show the objects.
"""
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
S = 10                       # mask pixels per braille dot
FUTURA = ("/System/Library/Fonts/Supplemental/Futura.ttc", 0)            # Medium
HELVETICA = ("/System/Library/Fonts/HelveticaNeue.ttc", 10)              # Medium


class Dots:
    """A mask in braille dots, plus the coloured boxes that go with it."""

    def __init__(self, cols, rows, indent=2):
        self.cols, self.rows, self.indent = cols, rows, indent
        self.im = Image.new("L", (cols * 2 * S, rows * 4 * S), 0)
        self.d = ImageDraw.Draw(self.im)
        self.boxes = []
        self.side = {}       # art row -> plain text, set at column side_col
        self.side_col = cols + 3

    # -- colour: the cells from dot (x0, y0) to dot (x1, y1), inclusive
    def colour(self, x0, y0, x1, y1, hexc):
        c0, c1 = int(x0 // 2), int(x1 // 2)
        r0, r1 = int(y0 // 4), int(y1 // 4)
        self.boxes.append((r0 + 1, r1 + 1, c0 + 1 + self.indent, c1 + 1 + self.indent, hexc))

    # -- shapes, in dots; pass hexc to colour the cells they cover
    def disc(self, x, y, r, hexc=None, hole=0.0):
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=255)
        if hole:
            self.d.ellipse([(x - hole) * S, (y - hole) * S, (x + hole) * S, (y + hole) * S], fill=0)
        if hexc:
            self.colour(x - r, y - r, x + r, y + r, hexc)

    def rect(self, x0, y0, x1, y1, hexc=None, fill=True):
        box = [x0 * S, y0 * S, (x1 + 1) * S - 1, (y1 + 1) * S - 1]
        if fill:
            self.d.rectangle(box, fill=255)
        else:
            self.d.rectangle(box, outline=255, width=S)
        if hexc:
            self.colour(x0, y0, x1, y1, hexc)

    def seg(self, x0, y0, x1, y1, w=1.2):
        self.d.line([x0 * S, y0 * S, x1 * S, y1 * S], fill=255, width=round(w * S))

    def text(self, s, x, y, cap, face, hexc=None, max_w=None):
        """Set s at most `cap` dots tall (cap height) and `max_w` wide, top-left
        at dot (x, y). Returns its width in dots."""
        path, idx = face
        size = cap * S * 1.4
        while True:     # largest size within the cap height and max_w
            font = ImageFont.truetype(path, size=round(size), index=idx)
            ht, hb = self.d.textbbox((0, 0), "H", font=font)[1::2]
            l, t, r, b = self.d.textbbox((0, 0), s, font=font)
            if hb - ht <= cap * S and (not max_w or r - l <= max_w * S):
                break
            size *= 0.98
        self.d.text((x * S - l, y * S - ht), s, font=font, fill=255)
        width = (r - l) / S
        if hexc:
            self.colour(x, y, x + width, y + cap, hexc)
        return width

    def write(self, key, header, below=()):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "mask.png"
            self.im.save(p)
            out = subprocess.run([sys.executable, str(ROOT / "tools/braille-layers.py"),
                                  "--width", str(self.cols), "--layer", f"{p}:-"],
                                 capture_output=True, text=True, check=True).stdout
        art = out.split("#PAINT")[0].rstrip("\n").splitlines()
        pad = " " * self.indent
        lines = []
        for i, l in enumerate(art):
            l = (pad + l).rstrip()
            if i in self.side:
                at = self.indent + self.side_col
                if l[at:].strip():
                    sys.exit(f"{key}: side text on row {i} would cover the drawing")
                l = l[:at].ljust(at) + self.side[i]
            lines.append(l)
        while lines and not lines[-1].strip():
            lines.pop()
        lines += [pad + b if b else "" for b in below]
        head = header + [f"#: box {r0}-{r1} {c0}-{c1} {hx}" for r0, r1, c0, c1, hx in self.boxes]
        (ROOT / f"banners/{key}.txt").write_text("\n".join(head + lines) + "\n")
        print(f"banners/{key}.txt: {len(lines)} rows, {max(len(l) for l in lines)} cols")


# ------------------------------------------------------------ Coonley Playhouse
def coonley():
    """A red circle, the COONLEY wordmark, and a lead line carrying balloons."""
    CAME, RED, BLUE, GREEN = "3E2D26", "C81D02", "0043A6", "4A6F24"
    v = Dots(66, 10, indent=3)
    v.disc(12, 12, 11.5, RED)
    v.text("COONLEY", 30, 2, 20, FUTURA, max_w=100)
    v.rect(0, 31, 131, 31)
    v.disc(44, 31.5, 4.2, BLUE, hole=2.6)
    v.disc(58, 31.5, 3.0, GREEN)
    v.disc(100, 31.5, 2.2, RED)
    v.write("coonley", ["#: bg D6D7D7", f"#: base {CAME}", "#: frame 7E420C",
                        "#: title COONLEY PLAYHOUSE"],
            ["", "P L A Y H O U S E", "",
             "Frank Lloyd Wright  ·  Riverside, Illinois  ·  1912"])


# ------------------------------------------------------------------- Taliesin
def taliesin():
    """Wright's red square beside the TALIESIN wordmark, over a band of
    textile-block squares."""
    CREAM, RED, OAK = "E6D2B4", "FD553B", "AB8D6A"   # bright red: dots read dim
    v = Dots(68, 9, indent=3)
    v.rect(0, 0, 21, 23, RED)                       # the red square, 22 x 24 dots
    v.text("TALIESIN", 32, 2, 20, FUTURA, max_w=104)
    # the band: a row of small blocks, each a square with a square inside it
    y0 = 28
    for i in range(17):
        x = i * 8
        v.rect(x, y0, x + 5, y0 + 6, fill=False)
        v.rect(x + 2, y0 + 2, x + 3, y0 + 4)
    v.colour(0, y0, 135, y0 + 6, OAK)
    v.write("taliesin", ["#: bg 2A1E14", f"#: base {CREAM}", "#: frame 7D6548",
                         "#: title TALIESIN"],
            ["", "S P R I N G   G R E E N ,   W I S C O N S I N", "",
             "Frank Lloyd Wright  ·  1911"])


# ------------------------------------------------------------------ Braun ET 66
def et66():
    """The ET 66 keypad as round keys: grey memory row, brown operators, the
    yellow equals key; the display above; ET 66 set beside it."""
    CREAM, GREY, BROWN, YELLOW, DISPLAY = "DCD2BE", "8A9188", "A69584", "DCC43C", "6C776D"
    v = Dots(62, 13, indent=3)
    v.rect(1, 1, 38, 5, DISPLAY, fill=False)        # the display window
    # keys: 4 across, 5 down, one key per 5 columns x 2 rows of cells
    for row in range(5):
        for col in range(4):
            x, y = 4 + col * 10, 12 + row * 8
            if row == 4 and col == 3:
                v.disc(x, y, 3.4, YELLOW)            # =
            elif col == 3:
                v.disc(x, y, 3.4, BROWN, hole=2.0)   # operators
            elif row == 0:
                v.disc(x, y, 3.4, GREY, hole=2.0)    # memory and clear
            else:
                v.disc(x, y, 3.4, CREAM, hole=2.0)   # digits
    v.text("ET 66", 56, 8, 20, HELVETICA, max_w=66)
    v.side_col = 28
    v.side = {9: "Dieter Rams  ·  Dietrich Lubs", 11: "Braun  ·  1987"}
    v.write("et66", ["#: bg 28292B", f"#: base {CREAM}", "#: frame 6C776D",
                     "#: title BRAUN ET 66"])


# ------------------------------------------------------------------ Braun AB 1
def ab1():
    """The AB 1 dial at ten past ten: twelve ticks, black hands, the yellow
    second hand straight down, the green alarm hand at three."""
    # The hand is saffron E4AC35, but on the pale face Ghostty's minimum
    # contrast turns that to near-black; 8C6513 is the palette's own yellow,
    # darkened until it reads on this background.
    INK, YELLOW, GREEN, RING = "221F23", "8C6513", "2F6432", "615E5B"
    v = Dots(62, 11, indent=3)
    cx, cy, R = 21.5, 21.5, 21
    v.disc(cx, cy, R, hole=R - 1.4)
    v.colour(cx - R, cy - R, cx + R, cy - R + 3, RING)          # rim: top cells
    v.colour(cx - R, cy + R - 3, cx + R, cy + R, RING)          # and bottom cells
    for h in range(12):
        a = math.radians(h * 30)
        r0 = R - (6 if h % 3 == 0 else 4.5)
        v.seg(cx + r0 * math.sin(a), cy - r0 * math.cos(a),
              cx + (R - 2.5) * math.sin(a), cy - (R - 2.5) * math.cos(a), 1.3)
    def hand(deg, length, w):
        a = math.radians(deg)
        v.seg(cx, cy, cx + length * math.sin(a), cy - length * math.cos(a), w)
    hand(10 * 30 + 10 * 0.5, 10.5, 2.2)      # hour hand at 10:10
    hand(10 * 6, 15.5, 1.6)                  # minute hand
    v.seg(cx + 3, cy, cx + 11, cy, 1.2)                         # alarm hand at 3
    v.colour(cx + 3, cy, cx + 11, cy, GREEN)
    v.seg(cx, cy + 3, cx, cy + 13, 1.0)                         # second hand
    v.colour(cx - 1, cy + 4, cx + 1, cy + 13, YELLOW)
    v.disc(cx, cy, 1.6)
    v.text("AB 1", 56, 8, 20, HELVETICA, max_w=66)
    v.side_col = 28
    v.side = {8: "Dieter Rams  ·  Dietrich Lubs", 10: "Braun  ·  1987"}
    v.write("ab1", ["#: bg E2E0E0", f"#: base {INK}", "#: frame 999994",
                    "#: title BRAUN AB 1"])


SCENES = {"coonley": coonley, "taliesin": taliesin, "et66": et66, "ab1": ab1}

if __name__ == "__main__":
    for name in sys.argv[1:] or SCENES:
        SCENES[name]()
