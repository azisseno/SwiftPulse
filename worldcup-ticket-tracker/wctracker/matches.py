"""Seattle 2026 FIFA World Cup match schedule.

Lumen Field (officially "Seattle Stadium" during the tournament) hosts six
matches: four group-stage games, one Round of 32, and one Round of 16, in a
window running June 15 - July 6, 2026.

NOTE ON ACCURACY
----------------
Dates below reflect the best publicly reported schedule at the time of writing.
A few kickoff times and the later-round matchups were not consistently
confirmed across sources, so they are marked "TBD". This file is intentionally
the *single source of truth* for the schedule -- edit it freely as FIFA
finalizes details. Verify against the official source:
https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026

Each match dict:
    id      stable short id used by the CLI (e.g. "SEA1")
    date    ISO date (YYYY-MM-DD), local to Seattle
    kickoff local kickoff time ("TBD" if unconfirmed)
    round   "Group Stage" | "Round of 32" | "Round of 16"
    home    home/first team ("TBD" until known)
    away    away/second team ("TBD" until known)
    label   human-friendly matchup label
    note    optional extra context
"""

VENUE = "Seattle Stadium (Lumen Field)"
CITY = "Seattle, WA"
TIMEZONE = "America/Los_Angeles"

MATCHES = [
    {
        "id": "SEA1",
        "date": "2026-06-15",
        "kickoff": "TBD",
        "round": "Group Stage",
        "home": "Belgium",
        "away": "Egypt",
        "label": "Belgium vs Egypt",
        "note": "Seattle's tournament opener.",
    },
    {
        "id": "SEA2",
        "date": "2026-06-19",
        "kickoff": "TBD",
        "round": "Group Stage",
        "home": "USA",
        "away": "Australia",
        "label": "USA vs Australia",
        "note": "Host-nation match -- expect the highest demand of the six.",
    },
    {
        "id": "SEA3",
        "date": "2026-06-21",
        "kickoff": "TBD",
        "round": "Group Stage",
        "home": "TBD",
        "away": "TBD",
        "label": "Group Stage (teams TBD)",
        "note": "Matchup confirmed once group draw positions are finalized.",
    },
    {
        "id": "SEA4",
        "date": "2026-06-25",
        "kickoff": "TBD",
        "round": "Group Stage",
        "home": "TBD",
        "away": "TBD",
        "label": "Group Stage (teams TBD)",
        "note": "Matchup confirmed once group draw positions are finalized.",
    },
    {
        "id": "SEA5",
        "date": "2026-07-01",
        "kickoff": "TBD",
        "round": "Round of 32",
        "home": "TBD",
        "away": "TBD",
        "label": "Round of 32 (teams TBD)",
        "note": "Knockout round; teams set after the group stage.",
    },
    {
        "id": "SEA6",
        "date": "2026-07-06",
        "kickoff": "TBD",
        "round": "Round of 16",
        "home": "TBD",
        "away": "TBD",
        "label": "Round of 16 (teams TBD)",
        "note": "Knockout round; teams set after the Round of 32.",
    },
]

_BY_ID = {m["id"]: m for m in MATCHES}


def all_matches():
    """Return the full Seattle schedule (list of match dicts)."""
    return list(MATCHES)


def get_match(match_id):
    """Look up a match by id (case-insensitive). Returns dict or None."""
    if match_id is None:
        return None
    return _BY_ID.get(match_id.upper())
