#!/usr/bin/env python3
"""install-fonts.py - install the fonts the profiles name, from fonts/manifest.json.

Plans first, then acts, then checks, and says why for every font it skips or
fails: no font is skipped silently (pin #16).

  plan     each source (a Homebrew cask, a download, a GitHub repo, a local
           checkout) with its faces, whether macOS already has them
           registered, and the strategy: present, brew, download, local,
           fallback (system font) or unavailable (private, not here)
  act      Homebrew when it is installed; otherwise the cask's own pinned URL
           and SHA-256 from the manifest, so a Mac without Homebrew still
           gets all five Homebrew-sourced fonts. Downloads have a timeout,
           retries and timing, and must match their checksum and look like a
           font or an archive before anything is copied.
  check    every face is looked up the way iTerm2 looks it up (NSFont by
           PostScript name, fonts/registry.py), with a few seconds' grace for
           macOS to register new files.

    fonts/install-fonts.py                 # install what is missing
    fonts/install-fonts.py --dry-run       # plan only; changes nothing
    fonts/install-fonts.py --no-brew       # take the download path even with Homebrew
    fonts/install-fonts.py --all           # (re)install every source, even if registered
    fonts/install-fonts.py --json          # one JSON event per line
    fonts/install-fonts.py --dest DIR      # install into DIR (tests); default ~/Library/Fonts

Exit 1 if a font that has a source here could not be installed. A system font
that is not registered (Courier on macOS 26) or a private font that is not on
this Mac is a warning, with the fix, not a failure.
"""
import fnmatch
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import registry  # noqa: E402

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
TIMEOUT = 30          # seconds per attempt
ATTEMPTS = 3
REGISTER_GRACE = 8    # seconds to wait for macOS to register new font files


class Run:
    def __init__(self, as_json):
        self.as_json = as_json
        self.start = time.monotonic()

    def event(self, kind, human=None, **fields):
        if self.as_json:
            print(json.dumps(dict(event=f"fonts.{kind}", **fields)), flush=True)
        elif human:
            print(human, flush=True)


# ---------------------------------------------------------------- plan

def plan(manifest, resolved, brew, no_brew, force=False):
    """-> list of {source, faces, missing, strategy, detail}, one per source."""
    by_source = {}
    for face, entry in manifest["faces"].items():
        by_source.setdefault(entry["source"], []).append(face)
    dl = manifest.get("downloads", {})
    out = []
    for source, faces in sorted(by_source.items()):
        missing = sorted(f for f in faces if resolved is not None and not resolved.get(f))
        if force and source != "system":
            missing = sorted(faces)
        how = dl.get(source, {})
        local = next((p for p in (local_dir(d) for d in how.get("local", [])) if p), None)
        if resolved is None:
            strategy, detail = "unknown", "cannot check fonts on this OS"
        elif not missing:
            strategy, detail = "present", "registered"
        elif source == "system":
            strategy, detail = "fallback", "system font not registered; profiles fall back"
        elif source.startswith("brew:") and brew and not no_brew:
            strategy, detail = "brew", f"brew install --cask {source[5:]}"
        elif local:
            strategy, detail = "local", f"copy from {local}"
        elif how.get("url"):
            pinned = f"v{how['version']}, sha256 pinned" if how.get("sha256") else "unpinned"
            strategy, detail = "download", f"{how['url']} ({pinned})"
        elif source.startswith("private:"):
            strategy, detail = "unavailable", f"private font, not found at {source[8:]}"
        else:
            strategy, detail = "unavailable", "no download in fonts/manifest.json"
        out.append(dict(source=source, faces=sorted(faces), missing=missing,
                        strategy=strategy, detail=detail, local=str(local) if local else None))
    return out


def local_dir(path):
    p = Path(os.path.expanduser(path))
    p = p if p.is_absolute() else (REPO / p)
    return p.resolve() if p.is_dir() else None


# ---------------------------------------------------------------- act

def classify(e):
    if isinstance(e, TimeoutError) or "timed out" in str(e):
        return "timeout"
    if isinstance(e, urllib.error.HTTPError):
        return f"http-{e.code}"
    if isinstance(e, urllib.error.URLError):
        return "network"
    return e.__class__.__name__


def download(run, url):
    """-> bytes, retrying with backoff. Raises the last error."""
    last = None
    for attempt in range(1, ATTEMPTS + 1):
        t0 = time.monotonic()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                data = resp.read()
            run.event("download", f"   downloaded {len(data):,} bytes in "
                      f"{time.monotonic() - t0:.1f}s (attempt {attempt})",
                      url=url, bytes=len(data), attempt=attempt,
                      elapsed_ms=round((time.monotonic() - t0) * 1000))
            return data
        except Exception as e:      # noqa: BLE001 - classified and retried
            last = e
            run.event("retry", f"   attempt {attempt} failed: {classify(e)}", url=url,
                      attempt=attempt, failure=classify(e),
                      elapsed_ms=round((time.monotonic() - t0) * 1000))
            if attempt < ATTEMPTS:
                time.sleep(2 ** attempt)
    raise last


def kind_of(data):
    head = data[:6]
    if head[:4] == b"PK\x03\x04":
        return "zip"
    if head == b"\xfd7zXZ\x00":
        return "tar.xz"
    if head[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf"):
        return "font"
    return None


def wanted(name, patterns):
    base = os.path.basename(name)
    return any(fnmatch.fnmatch(base.lower(), p.lower()) for p in patterns)


def extract(data, kind, patterns):
    """-> {file name: bytes} for archive members matching the patterns."""
    found = {}
    if kind == "zip":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                if not n.endswith("/") and wanted(n, patterns) and "__MACOSX" not in n:
                    found[os.path.basename(n)] = z.read(n)
    elif kind == "tar.xz":
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as t:
            for m in t.getmembers():
                if m.isfile() and wanted(m.name, patterns):
                    found[os.path.basename(m.name)] = t.extractfile(m).read()
    return found


def install_files(dest, files):
    dest.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        if kind_of(data) != "font":
            raise ValueError(f"{name} is not a font file")
        fd, tmp = tempfile.mkstemp(prefix=f".{name}.", dir=dest)   # dotfile: not registered
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, dest / name)
    return sorted(files)


def act(run, item, manifest, dest):
    """Install one source. -> (ok, detail). Never raises."""
    how = manifest.get("downloads", {}).get(item["source"], {})
    try:
        if item["strategy"] == "brew":
            t0 = time.monotonic()
            r = subprocess.run(["brew", "install", "--cask", item["source"][5:]],
                               capture_output=True, text=True, timeout=900)
            secs = time.monotonic() - t0
            if r.returncode != 0:
                tail = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["no output"]
                return False, f"brew failed after {secs:.0f}s: {tail[0]}"
            return True, f"brew installed in {secs:.0f}s"
        if item["strategy"] == "local":
            src = Path(item["local"])
            files = {f.name: f.read_bytes() for f in src.iterdir()
                     if f.is_file() and wanted(f.name, how.get("files", ["*.ttf", "*.otf"]))}
            if not files:
                return False, f"no matching font files in {src}"
            return True, "copied " + ", ".join(install_files(dest, files))
        if item["strategy"] == "download":
            data = download(run, how["url"])
            digest = hashlib.sha256(data).hexdigest()
            if how.get("sha256") and digest != how["sha256"]:
                return False, f"checksum mismatch: got {digest[:12]}..., want {how['sha256'][:12]}..."
            kind = kind_of(data)
            if kind is None:
                return False, "download is neither a font nor a known archive (an error page?)"
            if kind == "font":
                files = {how.get("save_as") or os.path.basename(how["url"]): data}
            else:
                files = extract(data, kind, how.get("files", ["*.ttf", "*.otf"]))
                if not files:
                    return False, f"archive has none of {', '.join(how.get('files', []))}"
            note = "sha256 ok" if how.get("sha256") else f"sha256 {digest[:12]}... (unpinned)"
            return True, f"{note}; installed " + ", ".join(install_files(dest, files))
    except Exception as e:          # noqa: BLE001 - reported as the failure class
        return False, f"{classify(e)}: {e}"
    return False, f"nothing to do for strategy {item['strategy']}"


# ---------------------------------------------------------------- main

def main():
    args = sys.argv[1:]
    dry, no_brew, as_json = "--dry-run" in args, "--no-brew" in args, "--json" in args
    force = "--all" in args
    dest = Path(args[args.index("--dest") + 1]).expanduser() if "--dest" in args \
        else Path.home() / "Library/Fonts"
    run = Run(as_json)
    manifest = json.loads((HERE / "manifest.json").read_text())
    brew = bool(shutil.which("brew"))
    resolved = registry.resolve(manifest["faces"])
    items = plan(manifest, resolved, brew, no_brew, force)

    run.event("plan", f"== Fonts: plan ({'Homebrew' if brew and not no_brew else 'no Homebrew: direct downloads'}) ==",
              brew=brew, no_brew=no_brew, dest=str(dest), dry_run=dry)
    for it in items:
        run.event("plan.source", f"   {it['strategy']:<11} {it['source']}: {it['detail']}"
                  + (f"  [missing: {', '.join(it['missing'])}]" if it["missing"] else ""), **it)
    if dry:
        run.event("finish", "dry run: nothing changed", dry_run=True,
                  elapsed_ms=round((time.monotonic() - run.start) * 1000))
        return 0

    acted = [it for it in items if it["strategy"] in ("brew", "local", "download")]
    for it in acted:
        run.event("install", f"== {it['source']} ({it['strategy']}) ==",
                  source=it["source"], strategy=it["strategy"])
        ok, detail = act(run, it, manifest, dest)
        it["result"] = "installed" if ok else "failed"
        it["result_detail"] = detail
        run.event("installed" if ok else "failed", f"   {'ok' if ok else 'FAILED'}: {detail}",
                  source=it["source"], detail=detail)

    # Check: wait briefly for macOS to register what was just copied.
    want = sorted({f for it in acted for f in it["missing"]})
    after = registry.resolve(want) if want else {}
    deadline = time.monotonic() + REGISTER_GRACE
    while after is not None and any(not after.get(f) for f in want) and time.monotonic() < deadline:
        time.sleep(1)
        after = registry.resolve(want)
    still = sorted(f for f in want if after is not None and not after.get(f))

    failed = [it for it in acted if it.get("result") == "failed"]
    warned = [it for it in items if it["strategy"] in ("fallback", "unavailable")]
    for it in warned:
        run.event("warn", f"   WARN {it['source']}: {it['detail']}; "
                  f"affected: {', '.join(it['missing'])}", source=it["source"],
                  detail=it["detail"], faces=it["missing"])
    for f in still:
        run.event("unregistered", f"   FAIL {f}: installed but macOS has not registered it",
                  face=f)
    counts = dict(present=sum(it["strategy"] == "present" for it in items),
                  installed=sum(it.get("result") == "installed" for it in acted),
                  failed=len(failed), warned=len(warned), unregistered=len(still))
    run.event("finish", f"\n{counts['present']} sources present, {counts['installed']} installed, "
              f"{counts['failed']} failed, {counts['warned']} warnings, "
              f"{counts['unregistered']} not registered",
              elapsed_ms=round((time.monotonic() - run.start) * 1000), **counts)
    return 1 if failed or still else 0


if __name__ == "__main__":
    sys.exit(main())
