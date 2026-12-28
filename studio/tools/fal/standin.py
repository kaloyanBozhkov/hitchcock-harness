"""A stand-in for fal.ai on 127.0.0.1, for the tests: the queue, the upload pair, the CDN and the platform API, under one
base (HARNESS_FAL_TEST_URL): /queue, /rest, /api and /cdn. It never reaches fal.

    s = StandIn(key='test-key-NOT-REAL-…').start()    s.url is the base; s.stop() when done
    s.scenario: what it does, changed by a test at any time:
      submit:   'ok' | '429-once' (one 429, then ok) | 'drop' (reads the job, answers nothing) | '401'
                | 'exhausted' (403, fal's words for a used-up balance) | 'exhausted-after-1' (the first job goes, then 403)
      status:   'ok' (IN_QUEUE, IN_PROGRESS, COMPLETED) | 'hang' (never completes) | 'failed' (COMPLETED with an error)
                | 'pose' (COMPLETED with Meshy's 503, the pose not analysed) | 'pose-once' (that for the first job only)
      foreign:  True gives a status_url on another host
      estimate: 'ok' | 'not_supported' | 'characters' (each item priced by its text, components in characters)
                | 'fields' (as fal: invalid_input when an input lacks the key the catalogue's fields name as image or
                  model, else the catalogue's price, one generation, or one rig for a rig endpoint)
      unit_price: a number;  unit: its unit ('request');  billed: {request_id: usd}
      redirect: 'status' (a status call answers 302 to /elsewhere) | 'cdn' (a download does) | None
      gone:     True: every result file on the CDN answers 404, as after its life there is over
      on_status: a function called at each status call (a test changes the film in the middle of a run)
      page:     billing events per page (a cursor for the next);  cursor_loop: True gives the same next_cursor forever
      refuse:   a path start whose keyed calls get 403 ('/api/v1/models/pricing', '/api/v1/models/billing-events')
    s.log: one (method, path, auth) per request; auth is 'key' (Authorization: Key <the test key>), 'other' or None.
    s.submits: how many jobs reached the queue;  s.payloads: the JSON body of each, in order;  s.jobs: {request id:
      (its endpoint id, its body)}.
    s.estimates: the JSON body of each pricing/estimate call, in order.
    s.headers: X-Fal-Object-Lifecycle(-Preference) and X-Fal-Store-IO of each upload start and submission, in order: (path, {name:
      value}).  s.deleted: the file URLs that were deleted.
    s.audio: the bytes a .mp3 or .wav file on the CDN serves (FILE_BYTES and its name otherwise). Every result has an
      audio file, duration_ms, custom_voice_id "standin-voice-<n>" and rig_task_id "standin-rig-<n>" (n: the job's
      place in s.payloads), beside the 3D models' keys and a picture's images list; a rigging job's animations, one
      {action_id <the id>, animation_glb} per animation_presets id it sent, sorted by id (as fal gave them). hyper3d/rigging/animations answers
      STOCK, only its category's when the input names one.
Standard library only."""
import json, os, threading, urllib.parse, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FILE_BYTES = b'glTF-standin-'
CATALOGUE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'endpoints.json')
FILE_ROLES = ('image', 'model')                     # the roles fal's estimators need to see (a link) to price a job
LISTS = 'hyper3d/rigging/animations'                # Hyper3D's stock clips, listed (STOCK); made-up ids, never fal's
STOCK = [{'animation_id': f'standin-{c}-{v}', 'category': c, 'display_name': f'{c.title()} {v}', 'content_description':
          f'a stand-in {v}', 'frames': 61, 'duration_seconds': 2.0,
          'loop': {'kind': 'travel' if v == 'walk' else 'in_place', 'alignment': 'none', 'period_frames': 60,
                   'displacement': [0.0, 0.0, 0.5 if v == 'walk' else 0.0]}}
         for c in ('canine', 'human') for v in ('idle', 'walk')]


def _estimate_item(i, it, endpoints):
    """One item of the 'fields' estimate: invalid_input without its file field, else the catalogue's price."""
    ep = endpoints.get(it['endpoint_id']) or {}
    missing = [v for r, v in (ep.get('fields') or {}).items() if r in FILE_ROLES and not isinstance(it['input'].get(v), str)]
    if missing or not ep.get('price'):
        return {'index': i, 'endpoint_id': it['endpoint_id'], 'status': 'unavailable', 'cost_subtotal': None,
                'error': {'type': 'invalid_input', 'message': f'field required: {", ".join(missing)}'}}
    name = 'rig' if ep.get('kind') == 'rig' else 'generation'
    return {'index': i, 'endpoint_id': it['endpoint_id'], 'status': 'complete',
            'cost_subtotal': f'{ep["price"]["usd"]:.9f}', 'error': None,
            'per_request': {'components': [{'metric': f'{name}s', 'quantity': '1',
                                            'billing_unit': {'kind': 'unit', 'name': name}}]}}


class StandIn:
    def __init__(self, key):
        self.key = key
        self.scenario = {'submit': 'ok', 'status': 'ok', 'foreign': False, 'estimate': 'ok', 'unit_price': 0.25,
                         'unit': 'request', 'billed': {}, 'refuse': None, 'redirect': None, 'page': 100,
                         'cursor_loop': False, 'gone': False, 'on_status': None}
        self.payloads, self.rids, self.audio, self.estimates, self.jobs = [], [], FILE_BYTES, [], {}
        self.headers, self.deleted = [], []
        self.billing_calls = []                     # the request ids of each billing-events call
        self.log, self.submits, self.polls, self.uploads = [], 0, {}, {}
        self.server = None

    def start(self):
        stand = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _auth(self):
                a = self.headers.get('Authorization')
                return None if a is None else 'key' if a == f'Key {stand.key}' else 'other'

            def _redirect(self):
                self.send_response(302)
                self.send_header('Location', f'{stand.url}/elsewhere')
                self.send_header('Content-Length', '0')
                self.end_headers()

            def _send(self, code, body=None, raw=None):
                data = raw if raw is not None else json.dumps(body).encode()
                self.send_response(code)
                self.send_header('Content-Type', 'application/octet-stream' if raw is not None else 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _body(self):
                n = int(self.headers.get('Content-Length') or 0)
                return self.rfile.read(n) if n else b''

            def do_GET(self):
                self._route('GET')

            def do_POST(self):
                self._route('POST')

            def do_PUT(self):
                self._route('PUT')

            def _route(self, method):
                url = urllib.parse.urlparse(self.path)
                path, query = url.path, urllib.parse.parse_qs(url.query)
                stand.log.append((method, path, self._auth()))
                body = self._body()
                base = stand.url
                if method == 'POST' and path.startswith(('/queue/', '/rest/storage/upload')):
                    stand.headers.append((path, {k: self.headers[k] for k in ('X-Fal-Object-Lifecycle-Preference', 'X-Fal-Object-Lifecycle', 'X-Fal-Store-IO') if self.headers[k]}))
                keyed = path.startswith(('/queue/', '/api/', '/rest/'))
                if keyed and self._auth() != 'key':
                    return self._send(401, {'detail': 'Authentication required'})
                if stand.scenario['refuse'] and path.startswith(stand.scenario['refuse']):
                    return self._send(403, {'error': {'type': 'authorization_error', 'message': 'not allowed'}})
                if method == 'POST' and path.startswith('/queue/'):
                    sc = stand.scenario['submit']
                    if sc == '401':
                        return self._send(401, {'detail': 'Invalid key'})
                    if sc == 'exhausted' or (sc == 'exhausted-after-1' and stand.submits >= 1):
                        return self._send(403, {'detail': 'User is locked. Reason: Exhausted balance. Top up your balance at fal.ai/dashboard/billing.'})
                    if sc == '429-once':
                        stand.scenario['submit'] = 'ok'
                        return self._send(429, {'detail': 'slow down'})
                    stand.submits += 1
                    stand.payloads.append(json.loads(body or b'null'))
                    if sc == 'drop':
                        self.close_connection = True
                        self.connection.shutdown(2)
                        return
                    rid = str(uuid.uuid4())
                    stand.rids.append(rid)
                    stand.jobs[rid] = (path[len('/queue/'):], stand.payloads[-1])
                    app = '/'.join(path[len('/queue/'):].split('/')[:2])
                    host = 'http://foreign.example' if stand.scenario['foreign'] else base
                    return self._send(200, {'request_id': rid,
                                            'status_url': f'{host}/queue/{app}/requests/{rid}/status',
                                            'response_url': f'{base}/queue/{app}/requests/{rid}',
                                            'cancel_url': f'{base}/queue/{app}/requests/{rid}/cancel'})
                if method == 'GET' and path.startswith('/queue/') and path.endswith('/status'):
                    if stand.scenario['on_status']:
                        stand.scenario['on_status']()
                    if stand.scenario['redirect'] == 'status':
                        return self._redirect()
                    rid = path.split('/')[-2]
                    n = stand.polls[rid] = stand.polls.get(rid, 0) + 1
                    sc = stand.scenario['status']
                    if sc == 'hang' or n < 3:
                        return self._send(202, {'status': 'IN_QUEUE' if n == 1 else 'IN_PROGRESS'})
                    if sc == 'failed':
                        return self._send(200, {'status': 'COMPLETED', 'error': f'bad picture at {base}/x',
                                                'error_type': 'image_load_error'})
                    if sc == 'pose' or (sc == 'pose-once' and stand.rids[:1] == [rid]):
                        return self._send(200, {'status': 'COMPLETED', 'error': '503: could not finish analysing the pose',
                                                'error_type': 'service_unavailable'})
                    return self._send(200, {'status': 'COMPLETED', 'metrics': {'inference_time': 41.2}})
                if method == 'GET' and path.startswith('/queue/') and '/requests/' in path:
                    rid = path.split('/')[-1]
                    f = {'url': f'{base}/cdn/{rid}.glb', 'content_type': 'model/gltf-binary', 'file_name': f'{rid}.glb',
                         'file_size': 10}
                    n = stand.rids.index(rid) + 1 if rid in stand.rids else 0
                    audio = {'url': f'{base}/cdn/{rid}.mp3', 'content_type': 'audio/mpeg', 'file_name': f'{rid}.mp3',
                             'file_size': len(stand.audio)}
                    picture = {'url': f'{base}/cdn/{rid}.png', 'content_type': 'image/png', 'width': 1024, 'height': 1024}
                    eid, sent = stand.jobs.get(rid, (None, None))
                    sent = sent if isinstance(sent, dict) else {}
                    if eid == LISTS:
                        return self._send(200, {'animations': [a for a in STOCK if sent.get('category') in (None, a['category'])]})
                    clips = [{'action_id': p, 'animation_glb': dict(f, url=f'{base}/cdn/{rid}-{p}.glb')}
                             for p in sorted(sent.get('animation_presets') or [])]
                    return self._send(200, {'model_mesh': f, 'model_glb': f, 'rigged_character_glb': f,
                                            'model_urls': {'glb': f}, 'task_id': 't1', 'rig_task_id': f'standin-rig-{n}', 'audio': audio, 'images': [picture],
                                            'duration_ms': 1200, 'custom_voice_id': f'standin-voice-{n}', 'animations': clips})
                if method == 'GET' and path.startswith('/cdn/'):
                    if stand.scenario['gone']:
                        return self._send(404, {'detail': 'Not Found'})
                    if stand.scenario['redirect'] == 'cdn':
                        return self._redirect()
                    if path.endswith(('.mp3', '.wav')) and stand.audio is not FILE_BYTES:
                        return self._send(200, raw=stand.audio)
                    return self._send(200, raw=FILE_BYTES + path[len('/cdn/'):].encode())
                if method == 'POST' and path == '/rest/storage/upload/initiate':
                    j = json.loads(body or b'{}')
                    uid = uuid.uuid4().hex
                    return self._send(200, {'upload_url': f'{base}/cdn-upload/{uid}',
                                            'file_url': f'{base}/cdn/{uid}-{j.get("file_name")}'})
                if method == 'POST' and path == '/rest/storage/files/delete':
                    stand.deleted.append(json.loads(body or b'{}').get('file_url'))
                    return self._send(200, {})
                if method == 'PUT' and path.startswith('/cdn-upload/'):
                    stand.uploads[path.split('/')[-1]] = body
                    return self._send(200, {})
                if method == 'GET' and path == '/api/v1/models/pricing':
                    ids = ','.join(query.get('endpoint_id', [])).split(',')
                    return self._send(200, {'prices': [{'endpoint_id': e, 'unit_price': stand.scenario['unit_price'],
                                                        'unit': stand.scenario['unit'], 'currency': 'USD'} for e in ids if e]})
                if method == 'POST' and path == '/api/v1/models/pricing/estimate':
                    stand.estimates.append(json.loads(body or b'{}'))
                    items = stand.estimates[-1].get('items', [])
                    if stand.scenario['estimate'] == 'fields':
                        with open(CATALOGUE, encoding='utf-8') as fh:
                            endpoints = json.load(fh)['endpoints']
                        got = [_estimate_item(i, it, endpoints) for i, it in enumerate(items)]
                        return self._send(200, {'status': 'complete', 'items': got})
                    if stand.scenario['estimate'] == 'not_supported':
                        return self._send(200, {'status': 'partial', 'cost_subtotal': None, 'items': [
                            {'index': i, 'endpoint_id': it['endpoint_id'], 'status': 'unavailable', 'cost_subtotal': None,
                             'error': {'type': 'not_supported', 'message': 'no estimate'}} for i, it in enumerate(items)]})
                    if stand.scenario['estimate'] == 'characters':
                        n = [len(str(it['input'].get('text') or it['input'].get('prompt') or '')) for it in items]
                        return self._send(200, {'status': 'complete', 'cost_subtotal': f'{0.0001 * sum(n):.9f}', 'items': [
                            {'index': i, 'endpoint_id': it['endpoint_id'], 'status': 'complete',
                             'cost_subtotal': f'{0.0001 * n[i]:.9f}', 'error': None,
                             'per_request': {'components': [{'metric': 'characters', 'quantity': str(n[i])}]}}
                            for i, it in enumerate(items)]})
                    return self._send(200, {'status': 'complete', 'cost_subtotal': f'{0.3 * len(items):.9f}', 'items': [
                        {'index': i, 'endpoint_id': it['endpoint_id'], 'status': 'complete', 'cost_subtotal': '0.300000000',
                         'error': None, 'per_request': {'components': [{'metric': 'request', 'quantity': '1'}]}}
                        for i, it in enumerate(items)]})
                if method == 'GET' and path == '/api/v1/models/billing-events':
                    ids = query.get('request_id', [])
                    stand.billing_calls.append(ids)
                    events = [{'request_id': r, 'endpoint_id': 'x/y', 'cost_total': stand.scenario['billed'][r]}
                              for r in ids if r in stand.scenario['billed']]
                    if stand.scenario['cursor_loop']:
                        return self._send(200, {'billing_events': [], 'next_cursor': 'again', 'has_more': True})
                    at, size = int((query.get('cursor') or ['0'])[0]), stand.scenario['page']
                    more = at + size < len(events)
                    return self._send(200, {'billing_events': events[at:at + size], 'next_cursor': str(at + size) if more else None,
                                            'has_more': more})
                return self._send(404, {'detail': f'no route {method} {path}'})

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.server.server_address[1]}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def paths(self, method=None):
        return [p for m, p, _ in self.log if method in (None, m)]
