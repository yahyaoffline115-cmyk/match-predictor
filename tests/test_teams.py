import db
import teams as T

# football-data.org names for every club in our data since 2015-16
FD_ORG_NAMES = {
    "Arsenal FC": "Arsenal", "Aston Villa FC": "Aston Villa",
    "AFC Bournemouth": "Bournemouth", "Brentford FC": "Brentford",
    "Brighton & Hove Albion FC": "Brighton", "Burnley FC": "Burnley",
    "Cardiff City FC": "Cardiff", "Chelsea FC": "Chelsea",
    "Crystal Palace FC": "Crystal Palace", "Everton FC": "Everton",
    "Fulham FC": "Fulham", "Huddersfield Town AFC": "Huddersfield",
    "Hull City AFC": "Hull", "Ipswich Town FC": "Ipswich",
    "Leeds United FC": "Leeds", "Leicester City FC": "Leicester",
    "Liverpool FC": "Liverpool", "Luton Town FC": "Luton",
    "Manchester City FC": "Man City", "Manchester United FC": "Man United",
    "Middlesbrough FC": "Middlesbrough", "Newcastle United FC": "Newcastle",
    "Norwich City FC": "Norwich", "Nottingham Forest FC": "Nott'm Forest",
    "Sheffield United FC": "Sheffield United", "Southampton FC": "Southampton",
    "Stoke City FC": "Stoke", "Sunderland AFC": "Sunderland",
    "Swansea City AFC": "Swansea", "Tottenham Hotspur FC": "Tottenham",
    "Watford FC": "Watford", "West Bromwich Albion FC": "West Brom",
    "West Ham United FC": "West Ham", "Wolverhampton Wanderers FC": "Wolves",
}


def known():
    conn = db.get_connection()
    rows = conn.execute(
        "SELECT home_team AS t FROM matches UNION SELECT away_team FROM matches").fetchall()
    conn.close()
    return {r["t"] for r in rows}


def test_every_club_in_our_data_maps():
    k = known()
    for fd_name, ours in FD_ORG_NAMES.items():
        assert T.to_dataset_name({"name": fd_name}, k) == ours, fd_name
    # and the list really covers the whole database
    assert set(FD_ORG_NAMES.values()) == k


def test_short_name_fallback():
    assert T.to_dataset_name({"name": None, "shortName": "Man United"}, known()) == "Man United"


def test_unknown_club_returns_none():
    assert T.to_dataset_name({"name": "Coventry City FC"}, known()) is None
    # without a known set we still get the dataset-style name
    assert T.to_dataset_name("Coventry City FC") == "Coventry"


def test_suffixes():
    assert T.strip_suffix("AFC Bournemouth") == "Bournemouth"
    assert T.strip_suffix("Sunderland AFC") == "Sunderland"
    assert T.strip_suffix("Arsenal FC") == "Arsenal"
