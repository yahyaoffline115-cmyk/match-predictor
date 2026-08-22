import db
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator

FEATURES = ["home_form", "away_form", "home_gf", "away_gf",
            "home_ga", "away_ga", "home_sot", "away_sot",
            "home_rest", "away_rest",
            "home_venue_form", "away_venue_form", "h2h", "stage"]

def load():
    conn = db.get_connection()
    rows = conn.execute("""
        SELECT m.iso_date,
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

fit = df[df.iso_date < "2024-08-01"]
cal_set = df[df.iso_date >= "2024-08-01"]

base = RandomForestClassifier(n_estimators=300, max_depth=8,
                              min_samples_leaf=20, random_state=42, n_jobs=-1)
base.fit(fit[FEATURES], fit["result"])

model = CalibratedClassifierCV(FrozenEstimator(base), method="sigmoid")
model.fit(cal_set[FEATURES], cal_set["result"])

joblib.dump({"model": model, "features": FEATURES}, "model.joblib")
print(f"Model trained on {len(fit)} matches, calibrated on {len(cal_set)}")
print("Saved to model.joblib")