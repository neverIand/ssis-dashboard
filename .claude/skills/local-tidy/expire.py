"""Find, and with the user's yes delete, tmp scratch archives whose work has been pushed (the user's rule,
2 December 2026: keep a tmp scratch archive "until tasks are pushed").

Usage (repository root):
  python -B -I .claude/skills/local-tidy/expire.py list
  python -B -I .claude/skills/local-tidy/expire.py delete --user-confirmed ARCHIVE [ARCHIVE ...]

`list` sorts the archives; the user decides. `delete` refuses to run without --user-confirmed, which says the user
has said yes to each archive named, and it never deletes one that `list` would keep. So a wrong "pushed" can
mislead the user's decision but can never delete an archive by itself.

A tmp scratch archive is `.local/reports/maintenance/<folder>/tmp-<name>.zip`, exactly one folder deep, with its
manifest beside it. ARCHIVE must be written exactly as `list` prints it (relative, `/` or `\\` as separators).
The manifest is read strictly (no duplicate keys or paths, every hash and commit in full) and the ZIP is verified
against it before anything else: no duplicate member names; the file members exactly the manifest's, with the
recorded sizes and hashes; every local header agreeing with the central directory; every directory member empty
and intact; no member path that escapes the archive; and for an archive_tmp.py manifest also the directory list,
every member inside a listed run and the ZIP's own SHA-256. Git runs without replace refs, grafts or inherited
GIT_* settings.

How `list` sorts them:
- "pushed": the manifest records `head` (a full commit hash), `clean: true` and the ZIP's SHA-256, which
  archive_tmp.py pack records, so the runs' work was in `head`; and `head` is an ancestor of the branch's
  upstream, which must be a remote-tracking ref (refs/remotes/...). Read from the local ref, so fetch or push first
  if it may be stale.
- "needs the user's confirmation": an older archive without that record, or one packed with uncommitted work.
  The script cannot prove that work is pushed; `list` shows the newest commit at or before the packing second,
  the first commit strictly after it, and whether the upstream contains both, as evidence for the user.
- "keep", never deleted: no remote-tracking upstream; no readable manifest; a ZIP that fails verification or
  cannot be read; one that the repository names (its path or its file name, in the index, HEAD, the upstream,
  the working tree or an untracked file that is not ignored; in UTF-8, UTF-16 or UTF-32; any letter case or slash
  direction); a link or junction on its path.

`delete` re-checks each archive and stops before changing anything if the ZIP or README.md is read-only or the
README is not UTF-8 text. It renames the ZIP aside, writes the README with an "Expired" note (size, SHA-256, the
reason) appended as a new file renamed into place, then deletes the renamed ZIP. If a step fails, it puts back the
ZIP's name and the README's exact previous bytes, and says what it could not put back.
"""
import hashlib
import json
import os
import re
import secrets
import struct
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path.cwd()
MAINTENANCE = ROOT / '.local' / 'reports' / 'maintenance'
ZIP_NAME = re.compile(r'tmp-[A-Za-z0-9][A-Za-z0-9._-]*\.zip')
FOLDER = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?')
COMMIT = re.compile(r'[0-9a-f]{40}|[0-9a-f]{64}')
SHA256 = re.compile(r'[0-9a-f]{64}')
CONFIRM = "needs the user's confirmation"
# Git as the repository itself records it: no replace refs or grafts, and nothing inherited from GIT_* variables
# (GIT_DIR, GIT_INDEX_FILE, GIT_CONFIG_* and the like) that could point it at other state.
GIT_ENV = {key: value for key, value in os.environ.items() if not key.upper().startswith('GIT_')}
GIT_ENV.update(GIT_NO_REPLACE_OBJECTS='1', GIT_GRAFT_FILE=os.devnull)
LOCAL_HEADER = struct.Struct('<4sHHHHHIIIHH')


def git(*args, check=True, text=True, data=None):
    done = subprocess.run(['git', *args], capture_output=True, text=text, input=data, env=GIT_ENV)
    if check and done.returncode != 0:
        sys.exit(f'git {" ".join(args)} failed: {done.stderr}')
    return done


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


def archive_path(argument):
    """The archive an argument names, or None. Only the exact form `list` prints is accepted, so no '.', '..',
    empty part, trailing dot, space or separator, or absolute spelling can name the archive in a form the checks
    did not see."""
    parts = argument.replace('\\', '/').split('/')
    if len(parts) != 5 or parts[:3] != ['.local', 'reports', 'maintenance'] \
            or not FOLDER.fullmatch(parts[3]) or not ZIP_NAME.fullmatch(parts[4]):
        return None
    path = MAINTENANCE / parts[3] / parts[4]
    if linked_on_the_way(path):
        return None
    for folder, name in ((ROOT, '.local'), (ROOT / '.local', 'reports'), (ROOT / '.local' / 'reports', 'maintenance'),
                         (MAINTENANCE, parts[3]), (MAINTENANCE / parts[3], parts[4])):
        if name not in os.listdir(folder):  # the exact letter case, as stored
            return None
    return path if path.is_file() else None


def sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def no_duplicate_keys(pairs):
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError('duplicate key in the manifest')
    return dict(pairs)


def file_table(entries, sizes_required):
    """{path: (bytes or None, sha256)} from manifest file entries; refuses a duplicate path or a malformed entry,
    and an entry without its size where the format records sizes."""
    table = {}
    for entry in entries:
        path, digest, size = entry['path'], entry['sha256'], entry.get('bytes')
        if not isinstance(path, str) or not isinstance(digest, str) or not SHA256.fullmatch(digest) \
                or not (size is None and not sizes_required or type(size) is int and size >= 0):
            raise ValueError(f'malformed file entry: {entry!r}')
        if path in table:
            raise ValueError(f'the manifest lists {path} twice')
        table[path] = (size, digest)
    return table


def load_manifest(path):
    """The manifest beside an archive, normalised, or None if there is none. A manifest that cannot be read or
    has an unexpected shape raises, and the archive is then kept."""
    candidates = [path.with_name(path.stem + '-manifest.json'), path.with_name(path.stem + '.manifest.json')]
    if len(list(path.parent.glob('tmp-*.zip'))) == 1:
        candidates.append(path.with_name('tmp-manifest.json'))
    for candidate in candidates:
        if not os.path.lexists(candidate):
            continue
        if is_link(candidate) or not candidate.is_file():
            raise ValueError(f'{candidate.name} is not a plain file')
        data = json.loads(candidate.read_text(encoding='utf-8'), object_pairs_hook=no_duplicate_keys)
        if isinstance(data, dict) and isinstance(data.get('files'), list):  # archive_tmp.py pack
            head, clean, zip_sha = data.get('head'), data.get('clean'), data.get('zip_sha256')
            runs, directories, when = data['runs'], data['directories'], data.get('packed_at_time')
            if not (head is None or isinstance(head, str) and COMMIT.fullmatch(head)) \
                    or not (clean is None or isinstance(clean, bool)) \
                    or not (zip_sha is None or isinstance(zip_sha, str) and SHA256.fullmatch(zip_sha)) \
                    or not (isinstance(runs, list) and all(isinstance(r, str) and FOLDER.fullmatch(r) for r in runs)) \
                    or not (isinstance(directories, list) and all(isinstance(d, str) for d in directories)) \
                    or len(set(directories)) != len(directories) or not (when is None or isinstance(when, str)):
                raise ValueError(f'{candidate.name} has a malformed field')
            return {'files': file_table(data['files'], True), 'directories': directories, 'runs': runs,
                    'head': head, 'clean': clean, 'time': when, 'zip_sha256': zip_sha, 'name': candidate.name}
        if isinstance(data, list):  # 22 November format: path, bytes, sha256
            return {'files': file_table(data, True), 'name': candidate.name}
        if isinstance(data, dict):  # 8 November format: path -> sha256, no sizes
            return {'files': file_table(({'path': k, 'sha256': v} for k, v in data.items()), False),
                    'name': candidate.name}
        raise ValueError(f'{candidate.name} has an unexpected shape')
    return None


def verify(path, manifest):
    """None if the ZIP matches the manifest; otherwise why not. Any failure to read counts as a mismatch."""
    try:
        if manifest.get('zip_sha256') and sha(path) != manifest['zip_sha256']:
            return "the ZIP's SHA-256 differs from the one recorded in the manifest"
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            names = [info.filename for info in infos]
            if len(names) != len(set(names)):
                return 'duplicate member names'
            if {n for n in names if not n.endswith('/')} != set(manifest['files']):
                return 'file members differ from the manifest'
            if 'directories' in manifest and \
                    {n for n in names if n.endswith('/')} != {d + '/' for d in manifest['directories']}:
                return 'directory members differ from the manifest'
            with open(path, 'rb') as raw:  # each local header must agree with the central directory
                for info in infos:
                    raw.seek(info.header_offset)
                    signature, _, flags, method, _, _, crc, packed, size, _, _ = \
                        LOCAL_HEADER.unpack(raw.read(LOCAL_HEADER.size))
                    if signature != b'PK\x03\x04' or flags & 0x08 or method != info.compress_type \
                            or (crc, packed, size) != (info.CRC, info.compress_size, info.file_size):
                        return f'local header disagrees with the central directory: {info.filename}'
            runs = manifest.get('runs')
            for info in infos:
                name = info.filename
                parts = name.rstrip('/').split('/')
                if name.startswith('/') or '\\' in name or ':' in name or '..' in parts or '' in parts:
                    return f'member path escapes the archive: {name}'
                # A new archive lists its runs: every member must lie inside one. Older archives packed the whole of
                # .local/tmp, loose files included, and always need the user's confirmation anyway.
                if runs is not None and parts[0] not in runs:
                    return f'member outside the listed runs: {name}'
                data = archive.read(info)  # checks the CRC of every member, directories included
                if name.endswith('/'):
                    if data or info.file_size:
                        return f'directory member holds data: {name}'
                    continue
                size, digest = manifest['files'][name]
                if len(data) != info.file_size or size is not None and size != len(data) \
                        or hashlib.sha256(data).hexdigest() != digest:
                    return f'member differs: {name}'
    except Exception as error:  # a damaged ZIP of any kind (zlib, CRC, truncation, unsupported method) is kept
        return f'cannot read: {type(error).__name__}: {error}'
    return None


def searchable(data):
    """Bytes prepared for finding an ASCII path in any of UTF-8, UTF-16 or UTF-32, with or without a byte-order
    mark: dropping every NUL byte turns the ASCII letters of UTF-16 and UTF-32 text into plain ASCII runs; then
    letters are lower-cased and any run of slashes or backslashes becomes one '/'."""
    return re.sub(rb'[\\/]+', b'/', data.replace(b'\0', b'')).lower()


def reference_texts(upstream):
    """What the repository says, by path: every blob in the index, in HEAD's tree and in the upstream's tree, plus
    the working-tree copy of those paths and of every untracked file that is not ignored, where it is a plain file.
    So a file marked skip-worktree, staged for deletion or missing from the working tree still counts."""
    blobs = {}  # path -> set of blob names
    for record in git('ls-files', '-s', '-z', text=False).stdout.split(b'\0'):
        if record:
            meta, _, name = record.partition(b'\t')
            mode, blob, _ = meta.split(b' ')
            if mode != b'160000':  # a submodule entry names a commit, not a blob
                blobs.setdefault(name, set()).add(blob)
    for ref in ('HEAD', upstream):
        if ref and git('rev-parse', '--verify', '--quiet', ref, check=False).returncode == 0:
            for record in git('ls-tree', '-r', '-z', '--full-tree', ref, text=False).stdout.split(b'\0'):
                if record:
                    meta, _, name = record.partition(b'\t')
                    _, kind, blob = meta.split(b' ')
                    if kind == b'blob':
                        blobs.setdefault(name, set()).add(blob)
    for name in git('ls-files', '--others', '--exclude-standard', '-z', text=False).stdout.split(b'\0'):
        if name:
            blobs.setdefault(name, set())
    unique = sorted({blob for names in blobs.values() for blob in names})
    batch = git('cat-file', '--batch', text=False, data=b''.join(blob + b'\n' for blob in unique)).stdout
    contents, offset = {}, 0
    for blob in unique:
        end = batch.index(b'\n', offset)
        header = batch[offset:end].split(b' ')
        if header[0] != blob or len(header) != 3:
            sys.exit(f'git cat-file returned an unexpected header for {blob.decode()}')
        size = int(header[2])
        contents[blob] = batch[end + 1:end + 1 + size]
        offset = end + 1 + size + 1
    texts = []
    for name, names in blobs.items():
        parts = [contents[blob] for blob in sorted(names)]
        path = ROOT / name.decode('utf-8', 'surrogateescape')
        if path.is_file() and not linked_on_the_way(path):
            parts.append(path.read_bytes())
        texts.append((name.decode('utf-8', 'replace'), searchable(b'\n'.join(parts))))
    return texts


def contains(upstream, commit):
    return bool(commit) and upstream is not None and \
        git('merge-base', '--is-ancestor', commit, upstream, check=False).returncode == 0


def upstream_ref():
    done = git('rev-parse', '--symbolic-full-name', '@{upstream}', check=False)
    ref = done.stdout.strip() if done.returncode == 0 else ''
    return ref if ref.startswith('refs/remotes/') else None


def around(commits, second):
    """From (committer time, hash) pairs in git log order (newest first), the newest commit at or before the
    packing second and the first commit strictly after it. A commit in the packing second itself counts as before,
    so the commit reported as after can never predate the packing."""
    before = [c for c in commits if c[0] <= second]
    after = [c for c in commits if c[0] > second]
    return (max(before, key=lambda c: c[0])[1] if before else None,
            min(after, key=lambda c: c[0])[1] if after else None)


def judge(path, upstream, texts):
    row = {'archive': path.relative_to(ROOT).as_posix(), 'bytes': path.stat().st_size, 'status': 'keep'}
    if upstream is None:
        row['reason'] = 'the branch has no remote-tracking upstream, so nothing counts as pushed'
        return row
    try:
        manifest = load_manifest(path)
    except Exception as error:
        row['reason'] = f'manifest cannot be read: {type(error).__name__}: {error}'
        return row
    if manifest is None:
        row['reason'] = 'no manifest beside it'
        return row
    row['manifest'] = manifest['name']
    problem = verify(path, manifest)
    if problem:
        row['reason'] = 'ZIP does not match its manifest: ' + problem
        return row
    needles = (row['archive'].lower().encode('ascii'), path.name.lower().encode('ascii'))
    references = [name for name, text in texts if any(needle in text for needle in needles)]
    if references:
        row['reason'], row['tracked_references'] = 'named in the repository', references
        return row
    if manifest.get('head') and manifest.get('clean') is True and manifest.get('zip_sha256'):
        row['packed_at'] = manifest['head']
        if contains(upstream, manifest['head']):
            row['status'], row['reason'] = 'pushed', 'packed on a clean tree at a commit the upstream contains'
        else:
            row['reason'] = 'packed at a commit the upstream does not contain yet'
        return row
    seconds = datetime.fromisoformat(manifest['time']).timestamp() if manifest.get('time') else path.stat().st_mtime
    log = git('log', '--format=%ct %H', 'HEAD').stdout.split('\n')
    before, after = around([(int(t), h) for t, h in (line.split() for line in log if line)], int(seconds))
    row.update({'last_commit_before': before, 'first_commit_after': after,
                'upstream_contains_both': contains(upstream, before) and contains(upstream, after)})
    row['status'] = CONFIRM
    row['reason'] = ('no record of a clean tree at packing, so the script cannot prove the runs\' work is pushed; '
                     'the commits around the ZIP\'s time are evidence for the user')
    return row


def safe_judge(path, upstream, texts):
    try:
        return judge(path, upstream, texts)
    except Exception as error:  # one damaged archive must not hide the others
        return {'archive': str(path), 'status': 'keep', 'reason': f'cannot judge: {type(error).__name__}: {error}'}


def archives():
    link = linked_on_the_way(MAINTENANCE)
    if link:
        sys.exit(f'STOP: {link} is a link or junction; nothing was listed')
    found = []
    if MAINTENANCE.is_dir():
        for folder in sorted(MAINTENANCE.iterdir()):
            if folder.is_dir() and not is_link(folder):
                for item in sorted(folder.glob('tmp-*.zip')):
                    path = archive_path(f'.local/reports/maintenance/{folder.name}/{item.name}')
                    if path:
                        found.append(path)
    return found


def replace_bytes(path, data):
    """Write data to a new file and rename it over path, so a link or hard link at path is replaced, never written
    through. The temporary file is removed if anything fails."""
    temporary = path.with_name(path.name + '.' + secrets.token_hex(4) + '.tmp')
    created = False
    try:
        with open(temporary, 'xb') as stream:
            created = True
            stream.write(data)
        os.replace(temporary, path)
    except OSError:
        if created:  # never remove a file this call did not create
            temporary.unlink(missing_ok=True)
        raise


def delete(path, row, upstream):
    readme = path.with_name('README.md')
    if os.path.lexists(readme) and (is_link(readme) or not readme.is_file()):
        sys.exit(f'STOP: {readme} is not a plain file')
    for target in (path, readme):  # stop before changing anything rather than undo halfway
        if target.exists() and not os.access(target, os.W_OK):
            sys.exit(f'STOP: {target} is read-only; nothing was changed')
    old = readme.read_bytes() if readme.exists() else None
    if old is not None:
        try:
            if b'\0' in old:
                raise UnicodeError('it holds NUL bytes')
            old.decode('utf-8')
        except UnicodeError as error:
            sys.exit(f'STOP: {readme} is not UTF-8 text ({error}); nothing was changed')
    newline = '\r\n' if old and b'\r\n' in old else '\n'  # keep the README's own line endings
    digest, size = sha(path), path.stat().st_size
    aside = path.with_name(path.name + '.expiring')
    if os.path.lexists(aside):
        sys.exit(f'STOP: {aside} already exists')
    note = (f"\n\n## Expired {datetime.now(timezone.utc).strftime('%Y-%m-%d')}\n\n"
            f"`{path.name}` ({size:,} bytes, SHA-256 `{digest}`) was deleted under the user's rule of 2 December 2026 "
            f"(keep a tmp scratch archive until its work is pushed): {row['reason']}"
            f"{'' if row['status'] == 'pushed' else ', and the user confirmed it'}. Upstream: `{upstream}`. "
            f"The manifest `{row.get('manifest')}` still lists what it held; its restore command no longer applies.\n")
    note = note.replace('\n', newline).encode('utf-8')
    try:
        os.rename(path, aside)
    except OSError as error:
        sys.exit(f'STOP: cannot rename {path.name}: {error}; nothing was changed')
    try:
        replace_bytes(readme, (old if old is not None else f'# {path.parent.name}{newline}'.encode('utf-8')) + note)
    except OSError as error:
        try:
            os.rename(aside, path)
        except OSError as again:
            sys.exit(f'STOP: cannot write {readme}: {error}; and cannot rename {aside.name} back: {again}')
        sys.exit(f'STOP: cannot write {readme}: {error}; the archive and README are unchanged')
    try:
        aside.unlink()
    except OSError as error:
        left = []
        try:
            os.rename(aside, path)
        except OSError as again:
            left.append(f'{aside.name} could not be renamed back ({again})')
        try:
            if old is None:
                readme.unlink()
            else:
                replace_bytes(readme, old)
        except OSError as again:
            left.append(f'README.md still carries the Expired note ({again})')
        sys.exit(f'STOP: cannot delete {path.name}: {error}; ' +
                 ('; '.join(left) if left else 'the archive and the README bytes are as before'))
    print(json.dumps({'deleted': row['archive'], 'bytes': size, 'sha256': digest, 'status': row['status']}))


def main():
    args = sys.argv[1:]
    if args == ['list']:
        found = archives()
        upstream = upstream_ref()
        texts = reference_texts(upstream)
        rows = [safe_judge(path, upstream, texts) for path in found]
        print(json.dumps({'upstream': upstream, 'archives': rows}, indent=1))
    elif len(args) >= 2 and args[0] == 'delete':
        if '--user-confirmed' not in args:
            sys.exit('STOP: every deletion needs the user\'s yes for each archive; pass --user-confirmed once they '
                     'have given it')
        names = [a for a in args[1:] if a != '--user-confirmed']
        upstream = upstream_ref()
        texts = reference_texts(upstream)
        for name in names:
            path = archive_path(name)
            if path is None:
                sys.exit(f'STOP: {name} is not written as .local/reports/maintenance/<folder>/tmp-*.zip '
                         'for an existing archive with no link on its path')
            row = safe_judge(path, upstream, texts)
            if row['status'] in ('pushed', CONFIRM):
                delete(path, row, upstream)
            else:
                sys.exit(f'STOP: {row["archive"]} may not be deleted: {json.dumps(row)}')
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
