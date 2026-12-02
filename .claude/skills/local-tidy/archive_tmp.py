"""Pack chosen .local/tmp runs into one ZIP with a per-file SHA-256 manifest, read it back and verify;
check an organize-local.py plan against that ZIP and manifest before applying it; or check a plan that
deletes only __pycache__ folders.

Usage (repository root):
  python -B -I .claude/skills/local-tidy/archive_tmp.py pack OUT_DIR ZIP_NAME RUN [RUN ...]
  python -B -I .claude/skills/local-tidy/archive_tmp.py check-plan ZIP MANIFEST PLAN [--allow-pycache]
  python -B -I .claude/skills/local-tidy/archive_tmp.py check-cache-plan PLAN

pack
- RUN is one folder name directly under .local/tmp, and ZIP_NAME one file name ending in .zip. OUT_DIR is a
  folder under .local. No path on the way (.local, .local/tmp, the run, OUT_DIR) may be a link or junction.
- It refuses a run holding a file or folder named .active in any letter case at any depth, any link or junction
  inside, and a scan error.
- It creates ZIP_NAME and <stem>-manifest.json exclusively. If a later check fails, it removes those two files
  again, so a retry can use the same name.
- The manifest lists every file (path, bytes, SHA-256) and every directory, including empty ones; the ZIP holds
  a member for each file and one for each directory, so extraction recreates empty folders too.
- For expire.py it also records the commit (`head`), whether the tree was clean (`clean`: no uncommitted or
  untracked file, whatever the local git configuration hides, and no file marked assume-unchanged or
  skip-worktree), the packing time and the ZIP's own SHA-256.
- Afterwards it reads every member back against the manifest, rescans the runs and rehashes every file:
  anything added, removed or changed while packing fails the run.

check-plan
- Re-verifies the ZIP against the manifest: no duplicate member names, the same member list, sizes and hashes.
- Then it checks every deletion target of the organize-local plan. Each .local/tmp run it deletes must be in the
  archive with the same files, sizes and hashes and the same directories. A __pycache__ target passes only with
  --allow-pycache, and every path it deletes is listed in full. Any other deletion, an archive_runs entry or an
  empty_runs entry fails. Every archived run must also be in the plan.

check-cache-plan
- For a tidy with no tmp run to archive: passes only if every deletion target is a __pycache__ folder under
  .local (listed in full) and the plan archives and empties nothing.
"""
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path.cwd()
LOCAL = ROOT / '.local'
TMP = LOCAL / 'tmp'
# One name that Windows keeps as typed: it starts and ends with a letter or digit, so no trailing dot or space can
# make it an alias of another folder.
NAME = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?')
# Git as the repository itself records it: no replace refs or grafts, and nothing inherited from GIT_* variables
# (GIT_DIR, GIT_INDEX_FILE, GIT_CONFIG_* and the like) that could point it at other state.
GIT_ENV = {key: value for key, value in os.environ.items() if not key.upper().startswith('GIT_')}
GIT_ENV.update(GIT_NO_REPLACE_OBJECTS='1', GIT_GRAFT_FILE=os.devnull)
# Files and folders in the git directory that mean an operation is part-way done.
IN_PROGRESS = ('MERGE_HEAD', 'MERGE_AUTOSTASH', 'AUTO_MERGE', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'REBASE_HEAD',
               'BISECT_START', 'rebase-merge', 'rebase-apply', 'sequencer')
created = []


def fail(message):
    for path in created:
        path.unlink(missing_ok=True)
    sys.exit('STOP: ' + message)


def is_link(path):
    return path.is_symlink() or bool(getattr(path.lstat(), 'st_file_attributes', 0) & 0x400)


def plain(path, under):
    """Fail unless path is under `under` and neither it nor any parent up to the repository root is a link."""
    path = Path(os.path.abspath(path))
    if not path.is_relative_to(under):
        fail(f'{path} is not under {under}')
    for part in (path, *path.parents):
        if os.path.lexists(part) and is_link(part):
            fail(f'link or junction: {part}')
        if part == ROOT:
            break
    return path


def sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def relative(path):
    return path.relative_to(TMP).as_posix()


def walk(base):
    """Relative names of every directory and file under base, refusing links, junctions, scan errors and any
    .active marker (file or folder, any letter case)."""
    if is_link(base):
        fail(f'link or junction: {base}')
    dirs, files = [relative(base)], []

    def error(exc):
        fail(f'cannot scan {exc.filename}: {exc}')

    for folder, subdirs, names in os.walk(base, onerror=error, followlinks=False):
        folder = Path(folder)
        for name in subdirs + names:
            if is_link(folder / name):
                fail(f'link or junction: {folder / name}')
            if name.lower() == '.active':
                fail(f'active marker: {folder / name}')
        dirs.extend(relative(folder / name) for name in subdirs)
        files.extend(relative(folder / name) for name in names)
    return sorted(dirs), sorted(files)


def read_back(zip_path, manifest):
    files = {entry['path']: entry for entry in manifest['files']}
    expected = set(files) | {name + '/' for name in manifest['directories']}
    problem = None
    try:
        with zipfile.ZipFile(zip_path) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)):
                problem = 'the ZIP holds duplicate member names'
            elif set(names) != expected:
                problem = 'ZIP members differ from the manifest'
            elif archive.testzip() is not None:
                problem = 'corrupt member'
            else:
                for name, entry in files.items():
                    data = archive.read(name)
                    if len(data) != entry['bytes'] or hashlib.sha256(data).hexdigest() != entry['sha256']:
                        problem = 'member differs: ' + name
                        break
    except (OSError, zipfile.BadZipFile) as error:
        problem = f'cannot read the ZIP: {error}'
    if problem:  # only after the ZIP is closed, so Windows lets fail() remove it
        fail(problem)


def worktree_clean(cwd=None):
    """True only if all work in the repository is in HEAD, judged by content rather than by git's file-time cache:
    - the index holds exactly HEAD's tree (compared by object names) and no unmerged entry;
    - every tracked file hashes, through git's own filters, to the blob the index holds for it, so a change that
      kept the file's size and time stamp still counts;
    - no untracked file, whatever status.showUntrackedFiles says;
    - no file marked assume-unchanged or skip-worktree; every tracked entry a regular file in the index and a
      regular file in the working tree, with no link or junction on its path (a type change counts);
    - no stash, and no merge, rebase, cherry-pick, revert or bisect in progress (their autostash or half-applied
      work is not in HEAD either).
    Git runs without replace refs, grafts or inherited GIT_* settings. Anything git cannot answer counts as not
    clean."""
    def git(*args, data=None):
        return subprocess.run(['git', *args], capture_output=True, cwd=cwd, input=data, env=GIT_ENV)

    base = Path(cwd) if cwd else Path.cwd()
    index = git('diff-index', '--cached', '--quiet', 'HEAD', '--')
    untracked = git('ls-files', '--others', '--exclude-standard', '-z')
    flags = git('ls-files', '-v', '-z')
    stages = git('ls-files', '-s', '-z')
    stash = git('rev-parse', '--verify', '--quiet', 'refs/stash')
    git_dir = git('rev-parse', '--absolute-git-dir')
    if index.returncode or untracked.returncode or untracked.stdout or flags.returncode or stages.returncode \
            or stash.returncode == 0 or git_dir.returncode:
        return False
    git_dir = Path(git_dir.stdout.decode().strip())
    if any(os.path.lexists(git_dir / name) for name in IN_PROGRESS):
        return False
    if any(entry[:1].islower() or entry[:1] == b'S' for entry in flags.stdout.split(b'\0') if entry):
        return False
    paths, blobs, checked = [], [], set()
    for record in stages.stdout.split(b'\0'):
        if not record:
            continue
        meta, _, path = record.partition(b'\t')
        mode, blob, stage = meta.split(b' ')
        if mode not in (b'100644', b'100755') or stage != b'0' or b'\n' in path:
            return False
        item = base / path.decode('utf-8', 'surrogateescape')
        try:
            if not stat.S_ISREG(os.lstat(item).st_mode):
                return False
            for part in item.parents:  # each folder on the way, once
                if part == base or part in checked:
                    break
                if is_link(part):
                    return False
                checked.add(part)
        except OSError:
            return False
        paths.append(path)
        blobs.append(blob)
    if not paths:
        return True
    hashed = git('hash-object', '--stdin-paths', data=b'\n'.join(paths) + b'\n')
    return hashed.returncode == 0 and hashed.stdout.split() == blobs


def pack(out_dir, zip_name, runs):
    plain(TMP, LOCAL)
    out = plain(out_dir, LOCAL)
    if not NAME.fullmatch(zip_name) or not zip_name.endswith('.zip'):
        fail('ZIP_NAME must be one file name ending in .zip')
    zip_path = out / zip_name
    manifest_path = out / (zip_path.stem + '-manifest.json')
    if not runs or len({run.lower() for run in runs}) != len(runs):
        fail('name each run once (names that differ only in letter case are the same folder on Windows)')
    if os.path.lexists(zip_path) or os.path.lexists(manifest_path):
        fail(f'{zip_path.name} or its manifest already exists')
    present = set(os.listdir(TMP))
    dirs, files = [], []
    for run in runs:
        if not NAME.fullmatch(run) or run in ('.', '..'):
            fail(f'{run!r} is not one folder name')
        if run not in present:
            fail(f'{run} is not a folder under .local/tmp with exactly that name')
        base = plain(TMP / run, TMP)
        if not base.is_dir() or base.parent != TMP or base.name != run:
            fail(f'{run} is not a folder directly under .local/tmp')
        if out == base or out.is_relative_to(base):
            fail(f'the output folder lies inside {run}')
        found_dirs, found_files = walk(base)
        dirs += found_dirs
        files += found_files
    dirs, files = sorted(dirs), sorted(files)
    out.mkdir(parents=True, exist_ok=True)
    # What expire.py needs to decide when the work in these runs is pushed.
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, env=GIT_ENV).stdout.strip() or None
    manifest = {'runs': runs, 'head': head, 'clean': worktree_clean(),
                'packed_at_time': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                'directories': dirs, 'files': []}
    try:
        with open(zip_path, 'xb') as raw:
            created.append(zip_path)
            # strict_timestamps=False stores a file dated before 1980 with the earliest ZIP date instead of failing.
            with zipfile.ZipFile(raw, 'w', zipfile.ZIP_DEFLATED, compresslevel=6, strict_timestamps=False) as archive:
                for directory in dirs:
                    archive.writestr(directory + '/', b'')
                for name in files:
                    item = plain(TMP / name, TMP)  # recheck right before reading: no link appeared on the way
                    manifest['files'].append({'path': name, 'bytes': item.stat().st_size, 'sha256': sha(item)})
                    archive.write(item, name)
        manifest['zip_sha256'] = sha(zip_path)  # binds the manifest to this exact ZIP for expire.py
        with open(manifest_path, 'x', encoding='utf-8') as stream:
            created.append(manifest_path)
            json.dump(manifest, stream, indent=1)
    except Exception as error:  # remove what this run created, then stop
        fail(f'packing failed: {error}')
    read_back(zip_path, manifest)
    again_dirs, again_files = [], []
    try:
        for run in runs:
            found_dirs, found_files = walk(plain(TMP / run, TMP))  # recheck the run folder itself for a link too
            again_dirs += found_dirs
            again_files += found_files
        if set(again_dirs) != set(dirs) or set(again_files) != set(files):
            fail('runs changed while packing')
        for entry in manifest['files']:
            if sha(plain(TMP / entry['path'], TMP)) != entry['sha256']:
                fail('original changed while packing: ' + entry['path'])
    except OSError as error:
        fail(f'runs changed while packing: {error}')
    try:
        summary = {'status': 'PASS', 'runs': runs, 'head': head, 'clean': manifest['clean'], 'files': len(files),
                   'directories': len(dirs), 'bytes': sum(entry['bytes'] for entry in manifest['files']),
                   'zip': zip_path.as_posix(), 'zip_bytes': zip_path.stat().st_size, 'zip_sha256': sha(zip_path),
                   'manifest': manifest_path.as_posix()}
    except OSError as error:
        fail(f'cannot read the new ZIP: {error}')
    created.clear()
    print(json.dumps(summary, indent=1))


def cache_item(item):
    """A plan target that is really a bytecode cache: a folder named __pycache__ under .local, not a run directly
    under .local/tmp, holding only .pyc files and no .active marker, and still a plain folder on disk."""
    path = item['path']
    parts = path.split('/')
    if parts[-1] != '__pycache__' or parts[0] != '.local' or path.startswith('.local/tmp/') and len(parts) == 3:
        return None
    if path not in item['directories']:
        return None
    files = [f['path'] for f in item['files']]
    if any(not name.endswith('.pyc') for name in files):
        return None
    if any(part.lower() == '.active' for name in item['directories'] + files for part in name.split('/')):
        return None
    on_disk = Path(os.path.abspath(ROOT / path))
    for part in (on_disk, *on_disk.parents):  # still a plain folder, with no link or junction above it
        if not os.path.lexists(part) or is_link(part):
            return None
        if part == ROOT:
            break
    if not on_disk.is_dir():
        return None
    for parent in on_disk.parents:  # inside an active folder (any letter case, .local included) it is not ours
        if any(name.lower() == '.active' for name in os.listdir(parent)):
            return None
        if parent == LOCAL:
            break
    if not matches_disk(item):
        return None
    return {'path': path, 'directories': item['directories'], 'files': files}


def matches_disk(item):
    """The plan's snapshot still describes the disk: the same folders, files, sizes and hashes."""
    base = ROOT / item['path']
    try:
        dirs, files = [], {}
        for folder, subdirs, names in os.walk(base, followlinks=False):
            folder = Path(folder)
            if any(is_link(folder / name) for name in subdirs + names):
                return False
            dirs.append(folder.relative_to(ROOT).as_posix())
            for name in names:
                path = folder / name
                files[path.relative_to(ROOT).as_posix()] = (path.stat().st_size, sha(path))
    except OSError:
        return False
    planned = {f['path']: (f.get('bytes'), f.get('sha256')) for f in item['files']}
    return sorted(dirs) == sorted(item['directories']) and files == planned


def check_plan(zip_path, manifest_path, plan_path, allow_pycache):
    manifest = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
    read_back(zip_path, manifest)
    plan = json.loads(Path(plan_path).read_text(encoding='utf-8'))
    problems, pycache = [], []
    if plan.get('archive_runs'):
        problems.append('the plan archives backend-validation runs; review that separately')
    if plan.get('empty_runs'):
        problems.append('the plan removes empty backend-validation runs: ' + ', '.join(plan['empty_runs']))
    archived = {entry['path']: entry for entry in manifest['files']}
    archived_dirs = set(manifest['directories'])
    planned_runs = set()
    for item in plan.get('delete', []):
        path = item['path']
        if path.startswith('.local/tmp/') and '/' not in path[len('.local/tmp/'):]:
            run = path[len('.local/tmp/'):]
            planned_runs.add(run)
            if run not in manifest['runs']:
                problems.append(f'deletes {run}, which is not in the archive')
                continue
            dirs = {d[len('.local/tmp/'):] for d in item['directories']}
            if dirs != {d for d in archived_dirs if d == run or d.startswith(run + '/')}:
                problems.append(f'{run}: directories differ from the archive')
            files = {f['path'][len('.local/tmp/'):]: f for f in item['files']}
            if set(files) != {name for name in archived if name.startswith(run + '/')}:
                problems.append(f'{run}: files differ from the archive')
            for name, entry in files.items():
                if name in archived and (entry['bytes'], entry['sha256']) != \
                        (archived[name]['bytes'], archived[name]['sha256']):
                    problems.append(f'changed since archiving: {name}')
            if any(os.path.lexists(part) and is_link(part) for part in (ROOT / path, TMP, LOCAL)) \
                    or not matches_disk(item):
                problems.append(f'{run}: the disk no longer matches the plan (moved, changed or linked)')
        elif cache_item(item):
            pycache.append(cache_item(item))
            if not allow_pycache:
                problems.append(f'deletes {path}; rerun with --allow-pycache after reviewing it')
        else:
            problems.append(f'unexpected deletion target: {path}')
    missing = set(manifest['runs']) - planned_runs
    if missing:
        problems.append('archived runs missing from the plan: ' + ', '.join(sorted(missing)))
    report(problems, tmp_runs=sorted(planned_runs),
           tmp_files_checked=sum(1 for name in archived if name.split('/', 1)[0] in planned_runs),
           pycache_deletions=pycache)


def check_cache_plan(plan_path):
    plan = json.loads(Path(plan_path).read_text(encoding='utf-8'))
    problems, pycache = [], []
    if plan.get('archive_runs') or plan.get('empty_runs'):
        problems.append('the plan archives or empties backend-validation runs')
    for item in plan.get('delete', []):
        if cache_item(item):
            pycache.append(cache_item(item))
        else:
            problems.append(f'not a __pycache__ folder: {item["path"]}')
    report(problems, pycache_deletions=pycache)


def report(problems, **fields):
    print(json.dumps({'status': 'FAIL' if problems else 'PASS', **fields, 'problems': problems}, indent=1))
    if problems:
        sys.exit(1)


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) >= 4 and args[0] == 'pack':
        pack(args[1], args[2], args[3:])
    elif len(args) in (4, 5) and args[0] == 'check-plan' and (len(args) == 4 or args[4] == '--allow-pycache'):
        check_plan(args[1], args[2], args[3], len(args) == 5)
    elif len(args) == 2 and args[0] == 'check-cache-plan':
        check_cache_plan(args[1])
    else:
        sys.exit(__doc__)
