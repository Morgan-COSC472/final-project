# Model registry and serving (owner 2)

Flask service for Git-linked model versions, prediction serving, deployment, and rollback. Runs on **port 5001**, matching the React app's Vite proxy. The existing registry and deployment pages can use this service without payload changes.

## Start locally

Use Python **3.10–3.12**. From this directory (`services/registry`):

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/create_demo_artifacts.py
python -m flask --app registry_service:create_app run --host 127.0.0.1 --port 5001
```

On macOS, XGBoost also needs OpenMP (`brew install libomp` if you use Homebrew). Alternatively, this pinned scikit-learn wheel includes a local OpenMP library. Before starting the service or running tests on this Mac, use:

```sh
export DYLD_FALLBACK_LIBRARY_PATH="$PWD/.venv/lib/python3.12/site-packages/sklearn/.dylibs${DYLD_FALLBACK_LIBRARY_PATH:+:$DYLD_FALLBACK_LIBRARY_PATH}"
```

Use the matching Python version in that path if you choose another interpreter. On Debian/Ubuntu, install `libgomp1` if XGBoost reports a missing OpenMP runtime. The SVM demo does not require XGBoost.

In another terminal in this directory, run the complete HTTP demo:

```sh
.venv/bin/python scripts/demo_lifecycle.py
```

The demo creates two versions, deploys each, requests predictions, rolls back to the first, and checks that its original prediction response is restored. Fixtures use synthetic data with the notebook's five feature names; they are infrastructure test models, not trained medical models. Re-running creates new immutable version records and release history.

For the frontend, copy `frontend/.env.example` to `frontend/.env`, set `VITE_USE_MOCKS=false` and `VITE_MODEL_ID=mammographic-demo`, then start Vite as described in its README. Monitoring and insights still need their own services; this work implements only the registry/serving slice. For registration, enter a real commit SHA (`git rev-parse HEAD`) and `artifact:///demo-v1.joblib`. S3 references in the frontend mock examples are **not** supported by this local implementation.

## Routes

All routes return JSON; identifiers are opaque strings. Only staging is supported.

| Method | Route | Body / result |
| --- | --- | --- |
| GET | `/health` | Service health (does not require a deployed model) |
| POST | `/models/{modelId}/versions` | `{ "commitSha": "<real Git SHA>", "artifactUri": "artifact:///demo-v1.joblib" }`; returns version metadata, 201 |
| GET | `/models/{modelId}/versions` | `{ "versions": [...] }` |
| POST | `/models/{modelId}/deployments` | `{ "versionId": "..." }`; deployment receipt, 201 |
| GET | `/models/{modelId}/deployments` | `{ "activeVersionId": "...", "history": [...], "environment": "staging" }` |
| POST | `/models/{modelId}/rollback` | `{ "versionId": "<previously deployed version>" }`; receipt, 201 |
| POST | `/models/{modelId}/predict` | `{ "instances": [[4,55,3,4,2]] }`; active version's predictions |
| POST | `/models/{modelId}/train` | `{ "algorithm": "svm" \| "xgboost", "hyperparameters": {...} }`; trains on `data/mammographic_masses.data`, registers (does not deploy) the new version, posts its test scores to monitoring, 201 |
| GET | `/models/{modelId}/versions/{versionId}/card` | `{ "algorithm", "hyperparameters", "testMetrics" }` recorded in the version's bundle, or nulls |

`/train` accepts only fixed settings, checked in `registry_service/training.py`: SVM `C` (0.01–100), `kernel` (`rbf`, `linear`), `class_weight` (`none`, `balanced`); XGBoost `n_estimators` (10–1000), `max_depth` (1–10), `learning_rate` (0.01–1), `scale_pos_weight` (0.5–5). It repeats the notebook's cleaning and 80/20 split, so every version is scored on the same 119 test cases. No model file is uploaded: the server trains with its own code. Set `REGISTRY_TRAINING_DATA` to use another copy of the dataset.

Prediction also accepts objects keyed by feature names, in any key order:

```sh
curl -X POST http://127.0.0.1:5001/models/mammographic-demo/predict \
  -H 'Content-Type: application/json' \
  -d '{"instances":[{"BI-RADS":4,"Age":55,"Shape":3,"Margin":4,"Density":2}]}'
```

The response includes `modelId`, `versionId`, `commitSha`, and `predictions`. Classifiers exposing `predict_proba` also return `probabilities` and `classes` in matching column order. Predictions always use the active version; clients cannot override it. Each response identifies the version used, including requests that overlap a deployment. Feature arrays follow the artifact's `featureNames` order. The first version supports numeric features only, 1–1000 rows per request, exact feature keys, and finite numbers; impute missing values before making a request. No target label is included in features.

Errors use `{"error":{"code":"...","message":"..."}}`: 400 bad input, 401 invalid configured token, 404 unknown version, 409 already active/invalid rollback/no active version, 413 oversized HTTP body, 503 unavailable/corrupt artifact or failed deployment. A failed deployment response also includes its deployment ID, status, and unchanged `activeVersionId`. An unknown model's list endpoints return empty lists and a null active pointer so the UI can register its first version.

## Export the team's actual trained model

Save a **trusted joblib dictionary** with these three fields:

```python
import joblib

feature_names = ['BI-RADS', 'Age', 'Shape', 'Margin', 'Density']
joblib.dump({
    'model': fitted_pipeline,
    'featureNames': feature_names,
    'sampleInput': [[4, 55, 3, 4, 2]],
}, 'mammographic-svm.joblib')
```

`model` must expose `predict()` and include every transformation used for training. For the existing notebook's already-fitted SVM, combine its fitted objects **without retraining**:

```python
from sklearn.pipeline import Pipeline
fitted_pipeline = Pipeline([
    ('scaler', scaler),
    ('classifier', svm_model_cleaned),
])
```

For its XGBoost model, `fitted_pipeline = xgb_model_cleaned` is sufficient because it was trained on the unscaled feature DataFrame. Keep feature order identical to training and export the fitted preprocessing too if the training process changes. The API supplies a DataFrame with the stored names. Use the **same dependency versions as training**; the checked-in requirements reproduce the synthetic demo, not an unknown Colab environment. Test the actual exported bundle in this service before integrating it.

Copy the export into `incoming/` and register `artifact:///mammographic-svm.joblib` with the Git commit for the training code. Registration resolves abbreviated SHAs to a full commit in `REGISTRY_GIT_REPO`. This records provenance provided by the caller; it does not prove that the artifact was actually built by that commit. Commit training code before exporting, and record versions of training dependencies alongside the artifact.

## Storage and release behavior

- Registration copies artifact bytes into `var/artifacts/{sha256}.joblib`. Stored `artifactUri` is `sha256:<digest>`; `sourceArtifactUri` preserves the submitted reference. Source files can change or be removed without altering registered versions. Files are checked against their hash before loading.
- `var/registry.sqlite3` persists versions, the active pointer, and ordered audit history. The process can restart without losing releases. No model binaries or database files are committed to Git.
- Deployment loads the immutable bundle and performs a real prediction with `sampleInput`. Only then does it update the active pointer. A load/prediction failure is recorded with `status=failed`, and the previous version stays active. Invalid requests (unknown version, already active, never deployed rollback target) return an error without a deployment attempt.
- Rollback is a new audited release to a version with a successful prior deployment for **the same model**. It revalidates the artifact; failed or never-deployed versions are not rollback targets.
- SQLite write transactions serialize releases across threads/workers. Version IDs are UUIDs. Prediction requests read a single active version and load that snapshot; no stale in-memory active-version cache exists. This intentionally reloads the bundle per request, trading throughput for a simple, consistent course-project implementation.
- Artifacts are local filesystem files under a configured trusted incoming directory; paths and symlinks escaping that directory are rejected. HTTP/S3 downloads, arbitrary uploads, distributed model servers, and cloud rollout orchestration are not implemented. Deploy here means activating the in-process staging predictor, not provisioning cloud resources.

## Configuration and deployment handoff

Environment variables (export in the shell; `.env` is not loaded automatically):

| Variable | Default | Purpose |
| --- | --- | --- |
| `REGISTRY_DATA_DIR` | `services/registry/var` | Persistent SQLite and immutable artifacts |
| `REGISTRY_INCOMING_DIR` | `services/registry/incoming` | Trusted local exports |
| `REGISTRY_GIT_REPO` | Repository root | Commit verification repository |
| `REGISTRY_API_TOKEN` | unset | Optional bearer token on every route except health |

Run a WSGI server for the integration owner's deployment:

```sh
python -m gunicorn --bind 127.0.0.1:5001 --workers 2 --timeout 60 'registry_service:create_app()'
```

Mount a persistent writable volume for `REGISTRY_DATA_DIR`, mount trusted exports, and supply the Git checkout to validate SHAs. SQLite is for one host with a shared local disk, not multiple cloud replicas or network filesystems. Place behind a TLS/authenticated gateway before network exposure. When `REGISTRY_API_TOKEN` is set, API callers must send `Authorization: Bearer <token>`; the current frontend does not attach a token, so use a gateway for browser authentication rather than embedding a secret in React. Local Vite integration uses its existing same-origin proxy (no CORS changes needed).

**Trust boundary:** joblib deserialization can execute Python code. Only the team's trusted training process should write to the incoming and stored artifact directories. A checksum protects integrity, not trustworthiness. Do not accept public model uploads. See [scikit-learn's model persistence documentation](https://scikit-learn.org/stable/model_persistence.html).

## Tests

```sh
python -m pytest tests -q
```

Tests use temporary Git repositories, fitted models, and isolated SQLite state. They cover real prediction changes, rollback, persistence after restart, failed deployment audit/state preservation, immutable snapshots, corrupt artifacts, invalid paths/symlinks, model isolation, validation, optional auth, size limits, and concurrent releases. The HTTP demo gives owners 1 and 5 a two-version fixture and integration command. Selenium/browser testing and cloud CI/CD remain with owner 5.
