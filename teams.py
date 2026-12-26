"""Match live-feed team names to the names in our results data.

ESPN says "Manchester United" (football-data.org says "Manchester United FC");
football-data.co.uk, our training data, says "Man United". Predictions need
the last form.
"""
import re

# Normalised live-feed name -> football-data.co.uk name.
# Includes Championship clubs that could be promoted.
ALIASES = {
    "manchester city": "Man City",
    "manchester united": "Man United",
    "nottingham forest": "Nott'm Forest",
    "brighton & hove albion": "Brighton",
    "brighton and hove albion": "Brighton",
    "tottenham hotspur": "Tottenham",
    "west ham united": "West Ham",
    "wolverhampton wanderers": "Wolves",
    "newcastle united": "Newcastle",
    "leeds united": "Leeds",
    "leicester city": "Leicester",
    "ipswich town": "Ipswich",
    "luton town": "Luton",
    "norwich city": "Norwich",
    "west bromwich albion": "West Brom",
    "hull city": "Hull",
    "swansea city": "Swansea",
    "stoke city": "Stoke",
    "cardiff city": "Cardiff",
    "huddersfield town": "Huddersfield",
    "coventry city": "Coventry",
    "sheffield wednesday": "Sheffield Weds",
    "preston north end": "Preston",
    "queens park rangers": "QPR",
    "blackburn rovers": "Blackburn",
    "derby county": "Derby",
    "birmingham city": "Birmingham",
    "charlton athletic": "Charlton",
    "oxford united": "Oxford",
    "plymouth argyle": "Plymouth",
    "bournemouth": "Bournemouth",
    "nottm forest": "Nott'm Forest",
    "spurs": "Tottenham",
    "man utd": "Man United",
    "sheffield utd": "Sheffield United",
    "wolverhampton": "Wolves",
}


def strip_suffix(name):
    """'AFC Bournemouth' -> 'Bournemouth', 'Sunderland AFC' -> 'Sunderland'."""
    n = re.sub(r"^(AFC|FC)\s+", "", name.strip(), flags=re.I)
    n = re.sub(r"\s+(A\.?F\.?C\.?|F\.?C\.?)$", "", n, flags=re.I)
    return re.sub(r"\s+", " ", n)


def normalise(name):
    return strip_suffix(name).lower()


def to_dataset_name(team, known=None):
    """Team dict from the live feed (or a plain name) -> our dataset's name.

    known: optional set of names in the database. When given, names we
    can't place return None instead of a guess, so the caller can show
    "no forecast" rather than an error.
    """
    candidates = []
    if isinstance(team, dict):
        candidates = [team.get(k) for k in
                      ("name", "shortName", "short_name", "displayName", "shortDisplayName")]
    else:
        candidates = [team]

    for c in filter(None, candidates):
        n = normalise(c)
        guess = ALIASES.get(n) or strip_suffix(c)
        if known is None:
            return guess
        if guess in known:
            return guess
        # e.g. shortName "Arsenal" already matches the dataset name
        for k in known:
            if normalise(k) == n:
                return k
    return None
