import unittest

import numpy as np

from research.panel import make_panel
from research.study import alert_threshold, planning_policy, split_panel


class StudyTests(unittest.TestCase):
    def test_labels_are_purged_across_temporal_boundaries(self):
        frame = make_panel(suppliers=8, days=80)
        train, validation, test = split_panel(frame)
        self.assertLess(train.label_window_end.max(), validation.date.min())
        self.assertLess(validation.label_window_end.max(), test.date.min())
        self.assertFalse(frame.duplicated(['supplier_id', 'date']).any())

    def test_threshold_does_not_split_tied_scores(self):
        labels = [1, 1, 0, 0, 0, 0, 0]
        scores = [0.9, 0.6, 0.6, 0.4, 0.3, 0.2, 0.1]
        self.assertEqual(alert_threshold(labels, scores), 0.9)

    def test_probability_changes_reservation_and_realized_cost(self):
        result = planning_policy(np.array([1, 1, 0]), np.array([.1, .4, .9]),
                                 mild_cents=400, severe_cents=1000, fee_cents=200)
        self.assertEqual(result, dict(reserved=2, events_covered=1, mean_cost_cents=600))
