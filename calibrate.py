import db
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.metrics import log_loss, accuracy_score

FEATURES = ["home_form", "away_form", "home_gf", "away_gf",
            "home_ga", "away_ga", "home_sot", "away_sot",
            "home_rest", "away_rest",
            "home_venue_form", "away_venue_form", "h2h", "stage"]

def load():
    conn = db.get_connection()
    rows = conn.execute("""
        SELECT m.iso_date, m.odds_h, m.odds_d, m.odds_a,
               f.home_form, f.away_form, f.home_gf, f.away_gf,
               f.home_ga, f.away_ga, f.home_sot, f.away_sot,
               f.home_rest, f.away_rest,
               f.home_venue_form, f.away_venue_form, f.h2h, f.stage,
               f.result
        FROM features f JOIN matches m ON m.id = f.match_id
        ORDER BY m.iso_date
    """).fetchall()
    conn.close()
    return pd.DataFrame([dict(r) for r in rows])

df = load().dropna(subset=FEATURES + ["result"])

train = df[df.iso_date < "2022-08-01"]
calib = df[(df.iso_date >= "2022-08-01") & (df.iso_date < "2023-08-01")]
test  = df[df.iso_date >= "2023-08-01"]

print(f"Train: {len(train)}  Calibrate: {len(calib)}  Test: {len(test)}")

base = RandomForestClassifier(n_estimators=300, max_depth=8,
                             min_samples_leaf=20, random_state=42, n_jobs=-1)
base.fit(train[FEATURES], train["result"])

cal = CalibratedClassifierCV(FrozenEstimator(base), method="sigmoid")
cal.fit(calib[FEATURES], calib["result"])

raw_p = base.predict_proba(test[FEATURES])
cal_p = cal.predict_proba(test[FEATURES])

print("\n--- CALIBRATION ---")
print(f"Raw log loss:        {log_loss(test['result'], raw_p, labels=base.classes_):.4f}")
print(f"Calibrated log loss: {log_loss(test['result'], cal_p, labels=cal.classes_):.4f}")
print(f"Raw accuracy:        {accuracy_score(test['result'], base.predict(test[FEATURES])):.3f}")
print(f"Calibrated accuracy: {accuracy_score(test['result'], cal.predict(test[FEATURES])):.3f}")

print("\n--- RELIABILITY (home win) ---")
h_idx = list(cal.classes_).index("H")
p_home = cal_p[:, h_idx]
actual = (test["result"] == "H").astype(int).values

bins = [(0.0, 0.3), (0.3, 0.4), (0.4, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 1.01)]
for lo, hi in bins:
    mask = (p_home >= lo) & (p_home < hi)
    if mask.sum() >= 10:
        print(f"  predicted {lo:.0%}-{hi:.0%}: actual {actual[mask].mean():.1%}  (n={mask.sum()})")

print("\n--- SAMPLE PREDICTIONS ---")
for i in range(5):
    lbl = dict(zip(cal.classes_, cal_p[i]))
    print(f"  H {lbl['H']:.0%}  D {lbl['D']:.0%}  A {lbl['A']:.0%}   actual: {test['result'].iloc[i]}")