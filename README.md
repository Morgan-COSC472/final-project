# MLFlow Automation Assistant (MLAA)

MLAA is a course project for machine learning engineers who need to track model versions, deploy and roll them back, and investigate performance in one workspace. The planned interface combines a workflow board, model history, a monitoring dashboard, and an AI assistant that uses model metrics and sanitized logs to explain anomalies and suggest experiments.

The React frontend and Flask registry/serving service are implemented. Monitoring, insights, and cloud delivery remain separate team workstreams. See the registry quick start below and the shared API for integration.

## Planned architecture

| Project requirement | Planned stack and scope |
| --- | --- |
| REST microservices | Python Flask services for the model registry and releases, AI insights, and monitoring. |
| AI-assisted model analysis | OpenAI API for natural-language queries, predictive analysis grounded in historical metrics, hyperparameter tuning, model optimization, and error debugging. Responses should identify the evidence behind forecasts and recommendations. |
| Frontend | React and Tailwind CSS for a responsive interface with a drag-and-drop workflow board. |
| Model versioning | Git commit SHAs linked to immutable model artifacts through the registry API. Deployment history supports rollback to a previously deployed version. |
| Real-time monitoring | D3.js charts fed by Flask endpoints that collect and aggregate performance metrics. The dashboard refreshes as new measurements arrive. |
| Browser and deployment testing | Selenium end-to-end tests on Chrome and Firefox exercise model registration, deployment, monitoring, and rollback. Staging smoke tests verify the deployed app as part of the delivery workflow. |
| Cloud and delivery | AWS for hosting and staging, with GitHub Actions for continuous integration and delivery. |

Python Flask and AWS are the selected options from the project brief. The team will select a supported OpenAI API model during implementation.

| Directory | Responsibility |
| --- | --- |
| [frontend](frontend/) | React shell, drag-and-drop workflow board, and release views |
| [services/registry](services/registry/) | Model versions, Git metadata, deployment state, and rollback |
| [services/insights](services/insights/) | OpenAI integration, tuning recommendations, and error analysis |
| [services/monitoring](services/monitoring/) | Metric ingestion, aggregation, and time-series API |
| [tests/e2e](tests/e2e/) | Selenium scenarios for the complete user journey |
| [infra](infra/) | Local service orchestration, CI/CD, and AWS staging configuration |
| [docs](docs/) | Team workflow and shared API contract |

## First demo

Register two versions of a sample model, deploy the newer version to staging, submit sample metrics, and see them on the dashboard. Ask the assistant for a recommendation grounded in those metrics, then roll back to the earlier version and verify which version is active. The workflow board should let a user reorder tasks and preserve that order after reload.

See the [five-person team workflow](docs/team-workflow.md) and [draft API contract](docs/api-contract.md) before starting feature branches.

## Registry and prediction service

Owner 2's [Flask registry service](services/registry/README.md) implements artifact registration with verified Git commit IDs, immutable artifact snapshots, active-version predictions, deployment history, and rollback. It runs on port 5001, matching the frontend proxy. Its README includes startup commands, a two-version HTTP demo, tests, and instructions for exporting the notebook's SVM/XGBoost models.
