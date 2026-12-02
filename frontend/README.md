# Frontend

React, Tailwind, D3, model releases, predictions and AI insights.

Use the [root quick start](../README.md) to start the connected app: `python infra/dev.py --demo`. The launcher disables mocks and wires all three service proxies. For frontend-only development, `npm ci && npm run dev`; APIs must already run on ports 5001–5003. Mock mode requires explicitly setting `VITE_USE_MOCKS=true` in `frontend/.env`. The default model is `mammographic-demo`.

Node.js 22+ is recommended. `npm run build` creates the production assets; preview/production hosting needs a reverse proxy for `/api/*` (Vite's dev proxy is not bundled).

## Layout
```
src/
  api/client.js          ONLY file that calls the services; routes follow docs/api-contract.md
  api/mocks.js           fake backend with the same functions; includes the two-version demo fixture
  api/errors.js          ApiError, matching the contract's {"error":{"code","message"}} shape
  hooks/useApi.js        { data, loading, error, reload }, with optional interval refresh
  hooks/useReleases.js   versions + deployment state, with a derived status per version
  pages/WorkflowBoard    drag-and-drop board; moves and order persist in localStorage
  pages/Registry         register a version (commitSha + artifactUri) and list versions
  pages/Deployments      deploy, roll back to an earlier deployment, release history
  pages/Monitoring       hosts the metrics chart and insights panel
  components/charts/MetricsChart.jsx         implemented D3 time series
  components/insights/InsightsPanel.jsx      insights owner: assistant panel
```

## For the registry, monitoring, and insights owners
- Each service gets its own dev-proxy prefix: `/api/registry`, `/api/monitoring`, `/api/insights`.
  Local ports default to 5001 to 5003 in `vite.config.js`. Change them once the team agrees.
- Field names are inferred from the contract in camelCase (`versionId`, `commitSha`, `artifactUri`,
  `createdAt`, `activeVersionId`, `deploymentId`). If a service uses different names, update
  `src/api/client.js` and the contract doc in the same PR.
- Open questions for the contract:
  - Do list routes return a bare array or a wrapped object? The client accepts both for now.
  - What fields does `GET /models/{modelId}/deployments` return in `history`?
  - What shape do `evidence` items in `POST /insights` have?
  - Which metric names will we use? The placeholders are `accuracy` and `latency_ms`.

## Monitoring (D3)
Open `src/components/charts/MetricsChart.jsx`. It receives `buckets` (`[{ timestamp, mean, count }]`)
and `metric`. The D3 chart is connected to the monitoring API. The page re-fetches
every 10 seconds, so redraw cleanly when `buckets` changes.

## Selenium selectors (for the integration owner)
Use `data-testid` attributes. They're stable even if styling changes.

| Area | Test IDs |
| --- | --- |
| Navigation | `nav-board`, `nav-registry`, `nav-deployments`, `nav-monitoring`, `mock-mode` |
| Board | `new-task-input`, `add-task-button`, `board-column-{data-prep, training, evaluation, deployed}`, `board-card-{taskId}` |
| Registry | `register-commit-sha`, `register-artifact-uri`, `register-submit`, `register-success`, `register-error`, `versions-table`, `version-row-{versionId}` |
| Deployments | `active-version`, `deploy-button-{versionId}`, `rollback-select`, `rollback-button`, `deploy-message`, `release-history` |
| Monitoring | `metric-version-select`, `metric-name-select`, `metrics-chart`, `metrics-empty` |
| Insights | `insights-question`, `insights-submit`, `insights-answer`, `insights-error` |

Native HTML5 drag-and-drop doesn't respond to Selenium's `ActionChains.drag_and_drop`. To test board
moves, dispatch the drag events with a small JavaScript helper through `execute_script`.
