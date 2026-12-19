"""retro-terminals: install kinds, the rebuild decision, and stable install paths.

Three failures this guards against, none of which raise on their own:

  * a Homebrew install writing its version folder (Cellar/<version>) into the
    iTerm2 profiles, the ~/.zshrc block or the login agent. Everything works
    until the next upgrade deletes that folder, then every profile's boot
    command and the shell wiring point at nothing. RETRO_HOME must win.
  * `retro update` skipping a rebuild it needed (new colors never arrive) or
    repeating one it did not need. The decision is a fingerprint of the build
    inputs, the user's fonts.local and the install path.
  * ~/.local/bin/retro-banner finding no banners: it resolved its folder
    without following the link the installer makes, so it looked for
    ~/.local/banners. Shipped that way until 1.0.0.
"""
from __future__ import annotations

import importlib.util
from importlib.machinery import SourceFileLoader
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_loader(name, SourceFileLoader(name, str(path)))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rt = load("retro_terminals_tool", ROOT / "tools" / "retro-terminals")


def fake_install(base: Path, git=False) -> Path:
    """The smallest tree retro-terminals treats as an install."""
    (base / "fonts").mkdir(parents=True)
    (base / "shaders").mkdir()
    for rel in ("retro-prompts.zsh", "build_profiles.py", "build_ghostty.py",
                "crt-bezel.png", "fonts/manifest.json", "shaders/crt.glsl"):
        (base / rel).write_text(f"{rel} v1\n")
    (base / "VERSION").write_text("9.8.7\n")
    if git:
        (base / ".git").mkdir()
    return base


class VersionTests(unittest.TestCase):
    def test_version_file_is_semver(self):
        self.assertRegex(rt.version(ROOT), r"^\d+\.\d+\.\d+$")

    def test_changelog_names_the_current_version(self):
        # A release without its changelog entry leaves users unable to see
        # what an update brought; the newest RELEASED entry must be this
        # version. An "## Unreleased" heading above it is where notes collect
        # between releases (code/relnote STYLE.md), so it is skipped.
        text = (ROOT / "CHANGELOG.md").read_text()
        first = next(h for h in re.findall(r"^## (.+)$", text, re.M)
                     if h.strip() != "Unreleased")
        self.assertIn(f"Version {rt.version(ROOT)}", first)


class InstallKindTests(unittest.TestCase):
    def test_kinds(self):
        with tempfile.TemporaryDirectory() as d:
            plain = fake_install(Path(d) / "plain")
            git = fake_install(Path(d) / "git", git=True)
            with mock.patch.dict(os.environ, {"RETRO_INSTALL": ""}):
                self.assertEqual("copy", rt.install_kind(plain))
                self.assertEqual("git", rt.install_kind(git))
            with mock.patch.dict(os.environ, {"RETRO_INSTALL": "brew"}):
                self.assertEqual("brew", rt.install_kind(plain))

    def test_brew_marker_names_the_stable_root(self):
        # `retro update` from the shell runs the script out of the Cellar
        # version folder with no RETRO_HOME; the marker must still lead home.
        with tempfile.TemporaryDirectory() as d:
            # As Homebrew lays it out: opt/ is a link to the version folder.
            cellar = fake_install(Path(d) / "Cellar" / "1.0.1")
            opt = Path(d) / "opt"
            opt.symlink_to(cellar)
            (cellar / "tools").mkdir()
            script = cellar / "tools" / "retro-terminals"
            script.write_bytes((ROOT / "tools" / "retro-terminals").read_bytes())
            (cellar / ".brew-home").write_text(f"{opt}\n")
            env = {k: v for k, v in os.environ.items() if k not in ("RETRO_HOME", "RETRO_INSTALL")}
            out = subprocess.run([sys.executable, str(script), "version"], env=env,
                                 capture_output=True, text=True, check=True).stdout
        self.assertIn(f"brew install at {opt}", out)

    def test_retro_home_wins_only_when_it_is_an_install(self):
        with tempfile.TemporaryDirectory() as d:
            inst = fake_install(Path(d) / "opt")
            with mock.patch.dict(os.environ, {"RETRO_HOME": str(inst)}):
                self.assertEqual(inst, rt.install_root())
            with mock.patch.dict(os.environ, {"RETRO_HOME": d}):  # not an install
                self.assertEqual(ROOT, rt.install_root())


class RebuildDecisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = fake_install(Path(self.tmp.name) / "inst")
        self.fonts_local = Path(self.tmp.name) / "fonts.local"
        self.patches = [mock.patch.object(rt, "ROOT", self.root),
                        mock.patch.object(rt, "FONTS_LOCAL", self.fonts_local)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def recorded(self, target):
        state = {}
        rt.record(state, target)
        return state

    def test_current_build_needs_nothing(self):
        for target in ("iterm", "ghostty"):
            self.assertIsNone(rt.why_rebuild(target, self.recorded(target)))

    def test_no_record_rebuilds(self):
        self.assertIn("no record", rt.why_rebuild("iterm", {}))

    def test_force_rebuilds(self):
        self.assertIn("--force", rt.why_rebuild("iterm", self.recorded("iterm"), force=True))

    def test_each_input_change_is_noticed(self):
        cases = {"iterm": ["build_profiles.py", "crt-bezel.png", "fonts/manifest.json"],
                 "ghostty": ["build_ghostty.py", "build_profiles.py", "shaders/crt.glsl"]}
        for target, files in cases.items():
            for rel in files:
                with self.subTest(target=target, file=rel):
                    state = self.recorded(target)
                    original = (self.root / rel).read_text()
                    (self.root / rel).write_text(original + "changed\n")
                    try:
                        self.assertIn("inputs changed", rt.why_rebuild(target, state))
                    finally:
                        (self.root / rel).write_text(original)

    def test_unrelated_change_is_ignored(self):
        state = self.recorded("ghostty")
        (self.root / "crt-bezel.png").write_text("only iTerm2 uses this\n")
        self.assertIsNone(rt.why_rebuild("ghostty", state))

    def test_fonts_local_change_is_noticed(self):
        state = self.recorded("iterm")
        self.fonts_local.write_text("HAL 9000 = Menlo, 14\n")
        self.assertIn("inputs changed", rt.why_rebuild("iterm", state))

    def test_moved_install_rebuilds(self):
        # git clone -> Homebrew: the profiles still hold the old path.
        state = self.recorded("iterm")
        other = fake_install(Path(self.tmp.name) / "moved")
        with mock.patch.object(rt, "ROOT", other):
            self.assertIn("install moved", rt.why_rebuild("iterm", state))


class StablePathTests(unittest.TestCase):
    """Generated config must hold RETRO_HOME, never the resolved folder."""

    def env(self, home):
        return dict(os.environ, RETRO_HOME=str(home), RETRO_NO_LOCAL_FONTS="1")

    def test_profiles_use_retro_home(self):
        code = "import build_profiles as b; print(b.BOOT_CMD); print(b.BEZEL)"
        with tempfile.TemporaryDirectory() as d:
            home = fake_install(Path(d) / "opt" / "libexec")
            out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=self.env(home),
                                 capture_output=True, text=True, check=True).stdout.split("\n")
        boot, bezel = [l for l in out if l.startswith("/")][-2:]
        self.assertEqual(str(home / "tools" / "retro-boot"), boot)
        self.assertEqual(str(home / "crt-bezel.png"), bezel)

    def test_shell_block_and_links_use_retro_home(self):
        with tempfile.TemporaryDirectory() as d:
            home = fake_install(Path(d) / "opt")
            with mock.patch.dict(os.environ, {"RETRO_HOME": str(home)}):
                ss = load("retro_shell_setup_t", ROOT / "tools" / "retro-shell-setup")
            self.assertEqual(home, ss.REPO)
            self.assertIn(f'source "{home}/retro-prompts.zsh"', ss.block(True))
            self.assertIn("retro-terminals", ss.COMMANDS)

    def test_login_agent_uses_retro_home(self):
        with tempfile.TemporaryDirectory() as d:
            home = fake_install(Path(d) / "opt")
            (home / "tools").mkdir()
            (home / "tools" / "retro-default").write_text("")
            rd = load("retro_default_t", ROOT / "tools" / "retro-default")
            with mock.patch.dict(os.environ, {"RETRO_HOME": str(home)}):
                self.assertEqual(home / "tools" / "retro-default", rd.agent_script())


class LinkedCommandTests(unittest.TestCase):
    def test_retro_banner_works_through_a_link(self):
        with tempfile.TemporaryDirectory() as d:
            link = Path(d) / "retro-banner"
            link.symlink_to(ROOT / "tools" / "retro-banner")
            out = subprocess.run([sys.executable, str(link), "--list"],
                                 capture_output=True, text=True).stdout
        self.assertIn("hal", out, "linked retro-banner found no banners")


if __name__ == "__main__":
    unittest.main()
