"""Exercise the audited optimizer with more orders competing for fixed resources."""
import argparse
import json
from statistics import median
from time import perf_counter

import pandas as pd

from src.backend.demo.fixtures import SNAPSHOT, make_tables
from src.backend.demo.replay import runtime_for
from src.backend.replanning_v1.replanner import run


def benchmark(sizes=(5, 25, 100, 250), repeats=3):
    scenario = dict(supplier_id='S101', capacity_loss_percent=100, duration_days=8,
                    assumed_delay_days=7, daily_penalty_rate='0.0125',
                    uncovered_unit_cost_cents=0, route_capacity_mode='single-batch',
                    time_limit_seconds=10, snapshot=SNAPSHOT)
    results = []
    for size in sizes:
        tables = make_tables()
        shaped = pd.concat([tables['orders']] * ((size + 4) // 5), ignore_index=True).iloc[:size].copy()
        shaped['order_id'] = [f'O{index:04d}' for index in range(size)]
        tables['orders'] = shaped
        times = []
        with runtime_for(tables) as tools:
            for _ in range(repeats):
                start = perf_counter()
                optimization = run(tools, tools.tables, scenario)['optimization']
                times.append(perf_counter() - start)
        results.append(dict(orders=size, variables=optimization['variables'],
                            constraints=optimization['constraints'], status=optimization['status'],
                            audit=optimization['audit']['status'],
                            protected=optimization['audit']['orders_protected'],
                            median_seconds=round(median(times), 4)))
    return dict(repeats=repeats, scope='Single small network with fixed resources and increasing orders', cases=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', type=int, nargs='+', default=[5, 25, 100, 250])
    parser.add_argument('--repeats', type=int, default=3)
    args = parser.parse_args()
    if min(args.sizes) <= 0 or args.repeats <= 0:
        parser.error('Sizes and repeats must be positive')
    print(json.dumps(benchmark(args.sizes, args.repeats), indent=2))


if __name__ == '__main__':
    main()
