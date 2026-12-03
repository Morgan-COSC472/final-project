import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor

import joblib
import pandas as pd
import pytest
from sklearn.dummy import DummyClassifier

from registry_service import create_app


@pytest.fixture
def setup(tmp_path):
    repo = tmp_path / 'git'
    repo.mkdir()
    subprocess.run(['git', 'init', str(repo)], check=True, capture_output=True)
    subprocess.run(['git', '-C', str(repo), '-c', 'user.name=Test', '-c',
                    'user.email=test@example.com', 'commit', '--allow-empty', '-m', 'fixture'],
                   check=True, capture_output=True)
    sha = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
    config = dict(TESTING=True, DATABASE=tmp_path / 'db.sqlite3',
                  ARTIFACT_DIR=tmp_path / 'stored', INCOMING_DIR=tmp_path / 'incoming',
                  GIT_REPO=repo, API_TOKEN='')
    app = create_app(config)
    return app, config, sha


def artifact(config, name, label):
    x = pd.DataFrame([[0, 0], [1, 1]], columns=['a', 'b'])
    model = DummyClassifier(strategy='constant', constant=label).fit(x, [0, 1])
    joblib.dump(dict(model=model, featureNames=['a', 'b'], sampleInput=[[0, 0]]),
                config['INCOMING_DIR'] / name)


def register(client, config, sha, name='one.joblib', label=0, model='demo'):
    artifact(config, name, label)
    response = client.post(f'/models/{model}/versions', json=dict(commitSha=sha[:7], artifactUri=name))
    assert response.status_code == 201, response.json
    return response.json


def test_full_lifecycle_and_restart(setup):
    app, config, sha = setup
    client = app.test_client()
    assert client.get('/health').json['status'] == 'ok'
    assert client.get('/models/demo/versions').json == {'versions': []}
    assert client.post('/models/demo/predict', json={'instances': [[0, 0]]}).status_code == 409
    first = register(client, config, sha)
    second = register(client, config, sha, 'two.joblib', 1)
    assert first['commitSha'] == sha
    assert first['artifactUri'] == 'sha256:' + first['artifactSha256']
    def deploy(v):
        r = client.post('/models/demo/deployments', json={'versionId': v['versionId']})
        assert r.status_code == 201
        assert r.json['activeVersionId'] == v['versionId']
    deploy(first)
    before = client.post('/models/demo/predict', json={'instances': [{'b': 2, 'a': 1}]}).json
    assert before['predictions'] == [0]
    deploy(second)
    assert client.post('/models/demo/predict', json={'instances': [[1, 2]]}).json['predictions'] == [1]
    r = client.post('/models/demo/rollback', json={'versionId': first['versionId']})
    assert r.status_code == 201
    # The active pointer, artifacts and audit history survive an app restart.
    client = create_app(config).test_client()
    after = client.post('/models/demo/predict', json={'instances': [[1, 2]]}).json
    assert after['versionId'] == first['versionId']
    assert after['predictions'] == [0]
    assert len(after['probabilities'][0]) == 2
    history = client.get('/models/demo/deployments').json
    assert [d['action'] for d in history['history']] == ['deploy', 'deploy', 'rollback']
    assert all(d['status'] == 'succeeded' for d in history['history'])


def test_failed_deployment_retains_active_and_audit(setup):
    app, config, sha = setup
    client = app.test_client()
    first = register(client, config, sha)
    client.post('/models/demo/deployments', json={'versionId': first['versionId']})
    (config['INCOMING_DIR'] / 'broken.joblib').write_bytes(b'not a model')
    broken = client.post('/models/demo/versions', json=dict(commitSha=sha, artifactUri='broken.joblib')).json
    r = client.post('/models/demo/deployments', json={'versionId': broken['versionId']})
    assert r.status_code == 503
    assert r.json['error']['code'] == 'deployment_failed'
    state = client.get('/models/demo/deployments').json
    assert state['activeVersionId'] == first['versionId']
    assert state['history'][-1]['status'] == 'failed'
    assert client.post('/models/demo/rollback', json={'versionId': broken['versionId']}).status_code == 409
    assert client.post('/models/demo/predict', json={'instances': [[1, 2]]}).json['predictions'] == [0]


def test_immutable_snapshot_and_corruption(setup):
    app, config, sha = setup
    client = app.test_client()
    first = register(client, config, sha)
    # Replacing or deleting the original export cannot change an existing version.
    artifact(config, 'one.joblib', 1)
    (config['INCOMING_DIR'] / 'one.joblib').unlink()
    assert client.post('/models/demo/deployments', json={'versionId': first['versionId']}).status_code == 201
    assert client.post('/models/demo/predict', json={'instances': [[0, 0]]}).json['predictions'] == [0]
    stored = config['ARTIFACT_DIR'] / (first['artifactSha256'] + '.joblib')
    assert hashlib.sha256(stored.read_bytes()).hexdigest() == first['artifactSha256']
    stored.write_bytes(b'tampered')
    assert client.post('/models/demo/predict', json={'instances': [[0, 0]]}).status_code == 503


@pytest.mark.parametrize('instances', [[], None, [[1]], [[1, True]], [[1, 'x']],
                                       [{'a': 1}], [{'a': 1, 'b': 2, 'c': 3}],
                                       [[1, 2]] * 1001, [[1, float('nan')]], [[1, float('inf')]], [[1, 10**400]]])
def test_prediction_validation(setup, instances):
    app, config, sha = setup
    client = app.test_client()
    row = register(client, config, sha)
    client.post('/models/demo/deployments', json={'versionId': row['versionId']})
    assert client.post('/models/demo/predict', json={'instances': instances}).status_code == 400


@pytest.mark.parametrize('uri', ['../outside.joblib', 'file:///etc/passwd', 'https://example.org/model.joblib',
                                 's3://bucket/model.joblib', 'missing.joblib', 'artifact://host/model.joblib'])
def test_bad_artifact_uri(setup, uri):
    app, _, sha = setup
    r = app.test_client().post('/models/demo/versions', json={'commitSha': sha, 'artifactUri': uri})
    assert r.status_code == 400
    assert 'error' in r.json


def test_symlink_escape(setup, tmp_path):
    app, config, sha = setup
    outside = tmp_path / 'outside.joblib'
    outside.write_bytes(b'outside')
    (config['INCOMING_DIR'] / 'escape.joblib').symlink_to(outside)
    assert app.test_client().post('/models/demo/versions', json=dict(commitSha=sha, artifactUri='escape.joblib')).status_code == 400


def test_errors_and_model_isolation(setup):
    app, config, sha = setup
    client = app.test_client()
    row = register(client, config, sha)
    for payload in [[], {}, {'commitSha': 'notgit', 'artifactUri': 'one.joblib'},
                    {'commitSha': 'f' * 40, 'artifactUri': 'one.joblib'}]:
        assert client.post('/models/demo/versions', json=payload).status_code == 400
    assert client.post('/models/demo/versions', data='{', content_type='application/json').status_code == 400
    assert client.post('/models/demo/deployments', json={}).status_code == 400
    assert client.post('/models/other/deployments', json={'versionId': row['versionId']}).status_code == 404
    assert client.post('/models/demo/rollback', json={'versionId': row['versionId']}).status_code == 409
    assert client.post('/models/demo/deployments', json={'versionId': row['versionId']}).status_code == 201
    assert client.post('/models/demo/deployments', json={'versionId': row['versionId']}).status_code == 409
    assert client.post('/models/demo/rollback', json={'versionId': row['versionId']}).status_code == 409
    assert client.get('/missing').json['error']['code'] == 'not_found'
    assert client.post('/health', json={}).status_code == 405


def test_optional_auth_and_size_limit(setup):
    _, config, sha = setup
    client = create_app({**config, 'API_TOKEN': 'test-token', 'MAX_CONTENT_LENGTH': 100,
                         'MAX_ARTIFACT_BYTES': 5}).test_client()
    assert client.get('/health').status_code == 200
    assert client.get('/models/demo/versions').status_code == 401
    headers = {'Authorization': 'Bearer test-token'}
    assert client.get('/models/demo/versions', headers=headers).status_code == 200
    assert client.post('/models/demo/versions', json={'x': 'x' * 200}, headers=headers).status_code == 413
    (config['INCOMING_DIR'] / 'big.joblib').write_bytes(b'123456')
    # Full SHA payload exceeds the deliberately tiny body cap; abbreviated SHA fits.
    assert client.post('/models/demo/versions', json=dict(commitSha=sha[:7], artifactUri='big.joblib'), headers=headers).status_code == 400


def test_concurrent_deploy_is_serialized(setup):
    app, config, sha = setup
    row = register(app.test_client(), config, sha)
    def run(_):
        with app.test_client() as client:
            return client.post('/models/demo/deployments', json={'versionId': row['versionId']}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(run, range(2))) == [201, 409]
    state = app.test_client().get('/models/demo/deployments').json
    assert len(state['history']) == 1
    assert state['activeVersionId'] == row['versionId']


def test_xgboost_bundle(setup):
    from xgboost import XGBClassifier
    app, config, sha = setup
    x = pd.DataFrame([[0, 0], [0, 1], [1, 0], [1, 1]] * 5, columns=['a', 'b'])
    model = XGBClassifier(n_estimators=3, max_depth=1, n_jobs=1).fit(x, [0, 0, 1, 1] * 5)
    joblib.dump(dict(model=model, featureNames=['a', 'b'], sampleInput=[[0, 0]]),
                config['INCOMING_DIR'] / 'xgb.joblib')
    client = app.test_client()
    row = client.post('/models/xgb/versions', json=dict(commitSha=sha, artifactUri='xgb.joblib')).json
    assert client.post('/models/xgb/deployments', json={'versionId': row['versionId']}).status_code == 201
    response = client.post('/models/xgb/predict', json={'instances': [[0, 0], [1, 1]]})
    assert response.status_code == 200
    assert response.json['predictions'] == model.predict(pd.DataFrame([[0, 0], [1, 1]], columns=['a', 'b'])).tolist()
    assert len(response.json['probabilities']) == 2


def test_bad_bundle_sample_does_not_activate(setup):
    app, config, sha = setup
    client = app.test_client()
    artifact(config, 'bad-sample.joblib', 0)
    path = config['INCOMING_DIR'] / 'bad-sample.joblib'
    bundle = joblib.load(path)
    bundle['sampleInput'] = [[1]]
    joblib.dump(bundle, path)
    row = client.post('/models/demo/versions', json=dict(commitSha=sha, artifactUri='bad-sample.joblib')).json
    assert client.post('/models/demo/deployments', json={'versionId': row['versionId']}).status_code == 503
    state = client.get('/models/demo/deployments').json
    assert state['activeVersionId'] is None
    assert state['history'][0]['status'] == 'failed'


def test_concurrent_registration_same_snapshot(setup):
    app, config, sha = setup
    artifact(config, 'one.joblib', 0)
    def run(_):
        with app.test_client() as client:
            response = client.post('/models/demo/versions', json=dict(commitSha=sha, artifactUri='one.joblib'))
            assert response.status_code == 201
            return response.json
    with ThreadPoolExecutor(max_workers=3) as pool:
        versions = list(pool.map(run, range(3)))
    assert len({v['versionId'] for v in versions}) == 3
    assert len({v['artifactSha256'] for v in versions}) == 1
    assert len(list(config['ARTIFACT_DIR'].iterdir())) == 1


def test_schema_and_latency_delivery_failure(setup, monkeypatch):
    import registry_service.app as module
    app, config, sha = setup
    client = app.test_client()
    assert client.get('/models/demo/schema').status_code == 409
    row = register(client, config, sha)
    client.post('/models/demo/deployments', json={'versionId': row['versionId']})
    assert client.get('/models/demo/schema').json == dict(versionId=row['versionId'], featureNames=['a', 'b'], sampleInput=[[0, 0]])
    calls = []
    def unavailable(*args):
        calls.append(args)
        raise OSError('offline')
    monkeypatch.setattr(module, 'record_latency', unavailable)
    assert client.post('/models/demo/predict', json={'instances': [[0, 0]]}).status_code == 200
    assert calls[0][2] == row['versionId']
    assert calls[0][3] >= 0


# --- Training a version in the app (POST /train) and version cards (GET .../card) ---

def training_data(path):
    """A small file in the UCI mammographic format: BI-RADS, Age, Shape, Margin, Density, Severity."""
    import random
    rng = random.Random(7)
    rows = []
    for _ in range(300):
        birads, shape, margin = rng.choice([2, 3, 4, 5]), rng.randint(1, 4), rng.randint(1, 5)
        severity = int(birads + shape + margin + rng.random() * 2 > 10)
        rows.append(f'{birads},{rng.randint(20, 90)},{shape},{margin},{rng.choice([1, 2, 3, 4])},{severity}')
    path.write_text('\n'.join(rows) + '\n')
    return path


def test_train_registers_a_scored_version_that_is_not_deployed(setup, tmp_path):
    app, config, sha = setup
    app.config['TRAINING_DATA'] = training_data(tmp_path / 'masses.data')
    client = app.test_client()
    response = client.post('/models/demo/train', json={'algorithm': 'svm', 'hyperparameters': {'C': 2, 'class_weight': 'balanced'}})
    assert response.status_code == 201, response.json
    trained = response.json
    assert trained['commitSha'] == sha
    assert trained['hyperparameters'] == {'C': 2.0, 'kernel': 'rbf', 'class_weight': 'balanced'}
    assert set(trained['testMetrics']) == {'accuracy', 'precision', 'recall', 'f1', 'roc_auc'}
    assert not list(config['INCOMING_DIR'].glob('trained-*'))  # the temporary file is cleaned up
    assert client.get('/models/demo/deployments').json['activeVersionId'] is None
    card = client.get(f"/models/demo/versions/{trained['versionId']}/card").json
    assert card['algorithm'].startswith('SVM') and card['testMetrics'] == trained['testMetrics']
    # The trained version deploys and predicts like any other.
    assert client.post('/models/demo/deployments', json={'versionId': trained['versionId']}).status_code == 201
    prediction = client.post('/models/demo/predict', json={'instances': [[4, 55, 3, 4, 2]]}).json
    assert prediction['versionId'] == trained['versionId'] and prediction['predictions'][0] in (0, 1)


@pytest.mark.parametrize('payload, message', [
    ({'algorithm': 'random-forest'}, 'algorithm'),
    ({'algorithm': 'svm', 'hyperparameters': {'C': 0}}, 'between'),
    ({'algorithm': 'svm', 'hyperparameters': {'kernel': 'poly'}}, 'one of'),
    ({'algorithm': 'xgboost', 'hyperparameters': {'max_depth': 2.5}}, 'whole number'),
    ({'algorithm': 'xgboost', 'hyperparameters': {'n_estimators': True}}, 'number'),
    ({'algorithm': 'xgboost', 'hyperparameters': {'subsample': 0.5}}, 'Unknown setting'),
])
def test_train_rejects_settings_outside_the_allowed_list(setup, tmp_path, payload, message):
    app, _, _ = setup
    app.config['TRAINING_DATA'] = training_data(tmp_path / 'masses.data')
    response = app.test_client().post('/models/demo/train', json=payload)
    assert response.status_code == 400 and message in response.json['error']['message']


def test_train_without_data_explains_what_is_missing(setup, tmp_path):
    app, _, _ = setup
    app.config['TRAINING_DATA'] = tmp_path / 'absent.data'
    response = app.test_client().post('/models/demo/train', json={'algorithm': 'svm'})
    assert response.status_code == 503 and response.json['error']['code'] == 'training_data_missing'


def test_card_of_a_plain_bundle_has_empty_details(setup):
    app, config, sha = setup
    client = app.test_client()
    version = register(client, config, sha)
    card = client.get(f"/models/demo/versions/{version['versionId']}/card").json
    assert card == {'versionId': version['versionId'], 'algorithm': None, 'hyperparameters': None, 'testMetrics': None}


def test_train_xgboost_with_custom_settings(setup, tmp_path):
    app, _, _ = setup
    app.config['TRAINING_DATA'] = training_data(tmp_path / 'masses.data')
    response = app.test_client().post('/models/demo/train', json={
        'algorithm': 'xgboost', 'hyperparameters': {'n_estimators': 50, 'max_depth': 2, 'scale_pos_weight': 2}})
    assert response.status_code == 201, response.json
    assert response.json['hyperparameters'] == {'n_estimators': 50, 'max_depth': 2, 'learning_rate': 0.1, 'scale_pos_weight': 2.0}
    assert response.json['algorithm'].startswith('XGBoost')
