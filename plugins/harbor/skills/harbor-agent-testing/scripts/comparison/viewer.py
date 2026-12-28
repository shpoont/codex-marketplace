"""One reviewed turn in the installed Harbor UI. Never start the Harbor server."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import signal
import tempfile
import time
from urllib.parse import parse_qs, urlsplit

from bundle import sha
from excerpt import select
from records import decode, encode, require


def add_view(actions):
    p = actions.add_parser('view', allow_abbrev=False, description=(
        'Preview a sealed participant turn offline. Review every field for private content. '
        'Repeat with --approve and the displayed digest to serve that excerpt on loopback. '
        'No other trials, prompts, tool arguments, analysis, uploads or evaluation.'))
    p.add_argument('run', type=Path, help='Original finalized run directory')
    p.add_argument('--profile', type=Path, required=True)
    p.add_argument('--cache', type=Path)
    p.add_argument('--job', required=True, help='Participant identifier from the comparison')
    p.add_argument('--step', required=True, help='Exact step name, or task for a single step')
    p.add_argument('--record', help='Participant record SHA-256 from the saved report')
    p.add_argument('--check', action='append', default=[], help='Include one public boolean check by name')
    p.add_argument('--artifact', action='append', default=[], help='Include one exact artifacts/... path')
    p.add_argument('--format', choices=['1', '2'], default='1', help='Source ATIF version (default 1)')
    p.add_argument('--no-tools', action='store_true', help='Exclude tool results')
    p.add_argument('--approve', metavar='SHA256', help='Open only this reviewed excerpt')
    p.add_argument('--port', type=int, default=0, help='Local port (default automatic)')
    p.add_argument('--duration', type=int, default=600, help='Seconds before automatic shutdown')


def projection(item, root):
    """Make a minimal display copy. Never copy a config, log, prompt or hidden verifier."""
    trial = root / item['job'] / item['trial']
    section = trial / 'steps' / item['step']
    steps = []
    for i, tool in enumerate(item['tools'], 1):
        key = f'tool-{i}'
        steps.append(dict(step_id=i, source='agent', message=f"Tool result · source step {tool['source_step']}",
                          tool_calls=[dict(tool_call_id=key, function_name=tool['name'], arguments={})],
                          observation=dict(results=[dict(source_call_id=key, content=tool['result'])])))
    steps.append(dict(step_id=len(steps)+1, source='agent', message=item['reply']))
    agent = dict(name='codex', version=item['guest'])
    trace = dict(schema_version='ATIF-v1.7', session_id='reviewed-excerpt', agent=agent, steps=steps)
    title = f"Excerpt · {item['case']} · round {item['round']} · participant · turn {item['turn']}"
    finding = [title, f"Step {item['step']} · verifier grade {item['step_grade']}",
               f"Trial grade {item['trial_grade']} · {item['session']} session"]
    if item['review_grade'] is not None:
        finding.append(f"Independent conversation grade {item['review_grade']} (whole conversation)")
    finding += [f"{k} = {v}" for k, v in item['checks'].items()]
    finding += [f"Excerpt from ATIF v{item['format']} · original reply step {item['source_step']}",
                'Selected results only. Review arguments, history, usage and full evidence offline.']
    grade = dict(rewards=dict(reward=item['step_grade']))
    config = dict(task=dict(path=item['case']), trial_name=item['trial'], agent=dict(name='codex'))
    result = dict(task_name=title, task_id=config['task'], task_checksum='excerpt', trial_uri='local',
                  trial_name=item['trial'], config=config, agent_info=agent,
                  verifier_result=dict(rewards=dict(reward=item['trial_grade'])),
                  step_results=[dict(step_name=item['step'], verifier_result=grade)])
    trial.mkdir(parents=True)
    (trial / 'result.json').write_bytes(encode(result))
    files = {'agent/trajectory.json': encode(trace),
             'verifier/assessment.txt': '\n'.join(finding).encode(),
             **{k: v.encode() for k, v in item['files'].items()}}
    if item['format'] == '2':
        # The installed viewer converts v2 on read. Give it a v2 display copy so
        # its version badge reflects the selected source. Never save this as evidence.
        import atif
        display = atif.v1.Trajectory.model_validate_json(files.pop('agent/trajectory.json'))
        files['agent/trajectory.atif.jsonl'] = atif.dumps(atif.upgrade_v1(display))
    for name, data in files.items():
        path = section / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return files


def responses(item):
    """Render a finite set of GETs in-process. Destroy the staging tree before listening."""
    from fastapi.testclient import TestClient
    from harbor.viewer import server
    static = Path(server.__file__).parent / 'static'
    route = f"/jobs/{item['job']}/trials/{item['trial']}"
    api = '/api' + route
    query = '?step=' + item['step']
    assets = {}
    for p in static.rglob('*'):
        if p.is_file() and p.suffix in ('.js', '.css', '.ico', '.svg', '.woff2', '.woff', '.ttf'):
            assets['/' + p.relative_to(static).as_posix()] = (mimetypes.guess_type(p.name)[0], p.read_bytes())
    require(assets and (static / 'index.html').is_file(), 'Installed viewer assets unavailable')
    index = (static / 'index.html').read_bytes()
    assets[route] = ('text/html', index)
    safe = {
        '/api/config': dict(folder='Reviewed excerpt', source='folder', mode='jobs', server_url=None,
                            environments=[], capabilities=dict(controls=False, analysis=False, upload=False,
                                                              workspace=False, pages=True, launch=False)),
        '/api/auth/status': dict(authenticated=False, username=None),
        '/api/jobs': dict(items=[], total=0, total_pages=1, page=1, page_size=100),
        api + '/navigation': dict(previous=None, next=None, index=0, total=1, finished=True),
        api + '/recording': dict(available=False),
        api + '/files/config.json': dict(withheld='Use the project copy for the original configuration.'),
        api + '/files/lock.json': dict(withheld='Use the project copy for the original lock.'),
    }
    assets.update({k: ('application/json', encode(v)) for k, v in safe.items()})
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        files = projection(item, root)
        client = TestClient(server.create_app(root, static_dir=static))
        try:
            def save(path, *, step=True, frame=False):
                headers = {'sec-fetch-dest': 'iframe', 'sec-fetch-site': 'same-origin'} if frame else {}
                r = client.get(api + path + (query if step else ''), headers=headers)
                require(r.status_code == 200 and r.content != b'null', f'Viewer reader unavailable for {path}')
                assets[api + path] = (r.headers['content-type'].split(';')[0], r.content)
            save('', step=False)
            for path in ('/trajectory', '/files'):
                save(path)
            for name in files:
                save('/files/' + name)
                if name.endswith('.html'):
                    save('/preview/' + name, frame=True)
        finally:
            client.close()
    steps = decode(assets[api + '/trajectory'][1])['steps']
    require(steps[-1]['message'] == item['reply'] and len(steps) == len(item['tools']) + 1 and
            all(step['observation']['results'][0]['content'] == tool['result']
                for step, tool in zip(steps[:-1], item['tools'], strict=True)),
            'Viewer conversion changed the excerpt. Review the original evidence offline.')
    return route, assets


def policy(index):
    hashes = ["'sha256-" + base64.b64encode(hashlib.sha256(code).digest()).decode() + "'"
              for code in re.findall(rb'<script[^>]*>(.*?)</script>', index, re.S)]
    return ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval' " + ' '.join(hashes) +
            "; style-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self'; "
            "img-src 'self' data:; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


def handler(route, assets, step, key):
    api = '/api' + route
    csp = policy(assets[route][1])
    cookie = 'review_' + key[:12] + '=' + key[12:]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # The entry link and selected turn are private.

        def do_GET(self):
            host = f'127.0.0.1:{self.server.server_port}'
            url = urlsplit(self.path)
            path, query = url.path, parse_qs(url.query, keep_blank_values=True)
            site = self.headers.get('Sec-Fetch-Site')
            if (self.headers.get_all('Host') != [host] or url.scheme or url.netloc or
                    self.headers.get('Origin', 'http://' + host) != 'http://' + host
                    or site not in (None, 'none', 'same-origin')):
                self.send_error(403)
                return
            if self.path == '/open/' + key:
                self.send_response(303)
                self.send_header('Location', route + '?step=' + step + '&tab=trajectory')
                self.send_header('Set-Cookie', cookie + '; HttpOnly; SameSite=Strict; Path=' + api)
                self.send_header('Referrer-Policy', 'no-referrer')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                return
            if path not in assets or ('step' in query and query['step'] != [step]):
                self.send_error(404)
                return
            if path.startswith(api) and cookie not in self.headers.get('Cookie', '').split('; '):
                self.send_error(403)
                return
            frame = path.startswith(api + '/preview/')
            if frame and (self.headers.get('Sec-Fetch-Dest') != 'iframe' or site != 'same-origin'):
                self.send_error(403)
                return
            mime, data = assets[path]
            self.send_response(200)
            self.send_header('Content-Type', mime + ('; charset=utf-8' if mime.startswith('text/') else ''))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
            self.send_header('Content-Security-Policy', "default-src 'none'; sandbox; frame-ancestors 'self'"
                             if frame else csp if path == route else "default-src 'none'; sandbox")
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return Handler


def serve(item, args):
    route, assets = responses(item)
    key = secrets.token_urlsafe(32)
    with ThreadingHTTPServer(('127.0.0.1', args.port), handler(route, assets, item['step'], key)) as http:
        end = time.monotonic() + args.duration
        http.timeout = 0.3
        previous = signal.signal(signal.SIGTERM, signal.default_int_handler)
        try:
            print(f'http://127.0.0.1:{http.server_port}/open/{key}', flush=True)
            print('Open in a new tab. Close it to return to the comparison. Ctrl-C stops this preview.', flush=True)
            while time.monotonic() < end:
                http.handle_request()
        except KeyboardInterrupt:
            pass
        finally:
            signal.signal(signal.SIGTERM, previous)


def view(args):
    os.environ['LITELLM_LOCAL_MODEL_COST_MAP'] = 'True'
    require(0 <= args.port <= 65535 and 0 < args.duration <= 3600, 'Invalid port or duration')
    try:
        item = select(args.run.absolute(), args)
        pin = sha(encode(item))
        if not args.approve:
            print(json.dumps(item, ensure_ascii=True, indent=2))
            print('No server started. If this exact excerpt is safe to show, repeat with --approve ' + pin)
            return 0
        require(args.approve == pin, 'Selection changed. Review the current excerpt first.')
        serve(item, args)
        return 0
    except ImportError:
        raise ValueError('Viewer unavailable. Check the project profile or use the offline report.') from None
