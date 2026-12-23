"""tools/retro-preflight must catch what breaks an install before it happens.

The incident these guard: on 2026-11-28 iTerm2 reported 47 "Two dynamic
profiles have the same Guid" errors, because an installer had left backups
(*.json.before-session-titles) in DynamicProfiles, and iTerm2 loads every file
there whatever its name. The preflight's job is to say so before an install,
not after.
"""
import copy
import importlib.util
import json
import os
from importlib.machinery import SourceFileLoader
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

_had = os.environ.get("RETRO_NO_LOCAL_FONTS")
# Another test may already have imported build_profiles with this Mac's
# fonts.local applied; the preflight must see the shipped spec, as it does
# when run on its own. Drop the cached module so the tool imports it fresh.
import sys
sys.modules.pop("build_profiles", None)
_spec = importlib.util.spec_from_loader(
    "retro_preflight", SourceFileLoader("retro_preflight", str(ROOT / "tools" / "retro-preflight")))
pf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pf)
if _had is None:                    # importing the tool sets it; don't leak it
    os.environ.pop("RETRO_NO_LOCAL_FONTS", None)


class DynamicFolderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self._saved = pf.DYNAMIC
        pf.DYNAMIC = self.dir
        self.addCleanup(setattr, pf, "DYNAMIC", self._saved)
        self.plan = pf.planned()

    def write(self, name, profiles):
        (self.dir / name).write_text(json.dumps({"Profiles": profiles}, indent=2))

    def run_check(self):
        r = pf.Report()
        pf.check_dynamic(r, self.plan)
        return {c["check"]: c for c in r.checks}

    def test_matching_files_are_ok(self):
        for name, profiles in self.plan.items():
            self.write(name, profiles)
        checks = self.run_check()
        self.assertEqual({"ok"}, {c["status"] for c in checks.values()})

    def test_backup_with_our_guids_fails(self):
        # The incident: a renamed copy of one of our files, left in the folder.
        self.write("retro-terminals.json", self.plan["retro-terminals.json"])
        self.write("retro-terminals.json.before-session-titles",
                   self.plan["retro-terminals.json"])
        checks = self.run_check()
        self.assertEqual("fail", checks["retro-terminals.json.before-session-titles"]["status"])

    def test_unparseable_file_fails(self):
        (self.dir / "notes.txt").write_text("not a profile")
        self.assertEqual("fail", self.run_check()["notes.txt"]["status"])

    def test_hidden_files_are_ignored(self):
        (self.dir / ".DS_Store").write_bytes(b"\x00\x01")
        self.assertNotIn(".DS_Store", self.run_check())

    def test_foreign_file_without_clashes_is_info(self):
        self.write("someone-else.json", [{"Name": "Other", "Guid": "not-ours"}])
        self.assertEqual("info", self.run_check()["someone-else.json"]["status"])

    def test_overwrite_names_the_changed_keys(self):
        edited = copy.deepcopy(self.plan["corpo-terminals.json"])
        for p in edited:
            p["Rewritable"] = True
        self.write("corpo-terminals.json", edited)
        c = self.run_check()["corpo-terminals.json"]
        self.assertEqual("warn", c["status"])    # we avoid this flag; see pin #32
        self.assertIn(f"Rewritable ({len(edited)})", c["detail"])

    def test_other_differences_are_info(self):
        edited = copy.deepcopy(self.plan["corpo-terminals.json"])
        edited[0]["Columns"] = 132
        self.write("corpo-terminals.json", edited)
        c = self.run_check()["corpo-terminals.json"]
        self.assertEqual("info", c["status"])
        self.assertIn("Columns (1)", c["detail"])


class StagedGateTests(unittest.TestCase):
    """install.sh builds into a staging folder and moves it into iTerm2's live
    folder only if `retro-preflight --staged` passes (pin #16)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.live, self.stage = root / "DynamicProfiles", root / "staging"
        self.live.mkdir()
        self.stage.mkdir()
        saved = pf.DYNAMIC
        pf.DYNAMIC = self.live
        self.addCleanup(setattr, pf, "DYNAMIC", saved)
        self.plan = pf.planned()
        for name, profiles in self.plan.items():
            (self.stage / name).write_text(json.dumps({"Profiles": profiles}, indent=2))

    def gate(self, staged=None):
        r = pf.Report()
        pf.check_staged(r, staged or self.stage, self.plan)
        return {c["check"]: c["status"] for c in r.checks}

    def test_clean_build_passes(self):
        self.assertEqual({"ok"}, set(self.gate().values()))

    def test_missing_file_fails(self):
        (self.stage / "corpo-terminals.json").unlink()
        self.assertEqual("fail", self.gate()["files"])

    def test_unexpected_file_fails(self):
        (self.stage / "retro-terminals.json.bak").write_text("{}")
        self.assertEqual("fail", self.gate()["files"])

    def test_truncated_file_fails(self):
        (self.stage / "retro-terminals.json").write_text('{"Profiles": [')
        self.assertEqual("fail", self.gate()["retro-terminals.json"])

    def test_dropped_profile_fails(self):
        short = self.plan["corpo-terminals.json"][:-1]
        (self.stage / "corpo-terminals.json").write_text(json.dumps({"Profiles": short}))
        self.assertEqual("fail", self.gate()["corpo-terminals.json"])

    def test_duplicate_guid_across_files_fails(self):
        doubled = self.plan["corpo-terminals.json"] + self.plan["aesthetic-terminals.json"][:1]
        (self.stage / "corpo-terminals.json").write_text(json.dumps({"Profiles": doubled}))
        self.assertEqual("fail", self.gate()["guids"])

    def test_clash_with_other_live_file_fails(self):
        # The 2026-11-28 incident, caught before the install instead of after.
        (self.live / "retro-terminals.json.before-session-titles").write_text(
            json.dumps({"Profiles": self.plan["retro-terminals.json"]}))
        self.assertEqual("fail", self.gate()["live: retro-terminals.json.before-session-titles"])

    def test_our_live_files_are_not_clashes(self):
        for name, profiles in self.plan.items():   # an existing install, being replaced
            (self.live / name).write_text(json.dumps({"Profiles": profiles}))
        self.assertEqual({"ok"}, set(self.gate().values()))

    def test_staging_inside_live_folder_is_refused(self):
        inside = self.live / "staging"
        inside.mkdir()
        self.assertEqual("fail", self.gate(inside)["folder"])

    def test_exit_code_blocks_install(self):
        # install.sh trusts the exit status, so check it on the real command.
        import subprocess
        bad = Path(self.tmp.name) / "empty-stage"
        bad.mkdir()
        tool = str(ROOT / "tools" / "retro-preflight")
        self.assertEqual(1, subprocess.run([tool, "--staged", str(bad)],
                                           capture_output=True).returncode)


class FontManifestTests(unittest.TestCase):
    def test_every_shipped_face_has_a_source(self):
        # A new font must not ship without saying where an installer gets it.
        # Run the real tool in its own process: in this one, other tests have
        # already loaded build_profiles with this Mac's fonts.local applied.
        import subprocess
        out = subprocess.run([str(ROOT / "tools" / "retro-preflight"), "--json"],
                             capture_output=True, text=True).stdout
        events = [json.loads(l) for l in out.splitlines()]
        missing = [e["check"] for e in events if e.get("area") == "fonts"
                   and "not in fonts/manifest.json" in e.get("detail", "")]
        self.assertEqual([], missing)
        self.assertEqual("preflight.finish", events[-1]["event"])


class CleanMacFontTests(unittest.TestCase):
    """Replays the 2026-09-23 work-laptop install (pin #15): no Homebrew,
    macOS 26 ships Courier.ttc without registering Courier, and the private
    Radiant Prime Mono is absent. Nothing fails, but each degraded profile is
    named with a fix, instead of iTerm2 silently substituting a font."""

    def test_degraded_faces_are_warned_with_fixes(self):
        full = json.loads((ROOT / "fonts" / "manifest.json").read_text())
        manifest, downloads = full["faces"], full["downloads"]
        saved = pf.resolve_fonts, pf.shutil.which, pf.bp.LOCAL_FONTS
        self.addCleanup(lambda: (setattr(pf, "resolve_fonts", saved[0]),
                                 setattr(pf.shutil, "which", saved[1]),
                                 setattr(pf.bp, "LOCAL_FONTS", saved[2])))
        pf.resolve_fonts = lambda names: {n: ("CourierNewPSMT" if n == "CourierNewPSMT" else None)
                                          for n in names}
        pf.shutil.which = lambda tool: None if tool == "brew" else "/usr/bin/" + tool
        pf.bp.LOCAL_FONTS = "/nonexistent/fonts.local"
        r = pf.Report()
        pf.check_fonts(r, pf.planned(), manifest, downloads)
        got = {c["check"]: c for c in r.checks}
        self.assertEqual("warn", got["Courier"]["status"])
        self.assertIn("CourierNewPSMT", got["Courier"]["fix"])
        # No Homebrew is no longer a gap: pinned downloads cover brew fonts.
        self.assertEqual("info", got["JetBrainsMonoNFM-Regular"]["status"])
        self.assertIn("sha256 pinned", got["JetBrainsMonoNFM-Regular"]["detail"])
        # ...but a brew font without a pinned download still warns.
        del downloads["brew:font-terminus"]
        r2 = pf.Report()
        pf.check_fonts(r2, pf.planned(), manifest, downloads)
        self.assertEqual("warn", {c["check"]: c for c in r2.checks}["Terminus (TTF)"]["status"])
        self.assertEqual("warn", got["RadiantPrimeMono-Regular"]["status"])
        self.assertIn("no public source", got["RadiantPrimeMono-Regular"]["detail"])
        self.assertEqual("info", got["Bedstead"]["status"])             # fetchable
        self.assertNotIn("fail", {c["status"] for c in r.checks})


if __name__ == "__main__":
    unittest.main()
