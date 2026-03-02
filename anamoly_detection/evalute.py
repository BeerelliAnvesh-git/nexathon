"""
EVALUATE - Anomaly Analysis & Risk Scoring
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

df = pd.read_csv("anomaly_results.csv")

anomalies = df[df['ensemble_label'] == -1]
normal    = df[df['ensemble_label'] ==  1]

print("=" * 60)
print("ANOMALY ANALYSIS REPORT")
print("=" * 60)
print(f"  Total    : {len(df)}")
print(f"  Anomalies: {len(anomalies)} ({len(anomalies)/len(df)*100:.1f}%)")
print(f"  Normal   : {len(normal)}")

# ── Feature Comparison: Anomaly vs Normal ─────────────────────────
target_features = [
    'fuel_consumption_rate',
    'eta_variation_hours',
    'traffic_congestion_level',
    'warehouse_inventory_level',
    'congestion_risk',
    'fuel_anomaly_score',
    'inventory_stress',
    'gps_movement',
    'is_delayed'
]

rows = []
for col in target_features:
    if col not in df.columns:
        continue
    a_mean = anomalies[col].mean()
    n_mean = normal[col].mean()
    diff   = (a_mean - n_mean) / (abs(n_mean) + 1e-9) * 100
    rows.append({"Feature": col,
                 "Normal_Mean": round(n_mean, 3),
                 "Anomaly_Mean": round(a_mean, 3),
                 "Diff_Pct": round(diff, 1)})

summary = pd.DataFrame(rows).sort_values("Diff_Pct", key=abs, ascending=False)
print(f"\nTop Anomaly-Driving Features:\n{summary.to_string(index=False)}")
summary.to_csv("feature_comparison.csv", index=False)

# ── Reconstruction Error Distribution ─────────────────────────────
plt.figure(figsize=(10, 4))
plt.hist(normal['pca_error'],    bins=60, alpha=0.7, label='Normal',  color='steelblue')
plt.hist(anomalies['pca_error'], bins=60, alpha=0.7, label='Anomaly', color='red')
plt.xlabel("PCA Reconstruction Error")
plt.ylabel("Count")
plt.title("Normal vs Anomaly — Reconstruction Error")
plt.legend()
plt.tight_layout()
plt.savefig("recon_error_distribution.png", dpi=120)
plt.close()
print("\n[✅ Saved] recon_error_distribution.png")

# ── Feature Importance Chart ──────────────────────────────────────
top10 = summary.nlargest(10, 'Diff_Pct', keep='all').head(10)
plt.figure(figsize=(10, 5))
plt.barh(top10['Feature'], top10['Diff_Pct'].abs(), color='tomato')
plt.xlabel("Absolute % Difference (Anomaly vs Normal)")
plt.title("Top Features Driving Anomalies")
plt.tight_layout()
plt.savefig("feature_importance.png", dpi=120)
plt.close()
print("[✅ Saved] feature_importance.png")

# ── Compute Risk Score 0-100 ──────────────────────────────────────
max_err = df['pca_error'].max()
df['risk_score'] = (
    df['anomaly_votes'] / 3 * 50 +
    df['pca_error'] / (max_err + 1e-9) * 50
).round(2)

# Risk Level Labels
df['risk_level'] = pd.cut(
    df['risk_score'],
    bins=[-1, 30, 60, 101],
    labels=['LOW', 'MEDIUM', 'HIGH']
)

high_risk = df[df['risk_score'] > 60].sort_values('risk_score', ascending=False)
print(f"\n🚨 HIGH RISK records (score > 60): {len(high_risk)}")
print(high_risk[['risk_score','risk_level','anomaly_votes',
                 'eta_variation_hours','fuel_consumption_rate']].head(10).to_string())

df.to_csv("final_anomaly_results.csv", index=False)
print("\n[✅ Saved] final_anomaly_results.csv  ← Use this for the dashboard & API")
print("✅ Evaluation Done. Run api.py next.")

# ── Confusion Matrix (using IQR as pseudo ground truth) ──────────
import joblib
feature_cols = joblib.load("models/feature_cols.pkl")
from sklearn.metrics import confusion_matrix, classification_report, ConfusionMatrixDisplay

# Use IQR-based outlier detection as ground truth labels
numeric_features = [col for col in feature_cols if col in df.columns]
Q1 = df[numeric_features].quantile(0.25)
Q3 = df[numeric_features].quantile(0.75)
IQR = Q3 - Q1
outlier_mask = ((df[numeric_features] < (Q1 - 1.5 * IQR)) | 
                (df[numeric_features] > (Q3 + 1.5 * IQR))).any(axis=1)

y_true = outlier_mask.astype(int)           # 1 = anomaly, 0 = normal
y_pred = (df['ensemble_label'] == -1).astype(int)

# Print report
print("\n" + "=" * 60)
print("CONFUSION MATRIX REPORT")
print("=" * 60)
print(classification_report(y_true, y_pred, target_names=['Normal', 'Anomaly']))

# Plot confusion matrix
cm = confusion_matrix(y_true, y_pred)
disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=['Normal', 'Anomaly'])

fig, ax = plt.subplots(figsize=(7, 6))
disp.plot(ax=ax, cmap='Blues', colorbar=False)
ax.set_title("Confusion Matrix — Ensemble Anomaly Detection", 
             fontsize=13, fontweight='bold')
plt.tight_layout()
plt.savefig("confusion_matrix.png", dpi=120)
plt.close()
print("\n[✅ Saved] confusion_matrix.png")