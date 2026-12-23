# Guide — demos, install detail, boot system, customization

The short version lives in the [README](README.md); machine lists in
[MACHINES.md](MACHINES.md); Ghostty depth in [GHOSTTY.md](GHOSTTY.md).

## Live demo & tours

To tour the profiles as real terminal windows instead of browser previews:

```bash
tools/retro-demo                         # detect iTerm2 / Ghostty and ask
tools/retro-demo --terminal ghostty      # force one backend
tools/retro-demo --group sci-fi          # tour one collection
tools/retro-demo --delay 8 --shuffle     # unattended slideshow
tools/retro-demo --group retro --limit 3 # a short sampler
tools/retro-demo --manifest              # inspect the launch plan only
```

```bash
tools/retro-random                     # any of the 47
tools/retro-random --group sci-fi      # one pack
tools/retro-random --terminal ghostty  # Ghostty instead of iTerm2
retro launch [group]                   # the same thing from the shell
```

**Random default, not random window.** `tools/retro-default` rolls a machine
and makes it the terminal's *default* profile, so plain ⌘N and every window at
launch wears it, until the next roll:

```bash
tools/retro-default                     # roll now: Ghostty + iTerm2
tools/retro-default --group corpo       # one pack; --terminal ghostty for one app
tools/retro-default --print             # see the roll, change nothing
tools/retro-default --install-login     # LaunchAgent: re-roll at every login/reboot
tools/retro-default --uninstall-login
```

Ghostty gets a fenced `config-file = retro/<slug>` block in
`~/.config/ghostty/config` (your other lines survive; ⌘⇧, to reload). iTerm2
gets its `Default Bookmark Guid` pref, read at next launch. It never re-rolls
the machine already worn.

`retro random` repaints the window you are already in
(palette, prompt, banner) and cannot carry a font, because the cell grid is
fixed when a window is created and no escape sequence changes it. `retro
launch` / `retro-random` create the window instead, so the machine arrives
whole. Or wire it into iTerm2 itself:

```bash
integration/iterm2/install.sh                  # menu entry only
integration/iterm2/install.sh --autolaunch     # menu entry + a random machine at every iTerm2 start
```

That adds **Scripts ▸ Random Retro Terminal** to the menu bar and fires one at
every iTerm2 launch. The installer asks iTerm2 where its scripts folder *is*
(`CustomScriptsFolder`) rather than assuming the documented default — a custom
folder is set in a pref key, not on disk, so installing to the default when one
is set fails silently: the file compiles, runs by hand, and is never read.

The controller opens one disposable window at a time. Press Enter in the
controller to close that exact window and advance (`b` goes back, `q` quits).
It tracks iTerm2 by window ID and Ghostty by spawned process, so existing user
windows are never closed. Ghostty requires generated configs from
`python3 build_ghostty.py`; iTerm2 requires the profiles from `./install.sh`.
Demo Ghostty instances are pinned to an 80×25 grid and opt out of macOS window
restoration, preventing font-specific profiles from inheriting oversized state.

## Install (build them into your iTerm2)

```bash
tools/retro-preflight     # check this Mac first: read-only, under a second
./install.sh              # fetch fonts + build all profiles into iTerm2
./install.sh --no-fonts   # profiles only (fonts already present)
```

`retro-preflight` reports what an install would do and what would go wrong,
without changing anything: missing apps and tools, profile GUID clashes (with
stray files in DynamicProfiles, which iTerm2 loads whatever their name, or with
profiles saved in iTerm2's settings), each font checked the way iTerm2 looks it
up, your `fonts.local` overrides, and the folders an install writes to. It ends
with a prediction, for example how many profiles would fall back to a
substitute font. `--json` emits one event per line for other tools. Exit 1
means a blocking problem.

`install.sh` runs the preflight itself and stops on a blocking problem. It then
builds the profiles into a staging folder
(`~/Library/Application Support/retro-terminals/staging.*`), checks the staged
build with `tools/retro-preflight --staged DIR` (the four files, the expected
profiles and GUIDs, no duplicates, no clash with other files in
DynamicProfiles), and only then moves the files into iTerm2's live folder. If
either check fails, your installed profiles are left exactly as they were, and
the staging folder is kept so you can see what went wrong. To build somewhere
else yourself: `python3 build_profiles.py --dest DIR`.

Every font the profiles name must be listed, with where to get it, in
`fonts/manifest.json`; a test fails if a profile names a font that isn't.

Under the hood the profiles are built by one script:

```bash
python3 build_profiles.py
```

It writes four JSON files into `~/Library/Application Support/iTerm2/DynamicProfiles/`,
which iTerm2 **watches and hot-loads live** — no restart. Re-run it any time you
edit a palette; open tabs restyle within a second. Then in iTerm2 press **⌘O** and
filter by tag (`retro` / `sci-fi` / `aesthetic` / `corpo` / `design`).

## Visual gallery & CRT playground

- **Gallery** — every profile rendered in its real font:
  <https://giantravens.github.io/retro-terminals/>
- **CRT playground** — a WebGL curved-glass shader (the effect iTerm can't do
  natively): <https://giantravens.github.io/retro-terminals/crt-playground.html>

## How it works

`build_profiles.py` holds a compact `PROFILES` spec — each machine is a set of
`#RRGGBB` hex colors plus a few settings (font, cursor, blink, glow). The script
compiles that into iTerm2's verbose float-based JSON and writes it to:

```
~/Library/Application Support/iTerm2/DynamicProfiles/retro-terminals.json
```

iTerm2 **watches that folder and hot-loads changes live** — no restart, no
manual import. The profiles appear in the profile switcher (`⌘⇧O`) tagged
`retro`.

GUIDs are derived deterministically from each profile name (`uuid5`), so
re-running the script **updates profiles in place** instead of creating
duplicates. Never hand-edit a `Guid`; in iTerm2 it's the profile's identity.

## Using a profile

- Browse: **Profiles** menu, or `⌘⇧O` and filter by `retro`.
- New tab in a profile: **Profiles ▸ Retro · …**.
- Make one your default: iTerm2 ▸ Settings ▸ Profiles ▸ select ▸ **Other Actions ▸ Set as Default**.

## Tweaking

Edit the hex values in `build_profiles.py`, then:

```bash
python3 build_profiles.py
```

The open tabs restyle within a second. Useful knobs per machine:

- `cursor_type`: `UNDERLINE` / `VBAR` / `BOX`
- `blink`: blinking cursor
- `aa`: anti-aliasing — **False** keeps bitmap fonts (C64, Terminus, Glass TTY,
  3270, Departure) crisp; **True** for outline fonts (Courier, Menlo)
- `transparency`, `blur`, `blur_radius`: the CRT glow approximation
- `min_contrast`: floor on text/background contrast (bump for readability)
- `vspacing` / `hspacing`: line/char spacing. `vspacing` multiplies a per-font
  baseline (`FONT_LEADING`) that already compensates for the zero-leading
  character-ROM fonts — so `1.05` always means "5% extra," whatever the font
  (a hair of it fakes scanline gaps)
- `symbols`: Nerd Font fallback for non-ASCII (file icons in Neo-tree, lualine,
  any TUI, and the braille dots in the banners). On by default; the builder
  sizes JetBrains Mono Nerd Font Mono to the machine font's measured cell width
  (`FONT_CELL_EM`) so each icon or braille cell stays inside one cell

Everything about a machine's boot is plain-text data you can edit:

| File | What it is |
|---|---|
| `banners/<key>.txt` | the big ASCII art + its colors (`#:` header: `bg`, `base`, `frame`, `paint <hex> <glyphs>`, `line <n> <hex>` for stripes, `title <text>` for the fallback plate) |
| `banners/<key>.small.txt` | optional compact art, drawn when the window is too short for the full banner (same format) |
| `banners/<key>.boot` | the typed chatter (`#: cps <n>`, then lines; `@sleep`, `@bell`, `@art`, `@print` directives; legacy sound metadata is ignored) |
| `~/.config/retro-terminals/banners/<key>.txt` | **your art override** — wins over the shipped file |
| `~/.config/retro-terminals/boot/<key>.boot` | **your chatter override** |
| `~/.config/retro-terminals/boot/<key>.sh` | full takeover: your script replaces the whole presentation |
| `~/.config/retro-terminals/fonts.local` | **your font override** — repoint any machine at a face you own |

**Short windows.** Art taller than the window would scroll its own top off, so
`retro-banner` measures the window first. If the full art doesn't fit with a
line to spare, it draws `<key>.small.txt` if there is one, otherwise a
one-line title plate in the banner's colors. `RETRO_BANNER_ROWS=<n>` overrides
the measured height; `RETRO_BANNER_ROWS=0` always draws the full art. The
shipped compact banners are built by `tools/banner-shrink` (see below).

**Banner background.** A banner's `#: bg` line names the color of the band
behind the art. A terminal draws a painted cell as a solid color, so on a theme
with a translucent or blurred background the band would show as a darker slab.
To avoid that, `retro-banner` leaves the band unpainted when the window is
already wearing the banner's own theme: it compares `#: bg` with the theme
background of the machine named in `RETRO_MACHINE`, and if they are equal the
art sits directly on the window. In any other window the band is painted, so a
pale banner stays readable on a dark screen. Output that is piped or captured
is always painted. `RETRO_BANNER_BG=paint` or `inherit` (or `--bg=`) forces
one or the other. A banner whose band is meant to differ from its theme, such
as the Nostromo's red plate, is always painted.

**Banner-art generators.** Two tools produce banner-ready glyph art:

```bash
# any image -> bare glyphs (no ANSI), ready to paste under #: directives
tools/image-to-ascii.py logo.png --mode braille --plain --trim -w 44
tools/image-to-ascii.py logo.png --mode braille --plain --invert -t 72   # light-on-dark source
tools/image-to-ascii.py photo.png --mode ansi --tint 0,220,255           # standalone colored art

# parametric atom diagram (atompunk) - geometry as tunable numbers
tools/atom-diagram.py

# compact <key>.small.txt versions for short windows, from recipes
tools/banner-shrink                # plan all; writes nothing
tools/banner-shrink roci --show    # plan one and print it
tools/banner-shrink --write        # write every compact banner that fits

# the Designers splashes: drawings in braille dots, from shapes and set type
uv run --with pillow tools/dot-splash.py            # all four
uv run --with pillow tools/dot-splash.py taliesin   # one

# check what the renderer actually paints, as a PNG (no terminal or font)
RETRO_BANNER_ROWS=25 tools/retro-banner roci | tools/ansi-preview roci.png
```

`dot-splash.py` draws a splash the way you would on paper: discs, rules and a
wordmark placed in braille dots (dots are square, so a circle comes out
round), then coloured. Colour usually follows the character, through `#: paint`
lines, but a red circle and dark letters can both use the same full braille
cell, so the splashes colour by area instead: `#: box 1-6 4-15 C81D02` paints
lines 1 to 6, columns 4 to 15, in that red. A box wins over `#: line`, and a
line wins over `#: paint`. For pictures made of solid squares instead of dots,
`#: block C81D02 @` prints every `@` as a solid cell of that colour.

In iTerm2 the dots come from the profile's non-ASCII font, JetBrains Mono Nerd
Font Mono, because no machine font has braille. If yours shows the dots small
and far apart, that font is missing: run `retro update`. For a coarser,
solid look made of block characters instead of dots, set
`RETRO_BANNER_BRAILLE=blocks`.

`banner-shrink` reads `banners/small-recipes.json`: per machine, which lines
of the full banner to keep and which braille lines to resample, and by how
much. Colors carry over from the full banner. After editing a full banner or a
recipe, run `--write`; a test fails if a compact banner no longer matches its
recipe. To hand-draw a compact banner instead, remove its recipe entry.

`image-to-ascii.py` samples an image through ImageMagick (`brew install
imagemagick`); braille mode packs 2x4 square subpixels per cell, the smoothest
of its four modes. `--plain` emits bare glyphs so `retro-banner` keeps doing
the painting; `--invert` flips ink polarity for light-on-dark sources; `-t`
sets the luminance cutoff (e.g. keep a logo's yellow but drop its gray).
`atom-diagram.py` renders the atompunk orbital diagram from ellipse equations
instead of pixels — orbits in braille, nucleus as `▓` and electrons as `●` so
glyph-keyed paint rules can color them independently. The winged-W in
`mother`/`muthur` and the atom in `atompunk` came from these.

**Sound.** Boot presentations are intentionally silent. Legacy `#: sound` and
`@bell` directives remain accepted as no-ops so existing chatter overrides do
not break; sound design can return later as an intentional, opt-in system.

Knobs (env, all optional):

| Toggle | Effect |
|---|---|
| `RETRO_BOOT=0` | skip the whole presentation, straight to the shell |
| `RETRO_BOOT_WAIT=1` | hold on a blinking `▸ PRESS ENTER ▸` gate after the art (default: a short beat, then straight on) |
| `RETRO_BOOT_CPS=n` | typing speed override |
| `RETRO_BOOT_THROTTLE=120` | within N seconds of the last boot of the same machine (split pane, rapid new tab) show the **quick** version — instant art, no typing, no gate. `0` = full ceremony every time |

## Matching prompts — the `retro` command

Because this box runs **tmux + starship**, a prompt set at profile-open gets
overwritten by starship's `precmd` hook, and `ITERM_PROFILE` is stale inside
tmux. So prompts are a command you run, not per-profile magic:

```bash
source /path/to/retro-terminals/retro-prompts.zsh   # once (or add to ~/.zshrc)
retro c64      # READY.        retro amiga   # 1>
retro dos      # C:\>          retro irix    # indy 1%
retro apple2   # ]             retro off     # back to starship
retro          # list them
```

`retro` removes starship's hook while active and restores it on `retro off`, so
it works in any shell, in or out of tmux.

## Scanline bezel (real iTerm2)

The five "tube" profiles — Green, Amber, Apple II, C64, BBC — carry
`crt-bezel.png`, a mostly-transparent scanline + vignette overlay drawn behind
the text. Tune its strength per profile with **Settings ▸ Profiles ▸ Window ▸
Background image ▸ Blend** (the generator sets `Blend` to `0.47`). Regenerate the
overlay itself with ImageMagick if you want it heavier/finer — the two `magick`
lines are in the project history. This nudges real iTerm toward the browser
playground's look; it's texture, not the full curved-glass shader.

## Ghostty — the real CRT shader

> **Runbook:** [`GHOSTTY.md`](GHOSTTY.md) — build, launch, tune, publish, and the
> tmux opt-in, command-first in one place.

iTerm2 has no shader pipeline, so its "CRT" is the bezel PNG plus blur. Ghostty
renders on the GPU and takes a **custom GLSL shader**, so the same palettes get
actual curved glass. `build_ghostty.py` imports the `PROFILES` spec from
`build_profiles.py` and compiles it into `~/.config/ghostty/`:

```bash
python3 build_ghostty.py            # write into ~/.config/ghostty
python3 build_ghostty.py --stdout   # preview one config, write nothing
python3 build_ghostty.py --dest DIR # write somewhere else
```

It emits:

- `themes/<slug>` — colors only. Drop into an existing setup with
  `theme = <slug>` in your config, or browse with `ghostty +list-themes`.
- `retro/<slug>` — a fully self-contained config (colors + font + window +
  shader). Launch a styled window:
  `ghostty --config-file=~/.config/ghostty/retro/<slug>`.
- `shaders/crt.glsl` — the CRT fragment shader (`shaders/crt.glsl` in this
  repo), attached to the same 21 "tube" machines that got the iTerm2 bezel.
- `retro/aliases.sh` — a `ghostty-<name>` launcher per profile, cross-platform
  (macOS `open`, Linux/BSD `ghostty`; picked at runtime via `uname`). `source`
  it from your `~/.zshrc`.

```bash
brew install --cask ghostty        # if you don't have it yet
source ~/.config/ghostty/retro/aliases.sh
ghostty-mu-th-ur-6000-crt          # MOTHER, on curved glass
```

Tweak the shader constants (`CURVATURE`, `SCANLINE`, `BLOOM`, `FLICKER`, …) at
the top of `shaders/crt.glsl` — Ghostty hot-reloads shaders when the window
regains focus.

**Mapping caveats** (where the two backends can't be identical):

- Transparency is inverted (iTerm2 `0` = opaque; Ghostty `background-opacity 1`
  = opaque) — the builder handles it.
- iTerm2's blur *radius* has no Ghostty analog → `background-blur = true`.
- Bitmap/pixel fonts render soft: Ghostty has no "anti-aliasing off" toggle, so
  C64 / Terminus / Glass TTY / 3270 / Departure lose the crisp-pixel look.
- Minimum Contrast, Bright-Bold, Link Color: no clean Ghostty equivalent →
  dropped. (Boot banners DO carry over — the `ghostty-*` launchers stash the
  machine key and the shell runs the same `tools/retro-boot` presentation.)
- `bold-color` needs Ghostty ≥ 1.1; older builds log "unknown field" and skip it.

iTerm2 stays the recommended daily driver (scrollback + logging). Ghostty is the
"fun" terminal you open when you want the real tube.

## Ghostty Studio — browse, tune, publish

`ghostty-studio.html` is a self-contained page that closes the loop: **browse**
all 47 palettes, **tune** the CRT live, and **publish** the result straight back
into `~/.config/ghostty`.

```bash
python3 build_ghostty.py --studio    # regenerate the page from the SPEC
open ghostty-studio.html
```

- **Browse** — every machine, grouped by pack, with a live terminal preview in
  its real font and palette. Tube machines are tagged `CRT`.
- **Tune** — nine dials that *are* the constants in `shaders/crt.glsl`
  (curvature, scanlines, aperture grille, aberration, bloom, flicker,
  brightness, bezel inset, corner radius), plus a per-profile **screen padding**
  dial. The preview runs the identical WebGL math, so what you see is what
  Ghostty draws. Toggle **CRT** on any profile to preview/publish the shader.
- **Publish** — copy the **publish command** and paste it in your terminal. It
  writes `retro/<slug>` (and the shared `crt.glsl` if CRT is on) and **opens a
  new window wearing the profile**. A running window keeps the look it was
  launched with, so publishing hands you a fresh one rather than repainting it.
  Nothing is written until you paste — the browser can't touch your files, so
  the tool hands you a shell command instead.

Single-sourced like everything else: the page is filled from `build_profiles.py`
via `tools/studio-template.html`, so it never drifts from the palettes. Edit a
color, re-run `--studio`, reload the page. The CRT dials tune the *shared*
`crt.glsl` — one shader for all tubes — so publishing it updates every tube;
`screen padding` is per-profile and rewrites that profile's `window-padding`.

## Following the theme — starship, tmux, nvim

ANSI palette slots **0–15 follow the active profile; the 256-cube (16–255) and
`#hex` are fixed**. So anything drawn with a slot 0–15 (or an ANSI *name* like
`green`) re-colors automatically when you switch profiles — the same trick that
makes the whole palette swap live. A program can't know *which* named profile is
active, but it doesn't need to: draw from slots and it wears whatever the window
is using.

> Paths below use `/path/to/retro-terminals` — substitute wherever you cloned
> this repo.

- **Starship already follows.** `starship.toml` styles with `green` / `yellow`
  / `cyan` / `purple` — ANSI names → slots 2/3/6/5. Open any profile and the
  prompt is already wearing its colors. (Monochrome tubes render a monochrome
  prompt — authentic.)
- **tmux doesn't, by default.** The stock airline footer pins `colour236` /
  `colour31` / `colour214` (all ≥ 16, fixed), so it looks identical everywhere.
  `integration/tmux-retro-status.conf` redraws the whole tmux surface — status
  bar, window tabs, pane borders, copy mode and clock — from slots 0–15, so it
  tracks the profile. Enable by sourcing it *after* your own status block:

  ```bash
  source-file /path/to/retro-terminals/integration/tmux-retro-status.conf
  ```

  On a multi-machine setup, put that line in a non-synced machine-local include
  (many configs already source `~/.tmux.conf.local` at the end), then
  `tmux source-file ~/.tmux.conf`. Delete the line to revert. In Ghostty the
  same file works — the CRT shader tints the footer along with everything else.
- **nvim doesn't either** — modern colorschemes set `termguicolors` and bake
  24-bit hex, bypassing the ANSI palette entirely. `integration/nvim` is a tiny
  plugin — a `retro-ansi` colorscheme (turns `termguicolors` off, paints every
  highlight group from slots 0–15) plus a **`:Retro`** command. The editor then
  wears whichever profile the window has (green-phosphor window → monochrome-
  green nvim; C64 → C64):

  ![nvim wearing retro-ansi in a green-phosphor Ghostty tube](assets/nvim-retro-ansi.png)

  Point your runtimepath at it — with lazy.nvim:

  ```lua
  { dir = vim.fn.expand("/path/to/retro-terminals/integration/nvim"),
    name = "retro-ansi", lazy = false, priority = 900 }
  ```

  or without a plugin manager:

  ```lua
  local d = vim.fn.expand("/path/to/retro-terminals/integration/nvim")
  vim.opt.rtp:append(d)                     -- expose colors/retro-ansi.lua
  vim.cmd.source(d .. "/plugin/retro.lua")  -- define :Retro
  ```

  That is all the setup. When you start nvim in a window that is wearing one of
  the machines, it switches to `retro-ansi` by itself; in any other window it
  keeps your own scheme. **`:Retro`** switches back and forth by hand: it saves
  your current scheme, switches to `retro-ansi`, and `:Retro` again restores
  exactly what you had.

  How nvim knows the window is wearing a machine: every profile sets
  `RETRO_MACHINE` to the machine's name, and nvim reads it. A window recoloured
  with `retro <machine>` has no such name, so nvim also asks the terminal for its
  background colour and looks it up among the machines' backgrounds. It does not
  trust pure black or pure white for this, because several machines and most
  ordinary terminals share them. Inside tmux, the name reaches nvim only if
  tmux passes it on; `tmux-retro-status.conf` above does that for each new
  session. To turn the automatic switch off, set `RETRO_NVIM_AUTO=0`, or
  `vim.g.retro_auto = false` before the plugin loads.

  **File icons** (Neo-tree, devicons) work out of the box: the retro fonts are
  character-ROM conversions with no icon glyphs, so every iTerm2 profile carries
  a Nerd Font fallback for non-ASCII, sized to the machine font's cell
  width (Ghostty ships its own fallback natively). Prefer a terminal that never
  drew a folder in its life? `require("retro.icons").neotree` is an opt-in
  Neo-tree opts fragment with pure-ASCII `+`/`-` folders and single-letter git
  symbols — usage in `integration/nvim/lua/retro/icons.lua`.

## iTerm2 profile show

**Retro Theme Show** browses all profiles installed in iTerm2, starting with the
current default and advancing every five seconds. Each preview uses the real
profile's font, colors, cursor, and chrome in a dedicated window. It shows:

- The machine's colored splash art, rendered by `tools/retro-banner`, including
  overrides in `~/.config/retro-terminals/banners/`. Unmapped custom profiles
  show a fallback message.
- The configured font name and size, plus the non-ASCII fallback when enabled.
- Regular, bold, italic, and bold italic samples, with the profile's bold/italic
  settings listed. Samples show how iTerm2 renders those styles; they do not
  claim that a separate font face is installed.
- All 16 ANSI colors as labeled normal and bright chips.

### Install and launch

First install profiles with `./install.sh`. Enable the Python API in iTerm2's
**Settings > General > Magic**, and ensure iTerm2's Python scripting runtime is
installed. Then run:

```sh
python3 integration/iterm2/install-themeshow.py
```

This optional installer adds **Retro Theme Show.py** to iTerm2's configured
Scripts directory and its `AutoLaunch` subdirectory. It checks the existing API
setting without changing it. Restart iTerm2 to refresh the Scripts menu;
afterward the show runs at application startup and can also be opened from
**Scripts > Retro Theme Show**. The regular `./install.sh` does not install the
show. The wrappers reference this checkout, so rerun the installer after moving
it. Ordinary tool updates take effect when you close and reopen the show.

### Controls

| Key | Action |
|---|---|
| Left/right or h/l | Previous/next profile; pause playback |
| Space | Pause/resume five-second playback |
| Up/down or k/j | Scroll tall splash art |
| Enter | Save the displayed profile as default and open a shell using it |
| q or Escape | Cancel without changing the default |
| Close preview window | Cancel without changing the default |

Confirmation uses iTerm2's `async_make_default` API and reads the default GUID
back to verify the save. Existing shells are left alone. The preview repaints
only when its content or size changes, sends each frame as one synchronized
update, and redraws after resize events. Splash scrolling resets on profile
changes; narrow windows clip content to their width.

### Startup migration and rollback

The installer preserves the old random AutoLaunch script as
`retro-random.scpt.disabled` in `~/Library/Application Support/retro-terminals/backups/`,
outside every folder iTerm2 or launchd scans.
The manual **Random Retro Terminal** menu entry remains available. Avoid
rerunning `integration/iterm2/install.sh --autolaunch` alongside the show,
since that reinstalls the random startup window.

If this checkout's `retro-default` login LaunchAgent targets both terminals,
the installer changes it to `--terminal ghostty` so login cannot overwrite your
chosen iTerm2 default. Its original plist is backed up to the same backups folder as
`com.giantravens.retro-default.plist.before-themeshow`; Ghostty continues rolling
at the next login. Do not reinstall a login randomizer targeting iTerm2 if you
want your choice to persist.

To disable startup, move `AutoLaunch/Retro Theme Show.py` out of `AutoLaunch`.
To remove both entry points, remove that wrapper and the top-level
`Retro Theme Show.py`. To restore random startup, move
`retro-random.scpt.disabled` from the backups folder to `AutoLaunch/retro-random.scpt`.
These changes do not undo the selected default profile.

JSON events in iTerm2's Script Console include the input manifest, profile
previews, verified default, completion, and classified errors. If a running
show predates the flicker or resize fixes, close it and reopen from Scripts.

## Window titles

**iTerm2** profiles use **Profile & Session Name** (`Title Components = 64`),
so the machine identity remains visible alongside titles supplied by tmux or
the shell. Equal profile/session names are displayed once; iTerm2 chooses the
ordering and separator. The shared tmux integration supplies `tmux - SESSION`
using `set-titles on` and `set-titles-string 'tmux - #S'`.

For existing profiles, migrate only title settings (preserving other settings
and backing up each JSON file) with:

```sh
python3 integration/iterm2/update-titles.py
```

Ensure `~/.tmux.conf` sources
`integration/tmux-retro-status.conf` from this checkout; that makes new servers
load the title settings as well as the theme-following status bar. For an
already-running server, source the updated config or run:

```sh
tmux set-option -g set-titles on
tmux set-option -g set-titles-string 'tmux - #S'
```

Run those commands on the remote host for a remote tmux server. Attach, session
switches, and renames then update the title. `build_profiles.py --no-titles`
leaves title components to iTerm2 defaults.

**Ghostty** still writes a static `title = <name>` into each generated config,
replacing dynamic directory/command titles. Build with
`python3 build_ghostty.py --no-titles` to allow dynamic titles instead; the
iTerm2 migration does not change Ghostty configs.

## Fonts & provenance

Installed to `~/Library/Fonts` (all free):

- **Glass TTY VT220** — Viacheslav Slavinsky, `sensi.org/~svo/glasstty` (free)
- **C64 Pro Mono** — Style, `style64.org` (free for personal use)
- **Print Char 21** — Kreative Korp, `kreativekorp.com` (Apple ][ system font, free)
- **Bedstead** — bjh21, `bjh21.me.uk/bedstead` (SAA5050 teletext, public domain)
- **Terminus (TTF)** — `brew install --cask font-terminus` (OFL)
- **IBM 3270** — `brew install --cask font-3270` (OFL)
- **Departure Mono** — `brew install --cask font-departure-mono` (OFL)
- **JetBrains Mono Nerd Font Mono** — `brew install --cask font-jetbrains-mono-nerd-font`
  (OFL) — non-ASCII fallback in iTerm2 for icons (nvim devicons etc.) and
  braille, all profiles. It has braille, which no machine font does, so banner
  dots in iTerm2 are drawn one cell wide instead of borrowed small from a system
  font
- **Courier / Menlo** — macOS system fonts
- **Fragment Mono** — Wei Huang, `brew install --cask font-fragment-mono` (OFL);
  the Braun machines. The closest open relative of Akzidenz-Grotesk, the type
  on Braun's products: it is cut from Nimbus Sans, a copy of Helvetica.

**Frank Lloyd Wright's own lettering (optional, Adobe Fonts).** Taliesin and
Coonley Playhouse ship in Convair Mono, which anyone can install. Wright's
alphabets are commercial fonts from P22, and their licence does not allow the
monospace conversion Convair Mono got, so they cannot ship here. If you have
Adobe Creative Cloud, you can use one anyway:

1. Open fonts.adobe.com, find **P22 Eaglefeather** (or **P22 FLW Terracotta**)
   and click Activate. Creative Cloud makes it available to every app.
2. Add lines like these to `~/.config/retro-terminals/fonts.local`:

   ```
   Taliesin          = P22 Eaglefeather, 15
   Coonley Playhouse = P22 Eaglefeather, 15
   ```

3. Run `retro-terminals setup` again (or `python3 build_profiles.py`), then open
   a new window. The family name must match what Font Book shows.

These are proportional fonts, so the terminal centres each letter in a fixed
cell: narrow letters such as `i` sit with space around them. That is the cost
of using the real lettering.

## Notes on fidelity

iTerm2 has no CRT-shader support, so the green/amber tubes approximate the glow
with transparency + Gaussian blur + a brighter bold color and a touch of extra
line spacing. It reads as "phosphor," not as a curved-glass emulator.

For the full curvature/scanline treatment you have two paths off iTerm2: the
**Ghostty port** in this repo (`build_ghostty.py`, real GLSL shader, keeps your
exact palettes) or a dedicated emulator like **cool-retro-term** (the whole app
*is* the CRT). The iTerm2 profiles stay real sessions you can actually work in;
Ghostty is where the tube gets genuinely curved.

---

Now go make your terminal look like it belongs on a starship. `READY.`
 ▮
