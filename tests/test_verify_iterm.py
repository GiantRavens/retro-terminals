"""retro-verify-iterm must never quit an iTerm2 it did not start.

1.0.1 and earlier asked `pgrep -x iTerm2` whether iTerm2 was running. BSD
pgrep leaves out its own ancestors, so from a shell inside iTerm2 the answer
was "no". The script then took the running iTerm2 for one it had launched and
ended with `killall -TERM iTerm2`: the user's windows closed and the install
died with them. Nothing failed in testing, because every test run started
outside iTerm2 (a VM over ssh, an agent's shell), where pgrep answers
correctly. These tests rebuild the condition itself: a process asking about
its own ancestor.
"""
from __future__ import annotations

import importlib.util
from importlib.machinery import SourceFileLoader
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "retro-verify-iterm"

_spec = importlib.util.spec_from_loader(
    "retro_verify_iterm", SourceFileLoader("retro_verify_iterm", str(TOOL)))
vi = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vi)

BY_NAME = ("pgrep", "pkill", "killall")


def wait_for(fn, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        got = fn()
        if got:
            return got
        time.sleep(0.05)
    return fn()


@unittest.skipUnless(sys.platform == "darwin", "retro-verify-iterm is macOS-only")
class AncestorTests(unittest.TestCase):
    def test_an_ancestor_counts_as_running(self):
        # sh under a private name, so the ancestor has a name nothing else uses.
        probe = ("import runpy, sys, subprocess; v = runpy.run_path(sys.argv[1]); "
                 "print('ps', sorted(v['process_pids'](sys.argv[2]))); "
                 "print('pgrep', subprocess.run(['pgrep', '-x', sys.argv[2]], "
                 "capture_output=True, text=True).stdout.split())")
        with tempfile.TemporaryDirectory() as d:
            name = "rtfakeparent"
            shell = Path(d) / name
            shell.symlink_to("/bin/sh")  # a copy of a system binary is killed at launch
            # `; true` keeps sh alive as the parent instead of exec'ing python.
            cmd = f'"{sys.executable}" -c "$PROBE" "{TOOL}" {name}; true'
            out = subprocess.run([str(shell), "-c", cmd], env=dict(os.environ, PROBE=probe),
                                 capture_output=True, text=True, timeout=30).stdout
        lines = dict(l.split(" ", 1) for l in out.strip().splitlines())
        self.assertNotEqual("[]", lines["ps"], "an ancestor process was reported as not running")
        # The condition is real on this Mac: pgrep cannot see the same process.
        # If this ever fails, macOS changed pgrep; the line above still guards us.
        self.assertEqual("[]", lines["pgrep"], "pgrep saw its ancestor; the reproduction is stale")

    def test_inside_iterm_never_means_start_it(self):
        self.assertFalse(vi.must_start(set(), {"TERM_PROGRAM": "iTerm.app"}))
        self.assertFalse(vi.must_start({123}, {}))
        self.assertTrue(vi.must_start(set(), {"TERM_PROGRAM": "Apple_Terminal"}))


@unittest.skipUnless(sys.platform == "darwin", "retro-verify-iterm is macOS-only")
class QuitOnlyOursTests(unittest.TestCase):
    def test_only_the_process_started_afterwards_is_quit(self):
        with tempfile.TemporaryDirectory() as d:
            name = "rtfakeapp"
            app = Path(d) / name
            app.symlink_to("/bin/sleep")  # a copy of a system binary is killed at launch
            theirs = subprocess.Popen([str(app), "60"])
            try:
                before = wait_for(lambda: vi.process_pids(name))
                self.assertEqual({theirs.pid}, before)
                ours = subprocess.Popen([str(app), "60"])
                try:
                    wait_for(lambda: ours.pid in vi.process_pids(name))
                    self.assertEqual([ours.pid], vi.quit_started(before, name))
                    ours.wait(timeout=5)
                    self.assertIsNone(theirs.poll(), "quit a process that was running before us")
                    # With nothing new, there is nothing to quit.
                    self.assertEqual([], vi.quit_started(vi.process_pids(name), name))
                    self.assertIsNone(theirs.poll())
                finally:
                    if ours.poll() is None:
                        ours.kill()
            finally:
                theirs.kill()
                theirs.wait()


class NoByNameProcessToolsTests(unittest.TestCase):
    def test_no_process_is_matched_or_killed_by_name(self):
        # The class, not the instance: by-name tools decide differently
        # depending on which terminal runs them.
        paths = [ROOT / "install.sh", *sorted((ROOT / "tools").iterdir()),
                 *sorted((ROOT / "fonts").glob("*.py")), *sorted((ROOT / "fonts").glob("*.sh")),
                 *sorted((ROOT / "integration").rglob("*.py")),
                 *sorted((ROOT / "integration").rglob("*.sh"))]
        import re
        # Python runs them as a quoted argv entry; a shell runs them as the
        # first word of a command. Prose that only mentions them is fine.
        as_argv = re.compile(r"""["'](?:pgrep|pkill|killall)["']""")
        as_command = re.compile(r"(?:^|[;&|(]|\$\()\s*(?:command\s+)?(?:pgrep|pkill|killall)\b")
        offenders = []
        for path in paths:
            if not path.is_file() or path.suffix == ".html":
                continue
            lines = path.read_text(errors="replace").splitlines()
            python = path.suffix == ".py" or (lines and "python" in lines[0])
            rule = as_argv if python else as_command
            for n, line in enumerate(lines, 1):
                if rule.search(line.split("#", 1)[0]):
                    offenders.append(f"{path.relative_to(ROOT)}:{n}")
        self.assertEqual([], offenders, "by-name process match or kill: " + ", ".join(offenders))


if __name__ == "__main__":
    unittest.main()
