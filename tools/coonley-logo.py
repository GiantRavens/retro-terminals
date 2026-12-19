#!/usr/bin/env python3
"""Draw the Coonley Playhouse banner as braille dot art (banners/coonley.txt).

The Coonley Playhouse windows (Frank Lloyd Wright, 1912) are thin lead lines
on clear glass, with circles of red, blue and green. This keeps the simplest
part of that: a red circle beside a COONLEY wordmark set in Futura, over a
thin rule that carries a blue and a green circle, like the balloons on their
lead lines. It is drawn in braille, the way banners/next.txt and roci.txt are:
one mask, converted by tools/braille-layers.py, then coloured shape by shape
with `#: box` rules, since the circles and the letters share braille glyphs.

Run:  uv run --with pillow tools/coonley-logo.py   (writes banners/coonley.txt)
Needs ImageMagick (`magick`, used by braille-layers.py) and Futura (macOS).
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
S = 10                    # mask pixels per braille dot
COLS = 66                 # art width in columns; a cell is 2 x 4 dots
W, H = COLS * 2, 40       # dots: 10 rows
INDENT = 3                # spaces before the art

CAME, RED, BLUE, GREEN = "3E2D26", "C81D02", "0043A6", "4A6F24"
FUTURA = "/System/Library/Fonts/Supplemental/Futura.ttc"


def main():
    im = Image.new("L", (W * S, H * S), 0)
    d = ImageDraw.Draw(im)
    boxes = []

    def disc(x, y, r, colour, hole=0.0):
        d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=255)
        if hole:
            d.ellipse([(x - hole) * S, (y - hole) * S, (x + hole) * S, (y + hole) * S], fill=0)
        # the cells it covers, 1-based, art rows and banner columns
        boxes.append((int((y - r) // 4) + 1, int((y + r) // 4) + 1,
                      int((x - r) // 2) + 1 + INDENT, int((x + r) // 2) + 1 + INDENT, colour))

    # the red circle, a full row taller than the letters' cap height
    disc(12, 12, 11.5, RED)

    # the wordmark: Futura Medium caps, cap height about 20 dots (5 rows)
    text, left = "COONLEY", 30
    for size in range(400, 20, -2):
        font = ImageFont.truetype(FUTURA, size=size, index=0)
        l, t, r, b = d.textbbox((0, 0), text, font=font)
        if b - t <= 20 * S and r - l <= (W - left - 1) * S:
            break
    d.text((left * S - l, 2 * S - t), text, font=font, fill=255)

    # the rule with its balloons
    y = 31
    d.rectangle([0, y * S, W * S - 1, (y + 1) * S - 1], fill=255)
    disc(44, y + 0.5, 4.2, BLUE, hole=2.6)
    disc(58, y + 0.5, 3.0, GREEN)
    disc(100, y + 0.5, 2.2, RED)

    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "mask.png"
        im.save(p)
        out = subprocess.run([sys.executable, str(ROOT / "tools/braille-layers.py"),
                              "--width", str(COLS), "--layer", f"{p}:-"],
                             capture_output=True, text=True, check=True).stdout
    art = out.split("#PAINT")[0].rstrip("\n").splitlines()

    header = ["#: bg D6D7D7", f"#: base {CAME}", "#: frame 7E420C",
              "#: title COONLEY PLAYHOUSE"]
    header += [f"#: box {r0}-{r1} {c0}-{c1} {hx}" for r0, r1, c0, c1, hx in boxes]
    body = [" " * INDENT + l.rstrip() for l in art] + [
        "",
        " " * INDENT + "P L A Y H O U S E",
        "",
        " " * INDENT + "Frank Lloyd Wright  ·  Riverside, Illinois  ·  1912",
    ]
    (ROOT / "banners/coonley.txt").write_text("\n".join(header + body) + "\n")
    print(f"banners/coonley.txt: {len(body)} rows, {max(len(l) for l in body)} cols")


if __name__ == "__main__":
    main()
