"""Shared loading helpers. Days are indexed 0..1565; the last HOLD days are the sealed holdout."""
import numpy as np, pandas as pd
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
HOLD = 170
def load(root=ROOT):
    h = pd.read_csv(root/'prices_hourly.csv', parse_dates=['timestamp'])
    n = pd.read_csv(root/'news.csv', parse_dates=['timestamp', 'tradable_from_bar'])
    ix = {t: i for i, t in enumerate(h.timestamp)}
    n['i'] = n.tradable_from_bar.map(ix)
    n = n.dropna(subset=['i']).copy(); n['i'] = n.i.astype(int)
    n['d'] = n.i // 12; n['b'] = n.i % 12
    n['sg'] = np.where(n.sentiment == 'positive', 1, -1)
    C = np.r_[np.log(h.open.values[0]), np.log(h.close.values)]   # C[i] = log price at the open of bar i
    return h, n, C
