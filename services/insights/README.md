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

## Integrated startup

Use `python infra/dev.py --demo` from the root for a clearly labeled local summary based on real monitoring endpoints; it does not call OpenAI. For actual OpenAI requests, configure root `.env` and omit `--demo`. The launcher wires `MONITORING_URL`. No-data/provider-failure responses remain explicit.

## Predictive analysis, tuning and debugging

The endpoint computes a one-bucket exploratory linear forecast from 6–24 metric buckets, then supplies it to OpenAI alongside count-weighted summaries and the question. It returns the computed `forecasts` independently of OpenAI's answer. Fewer than six observations produce no numerical forecast. This is transparent trend extrapolation, not a backtested prediction system.

Optional `modelContext` supplies `algorithm`, scalar `hyperparameters`, `datasetInfo`, and sanitized `errors`. The UI exposes a JSON editor for these fields. The OpenAI prompt requests bounded validation-driven tuning experiments, measured performance tradeoffs, and error checks grounded in that context. It must distinguish observations from hypotheses and request missing context. Automated tests capture these inputs and verify forecast math/provider failures; a real API key is still required to verify actual OpenAI answers.

### Local key setup

Run tests or the explicitly labeled local/static preview without a key. For real OpenAI calls, put the key in the repository-root ignored `.env` loaded by `infra/dev.py`, or provide it as a server environment variable. Do not put keys in frontend build variables, example files, or Git history. CI uses a local provider stub and does not need a paid OpenAI key.
