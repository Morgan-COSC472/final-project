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
