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


def check_trace(trace, *, version, role, step, session, reply):
    """Check links in the portable receipt even when native files remain with the project."""
    expected = {'trajectory.json', 'trajectory.atif.jsonl', 'trajectory.atif-e.jsonl', 'codex.txt'}
    files = trace.get('files', {})
    refs = trace.get('reply', {})
    require(trace.get('verified') is True and not trace.get('problems') and trace.get('role') == role
            and trace.get('harbor') == version and trace.get('step') == step and not trace.get('conversion')
            and trace.get('requested') == trace.get('observed') == ['1', '2'] and trace.get('session') == session
            and refs.get('sha256') == hashlib.sha256(reply.encode()).hexdigest()
            and all(type(refs.get(k)) is int and refs[k] > 0 for k in ('stdout_line', 'rollout_line'))
            and set(trace.get('views', {})) == {'1', '2'}
            and all(type(view.get('step')) is int and view['step'] > 0 for view in trace['views'].values())
            and expected <= files.keys() and len(files) == len(expected) + 1
            and sum(k.startswith('sessions/') and k.endswith('.jsonl') for k in files) == 1
            and all(re.fullmatch('[a-f0-9]{64}', v) for v in files.values()),
            'Missing or inconsistent native trace receipt')
