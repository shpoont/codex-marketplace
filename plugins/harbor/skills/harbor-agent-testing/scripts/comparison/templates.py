"""Generate ordinary final-answer JSON cases from explicit project criteria."""
import json
from pathlib import Path
import shutil
import tempfile
from uuid import uuid4

from checkpoint import fingerprint
from delivery import selection
from plan import BOOTSTRAP, PAIR, resolve, validate_jobs
from records import child, encode, identifier, read, require, write


def register_cases(actions):
    p = actions.add_parser('cases', allow_abbrev=False,
                           help='Generate private native tasks and calibration controls without dispatch',
                           description='''Use a new private output and a checked profile. Example input:
{"brief":"Return a JSON object with a count.", "cases":[
 {"id":"count","criterion":"Count the final list after a correction.",
  "turns":["Count A and B.","Remove B."],"expected":{"count":1},"wrong":{"count":2}}]}
Each case grades the final JSON artifact. Add a shorter case for an earlier checkpoint.
Optional top-level skill: {"path":"skills/counter","version":"1.0"} relative to the input.
Optional top-level "rule":"all-pass" only for a project requiring every final artifact to pass.
Only approved live settings produce a participant selection.''')
    p.add_argument('source', type=Path)
    p.add_argument('--profile', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--model', help='Approved participant model, e.g. openai/gpt-6.1-sol')
    p.add_argument('--effort', help='Approved reasoning effort, e.g. high')


# Only the separate verifier receives the reference answer. Earlier turns
# are recorded for review, with the project criterion applied at the final turn.
CHECK = '''import json
from pathlib import Path
import sys

def unique(items):
    if len(dict(items)) != len(items):
        raise ValueError("Duplicate JSON key")
    return dict(items)

def canonical(value):
    return json.dumps(value, allow_nan=False, sort_keys=True)

answer = Path("/app/project/answer.json")
ok = False
try:
    if answer.is_file() and not answer.is_symlink():
        actual = json.loads(answer.read_bytes(), object_pairs_hook=unique)
        ok = canonical(actual) == canonical(json.loads(EXPECTED))
except (OSError, ValueError, RecursionError):
    pass
checks = {"no_agent_credentials_in_verifier": not any(
    p.exists() for p in (Path("/tmp/codex-secrets"), Path("/installed-agent/codex-home/auth.json")))}
if sys.argv[1] == "final":
    checks["answer"] = ok
logs = Path("/logs/verifier")
logs.mkdir(parents=True, exist_ok=True)
(logs / "checks.json").write_text(json.dumps(checks))
(logs / "reward.json").write_text(json.dumps({"reward": float(all(checks.values()))}))
'''

INSTRUCTION = ('\n\nUse the instructions in /app/project/README.md. Write your JSON object to '
               '/app/project/answer.json and return it as your reply. Do not take external actions.\n')


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    path.chmod(0o755 if path.suffix == '.sh' else 0o644)


def task(dest, recipes, brief, case, response=None):
    """Reuse the checked I02/I04 Dockerfiles and task layouts."""
    turns = case['turns']
    multi = len(turns) > 1
    base = recipes / 'docker-codex-i02-staging'
    layout = recipes / 'docker-codex-i04-conversation' if multi else base
    config = (layout / 'task.toml').read_text(encoding='utf-8')
    config = config.replace('local/' + layout.name, 'local/json-' + case['id'])
    if multi:
        header, _, step = config.split('[[steps]]')
        config = header + ''.join('[[steps]]' + step.replace('name = "record"', f'name = "turn{i}"')
                                  for i in range(1, len(turns) + 1))
    else:
        config = config.split('[metadata]')[0] + '[agent]' + config.split('[agent]')[1]
    put(dest / 'task.toml', config)
    put(dest / 'environment/project/README.md', brief + '\n')
    put(dest / 'tests/check.py', 'EXPECTED = ' + repr(json.dumps(case['expected'])) + '\n' + CHECK)
    for folder in ('environment', 'tests'):
        shutil.copyfile(base / folder / 'Dockerfile', dest / folder / 'Dockerfile')
    for i, prompt in enumerate(turns, 1):
        where = dest / 'steps' / f'turn{i}' if multi else dest
        phase = 'final' if i == len(turns) else 'intermediate'
        put(where / 'instruction.md', prompt + INSTRUCTION)
        put(where / 'tests/test.sh', f'#!/bin/sh\nset -eu\npython /tests/check.py {phase}\n')
        if response is not None:
            # Feed JSON as data, never interpolate it into a shell command.
            value = json.dumps(response if phase == 'final' else {}, allow_nan=False)
            put(where / 'solution/solve.sh', solution(value))


def solution(value):
    return ("#!/bin/sh\nset -eu\ncat > /app/project/answer.json <<'HARBOR_JSON'\n"
            + value + "\nHARBOR_JSON\n")


def validate(doc):
    require(isinstance(doc, dict) and set(doc) - {'skill', 'rule'} == {'brief', 'cases'},
            'Supply a public brief and cases. Keep custom dependencies and pinned tasks on their existing path.')
    require(isinstance(doc['brief'], str) and doc['brief'].strip()
            and isinstance(doc['cases'], list) and doc['cases'], 'Supply the public brief and cases')
    require('rule' not in doc or doc['rule'] == 'all-pass', 'Keep custom rules with the project grader')
    ids = set()
    for c in doc['cases']:
        require(isinstance(c, dict) and set(c) == {'id', 'criterion', 'turns', 'expected', 'wrong'},
                'Each case needs id, criterion, turns, expected and wrong. Do not guess missing criteria.')
        key = identifier(c['id'])
        require(key not in ids, 'Use distinct case IDs')
        ids.add(key)
        require(isinstance(c['turns'], list) and c['turns'] and
                all(isinstance(t, str) and t.strip() and PAIR not in t
                    for t in [c['criterion'], *c['turns']]), 'Provide a criterion and non-empty user turns')
        require(isinstance(c['expected'], dict) and isinstance(c['wrong'], dict)
                and encode(c['expected']) != encode(c['wrong']), 'Supply distinct good and wrong JSON objects')


def generate(args):
    doc = read(args.source)
    validate(doc)
    require(bool(args.model) == bool(args.effort), 'Supply both approved model and effort, or neither')
    target = args.output.absolute()
    require(not target.exists() and not target.is_symlink()
            and not target.resolve().is_relative_to(args.profile.resolve()),
            'Choose a new private directory outside the profile. Keep earlier cases intact.')
    runtime = resolve(args.profile.resolve(), args.profile.resolve() / '.harbor-runtime')
    require(runtime.bootstrap == BOOTSTRAP and runtime.harbor == '0.31.0',
            'Use a current checked 0.31.0 template profile. Preserve older project commands.')
    recipes = runtime.runner.parents[1] / 'examples'
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        root = Path(tmp)
        subject = {}
        if 'skill' in doc:
            source = args.source.resolve().parent
            pin = selection(source, doc)
            path = child(source, doc['skill']['path'])
            require(not root.resolve().is_relative_to(path.resolve()), 'Keep generated files outside the skill')
            relative = 'subjects/' + pin['name']
            shutil.copytree(path, root / relative, symlinks=True)
            subject = dict(skill=dict(path=relative, version=pin['version']))
            require(selection(root, subject) == pin, 'Subject changed during generation')
        controls, live = [], []
        write(root / 'criteria.json', {c['id']: c['criterion'] for c in doc['cases']}, new=True)
        for c in doc['cases']:
            key = c['id']
            for kind, grade in [('expected', 1), ('wrong', 0)]:
                name = kind + '-' + key
                task(root / name, recipes, doc['brief'], c, c[kind])
                controls.append(dict(id=name, case=key, round=1, task=name, role='control',
                                     session='fresh', expected=grade))
            if args.model:
                name = 'case-' + key
                task(root / name, recipes, doc['brief'], c)
                live.append(dict(id=name, case=key, round=1, task=name, role='participant',
                                 arm='candidate', session='auto', model=args.model, effort=args.effort,
                                 auth='chatgpt', **subject))
        # Keep identical fresh generations distinct without changing any task or rubric.
        generation = uuid4().hex
        for name, jobs in [('controls', controls), ('participants', live)]:
            if jobs:
                validate_jobs(jobs)
                spec = dict(schema=1, harbor=runtime.harbor, protocol='criteria.json', jobs=jobs,
                            calibration_id=generation)
                if name == 'participants':
                    spec['calibration'] = {c['id']: {k: fingerprint(c[k]) for k in ('expected', 'wrong')}
                                           for c in doc['cases']}
                    if 'rule' in doc:
                        spec['decision'] = dict(rule=doc['rule'])
                write(root / (name + '.json'), spec, new=True)
        root.rename(target)
    print(json.dumps(dict(controls=len(controls), participants=len(live),
                          next='Run suite on controls.json. For authorized participants, pass '
                               '--calibration CONTROL_STATE/run with --live.')))
    return 0
