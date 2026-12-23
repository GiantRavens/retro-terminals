#!/usr/bin/env python3
"""
Retro terminal profile generator for iTerm2.

Compiles a compact, human-editable SPEC (hex palettes + a few settings per
"machine") into iTerm2's verbose Dynamic Profile JSON and writes it to the
folder iTerm2 hot-loads:

    ~/Library/Application Support/iTerm2/DynamicProfiles/retro-terminals.json

Design notes (Cognitive Honing: push logic down, keep the spec declarative):
  * Colors are authored as #RRGGBB hex; this tool expands them to iTerm2's
    {Red/Green/Blue Component} float dicts.
  * GUIDs are derived deterministically from the profile name (uuid5), so
    re-running UPDATES each profile in place instead of creating duplicates.
    (In iTerm2 the Guid is the identity — never randomize it between runs.)
  * Bitmap/pixel fonts (C64, Terminus, Glass TTY, IBM 3270, Departure Mono)
    render crisp only with anti-aliasing OFF, so each spec carries an `aa` flag.

Run:  python3 build_profiles.py            # write + report
      python3 build_profiles.py --stdout   # print JSON, don't write
      python3 build_profiles.py --no-titles # leave title components to iTerm2 defaults
"""

import json
import os
import sys
import uuid

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

NS = uuid.uuid5(uuid.NAMESPACE_DNS, "retro-terminals.skiplevens")


def guid(name: str) -> str:
    return str(uuid.uuid5(NS, name)).upper()


def color(hexstr: str) -> dict:
    """#RRGGBB -> iTerm2 sRGB color dict (components 0..1)."""
    h = hexstr.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return {
        "Color Space": "sRGB",
        "Red Component": round(r, 6),
        "Green Component": round(g, 6),
        "Blue Component": round(b, 6),
        "Alpha Component": 1.0,
    }


def hexof(c: dict) -> str:
    """iTerm2 color dict -> 'RRGGBB'. The inverse of color(), so the shell
    palette emitter reads the same built profiles the JSON does — one source."""
    return "".join(
        f"{round(c[k] * 255):02X}"
        for k in ("Red Component", "Green Component", "Blue Component")
    )


# Cursor types
UNDERLINE, VBAR, BOX = 0, 1, 2


# Per-font baseline leading. iTerm2's cell height = font natural line height x
# Vertical Spacing, and these fonts differ wildly in built-in leading (CoreText
# line-height / point-size, measured 2026-07-04):
#   C64 Pro Mono / Print Char 21 / Bedstead / Courier  1.00  (zero leading —
#     faithful 8x8 character-ROM conversions; rows touch at vspacing 1.0)
#   Glass TTY VT220 1.04   Terminus/IBM 3270 1.09
#   Menlo 1.16   Departure Mono 1.27  (comfortable as-is)
# This map normalizes every font toward a ~1.15-1.20 effective cell ratio.
# A profile's explicit vspacing= is an EXTRA multiplier on this baseline
# (so the CRT tube bumps stack on top instead of being swallowed).
FONT_LEADING = {
    "Courier": 1.18,
    "C64 Pro Mono": 1.18,
    "Print Char 21": 1.18,
    "Bedstead": 1.18,
    "Glass TTY VT220": 1.12,
    "Terminus (TTF)": 1.08,
    "IBM 3270": 1.08,
    # Convair Mono's cell height EQUALS its em (1120/1120) -- tighter than any
    # other face here, so it needs the leading the design deliberately omits.
    "Convair Mono": 1.20,
    # Radiant Prime Mono has the same 1:1 cell-to-em problem (1080/1080) AND is
    # unicase, which compounds it: with no descenders and no x-height, every row
    # is a solid band of cap-height glyphs with nothing breaking the vertical
    # rhythm between them. It needs more air than Convair, not the same.
    "Radiant Prime Mono": 1.28,
}


# Nerd Font symbol fallback for non-ASCII glyphs (nvim-web-devicons, Neo-tree,
# lualine, etc.). The retro fonts are character-ROM conversions with no
# Private Use Area glyphs, so file icons render as '?'. iTerm2's ASCII /
# non-ASCII font split fixes this surgically: ASCII (99.9% of a terminal's
# life) stays in the machine font; anything beyond renders from JetBrains Mono
# Nerd Font Mono, installed by fonts/install-fonts.py (brew cask
# font-jetbrains-mono-nerd-font). "JetBrainsMonoNFM-Regular" is its PostScript
# name, verified via CoreText. It replaced the icons-only SymbolsNFM on
# 2026-12-23 because it also has braille. No machine font has braille, so with
# SymbolsNFM iTerm2 borrowed the dots from a system font at the small fallback
# size, about half the cell height, and every braille banner (NeXT, Rocinante,
# the Designers splashes) showed as sparse dots with wide gaps. Here braille and
# icons are both one cell wide at the machine's cell size, so the dots sit as
# Ghostty draws them. Ghostty needs none of this: it draws braille itself and
# ships a built-in Nerd Font fallback; build_ghostty.py only emits font-family.
# Purists can instead keep icons ASCII inside nvim — see
# integration/nvim/lua/retro/icons.lua.
SYMBOLS_FONT = "JetBrainsMonoNFM-Regular"
SYMBOLS_EM = 0.6      # every glyph in it, braille and icons alike, is 0.6 em wide


def symbols_font(size, family):
    """The non-ASCII font string, sized so one glyph is one machine cell wide,
    but never above the machine's own point size: its braille is 1.19 em tall,
    and a square or very wide machine font (C64 Pro Mono) would otherwise get a
    fallback so large the dots spill out of the cell's height."""
    cell = size * FONT_CELL_EM.get(family, 0.6)
    return f"{SYMBOLS_FONT} {max(6, min(size, round(cell / SYMBOLS_EM)))}"

# iTerm2 stores a font as ONE string, "<name> <size>", and its parser takes a
# bare number inside a family name as the size. "IBM 3270 16" opened WOPR,
# MS-DOS Editor and Dieselpunk at a 3270-point face: a one-cell grid stretched
# across the whole display (measured 2026-09-30: cols=1 rows=1). A PostScript
# name has no spaces, so there is nothing to misread. Families listed here get
# their PostScript name in the iTerm2 string by default; an explicit
# `iterm_font` still wins. _iterm_font_string() refuses any name that would
# still carry a numeric word, so a new font of this shape fails the build
# instead of the window.
ITERM_POSTSCRIPT = {
    "IBM 3270": "3270-Regular",
    "Print Char 21": "PrintChar21",
}


def _iterm_font_string(name, size):
    """-> "<name> <size>" for iTerm2, or raise if iTerm2 would misparse it."""
    numeric = [w for w in name.split() if w.replace(".", "", 1).isdigit()]
    if numeric:
        raise ValueError(
            f"iTerm2 font name {name!r} contains the bare number {numeric[0]!r}, "
            f"which iTerm2 reads as the point size. Add the PostScript name to "
            f"ITERM_POSTSCRIPT (or pass iterm_font=).")
    return f"{name} {size}"

# Scrollback cap, applied to every generated profile. See the "--- terminal ---"
# block in machine() for why this is set explicitly rather than inherited from
# the Default profile.
SCROLLBACK_LINES = 50000


# Machine-font advance width as a fraction of point size ('M' advance / size,
# measured via CoreText 2026-07-04). The fallback font's glyphs advance
# SYMBOLS_EM, so it must be sized to the machine font's CELL width, not its
# point size, or every icon spans ~2 cells and swallows
# the first letter of the filename next to it (Neo-tree budgets icon + one
# space). C64 Pro Mono is a true square font (1.0): no scaling needed there.
FONT_CELL_EM = {
    "Courier": 0.60,
    "Menlo": 0.602,
    "Glass TTY VT220": 0.50,
    "Terminus (TTF)": 0.50,
    "IBM 3270": 0.54,
    "Departure Mono": 0.636,
    "C64 Pro Mono": 1.0,
    "Print Char 21": 0.875,
    "Bedstead": 0.60,
    "Convair Mono": 0.548,   # 614/1120 advance
    "Martian Mono Nr Rg": 0.65,    # 650/1000 advance
    "Fragment Mono": 0.618,        # 618/1000 advance; natural line 1.2, so
                                   # no FONT_LEADING entry (Menlo-like)
    "Radiant Prime Mono": 0.704,   # 760/1080 advance -- the widest cell here,
                                   # so Nerd Font fallback glyphs need scaling
                                   # up to match or icons sit small in the cell
}


def machine(
    name,
    font,
    size,
    bg,
    fg,
    ansi,               # list of 16 hex strings (ANSI 0..15)
    bold=None,
    cursor=None,
    cursor_text=None,
    selection=None,
    selected_text=None,
    link=None,
    cursor_type=BOX,
    blink=False,
    aa=True,            # anti-alias ASCII glyphs (False = crisp pixels)
    symbols=True,       # Nerd Font fallback for non-ASCII (icons in nvim etc.)
    bright_bold=True,
    min_contrast=None,  # None = auto; see the light-ground rule below
    ghostty_min_contrast=None,  # WCAG ratio (1..21); Ghostty-specific
    transparency=0.0,
    blur=False,
    blur_radius=2.0,
    vspacing=1.0,       # extra multiplier on the font's FONT_LEADING baseline
    hspacing=1.0,
    tab=None,           # optional tab-color accent hex
    blurb="",           # human note, dropped into a comment sibling file
    ns="Retro",         # namespace: name prefix ("Retro · X") + tag group
    iterm_font=None,    # iTerm2-only font name override; see below
    font_style=None,    # Ghostty-only style member override; see below
    use_bold_font=True, # False = bold text is a COLOR change, not a heavier face
):
    # LIGHT GROUNDS GET REVERSE-VIDEO PROTECTION BY DEFAULT.
    #
    # A palette is designed for coloured text ON the ground. Reverse video
    # inverts that: the colour becomes the CELL and the ground becomes the
    # glyph -- so on a pale machine, every mid-tone slot turns into pale ink on
    # a mid field, which is the one combination irradiation punishes hardest.
    # Contrast ratio is symmetric and says these are the same; legibility is
    # not, and they are not.
    #
    # This was found as "whiteprint's reversed white is hard to read", but
    # Whiteprint has 4 weak slots and Atompunk has 12 -- 9 of the 10 light
    # machines were unprotected and only Solarpunk had ever been fixed, by
    # hand. Fixing the instance would have left the class, and the next light
    # machine would arrive unprotected too.
    #
    # Minimum Contrast is the right tool precisely because it does NOT edit the
    # palette: iTerm2 and Ghostty nudge the foreground at RENDER time, only for
    # pairings that are actually too close. Plan 9's exact acme colours and the
    # Spectrum's exact ROM colours stay exact in the swatches; only unreadable
    # combinations move.
    if min_contrast is None:
        r, g, b = (int(bg[i:i + 2], 16) / 255 for i in (0, 2, 4))
        light = 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.5   # perceptual enough
        min_contrast = 0.45 if light else 0.0
    if ghostty_min_contrast is None and min_contrast:
        ghostty_min_contrast = 3.0

    bold = bold or fg
    cursor = cursor or fg
    cursor_text = cursor_text or bg
    selection = selection or ansi[8]
    selected_text = selected_text or fg
    link = link or ansi[12]
    # iTerm2 resolves some faces only by their POSTSCRIPT name -- its own font
    # picker writes that form back into the profile. Ghostty, meanwhile, needs
    # the FAMILY name or it cannot find the bold and italic members. So `font`
    # stays the true family (and keys the metric tables below), while
    # `iterm_font` overrides just the string iTerm2 reads.
    #
    # A profile may also elect a NON-Regular member as its base face (see
    # Convair Whiteprint). iTerm2 needs nothing extra -- the PostScript name in
    # `iterm_font` already pins the weight. Ghostty resolves by family and would
    # silently drop back to Regular, so it needs the style named separately in
    # `font_style`, or the same profile renders at two different weights
    # depending on which terminal opened it.
    fontstr = _iterm_font_string(
        iterm_font or ITERM_POSTSCRIPT.get(font, font), size)

    p = {
        # Bare machine name. The pack used to prefix this ("Retro · Paper
        # Teletype"), but the Tag below is what iTerm2 actually groups by, so
        # the prefix only made every profile list read like a filing system.
        "Name": name,
        "Pack": ns,
        "Guid": guid(name),
        "Tags": [ns.lower()],
        "Dynamic Profile Parent Name": "Default",
        # --- fonts ---
        "Normal Font": fontstr,
        # Ignored by iTerm2 (unknown keys pass through); build_ghostty prefers it.
        "Ghostty Font Family": font,
        "Non Ascii Font": (
            symbols_font(size, font) if symbols else fontstr
        ),
        "Use Non-ASCII Font": symbols,
        "ASCII Anti Aliased": aa,
        # Symbol glyphs are vector outlines — keep them AA'd even when the
        # machine font renders as crisp pixels.
        "Non-ASCII Anti Aliased": True if symbols else aa,
        # When the base face is ALREADY the family's heaviest member there is no
        # bolder one to reach for, and leaving this on invites iTerm2's synthetic
        # bold (a second draw, offset a pixel) -- which on a light ground reads
        # as a smear, not emphasis. Those profiles carry the distinction in
        # Bold Color instead.
        "Use Bold Font": use_bold_font,
        "Use Italic Font": True,
        "Horizontal Spacing": hspacing,
        "Vertical Spacing": round(FONT_LEADING.get(font, 1.0) * vspacing, 3),
        "Draw Powerline Glyphs": False,
        # --- cursor ---
        "Cursor Type": cursor_type,
        "Blinking Cursor": blink,
        # --- rendering ---
        "Use Bright Bold": bright_bold,
        "Minimum Contrast": min_contrast,
        "Transparency": transparency,
        "Blur": blur,
        "Blur Radius": blur_radius,
        # --- terminal ---
        # Set EXPLICITLY, not inherited. These profiles carry
        # "Dynamic Profile Parent Name": "Default", so anything left unset
        # follows whatever Default happens to be — and an unlimited-scrollback
        # Default silently propagates to every profile here. iTerm2 reflows the
        # scrollback on the same thread that handles keystrokes, so the cost is
        # O(buffer): invisible on a fresh session, painful after a long one.
        # 50k lines is generous for a terminal and bounded for the renderer.
        "Unlimited Scrollback": False,
        "Scrollback Lines": SCROLLBACK_LINES,
        # --- core colors ---
        "Background Color": color(bg),
        "Foreground Color": color(fg),
        "Bold Color": color(bold),
        "Cursor Color": color(cursor),
        "Cursor Text Color": color(cursor_text),
        "Selection Color": color(selection),
        "Selected Text Color": color(selected_text),
        "Link Color": color(link),
        "Cursor Guide Color": color(selection),
    }
    for i, hx in enumerate(ansi):
        p[f"Ansi {i} Color"] = color(hx)
    if ghostty_min_contrast is not None:
        p["_ghostty_min_contrast"] = ghostty_min_contrast
    if font_style:
        p["Ghostty Font Style"] = font_style
    if tab:
        p["Use Tab Color"] = True
        p["Tab Color"] = color(tab)
    p["_note"] = blurb  # ignored by iTerm2; handy when reading the JSON
    return p


# ---------------------------------------------------------------------------
# THE SPEC  --  edit palettes here, re-run, iTerm2 reloads live
# ---------------------------------------------------------------------------

# Canonical VGA/CGA 16-color palette (shared by Linux console + MS-DOS)
VGA = [
    "000000", "AA0000", "00AA00", "AA5500",
    "0000AA", "AA00AA", "00AAAA", "AAAAAA",
    "555555", "FF5555", "55FF55", "FFFF55",
    "5555FF", "FF55FF", "55FFFF", "FFFFFF",
]

PROFILES = [

    # 1. Paper printing terminal (DECwriter LA36 / Teletype ASR-33) -----------
    machine(
        "Paper Teletype", "Courier", 14,
        bg="F2EAD3", fg="3A2E1C", bold="1E160C",
        cursor="6B5A3C", cursor_text="F2EAD3",
        selection="D9C9A0", selected_text="201810", link="5A3A1F",
        cursor_type=UNDERLINE, blink=False, aa=True, bright_bold=False,
        ansi=[
            "2A2016", "8A2E1F", "4F5A2A", "8A6A1F",
            "3A4A66", "6E3A5A", "3F6660", "453720",
            "5A4C38", "B04A33", "6E7A3A", "B08A2A",
            "52618A", "8E5A7E", "57847C", "241B10",
        ],
        blurb="Sepia ink faded on aged fanfold paper. No glow, underline caret.",
    ),

    # 2. CRT green phosphor (P1) ----------------------------------------------
    machine(
        "CRT Green Phosphor", "Glass TTY VT220", 18,
        bg="001200", fg="33FF33", bold="66FF66",
        cursor="33FF33", cursor_text="001200",
        selection="0A5A0A", selected_text="CCFFCC", link="66FF99",
        cursor_type=BOX, blink=True, aa=True, bright_bold=True,
        transparency=0.06, blur=True, blur_radius=1.5, vspacing=1.05,
        ansi=[
            "003300", "00A000", "00CC00", "33DD00",
            "007700", "00B400", "00D060", "33FF33",
            "005500", "33DD33", "66FF66", "99FF33",
            "00CC66", "66FF99", "99FFCC", "CCFFCC",
        ],
        blurb="Monochrome P1 phosphor; whole palette is green intensities. Glow via blur+bright bold.",
    ),

    # 3. CRT amber phosphor (P3) ----------------------------------------------
    machine(
        "CRT Amber Phosphor", "Glass TTY VT220", 18,
        bg="180E00", fg="FFB000", bold="FFCC33",
        cursor="FFB000", cursor_text="180E00",
        selection="5A3C00", selected_text="FFE8C0", link="FFCC80",
        cursor_type=BOX, blink=True, aa=True, bright_bold=True,
        transparency=0.06, blur=True, blur_radius=1.5, vspacing=1.05,
        ansi=[
            "3A2600", "B36B00", "C88400", "E0A000",
            "8A5500", "C07000", "D89000", "FFB000",
            "5A3C00", "FFC233", "FFCC44", "FFD966",
            "E09000", "FFCC80", "FFE0A0", "FFE8C0",
        ],
        blurb="Monochrome P3 amber phosphor. The 'warm' CRT — DECwriter/Wyse vibe.",
    ),

    # 4. Early Linux console (VGA text mode, tty1) ----------------------------
    machine(
        "Linux Console", "Terminus (TTF)", 15,
        bg="000000", fg="AAAAAA", bold="FFFFFF",
        cursor="AAAAAA", cursor_text="000000",
        selection="333333", selected_text="FFFFFF", link="5555FF",
        cursor_type=UNDERLINE, blink=True, aa=False, bright_bold=True,
        ansi=VGA,
        blurb="Boot-to-tty1: VGA 16-color palette, Terminus (the actual Linux console font).",
    ),

    # 5. Early Sun (SunOS 4 / OpenWindows cmdtool) ----------------------------
    machine(
        "SunOS cmdtool", "Courier", 13,
        bg="DAD6C8", fg="14120C", bold="000000",
        cursor="14120C", cursor_text="DAD6C8",
        selection="B9C4D8", selected_text="000000", link="2A3A8A",
        cursor_type=BOX, blink=False, aa=True, bright_bold=False,
        tab="7B68A0",
        ansi=[
            "000000", "A02020", "207020", "8A6A00",
            "2A3A9A", "802A80", "1F7A7A", "555555",
            "808080", "C03030", "2F9A2F", "9A8000",
            "3A4AC0", "A03AA0", "2A9A9A", "14120C",
        ],
        blurb="Black-on-beige cmdtool under OpenWindows. Light workstation; purple tab accent.",
    ),

    # 6. Early IRIX (SGI Indigo / O2, wsh / winterm) --------------------------
    machine(
        "IRIX wsh", "Menlo", 13,
        bg="0C2530", fg="B8CCD0", bold="E4F0F2",
        cursor="5FD7D7", cursor_text="0C2530",
        selection="1E4A56", selected_text="E4F0F2", link="7FB0E0",
        cursor_type=BOX, blink=False, aa=True, bright_bold=True,
        tab="5B8AC4",
        ansi=[
            "0A1E26", "E05A5A", "5FD770", "E0C060",
            "5B8AC4", "C07AD0", "5FD7D7", "B8CCD0",
            "37545E", "FF8080", "8AF0A0", "F0E090",
            "86AEE0", "E0A0F0", "90F0F0", "E4F0F2",
        ],
        blurb="Deep-teal SGI console with the signature SGI blue (#5B8AC4). Crisp, cool, workstation.",
    ),

    # 7. Commodore 64 ---------------------------------------------------------
    machine(
        "Commodore 64", "C64 Pro Mono", 13,
        bg="40318D", fg="7869C4", bold="A59BE0",
        cursor="7869C4", cursor_text="40318D",
        selection="6C5EB5", selected_text="FFFFFF", link="9FE0E6",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        ansi=[
            "000000", "9F4E44", "5CAB5E", "C9D487",
            "50459B", "8B3F96", "6ABFC6", "ADADAD",
            "626262", "CB7E75", "ACEA88", "EDF171",
            "887ECB", "B65AC6", "9FE0E6", "FFFFFF",
        ],
        blurb="Light-blue-on-blue PETSCII. Pepto palette mapped onto ANSI. READY.",
    ),

    # 8. MS-DOS blue editor (edit.com / QBasic) -------------------------------
    machine(
        "MS-DOS Editor", "IBM 3270", 15,
        bg="0000AA", fg="C6C6C6", bold="FFFFFF",
        cursor="FFFFFF", cursor_text="0000AA",
        selection="00AAAA", selected_text="000000", link="FFFF55",
        cursor_type=UNDERLINE, blink=True, aa=False, bright_bold=True,
        ansi=VGA,
        blurb="The blue-screen DOS editor look; white on DOS blue, cyan highlight bar.",
    ),

    # 9. Amiga Workbench 1.3 --------------------------------------------------
    machine(
        "Amiga Workbench", "Departure Mono", 14,
        bg="0055AA", fg="FFFFFF", bold="FFFFFF",
        cursor="FF8800", cursor_text="0055AA",
        selection="FF8800", selected_text="000000", link="66BBFF",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        ansi=[
            "000000", "DD4400", "55AA55", "FF8800",
            "0055AA", "AA55AA", "55AAAA", "FFFFFF",
            "555555", "FF8800", "88DD88", "FFBB55",
            "66BBFF", "DD88DD", "88DDDD", "FFFFFF",
        ],
        blurb="Workbench 1.3 four-color world: blue, white, black, orange. 1.CLI> ",
    ),

    # 10. NeXTSTEP ------------------------------------------------------------
    machine(
        "NeXTSTEP", "Menlo", 13,
        bg="E8E8E8", fg="141414", bold="000000",
        cursor="000000", cursor_text="E8E8E8",
        selection="B4C8D8", selected_text="000000", link="204A80",
        cursor_type=BOX, blink=False, aa=True, bright_bold=False,
        ansi=[
            "000000", "9A2E2E", "2E7A2E", "7A6A1E",
            "2E4A8A", "7A2E7A", "1E6E6E", "4A4A4A",
            "7A7A7A", "C04040", "40A040", "A08A20",
            "4060C0", "A040A0", "30A0A0", "141414",
        ],
        blurb="Refined neutral-grey greyscale; the 1989 Terminal.app ancestor. Cool vs Sun's warm.",
    ),

    # 10b. OPENSTEP (1996) — NeXTSTEP's near-twin, cooler & lighter -----------
    machine(
        "OpenStep", "Menlo", 13,
        bg="ECEDEF", fg="1A1A20", bold="000008",
        cursor="000010", cursor_text="ECEDEF",
        selection="C0D0E0", selected_text="000010", link="2A4A9A",
        cursor_type=BOX, blink=False, aa=True, bright_bold=False,
        ansi=[
            "000008", "9A2E3A", "2E7A4A", "7A6A20",
            "2E4A9A", "7A2E7A", "1E6E7A", "4A4A52",
            "7A7A82", "C04048", "40A050", "A08A24",
            "4060D0", "A040A8", "30A0B0", "1A1A20",
        ],
        blurb="OPENSTEP 4.2: NeXTSTEP refined — cooler, lighter grey, bluer accent. A near-twin on purpose.",
    ),

    # ---- BONUS MACHINES ----------------------------------------------------

    # 11. Apple II (Applesoft BASIC, crisp green — deliberately un-glowy) ------
    machine(
        "Apple II", "Print Char 21", 16,
        bg="000800", fg="33E033", bold="7CFF7C",
        cursor="33E033", cursor_text="000800",
        selection="0A5A0A", selected_text="CCFFCC", link="66FF88",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        ansi=[
            "002000", "009000", "00BB00", "33C000",
            "007000", "00A030", "00C050", "33E033",
            "005000", "33CC33", "66FF66", "99FF44",
            "00CC55", "66FF88", "99FFBB", "CCFFCC",
        ],
        blurb="Applesoft green in the real Print Char 21 font. Crisp, no glow — the anti-VT220.",
    ),

    # 12. ZX Spectrum (white paper, saturated ULA primaries) ------------------
    machine(
        "ZX Spectrum", "Departure Mono", 14,
        bg="FFFFFF", fg="000000", bold="000000",
        cursor="000000", cursor_text="FFFFFF",
        selection="D7D700", selected_text="000000", link="0000D7",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        ansi=[
            "000000", "D70000", "00D700", "D7D700",
            "0000D7", "D700D7", "00D7D7", "D7D7D7",
            "555555", "FF0000", "00FF00", "FFFF00",
            "0000FF", "FF00FF", "00FFFF", "FFFFFF",
        ],
        blurb="Black ink on white paper; the ULA 8-color x2-bright palette is the whole identity.",
    ),

    # 13. Atari 8-bit (400/800/XL — cyan-blue screen, distinct from C64) -------
    machine(
        "Atari 8-bit", "Departure Mono", 14,
        bg="4351C7", fg="C7CFF7", bold="FFFFFF",
        cursor="FFFFFF", cursor_text="4351C7",
        selection="8090F0", selected_text="000000", link="90D0E8",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        ansi=[
            "000000", "C84C4C", "4CB84C", "D0A040",
            "4351C7", "A060C0", "4CB0C8", "C7CFF7",
            "5A64A0", "E08080", "90E090", "F0C060",
            "8090F0", "C090E0", "90D0E8", "FFFFFF",
        ],
        blurb="Atari's true-blue READY screen with a gold accent — cyan-blue, not C64 indigo.",
    ),

    # 14. BBC Micro (Mode 7 teletext, Bedstead) -------------------------------
    machine(
        "BBC Micro Mode 7", "Bedstead", 15,
        bg="000000", fg="FFFFFF", bold="FFFFFF",
        cursor="FFFFFF", cursor_text="000000",
        selection="0000FF", selected_text="FFFFFF", link="00FFFF",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        ansi=[
            "000000", "FF0000", "00FF00", "FFFF00",
            "0000FF", "FF00FF", "00FFFF", "FFFFFF",
            "555555", "FF0000", "00FF00", "FFFF00",
            "0000FF", "FF00FF", "00FFFF", "FFFFFF",
        ],
        blurb="SAA5050 teletext: pure RGB primaries in the real Bedstead font. Acorn DFS.",
    ),

    # 15. Plan 9 from Bell Labs (acme / rio — pale yellow) --------------------
    machine(
        "Plan 9 acme", "Menlo", 13,
        bg="FFFFEA", fg="000000", bold="000000",
        cursor="000000", cursor_text="FFFFEA",
        selection="EEEE9E", selected_text="000000", link="0000CC",
        cursor_type=BOX, blink=False, aa=True, bright_bold=False,
        tab="8888CC",
        ansi=[
            "000000", "99353A", "3B7A3B", "8A6A1E",
            "2E4A8A", "7A2E7A", "1E6E6E", "4A4A4A",
            "6E6E6E", "C04040", "40A040", "A08A20",
            "4060C0", "A040A0", "30A0A0", "000000",
        ],
        blurb="The unmistakable acme pale-yellow paper (#FFFFEA). Bell Labs, Rob Pike.",
    ),

    # 16. Convair blueprint (cyanotype: white lines on Prussian blue) ---------
    machine(
        "Convair Blueprint", "Convair Mono", 13, iterm_font="ConvairMono-Regular",
        bg="13224A", fg="E8EEF7", bold="FFFFFF",
        cursor="F2F6FB", cursor_text="13224A",
        selection="2C3E73", selected_text="F2F6FB", link="8FB4E8",
        cursor_type=UNDERLINE, blink=False, aa=True, bright_bold=True,
        tab="4A6FB5",
        ansi=[
            "0B1533", "CD7081", "5E9C8A", "C9A96B",
            "6383BF", "9082CB", "5FA8C7", "C6D4E6",
            "6B84B7", "E07A8C", "86C4AE", "E6C88A",
            "7CA0DC", "AFA0E8", "92CFE4", "F2F6FB",
        ],
        blurb=(
            "Cyanotype. The lines are the PAPER showing through -- a blueprint is "
            "a negative, which is why the ground is ink and the drawing is white. "
            "Red is the drafter's redline markup."
        ),
    ),

    # 17. Convair whiteprint (diazo: violet lines on buff paper) --------------
    machine(
        # WEIGHT: Blueprint and Whiteprint are the same font at the same size,
        # but Blueprint puts light ink on a dark ground and Whiteprint does the
        # reverse -- and dark-on-light always reads thinner (irradiation: the
        # bright field bleeds into the stroke). Convair Mono has no Medium, so
        # the only real step is Bold, which is where the base face sits here.
        # It is also the truer artifact: a diazo line is dye soaked into paper,
        # heavier and softer than a cyanotype's crisp resist edge.
        "Convair Whiteprint", "Convair Mono", 13, iterm_font="ConvairMono-Bold",
        font_style="Bold", use_bold_font=False,
        bg="EFE7D6", fg="2A2148", bold="120D26",
        cursor="5A4A8C", cursor_text="EFE7D6",
        selection="D8CCB4", selected_text="2A2244", link="6A3F86",
        cursor_type=UNDERLINE, blink=False, aa=True, bright_bold=False,
        tab="6A3F86",
        ansi=[
            "2E2748", "9B3A44", "4A6B4A", "7E6126",
            "3E4A8C", "6A3F86", "3A6A78", "5C5470",
            "6B647F", "B85560", "507051", "7F6331",
            "5A66A8", "8A5AA6", "4E8494", "2A2440",
        ],
        blurb=(
            "Diazo whiteprint -- the ammonia process that replaced the blueprint "
            "in the 1940s and ran until CAD. Positive image: violet lines on buff, "
            "and the violet is real, from the diazonium dye."
        ),
    ),
]


# ---------------------------------------------------------------------------
# Boot experience  --  tools/retro-boot as the iTerm2 profile Command
# ---------------------------------------------------------------------------
# HISTORY: banners used to be typed into the shell via iTerm2 "Initial Text".
# That mechanism is keystroke injection — the shell draws a prompt, the command
# echoes, `clear` wipes, the banner prints, a second prompt draws: four visible
# repaints (the "spotty startup"). Now each profile runs tools/retro-boot as
# its session Command instead: the presentation (typed chatter + ASCII art +
# typed chatter + ENTER gate) happens BEFORE any shell exists, then it
# exec's your login shell with $RETRO_MACHINE set so retro-prompts.zsh wears
# the period prompt. Chatter + art are per-machine data in banners/<key>.*
# (the old BANNERS dicts here migrated to banners/<key>.boot).
# The Command is attached in attach_boot_command() below SHELL_KEY, which maps
# profile names to banner keys.

# ---------------------------------------------------------------------------
# Scanline bezel  --  a subtle CRT overlay behind the text (real iTerm2)
# ---------------------------------------------------------------------------
# crt-bezel.png is a mostly-transparent scanline + vignette overlay. iTerm2
# draws it behind the glyphs; "Blend" scales how visible it is. Applied only to
# the "tube" machines — the ones that lived on a phosphor CRT.

def install_root():
    """The folder whose paths go INTO generated config. RETRO_HOME wins when it
    names a real install: Homebrew sets it to its stable opt/ path, because this
    file's own location is a version folder that an upgrade deletes."""
    env = os.environ.get("RETRO_HOME", "")
    if env and os.path.isfile(os.path.join(env, "retro-prompts.zsh")):
        return env
    return os.path.dirname(os.path.abspath(__file__))


BEZEL = os.path.join(install_root(), "crt-bezel.png")
TUBES = {
    "CRT Green Phosphor", "CRT Amber Phosphor",
    "Apple II", "Commodore 64", "BBC Micro Mode 7",
}

for _p in PROFILES:
    if _p["Name"] in TUBES:
        _p["Background Image Location"] = BEZEL
        _p["Background Image Mode"] = 0        # 0 = stretch to fill
        _p["Blend"] = 0.45                     # overlay strength (0..1)


# ===========================================================================
# FICTIONAL COMPUTERS  (ns="Sci-Fi", tag "sci-fi")
# ===========================================================================

FICTION = [
    machine("The Matrix", "Glass TTY VT220", 18, ns="Sci-Fi",
        bg="000000", fg="00FF41", bold="6BFFB0", cursor="00FF41", cursor_text="000000",
        selection="0A5A0A", selected_text="DFFFE8", link="6BFFB0",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.5, vspacing=1.05,
        ansi=["001200","008F11","00B72E","00D93B","006B0E","00A030","00C060","00FF41",
              "005A0E","22C24E","6BFF8B","9BFF6B","00CC55","6BFFB0","A8FFC0","DFFFE8"],
        blurb="Digital-rain green #00FF41. Wake up, Neo."),

    machine("TRON", "Glass TTY VT220", 18, ns="Sci-Fi",
        bg="010A12", fg="7EE8FF", bold="C8F6FF", cursor="FF9A3C", cursor_text="010A12",
        selection="14506A", selected_text="FFFFFF", link="FFD08C",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.5,
        ansi=["001018","FF6A3C","4CE0C0","FFB84C","2A9AD0","8CC8FF","7EE8FF","BCE8FF",
              "14506A","FF9A3C","8CFFE8","FFD08C","5AB8FF","B0D8FF","C8F6FF","FFFFFF"],
        blurb="ENCOM grid cyan with an orange villain accent. I fight for the Users."),

    machine("Neuromancer", "Menlo", 13, ns="Sci-Fi",
        bg="05060A", fg="00F0C0", bold="7CFFE0", cursor="FF2E97", cursor_text="05060A",
        selection="303048", selected_text="E8F4FF", link="C86CFF",
        cursor_type=VBAR, blink=True, bright_bold=True,
        transparency=0.06, blur=True, blur_radius=1.0,
        ansi=["0A0A12","FF2E97","00F0C0","F0E14C","3A5CFF","C86CFF","00D0FF","A8C0D0",
              "303048","FF6CB0","6CFFD8","FFF07C","6C90FF","E0A0FF","8CF0FF","E8F4FF"],
        blurb="Ono-Sendai cyberspace: neon cyan + magenta over the colorless void."),

    machine("HAL 9000", "Glass TTY VT220", 18, ns="Sci-Fi",
        bg="0A0000", fg="FF2A2A", bold="FF6B6B", cursor="FF2A2A", cursor_text="0A0000",
        selection="500000", selected_text="FFD0D0", link="FF7090",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.8,
        ansi=["200000","C00000","E02020","FF3030","900000","C81818","E04040","FF2A2A",
              "500000","FF5050","FF7070","FF9060","E03030","FF7090","FFA0A0","FFD0D0"],
        blurb="Red monochrome. I am putting myself to the fullest possible use."),

    machine("Fallout Pip-Boy", "Glass TTY VT220", 18, ns="Sci-Fi",
        bg="001200", fg="18FF6D", bold="6BFFA0", cursor="18FF6D", cursor_text="001200",
        selection="0A6030", selected_text="DFFFE8", link="6BFFC0",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=2.0, vspacing=1.08,
        ansi=["002400","12B04A","18D858","3AF06A","0C8038","14C050","1AE070","18FF6D",
              "0A6030","3AE070","6BFFA0","9BFF7A","18D080","6BFFC0","A8FFD0","DFFFE8"],
        blurb="RobCo Industries Termlink. Heavy phosphor + scanlines."),


    machine("Cyberpunk 2077", "Departure Mono", 14, ns="Sci-Fi",
        bg="0A0A0F", fg="FCEE0A", bold="FFF66B", cursor="00F0FF", cursor_text="0A0A0F",
        selection="3A3A2A", selected_text="FFFFF0", link="00F0FF",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        ansi=["12121A","FF003C","00F0A0","FCEE0A","00B0FF","FF2E97","00F0FF","C0C0A0",
              "3A3A2A","FF4060","6CFFC0","FFF66B","6CC0FF","FF6CB0","8CF0FF","FFFFF0"],
        blurb="Night City yellow + cyan. Wake up, Samurai."),

    machine("Blade Runner", "Glass TTY VT220", 18, ns="Sci-Fi",
        bg="0E0A06", fg="FFB86B", bold="FFD9A0", cursor="6BD0D0", cursor_text="0E0A06",
        selection="503820", selected_text="FFE8D0", link="A8E8E8",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.8,
        ansi=["201408","E0603C","6BB0A0","FFA04C","4C8AA0","C88CA0","6BD0D0","E0C0A0",
              "503820","FF8A5C","9BD0C0","FFC87C","7CB0C8","E0A8C0","A8E8E8","FFE8D0"],
        blurb="Esper amber + teal, smoky. More human than human."),

    machine("WOPR", "IBM 3270", 16, ns="Sci-Fi",
        bg="000A18", fg="4CC8FF", bold="A6E4FF", cursor="FF8A2C", cursor_text="000A18",
        selection="0A3A5A", selected_text="FFFFFF", link="FF8A2C",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        transparency=0.04, blur=True, blur_radius=1.5,
        ansi=["001424","1E6AA0","3AA0C0","4CC8FF","185A90","6A8AC0","4CC8FF","A6E4FF",
              "0A3A5A","5AB0E0","8CD8FF","FFB84C","6AB0FF","B0C8FF","C8ECFF","FFFFFF"],
        blurb="NORAD radar blue. Shall we play a game?"),


    machine("LCARS", "Menlo", 13, ns="Sci-Fi",
        bg="000000", fg="FF9900", bold="FFCC66", cursor="FF9900", cursor_text="000000",
        selection="55442A", selected_text="FFCC99", link="9999FF",
        cursor_type=BOX, blink=False, bright_bold=True,
        ansi=["000000","CC6666","66CC99","FFCC00","6688CC","CC99CC","99CCCC","FF9900",
              "55442A","FF8866","99DDAA","FFCC66","99AAFF","DDAAEE","AADDDD","FFCC99"],
        blurb="Star Trek LCARS: the orange / gold / mauve / blue panel palette on black."),

    # Foundation, a PAIR -- the show's central opposition, the way Blueprint and
    # Whiteprint are one drawing seen from both sides. Empire is centralised,
    # opulent and doomed; the Prime Radiant is marginal, mathematical and
    # ascendant. Same face, same era, inverted values. Both set in Radiant Prime
    # Mono, which is the title-sequence lettering made fixed-width -- and which
    # is unicase, so these two machines are capitals-only by construction.
    machine("Empire", "Radiant Prime Mono", 12, ns="Sci-Fi",
        iterm_font="RadiantPrimeMono-Regular",
        bg="D9CAB4", fg="1B2C4E", bold="0F1A2E",
        cursor="1E3A6E", cursor_text="D9CAB4",
        selection="C0AE94", selected_text="0F1A2E", link="254475",
        cursor_type=BOX, blink=False, bright_bold=False,
        tab="1E3A6E",
        # Sampled off production stills, not invented. Every Foundation frame
        # measured sits in ONE warm hue family -- throne room 27-33 deg, palace
        # exterior 20-30, the Radiant itself 27-28 -- and the only saturated
        # cold note anywhere is what Cleon is WEARING (#00183B, hue 216, sat
        # 100%). So blue is the figure and amber is the ground: imperial livery
        # against the stone it rules from, rather than gold text in a dark room.
        #
        # The bright half runs DARKER than the normal half, which is correct on
        # a pale ground: bright means more emphatic, and emphasis on paper is
        # more ink, not more light. Each was walked down in HLS lightness with
        # hue and saturation held, so crimson stays crimson instead of going to
        # mud. Accent hues are the Mural of Souls pigments Orlio names aloud in
        # S1E01 -- plum, periwinkle, saffron, crimson.
        ansi=["3A3226","8E3B32","4B5944","6E4F18","1E3A6E","6B4A6B","365B5B","5E5344",
              "6E6354","6E332B","3D4737","573F16","254475","543D54","2F4949","0F1A2E"],
        blurb=(
            "Cleon's livery on Trantor's stone. Every Foundation frame measures "
            "one warm hue; the dynasty's blue is the only saturated cold thing in "
            "it, so the theme puts blue ink on lit sandstone rather than gold in a "
            "dark room. Bright slots run darker than normal ones, as emphasis on a "
            "pale ground must."),
    ),

    machine("Prime Radiant", "Radiant Prime Mono", 12, ns="Sci-Fi",
        iterm_font="RadiantPrimeMono-Regular",
        bg="0C0805", fg="D0A070", bold="F0DCC4",
        cursor="E8B84B", cursor_text="0C0805",
        selection="3A2A18", selected_text="F0DCC4", link="8EB2E8",
        cursor_type=VBAR, blink=True, bright_bold=True,
        transparency=0.06, blur=True, blur_radius=1.2,
        tab="E8B84B",
        # Sampled off the still of Seldon holding it: 77% of that frame sits
        # below 10% luminance and the device is a warm amber ember, hue 27-28.
        # An earlier cut of this made it violet-blue, which was invention -- the
        # word "periwinkle" came from the mural dialogue and quietly became a
        # palette. The pair is separated by LUMINANCE and SATURATION, not hue:
        # Empire is a lit surface, this is a light source.
        ansi=["1A1108","D46A4A","8FB86A","E8B84B","6E92C8","B07EA8","6EBCB0","C4A98C",
              "6B5238","F08A62","AEDC86","F5D07A","8EB2E8","D09ECC","92DCD0","F0DCC4"],
        blurb=(
            "Seldon's device, sampled off the frame: an amber ember in a room that "
            "is 77% black. Empire is a lit surface and this is a light source -- the "
            "pair inverts polarity, not hue. No CRT shader: holography, not a tube."),
    ),
    # The Expanse. Both are Martian hulls, so both wear Martian Mono -- a
    # geometric OFL mono that install-fonts.sh can actually fetch. Each width
    # is its own family ("Martian Mono Nr Rg"), so iTerm2 gets the PostScript
    # name and Ghostty gets the family, same split Convair and Radiant use.
    #
    # Roci: her tactical board -- deep navy ground, electric-blue wireframes,
    # pale cyan labels, and MISFIRE red. Sampled off the PDC display.
    machine("Rocinante", "Martian Mono Nr Rg", 13, ns="Sci-Fi",
        iterm_font="MartianMono-NrRg",
        bg="00091E", fg="A8D4E4", bold="DCF2FF", cursor="3874E8", cursor_text="00091E",
        selection="123A6E", selected_text="DCF2FF", link="6FB4E8",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.5,
        ansi=["001028","E8405C","4FC8A8","D8B45C","3874E8","A8508C","6FB4E8","A8D4E4",
              "123A6E","FF6078","78E8C8","F0D080","5C9CFF","C878B0","9CD8F0","DCF2FF"],
        blurb="The Expanse's Roci: tactical navy, electric-blue wireframe, MISFIRE red."),

    # MCRN: hot red and burnt orange on black. The gold-frame door panel is the
    # exception on that sheet, not the rule -- the instrument boards are red
    # wireframes, oxblood structure and bronze mid-tones, so the amber is
    # demoted to the yellow slot where it belongs. Green survives in slot 2
    # because the UNLOCKED panel is real, which puts shell success/error onto
    # the ship's own status colours.
    machine("MCRN", "Martian Mono Nr Rg", 13, ns="Sci-Fi",
        iterm_font="MartianMono-NrRg",
        bg="050202", fg="E87438", bold="FF9A5C", cursor="F02040", cursor_text="050202",
        selection="4A1810", selected_text="FFE0C8", link="F0A050",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.5,
        ansi=["2A0C08","F02040","78D848","E8A24A","9A6650","D0505C","C88A5C","E8B894",
              "5A2418","FF5C6E","98F068","FFC070","C08870","F07A80","E8B080","FFE0C8"],
        blurb="Martian Congressional Republic Navy: hot red and burnt orange on black."),

    machine("MU-TH-UR 6000", "Glass TTY VT220", 18, ns="Sci-Fi",
        bg="001208", fg="43E6B0", bold="8CFFD0", cursor="43E6B0", cursor_text="001208",
        selection="0A5A3C", selected_text="DFFFF0", link="8CFFE0",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.6, vspacing=1.05,
        ansi=["002012","2CB07A","22C88A","43E6B0","1A8A66","2CB490","30D0A0","43E6B0",
              "0A5A3C","4CE0A8","8CFFD0","AEFFDE","30C0A0","8CFFE0","B8FFE8","DFFFF0"],
        blurb="MOTHER, stylized teal-green. See 'MU-TH-UR 6000 CRT' for the screen-accurate green."),

    machine("MU-TH-UR 6000 CRT", "Glass TTY VT220", 18, ns="Sci-Fi",
        bg="000A00", fg="33FF2E", bold="7CFF6B", cursor="33FF2E", cursor_text="000A00",
        selection="0A5A0A", selected_text="DFFFD0", link="7CFF8B",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.7, vspacing=1.06,
        ansi=["001A00","0FA00F","1FC81F","4AE02A","0A7A0A","14B014","1FD040","33FF2E",
              "0A5A0A","4AE04A","7CFF6B","A6FF4A","2ADD5A","7CFF8B","B0FFA0","DFFFD0"],
        blurb="Screen-accurate MU/TH/UR: bright P1 phosphor green on black, heavy scanlines."),

    # The ship, not her computer. Her boot plate is cornflower linework on a
    # flat red field -- which is 2.6:1, below every readability threshold there
    # is, so the accurate red lives in banners/nostromo.txt (a plate you look
    # at) and the ground here is the oxblood you can actually read text on.
    # Same split MU-TH-UR already ships as stylized-vs-CRT.
    machine("Nostromo", "Glass TTY VT220", 18, ns="Sci-Fi",
        bg="1A0504", fg="7DA2F8", bold="B0C8FF", cursor="7DA2F8", cursor_text="1A0504",
        selection="3A1410", selected_text="DCE6FF", link="8CB0FF",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.8,
        ansi=["2A0A06","C0402C","6E96C8","C8A05C","5E88EE","8A7AC0","7AAECC","C0CCE8",
              "3A1410","E0604C","92B4FF","E8C078","8CB0FF","AC9CE0","A8CCE8","DCE6FF"],
        blurb="The ship herself: cornflower registration-plate blue on oxblood."),

    # Not the registration plate -- the ship's STATUS panels (ENVIRON CTR /
    # PURGE / 24556 DR 5): warm pink-white on brick red, both sampled straight
    # off frame. The plate's cornflower-on-red is a graphic you look at and
    # measures 2.60:1; this is text the crew actually reads and measures
    # 8.13:1, so the accurate choice is also the legible one and nothing here
    # needs a min_contrast net. Monochrome warm ramp, same discipline as
    # MU-TH-UR CRT's all-green: authenticity over syntax colour.
    machine("Nostromo CRT", "Glass TTY VT220", 18, ns="Sci-Fi",
        bg="781A1B", fg="FFD7D7", bold="FFF4F2", cursor="FFD7D7", cursor_text="781A1B",
        selection="501012", selected_text="FFF4F2", link="FFDCC8",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.7, vspacing=1.06,
        ansi=["501012","E8705C","D8A49C","F0C4B0","C0908C","DCA0A8","F0CAC6","FFD7D7",
              "6E2020","FF8A78","F0C8C0","FFDCC8","DCB0AC","F5BCC4","FFE4E0","FFF4F2"],
        blurb="Screen-accurate status panel: warm pink-white on brick red."),

]


FTUBES = {"The Matrix", "TRON", "HAL 9000", "Fallout Pip-Boy", "Blade Runner", "WOPR",
          "MU-TH-UR 6000", "MU-TH-UR 6000 CRT", "Nostromo", "Nostromo CRT",
          "Rocinante", "MCRN"}


# ===========================================================================
# AESTHETIC MOVEMENTS  (ns="Aesthetic", tag "aesthetic")
# ===========================================================================

AESTHETIC = [
    machine("Outrun", "Departure Mono", 14, ns="Aesthetic",
        bg="1A0A2E", fg="FF3C8C", bold="FF8CC0", cursor="2DE2E6", cursor_text="1A0A2E",
        selection="4A2A6A", selected_text="FFE0FF", link="43D9FF",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        transparency=0.06, blur=True, blur_radius=1.5,
        ansi=["2A1040","FF2D6B","2DE2E6","FFB03A","7A4CFF","FF3C8C","43D9FF","E0B0FF",
              "4A2A6A","FF6BA0","6BF0F0","FFD06B","A07CFF","FF8CC0","8CF0FF","FFE0FF"],
        blurb="Miami-sunset synthwave: hot pink + cyan on deep purple."),

    machine("Steampunk", "Courier", 14, ns="Aesthetic",
        bg="1E140A", fg="E8B85C", bold="FFD98A", cursor="C87A3C", cursor_text="1E140A",
        selection="4A3820", selected_text="F0E0C0", link="7ABFA8",
        cursor_type=BOX, blink=False, bright_bold=False,
        ansi=["1A1008","B0562C","7A8A4C","E8B85C","6A7A8A","A06A8A","4C8A78","C8A878",
              "4A3820","D07A44","A8B86C","FFD98A","8A9AAA","C89AB0","7ABFA8","F0E0C0"],
        blurb="Brass, copper, and verdigris on aged mahogany. Aetheric difference engine."),

    machine("Solarpunk", "Menlo", 13, ns="Aesthetic",
        bg="F2EFDF", fg="24614A", bold="15402F", cursor="D9A441", cursor_text="F2EFDF",
        selection="CFE3C8", selected_text="15402F", link="2A7A8A",
        cursor_type=BOX, blink=False, bright_bold=False,
        # Apps such as Claude Code sometimes emit literal white truecolor,
        # bypassing ANSI 7/15. Both backends need a contrast floor so those
        # colors are corrected against this unusually light background.
        min_contrast=0.45, ghostty_min_contrast=3.0,
        ansi=["1E2A20","B0503A","3C8A50","C08A2A","2A7A8A","8A5A8A","2E9A88","5A6A58",
              "7A8A78","C86A50","4CA860","D9A441","3A9AAE","A87AA8","4CBAA0","24614A"],
        blurb="Warm cream, leaf-green and gold. The future is a garden."),

    machine("Dieselpunk", "IBM 3270", 15, ns="Aesthetic",
        bg="14201E", fg="D8CBA8", bold="F0E8D0", cursor="C05A2C", cursor_text="14201E",
        selection="3A4A46", selected_text="F0E8D0", link="6ABAB0",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        ansi=["101A18","C05A2C","6A8A5C","D9A85C","3A6A7A","9A6A6A","3A8A8A","C8BC98",
              "3A4A46","E07A44","8AAA6C","F0C878","5A9AAA","B08A8A","6ABAB0","F0E8D0"],
        blurb="Machine-age teal, rust and cream. Turbine online, for the Machine Age."),

    machine("Vaporwave", "Departure Mono", 14, ns="Aesthetic",
        bg="1B1030", fg="9FE7F5", bold="C0F0FA", cursor="FF9CE0", cursor_text="1B1030",
        selection="4A3A6A", selected_text="FFFFFF", link="C9A7FF",
        cursor_type=BOX, blink=True, aa=False, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.2,
        ansi=["2A1B45","FF7AB0","8CE0C8","F5D98C","8CA0F0","C9A7FF","9FE7F5","E8D8F0",
              "4A3A6A","FFA0D0","B0F0E0","FFE8B0","A8B8FF","E0C0FF","C0F0FA","FFFFFF"],
        blurb="Pastel pink / cyan / lilac on deep purple. Macintosh Plus // Floral Shoppe."),

    machine("Atompunk", "Courier", 14, ns="Aesthetic",
        bg="EAE3CE", fg="1E5A5A", bold="0E3A3A", cursor="E0654C", cursor_text="EAE3CE",
        selection="CFE0D8", selected_text="0E3A3A", link="D0503A",
        cursor_type=BOX, blink=False, bright_bold=False,
        ansi=["20302E","D0503A","4C8A6A","C08A2A","3A7A8A","A05A7A","2E9A9A","5A5A48",
              "7A7A68","E0654C","5CA87A","D9A441","4C9AAE","C07A9A","4CBABA","1E5A5A"],
        blurb="Mid-century cream, atomic-coral and turquoise. The World of Tomorrow, today."),
]



# ===========================================================================
# MEGACORPS  --  the Alien + Blade Runner shared universe (ns="Corpo", "corp")
# ===========================================================================

CORPO = [
    machine("Weyland-Yutani", "Glass TTY VT220", 18, ns="Corpo",
        bg="0C0A04", fg="F5B942", bold="FFD97A", cursor="F5B942", cursor_text="0C0A04",
        selection="4A3A18", selected_text="FFF0C8", link="9BD86C",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.8,
        ansi=["1A1206","C85A2C","6BA84C","F5B942","7A8A5C","B08A5C","8AB86C","E0C88C",
              "4A3A18","E07A44","9BD86C","FFD97A","A8B87C","D0A87C","B8E098","FFF0C8"],
        blurb="The Company: amber-gold CRT with green data accents. Building Better Worlds."),

    machine("Seegson APOLLO", "Menlo", 13, ns="Corpo",
        bg="0A1018", fg="A8C8DC", bold="DCEAF4", cursor="FF6A4C", cursor_text="0A1018",
        selection="2A3A48", selected_text="DCEAF4", link="7AAAD0",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.04, blur=True, blur_radius=1.2,
        ansi=["0A141C","E05A4C","6EB0A0","D0B060","5A8AB0","9A7AB0","7AB0C8","A8C8DC",
              "2A3A48","FF7A6C","90D0C0","E8D090","7AAAD0","C0A0D0","A0D0E4","DCEAF4"],
        blurb="Sevastopol's budget AI: cold blue-white with a red working light."),

    machine("Tyrell Corporation", "Glass TTY VT220", 18, ns="Corpo",
        bg="120A06", fg="E8C468", bold="FFE59A", cursor="C03A2C", cursor_text="120A06",
        selection="4A3418", selected_text="FFF4D0", link="C8C070",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.8,
        ansi=["201206","B03828","8A8A4C","E8C468","7A6A4C","A05A4C","B0A060","E0CC98",
              "4A3418","E05A44","C8C070","FFE59A","A08A5C","C88A6C","D8C888","FFF4D0"],
        blurb="Opulent candle-gold + deep red. More human than human."),

    machine("Wallace Corporation", "Menlo", 13, ns="Corpo",
        bg="08100F", fg="6FC8C0", bold="B8ECE6", cursor="E0A040", cursor_text="08100F",
        selection="24403C", selected_text="DCF0EC", link="8CD8CE",
        cursor_type=BOX, blink=False, bright_bold=True,
        ansi=["0A1614","C86A5C","5EB0A6","D0A850","4C8A94","9A7A9A","6FC8C0","A8C4C0",
              "24403C","E08A7C","8CD8CE","E8C878","6CAAB4","B89ABA","A0E0D8","DCF0EC"],
        blurb="2049 brutalist cold teal with a single warm accent. A new model of perfection."),

    machine("Voight-Kampff", "Glass TTY VT220", 18, ns="Corpo",
        bg="0E0704", fg="FF8A3C", bold="FFB870", cursor="FF8A3C", cursor_text="0E0704",
        selection="4A2A10", selected_text="FFE0C0", link="F0C888",
        cursor_type=BOX, blink=True, bright_bold=True,
        transparency=0.05, blur=True, blur_radius=1.8,
        ansi=["1E0E04","E0522C","B08A4C","FF9A48","8A6A4C","C0704C","D0A060","E8C090",
              "4A2A10","FF7A44","E0B070","FFB870","B08A5C","E0906C","F0C888","FFE0C0"],
        blurb="Clinical tungsten-orange empathy-test instrument."),
    machine("Severance Lumon", "Menlo", 13, ns="Corpo",
        bg="0A2440", fg="86D8E0", bold="C8F0F4", cursor="86D8E0", cursor_text="0A2440",
        selection="244A64", selected_text="E8F8FC", link="86B8F0",
        cursor_type=BOX, blink=False, bright_bold=True,
        ansi=["071A2E","E06A6A","6ED0B0","E0C878","5A9AD0","B08CD0","86D8E0","A8C8D0",
              "244A64","FF9090","9AF0D0","F0E0A0","86B8F0","D0B0F0","B0F0F8","E8F8FC"],
        blurb="Lumon MDR: teal on navy. Please enjoy each number equally."),

]


# ===========================================================================
# DESIGNERS  --  machines drawn from a designer's own objects (ns="Design")
# ===========================================================================
# Not period computers and not fiction: the colors of a designer's objects,
# sampled from photographs of the objects themselves (the Foundation pair
# taught that a palette from memory is wrong). Each slot keeps the measured
# HUE and SATURATION; only lightness is walked, until the slot reads on its
# ground (dark grounds walk up, light grounds walk down, as Empire does).
# Measurements, photos and patch coordinates: MACHINES.md, "Design pack".
#
# Braun (Dieter Rams, Dietrich Lubs) -- set in Fragment Mono, an OFL
# monospace cut from Nimbus Sans, i.e. Helvetica, i.e. the closest open
# relative of the Akzidenz-Grotesk Braun printed on everything. Fragment Mono
# has no bold, and a Braun object marks importance with colour, never weight,
# so bold is a colour change here (use_bold_font=False).
#
# Frank Lloyd Wright -- set in Convair Mono: a draftsman's lettering hand for
# an architect's drawings. Wright's own alphabets (P22 Eaglefeather,
# Terracotta) are commercial and their licences forbid the monospace
# derivation Convair got, but they are on Adobe Fonts: activate one and add
#     Taliesin = P22 Eaglefeather, 15
# to ~/.config/retro-terminals/fonts.local (see GUIDE.md). It stays
# proportional, so the terminal centres each letter in its cell.

DESIGN = [
    # The ET 66 calculator (Rams/Lubs, 1987). Measured on the V&A photograph
    # (neutral ground). Body is the ground; cream key legends are the ink; the
    # one yellow key, '=', is the cursor. C and CE are BROWN, not red: red and
    # green are only the off and on buttons. There is no blue or magenta on
    # the object, so those slots take the ET 23's teal display and the brown
    # operator keys -- the palette says what the calculator says.
    machine("Braun ET 66", "Fragment Mono", 14, ns="Design",
        iterm_font="FragmentMono-Regular", use_bold_font=False,
        bg="28292B", fg="DCD2BE", bold="ECEEE9",
        cursor="DCC43C", cursor_text="1E1E1E",
        selection="423930", selected_text="ECEEE9", link="769EA9",
        cursor_type=BOX, blink=False, bright_bold=True, tab="DCC43C",
        ansi=["1E1E1E","D04736","4C8452","DCC43C","58818C","867461","8A9188","DCD2BE",
              "6C776D","DE7E72","65A66C","E8D670","769EA9","A69584","B1B6B0","ECEEE9"],
        blurb="Braun ET 66 (Rams/Lubs, 1987): cream legends on the black body, one yellow '=' key."),

    # The white travel alarm (Lubs/Rams). Face and case from photographs of
    # the white reissue -- no museum photo of an original white AB 1 was
    # found. Black hands are the ink, the saffron second hand is the cursor
    # (warmer than the ET 66 '=', in four of five photos), the alarm-set
    # green and the navy alarm hand of the silver model fill green and blue.
    machine("Braun AB 1", "Fragment Mono", 14, ns="Design",
        iterm_font="FragmentMono-Regular", use_bold_font=False,
        bg="E2E0E0", fg="221F23", bold="000109",
        cursor="E4AC35", cursor_text="221F23",
        selection="D8CB8F", selected_text="221F23", link="0F2453",
        cursor_type=BOX, blink=False, bright_bold=False, tab="E4AC35",
        ansi=["221F23","C03D2D","2F6432","8C6513","0F2453","423930","4D717B","615E5B",
              "999994","922F22","28562B","684B0E","0A1838","2E2721","39545B","000109"],
        blurb="Braun travel alarm: black hands on the white face, a saffron second hand."),

    # Wright, dark: stained Prairie oak with the art glass lit against it.
    # Ground is the dark oak of the Robie dining room (3F2D1F) taken into
    # shadow; ink is the Robie mortar; the cursor is the brass came of the
    # Martin House Tree of Life window. Red and blue are the Coonley
    # Playhouse circles, walked up until they read on oak -- lit glass.
    machine("Taliesin", "Convair Mono", 14, ns="Design",
        iterm_font="ConvairMono-Regular",
        bg="2A1E14", fg="E6D2B4", bold="E1BD82",
        cursor="C1A45E", cursor_text="2A1E14",
        selection="4C4235", selected_text="E6D2B4", link="408DFF",
        cursor_type=BOX, blink=False, bright_bold=True, tab="91493E",
        ansi=["3F2D1F","DA2002","6D7D1A","C1A45E","0064F8","A55346","778B80","C1B9AA",
              "746E5B","FD553B","93A924","E1BD82","408DFF","BE7367","93A29A","E6D2B4"],
        blurb="Frank Lloyd Wright: Prairie oak, Cherokee Red, the Tree of Life window's glass."),

    # Wright, light: the Avery Coonley Playhouse triptych (1912), measured on
    # the Art Institute of Chicago photograph. Primary circles on clear glass,
    # the wood frame as ink. Taliesin's inverse in polarity, as Whiteprint is
    # Blueprint's: there the glass is a light source, here it is a surface.
    machine("Coonley Playhouse", "Convair Mono", 14, ns="Design",
        iterm_font="ConvairMono-Regular",
        bg="D6D7D7", fg="3E2D26", bold="2A1E14",
        cursor="C81D02", cursor_text="D6D7D7",
        selection="C1B9AA", selected_text="2A1E14", link="0043A6",
        cursor_type=BOX, blink=False, bright_bold=False, tab="C81D02",
        ansi=["3E2D26","C81D02","4A6F24","7E420C","0043A6","91493E","495E47","5F544D",
              "746E5B","961601","37521B","6B380A","003C94","6D372F","394A38","2A1E14"],
        blurb="Frank Lloyd Wright's Coonley Playhouse window: red, blue and green circles on clear glass."),
]


# ---------------------------------------------------------------------------
# The pack registry  --  the one list every tool walks
# ---------------------------------------------------------------------------
# (profiles, tag, iTerm2 file, gallery title). Before this list, the four packs
# were spelled out by hand in fifteen places across the builders, tools and
# tests, so a fifth pack meant fifteen edits and any one forgotten was a pack
# that silently did not ship there. Add a pack here; tests/test_pack_registry.py
# fails if a standalone tool still names the files by hand and misses one.
GROUPS = [
    (PROFILES,  "retro",     "retro-terminals.json",     "Real machines"),
    (FICTION,   "sci-fi",    "fictional-terminals.json", "Fictional computers"),
    (AESTHETIC, "aesthetic", "aesthetic-terminals.json", "Aesthetic movements"),
    (CORPO,     "corpo",     "corpo-terminals.json",     "Megacorps"),
    (DESIGN,    "design",    "design-terminals.json",    "Designers"),
]


def all_profiles():
    """Every machine in every pack, in pack order. A function, not a list, so
    machines appended to a pack after import time are still seen."""
    return [p for g, *_ in GROUPS for p in g]


CTUBES = {"Weyland-Yutani", "Seegson APOLLO",
          "Tyrell Corporation", "Voight-Kampff"}


# ---------------------------------------------------------------------------
# Attach CRT bezels to the notional packs (boot banners: see SHELL_KEY below)
# ---------------------------------------------------------------------------

def _attach(profiles, tubes):
    for p in profiles:
        if p["Name"] in tubes:
            p["Background Image Location"] = BEZEL
            p["Background Image Mode"] = 0
            p["Blend"] = 0.45


_attach(FICTION, FTUBES)
_attach(CORPO,    CTUBES)


# ---------------------------------------------------------------------------
# Local font overrides  --  host-local, never committed
# ---------------------------------------------------------------------------
# The shipped spec may only name fonts that everyone can actually get, because
# a machine whose font is missing does not fail -- the terminal quietly
# substitutes its default and the profile renders as a lie. But a font you
# happen to own can be the RIGHT face for a machine and still be unshippable:
# Wudoo Mono is the Nostromo's panel type and is also 93 glyphs of pure ASCII
# with no ` and no ~, which is fine for you and wrong for a stranger cloning
# this repo.
#
# So fonts get the same treatment banners already have: the repo owns the
# portable default, and ~/.config/retro-terminals/ owns your opinion. One line
# per machine, family and size, optional PostScript name (iTerm2 resolves some
# faces only by that) and optional advance/upem for the symbol-fallback sizing:
#
#     # machine            = family, size [, postscript-name [, cell-em]]
#     Nostromo             = Wudoo Mono, 18, WudooMono-Regular, 0.53
#
# Unknown machine names are reported rather than ignored -- a typo here would
# otherwise present exactly as "the override silently did nothing".
LOCAL_FONTS = os.path.expanduser("~/.config/retro-terminals/fonts.local")


def _parse_local_fonts(path):
    """-> {machine: (family, size, postscript|None, cell_em|None)}. Missing file
    is the normal case, not an error."""
    out = {}
    if not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            if "=" not in line:
                print(f"  fonts.local:{lineno}: no '=' -- skipped: {line}")
                continue
            name, rhs = (s.strip() for s in line.split("=", 1))
            parts = [s.strip() for s in rhs.split(",")]
            if len(parts) < 2 or not parts[1].isdigit():
                print(f"  fonts.local:{lineno}: need 'family, size' -- skipped: {line}")
                continue
            family, size = parts[0], int(parts[1])
            ps = parts[2] if len(parts) > 2 and parts[2] else None
            em = float(parts[3]) if len(parts) > 3 and parts[3] else None
            out[name] = (family, size, ps, em)
    return out


def apply_local_fonts(path=LOCAL_FONTS):
    """Repoint machines at locally-installed faces. Applied at import time so
    build_ghostty.py -- which imports these lists rather than copying them --
    inherits the same overrides instead of drifting from iTerm2.

    RETRO_NO_LOCAL_FONTS=1 opts out. That exists because the overrides SHOULD
    reach your own iTerm2 and Ghostty configs and MUST NOT reach anything the
    repo publishes: ghostty-studio.html is generated from this same spec, so a
    plain rebuild baked "Lab Mono" and "Wudoo Mono" into a public page, naming
    fonts a stranger cannot install. Build public artifacts with the opt-out."""
    if os.environ.get("RETRO_NO_LOCAL_FONTS") == "1":
        return []
    over = _parse_local_fonts(path)
    if not over:
        return []
    known = {p["Name"]: p for p in all_profiles()}
    applied, unknown = [], []
    for name, (family, size, ps, em) in over.items():
        p = known.get(name)
        if p is None:
            unknown.append(name)
            continue
        try:
            fontstr = _iterm_font_string(
                ps or ITERM_POSTSCRIPT.get(family, family), size)
        except ValueError as e:
            print(f"  fonts.local: {name} -- skipped: {e}", file=sys.stderr)
            continue
        if em:
            FONT_CELL_EM[family] = em      # keeps symbol fallback + demo sizing true
        p["Normal Font"] = fontstr
        p["Ghostty Font Family"] = family
        # A local face has its own weights; never carry the shipped style over.
        p.pop("Ghostty Font Style", None)
        if p.get("Use Non-ASCII Font"):
            p["Non Ascii Font"] = symbols_font(size, family)
        else:
            p["Non Ascii Font"] = p["Normal Font"]
        applied.append(f"{name} -> {family} {size}")
    # stderr, not stdout: every tool that imports this spec inherits the notice,
    # and a tool whose output is meant to be read or piped (retro-random --print)
    # should not have build chatter in it.
    if applied:
        print(f"Local font overrides ({os.path.basename(path)}):", file=sys.stderr)
        for a in applied:
            print(f"    {a}", file=sys.stderr)
    if unknown:
        print(f"  WARNING: fonts.local names no such machine: {', '.join(unknown)}",
              file=sys.stderr)
    return applied


apply_local_fonts()


# ---------------------------------------------------------------------------
# Emit  --  one JSON file per group, all hot-loaded by iTerm2
# ---------------------------------------------------------------------------

def atomic_write(dest, text, temp_dir=None):
    """Write text so readers see the old file or the new one, never half of it.

    temp_dir must be on the same volume as dest. Put it outside any folder an
    app scans: iTerm2 loads every file in DynamicProfiles, whatever its name.
    """
    import tempfile
    temp_dir = temp_dir or os.path.dirname(dest)
    fd, temp = tempfile.mkstemp(prefix="." + os.path.basename(dest), dir=temp_dir)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(dest):
            os.chmod(temp, os.stat(dest).st_mode & 0o777)
        os.replace(temp, dest)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _write(dest_dir, filename, profiles):
    dest = os.path.join(dest_dir, filename)
    # iTerm2 hot-reloads DynamicProfiles; stage the temp file in its parent.
    atomic_write(dest, json.dumps({"Profiles": profiles}, indent=2),
                 temp_dir=os.path.dirname(os.path.abspath(dest_dir)))
    print(f"Wrote {len(profiles):>2} profiles -> {filename}")
    for p in profiles:
        print(f"    {p['Name']:<24} {p['Normal Font']:<20} guid={p['Guid'][:8]}")


# ---------------------------------------------------------------------------
# Shell palette emitter  --  the same palettes as a zsh-sourceable data file,
# so `retro random` (retro-prompts.zsh) can repaint the live terminal via OSC
# escapes. Keys match the _RETRO_PROMPTS keys in retro-prompts.zsh so one key
# selects palette + prompt + banner together. Machine name -> short key:
# ---------------------------------------------------------------------------
SHELL_KEY = {
    "Paper Teletype": "teletype", "CRT Green Phosphor": "green",
    "CRT Amber Phosphor": "amber", "Linux Console": "linux",
    "SunOS cmdtool": "sun", "IRIX wsh": "irix", "Commodore 64": "c64",
    "MS-DOS Editor": "dos", "Amiga Workbench": "amiga", "NeXTSTEP": "next",
    "OpenStep": "openstep", "Apple II": "apple2", "ZX Spectrum": "spectrum",
    "Atari 8-bit": "atari", "BBC Micro Mode 7": "bbc", "Plan 9 acme": "plan9",
    "The Matrix": "matrix", "TRON": "tron", "Neuromancer": "neuromancer",
    "HAL 9000": "hal", "Fallout Pip-Boy": "pipboy", "Severance Lumon": "severance",
    "Cyberpunk 2077": "cyberpunk", "Blade Runner": "bladerunner", "WOPR": "wopr",
    "Outrun": "outrun", "LCARS": "lcars", "Steampunk": "steampunk",
    "Solarpunk": "solarpunk", "Dieselpunk": "dieselpunk", "Vaporwave": "vaporwave",
    "Atompunk": "atompunk", "Weyland-Yutani": "weyland", "MU-TH-UR 6000": "mother",
    "MU-TH-UR 6000 CRT": "muthur", "Nostromo": "nostromo", "Nostromo CRT": "nostromocrt",
    "Rocinante": "roci", "MCRN": "mcrn",
    "Seegson APOLLO": "apollo",
    "Tyrell Corporation": "tyrell", "Wallace Corporation": "wallace",
    "Voight-Kampff": "vk",
    "Convair Blueprint": "blueprint", "Convair Whiteprint": "whiteprint",
    "Empire": "empire", "Prime Radiant": "radiant",
    "Braun ET 66": "et66", "Braun AB 1": "ab1",
    "Taliesin": "taliesin", "Coonley Playhouse": "coonley",
}


# ---------------------------------------------------------------------------
# Boot command  --  the profile runs tools/retro-boot instead of the login
# shell (Custom Command). The boot presentation plays with NO prompt on screen
# (no flicker), then exec's the login shell with $RETRO_MACHINE exported so
# retro-prompts.zsh wears the period prompt. See tools/retro-boot for knobs
# (RETRO_BOOT=0 opts a shell out entirely; RETRO_BOOT_THROTTLE quiets rapid
# tab/split relaunches).
# ---------------------------------------------------------------------------
BOOT_CMD = os.path.join(install_root(), "tools", "retro-boot")


def attach_boot_command(profiles):
    for p in profiles:
        key = SHELL_KEY.get(p["Name"])
        if key:
            p["Custom Command"] = "Yes"
            p["Command"] = f"{BOOT_CMD} --login {key}"


attach_boot_command(all_profiles())


def _era_by_name():
    """Pull each machine's `era` label out of the gallery (index.html), which is
    its single source. Returns {machine name: era}. Empty if index.html absent —
    the era line is a nicety, never load-bearing."""
    import re
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
    if not os.path.exists(path):
        return {}
    html = open(path, encoding="utf-8").read()
    return dict(re.findall(r'\{name:"(.*?)",era:"(.*?)"', html, re.S))


# Gallery cursor shapes, keyed to the .screen modifier classes in index.html.
GALLERY_CURSOR = {UNDERLINE: "under", VBAR: "bar", BOX: "block"}


def sync_gallery(repo_dir, apply=True):
    """Rewrite the gallery's DERIVED fields in index.html from the spec above.

    index.html has always had two owners: the generator owns what a machine
    LOOKS like (colors, cursor shape, base weight), the gallery owns what it
    SAYS (era, meta labels, sample lines) -- which is why _era_by_name reads
    back out of it. Splitting a file between two owners is fine. Leaving both
    halves hand-typed is not: Convair Blueprint sat two shades brighter here
    than in the profile it advertises and nothing caught it, because a stale
    swatch is still a perfectly valid swatch. Nothing downstream can detect
    "correct but no longer true."

    So the color half is machine-written now, and the drift it used to hide is
    a test failure instead (tests/test_gallery_sync.py). Returns the list of
    (machine, field) pairs that were out of date; with apply=False it reports
    without writing, which is the whole of what the test needs.
    """
    import re
    path = os.path.join(repo_dir, "index.html")
    if not os.path.exists(path):
        return []
    html = open(path, encoding="utf-8").read()
    spec = {p["Name"]: p for p in all_profiles()}
    drift = []

    def hexof(p, key):
        c = p[key]
        return "#%02X%02X%02X" % tuple(
            round(c[f"{ch} Component"] * 255) for ch in ("Red", "Green", "Blue")
        )

    def fix(m):
        name, block = m.group(1), m.group(0)
        p = spec.get(name)
        if not p:
            drift.append((name, "not in generator"))
            return block
        def put(pattern, value, field):
            nonlocal block
            new = re.sub(pattern, value.replace("\\", "\\\\"), block, count=1)
            if new != block:
                drift.append((name, field))
            block = new
        for field, key in (("bg", "Background Color"), ("fg", "Foreground Color"),
                           ("bold", "Bold Color"), ("cur", "Cursor Color")):
            put(rf'(?<=\b{field}:")#[0-9A-Fa-f]{{6}}', hexof(p, key), field)
        put(r'(?<=\bcurType:")[a-z]+',
            GALLERY_CURSOR.get(p["Cursor Type"], "block"), "curType")
        put(r'(?<=\bansi:\[)[^\]]+',
            ",".join(f'"{hexof(p, f"Ansi {i} Color")}"' for i in range(16)), "ansi")
        # `weight` is present only on machines whose BASE face is non-Regular,
        # so it has to be inserted and removed, not just substituted.
        want = 700 if (p.get("Ghostty Font Style") or "").lower() == "bold" else None
        block2 = re.sub(r',weight:\d+', "", block)
        if want:
            block2 = re.sub(r'(?<=,)(?=bg:")', f"weight:{want},", block2, count=1)
        if block2 != block:
            drift.append((name, "weight"))
            block = block2
        return block

    out = re.sub(r'\{name:"([^"]+)".*?(?=\n \{name:"|\n\];)', fix, html, flags=re.S)

    # The check above only runs on entries the GALLERY has -- so it detects a
    # stale entry but is blind to a missing one. A machine added to the spec and
    # never given a gallery entry is simply absent from the loop, and "already
    # in sync" prints exactly the same. Both Foundation machines went in that
    # way; the entries happened to be hand-written correctly, which is luck, not
    # verification. A one-directional drift check is half a drift check.
    listed = set(re.findall(r'\{name:"([^"]+)"', out))
    for name in spec:
        if name not in listed:
            drift.append((name, "absent from gallery"))

    if apply and out != html:
        with open(path, "w", encoding="utf-8") as f:
            f.write(out)
    if apply:
        missing = [d[0] for d in drift if d[1] == "absent from gallery"]
        stale = [d for d in drift if d[1] != "absent from gallery"]
        n = len({d[0] for d in stale})
        msg = "Synced gallery colors -> index.html"
        msg += (f"  ({len(stale)} fields on {n} machines were stale)" if stale
                else "  (already in sync)")
        # Loud, because nothing downstream will notice: the gallery just renders
        # one machine fewer than the pack actually ships.
        if missing:
            msg += f"\n  WARNING: no gallery entry for {', '.join(missing)}"
        print(msg)
    return drift


def _sq(s):
    """Single-quote for zsh, escaping embedded quotes."""
    return "'" + s.replace("'", "'\\''") + "'"


def write_shell_palettes(dest_dir):
    """Write retro-palettes.zsh: per-machine bg/fg/cursor/16-ansi hexes, name and
    era, keyed by short name, plus an ordered _RETRO_ALL list for the random pick."""
    lines = [
        "# GENERATED by build_profiles.py — do not edit by hand.",
        "# Sourced by retro-prompts.zsh so `retro <machine>` / `retro random`",
        "# can repaint the live terminal (OSC 4/10/11/12) to any machine.",
        "typeset -gA _RETRO_BG _RETRO_FG _RETRO_CUR _RETRO_ANSI _RETRO_NAME _RETRO_ERA",
        "typeset -ga _RETRO_ALL",
        "",
    ]
    era = _era_by_name()
    keys = []
    unmapped = []
    for p in all_profiles():
        name = p["Name"]
        key = SHELL_KEY.get(name)
        if not key:
            unmapped.append(name)
            continue
        ansi = " ".join(hexof(p[f"Ansi {i} Color"]) for i in range(16))
        lines.append(
            f"_RETRO_BG[{key}]={hexof(p['Background Color'])}; "
            f"_RETRO_FG[{key}]={hexof(p['Foreground Color'])}; "
            f"_RETRO_CUR[{key}]={hexof(p['Cursor Color'])}; "
            f"_RETRO_ANSI[{key}]='{ansi}'"
        )
        lines.append(
            f"_RETRO_NAME[{key}]={_sq(p['Name'])}; "
            f"_RETRO_ERA[{key}]={_sq(era.get(name, ''))}"
        )
        keys.append(key)
    lines.append("")
    lines.append("_RETRO_ALL=(" + " ".join(keys) + ")")
    lines.append("")
    dest = os.path.join(dest_dir, "retro-palettes.zsh")
    with open(dest, "w") as f:
        f.write("\n".join(lines))
    print(f"Wrote {len(keys):>2} palettes    -> retro-palettes.zsh")
    if unmapped:
        # Telemetry: a new machine without a SHELL_KEY entry is invisible to
        # `retro random`. Surface it loudly rather than dropping it silently.
        print(f"    WARNING: {len(unmapped)} profile(s) missing a SHELL_KEY: "
              f"{', '.join(unmapped)}")


def main():
    # Include the mutable session name alongside the profile, so tmux's OSC
    # title identifies the session while the machine identity stays visible.
    # 64 = PROFILE_AND_SESSION_NAME; iTerm2 deduplicates equal names.
    if "--no-titles" not in sys.argv:
        for p in all_profiles():
            p["Title Components"] = 64
    if "--stdout" in sys.argv:
        print(json.dumps({"Profiles": all_profiles()}, indent=2))
        return
    dest_dir = os.path.expanduser(
        "~/Library/Application Support/iTerm2/DynamicProfiles"
    )
    # --dest DIR: write the four profile files there instead, so install.sh can
    # build into a staging folder and check it before touching iTerm2's live
    # folder (pin #16). Keep DIR outside DynamicProfiles: iTerm2 loads every
    # file in it, so a staging copy there would duplicate all 47 GUIDs.
    if "--dest" in sys.argv:
        i = sys.argv.index("--dest")
        if i + 1 >= len(sys.argv):
            sys.exit("build_profiles.py: --dest needs a directory")
        dest_dir = os.path.abspath(os.path.expanduser(sys.argv[i + 1]))
    os.makedirs(dest_dir, exist_ok=True)
    for group, _tag, filename, _title in GROUPS:
        _write(dest_dir, filename, group)
    # Shell palettes live next to retro-prompts.zsh (the repo dir), which
    # sources them for `retro random`.
    write_shell_palettes(os.path.dirname(os.path.abspath(__file__)))
    sync_gallery(os.path.dirname(os.path.abspath(__file__)))
    total = len(all_profiles())
    print(f"\nTotal: {total} profiles in {len(GROUPS)} groups "
          f"({' / '.join(t for _, t, _, _ in GROUPS)}).")


if __name__ == "__main__":
    main()
