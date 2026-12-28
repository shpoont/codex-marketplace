"""Freeze a prepared experiment without modifying the project or its runtime."""
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
import sys
import tomllib

from bundle import baselines
from records import child, decode, digest, encode, identifier, read, require, snapshot

# Check the helper before executing it, then bind its supported profile.
LEGACY_BOOTSTRAP = 'c74a90e1ccb378e761e86cac7aec6ca5e80ee0d517b8de3b698c47fd36842d8c'
BOOTSTRAP = '0ab2706a87a1e7bf984d82df0b7e07f3779e8ba71b0de0e1821c246f86b9d157'
PAIR = '{{PAIR}}'


@dataclass(frozen=True)
class Runtime:
    harbor: str
    guest: str
    archive: str
    python: Path
    runner: Path
    bootstrap: str = LEGACY_BOOTSTRAP

    def identity(self):
        return dict(harbor=self.harbor, guest=self.guest, archive=self.archive,
                    runner=digest(self.runner), bootstrap=self.bootstrap)


def resolve(profile, cache):
    helper = profile / 'project_runtime.py'
    bootstrap = digest(helper)
    supported = {LEGACY_BOOTSTRAP: ('0.25.0', '0.28.0'), BOOTSTRAP: ('0.31.0',)}
    require(bootstrap in supported, 'Restore the reviewed project_runtime.py before launch')
    data = decode(subprocess.check_output([sys.executable, '-IB', helper, '--cache', cache, 'check'],
                                          timeout=120))
    require(data['harbor'] in supported[bootstrap], 'Unqualified project runtime')
    return Runtime(data['harbor'], data['guest_codex'], data['archive_sha256'],
                   Path(data['interpreter']), Path(data['recipes']) / 'tooling/run_docker_case.py', bootstrap)


def check_images(images):
    found = subprocess.check_output(['docker', 'image', 'inspect', '--format', '{{.Id}}',
                                     *images], text=True, timeout=60).splitlines()
    require(found == images, 'Restore the pinned Docker images before dispatch')


def config(task):
    return tomllib.loads((task / 'task.toml').read_text(encoding='utf-8'))


def step_names(cfg):
    return [s['name'] for s in cfg.get('steps', [])] or ['task']


def task_spec(task, job):
    files = snapshot(task)
    cfg = config(task)
    steps = cfg.get('steps') or []
    names = step_names(cfg)
    require(len(names) == len(set(names)) and all(identifier(s) for s in names), 'Invalid step order')
    require(job['session'] in ('fresh', 'continue') and
            (job['session'] != 'continue' or (len(names) > 1 and job['role'] == 'participant')),
            'Continuation requires multiple participant steps')
    require(not cfg.get('agent', {}).get('load_trajectory'), 'Seeded history needs its project launcher')
    require(not (task / 'environment/docker-compose.yaml').exists(),
            'Keep custom service preparation with the project launcher')
    require(all(a.get('user') not in ('root', '0', 0)
                for a in [cfg.get('agent', {}), *[s.get('agent', {}) for s in steps]]),
            'Root task is not supported')
    images = [cfg['environment']['docker_image']]
    verifier = cfg.get('verifier', {})
    for step in steps or [{}]:
        entry = step.get('verifier', {})
        require(entry.get('environment_mode', verifier.get('environment_mode')) == 'separate',
                'A prepared comparison needs its separate verifier')
        images.append(entry.get('environment', verifier.get('environment', {}))['docker_image'])
        require(not step.get('agent', {}).get('load_trajectory'), 'Unexpected loaded history')
        base = task / 'steps' / step['name'] if steps else task
        require(cfg.get('artifacts') or step.get('artifacts'), 'Declare the artifacts to verify')
        prompt = (base / 'instruction.md').read_text(encoding='utf-8')
        require(bool(prompt.strip()) and prompt.count(PAIR) == int(job['role'] == 'reviewer'),
                'Reviewers need one anonymous pair marker. Other prompts must not include it')
    if job['role'] == 'reviewer':
        require(not steps, 'Use one fresh reviewer session per pair')
    if 'egress_image' in job:
        images.append(job['egress_image'])
    restricted = any(x.get('network_mode', 'public') != 'public' for x in
                     [cfg['environment'], cfg.get('agent', {}), *[s.get('agent', {}) for s in steps]])
    require(not restricted or 'egress_image' in job, 'Missing egress controller for restricted case')
    require(all(re.fullmatch(r'sha256:[a-f0-9]{64}', i) for i in images),
            'Use prepared immutable Docker image IDs')
    return dict(files=files, steps=names, images=images)


def validate_jobs(jobs):
    """The pair key stays on the host. A reviewer only receives the ordered reply text."""
    seen, groups, reviews = {}, set(), set()
    balance = {}
    require(isinstance(jobs, list) and jobs, 'Supply at least one prepared job')
    for job in jobs:
        name, role = identifier(job['id']), job['role']
        require(name not in seen and name not in {'plan', 'events', 'results'}, 'Duplicate or reserved job ID')
        require(type(job['round']) is int and job['round'] > 0, 'Invalid round')
        key = identifier(job['case']), job['round']
        require(role in ('participant', 'reviewer', 'control'), 'Unknown job role')
        fields = {'id', 'case', 'round', 'task', 'role', 'session', 'egress_image'}
        if role != 'control':
            fields.update(('model', 'effort', 'auth', 'hosts'))
            require(job['auth'] == 'chatgpt' and re.fullmatch(r'openai/[a-zA-Z0-9._-]+', job['model'])
                    and re.fullmatch('[a-z]+', job['effort']), 'Specify the approved ChatGPT model and effort')
            hosts = job.get('hosts', [])
            require(isinstance(hosts, list) and all(re.fullmatch('[a-z0-9.-]+', h) for h in hosts),
                    'Invalid explicit agent hosts')
        if role == 'participant':
            fields.update(('arm', 'reuse'))
            if 'reuse' in job:
                reuse = job['reuse']
                require(job['arm'] == 'baseline' and set(reuse) == {'archive', 'sha256'}
                        and re.fullmatch('[a-f0-9]{64}', reuse['sha256']),
                        'Only pinned original baselines can be reused')
            group = (*key, identifier(job['arm']))
            require(group not in groups, 'Duplicate case, round and arm')
            groups.add(group)
        elif role == 'reviewer':
            fields.update(('pair', 'mask_terms'))
            terms = job.get('mask_terms', [])
            require(isinstance(terms, list) and all(isinstance(t, str) and t.strip() for t in terms),
                    'Invalid masking terms')
            pair = job['pair']
            require(isinstance(pair, list) and len(pair) == 2 and key not in reviews
                    and all(x in seen for x in pair), 'Review two earlier jobs once per case and round')
            a, b = [seen[x] for x in pair]
            require(all((j['case'], j['round']) == key and j['role'] == 'participant' for j in (a, b))
                    and {a['arm'], b['arm']} == {'baseline', 'revised'}
                    and a['session'] == b['session'], 'Mismatched review pair')
            balance[key[0]] = balance.get(key[0], 0) + (1 if a['arm'] == 'baseline' else -1)
            reviews.add(key)
        else:
            fields.add('expected')
            require(type(job.get('expected', 1)) is int and job.get('expected', 1) in (0, 1),
                    'Controls need an expected binary result')
        require(set(job) <= fields, 'Unknown job option. Use the existing launcher for other capabilities')
        seen[name] = job
    require(abs(sum(balance.values())) <= 1 and all(abs(v) <= 1 for v in balance.values()),
            'Unbalanced presentation order')


def decision_policy(policy, jobs):
    require(set(policy) == {'min_wins', 'critical_veto'} and type(policy['critical_veto']) is bool,
            'Specify paired thresholds and critical error policy explicitly')
    reviews = [j for j in jobs if j['role'] == 'reviewer']
    require(reviews and set(policy['min_wins']) == {j['case'] for j in reviews},
            'Set one paired threshold per reviewed case')
    paired = {name for job in reviews for name in job['pair']}
    require(paired == {j['id'] for j in jobs if j['role'] == 'participant'
                       and j['case'] in policy['min_wins']},
            'Unreviewed participant in a case with a paired decision')
    for case, threshold in policy['min_wins'].items():
        require(type(threshold) is int and 0 < threshold <= sum(j['case'] == case for j in reviews),
                'Threshold outside planned paired rounds')


def prepare(root, document, runtime):
    require(isinstance(document, dict) and set(document) - {'decision'} == {'schema', 'harbor', 'protocol', 'jobs'}
            and type(document['schema']) is int and document['schema'] == 1,
            'Invalid comparison plan')
    require(document['harbor'] == runtime.harbor, 'Project runtime differs from the protocol')
    jobs = document['jobs']
    validate_jobs(jobs)
    if 'decision' in document:
        decision_policy(document['decision'], jobs)
    protocol = child(root, document['protocol'])
    require(protocol.is_file() and protocol.stat().st_size, 'Missing or empty protocol')
    tasks = {}
    for job in jobs:
        tasks[job['id']] = task_spec(child(root, job['task']), job)
        if 'pair' in job:
            a, b = job['pair']
            require(tasks[a]['steps'] == tasks[b]['steps'], 'Incomparable step order')
    plan = dict(spec=document, protocol_sha256=digest(protocol), runtime=runtime.identity(), tasks=tasks)
    baselines(root, plan)
    return plan


def load_plan(lock, runtime, output):
    root = lock.parent
    plan = read(lock)
    fresh = prepare(root, plan['spec'], runtime)
    require(encode(fresh) == encode(plan), 'Frozen comparison inputs changed. Restore the original reviewed files')
    for job in plan['spec']['jobs']:
        require(not output.is_relative_to(child(root, job['task'])), 'Keep the output outside each task')
    return plan
