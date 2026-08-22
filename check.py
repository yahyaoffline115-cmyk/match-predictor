import db

conn = db.get_connection()

print("Sample rows:")
for r in conn.execute("SELECT match_date, home_team, away_team, fthg, ftag, ftr FROM matches LIMIT 5"):
    print(f"  {r['match_date']}  {r['home_team']} {r['fthg']}-{r['ftag']} {r['away_team']}  ({r['ftr']})")

print("\nResult distribution:")
for r in conn.execute("SELECT ftr, COUNT(*) AS n FROM matches GROUP BY ftr"):
    pct = r["n"] / 3800 * 100
    print(f"  {r['ftr']}: {r['n']} ({pct:.1f}%)")

print("\nMissing odds:")
n = conn.execute("SELECT COUNT(*) AS n FROM matches WHERE odds_h IS NULL").fetchone()["n"]
print(f"  {n} rows")

conn.close()