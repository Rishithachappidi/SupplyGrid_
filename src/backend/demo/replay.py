"""Recalculate the public SupplyGrid scenarios using the Python planning engine."""

import argparse
import json
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from src.backend.planning_v2.extend_dataset_v2 import SCHEMAS, generate_extension, load_extension
from src.backend.replanning_v1.replanner import run
from src.backend.replanning_v1.run_simulation_v1 import Runtime, replan_after_event
from src.backend.replanning_v1.simulate_event import load_event
from src.backend.demo.fixtures import SNAPSHOT, make_tables, write_tables


ROOT = Path(__file__).resolve().parents[3]
REPORT = Path(__file__).with_name('results.json')
CASES = (
    ('early', 'Rush orders', 'A short outage puts the two earliest orders at risk.', 100, 4, 5),
    ('extended', 'Extended disruption', 'A complete outage exposes every pending order.', 100, 8, 7),
    ('partial', 'Partial capacity', 'The primary supplier retains half of its nominal capacity.', 50, 8, 4),
)
EVENTS = (
    ('minor', 'Remove 2 units from W102', 2),
    ('severe', 'Remove 6 units from W102', 6),
)


def transfer_baseline(context, audit_plan):
    """Earliest deadline first, with the cheapest feasible transfer per order."""
    remaining = dict(context.fg_capacities)
    selected = []
    ordered_ids = sorted(context.orders, key=lambda oid: (context.screened[oid]['required_date'], oid))
    for order_id in ordered_ids:
        options = sorted(
            (row for row in context.fg_rows if row['enabled'] and row['order_id'] == order_id),
            key=lambda row: (row['cost_cents'], row['action_id']),
        )
        for row in options:
            if row['cost_cents'] >= context.orders[order_id]['penalty_cents']:
                break
            if all(remaining[key] >= amount for key, amount in row['demands'].items()):
                selected.append(row['candidate'])
                for key, amount in row['demands'].items():
                    remaining[key] -= amount
                break
    return audit_plan(context, dict(finished_transfers=selected, production_jobs=[], procurement_lots=[]))


def method(audit):
    return dict(cost_cents=audit['total_cost_cents'], protected=audit['orders_protected'],
                unresolved=len(audit['unresolved_order_ids']))


def summarize(result, audit_plan):
    context = result['context']
    optimization = result['optimization']
    plan = optimization['plan']
    audit = optimization['audit']
    if optimization['status'] != 'OPTIMAL' or audit['status'] != 'PASSED':
        raise RuntimeError('Public fixture requires an audited optimal solution')
    no_action = audit_plan(context, dict(finished_transfers=[], production_jobs=[], procurement_lots=[]))
    greedy = transfer_baseline(context, audit_plan)
    if audit['total_cost_cents'] > min(no_action['total_cost_cents'], greedy['total_cost_cents']):
        raise ArithmeticError('Optimal plan exceeds an audited baseline objective')
    return dict(
        exposure=result['impact']['exposure'],
        capacity_shortfall=result['impact']['capacity_shortfall'],
        order_ids=result['impact']['potential_order_ids'],
        candidate_count=len(result['candidates']['candidates']),
        objective=dict(no_action=method(no_action), greedy=method(greedy), optimized=method(audit)),
        cost_breakdown_cents=audit['cost_breakdown_cents'],
        status=optimization['status'], audit=audit['status'],
        transfers=[dict(order=a['order_id'], origin=a['source_location'],
                        destination=a['destination_location'], units=a['recoverable_units'],
                        arrives=a['arrival_date']) for a in plan['finished_transfers']],
        production=[dict(order=a['order_id'], factory=a['factory_id'], starts=a['start_date'],
                         arrives=a['arrival_date']) for a in plan['production_jobs']],
        procurement=[dict(supplier=a['supplier_id'], component=a['component_id'],
                          units=a['quantity'], reserved=a['reservation_date'])
                     for a in plan['procurement_lots']],
        unresolved_order_ids=sorted(audit['unresolved_order_ids']),
    )


def scenario_result(tools, case):
    case_id, label, description, capacity_loss, duration, delay = case
    scenario = dict(supplier_id='S101', capacity_loss_percent=capacity_loss, duration_days=duration,
                    assumed_delay_days=delay, daily_penalty_rate='0.0125', uncovered_unit_cost_cents=0,
                    route_capacity_mode='single-batch', time_limit_seconds=10, snapshot=SNAPSHOT)
    audit_plan = tools.modules['optimize_mitigation_v2'].audit_plan
    initial = run(tools, tools.tables, scenario)
    events = []
    for event_id, event_label, loss in EVENTS:
        event = dict(event_id=f'{case_id}-{event_id}', event_type='warehouse_finished_stock_loss',
                     initial_recommendation_time=f'{SNAPSHOT}T09:00:00Z', event_time=f'{SNAPSHOT}T09:05:00Z',
                     effective_date=SNAPSHOT, warehouse_id='W102', product_id='P101', units_lost=loss,
                     simulated=True, reason='Hypothetical warehouse stock count correction')
        checked_event = load_event(dict(scenario=scenario, event=event), SNAPSHOT)
        revised, transition, old_review = replan_after_event(tools, scenario, checked_event, initial)
        events.append(dict(id=event_id, label=event_label, units_lost=loss,
                           available_before=transition['before']['available_quantity'],
                           available_after=transition['after']['available_quantity'],
                           old_plan_valid=old_review['valid'], reason=old_review.get('audit_reason'),
                           revised=summarize(revised, audit_plan)))
    return dict(id=case_id, label=label, description=description, scenario=scenario,
                initial=summarize(initial, audit_plan), events=events)


@contextmanager
def runtime_for(tables):
    with TemporaryDirectory(prefix='supplygrid-demo-') as directory:
        temp = Path(directory)
        write_tables(temp / 'data', tables)
        extensions = temp / 'extensions'
        generate_extension(tables, extensions, days=8)
        stock = load_extension(extensions)['factory_inventory']
        # Require material procurement before new production in this fixture.
        for column in ('quantity_on_hand', 'reserved_quantity', 'safety_stock',
                       'available_quantity', 'usable_quantity'):
            stock[column] = '0'
        stock.to_csv(extensions / SCHEMAS['factory_inventory'][0], index=False)
        tools = Runtime(ROOT, temp / 'data', ROOT / 'src/backend/planning_v2', extensions,
                        expected_order_count=len(tables['orders']))
        yield tools
        tools.check_immutable()


def build_report():
    with runtime_for(make_tables()) as tools:
        cases = [scenario_result(tools, case) for case in CASES]
    return dict(schema_version=1, snapshot=SNAPSHOT, cases=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--write', action='store_true', help='Update demo/results.json')
    output.add_argument('--check', action='store_true', help='Verify demo/results.json against a fresh run')
    args = parser.parse_args()
    report = build_report()
    data = json.dumps(report, indent=2, allow_nan=False) + '\n'
    if args.write:
        REPORT.write_text(data, encoding='utf-8', newline='\n')
    elif args.check:
        if json.loads(REPORT.read_text(encoding='utf-8')) != report:
            parser.exit(1, 'Demo results differ. Regenerate with python -m src.backend.demo.replay --write.\n')
        print('Verified three scenarios and six audited replans against the published demo data.')
    else:
        sys.stdout.write(data)


if __name__ == '__main__':
    main()
