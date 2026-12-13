# Step 9 · Replanning

Replanning applies a simulated inventory count correction to a copy of the starting snapshot, recomputes exposure and mitigation, and audits the old recommendation against the new constraints. The revised recommendation uses the same SCIP optimizer and independent plan audit as the initial recommendation.

## Run the public version

From the repository root, `python -m demo.replay --check` recalculates three initial plans and six replans. In the rush-order case, a two-unit loss leaves the original plan feasible. A six-unit loss makes it infeasible and changes the recommended coverage. See the [quickstart](../README.md#reproduce-the-public-demo) for installation and the dashboard.

## Repeat the original S037 case

This command requires the corrected 100,000-order dataset from the research archive. Run it from the repository root with Python 3.12 and a new output directory.

```sh
python -m pip install -r Step9/requirements.txt
python Step9/run_simulation.py --project-root . --data path/to/dataset --v2-root Step6_V2 --extensions Step6_V2/data_v2 --scenario Step9/scenarios/s037_dynamic_scenario.json --initial-step8-case Step8/results/s037_run_v5/case_state.json --output runs/s037-replan
```

The saved [comparison](results/windows_run_01/plan_comparison.json) shows 36 initial protected orders at a modeled cost of $12,627.78. The synthetic loss of 962 units at W023 invalidated the initial plan. The revised plan protected 35 orders at a modeled cost of $12,639.28. The [state transition](results/windows_run_01/state_transition.json) records both inventory states and the untouched source inventory checksum.

The scenario and the correction occur on the same planning day before any recommendation is executed. Moving the calendar forward would require new supply, order, and commitment records. Run `python -m unittest discover -s Step9/tests -v` for the public replanning tests.
