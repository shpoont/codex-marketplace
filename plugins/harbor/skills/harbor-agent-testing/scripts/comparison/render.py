"""Self-contained private HTML. All evidence is text, never trusted markup."""
from collections import defaultdict
import difflib
from html import escape
import json

from bundle import sha
from records import encode


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f4f6f7;color:#152e3e;font:16px/1.53 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
header,nav{background:#102e41;color:#f7fdff}main,.wrap{max-width:1280px;margin:auto;padding:0 4vw}
header .wrap{padding-top:2rem;padding-bottom:1.5rem}nav{background:#1a4357}nav .wrap,.links{display:flex;flex-wrap:wrap;gap:.45rem 1.4rem;padding-block:.85rem}
h1,h2,h3,h4,p{margin:0 0 .65rem}h1{font-size:clamp(2rem,4vw,3rem);line-height:1.1;letter-spacing:-.03em}
h2{font-size:1.6rem;letter-spacing:-.02em}h3{font-size:1.14rem}h4{font-size:.9rem}
a{color:#00655f;font-weight:600;text-underline-offset:.18em}nav a{color:#d8fff6}
small,.small{color:#466075;font-size:.88rem}header small{color:#a7dfd8;letter-spacing:.13em;font-weight:700}
main{padding-block:1.6rem}section,.panel{background:white;border:1px solid #d5dfe6;border-radius:12px;padding:1.35rem;margin:0 0 1.4rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,21rem),1fr));gap:1rem}
article{min-width:0;border-top:3px solid #337880;background:#f5f9fa;padding:1rem;border-radius:6px;overflow-wrap:anywhere}
article:nth-child(even){border-color:#5a61a0}details{margin:.65rem 0}summary{cursor:pointer;color:#11596a;font-weight:600}
pre,.text,code{overflow-wrap:anywhere;white-space:pre-wrap;tab-size:3}pre,code{font:13px/1.6 ui-monospace,Menlo,monospace}
pre{background:#ebf1f3;padding:.85rem;max-height:28rem;overflow:auto}code{color:#374d5a}section,div{min-width:0;overflow-wrap:anywhere}
.table{overflow:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;margin:.3rem 0 .9rem}
td,th{text-align:left;padding:.6rem;border-bottom:1px solid #d8e1e6;vertical-align:top}th{font-size:.85rem;color:#364f62;background:#edf3f5}
.warn{color:#7b3500;background:#fff2d6;padding:.6rem 1rem;border-radius:5px}.verdict{border-left:4px solid #16766b;padding:1rem;background:#eef8f3;margin:1rem 0}
:target{outline:3px solid #bf7a00;outline-offset:3px}a:focus-visible,summary:focus-visible{outline:3px solid #c57d00}
ul{padding-left:1.3rem}.pill{display:inline-block;background:#e3edf3;padding:.22rem .6rem;border-radius:.35rem;font-size:.87rem;font-weight:600}
@media(max-width:760px){
section,article,.panel{padding:.85rem}body{font-size:15px}
table,tbody,tr{display:block;width:100%}thead{position:absolute;width:1px;height:1px;clip-path:inset(100%);overflow:hidden}
tr{border:1px solid #d5dfe6;margin-bottom:.75rem;border-radius:.5rem}td{display:block;padding:.42rem .65rem}
td:first-child{background:#edf3f5;font-weight:650}td:last-child{border-bottom:0}
td:before{display:inline-block;width:52%;font-weight:550;color:#405b72;vertical-align:top;overflow-wrap:normal}
td:before{content:attr(data-name)}td a{display:inline-block;padding:.1rem .24rem}
}
@media print{body{background:white}nav,.links{display:none}pre{max-height:none}article{break-inside:avoid}}
"""


def h(value):
    return escape(str(value))


def link(target, label):
    return f'<a href="#{h(target)}">{h(label)}</a>'


def details(label, text):
    return f'<details><summary>{h(label)}</summary><pre>{h(text)}</pre></details>'


def table(head, rows):
    titles = ''.join(f'<th scope="col">{h(k)}</th>' for k in head)
    body = ''.join('<tr>' + ''.join(f'<td data-name="{h(name)}">{value}</td>'
                                     for name, value in zip(head, row, strict=True)) + '</tr>' for row in rows)
    return f'<div class="table"><table><thead><tr>{titles}</tr></thead><tbody>{body}</tbody></table></div>'


def val(number):
    if number is None:
        return 'Unknown'
    return f'{number:,}' if type(number) is int else f'{number:,.6f}'.rstrip('0').rstrip('.')


def costs(data):
    def row(label, item):
        return [h(label)] + [val(item[k]) for k in ('responses', 'uncached', 'cached', 'output', 'credits')]
    head = ('Role', 'Responses', 'Uncached input', 'Cached input', 'Output', 'Est. credits')
    rows = [row(k.title(), data['roles'][k]) for k in ('participant', 'reviewer', 'coordinator')]
    rows.append(row('Total', data['total']))
    text = '<section id="usage"><h2>Usage by role</h2>'
    if data['window']:
        w = data['window']
        text += '<p>' + h(w['start']) + ' to ' + h(w['end']) + '</p>'
    else:
        text += '<p class="warn">Measurement window unavailable.</p>'
    text += table(head, rows)
    text += '<p>Coordinator source · ' + h(data['coordinator_source']) + '</p>'
    text += '<p>' + h(data['scope'] or 'Coverage outside these records is unknown.') + '</p>'
    text += (f'<p>Recorded retries · {data["retry_count"]}. '
             'Only recorded attempts are included. Credits are estimates at the supplied rates. '
             'Actual subscription charges are unknown.</p>')
    if data['total']['credits'] is None:
        text += '<p class="warn">Partial estimates only · ' + val(data['measured_credits']) + ' credits with known rates.</p>'
    if data['coordinator_phases']:
        text += '<h3>Coordinator activity</h3>' + table(('Activity', *head[1:]), [
            row(k.title(), v) for k, v in data['coordinator_phases'].items()])
    text += '<p class="small">First-use adaptation, repeat setup, reporting and cleanup are separate when recorded. Unlisted phases are unknown.</p>'
    text += details('Rates per million · uncached input, cached input, output',
                    json.dumps(data['rates'], indent=2, ensure_ascii=False, sort_keys=True))
    text += '<details><summary>Usage by attempt and model</summary>' + table(('Attempt', *head[1:]), [
        row(f"{r['key']} · {r['phase']} · {r['model']}", r) for r in data['entries']]) + '</details>'
    return text + '</section>'


def change_list(updates, old, files, docs):
    if not updates:
        return '<p class="small">No recorded file changes.</p>'
    output = ''
    for name, kind in updates.items():
        before, after = (old or {}).get(name), files.get(name)
        text = f'{kind.title()} · {name}'
        previous, current = docs.get(before), docs.get(after)
        output += '<details><summary>' + h(text) + '</summary>'
        if previous is not None and current is not None:
            diff = difflib.unified_diff(previous.splitlines(), current.splitlines(),
                                        fromfile='Earlier', tofile='Current', lineterm='')
            output += '<pre>' + h('\n'.join(diff)) + '</pre>'
        if current is not None:
            output += details('Exact file', current)
        if previous is not None and current is None:
            output += details('Previous file', previous)
        if current is None and after:
            output += '<p>Only the file digest was retained in this report.</p>'
        output += f'<code>{h(before or "—")} → {h(after or "—")}</code></details>'
    return output


def reply_id(job, index):
    return f'reply-{job}-{index}'


def panel(person, index, sources, docs):
    name = person['id']
    turns = person['turns']
    if index >= len(turns):
        return '<article>No corresponding turn recorded.</article>'
    turn = turns[index]
    target = reply_id(name, index+1)
    prior = turns[index-1]['files'] if index else sources[name].get('initial')
    label = person['arm'] + (' · retained' if person['retained'] else ' · new')
    source = turn.get('stream') or sources[name].get('evidence', {}).get(
        turn.get('folder', '') + '/agent/codex.txt')
    text = (f'<article id="{h(target)}"><h3>{h(label)}</h3>'
            + f'<small>{h(name)} · {h(turn["step"])} · {link(target, "Exact reply")}</small>'
            + details('Request', turn['question']))
    if turn.get('progress'):
        text += details(f'Progress messages ({len(turn["progress"])})', '\n\n'.join(turn['progress']))
    text += '<div class="text">' + h(turn['reply']) + '</div>'
    text += '<h4>File evidence</h4>' + change_list(turn['changes'], prior, turn['files'], docs)
    if source:
        text += details('Native stream SHA-256', source)
    if not person['retained'] and turn.get('trace', {}).get('harbor') == '0.31.0':
        cmd = f'python -IB comparison view RUN --profile PROFILE --job {name} --step {turn["step"]}'
        cmd += ' --record ' + sha(encode(sources[name]))
        text += ('<details><summary>Inspect this turn in Harbor</summary><p>Use the original run and a '
                 'checked 0.31.0 profile. Replace RUN and PROFILE in this project command.</p>'
                 f'<pre>{h(cmd)}</pre><p>Review the excerpt before opening the local link in another tab. '
                 'Look under Trajectory for the reply and tool results, Verifier for the grade and '
                 'Artifacts for selected files. Close that tab to return here. '
                 'The compact archive alone cannot open a trial.</p></details>')
    return text + '</article>'


def verdict(pair, sources):
    review = pair['review']
    text = f'<div class="verdict" id="judgment-{h(review)}"><h3>Masked review · {h(review)}</h3>'
    text += f'<p>Preference · {h(pair["preference"])}. Paired win · {"Yes" if pair["win"] else "No"}.</p>'
    for arm in ('baseline', 'revised'):
        side = pair[arm]
        name = side['id']
        page = reply_id(name, len(sources[name]['turns']))
        label = 'Baseline regrade' if arm == 'baseline' else 'Revised grade'
        text += '<p>' + link(page, f'{side["alias"]} · {label}') + f' · {int(side["grade"])}'
        if side['critical']:
            text += ' <strong class="warn">Critical error</strong>'
        text += '</p>'
        for item in side['observations']:
            text += '<p>' + link(reply_id(name, item['turn']), item['name']) + ' · “' + h(item['quote']) + '”</p>'
    text += f'<p>Original baseline grade · {int(pair["original"])}</p><p>{h(pair["reason"])}</p>'
    return text + details('Exact reviewer reply', sources[review]['turns'][0]['reply']) + '</div>'


def case_key(case, number):
    return f'case-{case}-{number}'


def conversations(report, bundle, sources):
    groups = defaultdict(list)
    docs = bundle['documents']
    for participant in report['participants']:
        groups[(participant['case'], participant['round'])].append(participant)
    pairs = {(r['case'], r['round']): r for r in report['pairs']}
    out = '<div id="conversations"><h2>Conversations</h2><div class="links">'
    for case, number in groups:
        out += link(case_key(case, number), f'{case} · {number}')
    out += '</div>'
    for (case, number), group in groups.items():
        group.sort(key=lambda r: r['arm'])
        title = case_key(case, number)
        out += f'<section id="{h(title)}"><h2>{h(case)} · Round {number}</h2>'
        pair = pairs.get((case, number))
        if pair:
            out += verdict(pair, sources)
        for p in group:
            job = sources[p['id']]
            out += '<span class="pill">' + h(f"{p['arm']} · recorded grade {int(p['grade'])} · {job['session']}") + '</span> '
            if p['handoff']:
                from_id = p['handoff']['source']
                out += '<p>Fresh workspace from ' + link(reply_id(from_id, len(sources[from_id]['turns'])), from_id) + '</p>'
                out += change_list(p['handoff']['changes'], sources[from_id]['turns'][-1]['files'], job['initial'], docs)
        for i in range(max(len(p['turns']) for p in group)):
            out += f'<h3>Turn {i+1}</h3><div class="grid">'
            out += ''.join(panel(p, i, sources, docs) for p in group) + '</div>'
        out += '<div class="links">' + link('summary', 'Back to summary') + '</div></section>'
    return out + '</div>'


def summary(report):
    result = '<section id="summary"><h2>Decision summary</h2>'
    for error in report['exclusions']:
        result += '<p class="warn">' + h(error.get('job', 'Review')) + ' · ' + h(error['reason']) + '</p>'
    if report['masked']:
        return result + '<p>Assignments and results are withheld until all reviews are final.</p></section>'
    result += (f'<p>{report["new_samples"]} new conversations · {report["new_replies"]} new replies · '
               f'{report["reviews"]} paired judgments · {len(report["controls"])} controls</p>')
    if report['cases']:
        rows = []
        for name, case in report['cases'].items():
            rule = {True: 'Met', False: 'Not met', None: 'Unresolved'}[case['meets_rule']]
            pages = [p for p in report['pairs'] if p['case'] == name]
            counted = ' '.join(link('judgment-' + p['review'], str(p['round'])) for p in pages)
            wins = str(case['wins']) + (' / ' + str(case['required']) if case['required'] else '')
            grades = [f'{int(case[k])}/{case["rounds"]}' for k in ('original', 'regrades', 'revised')]
            rows.append([h(name), counted, *grades, wins, str(case['revised_critical']), rule])
        result += table(('Case', 'Review rounds', 'Original', 'Regraded', 'Revised',
                         'Wins / required', 'Critical (revised)', 'Rule'), rows)
        result += ('<p>A win requires a revised pass against an original failure. A regrade uses the same '
                   'baseline replies. Preferences and observations are separate from that rule.</p>')
        for name, case in report['cases'].items():
            prefs = ', '.join(f'{k} {v}' for k, v in sorted(case['preferences'].items()))
            obs = ', '.join(f'{k} {v}' for k, v in sorted(case['observations'].items()))
            result += f'<p><b>{h(name)}</b> · Preferences · {h(prefs)}. Observations · {h(obs or "None recorded")}.</p>'
    else:
        result += '<p>No paired decision was requested. Recorded grades reflect the project checks. Review behavior separately.</p>'
    result += '<p>Decide whether the evidence supports adoption after reviewing critical findings, coverage and unresolved judgments.</p>'
    if report['controls']:
        result += '<details><summary>Control outcomes</summary>' + table(('Control', 'Expected', 'Observed'), [
            [h(c['id']), val(c['expected']), val(c['actual'])] for c in report['controls']]) + '</details>'
    return result + '</section>'


def page(bundle, report):
    title = 'Harbor comparison'
    markup = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
              '<meta name="viewport" content="width=device-width, initial-scale=1">'
              '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
              'style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
              f'<title>{title}</title><style>{STYLE}</style></head><body>'
              '<header><div class="wrap"><small>PRIVATE EVIDENCE · HARBOR</small>'
              f'<h1>Agent comparison</h1><p>{h(report["status"].title())} · Runtime {h(bundle["harbor"])}</p>'
              '</div></header>')
    if report['masked']:
        return markup + '<main>' + summary(report) + '</main></body></html>\n'
    sources = {r['id']: r for r in bundle['records']}
    markup += '<nav><div class="wrap">' + ''.join(link(k, v) for k, v in [
        ('summary', 'Summary'), ('conversations', 'Compare replies'), ('usage', 'Usage'), ('source', 'Protocol and evidence')
    ]) + '</div></nav><main>'
    markup += summary(report) + conversations(report, bundle, sources) + costs(report['usage'])
    markup += '<section id="source"><h2>Protocol and evidence</h2>'
    markup += details('Reviewed protocol', bundle['protocol'])
    if bundle.get('decision'):
        markup += details('Decision policy', json.dumps(bundle['decision'], indent=2, sort_keys=True))
    markup += '<p>Evidence identifiers are SHA-256 digests of the reporting records. The private archive holds the original replies and verifier references.</p>'
    markup += table(('Job', 'Case', 'Round', 'Status', 'Record SHA-256'), [
        [h(r['id']), h(r['case']), h(r['round']), h(r['status']), '<code>' + sha(encode(r)) + '</code>']
        for r in bundle['records']])
    return markup + '</section></main></body></html>\n'
