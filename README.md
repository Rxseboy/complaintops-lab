# ComplaintOps Lab

Consumer-finance complaint triage, duplicate/template detection, calibrated relief-risk modeling, and grounded local-LLM evidence extraction on CFPB public complaint data.

> **Status:** specification phase. Full build, evaluation, demo, and verification evidence will be added during the build phase.

## Planned pillars

- **Data Science:** reproducible CFPB snapshot audit, selection-bias and duplicate analysis, leakage-safe chronological group splits, calibration and slice evaluation.
- **Machine Learning:** structured/text baselines, gradient-boosted risk models, calibrated probabilities, cost-sensitive top-decile review queue.
- **AI:** local sentence-transformer embeddings for near-duplicate detection, a small fine-tuned transformer risk model, and a bounded local instruction model for schema-constrained evidence extraction with exact span verification.

## Non-goals

- No automated complaint decisions, legal/merit conclusions, or company wrongdoing/ranking claims.
- No live complaint monitoring or full historical crawl.
- No paid APIs, hosted inference, or required cloud credentials.

## Documentation

- [`docs/prd.md`](docs/prd.md)
- [`docs/architecture.md`](docs/architecture.md)
- [`docs/data-card.md`](docs/data-card.md)
- [`docs/evaluation-plan.md`](docs/evaluation-plan.md)
- [`docs/deployment-plan.md`](docs/deployment-plan.md)
- [`docs/acceptance.md`](docs/acceptance.md)
- [`docs/program-plan.md`](docs/program-plan.md)
- [`docs/model-card.md`](docs/model-card.md)
- [`docs/responsible-use.md`](docs/responsible-use.md)

Data source: U.S. Consumer Financial Protection Bureau public complaint database and FOIA narrative archive (freely available public data; attribution required; no CFPB endorsement implied). Project code: MIT.
