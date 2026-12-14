# SupplyGrid

SupplyGrid is a supply-chain resilience research project. It traces supplier disruptions through a dependency graph, estimates conditional financial exposure, and recommends an audited recovery plan using stock transfers, procurement, and production. A second event can trigger a new plan against a copied inventory state.

[Open the interactive dashboard](https://rishithachappidi.github.io/SupplyGrid_/) · [Research results and limits](docs/research.md) · [Verification runs](https://github.com/Rishithachappidi/SupplyGrid_/actions/workflows/verify.yml)

## Quick start

To preview the dashboard locally from a fresh clone with **Python 3.12**, stage the static site and serve it:

```sh
python scripts/build_site.py
python -m http.server 8000 --bind 127.0.0.1 --directory build/site
```

Open [localhost:8000](http://127.0.0.1:8000/). The dashboard includes a project map, forecasting benchmarks, and a scenario lab driven by [saved solver results](src/backend/demo/results.json). Choose one of three supplier disruptions, compare recovery policies, then apply one of two warehouse stock-loss events.

To recompute the public results and verify the Python code:

```sh
python -m pip install -r requirements.txt
python -m src.backend.demo.replay --check
```

- `python -m src.backend.demo.replay` prints a freshly computed report.
- `python -m src.backend.demo.replay --write` regenerates the saved report after changing the fixture or planner.
- `python scripts/verify.py` runs all public Python suites and checks the committed dashboard results.
- With Python and Node.js 24, run `npm ci`, `npx playwright install chromium`, and `npm test` for browser checks against the staged site.

## Repository layout

```text
src/
├── frontend/            Dashboard HTML, JavaScript, CSS, and browser tests
└── backend/
    ├── planning_v1/     Dependency graph, exposure, recovery candidates, baseline solver
    ├── planning_v2/     Joint recovery solver, independent audit, capacity data, reports
    ├── forecasting_v2/  Frozen supplier-risk model, training, inference, evaluation
    ├── orchestration_v1/ Decision workflow, review gates, schemas, archived case
    ├── replanning_v1/    Inventory event simulation, plan comparison, archived results
    └── demo/            Public fixture, solver replay, dashboard data
research/                Reproducible experiments and evaluation notebook
docs/                    Research results and limits
scripts/                 Site staging, verification, and integrity checks
tests/                   Shared Python regression tests
```

The numbers in `_v1` and `_v2` identify component versions. For example, [optimize_mitigation_v1.py](src/backend/planning_v1/optimize_mitigation_v1.py) is the original recovery solver, and [optimize_mitigation_v2.py](src/backend/planning_v2/optimize_mitigation_v2.py) adds joint procurement and dated production. The other numbered folders from the original research now have names that describe their purpose.

| Former location | Current location |
| --- | --- |
| Root-level graph, exposure, and planning scripts | [`src/backend/planning_v1/`](src/backend/planning_v1/) |
| `Step6_V2/` | [`src/backend/planning_v2/`](src/backend/planning_v2/) |
| `Step7_V2/` | [`src/backend/forecasting_v2/`](src/backend/forecasting_v2/) |
| `Step8/` | [`src/backend/orchestration_v1/`](src/backend/orchestration_v1/) |
| `Step9/` | [`src/backend/replanning_v1/`](src/backend/replanning_v1/) |

GitHub Pages publishes the staged dashboard at the project homepage. The [deployment workflow](.github/workflows/pages.yml) builds the same static files used for local browser tests.

## Demo scenarios

Explore a short outage, an extended outage, or a partial capacity loss. Each scenario compares recovery policies and shows how a warehouse stock loss changes the plan. The [experiment results](docs/research.md) document the costs, assumptions, and validation scope.

## Architecture

| Stage | Implementation |
| --- | --- |
| Supplier risk | [Frozen seven-day XGBoost model](src/backend/forecasting_v2/README.md), evaluated on synthetic chronological data |
| Dependency graph and exposure | [Build typed relationships](src/backend/planning_v1/build_supply_chain_graph_v1.py) and [screen pending orders against available inventory](src/backend/planning_v1/propagate_disruption_v1.py) |
| Cost and candidate generation | [Calculate conditional order penalties](src/backend/planning_v1/financial_blast_radius_v1.py) and [screen locally feasible alternatives](src/backend/planning_v1/generate_mitigation_strategies_v1.py) |
| Recovery optimization | [SCIP mixed-integer model](src/backend/planning_v2/README.md) with shared stock, route limits, order deadlines, and dated supplier and factory capacity |
| Decision coordination | [Five tool-backed stages](src/backend/orchestration_v1/README.md) with schema validation, an explicit review gate, and a decision trace |
| Replanning | [Isolated same-snapshot inventory event](src/backend/replanning_v1/README.md), old-plan audit, and revised recommendation |

## Validation

The public fixture is deliberately small. The original synthetic research run used 100,000 orders. Its [dataset validation](src/backend/planning_v1/validation_report.json), [frozen forecast metrics](src/backend/forecasting_v2/evaluation/future_metrics.json), [S037 mitigation plan](src/backend/orchestration_v1/results/s037_run_v5/optimization.json), and [S037 plan comparison](src/backend/replanning_v1/results/windows_run_01/plan_comparison.json) are available for inspection. The private full dataset and inference inputs are required to repeat those original runs. Each component README lists its commands and inputs.

The research covers synthetic scenarios and modeled costs. Production deployment would require contemporaneous operational data, real outcomes, and evaluation under actual business constraints. See the [research notes](docs/research.md) for what the planning, forecasting, and coordination experiments establish.

## License

SupplyGrid is distributed without an open-source license grant. Contact the project owner about reuse.

Created by Rishitha Chappidi.
