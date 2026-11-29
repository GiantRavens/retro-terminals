#!/usr/bin/env python3
"""Migrate only title settings in installed retro dynamic profiles."""
import json
from pathlib import Path

root = Path.home() / 'Library/Application Support/iTerm2/DynamicProfiles'
files = [root / name for name in ('retro-terminals.json', 'fictional-terminals.json',
                                  'aesthetic-terminals.json', 'corpo-terminals.json')]
manifest = []
for path in files:
    if path.exists():
        data = json.loads(path.read_text())
        manifest.append((path, data))
print(json.dumps(dict(event='titles.manifest', files=[str(p) for p, _ in manifest],
                     strategy='back up JSON; change only Title Components to 64',
                     prediction='profile and tmux session both visible')))
# iTerm2 loads EVERY file in DynamicProfiles regardless of extension, so backups
# and temp files must live outside it or their duplicate Guids break loading.
backups = Path.home() / 'Library/Application Support/retro-terminals/backups'
backups.mkdir(parents=True, exist_ok=True)
for path, data in manifest:
    backup = backups / (path.name + '.before-session-titles')
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    for profile in data['Profiles']:
        profile['Title Components'] = 64
    temporary = backups / (path.name + '.tmp')
    temporary.write_text(json.dumps(data, indent=2) + '\n')
    temporary.replace(path)
    actual = json.loads(path.read_text())
    assert all(p['Title Components'] == 64 for p in actual['Profiles'])
    print(json.dumps(dict(event='titles.verified', file=path.name,
                         profiles=len(actual['Profiles']))))
