"""One project entry point for supported native tasks and private records."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from calibration import add_calibration, bind
from delivery import selection
from plan import BOOTSTRAP, config, controller_roles, prepare, resolve, validate_jobs, validate_spec
from records import child, digest, read, require, snapshot, write
from status import status


def register(actions):
    p = actions.add_parser('install', help='Export a self-contained project command outside the checkout')
    p.add_argument('destination', type=Path)
    p = actions.add_parser('suite', help='Prepare, freeze and run a project spec, or resume its frozen run')
    add_calibration(p)
    p.add_argument('spec', type=Path)
    p.add_argument('--profile', required=True, type=Path)
    p.add_argument('--state', required=True, type=Path, help='Private, new directory outside the project')
    p.add_argument('--live', action='store_true')
    p.add_argument('--resume', action='store_true')
    p.add_argument('--base-archive', type=Path, help='Explicit qualified OCI source for new tasks only')


def install(path):
    source = Path(__file__).parent
    require(source.is_dir() and not path.is_symlink(), 'Install from the reviewed source directory')
    with zipfile.ZipFile(path, 'x') as out:
        for p in sorted(source.glob('*.py')):
            out.writestr(zipfile.ZipInfo(p.name), p.read_bytes())
    print(json.dumps(dict(command=path.name, sha256=digest(path))))
    return 0


def sources(root, spec):
    files = {spec['protocol']: digest(child(root, spec['protocol']))}
    for job in spec['jobs']:
        require('reuse' not in job, 'Keep historical baseline reuse on the frozen comparison command')
        if 'skill' in job:
            files[job['skill']['path']] = selection(root, job)
        path = job['task']
        files[path] = snapshot(child(root, path))
    return dict(spec=spec, files=files)


def stage(root, spec, profile, runtime, directory, archive):
    protocol = child(directory, spec['protocol'])
    protocol.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(child(root, spec['protocol']), protocol)
    targets = {}
    for job in spec['jobs']:
        if 'skill' in job:
            path = job['skill']['path']
            dest = child(directory, path)
            if not dest.exists():
                shutil.copytree(child(root, path), dest, symlinks=True)
            require(selection(root, job) == selection(directory, job), 'Skill changed during preparation')
        name = job['task']
        source = child(root, name)
        if name not in targets:
            cfg = config(source)
            if cfg['environment'].get('docker_image'):
                shutil.copytree(source, child(directory, name), symlinks=True)
                targets[name] = (name, None)
            else:
                require(runtime.bootstrap == BOOTSTRAP and 'egress_image' not in job,
                        'Keep existing pins. New tasks require a current profile.')
                dest = directory / ('prepared-' + str(len(targets)))
                cmd = [sys.executable, '-IB', profile / 'project_runtime.py', 'prepare',
                       '--task', source, '--output', dest]
                if archive:
                    cmd.extend(['--base-archive', archive])
                result = subprocess.run(cmd, capture_output=True)
                if result.returncode:
                    if b'read:packages' in result.stderr:
                        raise ValueError('Docker needs GHCR read:packages access. ChatGPT sign-in is separate.')
                    raise ValueError('Preparation failed. Check the selected task with project_runtime.py assess.')
                targets[name] = (str((dest / source.name).relative_to(directory)),
                                 read(dest / 'harbor-controller.json')['image'])
        job['task'], pin = targets[name]
        if pin:
            agent, reviewers = controller_roles(config(directory / job['task']))
            if agent or any(reviewers.values()):
                job['egress_image'] = pin
    return prepare(directory, spec, runtime)


class Milestones(io.TextIOBase):
    """Keep assignment details in the original event ledger."""
    def __init__(self, stream):
        self.stream = stream

    def write(self, text):
        if text.strip():
            event = json.loads(text)
            if 'event' in event:
                safe = {k: event[k] for k in ('event', 'completed', 'total')}
                print(json.dumps(safe), file=self.stream, flush=True)
        return len(text)


def suite(args, execute):
    root, state = args.spec.resolve().parent, args.state.absolute()
    profile = args.profile.resolve()
    require(not state.is_symlink() and not state.resolve().is_relative_to(root)
            and not state.resolve().is_relative_to(profile)
            and not any((p / '.codex-plugin/plugin.json').exists() for p in state.resolve().parents),
            'Choose private storage outside the checkout, profile and plugin')
    runtime = resolve(profile, profile / '.harbor-runtime')
    declared = read(args.spec)
    spec = json.loads(json.dumps(declared))
    validate_spec(spec)
    # Resolve before freezing. Explicit session settings stay authoritative.
    for job in spec['jobs']:
        if job.get('session') == 'auto':
            require(job['role'] == 'participant', 'Automatic sessions apply to participants only')
            steps = config(child(root, job['task'])).get('steps', [])
            job['session'] = 'continue' if len(steps) > 1 else 'fresh'
    validate_jobs(spec['jobs'])
    require(spec['harbor'] == runtime.harbor, 'Select the original project profile')
    original = sources(root, declared)
    lock, run = state / 'frozen.json', state / 'run'
    if args.resume:
        require(not args.base_archive and read(state / 'source.json') == original
                and read(state / 'binding.json') == {'lock': digest(lock), 'source': digest(state / 'source.json')},
                'Restore original inputs or start a separate suite')
    else:
        require(not state.exists(), 'Preserve this attempt. Resume or choose a new state directory.')
        require(args.live or all(j['role'] == 'control' for j in spec['jobs']),
                'Participant execution requires authorization and --live')
        require('calibration' not in spec or args.calibration is not None,
                'Supply --calibration CONTROL_STATE/run before preparing generated participants.')
        with tempfile.TemporaryDirectory(dir=state.parent) as tmp:
            directory = Path(tmp)
            write(directory / 'source.json', original, new=True)
            plan = stage(root, spec, profile, runtime, directory, args.base_archive)
            require(sources(root, read(args.spec)) == read(directory / 'source.json'),
                    'Source changed during preparation')
            bind(plan, directory, args.calibration, freezing=True)
            write(directory / 'frozen.json', plan, new=True)
            write(directory / 'binding.json', dict(lock=digest(directory / 'frozen.json'),
                  source=digest(directory / 'source.json')), new=True)
            directory.rename(state)
    command = ['resume' if args.resume and run.exists() else 'run', str(lock),
               '--profile', str(profile), '--output', str(run)]
    if args.calibration is not None:
        command.extend(['--calibration', str(args.calibration)])
    if args.live:
        command.append('--live')
    # Legacy progress messages contain reviewer assignments and private paths.
    # The event ledger keeps details. Publish only bounded milestones.
    with contextlib.redirect_stdout(Milestones(sys.stdout)), contextlib.redirect_stderr(io.StringIO()):
        code = execute(command)
    if code == 2:
        print('Execution blocked. Check the original profile, dispatch and private receipts.', file=sys.stderr)
    if run.is_dir():
        print(json.dumps(status(lock, run, calibration=args.calibration)))
    return code
