"""Small fictional supply chain with known deadlines and shared stock."""

from pathlib import Path

import pandas as pd

from src.backend.planning_v1.build_supply_chain_graph_v1 import FILES


SNAPSHOT = '2027-01-01'


def route(route_id, origin, destination, days, capacity, unit_cost, dispatch_cost):
    return dict(
        route_id=route_id, origin_id=origin, destination_id=destination,
        normal_transit_days=days, route_capacity=capacity, transport_mode='Road',
        cost_per_unit=unit_cost, estimated_transit_cost=dispatch_cost,
        weather_risk=0.02, congestion_risk=0.03, geopolitical_risk=0.01,
    )


def make_tables():
    components = [
        dict(component_id=component_id, supplier_id=supplier_id, category='Power',
             unit_cost=cost, lead_time_days=0, minimum_order_qty=2, maximum_supply=capacity)
        for component_id, supplier_id, cost, capacity in (
            ('C101', 'S101', 3, 24), ('C102', 'S102', 5, 16),
        )
    ]
    orders = [
        dict(order_id=order_id, product_id='P101', warehouse_id=warehouse_id, quantity=quantity,
             order_status='Pending', order_date=SNAPSHOT, required_date=f'2027-01-{day:02d}',
             priority=priority, unit_price=price)
        for order_id, warehouse_id, quantity, day, priority, price in (
            ('O101', 'W101', 5, 3, 'High', 480),
            ('O102', 'W101', 4, 4, 'Critical', 620),
            ('O103', 'W101', 2, 5, 'High', 390),
            ('O104', 'W103', 4, 7, 'Critical', 750),
            ('O105', 'W101', 3, 8, 'Medium', 310),
        )
    ]
    inventory = [
        dict(inventory_id=f'I{warehouse_id[1:]}', warehouse_id=warehouse_id, product_id='P101',
             component_id='', quantity_on_hand=quantity, reserved_quantity=reserved,
             available_quantity=quantity - reserved, safety_stock=safety, last_updated_date=SNAPSHOT)
        for warehouse_id, quantity, reserved, safety in (
            ('W101', 2, 0, 0), ('W102', 11, 1, 1), ('W103', 0, 0, 0),
        )
    ]
    records = {
        'suppliers': [
            dict(supplier_id=supplier_id, component_capacity=capacity,
                 reliability_score=0.95, quality_rate=0.98)
            for supplier_id, capacity in (('S101', 24), ('S102', 16))
        ],
        'components': components,
        'bom': [dict(product_id='P101', component_id='C101', quantity_required=1,
                     substitute_component_id='C102')],
        'factories': [dict(factory_id='F101', production_capacity=8, current_utilization=0.25,
                           operating_cost_per_unit=2, labor_cost_per_unit=3, storage_capacity=100)],
        'products': [dict(product_id='P101', factory_id='F101', production_time_hours=48,
                          production_cost=15)],
        'warehouses': [dict(warehouse_id=warehouse_id, reliability_score=0.97)
                       for warehouse_id in ('W101', 'W102', 'W103')],
        'inventory': inventory,
        'orders': orders,
        'routes': [
            route('R101', 'W102', 'W101', 1, 9, 2, 3),
            route('R102', 'W102', 'W103', 2, 5, 3, 4),
            route('R103', 'S101', 'F101', 1, 12, 1, 2),
            route('R104', 'S102', 'F101', 1, 12, 1, 2),
            route('R105', 'F101', 'W101', 1, 8, 2, 3),
            route('R106', 'F101', 'W103', 2, 8, 2, 5),
        ],
    }
    tables = {name: pd.DataFrame(rows) for name, rows in records.items()}
    tables['shipments'] = pd.DataFrame(columns=[
        'shipment_id', 'component_id', 'product_id', 'route_id', 'origin_id', 'destination_id',
        'transport_mode', 'order_id', 'shipment_status', 'dispatch_date', 'quantity',
    ])
    for name, column in (
        ('disruptions', 'disruption_id'), ('financial_impacts', 'impact_id'),
        ('mitigation_actions', 'action_id'), ('scenarios', 'scenario_id'),
    ):
        tables[name] = pd.DataFrame(columns=[column])
    return tables


def write_tables(directory, tables):
    directory = Path(directory)
    directory.mkdir()
    for name, filename in FILES.items():
        tables[name].to_csv(directory / filename, index=False)
