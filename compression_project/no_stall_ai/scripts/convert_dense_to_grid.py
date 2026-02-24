#!/usr/bin/env python3
"""Convert dense drift_law_dense_summary.csv into law_drift_sensitivity.csv format."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DENSE = ROOT / 'artifacts' / 'drift_law_dense_summary.csv'
OUT_DIR = ROOT / 'artifacts' / 'law_drift_summary'
OUT = OUT_DIR / 'law_drift_sensitivity.csv'

if not DENSE.exists():
    raise SystemExit(f"Missing dense summary: {DENSE}")

df = pd.read_csv(DENSE)
# normalize column names
if 'drift' in df.columns:
    df = df.rename(columns={'drift': 'drift_requested'})
if 'heal' in df.columns:
    df = df.rename(columns={'heal': 'mean_heal_priority'})
if 'scale' not in df.columns or 'drift_requested' not in df.columns or 'mean_heal_priority' not in df.columns:
    raise SystemExit('dense CSV missing expected columns')

# group & compute mean heal per (scale, drift_requested)
g = df.groupby(['scale', 'drift_requested'], as_index=False)['mean_heal_priority'].mean()
OUT_DIR.mkdir(parents=True, exist_ok=True)
g.to_csv(OUT, index=False)
print('Wrote:', OUT)
