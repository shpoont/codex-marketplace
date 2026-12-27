"""Read-only report command. Never resolve a runtime, access Docker or launch a model."""
import json
from pathlib import Path
import tempfile

from bundle import capture, pack, unpack, validate_documents
from interpret import interpret
from records import digest, encode, read, require, write
from render import page


def destination(target, source):
    require(not target.exists() and not target.is_symlink(), 'Preserve the existing report directory')
    require(not target.resolve().is_relative_to(source.resolve())
            and not any((p / '.codex-plugin/plugin.json').exists() for p in target.resolve().parents),
            'Keep reports outside the run, archive and installed plugin')


def brief(bundle, result, target):
    """Bound the handoff. Keep the full rule, exceptions and evidence in the report."""
    limit = 8
    fields = ('role', 'model', 'effort', 'auth', 'session')
    settings = sorted({tuple(r[k] for k in fields) for r in bundle['records']
                       if r['role'] != 'control' and r['status'] != 'invalid' and not r.get('retained')})
    cases = sorted(result['cases'].items())
    metrics = ('rounds', 'wins', 'required', 'revised_critical', 'meets_rule')
    links = {k: str(target / 'index.html') + '#' + k for k in ('summary', 'source', 'usage')}
    links['results'] = str(target / 'results.json')
    return dict(protocol_sha256=bundle['protocol_sha256'], plan_sha256=bundle.get('plan_sha256'),
                harbor=bundle['harbor'], guest=bundle.get('runtime', {}).get('guest'),
                settings=[dict(zip(fields, row)) for row in settings[:limit]],
                settings_omitted=max(0, len(settings) - limit),
                recorded=len(bundle['records']), planned=len(bundle['jobs']),
                new_rejections=sum(p['grade'] == 0 and not p['retained'] for p in result['participants']),
                cases={name: {k: row[k] for k in metrics} for name, row in cases[:limit]},
                cases_omitted=max(0, len(cases) - limit), links=links,
                estimated_credits=result['usage']['total']['credits'], retries=result['usage']['retry_count'])


def build(bundle, target):
    """Derive both views from the same observations. Never include a key before review."""
    validate_documents(bundle)
    result = interpret(bundle)
    if result['masked']:
        # Safe progress only. Do not expose a plan key, job names, per-side counts or partial scores.
        planned = sum(j['role'] == 'reviewer' for j in bundle['jobs'])
        handoff = dict(progress=dict(planned=len(bundle['jobs']), recorded=len(bundle['records']),
                                     pending_reviews=planned - result['reviews']))
    else:
        handoff = dict(brief=brief(bundle, result, target))
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not target.exists() and not target.is_symlink(), 'Report already exists')
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp)
        if not result['masked']:
            path = work / 'evidence.zip'
            fingerprint = pack(bundle, path)
            require(encode(unpack(path, fingerprint)) == encode(bundle), 'Compact replay inputs differ')
        write(work / 'results.json', result, new=True)
        (work / 'index.html').write_bytes(page(bundle, result).encode('utf-8'))
        files = {f.name: digest(f) for f in work.iterdir()}
        write(work / 'manifest.json', files, new=True)
        work.rename(target)
    return dict(status=result['status'], masked=result['masked'], reviews=result['reviews'],
                samples=result['new_samples'], exclusions=len(result['exclusions']),
                report=str(target / 'index.html'), archive_sha256=files.get('evidence.zip'), **handoff)


def generate(source, target, measurement=None, expected=None):
    destination(target, source)
    if source.is_dir():
        require(expected is None, 'Supply a digest only when replaying an archive')
        require(not source.is_symlink(), 'Use the original output directory')
        bundle = capture(source, read(measurement) if measurement else {})
    else:
        require(not measurement, 'Replay uses only the measurement records retained in the archive')
        bundle = unpack(source, expected)
    output = build(bundle, target)
    print(json.dumps(output))
    return 0 if output['status'] == 'complete' else 2
