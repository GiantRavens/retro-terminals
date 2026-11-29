"""Ask macOS whether fonts are registered, the way iTerm2 asks.

iTerm2 resolves a profile's font with NSFont by PostScript name (or a family
it accepts), so a font file sitting in ~/Library/Fonts is not proof: macOS 26
ships Courier.ttc yet does not register Courier. This asks NSFont directly,
through one osascript (JavaScript for Automation) call for any number of
names, in well under a second. Shared by tools/retro-preflight and
fonts/install-fonts.py so both check fonts the same way.
"""
import json
import shutil
import subprocess
import sys

_JS = ('function run(argv){ObjC.import("AppKit"); var o={};'
       'argv.forEach(function(n){var f=$.NSFont.fontWithNameSize(n,12);'
       'o[n]=f.isNil()?null:ObjC.unwrap(f.fontName);}); return JSON.stringify(o);}')


def resolve(names):
    """-> {name: resolved PostScript name, or None if not registered}.

    Returns None (not a dict) when the lookup itself is unavailable: not
    macOS, or osascript missing or failing. Callers must treat that as
    "unknown", never as "missing"."""
    names = list(names)
    if sys.platform != "darwin" or not shutil.which("osascript"):
        return None
    if not names:
        return {}
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", _JS, *names],
                       capture_output=True, text=True, timeout=20)
    return json.loads(r.stdout) if r.returncode == 0 else None
