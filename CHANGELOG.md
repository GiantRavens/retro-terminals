# Changelog

This file records changes to retro-terminals that you would notice when using
it, newest first. Each release has a version number, such as 1.0.0, and the
date it was published. `retro version` shows which version you have. The full
history of every change is in the git log; this file explains the ones that
matter and why they were made.

Version numbers follow a common convention. The last number rises for fixes,
the middle number for new features, and the first number for changes that
need you to do something by hand when you update.

## Unreleased

### Dot pictures look right in iTerm2

The dot pictures that open many machines, such as NeXT, Rocinante and the four
Designers machines, now look as fine and even in iTerm2 as they do in Ghostty.
Before, iTerm2 showed them as small, sparse dots with wide gaps between
characters, so the Braun and Wright pictures looked broken apart.

The cause was the font. None of the machine fonts contains the braille
characters these pictures are drawn with, so iTerm2 borrowed them from a
system font at a small size. Each iTerm2 profile now uses JetBrains Mono Nerd
Font Mono for every character its own font lacks. It has the braille
characters and the same file icons as the font it replaces (Symbols Nerd Font
Mono), and it is sized so each character fills one cell.

`retro update` installs the new font for you. With Homebrew alone, it is
`brew install --cask font-jetbrains-mono-nerd-font`. Ghostty draws braille by
itself, so nothing changes there.

## Version 1.1.0, December 19, 2026

### A new Designers pack: Braun and Frank Lloyd Wright

Four new machines take their colours from a designer's own objects. Braun ET 66
is the 1987 calculator by Dieter Rams and Dietrich Lubs: cream legends on the
black body, with the yellow `=` key as the cursor. Braun AB 1 is the white
travel alarm, with a saffron second hand. Taliesin and Coonley Playhouse are
Frank Lloyd Wright: stained oak and lit art glass, then his 1912 playhouse
window of red, blue and green circles on clear glass. Every colour was
measured from photographs of the objects, and MACHINES.md lists the sources.

The Braun machines are set in Fragment Mono, the closest open monospace to
the Akzidenz-Grotesk type Braun printed on its products. Setup installs it.
Wright's own lettering, P22 Eaglefeather, is commercial, so the Wright
machines ship in Convair Mono. If you have Adobe Fonts you can switch them to
Eaglefeather; GUIDE.md shows the one line to add.

To try them, run `retro update`, then pick a profile tagged `design`, or run
`retro et66` in any shell to repaint it.

### Neovim wears the machine by itself

Neovim now switches to the machine's own colors when you start it in a retro
window, so the editor matches the rest of the screen. Before, you had to type
`:Retro` each time. Windows that are not wearing a machine keep your own color
scheme, and `:Retro` still switches back.

It works inside tmux too: the tmux settings that come with retro-terminals now
pass the machine's name through to each new session. If you would rather
choose by hand, set `RETRO_NVIM_AUTO=0`. It needs the `integration/nvim`
folder on Neovim's runtime path, as the guide describes.

### The Designers machines start with a picture

When you open one of the four Designers machines, it now starts with a small,
quiet drawing in fine dots, in the style of the NeXT and Rocinante banners.
Braun ET 66 shows its round keys, with the yellow `=`, beside an ET 66
wordmark. Braun AB 1 shows its dial at ten past ten, with the second hand and
the green alarm hand. Taliesin shows Wright's red square beside a TALIESIN
wordmark, over a band of textile blocks. Coonley Playhouse shows a red circle
beside a COONLEY wordmark, over a line that carries the window's blue and
green balloons. Each fits a standard 80 by 24 window.

If you draw your own banners, two new lines are available in a banner file.
`#: box` colours a rectangle of the art, for dot pictures where two shapes
share the same characters. `#: block` turns a symbol into a solid cell of
colour, for blocky pixel pictures. `tools/retro-banner` explains both, and
`tools/dot-splash.py` draws the four Designers pictures.

### Ghostty Studio shows the Megacorps again

A rebuilt Ghostty Studio page would have left out the Megacorps pack, because
the page still looked for the pack under its old name. It now uses the
current name.

## Version 1.0.2, December 3, 2026

### Setup no longer closes iTerm2

Running `retro-terminals setup` or `./install.sh` from inside an iTerm2 window
closed iTerm2, along with every window in it, and stopped the setup before it
finished. This affected versions 1.0.1 and earlier. If it happened to you,
update and run `retro-terminals setup` again; it is safe to repeat.

The cause was in the last step of the installer, which asks iTerm2 whether it
loaded the new profiles. If iTerm2 is not running, that step starts it in the
background, and quits it again when the check is done. To find out whether
iTerm2 was running, it used a system tool called `pgrep`. On macOS, `pgrep`
leaves out the programs that started it. A command typed in an iTerm2 window
is started by iTerm2, so from there `pgrep` reported that iTerm2 was not
running. The installer then treated the iTerm2 you were using as one it had
started itself, and quit it.

The check now reads the full list of running programs, which has no such
exception. The installer also no longer quits iTerm2 by name. It notes which
copies of iTerm2 are running before it starts one, and afterward it quits only
a copy that was not there before. So even if the check were wrong again, it
could not reach a window you are using.

Earlier testing did not find this because every test started the installer
from outside iTerm2, where `pgrep` answers correctly. A new test recreates the
real situation, a program asking about the program that started it, and
another test fails if any tool here looks up or quits a program by name.

## Version 1.0.1, December 3, 2026

This is the first version you can install with Homebrew.

### Install with Homebrew

On a Mac with Homebrew, Retro Terminals now installs with two commands:

```bash
brew install giantravens/tap/retro-terminals
retro-terminals setup
```

Homebrew is a common tool for installing software on a Mac. The first command
downloads Retro Terminals into Homebrew's own folder. Homebrew may not change
anything in your home folder, so the second command does the per-user part:
it installs the fonts, builds the profiles for each terminal it finds (iTerm2,
Ghostty or both), and adds a few lines to `~/.zshrc` so the `retro` command
works in your shell. Installing with git still works as before.

### `retro` keeps working in open windows after an update

Homebrew keeps each version in its own folder and removes the old one after an
upgrade. The shell used to remember the version folder it was started from, so
after `retro update` the `retro` command failed in windows that were already
open. It now remembers Homebrew's stable folder, which an upgrade keeps in
place. For the same reason, `retro update` now recognizes a Homebrew install
even when it is run from inside a version folder.

## Version 1.0.0, December 3, 2026

This is the first release with a version number. It adds a one-command update,
prepares the tools for a Homebrew install, and fixes how boot banners are
drawn.

### Update with one command

`retro update` brings your copy up to the latest version and rebuilds only
what the update changed. It works the same way whether you installed with
git or with Homebrew: it runs `git pull` or `brew upgrade` for you. It then
rebuilds the iTerm2 profiles or the Ghostty themes only if their inputs
changed, and it says why it rebuilt each one. The same tool is available as
`retro-terminals update`, alongside `retro-terminals setup`, `rebuild` and
`version`.

### The `retro-banner` command works when installed

The installer puts the `retro-banner` command in `~/.local/bin` as a link back
to the project folder. Through that link the command looked for its banners
in the wrong folder and found none, so `retro-banner hal` reported an unknown
machine. It now follows the link and finds them.

### Profiles keep working across Homebrew upgrades

The iTerm2 profiles, the `~/.zshrc` lines and the optional login item all
contain the path to the project folder. Homebrew keeps each version in its own
folder and deletes old ones after an upgrade, so those paths must name the
stable folder Homebrew provides, `/opt/homebrew/opt/retro-terminals`, never
a particular version. The tools that write them now use that stable path,
passed to them as `RETRO_HOME`. A git install is unaffected.

### The README explains how to install and update

The Quick start section now begins by downloading the project, with either
Homebrew or `git clone`; before, it assumed you already had a copy. A new
Updating section explains `retro update`, and what to do on Linux.

### Boot banners sit on the window's own background

Each machine's boot banner is drawn on a band of color, set by the `#: bg`
line at the top of its file in `banners/`. Until now that band was always
painted, which means the banner wrote an explicit background color into every
cell it covered. A terminal draws a painted cell as a solid color. Many of the
machine themes, however, draw their own background slightly translucent and
blurred, and some run it through the CRT shader. So even when the band and the
theme had exactly the same color, the banner appeared as a darker rectangle on
top of the window. MU-TH-UR 6000 CRT showed this clearly: its banner and its
theme are both `#000A00`, and the theme is drawn at 95 percent opacity.

`retro-banner` now leaves the band unpainted when the window is already
wearing the banner's own theme. It learns which machine the window is wearing
from the `RETRO_MACHINE` setting. Every machine's Ghostty configuration
already sets it, and `retro-boot` now sets it for the banner when an iTerm2
profile starts, because the profile is wearing that machine's theme from its
first frame. If that machine's theme background equals
the banner's `#: bg`, the art is drawn directly on the window, so it shares the
window's transparency, blur and shader. In every other case the band is still
painted. This keeps a pale banner readable when it is shown in a dark window,
and it keeps output that is captured by another program unchanged, such as the
theme show, the banner gallery page and image previews. The banner takes up
the same number of rows either way, so fitting it to the window works as
before.

Two settings let you choose for yourself. `RETRO_BANNER_BG=paint` always
paints the band, and `RETRO_BANNER_BG=inherit` never does. The same choice is
available on the command line as `retro-banner --bg=paint` or `--bg=inherit`.

When you change machines in an open window with `retro <machine>` or
`retro random`, the window is repainted to the new machine's colors before its
banner is shown. That presentation now tells the banner which machine the
window is wearing, so the banner sits on the window background there too.

### Weyland-Yutani banner matches its theme

The Weyland-Yutani banner used a band color of `#120E06`, while its theme
background is `#0C0A04`. No reason for the difference was recorded, and
because the two did not match, the banner would have kept its painted band
under the change above. The banner now uses `#0C0A04`, so it sits on the
window background like the others.

The Nostromo banner is the one deliberate exception. Its red band is the
ship's registration plate as it appears on screen in the film, and the
Nostromo themes use a darker background so that ordinary text stays readable.
That banner is always drawn on its red plate.

### A test keeps banners and themes in step

A banner can only sit on the window background if its `#: bg` equals its
theme's background. If the two drift apart later, nothing breaks; the banner
quietly goes back to drawing a solid band. For this reason
`tests/test_banner_envelope.py` now checks every banner against its theme and
fails if any of them differ, unless the difference is listed in the test with
its reason. Nostromo is the only entry on that list. Other new tests cover
when the band is painted and confirm that both ways of drawing produce the
same number of rows.

### The banner gallery page is up to date

`banners.html` is generated from the banner files by
`tools/build-banners-page.py`. The copy in the repository had not been rebuilt
since some banners were redrawn, so it showed older art for a few machines,
including the Commodore 64. It has been rebuilt and now matches the banners
that ship.
