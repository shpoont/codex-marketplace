"""Read-only, bounded answers from primary receipts. No cached grade is authoritative."""
import json
from pathlib import Path

from bundle import capture
from calibration import add_calibration, bind
from checkpoint import fingerprint, reconcile
from interpret import interpret
from decision import assess
from monitor import owner
from records import child, digest, read, require


def waiting(base, **state):
    return dict(decision='unresolved', owner='operator') | base | state


def status(lock, run, grades=None, calibration=None):
    plan = read(lock)
    jobs = plan['spec']['jobs']
    base = dict(harbor=plan['runtime']['harbor'], planned=len(jobs), recorded=0,
                evidence=fingerprint(plan), masked=True)
    require(not run.is_symlink(), 'Linked output')
    if not run.exists():
        return waiting(base, status='new', next='Check the project profile before a new run.')
    try:
        with owner(run, read_only=True):
            ledger, rows = reconcile(run, plan)
            base.update(recorded=len(rows))
            if not ledger['result']:
                pending = ledger['attempts'][len(rows):]
                if pending and pending[0]['phase'] == 'dispatched':
                    return waiting(base, status='uncertain', next='Reconcile dispatch before continuing.')
                # Collection of a received job takes priority over new dispatch.
                if ('calibration_sha256' in plan and len(rows) < len(jobs)
                        and (not pending or pending[0]['phase'] in ('staging', 'prepared'))):
                    try:
                        bind(plan, lock.parent, calibration)
                    except ValueError:
                        return waiting(base, status='interrupted', reason='Calibration unverified.',
                                       next='Restore the original controls with --calibration before resuming.')
                return waiting(base, status='interrupted', next='Resume this run to collect outstanding work.')
    except ValueError as exc:
        if str(exc).startswith('Comparison still active.'):
            return waiting(base, status='running', recorded=None, next='Wait for a milestone.')
        raise
    bundle = capture(run, {})
    require(bundle['plan_sha256'] == base['evidence'], 'Different plan')
    result = interpret(bundle)
    base.update(recorded=len(bundle['records']), masked=result['masked'],
                status=result['status'], evidence=ledger['result'])
    if result['masked']:
        return waiting(base, next='Resolve the missing or invalid review. Keep grades withheld.')
    # Interpretation may give several reasons for one job, including jobs
    # never dispatched. Count affected attempts separately from missing ones.
    excluded = {e['job'] for e in result['exclusions']}
    invalid = [row for row in bundle['records'] if row['id'] in excluded]
    action = ('Check the excluded attempts in the private report.' if invalid else
              'Apply the project criteria. Keep valid failures.')
    for row in invalid:
        key = 'native/summary.json'
        if key not in row['evidence']:
            continue
        path = child(run, row['id'] + '/' + key)
        require(digest(path) == row['evidence'][key], 'Native summary changed')
        # Never echo arbitrary native errors, job identifiers or assignments.
        reasons = read(path).get('exclusions') or []
        if any(isinstance(r, str) and r.rsplit(': ', 1)[-1] == 'verifier credential boundary unproven'
               for r in reasons):
            action = ('Ask the verifier author to check the agent credential isolation evidence in '
                      'checks.json before a new attempt.')
            break
    outcomes, _, answer = assess(run, bundle, result, grades, calibration)
    # Summarize the same verified records, without opening replies or revealing
    # pair assignments. An excluded or pending judgment is never a grade.
    if result['controls']:
        answer['calibration'] = result['controls'][:8]
    if outcomes and not result['pairs']:
        answer['verified_participants'] = [
            dict(id=r['id'], turns=len(r['turns']), sessions=len(r['sessions']),
                 skill='skill' in r, grade=int(outcomes[r['id']] == 'passed'),
                 record=digest(run / r['id'] / 'record.json'),
                 steps=[t['step'] for t in r['turns'][:8]], final_step=r['turns'][-1]['step'])
            for r in bundle['records'] if r['id'] in outcomes
            and outcomes[r['id']] in ('passed', 'failed') and not r.get('retained')][:8]
        answer['participant_usage'] = result['usage']['roles']['participant']
    if invalid:
        answer.update(next=action, owner='verifier author' if 'checks.json' in action else 'operator')
    return dict(**answer, **base, rejected=sum(r['grade'] == 0 for r in result['participants']),
                exclusions=len(invalid), unrecorded=len(jobs) - len(bundle['records']))


def add_status(actions):
    p = actions.add_parser('status', allow_abbrev=False, help='Verify saved progress without dispatch')
    add_calibration(p)
    p.add_argument('lock', type=Path)
    p.add_argument('--grades', type=Path, help='Plan-bound independent project judgments')
    p.add_argument('--output', type=Path, required=True)


def show(args):
    try:
        result = status(args.lock, args.output, args.grades, args.calibration)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError):
        result = waiting({}, status='unavailable', next='Verify the lock, permissions, grades and evidence.')
    print(json.dumps(result))
    return 2 if result['status'] in {'uncertain', 'incomplete', 'unavailable'} else 0
