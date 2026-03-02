"""
PREPROCESS - Fixed for Pandas 3.x
"""

import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler, LabelEncoder
import joblib, os

os.makedirs("models", exist_ok=True)

df = pd.read_csv("dynamic_supply_chain_logistics_dataset.csv")

# ── 1. Parse Timestamp ────────────────────────────────────────────
df['timestamp']   = pd.to_datetime(df['timestamp'])
df['hour']        = df['timestamp'].dt.hour
df['day_of_week'] = df['timestamp'].dt.dayofweek
df['month']       = df['timestamp'].dt.month
df['is_weekend']  = (df['day_of_week'] >= 5).astype(int)
df = df.drop(columns=['timestamp'])
print("[✅] Timestamp parsed")

# ── 2. Feature Engineering ────────────────────────────────────────
df['is_delayed']        = (df['eta_variation_hours'] > 2).astype(int)
fuel_mean               = df['fuel_consumption_rate'].mean()
fuel_std                = df['fuel_consumption_rate'].std()
df['fuel_anomaly_score']= (df['fuel_consumption_rate'] - fuel_mean) / (fuel_std + 1e-9)
df['congestion_risk']   = (df['traffic_congestion_level'] * abs(df['eta_variation_hours'])).round(4)
inventory_mean          = df['warehouse_inventory_level'].mean()
df['inventory_stress']  = (inventory_mean - df['warehouse_inventory_level']).clip(lower=0)
df['lat_delta']         = df['vehicle_gps_latitude'].diff().abs().fillna(0)
df['lon_delta']         = df['vehicle_gps_longitude'].diff().abs().fillna(0)
df['gps_movement']      = np.sqrt(df['lat_delta']**2 + df['lon_delta']**2).round(6)
df = df.drop(columns=['lat_delta', 'lon_delta'])
print("[✅] Features engineered")

# ── 3. Encode Categoricals ────────────────────────────────────────
cat_cols = df.select_dtypes(include=['object', 'category', 'str']).columns.tolist()
le_dict = {}
for col in cat_cols:
    le = LabelEncoder()
    df[col] = le.fit_transform(df[col].astype(str))
    le_dict[col] = le
    print(f"[✅] Encoded: {col}")

joblib.dump(le_dict, "models/label_encoders.pkl")

# ── 4. Fix: Fill NaN without inplace (pandas 3.x compatible) ──────
numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
for col in numeric_cols:
    df[col] = df[col].fillna(df[col].median())   # ← FIXED LINE

print("[✅] Nulls filled")

# ── 5. Feature Set ────────────────────────────────────────────────
feature_cols = df.select_dtypes(include=[np.number]).columns.tolist()
print(f"\n[✅] Final features ({len(feature_cols)}): {feature_cols}")

# ── 6. Scale ──────────────────────────────────────────────────────
scaler   = StandardScaler()
X_scaled = scaler.fit_transform(df[feature_cols])

# ── 7. Save All ───────────────────────────────────────────────────
joblib.dump(scaler,       "models/scaler.pkl")
joblib.dump(feature_cols, "models/feature_cols.pkl")
np.save("models/X_scaled.npy", X_scaled)
df.to_csv("preprocessed_data.csv", index=False)

print(f"\n✅ Preprocessing Done! Shape: {X_scaled.shape}")
print("   models/scaler.pkl        ✅")
print("   models/feature_cols.pkl  ✅")
print("   models/X_scaled.npy      ✅")
print("   preprocessed_data.csv    ✅")
print("\n   Now run: python train.py")