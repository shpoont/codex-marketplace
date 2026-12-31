"""Local health checks and exclusive ownership of an attempt directory."""
from contextlib import contextmanager
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import time

from records import read, require, write


@contextmanager
def owner(output, *, read_only=False):
    """A running child inherits this lock even when the calling terminal goes away."""
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            mode = fcntl.LOCK_SH if read_only else fcntl.LOCK_EX
            fcntl.flock(fd, mode | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Comparison still active. Follow events.json without dispatching again') from None
        yield fd
    finally:
        # Do not explicitly unlock the shared file description while the child holds it.
        os.close(fd)


def monitor(worker, health, emit, stall_after, clock=time.monotonic):
    """Never infer success or kill a job from elapsed time or log silence."""
    require(math.isfinite(stall_after) and stall_after > 0, 'Invalid stall notification interval')
    changed, prior, quiet = clock(), health(), False
    while True:
        try:
            return worker.wait(timeout=min(5, stall_after / 3))
        except subprocess.TimeoutExpired:
            current = health()
            if current != prior:
                prior, changed = current, clock()
                if quiet:
                    emit('progress-resumed')
                    quiet = False
            elif not quiet and clock() - changed >= stall_after:
                emit('stalled')
                quiet = True


def activity(work):
    """Only stat local progress files. No polling of inference, Docker or full logs."""
    paths = [work / 'launcher.log', work / 'native/inputs.json', work / 'native/isolation.json',
             work / 'native/cleanup.json', work / 'native/summary.json',
             work / 'native/jobs/comparison/job.log']
    return [(s.st_mtime_ns, s.st_size) for path in paths if path.is_file() for s in (path.stat(),)]


def event(output, kind, completed, total, job=None, action=None, *, public=True):
    path = output / 'events.json'
    events = read(path) if path.exists() else []
    entry = dict(event=kind, completed=completed, total=total,
                 evidence=str(Path(job['id']) if job else Path('results.json')))
    if job:
        entry.update(job=job['id'], case=job['case'], round=job['round'])
    if action:
        entry['action'] = action
    events.append(dict(entry, at=time.time()))
    write(path, events)
    if public:
        print(json.dumps(entry), flush=True)
