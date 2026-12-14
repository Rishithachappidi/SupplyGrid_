"""Stage the static dashboard and its public research data for GitHub Pages."""

import argparse
from pathlib import Path
from shutil import copyfile


ROOT = Path(__file__).resolve().parents[1]
SITE_FILES = {
    'index.html': 'src/frontend/index.html',
    'SupplyGrid.html': 'src/frontend/SupplyGrid.html',
    'assets/dashboard.css': 'src/frontend/assets/dashboard.css',
    'assets/dashboard.js': 'src/frontend/assets/dashboard.js',
    'demo/results.json': 'src/backend/demo/results.json',
    'data/forecast_baselines_v2.json': 'src/backend/forecasting_v2/evaluation/baselines.json',
}


def build(output):
    for page_path, source in SITE_FILES.items():
        target = output / page_path
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(ROOT / source, target)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/site')
    build(parser.parse_args().output)
