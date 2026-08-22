import db

conn = db.get_connection()

print("First 3 matches (early season, expect NULLs):")
for r in conn.execute("""
    SELECT m.iso_date, m.home_team, m.away_team, f.home_form, f.away_form, f.result
    FROM features f JOIN matches m ON m.id = f.match_id
    ORDER BY m.iso_date LIMIT 3
"""):
    print(f"  {r['iso_date']} {r['home_team']} v {r['away_team']}  "
          f"form: {r['home_form']} / {r['away_form']}  -> {r['result']}")

print("\nA mid-season match (expect real numbers):")
for r in conn.execute("""
    SELECT m.iso_date, m.home_team, m.away_team,
           f.home_form, f.away_form, f.home_gf, f.away_ga, f.home_rest, f.result
    FROM features f JOIN matches m ON m.id = f.match_id
    WHERE m.iso_date BETWEEN '2023-01-01' AND '2023-01-31' LIMIT 3
"""):
    print(f"  {r['iso_date']} {r['home_team']} v {r['away_team']}")
    print(f"     form {r['home_form']:.2f}/{r['away_form']:.2f}  "
          f"home_gf {r['home_gf']:.2f}  away_ga {r['away_ga']:.2f}  "
          f"rest {r['home_rest']}d  -> {r['result']}")

print("\nNULL counts (should only be early-season matches):")
n = conn.execute("SELECT COUNT(*) AS n FROM features WHERE home_form IS NULL").fetchone()["n"]
print(f"  home_form NULL: {n}")

conn.close()