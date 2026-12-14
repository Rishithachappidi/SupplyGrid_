"""Run the public Python checks from a clean SupplyGrid checkout."""

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    suites = (
        'tests', 'src/backend/planning_v2', 'src/backend/forecasting_v2',
        'src/backend/orchestration_v1/tests', 'src/backend/replanning_v1/tests',
        'src/backend/demo', 'research',
    )
    for directory in suites:
        print(f'\nChecking {directory}', flush=True)
        subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', directory, '-v'],
                       cwd=ROOT, check=True)
    subprocess.run([sys.executable, '-m', 'src.backend.demo.replay', '--check'], cwd=ROOT, check=True)
    subprocess.run([sys.executable, 'scripts/checksums.py'], cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
