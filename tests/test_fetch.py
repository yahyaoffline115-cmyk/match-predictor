import db
import fetch

SAMPLE = """Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,HTR,HS,AS,HST,AST,HF,AF,HC,AC,HY,AY,HR,AR,B365H,B365D,B365A
E0,15/08/2026,20:00,Liverpool,Bournemouth,4,2,H,1,0,H,19,10,10,3,7,10,6,7,1,2,0,0,1.3,6,9
E0,16/08/2026,15:00,Aston Villa,Newcastle,0,0,D,0,0,D,3,16,1,3,11,13,3,10,2,3,1,0,2.4,3.4,2.9
E0,17/08/2026,16:30,Arsenal,Man United,,,,,,,,,,,,,,,,,,,2,3.6,3.7
"""


def test_dates():
    assert fetch.to_iso("16/08/2026") == "2026-08-16"
    assert fetch.to_iso("08/08/15") == "2015-08-08"


def test_parse_skips_unplayed_and_cleans_values():
    rows = fetch.parse_season("2627", SAMPLE)
    assert len(rows) == 2  # Arsenal v Man United has no result yet
    liverpool = rows[0]
    assert liverpool[:5] == ("2627", "15/08/2026", "2026-08-15", "Liverpool", "Bournemouth")
    assert liverpool[5:8] == (4, 2, "H")
    assert all(not hasattr(v, "dtype") for v in liverpool)  # plain Python for sqlite


def test_insert_is_safe_to_repeat():
    rows = fetch.parse_season("2627", SAMPLE)
    before = db.count_matches()
    assert db.insert_matches(rows) == 2
    assert db.insert_matches(rows) == 0
    assert db.count_matches() == before + 2
    assert db.latest_match_date() >= "2026-08-16"
