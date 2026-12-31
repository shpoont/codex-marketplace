"""Repeat a reviewed Harbor comparison using the project's own runtime.

For ordinary tasks export the command once. Keep the profile and run state
in private project storage outside the checkout. Use a fresh state for a repeat.

  python -IB comparison install ../harbor.pyz
  python -IB ../harbor.pyz suite spec.json --profile ../profile --state ../run-01
  python -IB ../harbor.pyz status ../run-01/frozen.json --output ../run-01/run

For generated participants, pass --calibration CONTROL_STATE/run to suite,
status and decision. Keep this option on --resume. For compare, supply both
--old-calibration and --new-calibration. A completed run can still be unresolved.

Add --resume to suite for the original state. Prepared comparisons also support:

  python -IB comparison freeze spec.json --profile profile --lock frozen.json
  python -IB comparison run frozen.json --profile profile --output run-01
  python -IB comparison resume frozen.json --profile profile --output run-01
  python -IB comparison report run-01 --output review-01
  python -IB comparison view run-01 --profile profile --job sample --step task
  python -IB comparison report review-01/evidence.zip --output replay-01

Add --report DIR to run or resume to collect and report in the same command.
The offline report command requires no runtime. Always retain the original
records. The compact archive reproduces the report, not the execution.

Run and resume exit 1 for a new participant rejection and 2 for a blocked
operation. Historical grades and decision thresholds remain separate in the report.
Follow events.json for milestones. Resume checks the retained evidence first.
An uncertain dispatch requires reconciliation. Never retry by changing outputs.

For a prepared separate-verifier task with pinned images and declared artifacts,
a minimal spec.json next to the protocol and task directories looks like

  {"schema":1,"harbor":"0.28.0","protocol":"rubric.md","jobs":[
    {"id":"check","task":"tasks/check","case":"example","round":1,
     "role":"control","session":"fresh","expected":1}]}

Use the project's reviewed tasks and grading. For participants replace expected
with arm. Set session to continue for one conversation across multiple steps.
To reuse an original baseline, add reuse with archive (relative evidence.zip)
and its recorded sha256 to the same job. Inputs and runtime must match.
For reviewers supply pair in A/B order using earlier baseline and revised job
IDs for the case and round. Use {{PAIR}} once in the review instruction.
The runner substitutes only ordered replies. Review the project prompts and
fixtures for identity leaks and supply mask_terms for project-specific labels.
Both model roles require model (openai/...), effort, auth (chatgpt) and explicit
--live after authorization. Supply hosts and egress_image for restricted runs.
Use the existing project launcher for other capabilities. Outputs are private.
"""
import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

from bundle import baselines
from calibration import add_calibration, bind
from checkpoint import (before_receipt, collectable, finalize, initialize, reconcile,
                        update, verified_record)
from cleanup import engine, recover
from delivery import stage_skill
from evidence import excluded_usage, inspect
from monitor import activity, event, monitor, owner
from report import destination, generate
from viewer import add_view, view
from status import add_status, show
from suite import register, install, suite
from templates import register_cases, generate as generate_cases
from workspace import register_scan, scan
from decision import compare_runs, decision, register_decision, finding, register_finding
from plan import PAIR, check_bases, check_controllers, check_images, load_plan, prepare, resolve
from records import child, digest, encode, read, require, snapshot, write


def stage(job, plan, root, work, records):
    source = child(root, job['task'])
    pin = plan['tasks'][job['id']]['files']
    require(snapshot(source) == pin, 'Task changed during comparison')
    task = work / 'task'
    rendered = None
    if job['role'] == 'reviewer':
        by_id = {r['id']: r for r in records}
        pair = {alias: [t['reply'] for t in by_id[key]['turns']]
                for alias, key in zip(('A', 'B'), job['pair'])}
        prompt = source / 'instruction.md'
        rendered = prompt.read_text(encoding='utf-8').replace(PAIR, json.dumps(pair, ensure_ascii=False))
        # Never silently rewrite a reply. Include project-specific labels in the reviewed deny list.
        for term in [*job['pair'], *job.get('mask_terms', [])]:
            require(not re.search(r'(?<!\w)' + re.escape(term) + r'(?!\w)', rendered, re.IGNORECASE),
                    'Possible identity leak. Review the project masking before dispatch')
    expected = dict(pin)
    if rendered is not None:
        expected['instruction.md'] = hashlib.sha256(rendered.encode()).hexdigest()
    if not task.exists():
        shutil.copytree(source, task, symlinks=True)
    else:
        # A partial pre-dispatch copy may only contain exact, selected inputs.
        present = snapshot(task)
        require(all(v in (pin.get(k), expected.get(k)) for k, v in present.items()),
                'Changed or unexpected partial task input')
        for path in pin.keys() - present.keys():
            dest = child(task, path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(child(source, path), dest)
    if rendered is not None and digest(task / 'instruction.md') == pin['instruction.md']:
        (task / 'instruction.md').write_bytes(rendered.encode())
    require(snapshot(task) == expected, 'Staging changed the selected task')
    return task


def command(runtime, job, task, work):
    agent = 'oracle' if job['role'] == 'control' else 'codex'
    args = [runtime.python, '-IB', runtime.runner, '--agent', agent, '--task', task,
            '--output', work / 'native', '--name', 'comparison', '--codex-version', runtime.guest]
    if agent == 'codex':
        args.extend(['--model', job['model'], '--effort', job['effort'], '--web-search', 'disabled'])
        if runtime.harbor == '0.31.0':
            args.extend(['--trace-role', job['role']])
        if job['session'] == 'continue':
            args.append('--resume-trajectory')
        if 'skill' in job:
            args.extend(['--skill', work / 'skill' / Path(job['skill']['path']).name])
        for host in job.get('hosts', []):
            args.extend(['--allow-agent-host', host])
    if 'egress_image' in job:
        args.extend(['--egress-image', job['egress_image']])
    return args


def invoke(runtime, job, task, work, *, fd, stall_after, notify):
    with (work / 'launcher.log').open('xb') as log:
        proc = subprocess.Popen(command(runtime, job, task, work), stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, pass_fds=(fd,), start_new_session=True)
        return monitor(proc, lambda: activity(work), notify, stall_after)


def validate(work, job, runtime, records, code):
    result = inspect(work, job, runtime, code)
    require(not any(set(r['sessions']) & set(result['sessions']) for r in records),
            'Native session reused across jobs')
    require(not any(r['container'] == result['container'] for r in records),
            'Guest container reused across jobs')
    if job['role'] == 'control':
        require(result['grade'] == job.get('expected', 1), 'Calibration did not match the reviewed expectation')
    return result


def boundary(phase, job):
    """Fault injection seam for restart tests. There are no user-supplied callbacks."""


ERRORS = (OSError, KeyError, TypeError, IndexError, AttributeError, ValueError, subprocess.SubprocessError)


def receive(work, job, ledger, code=None):
    """A surviving child can finish after its parent exits. Never assume a lost return code."""
    attempt = ledger['attempts'][-1]
    path = work / 'receipt.json'
    if not path.exists():
        reconciled = code is None
        if reconciled:
            try:
                # The pinned runners publish their summary after teardown and return
                # zero only on pass. Validate the grade independently during collection.
                native = work / 'native'
                snapshot(native)
                status = read(native / 'summary.json')['disposition']
                require(status in ('passed', 'failed', 'stopped', 'input_error', 'cancelled',
                                   'infrastructure_error'), 'Unrecognized worker outcome')
                read(native / 'cleanup.json')
                read(native / 'inputs.json')
                code = 0 if status == 'passed' else 1
            except ERRORS as exc:
                raise ValueError(f"{job['id']} dispatch uncertain. Inspect native evidence. No retry. {exc}") from exc
        write(path, dict(exit=code, reconciled=reconciled, files=before_receipt(work)), new=True)
    elif code is None:
        receipt = read(path)
        # Reconcile the small window between publishing the receipt and updating the ledger.
        summary = read(work / 'native/summary.json')
        require(receipt['exit'] == (0 if summary['disposition'] == 'passed' else 1)
                and receipt['files'] == before_receipt(work), 'Conflicting worker receipt after interruption')
    else:
        raise ValueError('Worker receipt already exists')
    boundary('returned', job['id'])
    update(work.parent, ledger, 'received', receipt=digest(path))
    collectable(work, attempt)


def grade(work, job, runtime, records, ledger):
    attempt = ledger['attempts'][-1]
    receipt = collectable(work, attempt)
    request = read(work / 'request.json')
    boundary('collecting', job['id'])
    try:
        require(snapshot(work / 'task') == request['inputs'], 'Staged inputs changed after preparation')
        result = validate(work, job, runtime, records, receipt['exit'])
    except ERRORS as exc:
        result = dict(status='invalid', grade=None, error=str(exc), **excluded_usage(work, job, runtime))
    files = {**receipt['files'], 'receipt.json': attempt['receipt']}
    record = {**job, **result, 'exit': receipt['exit'], 'exit_inferred': receipt['reconciled'],
              'evidence': files}
    path = work / 'record.json'
    if path.exists():
        require(encode(read(path)) == encode(record), 'Conflicting partial grade')
    else:
        write(path, record, new=True)
    update(work.parent, ledger, 'graded', record=digest(path))
    boundary('graded', job['id'])


def attempt_job(plan, root, output, runtime, args, fd, ledger, records, job):
    i, total = len(records), len(plan['spec']['jobs'])
    work = output / job['id']

    def notify(kind):
        action = 'Inspect the job if needed. Still waiting without retry' if kind == 'stalled' else None
        event(output, kind, i, total, job, action)

    if len(ledger['attempts']) == i:
        ledger['attempts'].append(dict(id=job['id']))
        update(output, ledger, 'staging')
    if ledger['attempts'][i]['phase'] == 'staging':
        work.mkdir(mode=0o700, exist_ok=True)
        task = stage(job, plan, root, work, records)
        boundary('staging', job['id'])
        request = dict(job=job, inputs=snapshot(task))
        path = work / 'request.json'
        if path.exists():
            require(encode(read(path)) == encode(request), 'Conflicting partial request')
        else:
            write(path, request, new=True)
        update(output, ledger, 'prepared', request=digest(path))
        boundary('prepared', job['id'])
    attempt = ledger['attempts'][i]
    if attempt['phase'] == 'prepared':
        if 'skill' in job:
            stage_skill(root, work, job, plan['tasks'][job['id']]['skill'])
        update(output, ledger, 'dispatched', engine=engine())
        event(output, 'dispatched', i, total, job, public=False)
        boundary('dispatched', job['id'])
        code = invoke(runtime, job, work / 'task', work, fd=fd, stall_after=args.stall_after, notify=notify)
        boundary('worker-exited', job['id'])
        receive(work, job, ledger, code)
    elif attempt['phase'] == 'dispatched':
        receive(work, job, ledger)
        notify('reconciled')
    if attempt['phase'] == 'received':
        grade(work, job, runtime, records, ledger)
    record = verified_record(work, attempt)
    try:
        removed = recover(work, attempt['engine'])
    except ERRORS as exc:
        event(output, 'cleanup-pending', i, total, job, 'Review ownership and resume. Preserve this grade')
        raise ValueError(f"{job['id']} cleanup pending. Grade retained. {exc}") from exc
    update(output, ledger, 'closed', removed=removed)
    records.append(record)
    if record['status'] == 'invalid':
        event(output, 'invalid', i + 1, total, job, 'Inspect record.json before further work')
    else:
        milestone = (i + 1) % max(1, (total + 3) // 4) == 0 and i + 1 < total
        event(output, 'verified', i + 1, total, job, public=milestone)


def reuse(output, job, prior, ledger, records, total):
    """Import a pinned reply as historical evidence without launching a participant."""
    work = output / job['id']
    if len(ledger['attempts']) == len(records):
        ledger['attempts'].append(dict(id=job['id']))
        update(output, ledger, 'staging')
    work.mkdir(mode=0o700, exist_ok=True)
    require(not any(set(prior['original']['sessions']) & set(r['sessions']) for r in records),
            'Duplicate baseline session')
    files = {}

    def seal(name, value):
        path = work / name
        if path.exists():
            require(encode(read(path)) == encode(value), 'Conflicting retained evidence')
        else:
            write(path, value, new=True)
        files[name] = digest(path)

    seal('request.json', dict(job=job, inputs=job['reuse']))
    seal('retained.json', prior)
    seal('receipt.json', dict(source=prior['record_sha256'], archive=job['reuse']['sha256']))
    row = dict(job, **prior['original'], retained=True, evidence=dict(files))
    seal('record.json', row)
    update(output, ledger, 'closed', request=files['request.json'], receipt=files['receipt.json'],
           record=files['record.json'])
    records.append(row)
    event(output, 'retained', len(records), total, job, public=False)


def perform(plan, root, output, runtime, args):
    jobs = plan['spec']['jobs']
    resume = args.action == 'resume'
    prior = baselines(root, plan)
    if not resume:
        require(args.live or all(j['role'] == 'control' or 'reuse' in j for j in jobs),
                'Live model roles require explicit approval and --live')
        output.mkdir(mode=0o700, parents=True)
    with owner(output) as fd:
        if resume:
            ledger, records = reconcile(output, plan)
        else:
            protocol = child(root, plan['spec']['protocol']).read_bytes()
            ledger, records = initialize(output, plan, protocol), []
        if not ledger['result']:
            checked = False
            event(output, 'resuming' if resume else 'started', len(records), len(jobs),
                  jobs[len(records)] if len(records) < len(jobs) else None)
            for job in jobs[len(records):]:
                if records and records[-1]['status'] == 'invalid':
                    break
                try:
                    if job['id'] in prior:
                        reuse(output, job, prior[job['id']], ledger, records, len(jobs))
                        continue
                    # Close out any already launched job before checking future dispatch permission.
                    active = ledger['attempts'][len(records):]
                    if not checked and (not active or active[0]['phase'] in ('staging', 'prepared')):
                        future = [j for j in jobs[len(records):] if 'reuse' not in j]
                        require(args.live or all(j['role'] == 'control' for j in future),
                                'Remaining model roles require explicit approval and --live')
                        bind(plan, root, args.calibration)
                        recovery = check_controllers(runtime, root, future)
                        if recovery:
                            event(output, 'controller', len(records), len(jobs), job,
                                  recovery['action'] + ' ' + recovery['image'], public=False)
                        for base in check_bases(runtime, root, future):
                            event(output, 'agent_base', len(records), len(jobs), job,
                                  base['action'] + ' ' + base['digest'], public=False)
                        check_images(sorted({im for j in future for im in plan['tasks'][j['id']]['images']}))
                        checked = True
                    attempt_job(plan, root, output, runtime, args, fd, ledger, records, job)
                except ERRORS:
                    event(output, 'blocked', len(records), len(jobs), job, 'Inspect this job before proceeding')
                    raise
            result = finalize(output, plan, ledger, records)
            event(output, result['status'], len(records), len(jobs), public=False)
        else:
            result = read(output / 'results.json')
        return finish(output, result)


def finish(output, result):
    records, status = result['records'], result['status']
    print(json.dumps(dict(status=status, planned=result['planned'], recorded=len(records),
                          results=str(output / 'results.json'))))
    if status != 'complete':
        print(records[-1]['id'] + ': ' + records[-1]['error'], file=sys.stderr)
        return 2
    return int(any(r['status'] == 'failed' and r['role'] == 'participant' and not r.get('retained')
                   for r in records))


REPORT_HELP = """Rebuild the private comparison, full transcript and usage estimate offline.

Set decision in the original spec to {"min_wins":{"case":3},"critical_veto":true}
for a project that uses the paired rule. Omit it for descriptive results only.
A final review reply is a JSON object with A and B ratings, preference (A, B
or tie) and a reason. Each rating has grade (0 or 1), critical (boolean) and
observations (a list of name, turn numbered from 1, and an exact quote).
Keep the original baseline grade on the participant record. The reviewer
rates those same replies independently. Missing judgments keep the report masked.

Optional measurement JSON accepts window (start, end with zones), scope,
rates by model [uncached, cached, output] per million and coordinator records
(response_id, at, model, phase, uncached, cached, output). Use coordinator_total
(model, responses and counts) instead for a recorded aggregate. Retries are
separate retained usage records with unique id and retry_of pointing to a job.
Missing usage stays unknown. No report command runs a model.
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest='action', required=True)
    report = actions.add_parser('report', allow_abbrev=False, description=REPORT_HELP,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    report.add_argument('source', type=Path, help='Completed output directory or evidence.zip')
    report.add_argument('--output', type=Path, required=True, help='New private report directory')
    report.add_argument('--measurement', type=Path, help='Optional recorded usage and rates JSON')
    report.add_argument('--sha256', help='Expected independent SHA-256 digest of the archive')
    add_view(actions)
    add_status(actions)
    register(actions)
    register_cases(actions)
    register_scan(actions)
    register_decision(actions)
    register_finding(actions)
    compare = actions.add_parser('compare', help='Compare two versions under the same plan')
    compare.add_argument('previous', type=Path)
    compare.add_argument('current', type=Path)
    compare.add_argument('--old-calibration', type=Path)
    compare.add_argument('--new-calibration', type=Path)
    compare.add_argument('--old-grades', type=Path)
    compare.add_argument('--new-grades', type=Path)
    for action in ('freeze', 'run', 'resume'):
        cmd = actions.add_parser(action, allow_abbrev=False)
        add_calibration(cmd)
        cmd.add_argument('--profile', type=Path, required=True, help='Reviewed project profile')
        cmd.add_argument('--cache', type=Path, help='Explicit location of its existing cache')
        if action == 'freeze':
            cmd.add_argument('spec', type=Path, help='JSON spec next to the protocol and task directories')
            cmd.add_argument('--lock', type=Path, required=True, help='New lock next to the spec')
        else:
            cmd.add_argument('lock', type=Path)
            cmd.add_argument('--output', type=Path, required=True)
            cmd.add_argument('--report', type=Path, help='Also create a private report in this new directory')
            cmd.add_argument('--measurement', type=Path, help='Recorded measurement JSON for --report')
            cmd.add_argument('--stall-after', type=float, default=300, metavar='SECONDS',
                             help='Warn once after inactivity. This never terminates a job')
            cmd.add_argument('--live', action='store_true',
                             help='Only after authorization for every configured model role')
    args = parser.parse_args(argv)
    if args.action == "status":
        return show(args)
    try:
        if args.action == 'compare':
            try:
                result = compare_runs(args.previous, args.current, args.old_grades, args.new_grades,
                                      args.old_calibration, args.new_calibration)
            except ERRORS:
                print('Comparison withheld. Check masking, input equivalence and project judgments.', file=sys.stderr)
                return 2
            print(json.dumps(result))
            return 2 if 'counts' not in result else 0
        if args.action == "finding":
            try:
                item = finding(args.run, args.job, args.step, args.record, args.field, args.limit)
            except ERRORS:
                print("Finding withheld. Verify authorization, record digest, turn and review status.", file=sys.stderr)
                return 2
            print(json.dumps(item))
            return 0
        if args.action == "decision":
            try:
                result = decision(args.run, args.grades, args.calibration)
            except ERRORS:
                print("Decision withheld. Verify grade bindings, masks and project rules.", file=sys.stderr)
                return 2
            print(json.dumps(result))
            return {"proceed": 0, "hold": 1, "unresolved": 2}[result["decision"]]
        if args.action == 'workspace':
            try:
                print(json.dumps(scan(args)))
                return 0
            except ERRORS:
                print('Workspace unverified. Check the selection, permissions and scan deadline. Withhold the grade.', file=sys.stderr)
                return 2
        if args.action == "cases":
            return generate_cases(args)
        if args.action == "install":
            return install(args.destination)
        if args.action == "suite":
            return suite(args, main)
        if args.action == 'report':
            return generate(args.source, args.output, args.measurement, args.sha256)
        profile = args.profile.resolve()
        cache = (args.cache or profile / '.harbor-runtime').absolute()
        runtime = resolve(profile, cache)
        if args.action == 'view':
            require(runtime.harbor == '0.31.0', 'Viewing needs a checked 0.31.0 profile. Use the offline report.')
            if Path(sys.prefix).resolve() != runtime.python.parent.parent.resolve():
                command = sys.argv[1:] if argv is None else argv
                os.execv(runtime.python, [str(runtime.python), '-IB', str(Path(__file__).parent), *command])
            return view(args)
        lock = args.lock.absolute()
        if args.action == 'freeze':
            require(lock.parent == args.spec.absolute().parent, 'Keep the lock next to the spec')
            plan = prepare(lock.parent, read(args.spec), runtime)
            target = lock
        else:
            target = args.output.absolute()
            plan = load_plan(lock, runtime, target.resolve())
            require(math.isfinite(args.stall_after) and args.stall_after > 0, 'Invalid stall interval')
        if args.action == 'resume':
            require(target.is_dir() and not target.is_symlink(), 'Missing or unsafe comparison directory')
        else:
            require(not target.exists() and not target.is_symlink(), 'Output already exists. Preserve it.')
        require(not target.resolve().is_relative_to(cache.resolve())
                and not any((p / '.codex-plugin/plugin.json').exists() for p in target.resolve().parents),
                'Keep outputs outside the installed plugin and runtime cache')
        if args.action == 'freeze':
            bind(plan, lock.parent, args.calibration, freezing=True)
            write(lock, plan, new=True)
            print(json.dumps({'jobs': len(plan['spec']['jobs']), 'lock_sha256': digest(lock)}))
            return 0
        require(args.report or not args.measurement, 'Supply --report with --measurement')
        if args.report:
            destination(args.report, target)
            require(not target.resolve().is_relative_to(args.report.resolve())
                    and not args.report.resolve().is_relative_to(cache.resolve()), 'Reports require a distinct location')
            if args.measurement:
                read(args.measurement)
        status = perform(plan, lock.parent, target, runtime, args)
        if args.report:
            return generate(target, args.report, args.measurement) or status
        return status
    except (*ERRORS, zipfile.BadZipFile) as exc:
        print(f'Comparison blocked: {exc}', file=sys.stderr)
        return 2
