"""Recover only named, stopped leftovers with independent Docker custody evidence."""
import hashlib
import re
import subprocess

from plan import config
from records import read, require


def docker(*args):
    return subprocess.check_output(['docker', *args], text=True, timeout=30).strip()


def engine():
    identity = docker('info', '--format', '{{.ID}}')
    require(identity, 'Docker engine identity unavailable')
    return hashlib.sha256(identity.encode()).hexdigest()


def find(kind, prefix):
    require(re.fullmatch(r'[a-f0-9]{12,64}', prefix), 'Unverifiable owned Docker ID')
    args = ['ps', '-a'] if kind == 'container' else ['network', 'ls']
    found = docker(*args, '--no-trunc', '--filter', 'id=' + prefix, '--format', '{{.ID}}').splitlines()
    require(len(found) <= 1 and all(v.startswith(prefix) and re.fullmatch('[a-f0-9]{64}', v) for v in found),
            'Ambiguous leftover Docker identity')
    return found[0] if found else None


def project_images(name, cfg):
    projects = {name.lower() + '__env': cfg['environment']['docker_image']}
    default = cfg.get('verifier', {}).get('environment')
    for step in cfg.get('steps') or [{'name': 'trial'}]:
        env = step.get('verifier', {}).get('environment', default)
        require(env and env.get('docker_image'), 'Missing verifier image for cleanup')
        projects[name.lower() + '__verifier__' + step['name']] = env['docker_image']
    return projects


def recover(work, expected_engine):
    """Normal per-case teardown stays in the pinned runner. Never prune by prefix or force-stop."""
    native = work / 'native'
    result = read(native / 'cleanup.json')
    require(result['host_canary_unchanged'] is True, 'Host isolation needs independent review')
    pending = [('container', i) for i in result['owned_containers_remaining']]
    pending += [('network', i) for i in result['owned_networks_remaining']]
    if not pending:
        return []
    require(engine() == expected_engine, 'Docker engine changed during cleanup')
    trials = list((native / 'jobs/comparison').glob('*/result.json'))
    require(len(trials) == 1, 'No unique trial for Docker cleanup')
    trial = read(trials[0])
    name = trial['trial_name']
    require(name == trials[0].parent.name == trial['config']['trial_name']
            and re.fullmatch('task__[a-zA-Z0-9_-]+', name)
            and trial['config']['job_id'] == read(trials[0].parent.parent / 'result.json')['id']
            and trial['config']['task']['path'] == str((work / 'task').resolve()),
            'Missing or conflicting Docker ownership evidence')
    cfg = config(work / 'task')
    projects = project_images(name, cfg)
    agents = {o['container'] for o in read(native / 'isolation.json')}
    removed = []
    for kind, prefix in pending:
        ident = find(kind, prefix)
        if not ident:
            continue
        if kind == 'container':
            fmt = '{{.State.Status}} {{index .Config.Labels "com.docker.compose.project"}} {{.Image}}'
            state, label, image = docker('container', 'inspect', '--format', fmt, ident).split()
            require(state in ('exited', 'dead', 'created') and projects.get(label) == image
                    and (not label.endswith('__env') or any(ident.startswith(k) for k in agents)),
                    'Unrelated, active or unverified Docker container. Inspect before cleanup')
        else:
            fmt = '{{index .Labels "com.docker.compose.project"}} {{len .Containers}}'
            label, members = docker('network', 'inspect', '--format', fmt, ident).split()
            require(label in projects and members == '0', 'Unrelated or occupied Docker network')
        require(engine() == expected_engine, 'Docker engine changed before removal')
        docker(kind, 'rm', ident)
        require(not find(kind, prefix), 'Leftover Docker resource still present')
        removed.append(ident)
    return removed
