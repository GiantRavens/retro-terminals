#!/usr/bin/env bash
# install.sh — build all profiles into your personal iTerm2 config.
#
# What it does:
#   1. preflight: tools/retro-preflight checks this Mac and changes nothing;
#      a blocking problem (FAIL) stops the install before anything is written
#   2. fetches the free retro fonts into ~/Library/Fonts   (skip: --no-fonts)
#   3. builds the profiles into a staging folder, NOT iTerm2's live folder
#   4. checks the staged build (tools/retro-preflight --staged): 4 files, the
#      expected profiles and GUIDs, no duplicates, no clash with other files
#   5. only then moves the files into
#      ~/Library/Application Support/iTerm2/DynamicProfiles/  (iTerm2 hot-loads them)
#   6. shell setup (tools/retro-shell-setup): a marked, re-runnable block in
#      ~/.zshrc for the prompts + PATH, and ~/.local/bin/retro-* links
#                                                       (skip: --no-shell)
#   7. asks iTerm2 itself whether it loaded every profile
#      (tools/retro-verify-iterm; starts iTerm2 in the background only if it
#      is not running, and quits it again)                 (skip: --no-verify)
#
# AutoLaunch (a random machine at every iTerm2 start) is never installed here;
# opt in with: integration/iterm2/install.sh --autolaunch
#
# If step 1 or 4 fails, iTerm2's profiles are left exactly as they were. The
# staging folder lives in ~/Library/Application Support/retro-terminals/, never
# inside DynamicProfiles: iTerm2 loads every file there, whatever its name.
#
# Usage:  ./install.sh               # everything
#         ./install.sh --no-fonts    # skip fonts (already present)
#         ./install.sh --no-shell    # leave ~/.zshrc and ~/.local/bin alone
#         ./install.sh --no-verify   # skip asking iTerm2
set -euo pipefail
cd "$(dirname "$0")"

FONTS=1 SHELLSETUP=1 VERIFY=1
for arg in "$@"; do
  case "$arg" in
    --no-fonts)  FONTS=0 ;;
    --no-shell)  SHELLSETUP=0 ;;
    --no-verify) VERIFY=0 ;;
    *) echo "install.sh: unknown option $arg (see the header of this file)" >&2; exit 2 ;;
  esac
done

STATE="$HOME/Library/Application Support/retro-terminals"
LIVE="$HOME/Library/Application Support/iTerm2/DynamicProfiles"

# A brand-new Mac has no Python: /usr/bin/python3 is only Apple's stub, and
# running it pops up the "install Command Line Tools" dialog. Everything below
# is Python, so check first and explain (found by tools/macvm on a clean
# macOS 27.2 VM, 2026-11-28; notebook pin #315).
if [[ "$(command -v python3)" == /usr/bin/python3 ]] && ! xcode-select -p >/dev/null 2>&1; then
  cat <<'MSG'
retro-terminals needs Python 3, which a new Mac doesn't have yet: macOS's
python3 is a placeholder until Apple's Command Line Tools are installed.

  1. Run:  xcode-select --install     (a one-time download of a few minutes)
  2. Click Install in the dialog, wait for it to finish
  3. Run ./install.sh again

Nothing was changed.
MSG
  exit 1
fi

echo "== Preflight (read-only) =="
set +e
tools/retro-preflight
preflight=$?
set -e
if [[ $preflight -ne 0 ]]; then
  echo
  if [[ $preflight -eq 1 ]]; then
    echo "Preflight found a blocking problem (FAIL above). Nothing was changed."
  else
    echo "Preflight could not run (exit $preflight). Nothing was changed."
  fi
  exit 1
fi
echo

if [[ $FONTS -eq 1 ]]; then
  echo "== Installing fonts =="
  bash ./fonts/install-fonts.sh
  echo
fi

echo "== Building profiles into a staging folder =="
mkdir -p "$STATE"
STAGE="$(mktemp -d "$STATE/staging.XXXXXX")"
python3 build_profiles.py --dest "$STAGE"
echo

echo "== Checking the staged build =="
if ! tools/retro-preflight --staged "$STAGE"; then
  echo
  echo "The staged build failed its checks; iTerm2's profiles were not touched."
  echo "Staged files kept for inspection: $STAGE"
  exit 1
fi
echo

echo "== Installing into iTerm2 =="
mkdir -p "$LIVE"
# Same volume, so each move is an atomic rename: iTerm2 sees the old file or
# the new one, never a partial write.
for f in "$STAGE"/*.json; do
  mv -f "$f" "$LIVE/"
  echo "   $(basename "$f")"
done
rmdir "$STAGE"
echo

if [[ $SHELLSETUP -eq 1 ]]; then
  tools/retro-shell-setup || echo "   (shell setup reported a problem above; profiles are installed)"
  echo
fi

if [[ $VERIFY -eq 1 ]]; then
  echo "== Asking iTerm2 =="
  tools/retro-verify-iterm || echo "   (iTerm2 check did not pass; see above)"
fi

cat <<'EOF'

Installed. In iTerm2:
  • press  ⌘O  and filter by tag:  retro / sci-fi / aesthetic / corpo / design
  • or Profiles menu -> pick one

Matching shell prompts (READY. / C:\> / MU/TH/UR> ...) are wired into zsh
unless you passed --no-shell: open a new terminal, then try  retro c64

Update later with  retro update . After editing a palette, run
retro-terminals rebuild ; it rebuilds whatever changed and is safe to repeat.
Undo the shell wiring with  tools/retro-shell-setup --remove
EOF
