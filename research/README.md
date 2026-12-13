# AI & Data Science study

Open the [executed notebook](SupplyGrid_AI_DS.ipynb) for exploratory plots, the model comparison, feature ablation, error analysis, and the reserve-policy experiment. The [interview guide](INTERVIEW.md) covers the optimizer and results.

## Reproduce the study

Use Python 3.12 from the repository root.

```sh
python -m pip install -r research/requirements.txt
python -m research.study --plot supplygrid-study.png
python -m research.scaling
```

The first experiment generates a public supplier-day panel with a known onset mechanism. Open the notebook in Jupyter or VS Code with the same Python environment to explore it interactively. The [retrospective archive comparison](archive_results.json) can be recomputed with `python -m research.study --archive path/to/future_test.csv` if you have that original synthetic CSV. Only aggregate results and its checksum are published.

The retrospective split uses 3,336 later test rows, including 309 events. Logistic regression achieved 0.110 average precision and 0.536 ROC-AUC. XGBoost and random forest achieved 0.094 and 0.084 average precision, respectively, against 0.093 test prevalence. These are newly fitted seven-feature models on a retrospective split. The [original frozen XGBoost benchmark](../Step7_V2/evaluation/baselines.json) used a different fit and test protocol.

## How the forecast changes a decision

In a declared cost simulation, the predicted onset probability determines whether to pay for a reserve. The modeled severe and mild costs come from two audited planning scenarios. The reserve fee and its effect on severity are assumptions. On the archive test, the fixed never-reserve policy cost less per forecast origin than any of the learned policies. A deployment decision would need calibrated probabilities, real intervention costs, and actual intervention outcomes.

## Severity screen

The original graph screen flags potentially exposed orders with unfilled local stock at any positive capacity loss. The new **capacity shortfall** calculation gives a separate quantity estimate. In deadline and priority order it allocates cumulative capacity to orders, respecting each affected component's BOM requirements and a shared supplier limit. It compares nominal with disrupted output for each order. The dashboard sums the additional units short across orders where the shortfall grows. The Python report includes each order's capacity shortfall.

The screen uses available local finished stock and a cumulative same-supplier capacity assumption. It omits transit, production timing, firm demand outside the screened orders, and alternate sourcing. The optimizer still considers all possibly exposed orders and audits actual recommendations against dated resources and routes. This preserves feasible recovery options when the capacity screen has incomplete evidence.

## Scaling and coordination

The [scaling benchmark](scaling_results.json) increases competing orders from 5 to 250 in a fixed small network. All four instances reached audited optimality. The 250-order instance had 1,808 decision variables and 635 constraints and took about 0.33 seconds median over three local runs measured after loading the graph and fixture. It covers order-count scaling within one topology. The [archived scenario](../Step9/results/windows_run_01/plan_comparison.json) is separate evidence on a 100,000-order graph.

Step 8 is a deterministic, dependency-ordered **coordination pipeline**. Five roles call tools, validate handoffs, and record evidence. The orchestration experiment tests this trace and integration. It does not measure reasoning, negotiation, or an improvement in decisions from assigning roles.
