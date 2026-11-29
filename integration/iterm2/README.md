# iTerm2 integration

Install profiles and fonts from the repository root with `./install.sh` first.
Then choose the startup behavior below. These integrations are macOS-only.

## Retro Theme Show

```sh
python3 integration/iterm2/install-themeshow.py
```

Requires iTerm2's Python API to already be enabled and its Python scripting
runtime installed. Installs Scripts-menu and AutoLaunch wrappers pointing to
`tools/iterm-themeshow`; restart iTerm2 once to refresh the menu. Close and
reopen the show after updating its code.

The preview displays splash art, configured fonts and style samples, and normal
and bright ANSI chips. Left/right browses; Space pauses/resumes; up/down scrolls
art; Enter saves the default; q/Escape cancels. The tool verifies the saved GUID
and opens a shell in the chosen profile. Other sessions remain untouched.

The installer backs up the former random startup launcher outside AutoLaunch.
It also restricts this checkout's existing login randomizer from `both` to
`ghostty`, backing up its plist, so a chosen iTerm2 default survives login.
It does not enable the API or install the runtime for you.

See [the full guide](../../GUIDE.md#iterm2-profile-show) for all controls,
custom banners, telemetry, rollback, and redraw behavior.

## Random startup window (alternative)

```sh
bash integration/iterm2/install.sh                 # install menu entry only
bash integration/iterm2/install.sh --autolaunch    # menu + random startup window
```

This older AppleScript integration invokes `tools/retro-random`. It opens a
random profile without making it the default. AutoLaunch is opt-in: without
`--autolaunch` nothing is added to iTerm2's startup (the old `--no-autolaunch`
flag is still accepted and does nothing). Do not add `--autolaunch` alongside
the show unless you want both startup windows. Installing without it does not
remove an existing AutoLaunch entry.

## Profile and tmux titles

```sh
python3 integration/iterm2/update-titles.py
```

Migrates the four installed retro dynamic-profile JSON files to iTerm2's
**Profile & Session Name** setting. Only title components change; backups go to
`~/Library/Application Support/retro-terminals/backups/` (iTerm2 loads every file in DynamicProfiles, so
backups there cause duplicate-Guid errors). The profile builder now generates this setting
by default.

The shared [tmux config](../tmux-retro-status.conf) sets the terminal title to
`tmux - SESSION`. Source it from the tmux host's config; remote servers need
the setting on that host. See [window titles](../../GUIDE.md#window-titles)
for live-server commands and Ghostty's separate title behavior.
