import db
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, log_loss, confusion_matrix, classification_report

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

CUTOFF = "2023-08-01"
train = df[df.iso_date < CUTOFF]
test = df[df.iso_date >= CUTOFF]

print(f"Train: {len(train)} matches (through {CUTOFF})")
print(f"Test:  {len(test)} matches")

X_train, y_train = train[FEATURES], train["result"]
X_test, y_test = test[FEATURES], test["result"]

model = RandomForestClassifier(
    n_estimators=300, max_depth=8, min_samples_leaf=20,
    random_state=42, n_jobs=-1
)
model.fit(X_train, y_train)

pred = model.predict(X_test)
proba = model.predict_proba(X_test)

print("\n--- RESULTS ---")
print(f"Model accuracy:     {accuracy_score(y_test, pred):.3f}")
print(f"Model log loss:     {log_loss(y_test, proba, labels=model.classes_):.3f}")

always_home = ["H"] * len(y_test)
print(f"Always-home baseline: {accuracy_score(y_test, always_home):.3f}")

book = test.apply(lambda r: min(
    [("H", r.odds_h), ("D", r.odds_d), ("A", r.odds_a)], key=lambda t: t[1]
)[0], axis=1)
print(f"Bookmaker favourite:  {accuracy_score(y_test, book):.3f}")

print("\nPer-class:")
print(classification_report(y_test, pred, zero_division=0))

print("Confusion matrix (rows=actual, cols=predicted):")
print(pd.DataFrame(
    confusion_matrix(y_test, pred, labels=model.classes_),
    index=model.classes_, columns=model.classes_
))

print("\nFeature importance:")
for name, imp in sorted(zip(FEATURES, model.feature_importances_),
                        key=lambda t: -t[1]):
    print(f"  {name:18s} {imp:.3f}")