# Retro Terminals

**47 retro terminal recreations for iTerm2, Ghostty & nvim.** Real machines
and imagined ones with optional CRT effect in Ghostty, custom fonts, and
logo-to-ASCII conversion tools to build your own variations.

**Test-drive the palettes in the
[Ghostty Studio](https://giantravens.github.io/retro-terminals/ghostty-studio.html)
· see every boot screen in the
[banner gallery](https://giantravens.github.io/retro-terminals/banners.html).**

| | |
|---|---|
| ![Wallace Corporation](assets/banner-wallace.png) | ![Rocinante](assets/banner-roci.png) |
| ![Convair Blueprint](assets/banner-blueprint.png) | ![Convair Whiteprint](assets/banner-whiteprint.png) |

*Wallace Corporation, the Rocinante's nose art, and the two Convair drafting
sheets — every machine boots with a screen like these.*

## The machines

- **`retro`** — Paper Teletype, CRT Green Phosphor, CRT Amber Phosphor, Linux Console, SunOS cmdtool, IRIX wsh, Commodore 64, MS-DOS Editor, Amiga Workbench, NeXTSTEP, OpenStep, Apple II, ZX Spectrum, Atari 8-bit, BBC Micro Mode 7, Plan 9 acme, Convair Blueprint, Convair Whiteprint
- **`sci-fi`** — The Matrix, TRON, Neuromancer, HAL 9000, Fallout Pip-Boy, Cyberpunk 2077, Blade Runner, WOPR, LCARS, Empire, Prime Radiant, Rocinante, MCRN, MU-TH-UR 6000, MU-TH-UR 6000 CRT, Nostromo, Nostromo CRT
- **`aesthetic`** — Outrun, Steampunk, Solarpunk, Dieselpunk, Vaporwave, Atompunk
- **`design`** — Braun ET 66, Braun AB 1, Taliesin, Coonley Playhouse
- **`corpo`** — Weyland-Yutani, Seegson APOLLO, Tyrell Corporation, Wallace Corporation, Voight-Kampff, Severance Lumon

Palette swatches, fonts, and which machines boot with logo art:
[MACHINES.md](MACHINES.md).

## Quick start

Retro Terminals lives in one folder on your computer, and your terminals are
set up from that folder. You can get the folder with Homebrew or with git.
Either way, one command then sets up every terminal it finds: iTerm2, Ghostty
or both.

**On a Mac with Homebrew** (the simplest way):

```bash
brew install giantravens/tap/retro-terminals
retro-terminals setup
```

**With git**, on a Mac or on Linux:

```bash
git clone https://github.com/GiantRavens/retro-terminals.git
cd retro-terminals
tools/retro-terminals setup
```

Setup installs the fonts, builds the profiles, and adds a few lines to
`~/.zshrc` so the `retro` command works in your shell. On Linux it sets up
Ghostty and the shell prompts; the iTerm2 profiles are for macOS only. Open a
new terminal window when it finishes, then try:

```bash
retro c64          # wear one machine in this window
retro random       # or one at random
retro-demo         # tour them as real terminal windows
```

In iTerm2, press **⌘O** and filter by pack (`retro` / `sci-fi` /
`aesthetic` / `corpo`). From a git copy, these do more:

```bash
tools/retro-preflight        # check this Mac first; changes nothing
tools/retro-default          # make a random one the DEFAULT profile (⌘N)
tools/retro-default --install-login --terminal ghostty  # optional Ghostty login roll
```

`./install.sh` and `python3 build_ghostty.py` still work on their own, if you
want to build only one terminal's profiles.

## Updating

```bash
retro update
```

This brings your copy up to the latest version. It runs `brew upgrade` or
`git pull` for you, whichever way you installed. It then rebuilds the iTerm2
profiles or the Ghostty themes only if the update changed them, and it says
why it rebuilt each one. Some changes, such as a fix to a boot banner, need no
rebuild at all. Open a new terminal window afterward, because a window that is
already open keeps the version it started with.

`retro version` shows which version you have and how it was installed.
[CHANGELOG.md](CHANGELOG.md) describes what changed in each version and why.

## Choose your iTerm2 default visually

**Retro Theme Show** cycles through installed profiles in a real preview window:
colored splash art, font name and size, regular/bold/italic samples, and all
16 labeled ANSI color chips. It runs at iTerm2 startup or from
**Scripts > Retro Theme Show**.

After installing profiles, enable iTerm2's Python API under
**Settings > General > Magic** and install its Python scripting runtime, then:

```sh
python3 integration/iterm2/install-themeshow.py
```

Restart iTerm2 once to refresh the Scripts menu. **Left/right** browses and
pauses, **Space** toggles playback, **up/down** scrolls splash art, and **Enter**
saves the displayed profile as the default and opens a shell. **q/Escape**
cancels without changing the default. Updates redraw only when needed and
handle window resizing.

The installer replaces random startup with the show and prevents this
checkout's existing login randomizer from overwriting the iTerm2 selection.
See the [profile-show guide](GUIDE.md#iterm2-profile-show) for backups, rollback,
custom banners, font-style behavior, and troubleshooting.

iTerm2 titles now show **profile and session**, with the shared tmux integration
supplying `tmux - SESSION`. See [window titles](GUIDE.md#window-titles) for the
existing-profile migration and remote tmux setup.

## Go deeper

- **[GUIDE.md](GUIDE.md)** — tours and integrations, how the build works,
  tweaking palettes, the boot-banner system and its logo-art generators,
  prompts, bezels, fonts and provenance
- **[GHOSTTY.md](GHOSTTY.md)** — the GPU CRT shader, per-machine configs,
  live recolor
- **[Profile gallery](https://giantravens.github.io/retro-terminals/)** and
  **[CRT playground](https://giantravens.github.io/retro-terminals/crt-playground.html)**
  on the live site

Fonts are fetched by `./install.sh`; OFL/public-domain faces are embedded in
the web gallery, the rest need a local install (provenance in GUIDE.md).
MIT licensed.
