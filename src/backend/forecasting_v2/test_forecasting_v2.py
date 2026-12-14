"""Public checks for the frozen model, inference contract and saved metrics."""

import json
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from src.backend.forecasting_v2.risk_api_v2 import Predictor, sha


ROOT = Path(__file__).resolve().parent


class ForecastingV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Predictor(ROOT)
        cls.features = pd.read_csv(ROOT / 'examples' / 'inference_features.csv')

    def test_native_booster_and_metadata(self):
        path = ROOT / 'model' / 'xgboost_model.json'
        self.assertIn('learner', json.loads(path.read_bytes()))
        self.assertEqual(self.model.meta['model_checksum'], sha(path))
        for name, checksum in self.model.meta['checksums'].items():
            self.assertEqual(sha(ROOT / name), checksum)

    def test_inference_contract(self):
        scores = self.model.predict(self.features)
        self.assertEqual(list(scores.columns), [
            'supplier_id', 'risk_date', 'risk_probability', 'risk_level', 'model_version', 'risk_rank',
        ])
        self.assertEqual(len(scores), len(self.features))
        self.assertTrue(scores.risk_probability.between(0, 1).all())
        for _, day in scores.groupby('risk_date'):
            self.assertEqual(day.risk_rank.tolist(), list(range(1, len(day) + 1)))
            self.assertTrue(day.risk_probability.is_monotonic_decreasing)
        expected = np.where(scores.risk_probability >= self.model.threshold, 'HIGH', 'LOW')
        np.testing.assert_array_equal(scores.risk_level, expected)

    def test_repeated_load_has_same_probabilities(self):
        np.testing.assert_array_equal(
            self.model.probability(self.features), Predictor(ROOT).probability(self.features),
        )

    def test_invalid_input_is_rejected(self):
        for column, invalid in [('weather_signal', np.nan), ('date', 'not a date'), ('supplier_id', 'unknown')]:
            with self.subTest(column=column):
                frame = self.features.copy()
                frame.loc[0, column] = invalid
                with self.assertRaises(ValueError):
                    self.model.predict(frame)
        for frame in (self.features.drop(columns=['region']), self.features.iloc[[0, 0]]):
            with self.assertRaises(ValueError):
                self.model.predict(frame)

    def test_checksum_rejects_corrupted_booster(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copyfile(ROOT / 'model_metadata.json', root / 'model_metadata.json')
            shutil.copytree(ROOT / 'model', root / 'model')
            with (root / 'model' / 'xgboost_model.json').open('ab') as file:
                file.write(b'corrupted')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                Predictor(root)

    def test_frozen_split_boundaries(self):
        ranges = self.model.meta['date_ranges']
        parts = [ranges[name] for name in ('train', 'calibration', 'validation', 'test')]
        for earlier, later in zip(parts, parts[1:]):
            self.assertLess(date.fromisoformat(earlier['last_label_end']), date.fromisoformat(later['start']))

    def test_saved_future_metrics_reconcile(self):
        evaluation = ROOT / 'evaluation'
        report = json.loads((evaluation / 'future_metrics.json').read_bytes())
        protocol = json.loads((evaluation / 'protocol.json').read_bytes())
        self.assertTrue(report['synthetic_only'])
        self.assertGreater(report['forecast_origin_start'], protocol['cutoff'])
        self.assertEqual(protocol['train_model_hash'], self.model.meta['model_checksum'])
        self.assertAlmostEqual(protocol['threshold'], self.model.threshold)
        self.assertEqual(report['positives'], report['tp'] + report['fn'])
        self.assertEqual(report['n'], sum(report[key] for key in ('tn', 'fp', 'fn', 'tp')))
        self.assertAlmostEqual(report['baseline_ap'], report['positives'] / report['n'])
        self.assertAlmostEqual(report['recall'], report['tp'] / report['positives'])


if __name__ == '__main__':
    unittest.main()
