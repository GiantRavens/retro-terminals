# Fonts

The profiles reference these fonts. All are free / redistributable. The fonts
themselves are **not** committed to this repo — run `./fonts/install-fonts.sh`
(or `./install.sh`) to fetch them into `~/Library/Fonts`.

| Font | Used by | Source | License |
|---|---|---|---|
| Glass TTY VT220 | CRT green/amber, Matrix, HAL, Pip-Boy, Blade Runner, WY, MOTHER, Tyrell, VK | [sensi.org/~svo/glasstty](https://sensi.org/~svo/glasstty/) | free |
| C64 Pro Mono | Commodore 64 | [style64.org](https://style64.org/c64-truetype) | free (personal) |
| Print Char 21 | Apple II | [kreativekorp.com](https://www.kreativekorp.com/software/fonts/apple2/) | free |
| Bedstead | BBC Micro Mode 7 | [bjh21.me.uk/bedstead](https://bjh21.me.uk/bedstead/) | public domain |
| Terminus (TTF) | Linux Console | `brew install --cask font-terminus` † | OFL |
| IBM 3270 | MS-DOS, WOPR, Dieselpunk | `brew install --cask font-3270` † | OFL |
| Departure Mono | Amiga, ZX*, Atari*, Cyberpunk, Outrun, Vaporwave | `brew install --cask font-departure-mono` † | OFL |
| Martian Mono | Rocinante, MCRN | `brew install --cask font-martian-mono` † | OFL |
| JetBrains Mono Nerd Font Mono | all, in iTerm2 (non-ASCII fallback: braille in the banners, nvim devicons, Neo-tree, any TUI icons) | `brew install --cask font-jetbrains-mono-nerd-font` † | OFL |
| Convair Mono | Convair Blueprint, Convair Whiteprint | [GiantRavens/convair-mono](https://github.com/GiantRavens/convair-mono) — *built*, not fetched from a foundry | OFL |
| Radiant Prime Mono | Empire, Prime Radiant | private local repo (`code/radiant-prime-mono`); no public download yet | OFL |
| Courier / Menlo | Paper, Sun, IRIX, NeXT, OpenStep, Plan 9, Steampunk, Atompunk, Seegson, Wallace | macOS system | — |

† Without Homebrew, the installer downloads the same file the cask uses, from
the cask's pinned URL, and refuses it unless its SHA-256 matches.

\* ZX Spectrum and Atari fall back to Departure Mono — their authentic fonts
aren't freely hosted. The palette carries the identity.

**How the installer works.** `fonts/manifest.json` lists every face the
profiles name and where to get it; a test fails if a profile names a face that
isn't listed. `./fonts/install-fonts.sh` (which runs `fonts/install-fonts.py`)
prints a plan first: for each source, whether its fonts are already
registered and how it will get the rest (Homebrew, a download, a local
checkout). It then installs, and checks every face the way iTerm2 looks fonts
up. Nothing is skipped silently: a system font macOS doesn't register (Courier
on macOS 26) or a private font that isn't on this Mac is reported as a warning
with the profiles it affects. Downloads time out after 30 s and retry three
times; `--json` logs each one with its size, time and checksum.
`--dry-run` shows the plan without changing anything.

Font family names must match exactly in `build_profiles.py` (e.g. `Terminus (TTF)`,
`Glass TTY VT220`), or iTerm2 silently substitutes a default. The non-ASCII
fallback is referenced by its PostScript name, `JetBrainsMonoNFM-Regular`.

**Install before generating profiles.** iTerm2 resolves a dynamic profile's font
when it loads the file and caches the result, so a profile written *before* its
font is installed silently falls back to Menlo and stays there. If a machine
renders in the wrong face, install the font, then re-run `build_profiles.py`.

**iTerm2 and Ghostty disagree about font names.** iTerm2 resolves some faces only
by their PostScript name — its own font picker writes that form back into the
profile — while Ghostty needs the *family* name to find bold and italic members.
`machine(..., iterm_font=...)` overrides just the string iTerm2 reads; the `font`
argument stays the true family, keys the metric tables, and is what Ghostty gets.
Convair Mono needs this (`ConvairMono-Regular` vs `Convair Mono`).
