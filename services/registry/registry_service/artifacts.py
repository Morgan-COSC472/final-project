"""Trusted, local joblib bundles. Never load artifacts supplied by strangers."""
import hashlib
import io
import math
import os
import tempfile
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

import joblib
import numpy as np
import pandas as pd


class ArtifactError(Exception):
    pass


def source_path(uri, root):
    if not isinstance(uri, str) or not uri.strip():
        raise ValueError('artifactUri is required')
    parsed = urlparse(uri)
    if parsed.scheme == 'artifact':
        if parsed.netloc:
            raise ValueError('Use artifact:///filename.joblib')
        path = root / unquote(parsed.path).lstrip('/')
    elif parsed.scheme == 'file':
        if parsed.netloc:
            raise ValueError('Remote file URIs are not supported')
        path = Path(unquote(parsed.path))
    elif not parsed.scheme:
        path = Path(uri)
        if not path.is_absolute():
            path = root / path
    else:
        raise ValueError('Only local artifact:/// and file:/// URIs are supported')
    path = path.resolve()
    if not path.is_relative_to(root) or path.suffix != '.joblib':
        raise ValueError('Artifact must be a .joblib file inside REGISTRY_INCOMING_DIR')
    if not path.is_file():
        raise ValueError('Artifact file does not exist')
    return path


def snapshot(uri, incoming, storage, limit):
    path = source_path(uri, incoming)
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError('Artifact is empty or exceeds the artifact size limit')
    digest = hashlib.sha256(data).hexdigest()
    target = storage / f'{digest}.joblib'
    # Publish a complete file atomically; concurrent registration cannot see a partial copy.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=storage, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, target)
        except FileExistsError:
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ArtifactError('Stored artifact failed its integrity check')
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return digest


def load_bundle(storage, digest):
    if not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ArtifactError('Invalid artifact checksum')
    try:
        data = (storage / f'{digest}.joblib').read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ArtifactError('Stored artifact failed its integrity check')
        bundle = joblib.load(io.BytesIO(data))
        if not isinstance(bundle, dict) or not callable(getattr(bundle.get('model'), 'predict', None)):
            raise ArtifactError('Bundle needs a fitted model with predict()')
        names = bundle.get('featureNames')
        if (not isinstance(names, list) or not names
                or any(not isinstance(n, str) or not n for n in names)
                or len(set(names)) != len(names)):
            raise ArtifactError('Bundle needs unique featureNames')
        if 'sampleInput' not in bundle:
            raise ArtifactError('Bundle needs sampleInput for deployment validation')
        return bundle
    except ArtifactError:
        raise
    except Exception as exc:
        raise ArtifactError('Artifact could not be loaded; check file and dependency versions') from exc


def predict(bundle, instances):
    names = bundle['featureNames']
    if not isinstance(instances, list) or not 1 <= len(instances) <= 1000:
        raise ValueError('instances must contain 1 to 1000 rows')
    if all(isinstance(row, dict) for row in instances):
        if any(set(row) != set(names) for row in instances):
            raise ValueError('Each row must contain exactly the model feature names')
        rows = [[row[n] for n in names] for row in instances]
    elif all(isinstance(row, list) and len(row) == len(names) for row in instances):
        rows = instances
    else:
        raise ValueError('Each row must be a feature object or an array in featureNames order')
    for row in rows:
        for value in row:
            try:
                valid = (not isinstance(value, bool) and isinstance(value, (int, float))
                         and math.isfinite(value))
            except (OverflowError, TypeError):
                valid = False
            if not valid:
                raise ValueError('Feature values must be finite numbers')
    frame = pd.DataFrame(rows, columns=names)
    try:
        model = bundle['model']
        result = {'predictions': np.asarray(model.predict(frame)).tolist()}
        if callable(getattr(model, 'predict_proba', None)):
            result['probabilities'] = np.asarray(model.predict_proba(frame)).tolist()
            result['classes'] = np.asarray(model.classes_).tolist()
        import json
        json.dumps(result, allow_nan=False)
        if len(result['predictions']) != len(rows):
            raise RuntimeError('Wrong prediction count')
        return result
    except Exception as exc:
        raise ArtifactError('Model prediction failed; check the exported pipeline') from exc
