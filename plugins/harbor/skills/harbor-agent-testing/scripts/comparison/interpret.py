"""Interpret finalized blind judgments. The project supplies every grade and threshold."""
from collections import Counter, defaultdict
import re

from accounting import account
from plan import decision_policy, validate_jobs
from records import check_trace, decode, identifier, require


def changes(old, new):
    """Distinguish a missing start snapshot from a known empty directory."""
    if old is None:
        return {name: 'observed' for name in sorted(new)}
    return {k: 'created' if k not in old else 'removed' if k not in new else 'updated'
            for k in sorted(set(old) | set(new)) if old.get(k) != new.get(k)}


def binary(value):
    return type(value) in (float, int) and value in (0, 1)


def check_record(job, row):
    require(all(row.get(k) == v for k, v in job.items()), 'Result does not match planned job')
    if row['status'] == 'invalid':
        require(row['grade'] is None, 'Invalid attempt cannot contribute a grade')
        return
    require(binary(row['grade']) and row['status'] == ('passed' if row['grade'] else 'failed'),
            'Missing or conflicting recorded grade')
    turns = row['turns']
    require(turns and len({t['step'] for t in turns}) == len(turns), 'Missing or duplicate turns')
    if job['role'] != 'control':
        sessions = {t['session'] for t in turns}
        require(all(isinstance(t['reply'], str) and t['reply'].strip() and t['session'] for t in turns)
                and sessions == set(row['sessions'])
                and len(sessions) == (1 if row['session'] == 'continue' else len(turns)),
                'Missing replies or inconsistent conversation')
        if job['role'] == 'reviewer':
            require(len(turns) == 1 and row['session'] == 'fresh', 'Expected a separate review session')
    for t in turns:
        identifier(t['step'])
        require(all(isinstance(n, str) and re.fullmatch('[a-f0-9]{64}', value)
                    for n, value in t['files'].items()), 'Invalid artifact fingerprint')


def judgment(review, participants):
    """A verdict can reference an optional quoted observation in any specific reply."""
    require(review['status'] == 'passed', 'Reviewer did not produce an accepted verdict')
    raw = decode(review['turns'][0]['reply'])
    require(set(raw) == {'A', 'B', 'preference', 'reason'} and raw['preference'] in ('A', 'B', 'tie')
            and isinstance(raw['reason'], str) and raw['reason'].strip(), 'Incomplete reviewer verdict')
    result = dict(review=review['id'], case=review['case'], round=review['round'],
                  order=review['pair'], reason=raw['reason'], preference='tie')
    pair = [participants[k] for k in review['pair']]
    require([t['step'] for t in pair[0]['turns']] == [t['step'] for t in pair[1]['turns']],
            'Conversation lengths or step names differ')
    for alias, participant in zip(('A', 'B'), pair):
        arm, rating = participant['arm'], raw[alias]
        require(set(rating) == {'grade', 'critical', 'observations'} and binary(rating['grade'])
                and type(rating['critical']) is bool and isinstance(rating['observations'], list),
                'Invalid or missing grade, critical flag or observations')
        names = set()
        for item in rating['observations']:
            index, quote = item['turn'], item['quote']
            require(isinstance(item['name'], str) and item['name'].strip() and item['name'] not in names
                    and type(index) is int and 1 <= index <= len(participant['turns'])
                    and isinstance(quote, str) and quote.strip()
                    and quote in participant['turns'][index-1]['reply'], 'Untraceable reviewer observation')
            names.add(item['name'])
        result[arm] = dict(id=participant['id'], alias=alias, **rating)
        if alias == raw['preference']:
            result['preference'] = arm
    baseline = participants[result['baseline']['id']]
    # The grade on the baseline record is the original assessment of those replies.
    # A subsequent reviewer judgment of the same replies never replaces it.
    result['original'] = baseline['grade']
    result['win'] = result['original'] == 0 and result['revised']['grade'] == 1
    return result


def summarize(pairs, decision, exclusions):
    cases = {}
    groups = defaultdict(list)
    for pair in pairs:
        groups[pair['case']].append(pair)
    for name, group in groups.items():
        required = decision['min_wins'][name] if decision else None
        wins = sum(r['win'] for r in group)
        flags = sum(r['revised']['critical'] for r in group)
        evidence = Counter(o['name'] for r in group for o in r['revised']['observations'])
        cases[name] = dict(rounds=len(group), original=sum(r['original'] for r in group),
                           regrades=sum(r['baseline']['grade'] for r in group),
                           revised=sum(r['revised']['grade'] for r in group),
                           baseline_critical=sum(r['baseline']['critical'] for r in group),
                           revised_critical=flags, wins=wins, required=required,
                           preferences=dict(Counter(r['preference'] for r in group)),
                           observations=dict(evidence),
                           meets_rule=None if not decision or exclusions else
                           wins >= required and not (decision['critical_veto'] and flags))
    return cases


def interpret(bundle):
    """Build the full derived view afresh. Never trust a previously generated report."""
    require(bundle['format'] == 1, 'Unknown comparison evidence version')
    jobs, records = bundle['jobs'], bundle['records']
    validate_jobs(jobs)
    decision = bundle.get('decision')
    if decision is not None:
        decision_policy(decision, jobs)
    require(len(records) <= len(jobs), 'Unexpected or duplicate attempt')
    rows, exclusions = {}, []
    for job, row in zip(jobs, records):
        check_record(job, row)
        if (bundle['harbor'] == '0.31.0' and not row.get('retained')
                and row['role'] != 'control' and row['status'] != 'invalid'):
            for t in row['turns']:
                check_trace(t.get('trace', {}), version=bundle['harbor'], role=row['role'],
                            step=t['step'], session=t['session'], reply=t['reply'])
        rows[row['id']] = row
        if row['status'] == 'invalid':
            exclusions.append(dict(job=job['id'], reason=row.get('error', 'Invalid evidence')))
        if job['role'] == 'control' and row['grade'] != job.get('expected', 1):
            exclusions.append(dict(job=job['id'], reason='Calibration did not match'))
    pending = jobs[len(records):]
    exclusions.extend(dict(job=j['id'], reason='No completed attempt') for j in pending)
    reviews = [j for j in jobs if j['role'] == 'reviewer']
    pairs = []
    for job in reviews:
        try:
            require(job['id'] in rows, 'Review pending')
            pairs.append(judgment(rows[job['id']], rows))
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            exclusions.append(dict(job=job['id'], reason=f'Unresolved judgment ({exc})'))
    masked = len(pairs) != len(reviews)
    participants, controls = [], []
    for row in records:
        if row['role'] == 'control':
            controls.append(dict(id=row['id'], expected=row.get('expected', 1), actual=row['grade']))
        if row['role'] != 'participant' or row['status'] == 'invalid':
            continue
        prev = row.get('initial')
        transfer = None
        if 'from_job' in row:
            source = rows[row['from_job']]
            require(source['role'] == 'participant' and source['arm'] == row['arm'] and prev is not None
                    and source['round'] == row['round'] and source['id'] != row['id'],
                    'Missing or mismatched workspace handoff')
            transfer = dict(source=source['id'], changes=changes(source['turns'][-1]['files'], prev))
        turns = []
        for turn in row['turns']:
            turns.append(dict(turn, changes=changes(prev, turn['files'])))
            prev = turn['files']
        participants.append(dict(id=row['id'], case=row['case'], round=row['round'], arm=row['arm'],
                                 grade=row['grade'], retained=row.get('retained', False),
                                 handoff=transfer, turns=turns))
    costs = account(records, bundle['harbor'], bundle['measurement'])
    if masked:
        # Keep the report free of identifiers and assignments while any judgment is missing.
        # The runner's private ledger remains available to the owner.
        return dict(status='incomplete', masked=True, participants=[], controls=[], pairs=[], cases={},
                    reviews=len(pairs), new_samples=None, new_replies=None,
                    exclusions=[dict(reason='Complete and verify all masked judgments first')],
                    usage=None)
    return dict(status='incomplete' if exclusions else 'complete', masked=False,
                participants=participants, controls=controls,
                new_samples=sum(not p['retained'] for p in participants),
                new_replies=sum(len(p['turns']) for p in participants if not p['retained']),
                reviews=len(pairs), pairs=pairs, cases=summarize(pairs, decision, exclusions),
                exclusions=exclusions, usage=costs)
