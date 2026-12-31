"""Freeze a prepared experiment without modifying the project or its runtime."""
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
import sys
import tomllib

from bundle import baselines
from delivery import selection
from records import child, decode, digest, encode, identifier, read, require, snapshot

# Check the helper before executing it, then bind its supported profile.
LEGACY_BOOTSTRAP = 'c74a90e1ccb378e761e86cac7aec6ca5e80ee0d517b8de3b698c47fd36842d8c'
PREVIOUS_031 = '0ab2706a87a1e7bf984d82df0b7e07f3779e8ba71b0de0e1821c246f86b9d157'
BOOTSTRAP = '46a6d5ba5a79dfc45c02330d705352da6091040bba8210828618f8b59e8ea382'
PAIR = '{{PAIR}}'


@dataclass(frozen=True)
class Runtime:
    harbor: str
    guest: str
    archive: str
    python: Path
    runner: Path
    bootstrap: str = LEGACY_BOOTSTRAP

    @property
    def runner_sha256(self):
        return digest(self.runner)

    def identity(self):
        return dict(harbor=self.harbor, guest=self.guest, archive=self.archive,
                    runner=self.runner_sha256, bootstrap=self.bootstrap)


def resolve(profile, cache):
    helper = profile / 'project_runtime.py'
    bootstrap = digest(helper)
    supported = {LEGACY_BOOTSTRAP: ('0.25.0', '0.28.0'), PREVIOUS_031: ('0.31.0',),
                 BOOTSTRAP: ('0.25.0', '0.28.0', '0.31.0')}
    require(bootstrap in supported, 'Restore the reviewed project_runtime.py before launch')
    data = decode(subprocess.check_output([sys.executable, '-IB', helper, '--cache', cache, 'check'],
                                          timeout=120))
    require(data['harbor'] in supported[bootstrap], 'Unqualified project runtime')
    return Runtime(data['harbor'], data['guest_codex'], data['archive_sha256'],
                   Path(data['interpreter']), Path(data['recipes']) / 'tooling/run_docker_case.py', bootstrap)


def check_bases(runtime, root, jobs):
    """Use the verified runner's exact recipe before checking comparison pins."""
    seen = set()
    for job in jobs:
        path = child(root, job['task'])
        if path in seen or 'harbor_codex' not in config(path).get('metadata', {}):
            continue
        seen.add(path)
        require(runtime.bootstrap == BOOTSTRAP, 'This historical profile does not support the shared base')
        result = subprocess.run([runtime.python, '-IB', runtime.runner.with_name('agent_base.py'),
                                 '--recover', path], capture_output=True, timeout=1800)
        require(result.returncode == 0,
                'Agent base infrastructure error. ' + result.stderr.decode(errors='replace').strip()[-500:])
        receipt = decode(result.stdout)
        require(receipt['digest'] == config(path)['metadata']['harbor_codex']['digest']
                and receipt['action'] in ('loaded', 'pulled', 'reused'), 'Invalid base recovery receipt')
        yield receipt


def check_images(images):
    found = subprocess.check_output(['docker', 'image', 'inspect', '--format', '{{.Id}}',
                                     *images], text=True, timeout=60).splitlines()
    require(found == images, 'Restore the pinned Docker images before dispatch')


def config(task):
    return tomllib.loads((task / 'task.toml').read_text(encoding='utf-8'))


def step_names(cfg):
    return [s['name'] for s in cfg.get('steps', [])] or ['task']


def controller_roles(cfg):
    """Independent check of required phases in supported separate-verifier cases."""
    steps = cfg.get('steps') or [{}]
    agent = False
    verification = {}
    for step, name in zip(steps, step_names(cfg), strict=True):
        agent |= cfg['environment'].get('network_mode', 'public') != 'public'
        agent |= step.get('agent', {}).get('network_mode', cfg.get('agent', {}).get('network_mode', 'public')) != 'public'
        v = cfg['verifier']
        entry = step.get('verifier', {})
        env = entry.get('environment', v.get('environment', {}))
        verification[name] = (env.get('network_mode', 'public') != 'public' or
                              entry.get('network_mode', v.get('network_mode', 'public')) != 'public')
    return agent, verification


def recover_controller(runtime, image):
    script = runtime.runner.parents[1] / 'examples/docker-codex-i09-network/pin_controller.py'
    result = subprocess.run([runtime.python, '-IB', script, '--restore', image],
                            capture_output=True, timeout=1000)
    require(result.returncode == 0,
            'Controller infrastructure error. ' + result.stderr.decode(errors='replace').strip()[-500:])
    receipt = decode(result.stdout)
    require(receipt['image'] == image and receipt['action'] in ('backed-up', 'reused', 'relinked', 'restored'),
            'Missing or invalid controller recovery receipt')
    return receipt


def check_controllers(runtime, root, jobs):
    pins = set()
    for job in jobs:
        agent, verifier = controller_roles(config(child(root, job['task'])))
        if agent or any(verifier.values()):
            require(runtime.bootstrap == BOOTSTRAP,
                    'Restricted dispatch needs a newly checked profile. Preserve the historical inputs.')
            require('egress_image' in job, 'Supply the frozen controller ID for every restricted job')
            pins.add(job['egress_image'])
    require(len(pins) <= 1, 'Conflicting controller pins in the frozen comparison')
    return recover_controller(runtime, pins.pop()) if pins else None


def task_spec(task, job, *, current=False):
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
        if current and steps and not entry.get('environment', {}).get('docker_image'):
            require(not any((base / 'tests' / path).is_file() for path in ('Dockerfile', 'docker-compose.yaml')),
                    'A step build shadows the frozen verifier. Pin its step image explicitly.')
        prompt = (base / 'instruction.md').read_text(encoding='utf-8')
        require(bool(prompt.strip()) and prompt.count(PAIR) == int(job['role'] == 'reviewer'),
                'Reviewers need one anonymous pair marker. Other prompts must not include it')
    if job['role'] == 'reviewer':
        require(not steps, 'Use one fresh reviewer session per pair')
    if 'egress_image' in job:
        images.append(job['egress_image'])
    restricted = any(x.get('network_mode', 'public') != 'public' for x in
                     [cfg['environment'], cfg.get('agent', {}), *[s.get('agent', {}) for s in steps]])
    if current:
        agent, verifier = controller_roles(cfg)
        restricted = agent or any(verifier.values())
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
            fields.update(('arm', 'reuse', 'skill'))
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
    if policy == {'rule': 'all-pass'}:
        require(any(j['role'] == 'participant' for j in jobs)
                and all(j['role'] != 'reviewer' for j in jobs),
                'Use all-pass for ordinary participants. Keep paired rules explicit.')
        return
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


def validate_spec(document):
    required = {'schema', 'harbor', 'protocol', 'jobs'}
    optional = {'decision', 'calibration', 'calibration_id'}
    require(isinstance(document, dict) and set(document) - optional == required
            and type(document['schema']) is int and document['schema'] == 1,
            'Invalid comparison plan')
    if 'calibration_id' in document:
        require(re.fullmatch('[a-f0-9]{32}', document['calibration_id'])
                and ('calibration' in document or all(j['role'] == 'control' for j in document['jobs'])),
                'Missing generated calibration requirements')
    if 'calibration' in document:
        require('calibration_id' in document, 'Missing generated calibration ID')


def prepare(root, document, runtime):
    validate_spec(document)
    require(document['harbor'] == runtime.harbor, 'Project runtime differs from the protocol')
    jobs = document['jobs']
    validate_jobs(jobs)
    if 'decision' in document:
        decision_policy(document['decision'], jobs)
    if 'calibration' in document:
        contract = document['calibration']
        require(isinstance(contract, dict) and len(contract) == len(jobs)
                and contract.keys() == {j['case'] for j in jobs}
                and all(j['role'] == 'participant' for j in jobs)
                and all(set(pair) == {'expected', 'wrong'} and pair['expected'] != pair['wrong']
                        and all(re.fullmatch('[a-f0-9]{64}', v) for v in pair.values())
                        for pair in contract.values()), 'Invalid generated control selection')
    protocol = child(root, document['protocol'])
    require(protocol.is_file() and protocol.stat().st_size, 'Missing or empty protocol')
    tasks = {}
    for job in jobs:
        tasks[job['id']] = task_spec(child(root, job['task']), job, current=runtime.bootstrap == BOOTSTRAP)
        if 'skill' in job:
            tasks[job['id']]['skill'] = selection(root, job)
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
    # The receipt binds an external run. Its bytes are rechecked before
    # dispatch and at decision time, even when execution has already ended.
    if 'calibration_sha256' in plan:
        fresh['calibration_sha256'] = plan['calibration_sha256']
    require(encode(fresh) == encode(plan), 'Frozen comparison inputs changed. Restore the original reviewed files')
    for job in plan['spec']['jobs']:
        require(not output.is_relative_to(child(root, job['task'])), 'Keep the output outside each task')
    return plan
