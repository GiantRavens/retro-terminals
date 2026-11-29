#!/usr/bin/env bash
# install-fonts.sh — install the fonts the profiles name into ~/Library/Fonts.
#
# The work is done by fonts/install-fonts.py, driven by fonts/manifest.json:
# it plans every font, installs what is missing (Homebrew when present,
# otherwise each cask's pinned URL and SHA-256), then checks each one the way
# iTerm2 looks fonts up. Every skip or failure is reported with its reason.
#
#   ./fonts/install-fonts.sh             # install what is missing
#   ./fonts/install-fonts.sh --dry-run   # plan only; changes nothing
#   ./fonts/install-fonts.sh --no-brew   # direct downloads even with Homebrew
#
# Kept as a shell entry point because install.sh and the docs call it by name.
set -euo pipefail
exec python3 "$(dirname "$0")/install-fonts.py" "$@"
