# Decision orchestration V1

Five tool-backed stages use a deterministic, dependency-ordered orchestrator to turn explicit disruption assumptions into a recommendation. Each stage validates its message schema and writes its output and audit evidence to a case directory. These roles form a coordination pipeline with a fixed sequence of responsibilities.

| Role | Responsibility |
| --- | --- |
| Risk | Check the frozen model probability, same-date rank, and threshold |
| Graph impact | Trace supplier dependencies and screen order exposure against inventory |
| Finance | Estimate conditional exposure using the supplied delivery-delay assumption |
| Mitigation | Screen alternative actions and record rejection reasons |
| Optimization | Use SCIP to select an audited plan across shared constraints |

The archive's 2027 inventory snapshot and 2028 forecast origin are from different periods. The archived demonstration therefore requires an explicit snapshot what-if setting. The S037 score is below the frozen alert threshold, so it also requires the operator's reason to continue. Plans are recorded for human review and the workflow performs no operational actions.

## Run the original case

From the repository root with Python 3.12, install the requirements. The original experiment requires the corrected 14-table dataset and the original supplier-risk inference feature CSV from the private research archive.

```sh
python -m pip install -r requirements.txt
python -m src.backend.orchestration_v1.run_case_v1 --project-root . --data path/to/dataset --v2-root src/backend/planning_v2 --extensions src/backend/planning_v2/capacity_data --risk-root src/backend/forecasting_v2 --risk-features path/to/inference_features.csv --supplier S037 --capacity-loss 80 --duration 10 --assumed-delay-days 10 --route-capacity-mode per-consignment --snapshot-what-if --analyze-low-risk-reason "Historical synthetic case reviewed for research" --output runs/s037
```

Use a new output directory on each run. The case directory contains structured stage messages, a source manifest, case state, and a JSON Lines decision trace. The committed [S037 case](results/s037_run_v5/case_state.json) contains the selected archived messages and archived recommendations.

## Compare orchestration workflows

Use the same arguments with `python -m src.backend.orchestration_v1.experiments.compare_workflows_v1`, a new output directory, and `--repetitions 2`. The centralized and role-based workflows call the same underlying optimizer. In the archived comparison they returned identical audited decisions. The role-based workflow carries additional schema, persistence, and trace overhead. The experiment checks integration equivalence with a fixed decision policy.

Run `python -m unittest discover -s src/backend/orchestration_v1/tests -v` for the public checks. The trace test executes the current orchestrator with recorded stage payloads, so it does not require private inputs. For a full public planning replay from raw fixture inputs, see the [quickstart](../../../README.md#quick-start).
