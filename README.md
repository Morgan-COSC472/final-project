# MLFlow Automation Assistant (MLAA)

MLAA is a course project for machine learning engineers who need to track model versions, deploy and roll them back, and investigate performance in one workspace. The planned interface combines a workflow board, model history, a monitoring dashboard, and an AI assistant that uses model metrics and sanitized logs to explain anomalies and suggest experiments.

This repository is a planning scaffold. The directories and shared API below define where implementation starts.

## Planned architecture

React and Tailwind CSS provide the workflow board and application shell. D3 renders performance charts in the frontend. Three Python Flask REST services own model registration and release state, OpenAI-assisted analysis, and metric ingestion. Selenium exercises the browser workflows. GitHub Actions runs checks and supports delivery to AWS once the team configures a staging environment.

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
