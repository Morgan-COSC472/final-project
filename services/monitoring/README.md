# monitoring

Flask service for ingesting version-tagged metrics and serving time-bucketed summaries, as specified in the [API contract](../../docs/api-contract.md).

## Run it
```bash
cd services/monitoring
pip install -r requirements-dev.txt
python app.py            # listens on PORT (default 5002, matches the Vite proxy in frontend/vite.config.js)
```

Load the deterministic demo series (two versions of `sentiment-clf`, `accuracy` and `latency_ms` over 24h):
```bash
python seed_demo.py      # posts fixtures.py to MONITORING_URL (default http://localhost:5002)
```
`fixtures.py` is the shared, predictable metric fixture for the insights service and the Selenium owner.

## Routes
- `POST /metrics` — body `{modelId, versionId, name, value, timestamp?}` (timestamp defaults to now, UTC ISO 8601). Returns the stored record with 201.
- `GET /models/{modelId}/metrics` — optional query params `versionId`, `name`, `from`, `to`, `bucket` (bucket = aggregation window in seconds, default 3600). Returns `{"buckets": [{name, timestamp, mean, count}]}` sorted by time. Models without metrics return an empty bucket list.
- `GET /health` — `{"status": "ok"}`.

Errors use the shared shape `{"error": {"code": ..., "message": ...}}` with 400 for malformed input.

## Tests
```bash
python -m pytest tests/ -q
```

## Integrated startup

Use `python infra/dev.py --demo` from the root. Metric storage now persists to `var/metrics.sqlite3` inside this service (override `MONITORING_DATABASE`). The integrated seed script maps fixtures to actual registry-generated version IDs; standalone `seed_demo.py` retains its legacy v1/v2 fixture and should not be used to seed the integrated UI. See the root README for the full demo.
