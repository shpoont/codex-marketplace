"""Private, portable inputs for offline reporting. No executable files are extracted."""
import hashlib
import re
import zipfile

from accounting import response_count
from checkpoint import fingerprint, reconcile
from monitor import owner
from records import child, decode, digest, encode, read, require


def sha(data):
    return hashlib.sha256(data).hexdigest()


def capture(run, measurement):
    """Select only reporting inputs after checking every underlying sealed record."""
    with owner(run, read_only=True):
        plan = read(run / 'plan.json')
        ledger, records = reconcile(run, plan)
        require(ledger['result'], 'Resume the interrupted run to finish collection first')
        protocol = (run / 'protocol').read_bytes().decode('utf-8')
        docs = {}
        for record in records:
            work = run / record['id']
            if record['status'] == 'invalid':
                continue
            if record.get('retained'):
                docs.update(read(work / 'retained.json')['documents'])
                continue
            record['responses'] = response_count(work, record, plan['runtime']['harbor'])
            for turn in record['turns']:
                folder = child(work, turn['folder'])
                for name, value in turn['files'].items():
                    f = child(folder, name)
                    require(digest(f) == value, 'Missing or changed document')
                    if f.suffix.lower() in ('.md', '.txt', '.json', '.csv', '.toml', '.yaml', '.yml'):
                        if f.stat().st_size <= 2_000_000:
                            try:
                                docs[value] = f.read_bytes().decode('utf-8')
                            except UnicodeDecodeError:
                                pass  # The hash still identifies binary artifacts.
        return dict(format=1, harbor=plan['runtime']['harbor'], jobs=plan['spec']['jobs'],
                    records=records, decision=plan['spec'].get('decision'), protocol=protocol,
                    protocol_sha256=plan['protocol_sha256'], runtime=plan['runtime'],
                    plan_sha256=ledger['plan'], task_pins={k: fingerprint(v) for k, v in plan['tasks'].items()},
                    measurement=measurement, documents=docs)


def validate_documents(bundle):
    raw = bundle['protocol'].encode('utf-8')
    require(raw.strip() and sha(raw) == bundle['protocol_sha256'], 'Conflicting protocol')
    selected = set()
    for item in bundle['records']:
        selected.update((item.get('initial') or {}).values())
        for turn in item.get('turns', []):
            selected.update(turn['files'].values())
    for key, text in bundle['documents'].items():
        require(key in selected and sha(text.encode('utf-8')) == key, 'Unrelated or conflicting document')


def members(bundle):
    validate_documents(bundle)
    core = {k: v for k, v in bundle.items() if k not in ('protocol', 'documents')}
    data = {'inputs.json': encode(core), 'protocol': bundle['protocol'].encode()}
    data.update({'documents/' + key: text.encode() for key, text in bundle['documents'].items()})
    return data


def pack(bundle, path):
    data = members(bundle)
    data['manifest.json'] = encode({name: sha(raw) for name, raw in data.items()})
    with zipfile.ZipFile(path, 'x') as out:
        for name in sorted(data):
            entry = zipfile.ZipInfo(name)
            entry.external_attr = 0o600 << 16
            out.writestr(entry, data[name], compress_type=zipfile.ZIP_DEFLATED)
    return digest(path)


def unpack(path, expected=None):
    if expected is not None:
        require(digest(path) == expected, 'Unexpected archive SHA-256')
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and {'manifest.json', 'inputs.json', 'protocol'} <= set(names)
                and all(n in ('manifest.json', 'inputs.json', 'protocol')
                        or re.fullmatch('documents/[0-9a-f]{64}', n) for n in names),
                'Unexpected, missing or duplicate archive member')
        require(sum(it.file_size for it in z.infolist()) <= 256 * 1024**2, 'Report inputs too large')
        manifest = decode(z.read('manifest.json'))
        data = {n: z.read(n) for n in names if n != 'manifest.json'}
        require({n: sha(v) for n, v in data.items()} == manifest, 'Evidence archive mismatch')
    core = decode(data.pop('inputs.json'))
    require('protocol' not in core and 'documents' not in core, 'Conflicting protocol or documents')
    core.update(protocol=data.pop('protocol').decode(),
                documents={n.split('/')[1]: v.decode() for n, v in data.items()})
    validate_documents(core)
    return core


def retained(prior, job, plan):
    """Reuse an original baseline only with exactly the same identity and prepared inputs."""
    require(prior['protocol_sha256'] == plan['protocol_sha256'] and prior['runtime'] == plan['runtime']
            and prior['task_pins'][job['id']] == fingerprint(plan['tasks'][job['id']]),
            'Prior protocol, runtime or prepared task changed')
    matches = [r for r in prior['records'] if r['id'] == job['id']]
    require(len(matches) == 1, 'Expected one original participant record')
    row = matches[0]
    expected = {k: v for k, v in job.items() if k != 'reuse'}
    require([j for j in prior['jobs'] if j['id'] == job['id']] == [expected]
            and all(row.get(k) == v for k, v in expected.items()) and not row.get('retained')
            and row['status'] in ('passed', 'failed') and row['grade'] in (0, 1)
            and row['turns'] and all(t['reply'] for t in row['turns'])
            and [t['step'] for t in row['turns']] == plan['tasks'][job['id']]['steps'],
            'Missing or incompatible original replies')
    files = {v for t in row['turns'] for v in t['files'].values()}
    original = {k: row[k] for k in ('grade', 'status', 'usage', 'turns', 'sessions', 'container', 'initial')}
    return dict(original=original, record_sha256=fingerprint(row),
                documents={h: v for h, v in prior['documents'].items() if h in files})


def baselines(root, plan):
    sources, rows = {}, {}
    for job in plan['spec']['jobs']:
        if 'reuse' not in job:
            continue
        pin = job['reuse']
        path = child(root, pin['archive'])
        key = (path, pin['sha256'])
        if key not in sources:
            sources[key] = unpack(path, pin['sha256'])
        rows[job['id']] = retained(sources[key], job, plan)
    return rows
