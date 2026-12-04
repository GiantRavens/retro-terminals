#!/usr/bin/env python3
"""Install the profile show, preserving the former random startup launcher."""
import json
import os
import plistlib
from pathlib import Path
import subprocess

def install_root():
    """RETRO_HOME (Homebrew's stable opt/ path) when it names a real install,
    else this checkout: the wrapper written below must not point at a version
    folder that the next upgrade deletes."""
    env = os.environ.get('RETRO_HOME', '')
    if env and (Path(env) / 'retro-prompts.zsh').is_file():
        return Path(env)
    return Path(__file__).resolve().parents[2]


ROOT = install_root()
# Backups live outside every folder an app scans: iTerm2 lists everything under
# Scripts in its menu, and LaunchAgents is read by launchd at login.
BACKUPS = Path.home() / 'Library/Application Support/retro-terminals/backups'


def main():
    result = subprocess.run(['defaults', 'read', 'com.googlecode.iterm2',
                             'CustomScriptsFolder'], capture_output=True, text=True)
    destination = Path(result.stdout.strip()).expanduser() if result.returncode == 0 else (
        Path.home() / 'Library/Application Support/iTerm2/Scripts')
    source = ROOT / 'tools/iterm-themeshow'
    if not source.is_file():
        raise SystemExit(f'Missing {source}')
    api = subprocess.run(['defaults', 'read', 'com.googlecode.iterm2',
                          'EnableAPIServer'], capture_output=True, text=True)
    if api.stdout.strip() != '1':
        raise SystemExit('Enable the Python API in iTerm2 Settings > General > Magic first.')
    startup = destination / 'AutoLaunch'
    print(json.dumps(dict(event='themeshow.install.manifest', destination=str(destination),
                          source=str(source), strategy='Python API startup wrapper',
                          prediction='replace random startup; preserve manual random menu')))
    startup.mkdir(parents=True, exist_ok=True)
    old = startup / 'retro-random.scpt'
    if old.exists():
        BACKUPS.mkdir(parents=True, exist_ok=True)
        backup = BACKUPS / 'retro-random.scpt.disabled'
        if backup.exists():
            raise SystemExit(f'Backup already exists: {backup}; resolve before installing')
        old.rename(backup)
    wrapper = ('import runpy\nrunpy.run_path(' + repr(str(source)) +
               ', run_name="__main__")\n')
    (startup / 'Retro Theme Show.py').write_text(wrapper)
    (destination / 'Retro Theme Show.py').write_text(wrapper)
    # Preserve Ghostty's login roll while preventing it from overwriting this choice.
    agent = Path.home() / 'Library/LaunchAgents/com.giantravens.retro-default.plist'
    if agent.exists():
        original = agent.read_bytes()
        settings = plistlib.loads(original)
        arguments = settings.get('ProgramArguments', [])
        if str(ROOT / 'tools/retro-default') in arguments:
            if '--terminal' not in arguments or arguments[arguments.index('--terminal') + 1] == 'both':
                BACKUPS.mkdir(parents=True, exist_ok=True)
                backup = BACKUPS / (agent.name + '.before-themeshow')
                if not backup.exists():
                    backup.write_bytes(original)
                if '--terminal' in arguments:
                    arguments[arguments.index('--terminal') + 1] = 'ghostty'
                else:
                    arguments.extend(['--terminal', 'ghostty'])
                # RunAtLoad only: remove the old loaded definition; next login loads the new one.
                subprocess.run(['launchctl', 'bootout', f'gui/{os.getuid()}', str(agent)],
                               capture_output=True)
                agent.write_bytes(plistlib.dumps(settings))
                print(f'Login randomizer restricted to Ghostty; original plist backed up to {BACKUPS}.')
    print('Installed Retro Theme Show in Scripts and AutoLaunch. Restart iTerm2 to start it.')


if __name__ == '__main__':
    main()
