# Draft API contract

All routes use JSON and are relative to the owning service. IDs are opaque strings and timestamps use UTC ISO 8601. Start with one deployment environment, staging.

| Service | Route | Request or result |
| --- | --- | --- |
| Registry | `POST /models/{modelId}/versions` | Accepts `commitSha` and `artifactUri`. Returns the new `versionId`. |
| Registry | `GET /models/{modelId}/versions` | Returns version IDs, Git SHAs, artifact URIs, and creation timestamps. |
| Registry | `POST /models/{modelId}/deployments` | Accepts `versionId`. Returns deployment ID, status, and active version. |
| Registry | `POST /models/{modelId}/rollback` | Accepts a previously deployed `versionId` and returns the same deployment fields. |
| Registry | `GET /models/{modelId}/deployments` | Returns active version and release history. |
| Monitoring | `POST /metrics` | Accepts `modelId`, `versionId`, `name`, `value`, and `timestamp`. |
| Monitoring | `GET /models/{modelId}/metrics` | Filters by `versionId`, `name`, `from`, and `to`. Returns buckets with `timestamp`, `mean`, and `count`. |
| Insights | `POST /insights` | Accepts `modelId`, `versionId`, and `question`. Returns `answer`, `evidence`, and `recommendations`. |

Use a shared error shape of `{"error":{"code":"...","message":"..."}}`. Return 400 for malformed input, 404 for unknown resources, 409 for invalid release state transitions, and 503 if an upstream dependency is unavailable. Record deployment attempts in release history and update the active version only after a successful deployment. Keep model artifacts in artifact storage and record their immutable references alongside Git metadata. Insights should cite the metrics they used and indicate when there is insufficient historical data for a forecast or recommendation.

## Registry implementation (owner 2)

The registry service is implemented on port 5001. See [its startup and model export guide](../services/registry/README.md).

- New `GET /health` and `POST /models/{modelId}/predict` routes. Predict accepts `{"instances":[[4,55,3,4,2]]}` or feature objects and returns `modelId`, `versionId`, `commitSha`, `predictions`, and optional `probabilities`/`classes` from the active artifact.
- Version creation returns 201 with metadata. `commitSha` must resolve to an actual commit in the configured Git checkout. The full SHA is stored. `artifactUri` accepts trusted local `.joblib` exports under the configured incoming directory, such as `artifact:///demo-v1.joblib`; registration snapshots bytes into SHA-256-addressed storage. Returned `artifactUri` is `sha256:<digest>`; `sourceArtifactUri` and `artifactSha256` are additional metadata. S3/HTTP artifact URIs are not yet implemented.
- Version lists use `{"versions":[...]}`. Deployment lists keep `activeVersionId` and `history`; `environment` is staging. Deploy/rollback return 201 on success; receipts retain `deploymentId`, `status`, and `activeVersionId`, plus `versionId`, `action`, and timestamps. IDs are opaque; do not assume `v1`/`v2` numbering.
- Deployment validates the bundle with a real sample prediction before committing the active pointer. Artifact failures return 503, leave the previous version active, and record a failed attempt. Invalid transitions return 409 without adding an attempted release. Rollback requires a successful prior release of the same model/version.
- `REGISTRY_API_TOKEN`, if configured, requires a bearer token except for health. Additional errors: 401 for invalid token and 413 for a body over 1 MiB. Predictions accept at most 1000 rows of finite numeric values and exact stored feature names. The current React client uses the token-free local Vite proxy; external hosting needs gateway authentication.

## Integrated application

- `GET /models/{modelId}/schema` (registry) returns the active version's `versionId`, `featureNames`, and `sampleInput`; 409 if no version is active. The UI uses it to build the prediction form.
- When `MONITORING_URL` is configured, successful predictions post best-effort `latency_ms` metrics tagged with the **served** version ID. Monitoring failure does not fail predictions. Latency covers artifact loading and inference, not telemetry delivery.
- Monitoring persists metrics in SQLite at `MONITORING_DATABASE`. NaN/infinite/oversized numeric values are rejected. Lists/filters remain compatible with the original contract.
- Demo seeding maps the sample metric fixtures to registry-generated version UUIDs; it does not assume `v1`/`v2` IDs. Prediction accuracy requires labeled evaluation measurements; only latency is automatic.
- `INSIGHTS_MODE=demo` explicitly selects a local summary with `mode: "demo"`; all other modes use OpenAI. The launcher uses this only with `--demo` and labels the frontend. The local summary reads the same monitoring API as the OpenAI path.

## Predictive analytics and model context

`POST /insights` additionally accepts optional `modelContext`:

```json
{"modelId":"mammographic-demo","versionId":"<registry UUID>","question":"How should I tune C and investigate this input error?","modelContext":{"algorithm":"SVM","hyperparameters":{"C":1.0},"errors":["Expected 5 input features, received 4"]}}
```

Allowed context fields: `algorithm` (100 characters), `datasetInfo` (2000 characters), `hyperparameters` (up to 30 scalar settings, finite numbers), and `errors` (up to 10 sanitized strings of 2000 characters). Questions are capped at 4000 characters. Invalid context is rejected with 400 before any provider call.

Responses now include `forecasts`, computed from the version's metric buckets independently of provider output. Each forecast includes `metric`, `predictedMean`, `forecastTimestamp`, `horizonSeconds`, `observations`, `slopePerHour`, `residualStdDev`, `method`, and `limitations`. Linear least-squares extrapolation needs at least six buckets and uses at most the latest 24; its horizon is one median bucket interval. It is not backtested and does not establish causality. Accuracy-like rates are bounded to [0,1] and latency to nonnegative values. Empty/sparse history yields an empty forecast list. Summaries weight their overall mean by each bucket's measurement count.

In live mode, metric summaries, forecasts, and explicit model context are sent to OpenAI for interpretation, tuning experiments, performance tradeoffs and error-debugging checks. Numeric forecasts returned to clients are the backend's computed values, not provider-generated numbers. Demo mode includes the same forecasts and a labeled local summary, without calling OpenAI.

## Real training and comparison

- `POST /models/{modelId}/train` accepts `algorithm` (`svm` or `xgboost`) and bounded `hyperparameters`. It trains using the bundled curated UCI split, packages training-only preprocessing, registers an immutable artifact with the current Git SHA, and returns `testMetrics` without changing the active version.
- `GET /models/{modelId}/versions/{versionId}/card` returns recorded algorithm, hyperparameters, and test metrics when present. The UI uses these cards to compare versions.
- Real model mode uses `mammographic-masses`; synthetic mode uses `mammographic-demo`. Evaluation scores are one-time held-out measurements, while latency is recorded per prediction. Repeated tuning after inspecting test scores needs independent evaluation before generalization claims.
