"""Register and deploy the team's real models, and post their real test scores to monitoring.

Run by `python infra/dev.py --real` once the services are healthy. Safe to re-run: a model file that is
already registered (same bytes) is reused, deployments are only made when neither real model is live,
and scores are only posted once per version.

Version 1 = SVM, Version 2 = XGBoost (the notebook's two models). XGBoost scored higher, so it ends up
live and the SVM is available to roll back to. Version 3 = XGBoost tuned to catch more cancers: it is
registered and its scores are posted, but it is left for you to compare and deploy yourself.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
ORDER = ('svm', 'xgboost', 'xgboost-tuned')
DEPLOY = ('svm', 'xgboost')


def call(base, path, body=None):
    request = Request(base.rstrip('/') + path, headers={'Content-Type': 'application/json'},
                      data=json.dumps(body).encode() if body is not None else None)
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def seed():
    registry = os.environ.get('REGISTRY_URL', 'http://127.0.0.1:5001')
    monitoring = os.environ.get('MONITORING_URL', 'http://127.0.0.1:5002')
    model = os.environ.get('VITE_MODEL_ID', 'mammographic-masses')
    incoming = Path(os.environ.get('REGISTRY_INCOMING_DIR', str(ROOT / 'services/registry/incoming')))
    subprocess.run([sys.executable, str(ROOT / 'services/registry/scripts/train_team_models.py'),
                    '--output', str(incoming)], check=True)
    report = json.loads((incoming / 'team-model-metrics.json').read_text())
    sha = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    path = f'/models/{model}'

    versions = call(registry, path + '/versions')['versions']
    selected = []
    for key in ORDER:
        digest = hashlib.sha256((incoming / f'mammographic-{key}.joblib').read_bytes()).hexdigest()
        version = next((v for v in versions if v['artifactSha256'] == digest), None)
        if version is None:
            version = call(registry, path + '/versions',
                           {'commitSha': sha, 'artifactUri': report['models'][key]['artifactUri']})
        selected.append(version['versionId'])

    if call(registry, path + '/deployments')['activeVersionId'] not in selected:
        for key, version_id in zip(ORDER, selected):
            if key in DEPLOY:
                call(registry, path + '/deployments', {'versionId': version_id})

    for key, version_id in zip(ORDER, selected):
        if call(monitoring, f'{path}/metrics?versionId={version_id}&name=accuracy')['buckets']:
            continue
        for name, value in report['models'][key]['testMetrics'].items():
            call(monitoring, '/metrics', {'modelId': model, 'versionId': version_id, 'name': name, 'value': value})

    print(f'Real models ready: {model}. Version 1 SVM {selected[0]}, Version 2 XGBoost {selected[1]} (live), '
          f'Version 3 tuned XGBoost {selected[2]} (registered, not deployed)', flush=True)
    return model, selected


if __name__ == '__main__':
    seed()
