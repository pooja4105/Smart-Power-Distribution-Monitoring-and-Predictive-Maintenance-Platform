# train_model.py
# FIXED VERSION: produces realistic, gradual ML Risk probabilities
#
# Install: pip install scikit-learn pandas joblib
# Run:     python train_model.py
# Creates: model.joblib

import random
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

FEATURES = ["voltage", "current_amps", "temperature_c", "vibration_mm_s"]


def label_probability(v, c, t, vib):
    """
    Severity-based failure probability (real-world style noisy labels).
    Mild stress  -> low probability (e.g. 0.2)
    Severe stress-> high probability (e.g. 0.9)
    """
    score = 0.0

    # Voltage violation severity (how far outside 215-245)
    if v < 215 or v > 245:
        score += min(1.0, max(215 - v, v - 245) / 15)

    # Overcurrent severity (how far above 100A)
    if c > 100:
        score += min(1.0, (c - 100) / 30)

    # Overheat severity (how far above 80C)
    if t > 80:
        score += min(1.0, (t - 80) / 20)

    # Vibration severity (how far above 7 mm/s)
    if vib > 7:
        score += min(1.0, (vib - 7) / 5)

    # 2 or more strong violations => probability 1.0
    p = min(1.0, score / 2.0)

    # Keep probability between 5% and 95% (real data is never 0 or 1)
    return 0.05 + 0.90 * p


# ==========================================
# 1) Generate simulated training history with STOCHASTIC (noisy) labels
# ==========================================
data = []
for _ in range(10000):
    v   = round(random.uniform(200, 260), 2)
    c   = round(random.uniform(20, 130), 2)
    t   = round(random.uniform(40, 100), 2)
    vib = round(random.uniform(0.5, 12), 2)

    p = label_probability(v, c, t, vib)
    label = 1 if random.random() < p else 0   # noisy, real-world-style label
    data.append([v, c, t, vib, label])

df = pd.DataFrame(data, columns=FEATURES + ["anomaly"])

print("Dataset created:", len(df), "rows")
print("Anomaly rate: {:.1%}".format(df["anomaly"].mean()))


# ==========================================
# 2) Train / test split
# ==========================================
X = df[FEATURES]
y = df["anomaly"]
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)


# ==========================================
# 3) Train Random Forest (depth-limited => smooth probabilities)
# ==========================================
model = RandomForestClassifier(
    n_estimators=200,
    max_depth=12,         # limits tree depth -> no more exact 0/100 outputs
    min_samples_leaf=5,   # prevents pure leaves -> gradual confidence
    random_state=42,
)
model.fit(X_train, y_train)


# ==========================================
# 4) Evaluate (save these for your report / viva)
# ==========================================
y_pred = model.predict(X_test)
print("\nAccuracy:", accuracy_score(y_test, y_pred))
print("\nClassification Report:")
print(classification_report(y_test, y_pred))
print("Confusion Matrix:")
print(confusion_matrix(y_test, y_pred))


# ==========================================
# 5) Feature importance (which sensor matters most?)
# ==========================================
print("\nFeature Importance:")
for name, imp in zip(FEATURES, model.feature_importances_):
    print(f"  {name}: {imp:.3f}")


# ==========================================
# 6) Demo: prove probabilities are now GRADUAL
# ==========================================
print("\nSample ML Risk predictions:")
samples = [
    [230, 60, 60, 2],     # healthy reading
    [230, 105, 60, 2],    # mild overcurrent
    [212, 115, 88, 8],    # severe multi-fault
]
for s in samples:
    risk = model.predict_proba([s])[0][1] * 100
    print(f"  {s}  ->  ML Risk {risk:.1f}%")


# ==========================================
# 7) Save the model
# ==========================================
joblib.dump(model, "model.joblib")
print("\n✅ Model saved as model.joblib")