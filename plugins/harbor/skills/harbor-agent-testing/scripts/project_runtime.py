"""Export a reviewed Harbor profile, check it offline or run project cases.

Keep this file, runtime.json, requirements.lock and (for local sources) the
reviewed archive together. The project's own launcher can call checked() to
get the interpreter and recipe paths, without depending on an installed plugin.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile


ROOT = Path(__file__).resolve().parent
EXPORTED = (ROOT / 'runtime.json').is_file()
REPAIR = 'Use setup in a fresh cache or restore the reviewed inputs.'
# The project retains this bootstrap with its reviewed profile. Changing a
# version or a source in runtime.json alone cannot silently select new code.
LEGACY_BOOTSTRAP = 'c74a90e1ccb378e761e86cac7aec6ca5e80ee0d517b8de3b698c47fd36842d8c'
PROFILES = {
    '0.31.0': 'a71618332551d5dd858a2de4bb519c836d484274c5a19a153e85e9f1ef911b59',
    '0.25.0': '7856aac91bbd617cdb6fc2580f41003d736dd722cfc762b5df39377f17bbee01',
    '0.28.0': 'a220f6179df3d69b643da78119b3fd2ff528da5cb91240bcdc07b89e685d6222',
}


CURRENT = {
    'current-0.25.0': '52588ead8d6fb0492c63e7543947f9d5d2a95345bc6fcfb34179eaacbb6c887c',
    'current-0.28.0': '328f50020b8ce23eff6ce4de3f80a8989ebfe1b40259ac519156497f1fdacc34',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verified(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'Missing or linked {path.name}. {REPAIR}')
    data = path.read_bytes()
    if sha(data) != digest:
        raise ValueError(f'{path.name} digest mismatch. {REPAIR}')
    return data


def requirements(data):
    return {re.sub(r'[-_.]+', '-', k).lower(): v for k, v in
            re.findall(r'(?m)^([a-zA-Z0-9._-]+)==(\S+)', data.decode())}


def read_profile(root, name='runtime.json'):
    path = root / name
    if path.is_symlink() or not path.is_file():
        raise ValueError('Restore the project runtime.json from version control.')
    raw = path.read_bytes()
    if sha(raw) not in (*PROFILES.values(), *CURRENT.values()):
        raise ValueError('Unrecognized runtime.json. Restore the reviewed project profile and bootstrap.')
    profile = json.loads(raw)
    if EXPORTED and sha(raw) != CURRENT.get('current-' + profile['harbor'], PROFILES['0.31.0']):
        raise ValueError('Restore the original reviewed bootstrap for this profile.')
    pins = requirements(verified(root / 'requirements.lock', profile['requirements_sha256']))
    if pins.get('harbor') != profile['harbor']:
        raise ValueError('Harbor version and requirements disagree. Restore the matching profile.')
    return profile


def unpack(archive, profile, dest=None):
    data = verified(archive, profile['archive_sha256'])
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        for item in z.infolist():
            name = item.filename
            p = PurePosixPath(name)
            if (not p.parts or name != str(p) or p.is_absolute() or '..' in p.parts
                    or '\\' in name or stat.S_ISLNK(item.external_attr >> 16)):
                raise ValueError('Unsafe recipe path. Restore the reviewed archive.')
        if len(set(names)) != len(names) or 'manifest.json' not in names:
            raise ValueError('Duplicate entries or missing recipe manifest.')
        raw = z.read('manifest.json')
        if sha(raw) != profile['manifest_sha256']:
            raise ValueError('Recipe manifest digest mismatch. Restore the matching archive.')
        manifest = json.loads(raw)
        if set(names) != set(manifest) | {'manifest.json'} or 'manifest.json' in manifest:
            raise ValueError('Archive differs from the declared file set.')
        for name, digest in manifest.items():
            if sha(z.read(name)) != digest:
                raise ValueError(f'Invalid recipe member {name}. {REPAIR}')
        if dest is None:
            return data
        dest.mkdir()
        # Docker uploads can preserve host modes but change ownership. Keep
        # the outer cache private, while making *public recipe inputs* readable
        # by the non-root agent even when setup runs under umask 077.
        z.extractall(dest)
        for path in dest.rglob('*'):
            path.chmod(0o755 if path.is_dir() else 0o644)


def export_profile(version, output, *, historical=False):
    """Create new, independently recoverable project inputs without running any recipe."""
    assets = ROOT.parent / 'assets'
    source = assets / 'profiles' / version
    if not source.is_dir() or ROOT.name != 'scripts':
        raise ValueError('Export from the installed skill. Use the existing project copy for setup or check.')
    outside_plugin(output)
    if historical and version == '0.31.0':
        raise ValueError('For an older 0.31.0 export, restore its original recorded files.')
    current = not historical
    updated = current and version != '0.31.0'
    name = 'current.json' if updated else 'runtime.json'
    binding = CURRENT['current-' + version] if updated else PROFILES[version]
    profile = read_profile(source, name)
    if profile['harbor'] != version:
        raise ValueError('Profile directory and Harbor version disagree.')
    # Legacy comparisons freeze the bootstrap's bytes as part of their identity.
    helper = (Path(__file__).read_bytes() if current else
              verified(assets / 'profiles/legacy-bootstrap.py', LEGACY_BOOTSTRAP))
    files = {'project_runtime.py': helper,
             'runtime.json': verified(source / name, binding),
             'requirements.lock': verified(source / 'requirements.lock', profile['requirements_sha256']),
             'LICENSE': (ROOT.parents[2] / 'LICENSE').read_bytes(),
             '.gitignore': b'/.harbor-runtime/\n'}
    if 'archive_url' not in profile:
        files['validated-recipes.zip'] = unpack((source if current else assets) / 'validated-recipes.zip', profile)
    output.mkdir(parents=True, mode=0o700)
    for name, data in files.items():
        (output / name).write_bytes(data)


def verify_recipes(dest, profile):
    if dest.is_symlink() or not dest.is_dir():
        raise ValueError(f'Missing or linked recipes. {REPAIR}')
    manifest = json.loads(verified(dest / 'manifest.json', profile['manifest_sha256']))
    actual = set()
    for path in dest.rglob('*'):
        if path.is_symlink():
            raise ValueError(f'Linked recipe input. {REPAIR}')
        if not path.is_dir():
            actual.add(path.relative_to(dest).as_posix())
    if actual != set(manifest) | {'manifest.json'}:
        raise ValueError(f'Unexpected or missing recipe files. {REPAIR}')
    for name, digest in manifest.items():
        verified(dest / name, digest)


# Probe the effective environment instead of PATH or the active shell's Python.
PROBE = """
from importlib.metadata import distributions
import json, re, sys
print(json.dumps([sys.prefix, '%s.%s' % sys.version_info[:2],
      sorted((re.sub(r'[-_.]+', '-', d.name).lower(), d.version) for d in distributions())]))
"""


def checked(root=ROOT, cache=None):
    profile = read_profile(root)
    if 'archive_url' not in profile:
        verified(root / 'validated-recipes.zip', profile['archive_sha256'])
    cache = cache or root / '.harbor-runtime'
    env, recipes = cache / 'venv', cache / 'recipes'
    python = env / 'bin/python'
    if (cache.is_symlink() or env.is_symlink() or (env / 'bin').is_symlink()
            or not python.is_file() or not (env / 'pyvenv.cfg').is_file()):
        raise ValueError(f'Isolated Python environment unavailable. {REPAIR}')
    verified(cache / 'validated-recipes.zip', profile['archive_sha256'])
    verify_recipes(recipes, profile)
    probe = subprocess.run([python, '-IBc', PROBE], capture_output=True, text=True, timeout=30)
    if probe.returncode:
        raise ValueError(f'Cannot inspect the project Python environment. {REPAIR}')
    prefix, version, packages = json.loads(probe.stdout)
    expected = requirements(verified(root / 'requirements.lock', profile['requirements_sha256']))
    if Path(prefix).resolve() != env.resolve() or version != profile['python']:
        raise ValueError(f'Expected isolated Python {profile["python"]}. {REPAIR}')
    if packages != sorted([k, v] for k, v in expected.items()):
        changed = sorted(k for k in set(expected) | set(dict(packages))
                         if dict(packages).get(k) != expected.get(k))
        raise ValueError(f'Dependency mismatch ({", ".join(changed) or "duplicate"}). {REPAIR}')
    # A stale dist-info directory alone does not establish a working install.
    smoke = subprocess.run([python, '-IBc', 'from harbor.job import Job; import yaml'],
                           capture_output=True, timeout=60)
    if smoke.returncode:
        raise ValueError(f'Cannot load Harbor and its dependencies. {REPAIR}')
    return python, recipes


def setup(root, cache, source=None):
    profile = read_profile(root)
    if os.name != 'posix':
        raise ValueError('This setup requires a POSIX host. Check the qualified profile.')
    if profile['python'] != '%s.%s' % sys.version_info[:2]:
        raise ValueError(f'Run setup with Python {profile["python"]}. No host changes made.')
    outside_plugin(cache)
    if cache.exists() or cache.is_symlink():
        raise ValueError('Cache already exists. Use check or select an empty location.')
    if source and 'archive_url' not in profile:
        raise ValueError('Restore validated-recipes.zip alongside runtime.json for this profile.')
    if not shutil.which('uv'):
        raise ValueError('Setup needs uv on PATH. Restore the selected tool before setup.')
    if source is not None or not profile.get('archive_url'):
        data = verified(source or root / 'validated-recipes.zip', profile['archive_sha256'])
    else:
        url = profile['archive_url']
        if not re.fullmatch(r'https://raw\.githubusercontent\.com/[\w.-]+/[\w.-]+/[a-f0-9]{40}/[\w./-]+', url):
            raise ValueError('Expected an immutable source commit or a verified local archive.')
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read(16 * 1024 * 1024 + 1)
        if sha(data) != profile['archive_sha256']:
            raise ValueError('Downloaded recipe digest mismatch. Check the pinned source.')
    cache.mkdir(parents=True, mode=0o700)
    archive = cache / 'validated-recipes.zip'
    archive.write_bytes(data)
    unpack(archive, profile, cache / 'recipes')
    env = cache / 'venv'
    subprocess.run(['uv', 'venv', '--no-config', '--no-python-downloads', '--python',
                    sys.executable, env], check=True)
    subprocess.run(['uv', 'pip', 'sync', '--no-config', '--no-python-downloads',
                    '--only-binary=:all:', '--require-hashes', '--python', env / 'bin/python',
                    root / 'requirements.lock'], check=True)
    return checked(root, cache)


def runner_args(rest, profile, cache):
    if {'--help', '-h'}.intersection(rest):
        return ['--help']
    options = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    options.add_argument('--agent', choices=('oracle', 'codex'), required=True, action='append')
    options.add_argument('--codex-version', action='append')
    options.add_argument('--output', type=Path, required=True, action='append')
    run, other = options.parse_known_args(rest)
    if len(run.agent) != 1 or len(run.output) != 1 or run.codex_version not in (None, [profile['guest_codex']]):
        options.error('Choose one agent, one output and the reviewed guest Codex version.')
    for flag in other:
        name = flag.partition('=')[0]
        if name.startswith('--') and any(k.startswith(name) for k in ('--agent', '--codex-version', '--output')):
            options.error('Use full option names for agent, version and output.')
    guard_output(run.output[0], cache)
    return [*other, '--agent', run.agent[0], '--output', run.output[0], '--codex-version', profile['guest_codex']]


def outside_plugin(output):
    if any((parent / '.codex-plugin/plugin.json').is_file() for parent in output.resolve().parents):
        raise ValueError('Use a directory outside the installed plugin.')


def guard_output(output, cache):
    outside_plugin(output)
    if output.resolve().is_relative_to(cache.resolve()):
        raise ValueError('Use a new output directory outside the runtime cache.')


def assess(args):
    """Inspect with a verified current recipe, including before export or setup."""
    if EXPORTED:
        source = ROOT
        profile = read_profile(source)
        if args.harbor and args.harbor != profile['harbor']:
            raise ValueError('The selected Harbor version differs from this project profile.')
    else:
        if not args.harbor:
            raise ValueError('Specify --harbor with the recorded or proposed version.')
        source = ROOT.parent / 'assets/profiles' / args.harbor
        profile = read_profile(source, 'runtime.json' if args.harbor == '0.31.0' else 'current.json')
    with tempfile.TemporaryDirectory(prefix='harbor-assess-') as name:
        recipes = Path(name) / 'recipes'
        unpack(source / 'validated-recipes.zip', profile, recipes)
        cmd = [sys.executable, '-IB', recipes / 'tooling/agent_base.py',
               '--assess', args.task.absolute(),
               '--harbor', profile['harbor']]
        if args.baseline:
            cmd.extend(('--baseline', args.baseline.absolute()))
        return subprocess.run(cmd).returncode


def prepare_legacy_smoke(recipes, output):
    """Keep the 0.5.0 task and receipt format without claiming its shared Docker tags."""
    source = recipes / 'examples/docker-codex-i01'
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    images = {}
    for role, context in (('agent', 'environment'), ('verifier', 'tests')):
        with (output / f'{role}-build.log').open('w') as log:
            result = subprocess.run(['docker', 'build', '--quiet', str(source / context)],
                                    stdout=subprocess.PIPE, stderr=log, text=True,
                                    timeout=600, check=True)
        image = result.stdout.strip().split('\n')[-1]
        if not re.fullmatch(r'sha256:[0-9a-f]{64}', image):
            raise ValueError('Docker did not return an immutable local image ID')
        images[role] = image
    task = output.resolve() / source.name
    shutil.copytree(source, task)
    config = (task / 'task.toml').read_text()
    for section, role in (('environment', 'agent'), ('verifier.environment', 'verifier')):
        marker = f'[{section}]\n'
        if config.count(marker) != 1:
            raise ValueError('Expected one native environment section')
        config = config.replace(marker, marker + f'docker_image = "{images[role]}"\n', 1)
    (task / 'task.toml').write_text(config)
    files = {str(p.relative_to(source)): sha(p.read_bytes())
             for p in sorted(source.rglob('*')) if p.is_file()}
    record = {'images': images, 'task_config_sha256': sha(config.encode()), 'source_files': files}
    (output / 'images.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'task': str(task), 'images': images}))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--cache', type=Path, default=ROOT / '.harbor-runtime')
    actions = parser.add_subparsers(dest='action', required=True)
    export = actions.add_parser('export')
    export.add_argument('--harbor', choices=PROFILES, required=True)
    export.add_argument('--historical', action='store_true',
                        help='Restore the original 0.25/0.28 recipes without current controller checks')
    export.add_argument('--output', type=Path, required=True)
    actions.add_parser('setup').add_argument('--archive', type=Path)
    check = actions.add_parser('check', allow_abbrev=False)
    check.add_argument('--registry', action='store_true',
                       help='Also verify read access to the exact private GHCR manifest without pulling')
    inspection = actions.add_parser('assess', allow_abbrev=False,
                                    help='Check a native case offline without setup, builds or migration')
    inspection.add_argument('--task', type=Path, required=True)
    inspection.add_argument('--harbor', choices=PROFILES, help='Required when using the installed skill directly')
    inspection.add_argument('--baseline', type=Path, help='Compare with the preserved original native case')
    preparation = actions.add_parser('prepare', allow_abbrev=False)
    preparation.add_argument('--output', type=Path, required=True)
    preparation.add_argument('--task', type=Path, help='Prepare this unpinned native case instead of the I01 smoke test')
    choice = preparation.add_mutually_exclusive_group()
    choice.add_argument('--shared-base', action='store_true', help='Use the pinned private GHCR base (default)')
    choice.add_argument('--base-archive', type=Path, help='Use the exact reviewed local OCI archive')
    choice.add_argument('--local-build', action='store_true', help='Explicitly build the original Dockerfiles')
    actions.add_parser('run', add_help=False)
    args, rest = parser.parse_known_args()
    if args.action != 'run' and rest:
        parser.error('unexpected arguments: ' + ' '.join(rest))
    if args.action == 'export':
        export_profile(args.harbor, args.output, historical=args.historical)
        print(args.output.resolve())
        return 0
    if args.action == 'assess':
        return assess(args)
    if not (ROOT / 'runtime.json').is_file():
        raise ValueError('Use the project copy with its runtime.json or export a new profile first.')
    cache = args.cache.absolute()
    if args.action == 'setup':
        python, recipes = setup(ROOT, cache, args.archive)
    else:
        python, recipes = checked(ROOT, cache)
    if args.action == 'prepare':
        guard_output(args.output, cache)
        if (args.task or args.shared_base or args.base_archive) and not (recipes / 'tooling/agent_base.py').is_file():
            raise ValueError('This historical profile does not support a shared base. Preserve its local images.')
        if 'archive_url' in read_profile(ROOT):
            prepare_legacy_smoke(recipes, args.output)
            return 0
        cmd = ([recipes / 'tooling/agent_case.py', '--task', args.task] if args.task
               else [recipes / 'examples/docker-codex-i01/prepare.py'])
        cmd.extend(('--output', args.output))
        if args.local_build:
            cmd.append('--local-build')
        elif args.shared_base:
            cmd.append('--shared-base')
        if args.base_archive:
            cmd.extend(('--base-archive', args.base_archive))
    elif args.action == 'run':
        cmd = [recipes / 'tooling/run_docker_case.py', *runner_args(rest, read_profile(ROOT), cache)]
    elif args.action == 'check' and args.registry:
        cmd = [recipes / 'tooling/agent_base.py', '--check-registry']
    else:
        print(json.dumps({**read_profile(ROOT), 'interpreter': str(python), 'recipes': str(recipes)}))
        return 0
    return subprocess.run([python, '-IB', *cmd]).returncode


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
        sys.exit(f'Project setup error: {exc}')
