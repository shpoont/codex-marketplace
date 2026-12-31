"""Reconcile generated JSON controls against frozen participant tasks and native receipts."""
from pathlib import Path
from types import SimpleNamespace

from bundle import capture
from checkpoint import fingerprint
from evidence import inspect
from interpret import interpret
from plan import config, task_spec
from records import child, decode, digest, read, require
from templates import CHECK, solution


def add_calibration(parser):
    parser.add_argument('--calibration', type=Path, metavar='CONTROL_RUN',
                        help='Original controls run directory for generated participants')


def required(plan, task):
    spec = plan['spec']
    participants = [job for job in spec['jobs'] if job['role'] == 'participant']
    if 'calibration' in spec or 'calibration_id' in spec or 'calibration_sha256' in plan:
        return bool(participants)
    # Earlier exports predate the explicit contract. Match their frozen native
    # layout too. Custom plans and ordinary mixed runs retain their own rules.
    return len(participants) == len(spec['jobs']) and spec['protocol'] == 'criteria.json' and any(
        job['id'] == 'case-' + job['case'] and 'tests/check.py' in plan['tasks'][job['id']]['files']
        and config(task(job))['task']['name'] == 'local/json-' + job['case'] for job in participants)


def task_identity(plan, job, task):
    """Compare every prepared input except the control program and subject skill."""
    pin = {k: v for k, v in plan['tasks'][job['id']].items() if k != 'skill'}
    actual = task_spec(task, job, current=True)
    require(actual == pin, 'Prepared task changed')
    cfg = config(task)
    # The preparation marker hashes the solution too. Keep all other provenance,
    # including the base digest, and compare the underlying files themselves.
    marker = cfg.get('metadata', {}).get('harbor_codex')
    if marker is not None:
        marker.pop('inputs_sha256')
    files = actual['files']
    files.pop('task.toml')
    if job['role'] == 'control':
        for step in cfg.get('steps') or [None]:
            prefix = 'steps/' + step['name'] + '/' if step else ''
            files.pop(prefix + 'solution/solve.sh')
    return cfg, actual


def replay(run, plan, job, row):
    """Recheck the native verifier, transfer, isolation and cleanup without running any code from the run."""
    work = child(run, job['id'])
    rt = plan['runtime']
    runtime = SimpleNamespace(harbor=rt['harbor'], guest=rt['guest'], bootstrap=rt['bootstrap'],
                              runner_sha256=rt['runner'])
    require(row['status'] in ('passed', 'failed') and not row.get('retained')
            and row['exit'] == read(work / 'receipt.json')['exit'], 'Invalid calibration attempt')
    observed = inspect(work, job, runtime, row['exit'])
    require(all(row[k] == v for k, v in observed.items()), 'Native result differs from the recorded grade')
    final = observed['turns'][-1]
    folder = child(work, final['folder'])
    require(read(folder / 'verifier/checks.json')['answer'] is bool(row['grade']), 'Wrong final check')
    return folder, final


def oracle(work, folder, final, kind, expected):
    """Verify the actual final answer was produced by the selected control."""
    name = 'artifacts/project/answer.json'
    path = child(folder, name)
    require(digest(path) == final['files'][name], 'Missing control answer')
    value = path.read_text(encoding='utf-8').removesuffix('\n')
    obj = decode(value)
    require(isinstance(obj, dict), 'Expected control object')
    task = work / 'task'
    step = task if final['step'] == 'task' else child(task, 'steps/' + final['step'])
    require((step / 'solution/solve.sh').read_text(encoding='utf-8') == solution(value),
            'Wrong control program')
    if expected is not None:
        require(fingerprint(obj) == expected[kind], 'Control answer differs from the selection')
    if kind == 'expected':
        require((task / 'tests/check.py').read_text(encoding='utf-8') ==
                'EXPECTED = ' + repr(value) + '\n' + CHECK, 'Different expected answer or grader')
    return fingerprint(obj)


def verify(plan, task, controls):
    """Require the full pair for every selected generated case, from one sealed run."""
    # Bind the original plan, ledger, dispatch history and result bytes. The
    # result contains all graded records, including their native file digests.
    files = ('plan.json', 'ledger.json', 'events.json', 'protocol', 'results.json')
    require(controls.is_dir() and not controls.is_symlink(), 'Missing or unsafe control run')
    pin = {name: digest(child(controls, name)) for name in files}
    saved = capture(controls, {})
    report = interpret(saved)
    source = read(controls / 'plan.json')
    require(fingerprint(source) == saved['plan_sha256'] and report['status'] == 'complete'
            and not report['masked'] and saved['runtime'] == plan['runtime']
            and source['spec'].get('calibration_id') == plan['spec'].get('calibration_id')
            and saved['protocol_sha256'] == plan['protocol_sha256'], 'Calibration selection changed')
    jobs = plan['spec']['jobs']
    cases = {j['case']: j for j in jobs}
    contract = plan['spec'].get('calibration')
    require(len(cases) == len(jobs) and all(j['role'] == 'participant' for j in jobs)
            and (contract is None or contract.keys() == cases.keys()), 'Different case selection')
    pairs = {(j['case'], j['expected']): (j, row)
             for j, row in zip(saved['jobs'], saved['records'], strict=True)}
    require(len(pairs) == len(saved['jobs']) == 2 * len(cases)
            and all(j['role'] == 'control' for j in saved['jobs']), 'Unexpected controls')
    guests = set()
    for key, participant in cases.items():
        identity = task_identity(plan, participant, task(participant))
        answers = set()
        for kind, grade in [('expected', 1), ('wrong', 0)]:
            job, row = pairs[key, grade]
            work = child(controls, job['id'])
            require(job['round'] == participant['round'] and job['session'] == 'fresh'
                    and job.get('egress_image') == participant.get('egress_image')
                    and row['grade'] == grade and row['container'] not in guests
                    and task_identity(source, job, work / 'task') == identity, 'Mismatched control')
            guests.add(row['container'])
            folder, final = replay(controls, source, job, row)
            answers.add(oracle(work, folder, final, kind, contract[key] if contract is not None else None))
        require(len(answers) == 2, 'Identical control answers')
    require(pin == {name: digest(child(controls, name)) for name in files}, 'Control run changed')
    return fingerprint(pin), report['controls'], guests


ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError, RecursionError)


def bind(plan, root, controls, *, freezing=False):
    """Pin one reviewed control run, without saving a machine-specific location."""
    def task(job):
        return child(root, job['task'])

    if not required(plan, task):
        require(controls is None, 'Unexpected calibration for this plan')
        return
    require(controls is not None, 'Supply --calibration CONTROL_STATE/run for the generated participants.')
    try:
        pin, _, _ = verify(plan, task, controls)
    except ERRORS:
        raise ValueError('Calibration mismatch. Check the original controls run and selected tasks.') from None
    if freezing:
        plan['calibration_sha256'] = pin
    else:
        check_pin(plan, pin)


def check_pin(plan, pin):
    if 'calibration' in plan['spec'] or 'calibration_sha256' in plan:
        require(plan.get('calibration_sha256') == pin, 'Restore the control run bound at freeze time')


def apply_calibration(summary, run, controls, saved):
    """Only verified controls can qualify a positive decision. Preserve holds and pending reviews."""
    plan = read(run / 'plan.json')
    require(fingerprint(plan) == summary['plan'], 'Participant plan changed')

    def task(job):
        return child(run, job['id']) / 'task'

    if not required(plan, task):
        require(controls is None, 'Unexpected calibration for this plan')
        return
    summary.update(calibration_status='missing', required_controls=2 * summary['cases'])
    if controls is not None:
        try:
            pin, grades, guests = verify(plan, task, controls)
            check_pin(plan, pin)
            for job, row in zip(saved['jobs'], saved['records'], strict=True):
                require(row['container'] not in guests, 'Reused guest')
                guests.add(row['container'])
                replay(run, plan, job, row)
        except ERRORS:
            summary.update(calibration_status='invalid')
        else:
            summary.update(controls=len(grades), calibration=grades[:8], calibration_sha256=pin,
                           calibration_status='verified')
            return
    if summary['decision'] == 'proceed':
        missing = summary['calibration_status'] == 'missing'
        summary.update(decision='unresolved', owner='operator',
                       reason='Required calibration missing.' if missing else
                       'Required calibration or native evidence could not be verified.',
                       next='Supply --calibration with the original controls run directory.' if missing else
                       'Check --calibration against the frozen controls and restore any missing native receipts.')
