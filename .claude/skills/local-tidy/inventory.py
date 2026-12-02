"""Read-only inventory of the ignored .local folder for a /local-tidy run.

Usage (repository root): python -B -I .claude/skills/local-tidy/inventory.py OUT_DIR
OUT_DIR must be a folder under .local/tmp (normally the tidy run). It writes OUT_DIR/inventory.json and
OUT_DIR/inventory.md and nothing else:
- size and file count per top-level folder of .local (what each one is comes from .local/README.md);
- every .local/tmp run, with its size, newest modification time, any .active marker (file or folder, any
  letter case, any depth), and every tracked file (git ls-files, any text file up to 5 MB) that names the
  run's path, compared without regard to letter case or slash direction, so the evidence it points at is
  moved first;
- __pycache__ folders under .local;
- every link, junction and scan error met, which it reports and never enters or reads through.
"""
import json
import os
import re
import secrets
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path.cwd()
LOCAL = ROOT / '.local'
TMP = LOCAL / 'tmp'
if not (ROOT / '.git').exists() or not LOCAL.is_dir():
    sys.exit('Run from the repository root (with .local present).')
if len(sys.argv) != 2:
    sys.exit('usage: inventory.py OUT_DIR')


def is_link(path):
    return path.is_symlink() or bool(getattr(path.lstat(), 'st_file_attributes', 0) & 0x400)


def linked_on_the_way(path):
    """The first link or junction from path up to the repository root, or None."""
    for part in (path, *path.parents):
        if os.path.lexists(part) and is_link(part):
            return part
        if part == ROOT:
            return None
    return None


OUT = Path(os.path.abspath(sys.argv[1]))
if not OUT.is_relative_to(TMP) or OUT == TMP:
    sys.exit('OUT_DIR must be a folder under .local/tmp.')
for path in (TMP, OUT, OUT / 'inventory.json', OUT / 'inventory.md'):
    link = linked_on_the_way(path)
    if link:
        sys.exit(f'{link} is a link or junction; stop.')

notes = []


def measure(path):
    files = size = 0
    newest = 0
    active = False
    for folder, dirs, names in os.walk(path, followlinks=False,
                                       onerror=lambda exc: notes.append(f'scan error: {exc}')):
        folder = Path(folder)
        for name in dirs + names:
            if is_link(folder / name):
                notes.append(f'link or junction (not entered): {(folder / name).relative_to(ROOT)}')
            if name.lower() == '.active':
                active = True
        dirs[:] = [name for name in dirs if not is_link(folder / name)]
        for name in names:
            item = folder / name
            if is_link(item):
                continue
            stat = item.stat()
            files += 1
            size += stat.st_size
            newest = max(newest, stat.st_mtime)
    return files, size, newest, active


def stamp(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime('%Y-%m-%d %H:%M UTC') if seconds else '-'


def normal(text):
    # Any run of slashes or backslashes counts as one separator, so JSON's escaped "\\" and doubled "//" match too.
    return re.sub(r'[\\/]+', '/', text).lower()


def write_all(outputs):
    """Write every report to an exclusively created temporary file first, then rename each over its target, so a
    link or hard link at a target is replaced, never written through. If any step fails, remove the temporary files
    and stop; a target that is a folder is refused before anything is written."""
    for path in outputs:
        link = linked_on_the_way(path.parent)  # recheck right before writing: no link appeared on the way
        if link:
            sys.exit(f'{link} is a link or junction; stop.')
        if path.is_dir():
            sys.exit(f'{path} is a folder; stop.')
        if path.exists() and not os.access(path, os.W_OK):
            sys.exit(f'{path} is read-only; stop.')
    previous = {path: path.read_bytes() for path in outputs if path.is_file()}
    temporaries, replaced = [], []
    try:
        for path, text in outputs.items():
            temporary = path.with_name(path.name + '.' + secrets.token_hex(4) + '.tmp')
            with open(temporary, 'x', encoding='utf-8') as stream:
                temporaries.append(temporary)
                stream.write(text)
        for (path, _), temporary in zip(outputs.items(), temporaries):
            os.replace(temporary, path)
            replaced.append(path)
    except OSError as error:
        for temporary in temporaries:
            temporary.unlink(missing_ok=True)
        for path in replaced:  # put back what this run already replaced, so the two reports stay a pair
            if path in previous:
                path.write_bytes(previous[path])
            else:
                path.unlink(missing_ok=True)
        sys.exit(f'cannot write the reports: {error}')


tracked = subprocess.run(['git', 'ls-files', '-z'], capture_output=True, check=True).stdout.decode().split('\0')
texts = {}
for name in tracked:
    path = ROOT / name
    if not name or not path.is_file():
        continue
    link = linked_on_the_way(path)
    if link:
        notes.append(f'tracked file behind a link or junction (not read): {name} via {link.relative_to(ROOT)}')
        continue
    if path.stat().st_size > 5_000_000:
        continue
    data = path.read_bytes()
    if b'\0' not in data:
        texts[name] = normal(data.decode('utf-8', errors='ignore'))

top = []
for path in sorted(LOCAL.iterdir()):
    if is_link(path):
        notes.append(f'link or junction (not entered): {path.relative_to(ROOT)}')
    elif path.is_dir():
        files, size, _, _ = measure(path)
        top.append({'folder': path.name, 'files': files, 'bytes': size})

runs = []
if TMP.is_dir():
    for path in sorted(TMP.iterdir()):
        if is_link(path) or not path.is_dir():
            continue
        files, size, newest, active = measure(path)
        needle = normal(f'.local/tmp/{path.name}')
        references = sorted(name for name, text in texts.items() if needle in text)
        runs.append({'run': path.name, 'files': files, 'bytes': size, 'newest': stamp(newest),
                     'active': active, 'tracked_references': references})

caches = []
for folder, dirs, _ in os.walk(LOCAL, followlinks=False, onerror=lambda exc: notes.append(f'scan error: {exc}')):
    dirs[:] = [name for name in dirs if not is_link(Path(folder) / name)]
    if Path(folder).name == '__pycache__':
        caches.append(Path(folder).relative_to(ROOT).as_posix())
        dirs[:] = []

result = {'when': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'top': top, 'tmp_runs': runs,
          'pycache': sorted(caches), 'links_and_errors': sorted(set(notes))}
mb = lambda value: f'{value / 1e6:,.1f} MB'
lines = [f"# .local inventory, {result['when']}", '', '| Folder | Files | Size |', '| --- | ---: | ---: |']
lines += [f"| `{row['folder']}/` | {row['files']:,} | {mb(row['bytes'])} |" for row in top]
lines += ['', '## tmp runs', '', '| Run | Files | Size | Newest | Active | Tracked references |',
          '| --- | ---: | ---: | --- | --- | --- |']
lines += [f"| `{row['run']}` | {row['files']:,} | {mb(row['bytes'])} | {row['newest']} | {'yes' if row['active'] else ''} | "
          f"{', '.join(row['tracked_references']) or '-'} |" for row in runs]
if result['links_and_errors']:
    lines += ['', '## Links, junctions and scan errors (not entered; review before any cleanup)', '']
    lines += [f'- {note}' for note in result['links_and_errors']]
lines += ['', f"`__pycache__` folders: {len(result['pycache'])}"]
OUT.mkdir(parents=True, exist_ok=True)
write_all({OUT / 'inventory.json': json.dumps(result, indent=1), OUT / 'inventory.md': '\n'.join(lines) + '\n'})
print('\n'.join(lines))
