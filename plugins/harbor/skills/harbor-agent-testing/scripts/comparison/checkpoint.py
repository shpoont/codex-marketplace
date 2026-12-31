"""Atomic attempt state for a single writer. Evidence is never a retry queue."""
import hashlib

from records import digest, encode, read, require, snapshot, write


def fingerprint(obj):
    return hashlib.sha256(encode(obj)).hexdigest()


def initialize(output, plan, protocol):
    require(hashlib.sha256(protocol).hexdigest() == plan['protocol_sha256'], 'Protocol changed during launch')
    write(output / 'plan.json', plan, new=True)
    with (output / 'protocol').open('xb') as stream:
        stream.write(protocol)
    state = dict(schema=1, plan=fingerprint(plan), attempts=[], result=None)
    write(output / 'ledger.json', state, new=True)
    return state


def update(output, ledger, phase, **changes):
    ledger['attempts'][-1].update(phase=phase, **changes)
    write(output / 'ledger.json', ledger)


def before_receipt(work):
    files = snapshot(work)
    return {k: v for k, v in files.items() if k not in ('receipt.json', 'record.json')}


def collectable(work, attempt):
    receipt = read(work / 'receipt.json')
    require(type(receipt['exit']) is int and receipt['files'] == before_receipt(work)
            and receipt['files']['request.json'] == attempt['request']
            and digest(work / 'receipt.json') == attempt['receipt'],
            f'{work.name} has altered or missing collection evidence')
    return receipt


def verified_record(work, attempt):
    record = read(work / 'record.json')
    files = snapshot(work)
    require(files.pop('record.json') == attempt['record'] and record['evidence'] == files
            and record['id'] == work.name and files['request.json'] == attempt['request']
            and files['receipt.json'] == attempt['receipt'],
            f'{work.name} is missing evidence or has changed after grading')
    return record


def reconcile(output, plan):
    """Check all saved work before allowing even one new dispatch or cleanup."""
    ledger = read(output / 'ledger.json')
    require(ledger['schema'] == 1 and ledger['plan'] == fingerprint(plan)
            and encode(read(output / 'plan.json')) == encode(plan), 'Plan changed after launch')
    require(digest(output / 'protocol') == plan['protocol_sha256'], 'Protocol receipt changed')
    jobs, attempts = plan['spec']['jobs'], ledger['attempts']
    require(len(attempts) <= len(jobs) and [a['id'] for a in attempts] ==
            [j['id'] for j in jobs[:len(attempts)]], 'Duplicate, missing or conflicting attempts')
    names = {p.name for p in output.iterdir()}
    allowed = {'protocol', 'plan.json', 'ledger.json', 'events.json', 'results.json'} | {a['id'] for a in attempts}
    require(names <= allowed and all(not p.is_symlink() for p in output.iterdir()),
            'Unexpected or linked attempt in output')
    events = read(output / 'events.json') if attempts or (output / 'events.json').exists() else []
    dispatched = [e['job'] for e in events if e['event'] == 'dispatched']
    require(dispatched == [a['id'] for a, job in zip(attempts, jobs)
                           if 'reuse' not in job and a['phase'] not in ('staging', 'prepared')],
            'Missing or conflicting dispatch history. Resolve uncertainty before continuing')
    records = []
    for i, attempt in enumerate(attempts):
        name = attempt['id']
        phase = attempt['phase']
        work = output / name
        require(phase in ('staging', 'prepared', 'dispatched', 'received', 'graded', 'closed')
                and (phase == 'closed' or i == len(attempts) - 1), 'Invalid attempt order')
        if 'reuse' in jobs[i] and phase == 'staging':
            require(not work.exists() or {p.name for p in work.iterdir()} <=
                    {'request.json', 'retained.json', 'receipt.json', 'record.json'}, 'Unexpected baseline files')
            continue
        if phase == 'staging':
            require(set(attempt) == {'id', 'phase'} and (not work.exists() or
                    {p.name for p in work.iterdir()} <= {'task', 'request.json'}),
                    'Unexpected dispatch before staging completed')
            continue
        request = read(work / 'request.json')
        require(digest(work / 'request.json') == attempt['request']
                and encode(request['job']) == encode(jobs[i]), f'Conflicting request for {name}')
        if phase in ('closed', 'graded'):
            record = verified_record(work, attempt)
            require(record['status'] != 'invalid' or i == len(attempts) - 1, 'Work after invalid evidence')
            if phase == 'closed':
                records.append(record)
        else:
            require(snapshot(work / 'task') == request['inputs'], f'{name} staged inputs changed')
            if phase == 'prepared':
                require(set(attempt) == {'id', 'phase', 'request'}
                        and {p.name for p in work.iterdir()} == ({'task', 'request.json'} | ({'skill'} if 'skill' in jobs[i] and (work / 'skill').exists() else set())),
                        f'{name} has unexpected dispatch evidence')
            if phase == 'received':
                collectable(work, attempt)
    result = output / 'results.json'
    if ledger['result']:
        require(digest(result) == ledger['result'] and len(records) == len(attempts)
                and encode(read(result)) == encode(outcome(plan, records)), 'Conflicting or missing results')
    elif result.exists():
        require(len(records) == len(attempts) and encode(read(result)) == encode(outcome(plan, records))
                and (len(records) == len(jobs) or (records and records[-1]['status'] == 'invalid')),
                'Unexpected result before collection finished')
    return ledger, records


def outcome(plan, records):
    jobs = plan['spec']['jobs']
    pending = [j['id'] for j in jobs[len(records):]]
    invalid = any(r['status'] == 'invalid' for r in records)
    status = 'blocked' if invalid or pending else 'complete'
    return dict(harbor=plan['runtime']['harbor'], status=status, planned=len(jobs),
                records=records, pending=pending)


def finalize(output, plan, ledger, records):
    result = outcome(plan, records)
    path = output / 'results.json'
    if path.exists():
        require(encode(read(path)) == encode(result), 'Conflicting final results')
    else:
        write(path, result, new=True)
    ledger['result'] = digest(path)
    write(output / 'ledger.json', ledger)
    return result
