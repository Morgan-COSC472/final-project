"""Seed linked synthetic demo fixtures using registry-generated version IDs."""
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'services/monitoring'))
from fixtures import demo_metrics


def call(base, path, body=None):
    request = Request(base.rstrip('/') + path, headers={'Content-Type': 'application/json'},
                      data=json.dumps(body).encode() if body is not None else None)
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def seed():
    registry = os.environ.get('REGISTRY_URL', 'http://127.0.0.1:5001')
    monitoring = os.environ.get('MONITORING_URL', 'http://127.0.0.1:5002')
    model = os.environ.get('VITE_MODEL_ID', 'mammographic-demo')
    subprocess.run([sys.executable, str(ROOT / 'services/registry/scripts/create_demo_artifacts.py'),
                    '--output', os.environ.get('REGISTRY_INCOMING_DIR', str(ROOT / 'services/registry/incoming'))], check=True)
    sha = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    path = f'/models/{model}'
    versions = call(registry, path + '/versions')['versions']
    selected = []
    for number in (1, 2):
        uri = f'artifact:///demo-v{number}.joblib'
        version = next((v for v in reversed(versions) if v['sourceArtifactUri'] == uri and v['commitSha'] == sha), None)
        if version is None:
            version = call(registry, path + '/versions', {'commitSha': sha, 'artifactUri': uri})
        selected.append(version['versionId'])
    state = call(registry, path + '/deployments')
    for version_id in selected:
        if state['activeVersionId'] != version_id:
            call(registry, path + '/deployments', {'versionId': version_id})
            state['activeVersionId'] = version_id
    # Do not duplicate seeded measurements on restart with the same versions.
    missing = {v for v in selected if not call(monitoring, path + '/metrics?versionId=' + v + '&name=accuracy')['buckets']}
    for point in demo_metrics(model_id=model, version_ids=selected):
        if point['versionId'] in missing:
            call(monitoring, '/metrics', point)
    print(f'Synthetic demo ready: {model}, versions {selected}', flush=True)
    return model, selected


if __name__ == '__main__':
    seed()
