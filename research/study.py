"""Chronological model comparison, diagnostics, and a forecast-to-action simulation."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score, brier_score_loss, confusion_matrix,
    precision_recall_curve, roc_auc_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from research.panel import make_panel

GROUPS = {
    'supplier profile': ['reliability_score', 'lead_time_days', 'region'],
    'operating conditions': ['weather_signal', 'congestion_signal'],
    'recent history': ['delay_rate_7d', 'onsets_30d'],
}
FEATURES = [feature for group in GROUPS.values() for feature in group]
TARGET = 'disruption_risk'
ROOT = Path(__file__).resolve().parents[1]


def split_panel(frame):
    panel = frame.assign(date=pd.to_datetime(frame.date), label_window_end=pd.to_datetime(frame.label_window_end))
    if (panel.duplicated(['supplier_id', 'date']).any()
            or not panel[TARGET].isin([0, 1]).all()
            or not (panel.label_window_end - panel.date).dt.days.eq(7).all()):
        raise ValueError('Expected unique binary supplier-day outcomes with a seven-day target')
    days = sorted(panel.date.unique())
    if len(days) < 40:
        raise ValueError('At least 40 forecast dates are required for this split')
    validation_start, test_start = days[len(days) * 3 // 5], days[len(days) * 4 // 5]
    train = panel.loc[panel.label_window_end < validation_start]
    valid = panel.loc[(panel.date >= validation_start) & (panel.label_window_end < test_start)]
    test = panel.loc[panel.date >= test_start]
    return train, valid, test


def fit_model(classifier, train, features):
    numeric = [feature for feature in features if feature != 'region']
    transforms = [('numeric', StandardScaler(), numeric)]
    if 'region' in features:
        transforms.append(('region', OneHotEncoder(handle_unknown='ignore'), ['region']))
    model = make_pipeline(ColumnTransformer(transforms), classifier)
    return model.fit(train[features], train[TARGET])


def alert_threshold(labels, scores):
    # Scan all distinct validation scores. Choose maximum recall subject to the
    # 10% validation false-positive cap, then choose the stricter threshold.
    # A threshold above one represents the explicit no-alert operating point.
    labels, scores = np.asarray(labels), np.asarray(scores)
    order = np.argsort(-scores, kind='stable')
    labels, scores = labels[order], scores[order]
    ends = np.flatnonzero(np.r_[scores[:-1] != scores[1:], True])
    feasible = ends[np.cumsum(labels == 0)[ends] <= .10 * np.sum(labels == 0)]
    if not len(feasible):
        return 2.0
    return float(scores[feasible[np.argmax(np.cumsum(labels == 1)[feasible])]])


def score(labels, scores, threshold):
    tn, fp, fn, tp = confusion_matrix(labels, scores >= threshold, labels=[0, 1]).ravel()
    return dict(average_precision=float(average_precision_score(labels, scores)),
                roc_auc=float(roc_auc_score(labels, scores)),
                brier=float(brier_score_loss(labels, scores)), threshold=threshold,
                tp=int(tp), fp=int(fp), tn=int(tn), fn=int(fn),
                recall=float(tp / (tp + fn)), precision=float(tp / max(1, tp + fp)))


def planning_policy(labels, probabilities, mild_cents, severe_cents, fee_cents):
    """Apply a forecast-driven reserve policy to a declared what-if cost matrix."""
    labels, probabilities = np.asarray(labels), np.asarray(probabilities)
    benefit = severe_cents - mild_cents
    reserve = probabilities * benefit > fee_cents
    cost = labels * np.where(reserve, mild_cents, severe_cents) + reserve * fee_cents
    return dict(reserved=int(reserve.sum()), events_covered=int(labels[reserve].sum()),
                mean_cost_cents=float(cost.mean()))


def compare(frame):
    train, valid, test = split_panel(frame)
    methods = {
        'logistic': LogisticRegression(max_iter=500),
        'random forest': RandomForestClassifier(n_estimators=120, max_depth=8, min_samples_leaf=20,
                                                random_state=57, n_jobs=1),
        'XGBoost': XGBClassifier(n_estimators=120, max_depth=3, learning_rate=.05,
                                 subsample=.8, random_state=57, n_jobs=1),
    }
    labels = test[TARGET]
    prevalence = float(train[TARGET].mean())
    scores = {'prevalence': np.full(len(test), prevalence)}
    metrics = {'prevalence': score(labels, scores['prevalence'],
                                  alert_threshold(valid[TARGET], np.full(len(valid), prevalence)))}
    features = {}
    for name, classifier in methods.items():
        model = fit_model(classifier, train, FEATURES)
        validation_scores = model.predict_proba(valid[FEATURES])[:, 1]
        scores[name] = model.predict_proba(test[FEATURES])[:, 1]
        metrics[name] = score(labels, scores[name], alert_threshold(valid[TARGET], validation_scores))
        importance = permutation_importance(model, valid[FEATURES], valid[TARGET], scoring='average_precision',
                                            n_repeats=5, random_state=57, n_jobs=1)
        features[name] = {feature: float(value) for feature, value in zip(FEATURES, importance.importances_mean)}
    ablation = {}
    for removed in ['none', *GROUPS]:
        kept = [feature for feature in FEATURES if feature not in GROUPS.get(removed, [])]
        model = fit_model(LogisticRegression(max_iter=500), train, kept)
        ablation[removed] = float(average_precision_score(valid[TARGET], model.predict_proba(valid[kept])[:, 1]))
    cases = json.loads((ROOT / 'demo/results.json').read_bytes())['cases']
    event_costs = [event['revised']['objective']['optimized']['cost_cents']
                   for event in next(case for case in cases if case['id'] == 'extended')['events']]
    policy_inputs = dict(mild_cents=event_costs[0], severe_cents=event_costs[1], fee_cents=2000)
    policy = {name: planning_policy(labels, probability, **policy_inputs)
              for name, probability in {**scores, 'never reserve': np.zeros(len(test)),
                                        'always reserve': np.ones(len(test)), 'perfect foresight': labels}.items()}
    classified = test.assign(alert=scores['XGBoost'] >= metrics['XGBoost']['threshold'])
    errors = {}
    for region, rows in classified.groupby('region'):
        actual = rows[TARGET].astype(bool)
        errors[region] = dict(rows=len(rows), positives=int(actual.sum()),
                              missed=int((actual & ~rows.alert).sum()),
                              false_alerts=int((~actual & rows.alert).sum()))
    report = dict(
        splits={name: dict(rows=len(part), positives=int(part[TARGET].sum()), prevalence=float(part[TARGET].mean()),
                           start=part.date.min().date().isoformat(), end=part.date.max().date().isoformat())
                for name, part in zip(('train', 'validation', 'test'), (train, valid, test))},
        rows_purged=len(frame) - len(train) - len(valid) - len(test),
        missing_features={column: int(frame[column].isna().sum()) for column in FEATURES},
        metrics=metrics, validation_permutation_ap_drop=features, validation_logistic_ablation=ablation,
        xgboost_test_errors_by_region=errors, policy_cost_inputs=policy_inputs, policy=policy,
    )
    return report, test, scores


def plots(frame, report, test, scores):
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(2, 2, figsize=(11, 7), layout='constrained')
    dates = pd.to_datetime(frame.date)
    weekly = frame.set_index(dates)[TARGET].resample('W').mean()
    axes[0, 0].plot(weekly.index, weekly, color='#2548b8')
    axes[0, 0].tick_params(axis='x', rotation=20)
    axes[0, 0].set(title='Weekly positive-label rate', ylabel='Share of supplier-days')
    axes[0, 1].axhline(test[TARGET].mean(), color='#51617a', linestyle='--', label='test prevalence')
    for name, values in scores.items():
        if name == 'prevalence':
            continue
        precision, recall, _ = precision_recall_curve(test[TARGET], values)
        axes[0, 1].step(recall[::-1], precision[::-1], where='pre', label=name)
    axes[0, 1].set(title='Precision and recall on the later test period', xlabel='Recall', ylabel='Precision')
    axes[0, 1].legend(fontsize=8)
    importance = pd.Series(report['validation_permutation_ap_drop']['logistic']).sort_values()
    axes[1, 0].barh(importance.index, importance, color='#2548b8')
    axes[1, 0].set(title='Logistic model feature importance', xlabel='Validation AP drop after permutation')
    policies = report['policy']
    axes[1, 1].barh(list(policies), [row['mean_cost_cents'] / 100 for row in policies.values()], color='#2b7770')
    axes[1, 1].invert_yaxis()
    axes[1, 1].set(title='Hypothetical reserve-policy cost', xlabel='Mean modeled USD per supplier-day')
    return figure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, help='Optional archived future_test.csv for retrospective comparison')
    parser.add_argument('--plot', type=Path)
    args = parser.parse_args()
    frame = pd.read_csv(args.archive) if args.archive else make_panel()
    report, test, scores = compare(frame)
    if args.archive:
        report['scope'] = 'Retrospective split within the already inspected synthetic archive'
        report['input_sha256'] = hashlib.sha256(args.archive.read_bytes()).hexdigest()
    if args.plot:
        plots(frame, report, test, scores).savefig(args.plot, dpi=150)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
