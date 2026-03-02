"""
EDA - Exploratory Data Analysis
Dataset: dynamic_supply_chain_logistics_dataset.csv
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import warnings
warnings.filterwarnings("ignore")

df = pd.read_csv("dynamic_supply_chain_logistics_dataset.csv")

print("=" * 65)
print("DATASET OVERVIEW")
print("=" * 65)
print(f"  Rows     : {df.shape[0]}")
print(f"  Columns  : {df.shape[1]}")
print(f"\nColumn Names:\n{list(df.columns)}")
print(f"\nDtypes:\n{df.dtypes}")
print(f"\nNull Values:\n{df.isnull().sum()}")
print(f"\nBasic Stats:\n{df.describe().T}")

# ── Parse timestamp ──────────────────────────────────────────────
df['timestamp'] = pd.to_datetime(df['timestamp'])
print(f"\nDate Range: {df['timestamp'].min()} → {df['timestamp'].max()}")

# ── Numeric columns ──────────────────────────────────────────────
numeric_cols = [
    'vehicle_gps_latitude',
    'vehicle_gps_longitude',
    'fuel_consumption_rate',
    'eta_variation_hours',
    'traffic_congestion_level',
    'warehouse_inventory_level'
]
# Add any remaining numeric columns automatically
extra_numeric = df.select_dtypes(include=[np.number]).columns.tolist()
numeric_cols = list(dict.fromkeys(numeric_cols + extra_numeric))  # deduplicate

# ── Distribution Plots ───────────────────────────────────────────
fig, axes = plt.subplots(len(numeric_cols), 2, figsize=(14, 4 * len(numeric_cols)))
if len(numeric_cols) == 1:
    axes = [axes]

for i, col in enumerate(numeric_cols):
    data = df[col].dropna()
    axes[i][0].hist(data, bins=40, color='steelblue', edgecolor='white')
    axes[i][0].set_title(f"Distribution: {col}")
    axes[i][1].boxplot(data, patch_artist=True,
                       boxprops=dict(facecolor='lightcoral'))
    axes[i][1].set_title(f"Boxplot: {col}")

plt.tight_layout()
plt.savefig("eda_distributions.png", dpi=120)
plt.close()
print("\n[Saved] eda_distributions.png")

# ── Correlation Heatmap ──────────────────────────────────────────
plt.figure(figsize=(12, 8))
corr = df[numeric_cols].corr()
sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdYlGn", linewidths=0.5)
plt.title("Feature Correlation Heatmap")
plt.tight_layout()
plt.savefig("eda_correlation.png", dpi=120)
plt.close()
print("[Saved] eda_correlation.png")

# ── IQR Outlier Summary ──────────────────────────────────────────
print("\n=== OUTLIER SUMMARY ===")
rows = []
for col in numeric_cols:
    Q1, Q3 = df[col].quantile(0.25), df[col].quantile(0.75)
    IQR = Q3 - Q1
    n_out = df[(df[col] < Q1 - 1.5*IQR) | (df[col] > Q3 + 1.5*IQR)].shape[0]
    pct = n_out / len(df) * 100
    rows.append({"Feature": col, "Outliers": n_out, "Pct": round(pct, 2)})
    print(f"  {col:45s} → {n_out:5d}  ({pct:.1f}%)")

pd.DataFrame(rows).to_csv("eda_outlier_summary.csv", index=False)
print("\n[Saved] eda_outlier_summary.csv")
print("✅ EDA Done. Run preprocess.py next.")