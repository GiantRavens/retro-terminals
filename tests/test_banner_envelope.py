"""Every machine must have a banner that fits the window it boots into.

Rocinante and MCRN shipped at 88 columns. Nothing failed: retro-banner rendered
them, retro-boot played them, every other test stayed green. But an 80-column
window wraps every line of an 88-column banner, which turns a 24-row plate into
~48 rows, scrolls the whole presentation off, and drops you at a prompt having
seen a flicker. The bug reads as "the boot is broken" and is actually arithmetic.

So the envelope is asserted here rather than eyeballed. Two ceilings:

  columns  a banner is padded to max-line + 4 by retro-banner, and a line that
           reaches column 80 wraps because the cursor auto-wraps on the next
           character -- so 79 is the last safe column, not 80.

  rows     a 25-row window must show the whole plate with a line left for the
           prompt. Tall art is allowed: retro-banner measures the window and
           falls back to <key>.small.txt, then a one-line title plate. So the
           check renders every machine at 25 rows, and separately proves the
           full art still draws when the window has room.

Count DECODED CHARACTERS, never bytes. The first audit of this used
`awk '{print length}'` and reported 223 columns for a 77-column banner, because
box-drawing glyphs are 3 bytes each in UTF-8. A byte-based width check on this
repo is not a stricter check, it is a wrong one.

The wiring checks below are the same sweep's cheap half: a machine with no
SHELL_KEY is invisible to `retro random`, and one with no .boot file falls back
to a bare banner with no chatter. Neither raises; both just quietly do less.
"""
from __future__ import annotations

import importlib.util
from importlib.machinery import SourceFileLoader
import io
import os
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("build_profiles", ROOT / "build_profiles.py")
bp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bp)

# retro-banner has no .py suffix; load it the way test_retro_demo_size loads the demo.
_bspec = importlib.util.spec_from_loader(
    "retro_banner", SourceFileLoader("retro_banner", str(ROOT / "tools" / "retro-banner"))
)
rb = importlib.util.module_from_spec(_bspec)
_bspec.loader.exec_module(rb)

MAX_COLS = 79        # column 80 wraps; see docstring
MAX_ROWS = 24        # banner alone, inside a 25-row window

ALL = bp.PROFILES + bp.FICTION + bp.AESTHETIC + bp.CORPO


def render(key, rows=None, color=False):
    """Render of one banner, one string per printed row.

    rows=None is captured output, which always gets the full art. Color adds
    the background band rows, so height checks must look at both modes."""
    buf = io.StringIO()
    import contextlib
    with contextlib.redirect_stdout(buf):
        rb.render(key, color=color, rows=rows)
    return [ln.rstrip("\n") for ln in buf.getvalue().split("\n")]


class BannerEnvelopeTests(unittest.TestCase):
    def test_every_machine_has_a_shell_key(self):
        missing = [p["Name"] for p in ALL if not bp.SHELL_KEY.get(p["Name"])]
        self.assertEqual([], missing, f"no SHELL_KEY (invisible to `retro random`): {missing}")

    def test_every_machine_resolves_a_banner_and_chatter(self):
        no_art, no_boot = [], []
        for p in ALL:
            key = bp.SHELL_KEY.get(p["Name"])
            if not key:
                continue
            if rb.find_banner(key) is None:          # honours the ALIASES map
                no_art.append(p["Name"])
            if not (ROOT / "banners" / f"{key}.boot").exists():
                no_boot.append(p["Name"])
        self.assertEqual([], no_art, f"no banner art (nor alias): {no_art}")
        self.assertEqual([], no_boot, f"no .boot chatter: {no_boot}")

    def test_no_banner_wraps_in_an_eighty_column_window(self):
        over = []
        for p in ALL:
            key = bp.SHELL_KEY.get(p["Name"])
            if not key or rb.find_banner(key) is None:
                continue
            w = max((len(l) for l in render(key)), default=0)
            if w > MAX_COLS:
                over.append(f"{p['Name']} ({key}) = {w} cols")
        self.assertEqual([], over, f"banners wrap at 80 columns: {over}")

    def test_every_banner_fits_a_default_window(self):
        tall = []
        for p in ALL:
            key = bp.SHELL_KEY.get(p["Name"])
            if not key or rb.find_banner(key) is None:
                continue
            for color in (False, True):
                # split("\n") yields one extra entry after the last newline
                h = len(render(key, rows=MAX_ROWS + 1, color=color)) - 1
                if h > MAX_ROWS:
                    tall.append(f"{p['Name']} ({key}, color={color}) = {h} rows")
        self.assertEqual([], tall, f"banners scroll off a 25-row window: {tall}")

    def test_full_art_draws_when_the_window_has_room(self):
        # The fallback must not fire early: with room, the plate is the full art.
        for p in ALL:
            key = bp.SHELL_KEY.get(p["Name"])
            if not key or rb.find_banner(key) is None:
                continue
            full = render(key)
            with self.subTest(machine=key):
                self.assertEqual(full, render(key, rows=len(full) + 1))

    def test_compact_banners_are_used_and_fit(self):
        # A shipped <key>.small.txt must be what a default window gets: if it
        # were too tall, the renderer would silently skip it for the title plate.
        for small in sorted((ROOT / "banners").glob("*.small.txt")):
            key = small.name[:-len(".small.txt")]
            spec, art = rb.parse(str(small))
            with self.subTest(machine=key):
                self.assertLessEqual(rb.height(spec, art, True), MAX_ROWS,
                                     f"{small.name} too tall for a 25-row window")
                self.assertLessEqual(max(len(l) for l in art), MAX_COLS - 4)
                self.assertEqual(render(key, rows=MAX_ROWS + 1, color=True),
                                 render(key + ".small", color=True))

    def test_banner_band_matches_its_theme_background(self):
        # The band is left unpainted only when `#: bg` equals the theme
        # background, so a banner that drifts from its theme silently goes back
        # to an opaque slab on translucent themes. Any difference must be
        # declared here with its reason.
        declared = {
            "nostromo": "film-accurate red registration plate on a readable ground",
            "weyland": "unexplained since bdf10fd; align or keep, then update this note",
        }
        drifted = []
        for path in sorted((ROOT / "banners").glob("*.txt")):
            key = path.name[:-len(".txt")]
            machine = key[:-len(".small")] if key.endswith(".small") else key
            spec, _ = rb.parse(str(path))
            theme = rb.palette_field("BG", machine)
            if not spec or not spec["bg"] or not theme:
                continue
            if spec["bg"].lower() != theme.lower() and machine not in declared:
                drifted.append(f"{path.name}: bg {spec['bg']} != theme {theme}")
        self.assertEqual([], drifted, f"banner band differs from theme background: {drifted}")

    def _paints(self, banner, machine, tty=True, mode=""):
        from unittest import mock
        spec, _ = rb.parse(str(ROOT / "banners" / f"{banner}.txt"))
        env = {"RETRO_MACHINE": machine, "RETRO_BANNER_BG": mode}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(rb.sys, "stdout", mock.Mock(isatty=lambda: tty)):
            return rb.paints_band(spec["bg"])

    def test_band_is_painted_unless_the_window_wears_the_banner_theme(self):
        self.assertFalse(self._paints("muthur", "muthur"))            # own theme: inherit
        self.assertTrue(self._paints("muthur", "hal"))                # another theme: paint
        self.assertTrue(self._paints("muthur", ""))                   # unknown window: paint
        self.assertTrue(self._paints("muthur", "muthur", tty=False))  # captured: paint
        self.assertTrue(self._paints("muthur", "muthur", mode="paint"))
        self.assertFalse(self._paints("muthur", "hal", mode="inherit"))
        # A deliberate plate never matches its theme, so it stays painted.
        self.assertTrue(self._paints("nostromo", "nostromocrt"))
        self.assertTrue(self._paints("nostromo", "nostromo"))

    def test_inherited_band_keeps_the_painted_geometry(self):
        # Same rows either way, and no background escape at all when inheriting.
        import contextlib

        def draw(key, mode):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rb.render(key, color=True, bg_mode=mode)
            return buf.getvalue().split("\n")

        for key in ("muthur", "plan9", "hal"):
            with self.subTest(machine=key):
                painted, inherited = draw(key, "paint"), draw(key, "inherit")
                self.assertEqual(len(painted), len(inherited))
                self.assertIn("\x1b[48;2;", "".join(painted))
                self.assertNotIn("\x1b[48;", "".join(inherited))

    def test_compact_banners_match_their_recipes(self):
        # Edit a full banner and its .small.txt goes stale silently. Regenerate
        # with `tools/banner-shrink --write`; a hand-drawn .small.txt should
        # drop its entry from banners/small-recipes.json instead.
        import json
        import subprocess
        out = subprocess.run([str(ROOT / "tools" / "banner-shrink")],
                             capture_output=True, text=True, check=True).stdout
        stale = [r["machine"] for r in map(json.loads, out.splitlines())
                 if r["change"] != "unchanged" or not r["fits"]]
        self.assertEqual([], stale, "run tools/banner-shrink --write")

    def test_title_plate_names_the_machine(self):
        # Last fallback, when even the compact art won't fit: a title plate
        # with the display name from retro-palettes.zsh.
        plate = "\n".join(render("hal", rows=6))
        self.assertIn("HAL 9000", plate)


if __name__ == "__main__":
    unittest.main()
