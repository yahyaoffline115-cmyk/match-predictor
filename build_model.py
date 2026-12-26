"""Train the calibrated random forest and save it to model.joblib.

    python fetch.py && python features.py && python build_model.py

The forest is fitted on every complete season except the latest one, which
is held out to calibrate the probabilities (sigmoid / Platt scaling, chosen
over isotonic in RESULTS.md). The season in progress isn't used for
training; the API uses its results only as form inputs.
"""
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

SEASON_LENGTH = 380  # 20 teams x 38 matches


def load():
    conn = db.get_connection()
    rows = conn.execute("""
        SELECT m.season, m.iso_date,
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


def split(df):
    played = df.groupby("season").size()
    complete = sorted(s for s, n in played.items() if n >= SEASON_LENGTH)
    cal_season = complete[-1]
    clean = df.dropna(subset=FEATURES + ["result"])
    fit = clean[clean.season < cal_season]
    cal_set = clean[clean.season == cal_season]
    return fit, cal_set, cal_season


if __name__ == "__main__":
    fit, cal_set, cal_season = split(load())

    base = RandomForestClassifier(n_estimators=300, max_depth=8,
                                  min_samples_leaf=20, random_state=42, n_jobs=-1)
    base.fit(fit[FEATURES], fit["result"])

    model = CalibratedClassifierCV(FrozenEstimator(base), method="sigmoid")
    model.fit(cal_set[FEATURES], cal_set["result"])

    joblib.dump({"model": model, "features": FEATURES}, "model.joblib")
    print(f"Model trained on {len(fit)} matches "
          f"(seasons {fit.season.min()}-{fit.season.max()}), "
          f"calibrated on {len(cal_set)} from {cal_season}")
    print("Saved to model.joblib")
