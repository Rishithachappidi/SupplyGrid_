import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CLIErrorTests(unittest.TestCase):
    def assert_cli_error(self, script, expected, *args):
        with tempfile.TemporaryDirectory() as scratch:
            missing = Path(scratch) / 'missing-input'
            result = subprocess.run(
                [sys.executable, '-X', 'utf8', '-m', f'src.backend.planning_v1.{script}',
                 '--data', str(missing), *args],
                cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=False,
            )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(expected, result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        self.assertEqual(result.stdout, '')

    def test_disruption_reports_missing_data(self):
        self.assert_cli_error('propagate_disruption_v1', 'Dataset path not found', '--json')

    def test_financial_report_prioritizes_invalid_duration(self):
        self.assert_cli_error('financial_blast_radius_v1', '--duration must be positive',
                              '--assumed-delay-days', '10', '--duration', '0', '--json')

    def test_mitigation_report_prioritizes_invalid_capacity_loss(self):
        self.assert_cli_error('generate_mitigation_strategies_v1', '--capacity-loss must be between',
                              '--assumed-delay-days', '10', '--capacity-loss', '101', '--json')
