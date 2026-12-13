"""Run the public Python checks from a clean SupplyGrid checkout."""

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    for directory in ('tests', 'Step6_V2', 'Step7_V2', 'Step8/tests', 'Step9/tests', 'demo', 'research'):
        print(f'\nChecking {directory}', flush=True)
        subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', directory, '-v'],
                       cwd=ROOT, check=True)
    subprocess.run([sys.executable, '-m', 'demo.replay', '--check'], cwd=ROOT, check=True)
    subprocess.run([sys.executable, 'scripts/checksums.py'], cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
