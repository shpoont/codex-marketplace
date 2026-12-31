"""Check retained single-case receipts. Missing evidence is never a participant zero."""
import re
from delivery import verify_skill
from plan import BOOTSTRAP, config, controller_roles, step_names
from records import check_trace, child, decode, digest, read, require, snapshot


def conversation(folder, *, reviewer=False):
    stream = folder / 'agent/codex.txt'
    require(stream.is_file(), 'Missing native conversation')
    sessions, replies, events = [], [], []
    for line in stream.read_text(encoding='utf-8').splitlines():
        # Codex may emit human-readable transport warnings around its JSON stream.
        if not line.lstrip().startswith('{'):
            continue
        event = decode(line)
        kind = event['type']
        events.append(kind)
        require(kind != 'turn.failed', 'Failed conversation turn')
        if reviewer and kind.startswith('item.'):
            require(event['item']['type'] in ('agent_message', 'reasoning'),
                    'Reviewer tool use or unexpected reviewer activity')
        if reviewer:
            require(kind in ('thread.started', 'turn.started', 'turn.completed', 'item.started',
                             'item.updated', 'item.completed', 'warning', 'notice')
                    or (kind == 'error' and 'reconnecting' in str(event.get('message', '')).lower()),
                    'Unexpected reviewer event')
        if kind == 'thread.started':
            sessions.append(event['thread_id'])
        if kind == 'item.completed' and event['item']['type'] == 'agent_message':
            require('turn.started' in events and 'turn.completed' not in events, 'Out-of-turn reply')
            replies.append(event['item']['text'])
    require(len(sessions) == 1 and isinstance(sessions[0], str) and sessions[0]
            and events.count('turn.started') == events.count('turn.completed') == 1
            and events.index('thread.started') < events.index('turn.started') < events.index('turn.completed')
            and replies and replies[-1].strip(), 'Missing or ambiguous reply or native session')
    return sessions[0], replies


def transfer(folder, step, end, declared, *, version):
    manifest = read(folder / 'artifacts/manifest.json')
    require(step['collection_ok'] is True and manifest and step['artifact_manifest'] == manifest
            and all(row['status'] == 'ok' for row in manifest), 'Incomplete artifact collection')
    receipts = end['artifact_receipts']
    expected = {(a, 'main') if isinstance(a, str) else (a['source'], a.get('service') or 'main')
                for a in declared}
    require({(r['source'], r['service']) for r in receipts} == expected
            and len(receipts) == len(expected) and (not expected or step['transfer_receipt_ok'] is True),
            'Missing or duplicate transfer receipt')
    files = {}
    for receipt in receipts:
        entries = receipt['entries']
        matches = [r for r in manifest if r['source'] == receipt['source']
                   and (r.get('service') or 'main') == receipt['service']]
        require(len(matches) == 1 and matches[0]['destination'].startswith('artifacts/'),
                'Ambiguous artifact destination')
        path = child(folder, matches[0]['destination'])
        require(all(v['kind'] in ('file', 'directory') for v in entries.values()), 'Unsafe artifact')
        actual = snapshot(path) if path.is_dir() else {'': digest(path)}
        hashes = {k: v['sha256'] for k, v in entries.items() if v['kind'] == 'file'}
        require(actual == hashes, 'Transferred artifact missing or changed')
        if version == '0.31.0':
            for key in hashes:
                size = entries[key].get('size')
                require(type(size) is int and size == (path / key).stat().st_size,
                        'Missing or inconsistent transfer size')
        for key in entries:
            if entries[key]['kind'] == 'directory':
                require((child(path, key) if key else path).is_dir(), 'Missing transferred directory')
        for name, value in hashes.items():
            dest = str((path / name).relative_to(folder))
            require(dest not in files, 'Overlapping transfers')
            files[dest] = value
    return files


def isolation(observations, step, image, guest):
    require([e['event'] for e in observations] == ['agent-start', 'agent-end'],
            'Missing isolation checkpoints')
    for obs in observations:
        spec, canaries = obs['spec'], obs['canaries']
        require(obs['step_name'] == step and obs['codex_version'] == 'codex-cli ' + guest
                and spec['image'] == image and spec['privileged'] is False
                and not spec['cap_add'] and not spec['mounts'], 'Guest identity or isolation mismatch')
        require(canaries['uid'] == 1000 and all(canaries[k] is True for k in (
            'host_canary_absent', 'grader_absent', 'docker_socket_absent', 'credentials_cleaned')),
            'Unverified guest isolation')


def identity(inputs, trial, task, job, runtime):
    control = job['role'] == 'control'
    expected = 'oracle' if control else 'codex'
    env, agent = trial['config']['environment'], trial['config']['agent']
    require(inputs['harbor'] == runtime.harbor and inputs['runner_sha256'] == runtime.runner_sha256
            and inputs['task_files'] == snapshot(task), 'Prepared task or runtime identity changed')
    require(env['type'] == 'docker' and env['delete'] is True and not env.get('mounts')
            and inputs['agent'] == agent['name'] == trial['agent_info']['name'] == expected
            and inputs['resume_trajectory'] is agent['resume_trajectory'] is (job['session'] == 'continue')
            and not inputs['trusted_root_oracle'] and not inputs['judge_auth_route']
            and not inputs['fault_control'] and inputs['requested_web_search'] == 'disabled'
            and inputs['explicit_agent_hosts'] == (agent.get('extra_allowed_hosts') or []) == job.get('hosts', [])
            and inputs['egress_controller_image'] == job.get('egress_image'),
            'Unexpected case execution settings')
    require(inputs['model'] == job.get('model') and inputs['effort'] == job.get('effort')
            and inputs['auth_route'] == ('none' if control else 'existing native Codex ChatGPT file'),
            'Model, effort or sign-in mismatch')
    if runtime.harbor == '0.31.0':
        require(inputs['trace_role'] == job['role'] and inputs['atif_allow_major_conversion'] is False
                and inputs['atif_versions'] == (None if control else ['1', '2']), 'Unexpected trace settings')
    if not control:
        kwargs = agent['kwargs']
        options = kwargs['config']
        require(agent['model_name'] == job['model'] and kwargs['reasoning_effort'] == job['effort']
                and kwargs['version'] == runtime.guest and kwargs['web_search'] == options['web_search'] == 'disabled'
                and all(options['features'][k] is False for k in ('multi_agent', 'apps'))
                and not any(inputs.get(k) for k in ('load_source', 'native_mcp_config', 'developer_instructions')),
                'Unverified native Codex settings')


def controller_evidence(native, trial, cfg, job, runtime, obs):
    agent, verifier = controller_roles(cfg)
    if not agent and not any(verifier.values()):
        return
    receipt = read(native / 'controller.json')
    pin, trial_name = receipt['profile'], trial['trial_name']
    image = job['egress_image']
    require(receipt['trial'] == trial_name and not receipt['error'] and pin['harbor'] == runtime.harbor
            and pin['image'] == image and pin['platform'].startswith('linux/')
            and trial['config']['environment']['import_path'] == 'egress:CheckedDocker'
            and trial['config']['verifier']['import_path'] == 'egress:CheckedVerifier',
            'Controller identity, runtime or trial mismatch')
    expected = []
    if agent:
        expected.append(('agent', None, 'startup'))
    for step, required in verifier.items():
        if agent:
            expected.extend([('agent', step, 'agent-start'), ('agent', step, 'agent-end')])
        if required:
            expected.extend([('verifier', None, 'startup'), ('verifier', step, 'verify')])
    rows = receipt['observations']
    require([(r['role'], r['step'], r['phase']) for r in rows] == expected, 'Missing or duplicate controller check')
    prefix = re.sub('[^a-z0-9_-]', '-', trial_name.lower())
    if not prefix[0].isalnum():
        prefix = '0' + prefix
    seen = set()
    active = {}
    guest = obs[0]['container']
    for row in rows:
        role = row['role']
        project, main, side = row['project'], row['container'], row['controller']
        require(row['verified'] is True and row['trial'] == trial_name and row['expected'] == image
                and row['observed'] == [image] and main != side and row['network'] == 'container:' + side
                and all(re.fullmatch('[a-f0-9]{64}', val) for val in (main, side))
                and row['health'] == 'healthy' and row['privileged'] is False
                and row['mounts'] == 0 and not row['ports']
                and row['entrypoint'] == ['/opt/egress-sidecar/entrypoint.sh']
                and {c.removeprefix('CAP_') for c in row['cap_add']} == {'NET_ADMIN', 'NET_RAW'},
                'Controller privilege, network or image mismatch')
        if runtime.harbor == '0.31.0':
            require(any(c.removeprefix('CAP_') in ('NET_RAW', 'ALL') for c in row['cap_drop'] or []),
                    'Missing restricted service capability drop')
        if role == 'agent':
            require(project == prefix + '__env' and main.startswith(guest) and row['role_image'] == cfg['environment']['docker_image'],
                    'Unexpected agent controller binding')
        elif row['step'] is not None:
            step = next((s for s in cfg.get('steps', []) if s['name'] == row['step']), {})
            env = step.get('verifier', {}).get('environment', cfg['verifier'].get('environment', {}))
            require(project.startswith(prefix + '__verifier__') and not main.startswith(guest)
                    and row['role_image'] == env['docker_image'],
                    'Unexpected verifier controller binding')
        if row['phase'] == 'startup':
            require(not seen.intersection((main, side)), 'Controller reused across isolated environments')
            seen.update((main, side))
            active[role] = (project, main, side, row['role_image'])
        require(active[role] == (project, main, side, row['role_image']), 'Controller changed after startup')


def inspect(work, job, runtime, exit_code):
    native = work / 'native'
    require(native.is_dir() and not native.is_symlink(), 'No collected output')
    snapshot(native)  # Reject links and special files before reading any paths from this tree.
    task = work / 'task'
    cfg = config(task)
    names = step_names(cfg)
    trials = list((native / 'jobs').glob('*/*/result.json'))
    require(len(trials) == 1, 'Expected one native trial')
    trial = read(trials[0])
    inputs = read(native / 'inputs.json')
    identity(inputs, trial, task, job, runtime)
    summary = read(native / 'summary.json')
    cleanup = read(native / 'cleanup.json')
    require(summary['cleanup_passed'] is True and cleanup['host_canary_unchanged'] is True
            and cleanup['owned_containers_remaining'] == cleanup['owned_networks_remaining'] == [],
            'Cleanup incomplete')
    require(summary['disposition'] in ('passed', 'failed') and summary['collection_ok'] is True
            and summary['separate_verifier'] is True and not summary.get('exclusions')
            and summary.get('score_eligible', True) is True and not summary.get('source_regrade'),
            'Invalid execution, grade, transfer or custody')
    if runtime.harbor in ('0.28.0', '0.31.0'):
        require(summary['score_eligible'] is True and summary['harbor_version'] == runtime.harbor
                and summary['scored_rewards'] == summary['rewards'], 'Missing current score evidence')
    obs = read(native / 'isolation.json')
    pin = read(work.parent / 'plan.json')['tasks'][job['id']]['skill'] if 'skill' in job else None
    verify_skill(job, pin, inputs.get('supplied_skills') or {}, obs, summary)
    multi = bool(cfg.get('steps'))
    rows = trial['step_results'] if multi else [trial]
    require(len(rows) == len(names) == len(summary['steps']) == summary['attempted_steps']
            == summary['planned_steps'] and len(obs) == summary['isolation_checkpoints'] == 2*len(names),
            'Incomplete execution or missing step evidence')
    if runtime.bootstrap == BOOTSTRAP:
        require(trial['trial_name'] == trials[0].parent.name, 'Unexpected trial directory')
        controller_evidence(native, trial, cfg, job, runtime, obs)
    require(obs[0]['container'] and len({o['container'] for o in obs}) == 1, 'Unexpected workspace change')
    turns, sessions = [], []
    for i, (name, row, step) in enumerate(zip(names, rows, summary['steps'])):
        require(step['step_name'] == name and (not multi or row['step_name'] == name)
                and step['attempted'] and step['separate_verifier'] and step['disposition'] in ('passed', 'failed')
                and row['verifier_result']['rewards'] == step['rewards'], 'Inconsistent step or grade')
        value = row['verifier_result']['rewards']['reward']
        require(type(value) in (int, float) and value in (0, 1)
                and (value == 1) == (step['disposition'] == 'passed')
                and step.get('score_eligible', True) is True and not step.get('exclusions')
                and row.get('reward_valid', True) is True and row['agent_execution']['started_at']
                and row['agent_execution']['finished_at'], 'Invalid or conflicting step evidence')
        folder = trials[0].parent
        directory = task
        declared = list(cfg.get('artifacts', []))
        if multi:
            folder, directory = folder / 'steps' / name, task / 'steps' / name
            declared += cfg['steps'][i].get('artifacts', [])
        verifier = folder / 'verifier'
        receipts = [p for p in (verifier / 'reward.json', verifier / 'reward.txt') if p.is_file()]
        require(len(receipts) == 1, 'Missing or ambiguous verifier reward')
        receipt = read(receipts[0])
        score = receipt.get('reward') if isinstance(receipt, dict) else receipt
        require(type(score) in (float, int) and score == value, 'Conflicting verifier reward')
        checks = read(verifier / 'checks.json')
        require(checks == step['checks'] and checks['no_agent_credentials_in_verifier'] is True
                and all(checks.get(k, True) is True for k in
                        ('grading_valid', 'worker_boundary_ok', 'evidence_unchanged', 'judge_credentials_cleaned')),
                'Invalid or missing verifier evidence')
        if 'worker_boundary_ok' in checks:
            require(checks.get('trusted_files_unchanged') is True and all(
                    checks.get(k, True) is True for k in ('descendants_cleaned', 'unprivileged',
                      'environment_not_inherited', 'denials', 'probe_exit')), 'Worker integrity not established')
        isolation(obs[2*i:2*i+2], name if multi else None, cfg['environment']['docker_image'], runtime.guest)
        files = transfer(folder, step, obs[2*i+1], declared, version=runtime.harbor)
        session, replies = (None, []) if job['role'] == 'control' else conversation(
            folder, reviewer=job['role'] == 'reviewer')
        if session:
            sessions.append(session)
            if runtime.harbor == '0.31.0':
                trace = step['trace']
                check_trace(trace, version=runtime.harbor, role=job['role'], step=name,
                            session=session, reply=replies[-1])
                require(all(digest(child(folder / 'agent', k)) == v for k, v in trace['files'].items()),
                        'Changed native trace file')
        turns.append(dict(step=name, question=(directory / 'instruction.md').read_text(encoding='utf-8'),
                          reply=replies[-1] if replies else None, progress=replies[:-1], files=files,
                          folder=str(folder.relative_to(work)), usage=row.get('agent_result') or {},
                          session=session))
        if session and runtime.harbor == '0.31.0':
            turns[-1]['trace'] = trace
    if sessions:
        require(len(set(sessions)) == (1 if job['session'] == 'continue' else len(rows)),
                'Fresh or continued session boundary violated')
    status = summary['disposition']
    require(exit_code == (0 if status == 'passed' else 1), 'Launcher and grade disagree')
    grade = summary['rewards']['reward']
    require(type(grade) in (float, int) and grade in (0, 1)
            and trial['verifier_result']['rewards'] == summary['rewards']
            and trial.get('reward_valid', True) is True
            and (grade == 1) == (status == 'passed') == all(s['disposition'] == 'passed'
                                                            for s in summary['steps']),
            'Invalid or inconsistent binary grade')
    require(status != 'passed' or summary['workflow_complete'] is True, 'Incomplete workflow')
    initial = None
    project = obs[0]['canaries'].get('project_files')
    if project is not None:
        for manifest in summary['steps'][0]['artifact_manifest']:
            if manifest['source'] == '/app/project' and not manifest.get('exclude'):
                initial = {manifest['destination'] + '/' + name: h for name, h in project.items()}
    return dict(status=status, grade=grade, turns=turns, sessions=sorted(set(sessions)), initial=initial,
                container=obs[0]['container'], usage=summary['usage'])


def excluded_usage(work, job, runtime):
    """Retain independently attributable counters when an invalid trial cannot be graded."""
    if job['role'] == 'control':
        return {}
    native = work / 'native'
    try:
        snapshot(native)
        trial, = list((native / 'jobs').glob('*/*/result.json'))
        data = read(trial)
        identity(read(native / 'inputs.json'), data, work / 'task', job, runtime)
        rows = data.get('step_results') or [data]
        usage_only = [dict(usage={k: (row.get('agent_result') or {}).get(k) for k in
                                 ('n_input_tokens', 'n_output_tokens', 'n_cache_tokens')}) for row in rows]
        return dict(usage=read(native / 'summary.json').get('usage') or {}, usage_only=usage_only)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError):
        return dict(usage={}, usage_only=[])
