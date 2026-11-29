"""fonts/install-fonts.py: plan every font, install without Homebrew, skip nothing silently.

The installer it replaces skipped all five Homebrew-sourced fonts on a Mac
without Homebrew and said only "brew not found" (pin #15, the 2026-09-23 work
laptop). These tests pin down the plan for each kind of source and the
failure paths that are hard to provoke against live servers: a checksum
mismatch, an error page instead of a font, a flaky network.
"""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("install_fonts", ROOT / "fonts" / "install-fonts.py")
inf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(inf)

FONT = b"\x00\x01\x00\x00" + b"\x00" * 60          # TrueType magic + padding


def zipped(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def tar_xz(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:xz") as t:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class Quiet(inf.Run):
    def __init__(self):
        super().__init__(as_json=False)
        self.events = []

    def event(self, kind, human=None, **fields):
        self.events.append((kind, fields))


MANIFEST = {
    "faces": {
        "BrewFace": {"source": "brew:font-x"},
        "UrlFace": {"source": "url:https://example.invalid/f.ttf"},
        "SysFace": {"source": "system"},
        "PrivFace": {"source": "private:/nonexistent/repo"},
        "GoneFace": {"source": "url:https://example.invalid/none"},
    },
    "downloads": {
        "brew:font-x": {"version": "1", "url": "https://example.invalid/x.zip",
                        "sha256": "0" * 64, "files": ["X-*.otf"]},
        "url:https://example.invalid/f.ttf": {"url": "https://example.invalid/f.ttf",
                                              "sha256": None, "save_as": "F.ttf"},
        "private:/nonexistent/repo": {"local": ["/nonexistent/repo/fonts"]},
    },
}


class PlanTests(unittest.TestCase):
    def strategies(self, brew, no_brew=False, registered=()):
        resolved = {f: (f if f in registered else None) for f in MANIFEST["faces"]}
        return {it["source"]: it["strategy"]
                for it in inf.plan(MANIFEST, resolved, brew, no_brew)}

    def test_no_homebrew_downloads_instead_of_skipping(self):
        # The pin #15 failure: no brew must mean "download", never a silent skip.
        self.assertEqual("download", self.strategies(brew=False)["brew:font-x"])

    def test_homebrew_used_when_present(self):
        self.assertEqual("brew", self.strategies(brew=True)["brew:font-x"])
        self.assertEqual("download", self.strategies(brew=True, no_brew=True)["brew:font-x"])

    def test_each_kind_of_source(self):
        s = self.strategies(brew=False, registered={"UrlFace"})
        self.assertEqual("present", s["url:https://example.invalid/f.ttf"])
        self.assertEqual("fallback", s["system"])
        self.assertEqual("unavailable", s["private:/nonexistent/repo"])
        self.assertEqual("unavailable", s["url:https://example.invalid/none"])

    def test_unknown_registration_is_not_treated_as_missing(self):
        items = inf.plan(MANIFEST, None, brew=False, no_brew=False)
        self.assertEqual({"unknown"}, {it["strategy"] for it in items})

    def test_shipped_manifest_has_a_way_to_get_every_brew_font(self):
        m = json.loads((ROOT / "fonts" / "manifest.json").read_text())
        brew = {e["source"] for e in m["faces"].values() if e["source"].startswith("brew:")}
        for src in sorted(brew):
            with self.subTest(source=src):
                d = m["downloads"].get(src, {})
                self.assertTrue(d.get("url", "").startswith("https://"))
                self.assertEqual(64, len(d.get("sha256") or ""), "brew fonts must be pinned")


class ActTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dest = Path(self.tmp.name)
        self._dl = inf.download
        self.addCleanup(setattr, inf, "download", self._dl)

    def serve(self, data):
        inf.download = lambda run, url: data

    def item(self, source):
        return {"source": source, "strategy": "download"}

    def manifest(self, data, files=("X-*.otf",)):
        m = json.loads(json.dumps(MANIFEST))
        m["downloads"]["brew:font-x"]["sha256"] = hashlib.sha256(data).hexdigest()
        m["downloads"]["brew:font-x"]["files"] = list(files)
        return m

    def test_zip_install_picks_only_matching_fonts(self):
        data = zipped({"pkg/X-Regular.otf": FONT, "pkg/X-Bold.otf": FONT, "pkg/README": b"hi"})
        self.serve(data)
        ok, detail = inf.act(Quiet(), self.item("brew:font-x"), self.manifest(data), self.dest)
        self.assertTrue(ok, detail)
        self.assertEqual(["X-Bold.otf", "X-Regular.otf"], sorted(p.name for p in self.dest.iterdir()))

    def test_tar_xz_install(self):
        data = tar_xz({"SymbolsNerdFontMono-Regular.ttf": FONT})
        self.serve(data)
        ok, detail = inf.act(Quiet(), self.item("brew:font-x"),
                             self.manifest(data, ["Symbols*.ttf"]), self.dest)
        self.assertTrue(ok, detail)
        self.assertTrue((self.dest / "SymbolsNerdFontMono-Regular.ttf").exists())

    def test_checksum_mismatch_installs_nothing(self):
        data = zipped({"X-Regular.otf": FONT})
        self.serve(data)
        m = self.manifest(data)
        m["downloads"]["brew:font-x"]["sha256"] = "f" * 64
        ok, detail = inf.act(Quiet(), self.item("brew:font-x"), m, self.dest)
        self.assertFalse(ok)
        self.assertIn("checksum mismatch", detail)
        self.assertEqual([], list(self.dest.iterdir()))

    def test_error_page_is_rejected(self):
        page = b"<html>Please verify you are human</html>"
        self.serve(page)
        ok, detail = inf.act(Quiet(), self.item("url:https://example.invalid/f.ttf"),
                             MANIFEST, self.dest)
        self.assertFalse(ok)
        self.assertIn("neither a font nor a known archive", detail)
        self.assertEqual([], list(self.dest.iterdir()))

    def test_direct_font_download_uses_save_as(self):
        self.serve(FONT)
        ok, detail = inf.act(Quiet(), self.item("url:https://example.invalid/f.ttf"),
                             MANIFEST, self.dest)
        self.assertTrue(ok, detail)
        self.assertIn("unpinned", detail)        # the observed checksum is logged
        self.assertTrue((self.dest / "F.ttf").exists())

    def test_archive_without_the_named_files_fails(self):
        data = zipped({"Other.otf": FONT})
        self.serve(data)
        ok, detail = inf.act(Quiet(), self.item("brew:font-x"), self.manifest(data), self.dest)
        self.assertFalse(ok)
        self.assertIn("archive has none of", detail)


class DownloadTests(unittest.TestCase):
    def test_retries_then_succeeds_with_telemetry(self):
        calls = {"n": 0}

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def flaky(req, timeout):
            calls["n"] += 1
            if calls["n"] < 3:
                raise TimeoutError("timed out")
            return Resp(FONT)

        saved = inf.urllib.request.urlopen, inf.time.sleep
        self.addCleanup(lambda: (setattr(inf.urllib.request, "urlopen", saved[0]),
                                 setattr(inf.time, "sleep", saved[1])))
        inf.urllib.request.urlopen = flaky
        inf.time.sleep = lambda s: None
        run = Quiet()
        self.assertEqual(FONT, inf.download(run, "https://example.invalid/f.ttf"))
        kinds = [k for k, _ in run.events]
        self.assertEqual(["retry", "retry", "download"], kinds)
        self.assertEqual("timeout", run.events[0][1]["failure"])


if __name__ == "__main__":
    unittest.main()
