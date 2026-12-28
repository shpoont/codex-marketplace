"""Role-level estimates. The usage_report function is shared with the pinned recipe.
A source check protects the exact implementation without changing either archive.
"""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
import math

from records import child, decode, encode, require


FIELDS = ("n_input_tokens", "n_cache_tokens", "n_output_tokens", "cost_usd")


def usage_report(records, harbor_version, *, codex, resumed, loaded=False, errored=False):
    """Report known usage separately from completeness, preserving native sums."""
    cumulative = codex and resumed and harbor_version == "0.25.0"
    old_seed = codex and loaded and harbor_version == "0.25.0"
    supported = harbor_version in ("0.25.0", "0.28.0", "0.31.0")
    basis = ("unreviewed_runtime" if not supported else
             "unknown_loaded_history_baseline" if old_seed else
             "latest_cumulative_codex_session" if cumulative else
             "native_step_deltas_after_history" if codex and loaded else
             "sum_of_step_contexts")
    totals, usage, complete = {}, {}, {}
    for key in FIELDS:
        values = [(r.get("agent_result") or {}).get(key) for r in records]
        known = [v for v in values if v is not None]
        numeric = all(type(v) in (float, int) and math.isfinite(v) for v in known)
        totals[key] = sum(known) if known and numeric else None
        valid = (supported and not old_seed and bool(known) and numeric
                 and min(known) >= 0 and (not cumulative or known == sorted(known)))
        usage[key] = (known[-1] if cumulative else totals[key]) if valid else None
        complete[key] = valid and len(known) == len(values)
    # A recorded zero is different from an unavailable counter. Old records
    # without output/cache counters keep their historical input coverage flag.
    covered = complete["n_input_tokens"] and not errored and not any(
        r.get("exception_info") for r in records)
    return {"usage": usage, "native_step_usage_sum": totals, "usage_basis": basis,
            "usage_complete": covered if codex else None, "usage_fields_complete": complete,
            "cost_basis": "Harbor estimate only. Subscription charges are unknown."}


TOKEN_KEYS = ('uncached', 'cached', 'output')


def unique(rows, key):
    """Count duplicate exports once. A conflicting duplicate is never silently selected."""
    seen = {}
    for row in rows:
        ident = row[key]
        require(isinstance(ident, str) and ident.strip(), f'Missing {key}')
        if ident in seen:
            require(encode(seen[ident]) == encode(row), f'Conflicting {key}')
        else:
            seen[ident] = row
            yield row


def tokens(values):
    require(all(v is None or type(v) is int and v >= 0 for v in values.values()), 'Invalid token counter')
    return values


def native(record, version):
    """Resumed 0.25 counters are cumulative. 0.28 reports increments."""
    turns = record.get('turns') or record.get('usage_only', [])
    rows = [dict(agent_result=t['usage']) for t in turns]
    result = usage_report(rows, version, codex=True, resumed=record['session'] == 'continue')
    fields = result['usage_fields_complete']
    observed = record.get('usage', {})
    for key in FIELDS[:3]:
        if fields[key] and observed.get(key) is not None:
            require(observed[key] == result['usage'][key], 'Native counters disagree with the case receipt')
        values = [(t['usage'] or {}).get(key) for t in turns]
        known = [v for v in values if v is not None]
        require(not known or result['usage'][key] is not None, 'Invalid or decreasing usage counter')
        require(all(type(v) is int and v >= 0 for v in known), 'Non-integral token count')
    previous = 0
    for turn in turns:
        entry = turn['usage'] or {}
        total, cache = entry.get('n_input_tokens'), entry.get('n_cache_tokens')
        if total is not None and cache is not None:
            require(total - cache >= previous, 'Cached token increment exceeds input')
            if version == '0.25.0' and record['session'] == 'continue':
                previous = total - cache
    total, cached, output = [result['usage'][k] if fields[k] else None for k in FIELDS[:3]]
    uncached = total - cached if total is not None and cached is not None else None
    return tokens(dict(uncached=uncached, cached=cached, output=output))


def response_count(work, record, version):
    """Count complete native response receipts once, even when later histories repeat them."""
    if record['role'] == 'control' or not record.get('turns'):
        return None
    ids = {}
    seen = set()
    for turn in record['turns']:
        folder = child(work, turn['folder']) / 'agent/sessions'
        histories = list(folder.rglob('*.jsonl'))
        if len(histories) != 1:
            return None
        with histories[0].open('rb') as lines:
            for line in lines:
                if not line.strip():
                    continue
                event = decode(line)
                if event['type'] != 'token_usage_record':
                    continue
                payload = event['payload']
                ident, session = payload.get('response_id'), payload.get('thread_id')
                if not ident or not session:
                    return None
                require(session == turn['session'], 'Counter belongs to a different session')
                counters = payload['usage']
                data = tokens({k: counters.get(k) for k in ('input_tokens', 'cached_input_tokens', 'output_tokens')})
                if None in data.values():
                    return None
                require(ids.setdefault(ident, (session, data)) == (session, data), 'Conflicting response ID')
                seen.add(session)
    if not ids or seen != set(record['sessions']):
        return None
    inputs, cached, output = (sum(data[k] for _, data in ids.values()) for k in
                              ('input_tokens', 'cached_input_tokens', 'output_tokens'))
    values = native(record, version)
    require(all(v is None or v == actual for v, actual in
                zip(values.values(), (inputs-cached, cached, output))), 'Response and trial counters differ')
    return len(ids)


def credits(model, counts, rates):
    if model not in rates or None in counts.values():
        return None
    prices = rates[model]
    require(isinstance(prices, list) and len(prices) == 3 and
            all(type(p) in (int, float) and math.isfinite(p) and p >= 0 for p in prices),
            'Supply three nonnegative per-million credit rates')
    return float(sum(Decimal(str(p)) * counts[k] for k, p in zip(TOKEN_KEYS, prices)) / 1_000_000)


def add(items, key):
    values = [r[key] for r in items]
    if None in values:
        return None
    if key == 'credits':
        return float(sum(Decimal(str(v)) for v in values))
    return sum(values)


def subtotal(rows):
    return {k: add(rows, k) for k in (*TOKEN_KEYS, 'credits', 'responses')}


def instant(value):
    dt = datetime.fromisoformat(value)
    require(dt.tzinfo is not None, 'Use a measurement window with time zones')
    return dt


def account(records, version, observed):
    """An optional measurement export supplies coordinator activity and explicit rates."""
    require(version in ('0.25.0', '0.28.0', '0.31.0'), 'Unknown usage profile')
    allowed = {'window', 'rates', 'coordinator', 'coordinator_total', 'retries', 'scope'}
    require(isinstance(observed, dict) and set(observed) <= allowed, 'Unknown accounting input')
    window, rates = observed.get('window'), observed.get('rates', {})
    require(not window or instant(window['start']) <= instant(window['end']), 'Reversed measurement window')
    require(not ('coordinator' in observed and 'coordinator_total' in observed),
            'Choose raw coordinator records or a retained aggregate')
    rows, phases = [], defaultdict(list)
    jobs = {}
    sessions = set()

    def charge(role, model, phase, counts, responses, key, *, retry=False):
        require(responses is None or type(responses) is int and responses >= 0, 'Invalid request count')
        entry = dict(role=role, model=model, phase=phase, responses=responses, key=key, retry=retry,
                     **counts, credits=credits(model, counts, rates))
        rows.append(entry)
        phases[phase].append(entry)

    def usage(row, retry=False):
        ident = row['id']
        require(ident not in jobs, 'Attempt ID reused across jobs or retries')
        jobs[ident] = row
        current = set(row.get('sessions', []))
        require(not current.intersection(sessions), 'Repeated native session cannot be charged twice')
        sessions.update(current)
        if row.get('retained') or row['role'] == 'control':
            return
        model = row['model'].removeprefix('openai/')
        charge(row['role'], model, 'retry' if retry else 'execution',
               native(row, version), row.get('responses'), ident, retry=retry)

    for row in unique(records, 'id'):
        usage(row)
    for row in unique(observed.get('retries', []), 'id'):
        target = jobs.get(row['retry_of'])
        require(target and not target.get('retained') and not target.get('retry_of')
                and row['role'] == target['role'] and row['role'] in ('participant', 'reviewer')
                and row['model'] == target['model'] and row['session'] == target['session']
                and not row.get('retained'), 'Retry does not identify a matching job')
        usage(row, True)
    source = 'unknown'
    if 'coordinator' in observed:
        source = 'deduplicated responses'
        for row in unique(observed['coordinator'], 'response_id'):
            require(window and instant(window['start']) <= instant(row['at']) <= instant(window['end']),
                    'Coordinator request outside measurement window')
            require(row['phase'] in ('adaptation', 'setup', 'execution', 'waiting', 'review', 'reporting',
                                     'cleanup', 'recovery', 'other'), 'Unknown coordinator activity')
            counts = tokens({k: row.get(k) for k in TOKEN_KEYS})
            charge('coordinator', row['model'], row['phase'], counts, 1, row['response_id'])
    elif 'coordinator_total' in observed:
        source = 'reported aggregate, individual responses unavailable'
        row = observed['coordinator_total']
        charge('coordinator', row['model'], 'unallocated', tokens({k: row.get(k) for k in TOKEN_KEYS}),
               row.get('responses'), 'aggregate')
    roles = {role: subtotal([r for r in rows if r['role'] == role])
             for role in ('participant', 'reviewer', 'coordinator')}
    if source == 'unknown':
        roles['coordinator'] = {k: None for k in roles['coordinator']}
    coordinator_phases = {phase: subtotal([r for r in values if r['role'] == 'coordinator'])
                          for phase, values in phases.items() if any(r['role'] == 'coordinator' for r in values)}
    totals = subtotal(list(roles.values()))
    return dict(roles=roles, coordinator_source=source, window=window, rates=rates,
                scope=observed.get('scope'), coordinator_phases=coordinator_phases,
                retry_count=sum(r['retry'] for r in rows), entries=rows, total=totals,
                measured_credits=add([r for r in rows if r['credits'] is not None], 'credits')
                if any(r['credits'] is not None for r in rows) else None)
