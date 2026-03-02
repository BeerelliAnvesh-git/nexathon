"""
TRAIN - Anomaly Detection Models
3 Models: Isolation Forest + LOF + PCA Reconstruction
"""

import numpy as np
import pandas as pd
import joblib, os
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.decomposition import PCA
import matplotlib.pyplot as plt

os.makedirs("models", exist_ok=True)

X            = np.load("models/X_scaled.npy")
feature_cols = joblib.load("models/feature_cols.pkl")

print(f"Training on {X.shape[0]} samples, {X.shape[1]} features\n")

# ── Model 1: Isolation Forest ─────────────────────────────────────
print("[Training] Isolation Forest...")
iso_forest = IsolationForest(
    n_estimators=200,
    contamination=0.05,
    random_state=42,
    n_jobs=-1
)
iso_forest.fit(X)
iso_scores = iso_forest.decision_function(X)
iso_labels = iso_forest.predict(X)
joblib.dump(iso_forest, "models/isolation_forest.pkl")
print(f"  Anomalies: {(iso_labels==-1).sum()}  ({(iso_labels==-1).mean()*100:.1f}%)")

# ── Model 2: LOF ──────────────────────────────────────────────────
print("\n[Training] Local Outlier Factor...")
lof = LocalOutlierFactor(
    n_neighbors=20,
    contamination=0.05,
    novelty=True,
    n_jobs=-1
)
lof.fit(X)
lof_scores = lof.decision_function(X)
lof_labels = lof.predict(X)
joblib.dump(lof, "models/lof.pkl")
print(f"  Anomalies: {(lof_labels==-1).sum()}  ({(lof_labels==-1).mean()*100:.1f}%)")

# ── Model 3: PCA Reconstruction ───────────────────────────────────
print("\n[Training] PCA Reconstruction Model...")
N_COMPONENTS = min(10, X.shape[1])
pca = PCA(n_components=N_COMPONENTS, random_state=42)
X_reduced     = pca.fit_transform(X)
X_recon       = pca.inverse_transform(X_reduced)
recon_errors  = np.mean((X - X_recon) ** 2, axis=1)
pca_threshold = np.percentile(recon_errors, 95)
pca_labels    = np.where(recon_errors > pca_threshold, -1, 1)
joblib.dump(pca, "models/pca_model.pkl")
np.save("models/pca_threshold.npy", pca_threshold)
print(f"  Threshold : {pca_threshold:.6f}")
print(f"  Anomalies : {(pca_labels==-1).sum()}  ({(pca_labels==-1).mean()*100:.1f}%)")

# ── Ensemble Voting ───────────────────────────────────────────────
print("\n[Ensembling] Majority vote (2/3 models)...")
votes = (
    (iso_labels == -1).astype(int) +
    (lof_labels == -1).astype(int) +
    (pca_labels == -1).astype(int)
)
ensemble_labels = np.where(votes >= 2, -1, 1)
print(f"  Ensemble anomalies: {(ensemble_labels==-1).sum()}  ({(ensemble_labels==-1).mean()*100:.1f}%)")

# ── Save Results ──────────────────────────────────────────────────
df = pd.read_csv("preprocessed_data.csv")
df["iso_label"]      = iso_labels
df["iso_score"]      = iso_scores
df["lof_label"]      = lof_labels
df["lof_score"]      = lof_scores
df["pca_error"]      = recon_errors
df["pca_label"]      = pca_labels
df["ensemble_label"] = ensemble_labels
df["anomaly_votes"]  = votes
df.to_csv("anomaly_results.csv", index=False)
print("\n[✅ Saved] anomaly_results.csv")

# ── 2D Visualization ──────────────────────────────────────────────
pca2d  = PCA(n_components=2, random_state=42)
X_2d   = pca2d.fit_transform(X)
colors = np.where(ensemble_labels == -1, 'red', 'steelblue')

plt.figure(figsize=(11, 6))
plt.scatter(X_2d[:,0], X_2d[:,1], c=colors, alpha=0.4, s=12)
plt.scatter([],[], c='red',      label='Anomaly', s=40)
plt.scatter([],[], c='steelblue',label='Normal',  s=40)
plt.legend(fontsize=12)
plt.title("Supply Chain Anomaly Detection — PCA 2D View", fontsize=13, fontweight='bold')
plt.xlabel("PC1"); plt.ylabel("PC2")
plt.tight_layout()
plt.savefig("anomaly_visualization.png", dpi=120)
plt.close()
print("[✅ Saved] anomaly_visualization.png")
print("\n✅ Training Done. Run evalute.py next.")