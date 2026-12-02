"""Exercise archive_tmp.py and inventory.py on throwaway runs that this test creates itself.

Usage (repository root): python -B -I .claude/skills/local-tidy/selftest.py TIDY_RUN_NAME
TIDY_RUN_NAME is the current tidy run, an existing folder directly under .local/tmp. The test creates its
own uniquely named runs (zz-selftest-<random>-*) and an output folder inside the tidy run, all exclusively,
and removes only what it created.
"""
import hashlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

PY = [sys.executable, '-B', '-I']
HERE = os.path.abspath('.claude/skills/local-tidy') + os.sep
TMP = Path('.local/tmp')
ROOT = Path.cwd()


def linked(path):
    """The first link or junction from path up to the repository root, or None."""
    path = Path(os.path.abspath(path))
    for part in (path, *path.parents):
        if os.path.lexists(part) and (part.is_symlink() or getattr(part.lstat(), 'st_file_attributes', 0) & 0x400):
            return part
        if part == ROOT:
            return None
    return None


if len(sys.argv) != 2 or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', sys.argv[1]) \
        or sys.argv[1] not in os.listdir(TMP) or not (TMP / sys.argv[1]).is_dir():
    sys.exit(__doc__)
if linked(TMP / sys.argv[1]):  # nothing on the way from the tidy run up to the repository root may be a link
    sys.exit(f'{linked(TMP / sys.argv[1])} is a link or junction; stop.')
tag = 'zz-selftest-' + secrets.token_hex(4)
OUT = TMP / sys.argv[1] / tag
mine = []
results = []


def make(path):
    """Create one new folder, only if nothing on the way to it is a link or junction, and remember it."""
    if linked(path.parent):
        raise SystemExit(f'{linked(path.parent)} is a link or junction; stop.')
    path.mkdir(parents=False, exist_ok=False)
    mine.append(path)
    return path


def writable_retry(function, path, _):
    os.chmod(path, stat.S_IWRITE | stat.S_IREAD)  # git objects and the read-only test files
    function(path)


def run(script, *args, cwd=None):
    done = subprocess.run(PY + [HERE + script, *args], capture_output=True, text=True, cwd=cwd)
    return done.returncode, (done.stdout + done.stderr).strip()


def load(name, script):
    spec = importlib.util.spec_from_file_location(name, HERE + script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def case(name, ok, detail=''):
    results.append(ok)
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ': ' + detail[:300]))


try:
    make(OUT)
    a, b, c, d, e = (make(TMP / f'{tag}-{x}') for x in 'abcde')
    (a / 'sub').mkdir()
    (a / 'empty').mkdir()
    (a / 'sub' / 'f.txt').write_text('hello', encoding='utf-8')
    (a / 'a.txt').write_text('1', encoding='utf-8')
    (a / 'Z.txt').write_text('2', encoding='utf-8')
    (b / 'deep').mkdir()
    (b / 'deep' / '.active').write_text('', encoding='utf-8')
    (c / '.ACTIVE').write_text('', encoding='utf-8')
    (d / 'x' / '.active').mkdir(parents=True)

    code, text = run('archive_tmp.py', 'pack', str(OUT), 'x.zip', '..')
    case('refuses ..', code != 0 and 'not one folder name' in text, text)
    code, text = run('archive_tmp.py', 'pack', str(OUT), '../x.zip', a.name)
    case('refuses a ZIP name with a path', code != 0 and 'one file name' in text, text)
    for run_dir, label in ((b, 'a nested .active file'), (c, 'an upper-case .ACTIVE'), (d, 'an .active folder')):
        code, text = run('archive_tmp.py', 'pack', str(OUT), 'm.zip', run_dir.name)
        case('refuses ' + label, code != 0 and 'active marker' in text, text)
    case('a refused pack leaves no ZIP behind', not (OUT / 'm.zip').exists() and not (OUT / 'm-manifest.json').exists())
    code, text = run('archive_tmp.py', 'pack', 'C:/', 'x.zip', a.name)
    case('refuses an output outside .local', code != 0 and 'not under' in text, text)
    code, text = run('archive_tmp.py', 'pack', str(OUT), 'a.zip', a.name)
    case('packs a run with mixed-case names and an empty folder', code == 0 and '"status": "PASS"' in text, text)
    with zipfile.ZipFile(OUT / 'a.zip') as archive:
        names = set(archive.namelist())
    case('the ZIP keeps the empty folder', f'{a.name}/empty/' in names, str(names))
    code, text = run('archive_tmp.py', 'pack', str(OUT), 'a.zip', a.name)
    case('refuses to overwrite a ZIP', code != 0, text)
    code, text = run('archive_tmp.py', 'pack', str(OUT), 'alias.zip', a.name, a.name.upper())
    case('refuses one run named twice in different letter case', code != 0 and not (OUT / 'alias.zip').exists(), text)
    (OUT / 'pre-manifest.json').write_text('{}', encoding='utf-8')
    code, text = run('archive_tmp.py', 'pack', str(OUT), 'pre.zip', a.name)
    case('refuses when the manifest name exists, leaving no ZIP', code != 0 and not (OUT / 'pre.zip').exists(), text)

    manifest = json.loads((OUT / 'a-manifest.json').read_text(encoding='utf-8'))
    files = [{'path': '.local/tmp/' + f['path'], 'bytes': f['bytes'], 'sha256': f['sha256']} for f in manifest['files']]
    dirs = ['.local/tmp/' + x for x in manifest['directories']]
    good = {'version': 1, 'archive_runs': [], 'empty_runs': [],
            'delete': [{'path': f'.local/tmp/{a.name}', 'directories': dirs, 'files': files}]}

    def check(plan, *extra, zip_name='a.zip'):
        path = OUT / 'plan.json'
        path.write_text(json.dumps(plan), encoding='utf-8')
        return run('archive_tmp.py', 'check-plan', str(OUT / zip_name), str(OUT / 'a-manifest.json'), str(path), *extra)

    def variant(change):
        plan = json.loads(json.dumps(good))
        change(plan)
        return plan

    code, text = check(good)
    case('a matching plan passes', code == 0, text)
    case('the manifest records head, clean and the packing time',
         bool(manifest.get('head')) and isinstance(manifest.get('clean'), bool) and bool(manifest.get('packed_at_time')))
    (a / 'a.txt').write_text('changed', encoding='utf-8')
    case('a plan whose run changed on disk fails', check(good)[0] != 0)
    (a / 'a.txt').write_text('1', encoding='utf-8')
    code, text = run('archive_tmp.py', 'pack', str(OUT), 'dot.zip', a.name + '.')
    case('refuses a trailing-dot alias of a run', code != 0 and 'not one folder name' in text, text)
    code, text = run('archive_tmp.py', 'pack', str(a / 'out'), 'inside.zip', a.name)
    case('refuses an output folder inside the run', code != 0 and not (a / 'out').exists(), text)
    case('a changed file fails', check(variant(lambda p: p['delete'][0]['files'][0].update(sha256='0' * 64)))[0] != 0)
    case('an extra directory fails',
         check(variant(lambda p: p['delete'][0]['directories'].append(f'.local/tmp/{a.name}/new')))[0] != 0)
    case('empty_runs fails', check(variant(lambda p: p.update(empty_runs=['x'])))[0] != 0)
    case('an unexpected target fails',
         check(variant(lambda p: p['delete'].append({'path': '.local/venv314', 'directories': [], 'files': []})))[0] != 0)
    real_cache = make(TMP / f'{tag}-cache2')
    make(real_cache / '__pycache__')
    cache_target = (real_cache / '__pycache__').as_posix()
    cache = variant(lambda p: p['delete'].append({'path': cache_target, 'directories': [cache_target], 'files': []}))
    case('__pycache__ fails without the flag', check(cache)[0] != 0)
    case('__pycache__ passes with the flag', check(cache, '--allow-pycache')[0] == 0)
    case('an archived run missing from the plan fails', check(variant(lambda p: p.update(delete=[])))[0] != 0)
    shutil.copy(OUT / 'a.zip', OUT / 'altered.zip')
    with zipfile.ZipFile(OUT / 'altered.zip', 'a') as archive:
        archive.writestr(f'{a.name}/extra.txt', 'x')
    case('an altered ZIP fails', check(good, zip_name='altered.zip')[0] != 0)
    shutil.copy(OUT / 'a.zip', OUT / 'duplicate.zip')
    with zipfile.ZipFile(OUT / 'duplicate.zip', 'a') as archive:
        archive.writestr(f'{a.name}/a.txt', 'other bytes')
    case('a ZIP with a duplicate member fails', check(good, zip_name='duplicate.zip')[0] != 0)
    case('a missing ZIP fails', check(good, zip_name='missing.zip')[0] != 0)

    cache_dir = make(TMP / f'{tag}-cache')
    pycache = make(cache_dir / '__pycache__')
    (pycache / 'x.cpython-314.pyc').write_bytes(bytes(1))
    cache_path = pycache.as_posix()
    cache_only = {'version': 1, 'archive_runs': [], 'empty_runs': [],
                  'delete': [{'path': cache_path, 'directories': [cache_path],
                              'files': [{'path': cache_path + '/x.cpython-314.pyc', 'bytes': 1,
                                         'sha256': hashlib.sha256(bytes(1)).hexdigest()}]}]}
    (OUT / 'cache.json').write_text(json.dumps(cache_only), encoding='utf-8')
    case('a cache-only plan passes check-cache-plan', run('archive_tmp.py', 'check-cache-plan', str(OUT / 'cache.json'))[0] == 0)
    (OUT / 'cache.json').write_text(json.dumps(good), encoding='utf-8')
    case('a tmp deletion fails check-cache-plan', run('archive_tmp.py', 'check-cache-plan', str(OUT / 'cache.json'))[0] != 0)

    def real_cache_item(folder):
        """A plan item exactly matching a real folder on disk, as organize-local's snapshot would describe it."""
        dirs = [Path(root).as_posix() for root, _, _ in os.walk(folder)]
        files = [{'path': (Path(root) / name).as_posix(), 'bytes': (Path(root) / name).stat().st_size,
                  'sha256': hashlib.sha256((Path(root) / name).read_bytes()).hexdigest()}
                 for root, _, names in os.walk(folder) for name in names]
        return {'path': folder.as_posix(), 'directories': sorted(dirs), 'files': files}

    marked = make(TMP / f'{tag}-cache3')
    (make(marked / '__pycache__') / 'nested' / '.ACTIVE').mkdir(parents=True)
    marked_cache = real_cache_item(marked / '__pycache__')
    parent = make(TMP / f'{tag}-cache4')
    (parent / '.ACTIVE').write_text('', encoding='utf-8')
    make(parent / '__pycache__')
    active_parent_cache = real_cache_item(parent / '__pycache__')
    for target, label in (
            ({'path': '.local/tmp/__pycache__', 'directories': ['.local/tmp/__pycache__'], 'files': []},
             'a tmp run named __pycache__'),
            ({'path': '.local/tools/__pycache__', 'directories': [], 'files': []}, 'a file named __pycache__'),
            ({'path': '.local/tools/__pycache__', 'directories': ['.local/tools/__pycache__'],
              'files': [{'path': '.local/tools/__pycache__/evidence.json'}]}, 'a cache holding a non-.pyc file'),
            (marked_cache, 'a real cache holding an .ACTIVE folder'),
            (active_parent_cache, 'a real cache inside a folder marked .ACTIVE'),
            ({'path': '.local/no-such-folder/__pycache__', 'directories': ['.local/no-such-folder/__pycache__'],
              'files': []}, 'a cache that no longer exists')):
        (OUT / 'cache.json').write_text(json.dumps({'version': 1, 'archive_runs': [], 'empty_runs': [],
                                                    'delete': [target]}), encoding='utf-8')
        case(label + ' fails check-cache-plan',
             run('archive_tmp.py', 'check-cache-plan', str(OUT / 'cache.json'))[0] != 0)

    code, text = run('inventory.py', 'C:/')
    case('inventory refuses an output outside .local/tmp', code != 0, text)
    code, text = run('inventory.py', str(e))
    report = json.loads((e / 'inventory.json').read_text(encoding='utf-8')) if code == 0 else {}
    active = {row['run']: row['active'] for row in report.get('tmp_runs', [])}
    case('inventory marks an upper-case .ACTIVE and an .active folder as active',
         code == 0 and active.get(c.name) and active.get(d.name) and not active.get(a.name), text)

    # expire.py, on throwaway archives in a throwaway maintenance folder.
    maintenance = make(Path('.local/reports/maintenance') / tag)
    pushed = subprocess.run(['git', 'rev-parse', '@{upstream}'], capture_output=True, text=True).stdout.strip()
    expire = load('expire_under_test', 'expire.py')
    archive_tmp = load('archive_tmp_under_test', 'archive_tmp.py')
    confirm = "needs the user's confirmation"
    uid = tag.rsplit('-', 1)[1]  # archive names that appear nowhere in this file, so no tracked file names them

    def z(label):
        return f'tmp-{uid}-{label}.zip'

    def m(label):
        return f'tmp-{uid}-{label}-manifest.json'

    def rel(name):
        return f'.local/reports/maintenance/{tag}/{name}'

    def fake_archive(name, head, clean, folder=None, record_sha=True):
        folder = folder or maintenance
        with zipfile.ZipFile(folder / name, 'x') as archive:
            archive.writestr('r/', b'')
            archive.writestr('r/f.txt', 'data')
        manifest = {'runs': ['r'], 'head': head, 'clean': clean, 'packed_at_time': '2026-12-02T00:00:00+00:00',
                    'directories': ['r'],
                    'files': [{'path': 'r/f.txt', 'bytes': 4, 'sha256': hashlib.sha256(b'data').hexdigest()}]}
        if record_sha:
            manifest['zip_sha256'] = hashlib.sha256((folder / name).read_bytes()).hexdigest()
        (folder / (Path(name).stem + '-manifest.json')).write_text(json.dumps(manifest), encoding='utf-8')
        return manifest

    def listing(cwd=None):
        code, text = run('expire.py', 'list', cwd=cwd)
        try:
            return code, {row['archive']: row for row in json.loads(text)['archives']}
        except (ValueError, KeyError, TypeError):
            return code, {}

    def status_of(name):
        return listing()[1].get(rel(name), {}).get('status')

    good = fake_archive(z('good'), pushed, True)
    fake_archive(z('dirty'), pushed, False)
    fake_archive(z('unbound'), pushed, True, record_sha=False)
    case('expire: a clean archive at a pushed commit is "pushed"', status_of(z('good')) == 'pushed',
         str(status_of(z('good'))))
    case('expire: an archive packed with uncommitted work needs confirmation', status_of(z('dirty')) == confirm)
    case("expire: a clean archive without the ZIP's own SHA-256 needs confirmation",
         status_of(z('unbound')) == confirm)
    code, text = run('expire.py', 'delete', rel(z('dirty')))
    case('expire: refuses to delete it without --user-confirmed', code != 0 and (maintenance / z('dirty')).exists(), text)
    code, text = run('expire.py', 'delete', rel(z('good')))
    case('expire: refuses to delete even a "pushed" archive without --user-confirmed',
         code != 0 and (maintenance / z('good')).exists() and '--user-confirmed' in text, text)
    for suffix in ('.', '/', '/.', '\\', ' '):
        case(f'expire: refuses the alias ending in {suffix!r}', expire.archive_path(rel(z('good')) + suffix) is None)
    code, text = run('expire.py', 'delete', '--user-confirmed', rel(z('good')) + '/')
    case('expire: delete refuses a trailing separator',
         code != 0 and (maintenance / z('good')).exists() and 'is not written as' in text, text)
    case('expire: refuses a path through a folder that does not exist',
         expire.archive_path(f'.local/reports/maintenance/missing/../{tag}/{z('good')}') is None)
    case('expire: refuses an absolute spelling', expire.archive_path(os.path.abspath(rel(z('good')))) is None)
    case('expire: accepts the form list prints, with either slash',
         expire.archive_path(rel(z('good'))) is not None
         and expire.archive_path(rel(z('good')).replace('/', '\\')) is not None)
    for name, change in ((z('twice'), lambda m: {**m, 'files': [{**m['files'][0], 'sha256': '0' * 64}] + m['files']}),
                         (z('symbolic'), lambda m: {**m, 'head': 'HEAD'}),
                         (z('sizeless'), lambda m: {**m, 'files': [{**m['files'][0], 'bytes': None}]})):
        manifest = fake_archive(name, pushed, True)
        (maintenance / (Path(name).stem + '-manifest.json')).write_text(json.dumps(change(manifest)), encoding='utf-8')
    with zipfile.ZipFile(maintenance / z('dirdata'), 'x') as archive:
        archive.writestr('r/', b'')
        archive.writestr(zipfile.ZipInfo('r/empty/'), b'x')
        archive.writestr('r/f.txt', 'data')
    (maintenance / m('dirdata')).write_text(
        json.dumps({**good, 'zip_sha256': None, 'directories': ['r', 'r/empty']}), encoding='utf-8')
    with zipfile.ZipFile(maintenance / z('header'), 'x') as archive:  # an old-format archive, stored, no directories
        archive.writestr('r/f.txt', 'data')
    patched = bytearray((maintenance / z('header')).read_bytes())
    patched[18:26] = (17).to_bytes(4, 'little') * 2  # the local header now claims 17 bytes; the central one says 4
    (maintenance / z('header')).write_bytes(bytes(patched))
    (maintenance / m('header')).write_text(json.dumps(good['files']), encoding='utf-8')

    with zipfile.ZipFile(maintenance / z('swapped'), 'x') as archive:
        archive.writestr('r/', b'')
        archive.writestr('r/f.txt', 'other')
    shutil.copy(maintenance / m('good'), maintenance / m('swapped'))
    with zipfile.ZipFile(maintenance / z('dirs'), 'x') as archive:  # same files, one more empty folder
        for name in ('r/', 'r/extra/'):
            archive.writestr(name, b'')
        archive.writestr('r/f.txt', 'data')
    (maintenance / m('dirs')).write_text(json.dumps({**good, 'zip_sha256': None}), encoding='utf-8')
    payload = b'abcdefgh' * 20000
    with zipfile.ZipFile(maintenance / z('inflate'), 'x', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('r/', b'')
        archive.writestr('r/big.txt', payload)
    damaged = bytearray((maintenance / z('inflate')).read_bytes())
    start = damaged.index(b'r/big.txt') + len('r/big.txt') + 8
    damaged[start:start + 16] = bytes(16)
    (maintenance / z('inflate')).write_bytes(bytes(damaged))
    (maintenance / m('inflate')).write_text(json.dumps(
        {**good, 'zip_sha256': None,
         'files': [{'path': 'r/big.txt', 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}]}),
        encoding='utf-8')
    with zipfile.ZipFile(maintenance / z('broken'), 'x') as archive:
        archive.writestr('r/f.txt', 'data')
    (maintenance / m('broken')).write_text('{"runs": ["r"], "files": [', encoding='utf-8')
    code, rows = listing()
    row = lambda name: rows.get(rel(name), {})
    case('expire: a ZIP whose file differs from its manifest is kept', row(z('swapped')).get('status') == 'keep')
    case('expire: a ZIP whose folders differ from its manifest is kept',
         row(z('dirs')).get('status') == 'keep' and 'directory' in row(z('dirs')).get('reason', ''),
         json.dumps(row(z('dirs'))))
    case('expire: damaged compressed data and a truncated manifest are kept, and list still shows the rest',
         code == 0 and row(z('inflate')).get('status') == 'keep' and row(z('broken')).get('status') == 'keep'
         and row(z('good')).get('status') == 'pushed', json.dumps(rows)[:300])
    case('expire: a manifest listing one file twice is kept', row(z('twice')).get('status') == 'keep',
         json.dumps(row(z('twice'))))
    case('expire: a manifest whose head is not a full commit hash is kept',
         row(z('symbolic')).get('status') == 'keep', json.dumps(row(z('symbolic'))))
    case('expire: a directory member that holds data is kept', row(z('dirdata')).get('status') == 'keep',
         json.dumps(row(z('dirdata'))))
    case('expire: a new-format manifest entry without its size is kept', row(z('sizeless')).get('status') == 'keep',
         json.dumps(row(z('sizeless'))))
    case('expire: an old archive whose local header disagrees with the central directory is kept',
         row(z('header')).get('status') == 'keep' and 'local header' in row(z('header')).get('reason', ''),
         json.dumps(row(z('header'))))

    sample = '这是一段以中文为主的说明，归档在 ' + rel(z('good')).replace('/', '\\') + ' 中。'
    for encoding in ('utf-16-le', 'utf-16-be', 'utf-32-le', 'utf-8'):
        case(f'expire: finds an archive path in {encoding} text without a byte-order mark',
             rel(z('good')).lower().encode('ascii') in expire.searchable(sample.encode(encoding)))
    case('expire: a commit in the packing second counts as before, never after',
         expire.around([(100, 'b'), (100, 'a'), (90, 'z')], 100) == ('b', None))
    case('expire: the first commit strictly after the packing second is reported',
         expire.around([(102, 'd'), (101, 'c'), (100, 'b'), (99, 'a')], 100) == ('b', 'c'))

    readme = maintenance / 'README.md'
    readme.write_bytes('# selftest\r\nline\r\n'.encode('utf-16'))
    previous = readme.read_bytes()
    code, text = run('expire.py', 'delete', '--user-confirmed', rel(z('good')))
    case('expire: a README that is not UTF-8 stops delete before anything changes',
         code != 0 and (maintenance / z('good')).exists() and readme.read_bytes() == previous
         and 'UTF-8' in text, text)
    readme.write_bytes(b'# selftest\nline\n')
    os.chmod(readme, stat.S_IREAD)
    code, text = run('expire.py', 'delete', '--user-confirmed', rel(z('good')))
    os.chmod(readme, stat.S_IREAD | stat.S_IWRITE)
    leftovers = [p.name for p in maintenance.iterdir() if p.suffix in ('.tmp', '.expiring')]
    case('expire: a read-only README stops delete before anything changes',
         code != 0 and (maintenance / z('good')).exists() and readme.read_bytes() == b'# selftest\nline\n'
         and not leftovers and 'read-only' in text, text + str(leftovers))
    os.chmod(maintenance / z('good'), stat.S_IREAD)
    code, text = run('expire.py', 'delete', '--user-confirmed', rel(z('good')))
    os.chmod(maintenance / z('good'), stat.S_IREAD | stat.S_IWRITE)
    case('expire: a read-only ZIP stops delete and leaves the README bytes as they were',
         code != 0 and (maintenance / z('good')).exists() and readme.read_bytes() == b'# selftest\nline\n'
         and 'read-only' in text, text)
    code, text = run('expire.py', 'delete', '--user-confirmed', rel(z('good')))
    after = readme.read_bytes()
    case('expire: deletes a pushed archive and appends the note in the README\'s own line endings',
         code == 0 and not (maintenance / z('good')).exists() and after.startswith(b'# selftest\nline\n')
         and b'Expired' in after and z('good').encode() in after and b'\r\n' not in after, text)

    # A throwaway repository: the clean-tree check, and a branch with no remote-tracking upstream.
    repo = make(OUT / 'repo')

    def g(*args):
        return subprocess.run(['git', '-c', 'user.name=selftest', '-c', 'user.email=selftest@example.invalid', *args],
                              cwd=repo, capture_output=True, text=True)

    g('init', '-q', '-b', 'main')
    (repo / '.git' / 'info').mkdir(exist_ok=True)
    (repo / '.git' / 'info' / 'exclude').write_text('.local/\n', encoding='utf-8')  # ignored, as in the real repository
    (repo / 'a.txt').write_text('a', encoding='utf-8')
    g('add', 'a.txt')
    g('commit', '-q', '-m', 'one')
    case('pack: a clean tree counts as clean', archive_tmp.worktree_clean(repo) is True)
    g('config', 'status.showUntrackedFiles', 'no')
    (repo / 'new.txt').write_text('n', encoding='utf-8')
    case('pack: an untracked file is uncommitted work even when git config hides it',
         archive_tmp.worktree_clean(repo) is False)
    (repo / 'new.txt').unlink()
    g('update-index', '--skip-worktree', 'a.txt')
    (repo / 'a.txt').write_text('changed', encoding='utf-8')
    case('pack: a skip-worktree file counts as uncommitted work', archive_tmp.worktree_clean(repo) is False)
    g('update-index', '--no-skip-worktree', 'a.txt')
    g('checkout', '--', 'a.txt')
    g('update-index', '--assume-unchanged', 'a.txt')
    case('pack: an assume-unchanged file counts as uncommitted work', archive_tmp.worktree_clean(repo) is False)
    g('update-index', '--no-assume-unchanged', 'a.txt')
    case('pack: clean again once those are undone', archive_tmp.worktree_clean(repo) is True)
    stamp = os.stat(repo / 'a.txt')
    (repo / 'a.txt').write_text('b', encoding='utf-8')  # same size, and the old time stamp put back
    os.utime(repo / 'a.txt', ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    case('pack: a same-size change under the old time stamp counts as uncommitted work',
         archive_tmp.worktree_clean(repo) is False)
    (repo / 'a.txt').write_text('a', encoding='utf-8')
    os.utime(repo / 'a.txt', ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    (repo / 'a.txt').write_text('stashed', encoding='utf-8')
    g('stash', '-q')
    case('pack: a stash counts as uncommitted work', archive_tmp.worktree_clean(repo) is False)
    g('stash', 'drop', '-q')
    g('update-ref', 'MERGE_AUTOSTASH', 'HEAD')  # what `git merge --autostash` leaves while the merge is open
    case('pack: a merge autostash counts as uncommitted work', archive_tmp.worktree_clean(repo) is False)
    g('update-ref', '-d', 'MERGE_AUTOSTASH')
    case('pack: clean again once the autostash is gone', archive_tmp.worktree_clean(repo) is True)
    (OUT / 'same.txt').write_text('a', encoding='utf-8')
    (repo / 'a.txt').unlink()
    try:
        os.symlink(os.path.abspath(OUT / 'same.txt'), repo / 'a.txt')
    except OSError as error:  # Windows without the symlink privilege: say so rather than pass silently
        print(f'SKIP pack: a tracked file turned into a symlink ({error})')
    else:
        case('pack: a tracked file turned into a symlink to the same content counts as uncommitted work',
             archive_tmp.worktree_clean(repo) is False)
        (repo / 'a.txt').unlink()
    (repo / 'a.txt').write_text('a', encoding='utf-8')
    folder = repo / '.local' / 'reports' / 'maintenance' / 'f'
    folder.mkdir(parents=True)
    fake_archive('tmp-x.zip', g('rev-parse', 'HEAD').stdout.strip(), True, folder=folder)
    code, rows = listing(cwd=repo)
    only = rows.get('.local/reports/maintenance/f/tmp-x.zip', {})
    case('expire: with no remote-tracking upstream, list keeps everything',
         code == 0 and only.get('status') == 'keep' and 'upstream' in only.get('reason', ''), json.dumps(rows))
    code, text = run('expire.py', 'delete', '--user-confirmed', '.local/reports/maintenance/f/tmp-x.zip', cwd=repo)
    case('expire: ... and delete refuses it even when confirmed', code != 0 and (folder / 'tmp-x.zip').exists(), text)

    # The same repository with a local bare remote as its upstream (nothing leaves this test's folder).
    remote = make(OUT / 'remote.git')
    subprocess.run(['git', 'init', '-q', '--bare', str(remote.resolve())], capture_output=True)
    g('remote', 'add', 'origin', str(remote.resolve()))
    (repo / 'doc.md').write_text('See .local/reports/maintenance/f/tmp-ref.zip\n', encoding='utf-8')
    g('add', 'doc.md')
    g('commit', '-q', '-m', 'doc')
    g('push', '-q', '-u', 'origin', 'main')
    fake_archive('tmp-ref.zip', g('rev-parse', 'HEAD').stdout.strip(), True, folder=folder)
    code, rows = listing(cwd=repo)
    state = lambda name: rows.get(f'.local/reports/maintenance/f/{name}', {}).get('status')
    case('expire: with a remote-tracking upstream, a clean archive at a pushed commit is "pushed"',
         state('tmp-x.zip') == 'pushed', json.dumps(rows))
    case('expire: an archive that a committed file names is kept', state('tmp-ref.zip') == 'keep', json.dumps(rows))
    g('rm', '-q', '--cached', 'doc.md')
    code, rows = listing(cwd=repo)
    case('expire: ... also once that file is staged for deletion', state('tmp-ref.zip') == 'keep', json.dumps(rows))
    (repo / 'doc.md').unlink()
    code, rows = listing(cwd=repo)
    case('expire: ... and removed from the working tree, while HEAD still names it',
         state('tmp-ref.zip') == 'keep', json.dumps(rows))
    # Replace refs must not change what counts: a local commit made to look pushed, and a document blob made to
    # look as if it named nothing.
    g('commit', '-q', '--allow-empty', '-m', 'local only')
    local = g('rev-parse', 'HEAD').stdout.strip()
    tip = g('rev-parse', 'origin/main').stdout.strip()
    fake = g('commit-tree', g('rev-parse', 'origin/main^{tree}').stdout.strip(), '-p', local, '-m', 'fake').stdout.strip()
    g('replace', tip, fake)
    blob = g('rev-parse', 'origin/main:doc.md').stdout.strip()
    empty = subprocess.run(['git', 'hash-object', '-w', '--stdin'], cwd=repo, input='nothing here\n',
                           capture_output=True, text=True).stdout.strip()
    g('replace', '-f', blob, empty)
    fake_archive('tmp-local.zip', local, True, folder=folder)
    code, rows = listing(cwd=repo)
    case('expire: a replace ref cannot make an unpushed commit count as pushed',
         state('tmp-local.zip') == 'keep' and 'does not contain' in rows.get(
             '.local/reports/maintenance/f/tmp-local.zip', {}).get('reason', ''), json.dumps(rows))
    case('expire: a replace ref cannot hide a document that names an archive', state('tmp-ref.zip') == 'keep',
         json.dumps(rows))
    g('replace', '-d', tip)
    g('replace', '-d', blob)
    reports, real = repo / '.local' / 'reports', repo / '.local' / 'reports-real'
    reports.rename(real)
    try:
        if os.name == 'nt':
            import _winapi
            _winapi.CreateJunction(str(real.resolve()), str(reports))
        else:
            os.symlink(real.resolve(), reports, target_is_directory=True)
        code, text = run('expire.py', 'list', cwd=repo)
        case('expire: list stops at a junction above the maintenance folder',
             code != 0 and 'link or junction' in text and 'tmp-x.zip' not in text, text)
    finally:
        if os.path.lexists(reports):
            os.rmdir(reports) if os.name == 'nt' else os.unlink(reports)
        real.rename(reports)
finally:
    for path in reversed(mine):
        if linked(path):
            print(f'NOT REMOVED (a link or junction appeared on the way): {path}')
            continue
        try:
            shutil.rmtree(path, onexc=writable_retry)
        except OSError as error:
            print(f'NOT REMOVED: {path}: {error}')

print(json.dumps({'passed': sum(results), 'total': len(results)}))
sys.exit(0 if all(results) else 1)
