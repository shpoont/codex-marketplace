"""Reconcile project-owned judgments with actual sealed participant attempts."""
from collections import Counter
from hashlib import sha256
from pathlib import Path

from bundle import capture
from calibration import add_calibration, apply_calibration
from interpret import interpret
from records import digest, identifier, read, require


def assess(run, saved, report, grades=None, calibration=None):
    """Use one verified snapshot for the decision, status and comparison."""
    require(not report['masked'], 'Complete masked reviews before disclosing results')
    data = read(grades) if grades else {}
    records = {r['id']: r for r in saved['records']}
    selected = {j['id']: j for j in saved['jobs'] if j['role'] == 'participant'}
    external = data.get('judgments', {})
    rule = data.get('rule') if grades else (saved['decision'] or {}).get('rule')
    require(rule in (None, 'all-pass'), 'Use the project decision for custom rules')
    if grades:
        require(selected and set(data) == {'plan', 'rule', 'judgments'} and data['plan'] == saved['plan_sha256']
                and isinstance(external, dict) and external.keys() <= selected.keys(),
                'Project result belongs to another selection')
    results = {}
    critical = 0
    for key in selected:
        row = records.get(key)
        if not row or row['status'] == 'invalid':
            require(key not in external, 'Cannot grade an excluded attempt')
            results[key] = 'excluded' if row else 'pending'
            continue
        if key not in external:
            results[key] = 'pending' if grades else row['status']
            continue
        item = external[key]
        require(item['record'] == digest(run / key / 'record.json')
                and item['state'] in ('passed', 'failed', 'excluded', 'pending')
                and type(item['critical']) is bool and type(item['valid']) is bool,
                'Missing or conflicting project judgment')
        state = item['state']
        if not item['valid']:
            state = 'excluded'
        elif item['critical'] or row['grade'] == 0:
            require(state != 'passed', 'Conflicting failure or critical flag')
            critical += int(item['critical'])
        results[key] = state

    counts = Counter(results.values())
    failed = [k for k in results if results[k] == 'failed'][:8]
    pairs = report['pairs']
    policy = saved['decision']
    paired = bool(policy and 'min_wins' in policy)
    complete = paired and 2 * len(pairs) == len(selected)
    veto = paired and policy['critical_veto'] and any(p['revised']['critical'] for p in pairs)
    # A paired loss may be allowed. A reviewer pass cannot override a
    # failed independent check on the same candidate response.
    conflict = any(p['revised']['grade'] == 1 and results[p['revised']['id']] == 'failed'
                   for p in pairs)
    unmet = any(c['meets_rule'] is False for c in report['cases'].values())
    result, owner = 'unresolved', 'project owner'
    if counts['excluded'] or counts['pending'] or report['exclusions']:
        reason, action = 'Evidence incomplete.', 'Resolve missing review or invalid evidence before deciding.'
        owner = 'reviewer' if not report['exclusions'] else 'operator'
    elif not selected:
        reason, action = 'Controls only.', 'Use these checks for calibration only.'
        owner = 'operator'
    elif veto or critical:
        result, reason, action = 'hold', 'Critical veto.', 'Review the flagged evidence.'
    elif conflict:
        result, reason, action = 'hold', 'Independent check failed.', 'Review the conflicting grades.'
    elif unmet:
        result, reason, action = 'hold', 'Paired threshold missed.', 'Review the unmet paired criterion.'
    elif rule == 'all-pass':
        # The independent project check cannot erase a loss in a revised review.
        loss = counts['failed'] or any(p['revised']['grade'] == 0 for p in pairs)
        result = 'hold' if loss else 'proceed'
        reason = 'All-pass rule failed.' if loss else 'All required project checks passed.'
        action = 'Review the failed criteria.' if loss else 'Proceed to the next phase.'
    elif complete and not grades:
        result, reason, action = 'proceed', 'Paired rule met.', 'Proceed and retain all losses.'
    else:
        reason, action = 'No complete decision rule.', 'Apply the project decision rule.'
    summary = dict(decision=result, reason=reason, next=action, owner=owner,
                   plan=saved['plan_sha256'], cases=len({j['case'] for j in selected.values()}),
                   selected=len(results), completed=sum(k in records for k in selected),
                   counts=dict(counts), eligible=counts['passed'] + counts['failed'],
                   controls=len(report['controls']), paired_rounds=len(pairs),
                   failures=failed, references={k: digest(run / k / 'record.json') for k in failed})
    if pairs:
        summary['paired_cases'] = {
            k: {f: row[f] for f in ('wins', 'required', 'rounds', 'revised_critical')}
            for k, row in list(report['cases'].items())[:8]}
        summary['missed_wins'] = [dict(case=p['case'], round=p['round'])
                                  for p in pairs if not p['win']][:8]
    apply_calibration(summary, run, calibration, saved)
    return results, rule, summary


def outcomes(run, grades=None, calibration=None):
    saved = capture(run, {})
    rows, rule, answer = assess(run, saved, interpret(saved), grades, calibration)
    return saved, answer, rows, rule


def decision(run, grades=None, calibration=None):
    return outcomes(run, grades, calibration)[1]


def register_decision(actions):
    p = actions.add_parser('decision', help='Apply recorded project checks to the original evidence')
    p.add_argument('run', type=Path)
    add_calibration(p)
    p.add_argument('--grades', type=Path, help='Private project judgments bound to the plan and records')


def finding(run, job, step, record, field, limit):
    """Require the project owner's explicit selection of one public field."""
    from excerpt import reviewed
    from records import child
    require(0 < limit <= 4096, 'Choose a bounded excerpt')
    saved = capture(run, {})
    require(not interpret(saved)['masked'], 'Review pending')
    rows = [r for r in saved['records'] if r['id'] == identifier(job)]
    require(len(rows) == 1, 'Unknown attempt')
    row = rows[0]
    require(row['role'] == 'participant' and not row.get('retained') and row['status'] in ('passed','failed')
            and digest(child(run, job + '/record.json')) == record, 'Unknown or excluded participant')
    turns = [t for t in row['turns'] if t['step'] == identifier(step)]
    require(len(turns) == 1 and field in ('reply', 'grade'), 'Select a permitted field and turn')
    result = dict(record=record, case=row['case'], round=row['round'], job=job, step=step)
    if field == 'reply':
        reply = turns[0]['reply']
        reviewed(reply)
        result.update(reply=reply[:limit], truncated=len(reply) > limit, reply_sha256=sha256(reply.encode()).hexdigest())
    else:
        result.update(attempt_grade=row['grade'])
    return result


def register_finding(actions):
    p = actions.add_parser('finding', help='Read one authorized participant field after masking ends')
    p.add_argument('run', type=Path)
    for name in ('job', 'step', 'record'):
        p.add_argument('--' + name, required=True)
    p.add_argument('--field', choices=['reply', 'grade'], required=True)
    p.add_argument('--limit', type=int, default=600, help='Maximum characters, up to 4096')


def compare_runs(left, right, old_grades=None, new_grades=None, old_calibration=None, new_calibration=None):
    """Compare equivalent inputs across a single deliberate subject change."""
    from records import read
    from checkpoint import fingerprint
    a, previous, before, rule = outcomes(left, old_grades, old_calibration)
    b, answer, after, other_rule = outcomes(right, new_grades, new_calibration)
    require(before and after, 'No participant grades')
    missing = [flag for flag, result in (('--old-calibration', previous), ('--new-calibration', answer))
               if result.get('calibration_status', 'verified') != 'verified']
    if missing:
        return dict(decision=dict(decision='unresolved', owner='operator',
                                   reason='Comparison needs verified calibration for each version.',
                                   next='Supply the original control runs with ' + ' and '.join(missing) + '.'))
    require(bool(old_grades) == bool(new_grades) and rule == other_rule and
            a['runtime'] == b['runtime'] and a['protocol_sha256'] == b['protocol_sha256']
            and a['decision'] == b['decision'] and before.keys() == after.keys(),
            'Runtime, selection or protocol changed')
    def split(path, saved):
        plan = read(path / 'plan.json')
        require(fingerprint(plan) == saved['plan_sha256'], 'Plan changed')
        # Both independent control runs were checked against their respective
        # locks above. Compare the requirements, not their execution IDs.
        plan.pop('calibration_sha256', None)
        plan['spec'].pop('calibration_id', None)
        targets = set()
        for job in plan['spec']['jobs']:
            if job['role'] == 'participant':
                subject = job.pop('skill')
                pin = plan['tasks'][job['id']].pop('skill')
                targets.add((subject['version'], fingerprint(pin['files']), pin['name']))
        require(len(targets) == 1, 'Expected one evaluated version per run')
        return plan, targets.pop()
    p, old = split(left, a)
    q, new = split(right, b)
    require(p == q and old[2] == new[2] and old[0] != new[0] and old[1] != new[1],
            'Expected the same plan with a distinct version and content')
    groups = {k: [] for k in ('regressed', 'improved', 'unchanged', 'unresolved')}
    for key, value in before.items():
        current = after[key]
        if {value, current} & {'pending', 'excluded'}:
            group = 'unresolved'
        elif value == current:
            group = 'unchanged'
        else:
            group = 'regressed' if current == 'failed' else 'improved'
        groups[group].append(key)
    return dict(previous=old[0], current=new[0], counts={k: len(v) for k,v in groups.items()},
                changes={k:v[:8] for k,v in groups.items() if k != 'unchanged'},
                previous_counts=dict(Counter(before.values())), decision=answer)
