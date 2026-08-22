import db
from datetime import datetime

conn = db.get_connection()

cols = [r["name"] for r in conn.execute("PRAGMA table_info(matches)")]
if "iso_date" not in cols:
    conn.execute("ALTER TABLE matches ADD COLUMN iso_date TEXT")
    conn.commit()

rows = conn.execute("SELECT id, match_date FROM matches").fetchall()
for r in rows:
    raw = r["match_date"]
    fmt = "%d/%m/%Y" if len(raw.split("/")[-1]) == 4 else "%d/%m/%y"
    iso = datetime.strptime(raw, fmt).date().isoformat()
    conn.execute("UPDATE matches SET iso_date = ? WHERE id = ?", (iso, r["id"]))
conn.commit()

print(f"Converted {len(rows)} dates")
print("Earliest:", conn.execute("SELECT MIN(iso_date) AS d FROM matches").fetchone()["d"])
print("Latest:  ", conn.execute("SELECT MAX(iso_date) AS d FROM matches").fetchone()["d"])
conn.close()