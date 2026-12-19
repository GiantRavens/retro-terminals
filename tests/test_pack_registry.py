"""Every tool that names the packs agrees with build_profiles.GROUPS.

Before GROUPS, the four packs were spelled out by hand in about fifteen places.
Python that can import build_profiles now walks GROUPS. What cannot -- shell
entry points that stay import-free so they start fast, and the studio's HTML
template -- still name packs by hand, so this test is the sensor: a new pack
added to GROUPS and missed in one of these fails here, not as a pack that
silently never installs, verifies or shows up in the studio. (Found while
adding the Design pack: the studio template still said "corp" after the pack
was renamed "corpo", so a rebuild would have dropped Megacorps from it.)
"""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import build_profiles as bp  # noqa: E402

FILE_LISTS = ["tools/retro-terminals", "tools/retro-verify-iterm"]
TAG_LISTS = ["tools/studio-template.html", "tools/retro-demo"]
PREFIX_LISTS = ["tools/ghostty-workbench"]


def _read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


class PackRegistryTests(unittest.TestCase):
    def test_every_pack_file_is_named_by_the_iterm_tools(self):
        for rel in FILE_LISTS:
            text = _read(rel)
            missing = [fn for _g, _t, fn, _ti in bp.GROUPS if f'"{fn}"' not in text]
            self.assertEqual([], missing, f"{rel} does not list these pack files")

    def test_every_pack_tag_is_known_to_the_studio_and_demo(self):
        for rel in TAG_LISTS:
            text = _read(rel)
            missing = [t for _g, t, _fn, _ti in bp.GROUPS if f'"{t}"' not in text]
            self.assertEqual([], missing, f"{rel} does not know these pack tags")

    def test_ghostty_workbench_recognises_every_pack_prefix(self):
        for rel in PREFIX_LISTS:
            text = _read(rel)
            missing = [t for _g, t, _fn, _ti in bp.GROUPS if f"'{t}-'" not in text]
            self.assertEqual([], missing, f"{rel} does not recognise these slug prefixes")

    def test_pack_tag_matches_each_machines_own_tag(self):
        for group, tag, _fn, _ti in bp.GROUPS:
            for p in group:
                self.assertEqual([tag], p["Tags"], p["Name"])


if __name__ == "__main__":
    unittest.main()
