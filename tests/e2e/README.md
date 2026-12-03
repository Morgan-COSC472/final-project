# Selenium end-to-end checks

Start `python infra/dev.py --demo` with a disposable registry/monitoring database. Then run:

```sh
python -m pytest tests/e2e -q
SELENIUM_BROWSER=firefox python -m pytest tests/e2e -q
```

Selenium Manager finds/downloads the browser driver; install Chrome and/or Firefox first. `CHROME_BINARY` and `FIREFOX_BINARY` can select browser executables. Override `MLAA_URL` if the frontend uses another port. Screenshots go to ignored `var/screenshots/`.

The scenario uses real APIs through Vite: register an artifact, deploy it, predict, roll back and predict again, view D3 metrics, ask for a demo insight grounded in the monitoring service, move a workflow card and reload, check forecast display/model-context input, then check desktop/mobile overflow. The CI matrix runs both browsers on Linux and macOS. It creates version records and board tasks. Use disposable state as in the CI workflow, not production.

For the real-dataset training/compare/prediction flow, start a separate `--real` stack with `INSIGHTS_MODE=demo`, then set `MLAA_REAL_URL` and run `test_real_models.py`. To test a built Pages preview, set `MLAA_PREVIEW_URL` and run `test_pages_preview.py`. These opt-in scenarios are skipped in the synthetic demo suite unless their URLs are supplied.
