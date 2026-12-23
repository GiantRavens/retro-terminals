"""iTerm2 shows braille as sextant blocks (see tools/retro-banner, "Braille in
iTerm2"): every braille cell must become exactly one glyph that iTerm2 draws
itself, so the banner keeps its width and stays solid."""
import importlib.util
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path

_path = str(Path(__file__).resolve().parents[1] / "tools/retro-banner")
_loader = SourceFileLoader("retro_banner", _path)
_spec = importlib.util.spec_from_loader("retro_banner", _loader)
RB = importlib.util.module_from_spec(_spec)
_loader.exec_module(RB)
NATIVE = set(" █▌▐") | {chr(c) for c in range(0x1FB00, 0x1FB3C)}


class BrailleBlocks(unittest.TestCase):
    def test_every_braille_cell_maps_to_one_native_glyph(self):
        for b in range(1, 0x100):
            out = RB.braille_to_quad(chr(0x2800 + b))
            self.assertEqual(len(out), 1)
            self.assertIn(out, NATIVE, hex(0x2800 + b))

    def test_known_shapes(self):
        self.assertEqual(RB.braille_to_quad("⣿"), "█")
        self.assertEqual(RB.braille_to_quad("⡇"), "▌")
        self.assertEqual(RB.braille_to_quad("⢸"), "▐")
        self.assertEqual(RB.braille_to_quad("⠉"), "\U0001FB02")   # top third only

    def test_other_characters_pass_through(self):
        for ch in "aZ █─╭·":
            self.assertEqual(RB.braille_to_quad(ch), ch)


if __name__ == "__main__":
    unittest.main()
