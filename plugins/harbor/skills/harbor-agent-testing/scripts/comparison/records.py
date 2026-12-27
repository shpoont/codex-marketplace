"""Small, strict primitives for private, project-owned run records."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    require(path.is_file() and not path.is_symlink(), f'Missing or unsafe file: {path.name}')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def snapshot(root):
    require(root.is_dir() and not root.is_symlink(), f'Missing or unsafe directory: {root.name}')
    files = {}
    pending = [root]
    while pending:
        for path in sorted(pending.pop().iterdir()):
            require(not path.is_symlink(), f'Linked input or evidence: {path.name}')
            if path.is_dir():
                pending.append(path)
            else:
                files[path.relative_to(root).as_posix()] = digest(path)
    return files


def identifier(value):
    require(isinstance(value, str) and re.fullmatch('[a-z0-9][a-z0-9_-]*', value),
            'Use a lowercase case or job identifier without paths')
    return value


def child(root, name):
    """Only resolve relative, canonical paths without linked components."""
    require(isinstance(name, str) and name and '\\' not in name
            and not Path(name).is_absolute() and all(x not in ('', '.', '..') for x in name.split('/')),
            'Expected an ordinary relative path')
    path = root
    for part in name.split('/'):
        path = path / part
        require(not path.is_symlink(), f'Linked component: {part}')
    return path


def _unique(items):
    result = {}
    for name, value in items:
        require(name not in result, 'Duplicate JSON field')
        result[name] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=_unique,
                      parse_constant=lambda value: require(False, 'Non-finite JSON value'))


def read(path):
    require(path.is_file() and not path.is_symlink(), f'Missing or unsafe record: {path.name}')
    return decode(path.read_bytes())


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + '\n').encode()


def write(path, obj, *, new=False):
    """Publish a complete file. New evidence must never overwrite another attempt."""
    require(not path.is_symlink(), f'Linked output: {path.name}')
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(encode(obj))
            out.flush()
            os.fsync(out.fileno())
            if new:
                os.link(tmp, path)
            else:
                os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
