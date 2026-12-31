"""Private workspace receipts for project transfers. No mount or checkout access is added."""
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

from checkpoint import fingerprint
from records import digest, read, require, write


def manifest(root, readonly=False):
    """Include empty directories, executable bits and every file in the declared tree."""
    require(root.is_dir() and not root.is_symlink(), 'Select a direct workspace directory')
    rows, stack = {}, [root]
    while stack:
        p = stack.pop()
        before = p.lstat()
        mode = stat.S_IMODE(before.st_mode)
        require(not mode & 0o7000 and (not readonly or not mode & 0o222), 'Unexpected permissions')
        key = p.relative_to(root).as_posix()
        if stat.S_ISDIR(before.st_mode):
            stack.extend(p.iterdir())
            rows[key] = dict(mode=mode, kind='directory')
        else:
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'Expected unlinked regular files')
            rows[key] = dict(mode=mode, kind='file', size=before.st_size, sha256=digest(p))
        after = p.lstat()
        require((before.st_ino, before.st_mode, before.st_mtime_ns, before.st_size) ==
                (after.st_ino, after.st_mode, after.st_mtime_ns, after.st_size), 'Workspace changed during scan')
    return rows


def register_scan(actions):
    p = actions.add_parser('workspace', help='Record a declared tree or verify a read-only handoff')
    p.add_argument('tree', type=Path)
    p.add_argument('--receipt', type=Path, required=True)
    p.add_argument('--verify', metavar='EXPECTED_SHA256')
    p.add_argument('--scan-seconds', type=int, default=30)
    p.add_argument('--read-only', action='store_true')
    p.add_argument('--mounts', type=Path, help='Private Docker inspect Mounts array for the handoff')
    p.add_argument('--destination', help='Expected read-only volume destination')


def compare(expected, received, readonly):
    modes = {k: dict(v, mode=v['mode'] & ~0o222) for k, v in expected.items()} if readonly else expected
    require(received == modes, 'Workspace contents or permissions differ')


def scan(args, *, runner=None):
    """Only this subprocess has the extended deadline. A timeout kills and reaps it."""
    require(0 < args.scan_seconds <= 300 and not args.tree.is_symlink()
            and not args.receipt.resolve().is_relative_to(args.tree.resolve()), 'Invalid scan selection')
    require(args.verify or not args.read_only, 'Read-only handoff needs a prior receipt')
    if getattr(args, 'mounts', None) or getattr(args, 'destination', None):
        require(args.read_only and args.mounts and args.destination, 'Select one read-only destination')
        check_mount(read(args.mounts), args.destination)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'entries.json'
        if runner is None:
            runner = [sys.executable, '-IB', str(Path(__file__).parent), '_manifest']
        subprocess.run([*runner, str(args.tree), str(path), str(int(args.read_only))],
                       timeout=args.scan_seconds, check=True, capture_output=True)
        actual = read(path)
        if args.verify:
            expected = read(args.receipt)
            require(fingerprint(expected) == args.verify, 'Wrong workspace receipt')
            compare(expected, actual, args.read_only)
        else:
            write(args.receipt, actual, new=True)
    return dict(entries=len(actual), sha256=fingerprint(actual), verified=bool(args.verify))


def check_mount(mounts, destination):
    """For the isolated reader with a single volume supplied by the project."""
    require(len(mounts) == 1 and mounts[0]['Destination'] == destination
            and mounts[0]['Type'] == 'volume' and mounts[0]['RW'] is False,
            'Expected one declared read-only volume')
