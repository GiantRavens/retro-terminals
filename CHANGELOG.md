# Changelog

This file records changes to retro-terminals that you would notice when using
it. Entries are grouped by date, newest first. The project has no version
numbers, so each entry is named by the day it was published. The full history
of every change is in the git log; this file explains the ones that matter
and why they were made.

## December 3, 2026

### The README explains how to install and update

The Quick start section now begins by downloading the project with
`git clone`; before, it assumed you already had a copy. A new Updating
section explains that updating means running `git pull` in that copy, then
rebuilding the profiles so that any color or font changes reach iTerm2 and
Ghostty.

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
