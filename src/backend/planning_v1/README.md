# Supply chain planning V1

The original planning pipeline builds the dependency graph, screens at-risk orders, estimates conditional penalties, generates recovery options, and runs the baseline optimizer. The V2 planner uses the same graph, exposure, and candidate-generation modules.

| Module | Responsibility |
| --- | --- |
| [`build_supply_chain_graph_v1.py`](build_supply_chain_graph_v1.py) | Load and connect suppliers, components, products, factories, inventory, and orders |
| [`propagate_disruption_v1.py`](propagate_disruption_v1.py) | Trace dependencies and screen orders against inventory and supplier capacity |
| [`financial_blast_radius_v1.py`](financial_blast_radius_v1.py) | Estimate conditional financial exposure from delays and order terms |
| [`generate_mitigation_strategies_v1.py`](generate_mitigation_strategies_v1.py) | Generate feasible transfers, procurement, and production candidates |
| [`optimize_mitigation_v1.py`](optimize_mitigation_v1.py) | Select the baseline recovery actions |

From the repository root, use `python -m src.backend.planning_v1.optimize_mitigation_v1 --help` for the standalone CLI. The [V2 planner guide](../planning_v2/README.md) documents how to compare both versions on the same archived scenario.
