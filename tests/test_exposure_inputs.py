import unittest
from datetime import date

import pandas as pd

from src.backend.planning_v1.financial_blast_radius_v1 import calculate_financial_exposure
from src.backend.planning_v1.propagate_disruption_v1 import inventory_screen


class FinancialInputTests(unittest.TestCase):
    def test_duplicate_source_identifiers_are_reported(self):
        for table, field, identifier in (
            ('products', 'product_id', 'P001'),
            ('orders', 'order_id', 'O001'),
        ):
            tables = {
                'products': pd.DataFrame({'product_id': ['P001']}),
                'orders': pd.DataFrame({'order_id': ['O001']}),
            }
            tables[table] = pd.DataFrame({field: [identifier, identifier]})
            with self.subTest(table=table), self.assertRaisesRegex(ValueError, f'Duplicate {field} values: {identifier}'):
                calculate_financial_exposure({}, tables, 0)


class FinishedStockInputTests(unittest.TestCase):
    def test_invalid_stock_does_not_enter_allocation(self):
        snapshot = date(2027, 1, 1)
        for quantity in (-1, 0.5, float('nan'), 'invalid'):
            tables = {'inventory': pd.DataFrame([{
                'last_updated_date': '2027-01-01',
                'warehouse_id': 'W001',
                'product_id': 'P001',
                'available_quantity': quantity,
            }])}
            with self.subTest(quantity=quantity), self.assertRaisesRegex(ValueError, 'nonnegative integer'):
                inventory_screen(None, tables, {'P001'}, snapshot, snapshot)
