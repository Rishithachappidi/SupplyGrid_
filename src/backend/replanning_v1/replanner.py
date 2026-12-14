"""Run the planning pipeline and V2 solver on each isolated supply-chain state."""
from datetime import date
from decimal import Decimal


def run(tools,tables,scenario):
    impact=tools.modules['propagate_disruption'].propagate(
        tools.graph,tables,scenario['supplier_id'],float(scenario['capacity_loss_percent']),
        int(scenario['duration_days']),date.fromisoformat(tools.snapshot))
    financial=tools.modules['financial_blast_radius'].calculate_financial_exposure(
        impact,tables,int(scenario['assumed_delay_days']),'0',str(scenario['daily_penalty_rate']))
    candidates=tools.modules['generate_mitigation_strategies'].generate_options(
        impact,tools.graph,tables,int(scenario['assumed_delay_days']))
    solver=tools.modules['optimize_mitigation_v2']
    ctx=solver.Context(tables,tools.ext,impact,candidates,financial,scenario['route_capacity_mode'])
    result=solver.optimize_v2(ctx,int(scenario['uncovered_unit_cost_cents']),int(scenario['time_limit_seconds']))
    if result['status'] not in ('OPTIMAL','FEASIBLE'):
        raise RuntimeError(f"V2 solver produced no valid plan: {result['status']}")
    independent=solver.audit_plan(ctx,result['plan'],int(scenario['uncovered_unit_cost_cents']))
    if independent!=result['audit'] or independent['total_cost_cents']!=int(Decimal(result['objective_value'])*100):
        raise ArithmeticError('Independent V2 audit differs from solver result')
    return dict(impact=impact,financial=financial,candidates=candidates,optimization=result,context=ctx)


def reassess_old_plan(tools,original_plan,new_context,service_cost_cents):
    solver = tools.modules['optimize_mitigation_v2']
    # Rebind transfer quotes to the new state by their execution terms. Candidate IDs
    # and descriptive fields such as available capacity can change between screens.
    fields = ('order_id', 'product_id', 'action_type', 'route_id', 'source_location',
              'destination_location', 'recoverable_units', 'arrival_date', 'action_cost')

    def transfer_key(action):
        return tuple(Decimal(str(action[name])) if name == 'action_cost' else action[name]
                     for name in fields)

    try:
        eligible = {transfer_key(row['candidate']): row['candidate']
                    for row in new_context.fg_rows if row['enabled']}
        transfers = []
        for action in original_plan['finished_transfers']:
            candidate = eligible.get(transfer_key(action))
            if candidate is None:
                raise ArithmeticError('Disabled or modified finished-stock action')
            transfers.append(candidate)
        updated_plan = dict(original_plan, finished_transfers=transfers)
        report = solver.audit_plan(new_context, updated_plan, int(service_cost_cents))
    except (ValueError,ArithmeticError,KeyError,TypeError) as error:
        return dict(valid=False,audit_error_type=type(error).__name__,audit_reason=str(error))
    return dict(valid=True,audit=report)
