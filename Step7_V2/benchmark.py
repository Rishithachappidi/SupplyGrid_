"""Retrospective baseline comparison on the archived synthetic evaluation."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

if __package__:
    from .risk_api import Predictor, metrics, sha, validate
else:
    from risk_api import Predictor, metrics, sha, validate


ROOT = Path(__file__).resolve().parent


def evaluate(future_path):
    future = pd.read_csv(future_path, keep_default_na=False)
    validate(future)
    protocol = json.loads((ROOT / 'evaluation' / 'protocol.json').read_bytes())
    original = json.loads((ROOT / 'evaluation' / 'future_metrics.json').read_bytes())
    development = json.loads((ROOT / 'development_report.json').read_bytes())
    model = Predictor(ROOT)

    if future.empty or future['date'].min() <= protocol['cutoff']:
        raise ValueError('Expected the archived future evaluation after the frozen cutoff')
    labels = future['disruption_risk']
    frozen = model.probability(future)
    observed = metrics(labels, frozen, model.threshold)
    for key in ('n', 'positives', 'average_precision', 'recall', 'roc_auc', 'brier'):
        if abs(observed[key] - original[key]) > 1e-8:
            raise ValueError(f'The archived {key} does not match the frozen model')

    methods = {
        'validation_prevalence': (np.full(len(future), development['validation']['prevalence']), True),
        'recent_delay_rate': (future['delay_rate_7d'], False),
        'recent_disruption_count': (future['onsets_30d'], False),
        'frozen_xgboost': (frozen, True),
    }
    return dict(
        scope='Retrospective comparison on a previously inspected synthetic future period',
        synthetic_only=True, test_rows=len(future), positives=int(labels.sum()),
        future_origin=[future['date'].min(), future['date'].max()],
        input_sha256=sha(future_path),
        methods={
            name: dict(average_precision=round(average_precision_score(labels, scores), 6),
                       roc_auc=round(roc_auc_score(labels, scores), 6),
                       brier=round(brier_score_loss(labels, scores), 6) if probabilities else None)
            for name, (scores, probabilities) in methods.items()
        },
        frozen_alert_policy=dict(threshold=model.threshold, recall=round(observed['recall'], 6),
                                 precision=round(observed['precision'], 6),
                                 false_alert_rate=round(observed['false_alert_rate'], 6)),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--future', type=Path, required=True, help='Archived future_test.csv')
    args = parser.parse_args()
    print(json.dumps(evaluate(args.future), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
