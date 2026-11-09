# Five-person team workflow

Assign one person to each row at kickoff. Each owner delivers a feature slice, tests it, and reviews another slice. Cap the first demo at the acceptance criteria below and rotate integration duty across the five owners.

| Owner | Workstream | First-demo acceptance | Handoff |
| --- | --- | --- | --- |
| 1 | React app and workflow board | Responsive React/Tailwind shell with a drag-and-drop board that persists locally, plus register, deploy, and rollback controls | Gives owner 5 stable test selectors and owners 3 and 4 routes for their panels |
| 2 | Registry and release API | Registers two versions with Git commit SHAs and immutable artifact references. Deploy and rollback update staging's active version and record release history | Gives owners 1 and 5 release endpoints and a two-version fixture |
| 3 | AI insights | Flask endpoint and small React panel answer natural-language questions and use historical metrics for predictive analysis, tuning and model optimization recommendations, and error debugging. Tests mock OpenAI and cover missing context and provider failure | Uses owner 4's metric fixtures and gives owner 5 a deterministic demo response |
| 4 | Monitoring and dashboard | Flask API accepts version-tagged metrics and serves time-bucketed summaries. A D3.js view plots a version's metrics and refreshes on an interval | Gives owner 3 summary data and owner 5 predictable metric fixtures |
| 5 | Integration, Selenium, and delivery | Local service startup, a GitHub Actions check, and one staging deployment path on AWS. Selenium covers the demo on Chrome and Firefox and verifies the staging deployment | Gives all owners startup and test commands and a staging smoke test |

## Delivery sequence

1. **Agree on the contract.** Pick a sample model and two versions, agree on metric names and demo data, and create one issue per workstream. Decide on shared environment variables and ports before services start integrating.
2. **Build in parallel.** Branch from the default branch per issue. Use fixtures from the [API contract](api-contract.md) so UI, services, and tests can progress independently. Open small draft pull requests early.
3. **Integrate in order.** Merge the shell, registry, and shared fixtures first. Connect monitoring, then insights. Run the cross-browser scenario locally before enabling staging delivery.
4. **Review and demo.** Review in a ring (1 reviews 2, 2 reviews 3, 3 reviews 4, 4 reviews 5, 5 reviews 1). Require a review and passing checks once CI is available. Each owner fixes failures in their slice. The integration lead runs the complete demo against staging.

For each pull request, link the issue, describe how to verify the change, and update the API contract when a shared payload changes. Keep provider keys and cloud credentials in local environment variables or CI secrets. Use synthetic demo data for metrics and logs.
