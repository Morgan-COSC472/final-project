# MLFlow Automation Assistant (MLAA)

MLAA brings a workflow board, model registry, prediction serving, release history, monitoring, and an assistant into one React workspace. Flask services use a shared JSON contract. The team's frontend, registry, and monitoring/insights branches are connected here.

## Run the complete app

Install Python **3.12**, Node.js **22+**, and Git. From the repository root:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cd frontend
npm ci
cd ..
python infra/dev.py --demo
```

Open **http://127.0.0.1:5173**. On Windows, activate with `.venv\Scripts\activate` instead. Ctrl+C stops the stack. The launcher starts the three APIs, waits for health checks, creates two synthetic model artifacts, registers/deploys them, seeds version-matched sample metrics, and starts Vite with real API calls. It handles the local macOS OpenMP path for XGBoost.

**Use the team's real models** (trained from `data/mammographic_masses.data` with the notebook's steps) instead of the synthetic demo:

```sh
python infra/dev.py --real
```

This trains the SVM and XGBoost, registers them as Version 1 and Version 2, makes XGBoost live, and adds Version 3: XGBoost tuned on the training set (5-fold grid search scored by F2, which weights catching cancers) and left undeployed so you can compare it first. It posts each version's real test-set scores (accuracy, precision, recall, F1, ROC-AUC) to monitoring. Response time is recorded on every prediction. Without an `OPENAI_API_KEY` the assistant gives a local summary of those scores. Real and demo models use different model IDs, so their data never mixes.

In the app, **Model Registry → Train a new version** lets anyone pick SVM or XGBoost, adjust a few settings with plain-English hints, and train a new version in seconds. **Compare versions** (Registry and Deployments pages) shows every version's test scores side by side with the best highlighted, so you can decide what to deploy.

**Demo data is synthetic.** It uses the notebook's mammographic feature names but is not a medical prediction system. The demo assistant calculates a local summary and exploratory forecast of stored metrics and clearly says no OpenAI request was made. This mode needs no API key and does not call a paid service.

## Demo walkthrough

1. Open **Model Registry** to see two Git-linked versions. To add another, use `git rev-parse HEAD` and artifact URI `artifact:///demo-v1.joblib`.
2. Open **Deployments**, deploy a version, and use **Try the active model**. The response names the version used. Prediction latency is recorded against that version.
3. Roll back to an earlier deployed version and predict again. Release history and the active version update together.
4. Open **Monitoring & Insights**. Choose a version and accuracy/latency to view the D3 chart. Charts refresh every ten seconds. Ask a question to see evidence from that version's metrics.
5. Move or reorder a workflow card and reload. The board saves in the browser.

## Real models and OpenAI

See the [registry export guide](services/registry/README.md) to export the notebook's fitted SVM + scaler or XGBoost model. Keep training/serving dependency versions identical. Artifacts are trusted local joblib bundles; only a trusted training process should write them. Registration checks that the commit exists, snapshots artifact bytes under a SHA-256 address, and validates a sample prediction before deployment. Actual evaluation metrics should be submitted to the monitoring API; predictions alone cannot measure accuracy.

For live AI, copy `.env.example` to `.env`, set `OPENAI_API_KEY` and optionally `OPENAI_MODEL`, then run **without `--demo`**:

```sh
python infra/dev.py
```

The real assistant reads monitoring summaries and calls OpenAI. Missing metrics yield an insufficient-data response; a missing key/provider outage returns an explicit 503. API secrets stay on the backend. Live OpenAI was tested through a local protocol stub, not a paid production request. New/empty installations need model registration/deployment and metrics before insights have context.

## Architecture and integration

| Component | Port | Responsibility |
| --- | --- | --- |
| React + Tailwind + D3 | 5173 | Board, registry, deployments, predictions, chart, assistant |
| Flask registry | 5001 | Git metadata, immutable artifacts, active serving, deployment and rollback |
| Flask monitoring | 5002 | Metric ingestion, persistent SQLite storage, filtered time buckets |
| Flask insights | 5003 | Reads monitoring API and generates an OpenAI response or explicit demo summary |

Vite proxies `/api/registry`, `/api/monitoring`, and `/api/insights` to the services. Mock mode is off by default; it is available only when explicitly setting `VITE_USE_MOCKS=true`. Do not mix mock releases with live metrics. See [the shared contract](docs/api-contract.md).

Data persists locally in `services/registry/var` and `services/monitoring/var`. Generated models, databases, secrets, node_modules, and virtual environments are ignored by Git. Demo seeding reuses matching versions and avoids duplicate sample metrics when restarting the same commit. Demo metric fixtures are version-tagged synthetic values, not clinical evaluation results.

## Checks

```sh
python infra/check.py
cd frontend
npm run build
cd ..
# With a disposable --demo stack already running:
python -m pytest tests/e2e -q
SELENIUM_BROWSER=firefox python -m pytest tests/e2e -q
```

The backend check runs each service's tests separately, then real cross-service HTTP tests with a local OpenAI stub. Selenium covers registration, deployment, prediction, rollback, chart, insights, board persistence, and mobile/desktop overflow. Install the chosen browser; Selenium Manager supplies its driver. GitHub Actions runs backend checks and Chrome/Firefox browser jobs.

## Team handoff and hosting

- [Registry/serving](services/registry/README.md), [monitoring](services/monitoring/README.md), [insights](services/insights/README.md)
- [Local orchestration and environment options](infra/README.md)
- [Browser testing](tests/e2e/README.md), [team workflow](docs/team-workflow.md)

This is an integrated local development/demo app. AWS/GCP deployment is not configured in the submitted branches. Cloud hosting still needs persistent storage, TLS, authentication, runtime configuration, and a deployment target; do not expose the Flask development servers publicly. Registry deployment means activating an artifact in the staging predictor, not creating cloud infrastructure.

## Alignment with the seven project requirements

| # | Requirement | Implementation and evidence | Remaining limits |
| --- | --- | --- | --- |
| 1 | REST microservices and OpenAI/NLP | Three separate Flask APIs, React API client, and backend OpenAI client. Service and HTTP integration tests exercise the contracts. | Live OpenAI needs a backend API key; automated tests use a local provider stub. Demo mode is explicitly non-AI. |
| 2 | Selenium testing and deployment workflows | Selenium registers a fitted artifact, deploys it, predicts, rolls back, and verifies the served version. The CI matrix covers Chrome/Firefox on Linux/macOS. | This verifies application model releases; cloud rollout testing awaits a cloud target. |
| 3 | React, Tailwind, responsive drag-and-drop UI | Workflow board supports stage changes and reordering with browser persistence. Registry, releases, prediction form, and dashboard use React/Tailwind; mobile/desktop behavior is tested. | The board is local to each browser, not a shared multi-user task database. |
| 4 | Git-linked model versioning and rollback | Registry verifies commits in the checkout, records full SHAs and immutable artifact checksums, and audits deployment/rollback. | Trustworthy build provenance still depends on the training process supplying the right commit. |
| 5 | Predictive analytics, tuning, optimization and debugging with OpenAI | A bounded next-bucket linear forecast is supplied to OpenAI with metric evidence and optional algorithm, hyperparameters, dataset information, and sanitized errors. The prompt requests validation-driven tuning, measured optimization tradeoffs, and error-debugging checks. UI and API expose these fields. | The forecast needs at least six buckets and is exploratory, not backtested. Real provider responses require live-key verification; no claimed accuracy improvement is inferred from fixtures. |
| 6 | Real-time monitoring and D3 | Version-filtered metrics are aggregated by the API, persisted in SQLite, and plotted by D3 with ten-second refresh. Serving records measured latency. | Accuracy must come from labeled evaluation metrics; sample accuracy data is synthetic. Updates use polling rather than streaming. |
| 7 | AWS/GCP, CI/CD, scalability and reliability | GitHub Actions builds the app and runs service/browser integration checks. Durable local state, release validation and failed-deployment protection are implemented. | Cloud deployment is **deferred at the user's request**. Cloud CD, load balancing, shared storage, high availability, and enterprise-scale validation are not implemented. |

The project implements the functional work in requirements 1–6, with the live-provider and scope limits above. Requirement 7 is not complete while cloud deployment is deferred. Do not describe the current single-host SQLite/local-artifact architecture as enterprise-scale.

### Assistant tuning and debugging context

Expand **Model settings and sanitized errors** in the assistant. For example:

```json
{
  "algorithm": "SVM",
  "hyperparameters": {"C": 1.0, "kernel": "rbf"},
  "datasetInfo": "Five numeric features; class imbalance is being evaluated.",
  "errors": ["Expected 5 input features, received 4"]
}
```

These are engineer-supplied details, not automatically inferred training settings. In OpenAI mode, they accompany the version's measured metrics and exploratory forecasts. Forecasts use the latest 6–24 time buckets and predict one median bucket interval ahead; the residual standard deviation describes fit variation, not a confidence interval. The backend computes the numeric forecast, and OpenAI interprets it alongside the question/context. Sparse histories return no numeric forecast.
