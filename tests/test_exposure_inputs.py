import unittest

import pandas as pd

from financial_blast_radius import calculate_financial_exposure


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
