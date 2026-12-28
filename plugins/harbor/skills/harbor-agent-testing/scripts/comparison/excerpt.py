"""Select one participant turn from a sealed, unmasked comparison for review."""
from io import BytesIO
from pathlib import Path
import re

from bundle import capture, sha
from interpret import binary, interpret
from records import child, decode, encode, identifier, require


# Defense in depth. No pattern match can replace reviewing the exact excerpt.
PRIVATE = re.compile(
    r'(?i)://|(?:^|[\s(])//|(?:/(?:Users|home|private|root)/|\.codex/)|'
    r'-----BEGIN|(?:sk-|gh[pousr]_|github_pat_)[a-z0-9_-]{10}|eyJ[\w-]+\.[\w.-]+|'
    r'\b(?:bearer|basic)\s+\S+|(?:password|passwd|authorization|cookie|secret|'
    r'api[_-]?key|token(?!_count"\s*:\s*\d+[,}])|credential)[\w-]*[\s"\x27]*[:=]|(?:data|javascript|file):|'
    r'[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]')
TAGS = re.compile(r'</?(?:html|head|title|body|section|h[1-6]|p|b|i|em|strong|pre|code|'
                  r'ul|ol|li|table|thead|tbody|tr|th|td|caption|br|hr)>', re.I)


def reviewed(text, *, html=False):
    require(isinstance(text, str) and len(text.encode()) <= 131072 and not PRIVATE.search(text),
            'Unsupported, large or potentially private content. Omit it or use the offline report.')
    if html:
        require('<' not in TAGS.sub('', text), 'Only passive HTML without attributes can be previewed')
    return text


def evidence(work, record, path):
    key = path.relative_to(work).as_posix()
    raw = child(work, key).read_bytes()
    require(sha(raw) == record['evidence'].get(key), 'Selected evidence changed')
    return raw


def excerpt(raw, version, pointer, reply, tools):
    """Match the receipt before discarding history, prompts, commands and arguments."""
    if version == '1':
        data = decode(raw)
    else:
        import atif
        doc = atif.load_trajectories(BytesIO(raw))
        trajectory, = atif.downgrade_to_v1(doc)
        data = trajectory.model_dump(mode='json', exclude_none=True)
    steps = data['steps']
    last = steps[-1]
    require(last['source'] == 'agent' and last['message'] == reply and last['step_id'] == pointer['step'],
            'The selected ATIF reply differs from the verified turn')
    answers = []
    if tools:
        start = max(i for i, s in enumerate(steps) if s['source'] == 'user')
        for s in steps[start+1:]:
            calls = s.get('tool_calls') or []
            if not calls:
                continue
            results = s['observation']['results']
            require(s['source'] == 'agent' and len(calls) == len(results), 'Incomplete tool evidence')
            for call in calls:
                key = call['tool_call_id']
                result, = [r for r in results if r.get('source_call_id') == key]
                require(key in pointer['tools'], 'Unverified tool result')
                answers.append(dict(source_step=s['step_id'], name=reviewed(call['function_name']),
                                    result=reviewed(result['content'])))
    return dict(format=version, source_step=last['step_id'], reply=reviewed(reply), tools=answers)


def select(run, args):
    require(run.is_dir() and not run.is_symlink(),
            'Viewing requires the original completed run. The compact archive supports offline reports only.')
    saved = capture(run, {})
    report = interpret(saved)
    require(not report['masked'], 'Viewing is disabled until all masked judgments are final')
    require(saved['harbor'] == '0.31.0', 'Use the offline report for earlier profiles')
    name, step = identifier(args.job), identifier(args.step)
    record = next((r for r in saved['records'] if r['id'] == name), None)
    require(record and record['role'] == 'participant' and not record.get('retained')
            and record['status'] in ('passed', 'failed'), 'Select a completed native participant')
    require(args.record is None or sha(encode(record)) == args.record,
            'This report points to a different run. Select its original directory.')
    turn = next((t for t in record['turns'] if t['step'] == step), None)
    require(turn, 'No matching step in this participant trial')
    work = run / name
    folder = child(work, turn['folder'])
    multi = folder.parent.name == 'steps'
    root = folder.parent.parent if multi else folder
    require(root.parent == work / 'native/jobs/comparison' and re.fullmatch(r'[\w-]+', root.name)
            and (folder.name == step if multi else step == 'task'), 'Unexpected native trial path')
    trial = decode(evidence(work, record, root / 'result.json'))
    require(trial['trial_name'] == root.name and not trial['config'].get('user_agent'),
            'Trial identity mismatch or adaptive roles. Review native role records separately.')
    row, = ([r for r in trial['step_results'] if r['step_name'] == step] if multi else [trial])
    score = row['verifier_result']['rewards']['reward']
    require(binary(score) and trial['verifier_result']['rewards']['reward'] == record['grade'],
            'Missing or inconsistent verifier grade')
    fields = decode(evidence(work, record, folder / 'verifier/checks.json'))
    checks = {}
    for key in args.check:
        require(re.fullmatch(r'[A-Za-z0-9_-]+', key) and type(fields.get(key)) is bool,
                'Select a recorded boolean finding by name')
        checks[key] = fields[key]
    trace = turn['trace']
    require(trace.get('guest') == saved['runtime']['guest'] == '0.167.0', 'Unexpected guest identity')
    filename = {'1': 'trajectory.json', '2': 'trajectory.atif.jsonl'}[args.format]
    raw = evidence(work, record, folder / 'agent' / filename)
    require(sha(raw) == trace['files'][filename], 'Changed trace')
    view = excerpt(raw, args.format, trace['views'][args.format], turn['reply'], not args.no_tools)
    files = {}
    for path in args.artifact:
        require(path in turn['files'] and re.fullmatch(r'artifacts/(?:[\w-][\w.-]*/)*[\w-][\w.-]*', path)
                and Path(path).suffix in ('.md', '.csv', '.json', '.txt', '.html'),
                'Choose a saved Markdown, CSV, JSON, text or passive HTML artifact for this step')
        data = evidence(work, record, child(folder, path))
        require(sha(data) == turn['files'][path], 'Changed selected artifact')
        files[path] = reviewed(data.decode(), html=path.endswith('.html'))
    pair = next((p for p in report['pairs'] if p[record['arm']]['id'] == name), None)
    return dict(case=record['case'], round=record['round'], job=name, trial=root.name, step=step,
                role='participant', turn=record['turns'].index(turn)+1, session=record['session'],
                step_grade=int(score), trial_grade=int(record['grade']), checks=checks,
                review_grade=int(pair[record['arm']]['grade']) if pair else None,
                guest=trace['guest'], files=files, **view)
