#!/usr/bin/env python3
"""design-splash.py -- draw the Design pack's boot splashes as pixel art.

The four Design machines (Braun ET 66, Braun AB 1, Taliesin, Coonley
Playhouse) boot with pictures, not ASCII line art: a calculator keypad, a
clock face, a field of concrete textile blocks, an art-glass window. Pictures
like these are geometry (circles, hands, tiles), so they are drawn here from
shapes and written out as ordinary banner files, which stay plain data that
anyone can edit by hand afterwards.

Output format: banners/<key>.txt using retro-banner's `#: block` directive.
Each colour is a key glyph; a key glyph renders as a solid cell of its colour.
Keys are symbols (# @ $ & * ~ ^), never letters, because the rule applies to
every occurrence in the file: a letter key would also turn that letter in the
side text into a block. Two columns make one square pixel (a cell is about twice as tall as
it is wide), so geometry here works in "pixel units": x = column / 2,
y = row, and a circle of radius r is r tall and 2r columns wide.

    python3 tools/design-splash.py            # rewrite all four banners
    python3 tools/design-splash.py et66       # just one
    tools/retro-banner et66 --no-color        # check the drawing as letters

Colours are the measured ones from build_profiles.DESIGN (see MACHINES.md);
nothing here invents a colour the object does not have.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BANNERS = os.path.join(HERE, os.pardir, "banners")


class Canvas:
    """A grid of key letters. ' ' is empty (the banner band shows through)."""

    def __init__(self, cols, rows):
        self.cols, self.rows = cols, rows
        self.cells = [[" "] * cols for _ in range(rows)]

    def each(self):
        for r in range(self.rows):
            for c in range(self.cols):
                # centre of the cell, in pixel units
                yield r, c, (c + 0.5) / 2, r + 0.5

    def fill(self, key, test):
        for r, c, x, y in self.each():
            if test(x, y):
                self.cells[r][c] = key

    def disc(self, key, cx, cy, rad):
        self.fill(key, lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 <= rad ** 2)

    def ring(self, key, cx, cy, r_out, r_in):
        self.fill(key, lambda x, y: r_in ** 2 < (x - cx) ** 2 + (y - cy) ** 2 <= r_out ** 2)

    def rect(self, key, x0, y0, x1, y1):
        self.fill(key, lambda x, y: x0 <= x < x1 and y0 <= y < y1)

    def segment(self, key, x0, y0, x1, y1, width):
        dx, dy = x1 - x0, y1 - y0
        ln2 = dx * dx + dy * dy

        def near(x, y):
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / ln2))
            px, py = x0 + t * dx, y0 + t * dy
            # distance measured with y doubled back to cell rows, so a hand is
            # one cell thick whatever its angle
            return math.hypot((x - px) * 2, (y - py)) <= width
        self.fill(key, near)

    def text(self, row, col, s):
        for i, ch in enumerate(s):
            if 0 <= col + i < self.cols:
                self.cells[row][col + i] = ch

    def lines(self):
        return ["".join(r).rstrip() for r in self.cells]


def write(key, header, canvas, side, side_col):
    """Header + art, with the `side` text column laid beside it."""
    art = canvas.lines()
    out = []
    for i, line in enumerate(art):
        t = side[i] if i < len(side) else ""
        out.append((line.ljust(side_col) + t).rstrip() if t else line)
    while out and not out[-1].strip():
        out.pop()
    path = os.path.join(BANNERS, f"{key}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(header) + "\n" + "\n".join(out) + "\n")
    print(f"wrote {os.path.relpath(path)}  ({len(out)} rows, "
          f"{max(len(l) for l in out)} cols)")


# --------------------------------------------------------------- Braun ET 66

def et66():
    """The keypad: round keys, black for numbers, brown for operators, grey-
    green for memory, one yellow '='. The display and the on/off buttons sit
    above it. Key colours as measured on the V&A photograph."""
    cv = Canvas(36, 17)  # row 0 display + on/off, 1 memory, 3.. keys
    cv.rect("#", 1.0, 0.0, 12.5, 1.0)                  # display window
    cv.rect("@", 13.5, 0.0, 14.5, 1.0)                  # on (green)
    cv.rect("&", 15.0, 0.0, 16.0, 1.0)                  # off (red)
    rows = [
        ("~", ["+-", "MC", "MR", "M-"]),
        ("$", ["C", "v", "%", "/"]),
        ("*", ["7", "8", "9", "x"]),
        ("*", ["4", "5", "6", "-"]),
        ("*", ["1", "2", "3", "+"]),
        ("*", ["0", ".", "=", ""]),
    ]
    # A key is two rows, the lower one narrower, so it reads as a round key
    # lit from above; a blank row separates the rows of keys.
    for ri, (kind, labels) in enumerate(rows):
        top = 1 if kind == "~" else ri * 3
        for ci, lab in enumerate(labels):
            if not lab:
                continue
            key = kind
            if kind == "*" and (ci == 3 or lab == "."):
                key = "$"                               # operators and '.' are brown
            if lab == "=":
                key = "^"
            left = 2 + ci * 8
            shape = [(0, 6), (1, 5)] if kind != "~" else [(0, 6)]
            mid = 0
            for dr, (c0, c1) in enumerate(shape):
                for c in range(left + c0, left + c1):
                    cv.cells[top + dr][c] = key
            cv.text(top + mid, left + 3 - (len(lab) + 1) // 2 + (1 if len(lab) == 1 else 0) - (0 if len(lab) == 1 else 0), lab)
    header = [
        "#: bg 28292B",
        "#: base DCD2BE",
        "#: block 6C776D #",
        "#: block 345A38 @",
        "#: block C8402F &",
        "#: block 30342D ~",
        "#: block 423930 $",
        "#: block 1A1A1A *",
        "#: block DCC43C ^",
        "#: paint 1E1E1E =",
        "#: title BRAUN ET 66",
    ]
    side = [""] * 3 + ["B R A U N", "", "ET 66  control", "",
                       "Dieter Rams", "Dietrich Lubs", "1987", "",
                       "Weniger, aber besser."]
    write("et66", header, cv, side, 38)


# --------------------------------------------------------------- Braun AB 1

def ab1():
    """The white travel alarm at ten past ten: black hands, the saffron
    second hand, the green alarm-set hand, twelve tick marks."""
    cv = Canvas(42, 19)
    cx, cy, R = 10.5, 9.5, 9.0
    cv.ring("#", cx, cy, R, R - 0.55)                  # case edge, silver-grey
    for h in range(12):
        a = math.radians(h * 30 - 90)
        r0 = R - (2.0 if h % 3 == 0 else 1.5)
        cv.segment("@", cx + r0 * math.cos(a), cy + r0 * math.sin(a),
                   cx + (R - 1.0) * math.cos(a), cy + (R - 1.0) * math.sin(a), 0.5)

    def hand(key, minutes_on_dial, length, width, tail=0.0):
        a = math.radians(minutes_on_dial * 6 - 90)
        cv.segment(key, cx - tail * math.cos(a), cy - tail * math.sin(a),
                   cx + length * math.cos(a), cy + length * math.sin(a), width)
    hand("&", 35, 4.5, 0.5)                            # alarm hand at 7
    hand("@", 50.8, 5.0, 0.9)                          # hour hand, 10:10
    hand("@", 10, 7.2, 0.7)                            # minute hand
    hand("*", 31, 7.8, 0.45, tail=2.0)                 # second hand
    cv.disc("*", cx, cy, 0.7)                          # hub
    for n, lab in ((12, "12"), (3, "3"), (6, "6"), (9, "9")):
        a = math.radians(n * 30 - 90)
        r = R - 3.1
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        cv.text(int(y), int(x * 2) - len(lab) // 2, lab)
    header = [
        "#: bg E2E0E0",
        "#: base 221F23",
        "#: block 999994 #",
        "#: block 221F23 @",
        "#: block E4AC35 *",
        "#: block 2F6432 &",
        "#: title BRAUN AB 1",
    ]
    side = [""] * 4 + ["B R A U N", "", "AB 1", "Reisewecker", "",
                       "Dietrich Lubs", "Dieter Rams", "", "less, but better"]
    write("ab1", header, cv, side, 46)


# --------------------------------------------------------------- Taliesin

TILE = [   # one textile block, 7 x 7 pixels: # face, @ lit edge, $ shadow
           # edge, & recess. Two stepped L's in opposite corners around a
           # sunk centre, light from the top left.
    "@@@@@@$",
    "@&&&##$",
    "@&####$",
    "@##&##$",
    "@####&$",
    "@##&&&$",
    "$$$$$$$",
]


def taliesin():
    """Wright's concrete textile blocks, laid three by two with dark joints,
    and his Cherokee Red signature square set into the corner."""
    cv = Canvas(46, 17)
    for by in range(2):
        for bx in range(3):
            ox, oy = bx * 7.5 + 0.5, by * 7.5 + 0.5
            for ty, row in enumerate(TILE):
                for tx, k in enumerate(row):
                    cv.rect(k, ox + tx, oy + ty, ox + tx + 1, oy + ty + 1)
    cv.rect("*", 20.0, 15.0, 22.5, 17.0)              # the red square
    header = [
        "#: bg 2A1E14",
        "#: base E6D2B4",
        "#: block AB8D6A #",
        "#: block C9AE84 @",
        "#: block 7D6548 $",
        "#: block 4C3A28 &",
        "#: block 91493E *",
        "#: title TALIESIN",
    ]
    side = [""] * 3 + ["T A L I E S I N", "", "Spring Green, Wisconsin",
                       "Frank Lloyd Wright", "", "textile block,",
                       "cast concrete,", "", "the red square:",
                       "his signature tile"]
    write("taliesin", header, cv, side, 49)


# ------------------------------------------------------- Coonley Playhouse

def coonley():
    """The playhouse window: clear glass, zinc came lines, and the balloons,
    flags and confetti in red, blue and green."""
    cv = Canvas(48, 17)
    W, H = 24.0, 17.0
    # came lines (thin dark lines in the clear glass)
    for x in (0.0, 3.0, 23.5):
        cv.rect("#", x, 0, x + 0.5, H)
    for y in (0.0, 6.0, 16.0):
        cv.rect("#", 0, y, W, y + 1)
    cv.rect("#", 15.0, 6.0, 15.5, 16.0)
    cv.rect("#", 3.0, 11.0, 15.0, 12.0)
    # balloons
    for k, x, y, r in (("@", 7.0, 3.0, 2.0), ("$", 12.5, 2.8, 1.5), ("&", 19.0, 3.3, 2.1),
                       ("$", 7.5, 8.6, 1.7), ("@", 11.5, 9.0, 1.2),
                       ("&", 19.5, 10.0, 1.9), ("@", 19.0, 14.0, 1.3),
                       ("$", 10.0, 14.0, 1.4)):
        cv.disc(k, x, y, r)
    # strings and a flag
    cv.rect("#", 1.25, 2.0, 1.5, 10.0)
    cv.rect("@", 1.5, 2.0, 2.75, 4.0)
    # confetti squares
    for k, x, y in (("@", 16.0, 1.0), ("$", 22.0, 8.0), ("&", 5.0, 14.0),
                    ("@", 13.5, 7.0), ("$", 21.5, 14.5), ("&", 13.0, 13.5)):
        cv.rect(k, x, y, x + 0.5, y + 1)
    header = [
        "#: bg D6D7D7",
        "#: base 3E2D26",
        "#: block 5F544D #",
        "#: block C81D02 @",
        "#: block 0043A6 $",
        "#: block 56802A &",
        "#: title COONLEY PLAYHOUSE",
    ]
    side = [""] * 3 + ["COONLEY PLAYHOUSE", "Riverside, Illinois", "1912", "",
                       "Frank Lloyd Wright", "", "clear glass, zinc cames,",
                       "balloons, flags", "and confetti"]
    write("coonley", header, cv, side, 50)


SCENES = {"et66": et66, "ab1": ab1, "taliesin": taliesin, "coonley": coonley}

if __name__ == "__main__":
    for name in (sys.argv[1:] or SCENES):
        SCENES[name]()
