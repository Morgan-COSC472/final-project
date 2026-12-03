"""Staging registry and in-process prediction serving with durable release state."""
import hmac
import os
import re
import sqlite3
import subprocess
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

import json

import joblib

from . import training
from .monitoring import record_latency, record_metric
from .artifacts import ArtifactError, load_bundle, predict, snapshot

SCHEMA = '''
CREATE TABLE IF NOT EXISTS versions (
 versionId TEXT PRIMARY KEY, modelId TEXT NOT NULL, commitSha TEXT NOT NULL,
 artifactUri TEXT NOT NULL, sourceArtifactUri TEXT NOT NULL,
 artifactSha256 TEXT NOT NULL, createdAt TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS versions_model ON versions(modelId);
CREATE TABLE IF NOT EXISTS deployments (
 deploymentId TEXT PRIMARY KEY, modelId TEXT NOT NULL, versionId TEXT NOT NULL,
 action TEXT NOT NULL, status TEXT NOT NULL, createdAt TEXT NOT NULL, error TEXT,
 FOREIGN KEY(versionId) REFERENCES versions(versionId)
);
CREATE INDEX IF NOT EXISTS deployments_model ON deployments(modelId);
CREATE TABLE IF NOT EXISTS active (
 modelId TEXT PRIMARY KEY, versionId TEXT NOT NULL,
 FOREIGN KEY(versionId) REFERENCES versions(versionId)
);
'''


def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


class ApiError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


def create_app(config=None):
    app = Flask(__name__)
    base = Path(__file__).resolve().parents[1]
    state = Path(os.environ.get('REGISTRY_DATA_DIR', base / 'var')).resolve()
    app.config.from_mapping(
        DATABASE=state / 'registry.sqlite3',
        ARTIFACT_DIR=state / 'artifacts',
        INCOMING_DIR=os.environ.get('REGISTRY_INCOMING_DIR', base / 'incoming'),
        GIT_REPO=os.environ.get('REGISTRY_GIT_REPO', base.parents[1]),
        API_TOKEN=os.environ.get('REGISTRY_API_TOKEN', ''),
        MONITORING_URL=os.environ.get('MONITORING_URL', ''),
        TRAINING_DATA=os.environ.get('REGISTRY_TRAINING_DATA', base.parents[1] / 'data' / 'mammographic_masses.data'),
        MAX_CONTENT_LENGTH=1024 * 1024,
        MAX_ARTIFACT_BYTES=64 * 1024 * 1024,
    )
    if config:
        app.config.update(config)
    for key in ('DATABASE', 'ARTIFACT_DIR', 'INCOMING_DIR', 'GIT_REPO'):
        app.config[key] = Path(app.config[key]).resolve()
    app.config['DATABASE'].parent.mkdir(parents=True, exist_ok=True)
    for key in ('ARTIFACT_DIR', 'INCOMING_DIR'):
        app.config[key].mkdir(parents=True, exist_ok=True)

    @contextmanager
    def db(write=False):
        conn = sqlite3.connect(app.config['DATABASE'], timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        try:
            conn.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    with db() as conn:
        conn.executescript(SCHEMA)

    @app.before_request
    def authorize():
        token = app.config['API_TOKEN']
        if token and request.path != '/health':
            if not hmac.compare_digest(request.headers.get('Authorization', '').encode(), f'Bearer {token}'.encode()):
                raise ApiError(401, 'unauthorized', 'A valid bearer token is required')
        # IDs are deliberately small and never become paths or SQL identifiers.
        model_id = (request.view_args or {}).get('model_id')
        if model_id and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}', model_id):
            raise ValueError('Invalid modelId')

    @app.errorhandler(ApiError)
    def api_error(exc):
        return jsonify(error={'code': exc.code, 'message': exc.message}), exc.status

    @app.errorhandler(ValueError)
    def bad_input(exc):
        return jsonify(error={'code': 'bad_request', 'message': str(exc)}), 400

    @app.errorhandler(ArtifactError)
    def artifact_error(exc):
        return jsonify(error={'code': 'artifact_unavailable', 'message': str(exc)}), 503

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return jsonify(error={'code': exc.name.lower().replace(' ', '_'), 'message': exc.description}), exc.code

    @app.errorhandler(Exception)
    def unexpected(exc):
        app.logger.exception('Registry operation failed')
        return jsonify(error={'code': 'internal_error', 'message': 'Registry operation failed'}), 500

    def body():
        data = request.get_json()
        if not isinstance(data, dict):
            raise ValueError('JSON body must be an object')
        return data

    def version(conn, model_id, version_id):
        if not isinstance(version_id, str) or not version_id:
            raise ValueError('versionId is required')
        row = conn.execute('SELECT * FROM versions WHERE modelId=? AND versionId=?',
                           (model_id, version_id)).fetchone()
        if row is None:
            raise ApiError(404, 'not_found', 'Unknown model version')
        return dict(row)

    @app.get('/health')
    def health():
        with db() as conn:
            conn.execute('SELECT 1').fetchone()
        return jsonify(status='ok', service='registry', environment='staging')

    @app.post('/models/<model_id>/versions')
    def register(model_id):
        data = body()
        sha = data.get('commitSha')
        if not isinstance(sha, str) or not re.fullmatch(r'[0-9a-fA-F]{7,40}', sha):
            raise ValueError('commitSha must be a 7 to 40 character Git SHA')
        try:
            commit = subprocess.run(
                ['git', '-C', str(app.config['GIT_REPO']), 'rev-parse', '--verify', f'{sha}^{{commit}}'],
                check=True, capture_output=True, text=True, timeout=5,
            ).stdout.strip()
        except (subprocess.SubprocessError, OSError) as exc:
            raise ValueError('commitSha must identify a commit in REGISTRY_GIT_REPO') from exc
        digest = snapshot(data.get('artifactUri'), app.config['INCOMING_DIR'],
                          app.config['ARTIFACT_DIR'], app.config['MAX_ARTIFACT_BYTES'])
        row = dict(versionId=uuid4().hex, modelId=model_id, commitSha=commit,
                   artifactUri=f'sha256:{digest}', sourceArtifactUri=data['artifactUri'],
                   artifactSha256=digest, createdAt=now())
        with db(write=True) as conn:
            conn.execute('INSERT INTO versions VALUES (:versionId,:modelId,:commitSha,:artifactUri,'
                         ':sourceArtifactUri,:artifactSha256,:createdAt)', row)
        return jsonify(row), 201

    @app.get('/models/<model_id>/versions')
    def versions(model_id):
        with db() as conn:
            rows = conn.execute('SELECT * FROM versions WHERE modelId=? ORDER BY rowid', (model_id,)).fetchall()
        return jsonify(versions=[dict(row) for row in rows])

    @app.get('/models/<model_id>/deployments')
    def deployments(model_id):
        with db() as conn:
            active = conn.execute('SELECT versionId FROM active WHERE modelId=?', (model_id,)).fetchone()
            history = conn.execute('SELECT * FROM deployments WHERE modelId=? ORDER BY rowid', (model_id,)).fetchall()
        return jsonify(activeVersionId=active['versionId'] if active else None,
                       history=[dict(row) for row in history], environment='staging')

    def release(model_id, action):
        data = body()
        failure = None
        with db(write=True) as conn:
            row = version(conn, model_id, data.get('versionId'))
            active = conn.execute('SELECT versionId FROM active WHERE modelId=?', (model_id,)).fetchone()
            if active and active['versionId'] == row['versionId']:
                raise ApiError(409, 'invalid_transition', 'Version is already active')
            if action == 'rollback' and not conn.execute(
                "SELECT 1 FROM deployments WHERE modelId=? AND versionId=? AND status='succeeded'",
                (model_id, row['versionId']),
            ).fetchone():
                raise ApiError(409, 'invalid_transition', 'Rollback requires a previously deployed version')
            attempt = dict(deploymentId=uuid4().hex, modelId=model_id, versionId=row['versionId'],
                           action=action, status='succeeded', createdAt=now(), error=None)
            try:
                bundle = load_bundle(app.config['ARTIFACT_DIR'], row['artifactSha256'])
                predict(bundle, bundle['sampleInput'])
            except (ArtifactError, ValueError) as exc:
                failure = str(exc)
                attempt.update(status='failed', error=failure)
            conn.execute('INSERT INTO deployments VALUES (:deploymentId,:modelId,:versionId,:action,'
                         ':status,:createdAt,:error)', attempt)
            if not failure:
                conn.execute('INSERT INTO active VALUES (?,?) ON CONFLICT(modelId) DO UPDATE '
                             'SET versionId=excluded.versionId', (model_id, row['versionId']))
            attempt['activeVersionId'] = (active['versionId'] if active else None) if failure else row['versionId']
        # Return after commit so failed attempts are retained without altering active state.
        if failure:
            attempt['error'] = {'code': 'deployment_failed', 'message': failure}
            return jsonify(attempt), 503
        return jsonify(attempt), 201

    @app.post('/models/<model_id>/deployments')
    def deploy(model_id):
        return release(model_id, 'deploy')

    @app.post('/models/<model_id>/rollback')
    def rollback(model_id):
        return release(model_id, 'rollback')

    @app.get('/models/<model_id>/schema')
    def schema(model_id):
        with db() as conn:
            active = conn.execute('SELECT versionId FROM active WHERE modelId=?', (model_id,)).fetchone()
            if not active:
                raise ApiError(409, 'no_active_version', 'Deploy a model version first')
            row = version(conn, model_id, active['versionId'])
        bundle = load_bundle(app.config['ARTIFACT_DIR'], row['artifactSha256'])
        return jsonify(versionId=row['versionId'], featureNames=bundle['featureNames'], sampleInput=bundle['sampleInput'])

    @app.get('/models/<model_id>/versions/<version_id>/card')
    def card(model_id, version_id):
        """What a version is: algorithm, settings and test scores, when its bundle records them."""
        with db() as conn:
            row = version(conn, model_id, version_id)
        bundle = load_bundle(app.config['ARTIFACT_DIR'], row['artifactSha256'])
        info = {key: bundle.get(key) for key in ('algorithm', 'hyperparameters', 'testMetrics')}
        # Bundles are trusted but free-form, so make sure what we return is plain JSON.
        return jsonify(versionId=row['versionId'], **json.loads(json.dumps(info, default=str)))

    @app.post('/models/<model_id>/train')
    def train(model_id):
        """Train a new version from settings chosen in the app, register it, and post its test scores.

        It is registered, not deployed: deploying stays a separate, deliberate step.
        """
        data = body()
        algorithm, settings = training.validate(data.get('algorithm'), data.get('hyperparameters') or {})
        source = Path(app.config['TRAINING_DATA'])
        if not source.is_file():
            raise ApiError(503, 'training_data_missing', 'Training data not found: put mammographic_masses.data in data/')
        try:
            commit = subprocess.run(['git', '-C', str(app.config['GIT_REPO']), 'rev-parse', 'HEAD'],
                                    check=True, capture_output=True, text=True, timeout=5).stdout.strip()
        except (subprocess.SubprocessError, OSError) as exc:
            raise ApiError(503, 'git_unavailable', 'Could not read the training code commit') from exc
        bundle = training.train(source, algorithm, settings)
        name = f'trained-{uuid4().hex}.joblib'
        path = app.config['INCOMING_DIR'] / name
        joblib.dump(bundle, path)
        try:
            digest = snapshot(f'artifact:///{name}', app.config['INCOMING_DIR'],
                              app.config['ARTIFACT_DIR'], app.config['MAX_ARTIFACT_BYTES'])
        finally:
            path.unlink(missing_ok=True)
        row = dict(versionId=uuid4().hex, modelId=model_id, commitSha=commit, artifactUri=f'sha256:{digest}',
                   sourceArtifactUri=f"trained in app: {bundle['algorithm'].replace(', trained in app', '')}",
                   artifactSha256=digest, createdAt=now())
        with db(write=True) as conn:
            conn.execute('INSERT INTO versions VALUES (:versionId,:modelId,:commitSha,:artifactUri,'
                         ':sourceArtifactUri,:artifactSha256,:createdAt)', row)
        for metric, value in bundle['testMetrics'].items():
            try:
                record_metric(app.config['MONITORING_URL'], model_id, row['versionId'], metric, value, row['createdAt'])
            except Exception:
                app.logger.warning('Test score delivery failed; the version is still registered')
        return jsonify({**row, 'algorithm': bundle['algorithm'], 'hyperparameters': settings,
                        'testMetrics': bundle['testMetrics']}), 201

    @app.post('/models/<model_id>/predict')
    def inference(model_id):
        started = time.perf_counter()
        data = body()
        with db() as conn:
            active = conn.execute('SELECT versionId FROM active WHERE modelId=?', (model_id,)).fetchone()
            if not active:
                raise ApiError(409, 'no_active_version', 'Deploy a model version before requesting predictions')
            row = version(conn, model_id, active['versionId'])
        bundle = load_bundle(app.config['ARTIFACT_DIR'], row['artifactSha256'])
        result = predict(bundle, data.get('instances'))
        try:
            record_latency(app.config['MONITORING_URL'], model_id, row['versionId'],
                           (time.perf_counter() - started) * 1000, now())
        except Exception:
            app.logger.warning('Latency metric delivery failed; prediction remains available')
        return jsonify(modelId=model_id, versionId=row['versionId'], commitSha=row['commitSha'], **result)

    return app
