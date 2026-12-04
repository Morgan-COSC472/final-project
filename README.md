# MLFlow Automation Assistant (MLAA)

MLAA brings a workflow board, model registry, prediction serving, release history, monitoring, and an assistant into one React workspace. Flask services use a shared JSON contract. The team's frontend, registry, and monitoring/insights branches are connected here.

## Demo

![MLAA real-model walkthrough showing the model comparison, a prediction from the tuned XGBoost model, a rollback and prediction from the baseline model, monitored accuracy, and a local assistant summary](docs/demo/real-model-walkthrough.gif)

The 27-second walkthrough was captured from a local `--real` run. It compares three trained models, deploys tuned XGBoost, runs a sample prediction, then rolls back to baseline XGBoost and repeats the prediction. It also shows the measured test accuracy in Monitoring and the assistant's local metrics summary, which runs without an OpenAI key.

## Run the complete app locally

Install Python **3.12**, Node.js **22+**, and Git. From the repository root:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cd frontend
npm ci
cd ..
python infra/dev.py --real
```

Open **http://127.0.0.1:5173**. On Windows, activate with `.venv\Scripts\activate`. Ctrl+C stops the stack. The launcher starts the registry, monitoring, and insights services, waits for health checks, trains/registers three real models, posts measured test scores, and starts the frontend with real API calls. The first run includes a small cross-validation search. Generated models and databases are ignored by Git and persist between runs.

### Three ways to run or view the project

| Mode | Command / location | What actually runs |
| --- | --- | --- |
| Real local app | `python infra/dev.py --real` | SVM, baseline XGBoost, and CV-tuned XGBoost trained on the bundled UCI dataset; real predictions, training, comparisons, deployment/rollback, metrics, and optional OpenAI. |
| Synthetic integration demo | `python infra/dev.py --demo` | Real Flask services with synthetic fitted classifiers and synthetic chart fixtures; a labeled local assistant summary. No API key or paid provider call. |
| Local static preview | Locally built frontend with explicit mock mode | Static React UI with simulated releases/charts/assistant output. Training and model inference are disabled. This does **not** host Flask or OpenAI. |

The project stays private, and no public deployment is configured. A local static preview uses simulated releases, which reset on refresh; workflow-board tasks stay in that browser's storage. Use the full local app for actual model training and inference.

## Models and data

The bundled [UCI Mammographic Mass dataset](data/README.md) has 961 rows and five features: BI-RADS, Age, Shape, Margin, and Density. To match the team's notebook subset, cleaning removes exact duplicates, treats the BI-RADS value 55 as missing, and excludes feature-identical rows with conflicting labels. This leaves 595 curated cases, split into 476 training and 119 held-out test cases with a fixed stratified split.

**Imputation and scaling fit only on training data.** The same preprocessing is inside each cross-validation fold and is saved with the model. This corrects the notebook's full-dataset imputation while preserving its curated subset and fixed split. This selected research subset is not a clinical validation dataset.

With the pinned dependencies, the verified run produced:

| Version | Model | Test accuracy | Test recall | Test F1 |
| --- | --- | --- | --- | --- |
| 1 | SVM, RBF kernel | 77.31% | 61.82% | 71.58% |
| 2 | Baseline XGBoost | 79.83% | 67.27% | 75.51% |
| 3 | XGBoost tuned with five-fold training-set CV using F2 | 78.99% | 74.55% | 76.64% |

Version 2 is initially live; Version 1 is available for rollback, and Version 3 is registered for comparison. Version 3 improves recall on this split at the cost of some accuracy/precision; it is not automatically deployed. Repeatedly choosing settings after viewing these test scores can overfit the test set, so use fresh evaluation data for final performance claims. Model outputs are a class-project demonstration, not medical advice or a diagnostic tool.

## Walkthrough

1. **Model Registry:** see readable version names, training settings, and side-by-side measured scores. Use **Train a new version** to choose SVM/XGBoost settings. Training registers a scored artifact without deploying it.
2. **Deployments:** make a version live and enter feature values in **Try the live model**. Results identify the serving version and show estimated class probabilities.
3. **Rollback:** switch to a version deployed earlier and predict again. The active pointer and audited release history update together.
4. **Monitoring & Insights:** choose accuracy, recall, precision, F1, ROC-AUC, or measured response time. D3 charts refresh every ten seconds. A single evaluation score appears as one point; it is not fabricated into a trend.
5. **Assistant:** ask a question and optionally add model settings or sanitized errors. Six or more historical buckets permit an exploratory next-bucket forecast. One test evaluation does not provide a forecast history.
6. **Workflow Board:** add, move, and reorder tasks; reload to verify browser persistence.

To rebuild the three team artifacts directly:

```sh
python services/registry/scripts/train_team_models.py
```

The local launcher sets the OpenMP library path on macOS. When running the training script directly on macOS, use the OpenMP setup described in the [registry guide](services/registry/README.md).

## OpenAI setup

Put your own key in the ignored **repository-root `.env`**:

```env
OPENAI_API_KEY=your-own-key
OPENAI_MODEL=gpt-4o-mini
```

Then run `python infra/dev.py --real`. Without a key, real mode explicitly uses a local metrics summary; it does not pretend to call OpenAI. To force the no-billing summary even when a key exists, set `INSIGHTS_MODE=demo`. Demo/preview modes do not call a paid provider. Automated tests verify the OpenAI protocol through a local stub; actual provider responses still require live-key verification.

Never put keys in `.env.example`, frontend variables, GitHub Pages, or commits. A key-looking value was found in an earlier example-file commit and removed in later commits: if it was genuine, revoke it. Removing a value from the current file does not revoke it or remove it from history.

## Local preview and publication status

Public publication is disabled at the user's request. No public preview repository or website was created. The source repository's current plan also does not support GitHub Pages for private repositories. Pages could only serve a static frontend, not the Flask services.

The private static-preview check builds and tests simulated frontend assets without deploying a site. For a local frontend-only preview, set `VITE_USE_MOCKS=true` when building. For the complete working project, use `python infra/dev.py --real`.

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
python -m pytest tests/e2e/test_browser.py -q
SELENIUM_BROWSER=firefox python -m pytest tests/e2e/test_browser.py -q
# With a --real stack running:
MLAA_REAL_URL=http://127.0.0.1:5173 python -m pytest tests/e2e/test_real_models.py -q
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
