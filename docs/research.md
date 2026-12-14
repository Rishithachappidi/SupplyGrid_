# SupplyGrid research results

The [supplier risk evaluation](../research/supplier_risk_evaluation.ipynb) adds a reproducible panel, model comparisons and diagnostics, and a forecast-driven reserve-policy experiment. The [research guide](../research/README.md) contains the severity screen and order-count scaling results.

## Recovery planning

The planning experiment uses one fictional supplier, its approved alternate, one factory, three warehouses, and five pending orders. Three scenario settings vary disruption severity, duration, and assumed delay. Each scenario is evaluated against two independent stock-loss events on the same starting snapshot.

All policies use identical modeled costs on a given snapshot. **No action** leaves every screened order unresolved. **Earliest-deadline transfers** visits orders by due date and order ID and chooses the lowest-cost feasible full-order transfer if it costs less than the remaining penalty. It accounts for shared stock and route capacity. **Optimization** considers the same transfers plus procurement and production. The optimizer's objective advantage therefore reflects both joint scheduling and the additional recovery options. Each policy is checked using the same independent audit.

The [generated report](../src/backend/demo/results.json) contains all three initial states and six revised outcomes, including modeled cost, protected and unresolved orders, selected actions, and the old-plan audit. A valid old plan can remain usable after a small event. A larger event can change feasibility, orders protected, and total cost. Plans are recommendations against modeled assumptions, and stock is never reserved or shipped.

The separately archived [S037 scenario](../src/backend/replanning_v1/results/windows_run_01/plan_comparison.json) used an 80% capacity loss for ten days. The original plan protected 36 of 116 screened orders at a modeled cost of $12,627.78 versus $16,172.30 with no action. The warehouse loss invalidated the prior plan. The revised plan protected 35 orders at a modeled cost of $12,639.28.

## Supplier disruption forecasts

The [published evaluation](../src/backend/forecasting_v2/evaluation/future_metrics.json) contains 16,404 rows and 1,621 positive outcomes from a later synthetic period using the same simulator and supplier pool. The frozen model's average precision was 0.1209, against a 0.0988 prevalence baseline. Its ROC-AUC was 0.5706. The frozen alert threshold caught 8.45% of positives at 14.32% precision.

The [retrospective baseline comparison](../src/backend/forecasting_v2/evaluation/baselines.json) compares the frozen XGBoost model against the earlier validation prevalence, recent delay rate, and recent disruption count. The last two are ranking scores without probability calibration. The script records the input hash and recomputes the published model metrics as a cross-check. The evaluated period was previously inspected, so this comparison is descriptive. It supplies evidence about the simulator and yields no estimate of real-world predictive performance.

| Forecast score | Average precision | ROC-AUC |
| --- | ---: | ---: |
| Previous validation prevalence | 0.0988 | 0.5000 |
| Seven-day delay rate | 0.1066 | 0.5282 |
| Thirty-day disruption count | 0.1158 | 0.5517 |
| Frozen XGBoost | 0.1209 | 0.5706 |

The interactive demo starts from declared supplier outages. Its planning decisions can be independently observed without relying on a forecast to establish an event. The [public inference example](../src/backend/forecasting_v2/examples/inference_features.csv) exercises the model input contract without using the private training or evaluation rows.

## Coordination and operational limits

The [coordination experiment](../src/backend/orchestration_v1/README.md) compares a direct workflow and a role-based workflow calling the same optimizer. Their audited decisions agree in the two documented repetitions. The role-based path adds schema validation, durable state, and decision-trace data, along with processing overhead. A decision-quality comparison would need genuinely different policies and a larger set of dated scenarios.

Inventory and production calendars represent a single snapshot. The replanner handles an inventory correction before execution on that same day. Multi-day replanning requires new inventory, reservations, and production commitments. The forecast predicts onset within seven days. Severity, duration, and delivery delays remain explicit planning inputs.

The public verification suite checks solver and audit behavior, the frozen inference contract, orchestration, replanning, generated dashboard data, and browser interactions. Synthetic verification supports a reproducible prototype. Field validation requires dated operational records and observed outcomes.

The stage integrity manifests cover the published stage files. `python scripts/checksums.py` verifies them using LF-normalized text and exact binary bytes. The original S037 source and model hashes in saved results continue to document those archived runs.
