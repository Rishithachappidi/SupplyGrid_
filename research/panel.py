"""Generate a small fictional supplier panel with a known onset mechanism."""
import numpy as np
import pandas as pd


def make_panel(seed=57, days=180, suppliers=60):
    rng = np.random.default_rng(seed)
    records = []
    dates = pd.date_range('2031-01-01', periods=days + 7)
    for supplier in range(suppliers):
        first_record = len(records)
        region = ('North', 'South', 'East', 'West')[supplier % 4]
        reliability = rng.uniform(.72, .99)
        lead_time = int(rng.integers(2, 15))
        weather = np.zeros(len(dates))
        congestion = np.zeros(len(dates))
        onsets = np.zeros(len(dates), dtype=int)
        active_until = -1
        for i in range(len(dates)):
            if i:
                weather[i] = np.clip(.8 * weather[i-1] + rng.normal(.07, .15), 0, 1)
                congestion[i] = np.clip(.85 * congestion[i-1] + rng.normal(.05, .12), 0, 1)
            log_odds = -6.15 + 2.7 * (1 - reliability) + 2.8 * weather[i] + 1.8 * congestion[i]
            if i > active_until and rng.random() < 1 / (1 + np.exp(-log_odds)):
                onsets[i] = 1
                active_until = i + 2
            if i >= days or i <= active_until:
                continue
            records.append(dict(
                supplier_id=f'S{supplier:03d}', region=region, date=dates[i],
                reliability_score=reliability, lead_time_days=lead_time,
                weather_signal=weather[i], congestion_signal=congestion[i],
                delay_rate_7d=float(np.clip(congestion[max(0, i-6):i+1].mean()
                                          + rng.normal(0, .08), 0, 1)),
                onsets_30d=int(onsets[max(0, i-29):i+1].sum()),
                label_window_end=dates[i+7], origin_index=i,
            ))
        # Labels are created only after the complete sequence is generated.
        for row in records[first_record:]:
            i = row.pop('origin_index')
            row['disruption_risk'] = int(onsets[i+1:i+8].any())
    return pd.DataFrame(records)
