"""Train only on clean baseline observations from the running lab.
Usage: docker compose exec ai-engine python train_model.py"""
import json
from pathlib import Path
import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

BASE = Path('/app/data')
rows = []
for line in (BASE / 'observations.jsonl').read_text(encoding='utf8').splitlines():
    try:
        x = json.loads(line)
        if x.get('loss_pct', 100) <= 5 and x.get('latency_ms', 0) < 150:
            rows.append([x['latency_ms'], x['rtt_mdev_ms'], x['loss_pct']])
    except (ValueError, KeyError, TypeError):
        continue

if len(rows) < 30:
    raise SystemExit(f'Only {len(rows)} clean samples. Collect >=30 under stable conditions first.')

model = IsolationForest(n_estimators=150, contamination=0.05, random_state=42)
model.fit(np.asarray(rows, dtype=float))
joblib.dump(model, BASE / 'isolation_forest.joblib')
print(f'Saved anomaly model trained with {len(rows)} real baseline observations.')
