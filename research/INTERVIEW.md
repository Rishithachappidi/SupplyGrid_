# SupplyGrid review questions

## Why a mixed-integer solver?

Each order can be protected by one complete recovery path or left unresolved. Decisions interact through scarce stock, route capacity, shared material, and dated factory slots. After choosing a forecast or receiving a disruption report, a mixed-integer optimizer can enforce those constraints jointly and, when status is optimal, prove that no feasible plan has a lower modeled cost. A greedy deadline policy is a useful baseline and can consume inventory on an early low-penalty order that would save more on a later order. ML estimates uncertain inputs to the decision.

## What are the variables, constraints, and objective?

The model uses binary variables for finished-stock transfers, production jobs, and unresolved orders, integer procurement pack counts, and allocation variables for approved BOM materials. Each at-risk order receives one full feasible recovery path or is left unresolved. The solver enforces stock and route limits, procurement minimum quantities, daily supplier and component limits, factory slots, material balance over time, and delivery deadlines. It minimizes transport, procurement, and conversion costs plus penalties and any configured service cost on unresolved orders. A separate audit recomputes constraints and cost from the source data.

## Why average precision over accuracy?

Most archive supplier-days have no onset within seven days. An all-negative classifier would have about 91% accuracy on the retrospective test while catching zero onsets. Average precision measures how concentrated positives are near the top of the ranking. Compare it to positive prevalence. For a deployed threshold you would also report precision, recall, false alerts, calibration, and modeled or observed decision cost.

## Why does the model perform weakly?

The original frozen model narrowly surpassed a simple recent-onset score on synthetic data. In the retrospective comparison on another split, logistic regression had the strongest result among the refitted models and the tree methods did not add reliable lift. The tested features may contain too little information about upcoming shocks. Changes between time periods, repeated suppliers, and overlapping target windows complicate the estimate. The study tests these observations with chronological splits, three models, feature ablation, importance, and regional error counts. It does not identify a single cause for weak predictability.

## What does each role do?

Risk scores a supplier and determines whether the original workflow requires a review override. Graph impact identifies dependencies and checks local inventory. Finance estimates penalties under an explicit delay assumption. Mitigation enumerates locally feasible options. Optimization selects a jointly feasible plan and audits it. The orchestrator runs those roles in dependency order and records their evidence. The notebook separately tests a forecast-driven reserve decision so probability has a measurable downstream effect.
