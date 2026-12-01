"""Exercise real HTTP registration, two deployments, predictions and rollback."""
import argparse
import json
import os
import subprocess
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:5001')
    parser.add_argument('--model', default='mammographic-demo')
    args = parser.parse_args()
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    def call(path, payload=None):
        headers = {'Content-Type': 'application/json'}
        if os.environ.get('REGISTRY_API_TOKEN'):
            headers['Authorization'] = 'Bearer ' + os.environ['REGISTRY_API_TOKEN']
        req = Request(args.url.rstrip('/') + path, headers=headers,
                      data=json.dumps(payload).encode() if payload is not None else None)
        with urlopen(req, timeout=30) as response:
            return json.load(response)
    base = '/models/' + args.model
    versions = [call(base + '/versions', {'commitSha': sha, 'artifactUri': f'artifact:///demo-v{i}.joblib'})
                for i in (1, 2)]
    predictions = []
    for v in versions:
        release = call(base + '/deployments', {'versionId': v['versionId']})
        prediction = call(base + '/predict', {'instances': [[4, 55, 3, 4, 2]]})
        assert prediction['versionId'] == v['versionId'] == release['activeVersionId']
        predictions.append(prediction)
    call(base + '/rollback', {'versionId': versions[0]['versionId']})
    restored = call(base + '/predict', {'instances': [[4, 55, 3, 4, 2]]})
    assert restored == predictions[0]
    print(json.dumps({'versions': versions, 'predictions': predictions,
                      'afterRollback': restored, 'deployments': call(base + '/deployments')}, indent=2))
    print('PASS: registration, deployment, active predictions and rollback over HTTP')


if __name__ == '__main__':
    main()
