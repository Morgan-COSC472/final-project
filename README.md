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

**Demo data is synthetic.** It uses the notebook's mammographic feature names but is not a medical prediction system. The demo assistant calculates a local summary of stored metrics and clearly says no OpenAI request was made. This mode needs no API key and does not call a paid service.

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
