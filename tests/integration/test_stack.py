"""Real HTTP service integration; OpenAI is replaced by a local protocol stub."""
import json
import os
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

ROOT = Path(__file__).resolve().parents[2]


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def call(base, path, body=None):
    request = Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                      headers={'Content-Type': 'application/json'})
    try:
        with urlopen(request, timeout=20) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        return exc.code, json.load(exc)


@pytest.fixture(scope='module')
def stack(tmp_path_factory):
    folder = tmp_path_factory.mktemp('stack')
    provider = {'requests': [], 'fail': False}
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            provider['requests'].append(payload)
            self.send_response(503 if provider['fail'] else 200)
            self.send_header('Content-Type', 'application/json'); self.end_headers()
            reply = {'answer': 'Local provider test response', 'evidence': [], 'recommendations': []}
            self.wfile.write(json.dumps({'choices': [{'message': {'content': json.dumps(reply)}}]}).encode())
        def log_message(self, *args): pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    env = os.environ.copy()
    ports = [free_port() for _ in range(3)]
    urls = dict(zip(['registry', 'monitoring', 'insights'], [f'http://127.0.0.1:{p}' for p in ports]))
    env.update(REGISTRY_DATA_DIR=str(folder/'registry'), REGISTRY_INCOMING_DIR=str(folder/'incoming'),
               MONITORING_DATABASE=str(folder/'metrics.sqlite3'), MONITORING_URL=urls['monitoring'],
               REGISTRY_URL=urls['registry'], INSIGHTS_MODE='openai', OPENAI_API_KEY='local-test-only',
               OPENAI_BASE_URL=f'http://127.0.0.1:{server.server_port}/v1', REGISTRY_API_TOKEN='')
    children = []
    log = (folder/'services.log').open('w')
    try:
        for name, port in zip(urls, ports):
            app = 'registry_service:create_app' if name == 'registry' else 'app:create_app'
            children.append(subprocess.Popen([sys.executable, '-m', 'flask', '--app', app, 'run', '--port', str(port)],
                                             cwd=ROOT/'services'/name, env=env, stdout=log, stderr=log))
        deadline = time.monotonic() + 30
        for base in urls.values():
            while True:
                try:
                    if call(base, '/health')[0] == 200: break
                except OSError: pass
                if time.monotonic() > deadline: pytest.fail((folder/'services.log').read_text())
                time.sleep(.1)
        subprocess.run([sys.executable, str(ROOT/'infra/seed_demo.py')], cwd=ROOT, env=env, check=True, capture_output=True)
        yield urls, provider
    finally:
        for child in children: child.terminate()
        for child in children:
            try: child.wait(timeout=5)
            except subprocess.TimeoutExpired: child.kill(); child.wait()
        server.shutdown(); server.server_close(); log.close()


def test_release_prediction_monitoring_insights_and_rollback(stack):
    urls, provider = stack
    model = '/models/mammographic-demo'
    versions = call(urls['registry'], model+'/versions')[1]['versions']
    assert len(versions) == 2
    first, second = [v['versionId'] for v in versions]
    assert first not in ('v1', 'v2')
    state = call(urls['registry'], model+'/deployments')[1]
    assert state['activeVersionId'] == second
    prediction = call(urls['registry'], model+'/predict', {'instances': [[4, 55, 3, 4, 2]]})
    assert prediction[0] == 200 and prediction[1]['versionId'] == second
    assert call(urls['registry'], model+'/schema')[1]['featureNames'][0] == 'BI-RADS'
    metrics = call(urls['monitoring'], model+f'/metrics?versionId={second}&name=latency_ms')[1]['buckets']
    assert sum(b['count'] for b in metrics) == 121  # 120 demo observations + actual prediction
    insights = call(urls['insights'], '/insights', {'modelId': 'mammographic-demo', 'versionId': second, 'question': 'Explain the trend'})
    assert insights[0] == 200 and insights[1]['answer'] == 'Local provider test response'
    prompt = provider['requests'][-1]['messages'][1]['content']
    assert second in prompt and 'accuracy' in prompt and 'latency_ms' in prompt
    status, rollback = call(urls['registry'], model+'/rollback', {'versionId': first})
    assert status == 201 and rollback['activeVersionId'] == first
    assert call(urls['registry'], model+'/predict', {'instances': [[4, 55, 3, 4, 2]]})[1]['versionId'] == first
    assert call(urls['registry'], model+'/deployments')[1]['history'][-1]['action'] == 'rollback'


def test_missing_metrics_and_provider_failure(stack):
    urls, provider = stack
    request = {'modelId': 'mammographic-demo', 'versionId': 'unknown', 'question': 'Explain'}
    count = len(provider['requests'])
    status, result = call(urls['insights'], '/insights', request)
    assert status == 200 and 'Not enough' in result['answer']
    assert len(provider['requests']) == count
    request['versionId'] = call(urls['registry'], '/models/mammographic-demo/deployments')[1]['activeVersionId']
    provider['fail'] = True
    try:
        status, result = call(urls['insights'], '/insights', request)
        assert status == 503 and result['error']['code'] == 'upstream_unavailable'
    finally: provider['fail'] = False


def test_launcher_restart_and_cleanup(tmp_path):
    ports = [free_port() for _ in range(4)]
    env = os.environ.copy()
    env.update(REGISTRY_PORT=str(ports[0]), MONITORING_PORT=str(ports[1]), INSIGHTS_PORT=str(ports[2]),
               FRONTEND_PORT=str(ports[3]), REGISTRY_DATA_DIR=str(tmp_path/'registry'),
               REGISTRY_INCOMING_DIR=str(tmp_path/'incoming'), MONITORING_DATABASE=str(tmp_path/'metrics.sqlite3'),
               REGISTRY_API_TOKEN='', VITE_MODEL_ID='mammographic-demo')
    urls = [f'http://127.0.0.1:{port}' for port in ports[:3]]
    version_ids = None
    for _ in range(2):
        with (tmp_path/'launcher.log').open('a') as log:
            process = subprocess.Popen([sys.executable, str(ROOT/'infra/dev.py'), '--demo', '--no-frontend'],
                                       cwd=ROOT, env=env, stdout=log, stderr=log)
            try:
                deadline = time.monotonic() + 30
                while True:
                    try:
                        status, state = call(urls[0], '/models/mammographic-demo/deployments')
                        buckets = call(urls[1], '/models/mammographic-demo/metrics?name=accuracy')[1]['buckets']
                        if state['activeVersionId'] and sum(b['count'] for b in buckets) == 240: break
                    except OSError: pass
                    if process.poll() is not None or time.monotonic() > deadline:
                        pytest.fail((tmp_path/'launcher.log').read_text())
                    time.sleep(.1)
                current = [v['versionId'] for v in call(urls[0], '/models/mammographic-demo/versions')[1]['versions']]
                assert len(current) == 2
                if version_ids is not None: assert current == version_ids
                version_ids = current
            finally:
                process.terminate()
                process.wait(timeout=15)
        for url in urls:
            with pytest.raises(OSError):
                urlopen(url+'/health', timeout=1)
