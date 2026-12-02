# insights

Flask service for OpenAI-assisted analysis: it pulls time-bucketed metric summaries from the
[monitoring](../monitoring/) service, asks OpenAI to explain trends and suggest tuning or
debugging steps, and returns an answer grounded in cited evidence. Implements
`POST /insights` from the [API contract](../../docs/api-contract.md).

## Run it
```bash
cd services/insights
pip install -r requirements-dev.txt
export OPENAI_API_KEY=...        # required for real calls; without it the route returns 503
export OPENAI_MODEL=gpt-4o-mini  # optional, this is the default
python app.py                    # listens on PORT (default 5003, matches the Vite proxy)
```
Alternatively `export OPENAI_API_KEY=...` — required for real calls; without it the route returns 503.
Never commit `OPENAI_API_KEY`; use CI secrets (e.g. GitHub Actions `secrets.OPENAI_API_KEY`) for staging.

Environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `5003` | listen port |
| `MONITORING_URL` | `http://localhost:5002` | base URL of the monitoring service |
| `OPENAI_API_KEY` | — | OpenAI API key (never commit it) |
| `OPENAI_MODEL` | `gpt-4o-mini` | chat model |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | override for proxies/compatible APIs |

## Route
`POST /insights` with `{modelId, versionId, question}` returns:
```json
{
  "answer": "...",
  "evidence": [{"metric": "accuracy", "versionId": "v2", "window": "last 24h", "detail": "mean fell from 0.906 to 0.893"}],
  "recommendations": ["Retrain on the most recent week of labeled data."]
}
```
If the version has no metrics yet, the service answers that there is insufficient historical
data and returns empty `evidence`/`recommendations`. Errors use the shared
`{"error": {"code", "message"}}` shape: 400 for malformed input, 503 when OpenAI or the
monitoring service is unavailable.

## Tests
The tests mock both OpenAI and the monitoring service, and cover the happy path, missing
context (no metrics), and provider failure:
```bash
python -m pytest tests/ -q
```
## Testing locally without an API key
- Run the pytest suite above — it mocks OpenAI, no key needed.
- The frontend demo needs no key either: keep `VITE_USE_MOCKS=true` in `frontend/.env` and the
  Insights panel shows a deterministic mock answer.
- To exercise the real OpenAI call locally, put your own key in a gitignored `services/insights/.env`
  (see `.env.example`). Never commit keys; in CI use a GitHub Actions secret (`secrets.OPENAI_API_KEY`)
  — repo secrets are write-only and teammates cannot view the value, only use it in workflow runs.
