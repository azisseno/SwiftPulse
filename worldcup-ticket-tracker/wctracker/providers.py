"""Ticket price data sources (providers).

A *provider* knows how to fetch current listings for a given match. The tracker
only depends on the small `TicketProvider` interface, so swapping in a real
marketplace later is a drop-in change.

Included:
  * MockProvider     -- realistic, self-contained simulator (the default).
                        No network or API key needed, so you can use the tool
                        immediately. Prices move in a random walk that drifts
                        gently downward as the match approaches, mimicking how
                        resale prices for non-marquee games often soften close
                        to kickoff -- exactly the dip a tracker helps you catch.
  * SeatGeekProvider -- template for live data via the SeatGeek API. Needs a
                        free client id in the SEATGEEK_CLIENT_ID env var. Left
                        un-wired-by-default and clearly marked so it never makes
                        a surprise network call.

A `Listing` is a plain dict:
    {"price": float, "section": str, "qty": int, "source": str, "url": str}
"""

import hashlib
import json
import os
import random
from datetime import date, datetime

from . import matches as matches_mod


def make_listing(price, section, qty, source, url=""):
    return {
        "price": round(float(price), 2),
        "section": section,
        "qty": int(qty),
        "source": source,
        "url": url,
    }


class TicketProvider:
    """Interface every provider implements."""

    name = "base"

    def get_listings(self, match):
        """Return a list of Listing dicts for the given match dict."""
        raise NotImplementedError


def cheapest(listings, section="any", min_qty=1):
    """Return the lowest-priced listing matching the filters, or None."""
    candidates = [
        x for x in listings
        if x["qty"] >= min_qty and (section == "any" or x["section"] == section)
    ]
    return min(candidates, key=lambda x: x["price"], default=None)


# --------------------------------------------------------------------------- #
# Mock provider (default)
# --------------------------------------------------------------------------- #

# Rough "starting" market price (USD) for the cheapest available ticket, by the
# kind of match. Host-nation and knockout games command a premium.
_BASE_PRICE = {
    "Group Stage": 185.0,
    "Round of 32": 240.0,
    "Round of 16": 420.0,
}
_HOST_PREMIUM = 1.9  # USA match demand multiplier

_SECTIONS = ["Upper Corner", "Upper Side", "Lower Corner", "Lower Side", "Midfield"]
_SECTION_MULT = {
    "Upper Corner": 1.0,
    "Upper Side": 1.25,
    "Lower Corner": 1.7,
    "Lower Side": 2.2,
    "Midfield": 3.1,
}


class MockProvider(TicketProvider):
    """Self-contained price simulator with a persistent random walk.

    The walking "market level" per match is stored in `state_path` so prices
    evolve smoothly across repeated `check` runs instead of jumping randomly.
    """

    name = "mock"

    def __init__(self, state_path=None, today=None):
        self.state_path = state_path
        self._today = today  # injectable for tests
        self._state = self._load()

    # -- persistence -------------------------------------------------------- #
    def _load(self):
        if self.state_path and os.path.exists(self.state_path):
            try:
                with open(self.state_path, "r", encoding="utf-8") as fh:
                    return json.load(fh)
            except (OSError, ValueError):
                return {}
        return {}

    def _save(self):
        if not self.state_path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.state_path)), exist_ok=True)
        with open(self.state_path, "w", encoding="utf-8") as fh:
            json.dump(self._state, fh, indent=2)

    # -- helpers ------------------------------------------------------------ #
    def _now_date(self):
        if self._today:
            return self._today
        return date.today()

    @staticmethod
    def _seeded_rng(*parts):
        digest = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
        return random.Random(int(digest[:16], 16))

    def _base_level(self, match):
        level = _BASE_PRICE.get(match["round"], 200.0)
        if match["id"] == "SEA2" or match.get("home") == "USA" or match.get("away") == "USA":
            level *= _HOST_PREMIUM
        return level

    def _days_to_match(self, match):
        try:
            md = datetime.strptime(match["date"], "%Y-%m-%d").date()
            return (md - self._now_date()).days
        except ValueError:
            return 30

    # -- interface ---------------------------------------------------------- #
    def get_listings(self, match):
        mid = match["id"]
        market = self._state.get(mid)
        if market is None:
            market = self._base_level(match)

        # Random walk: +/-6% per check, with a gentle downward drift that grows
        # as kickoff nears (sellers cut prices to move unsold inventory).
        rng = self._seeded_rng(mid, self._now_date().isoformat(), market)
        days = self._days_to_match(match)
        drift = -0.015 if days <= 7 else (-0.006 if days <= 21 else 0.004)
        shock = rng.uniform(-0.06, 0.06) + drift
        market = max(self._base_level(match) * 0.45, market * (1 + shock))
        self._state[mid] = round(market, 2)
        self._save()

        listings = []
        for section in _SECTIONS:
            sect_price = market * _SECTION_MULT[section]
            # a couple of independent listings per section
            for _ in range(rng.randint(1, 3)):
                jitter = rng.uniform(-0.05, 0.12)
                listings.append(
                    make_listing(
                        price=sect_price * (1 + jitter),
                        section=section,
                        qty=rng.choice([1, 1, 2, 2, 2, 4]),
                        source="MockMarket",
                        url="https://example.com/mock-listing",
                    )
                )
        return listings


# --------------------------------------------------------------------------- #
# SeatGeek provider (live data template -- opt in)
# --------------------------------------------------------------------------- #

class SeatGeekProvider(TicketProvider):
    """Live listings via the SeatGeek API.

    This is a working *template*, not wired in by default. To use it:
      1. Get a free client id at https://seatgeek.com/account/develop
      2. export SEATGEEK_CLIENT_ID=your_id
      3. run the CLI with `--provider seatgeek`

    Only stdlib (urllib) is used so there are still no third-party deps. You'll
    likely need to tune `_search_event` to match SeatGeek's event titles for
    each fixture; resale marketplaces don't expose a clean per-fixture price
    feed, so treat the price field as the listing low ("lowest_price").
    """

    name = "seatgeek"
    API = "https://api.seatgeek.com/2"

    def __init__(self, client_id=None):
        self.client_id = client_id or os.environ.get("SEATGEEK_CLIENT_ID")
        if not self.client_id:
            raise RuntimeError(
                "SeatGeekProvider needs a client id. Set SEATGEEK_CLIENT_ID "
                "or pass client_id=. (Get one free at seatgeek.com/account/develop)"
            )

    def _search_event(self, match):
        import urllib.parse
        import urllib.request

        query = match.get("label", "FIFA World Cup")
        params = urllib.parse.urlencode({
            "client_id": self.client_id,
            "q": query,
            "venue.city": "Seattle",
            "datetime_local.gte": match["date"],
        })
        with urllib.request.urlopen(f"{self.API}/events?{params}", timeout=20) as resp:
            return json.load(resp)

    def get_listings(self, match):
        data = self._search_event(match)
        listings = []
        for event in data.get("events", []):
            stats = event.get("stats", {})
            low = stats.get("lowest_price")
            if low is None:
                continue
            listings.append(
                make_listing(
                    price=low,
                    section="any",
                    qty=1,
                    source="SeatGeek",
                    url=event.get("url", ""),
                )
            )
        return listings


# --------------------------------------------------------------------------- #

def get_provider(name, data_dir, today=None):
    """Factory: map a --provider name to an instance."""
    name = (name or "mock").lower()
    if name == "mock":
        return MockProvider(state_path=os.path.join(data_dir, "mock_market.json"), today=today)
    if name == "seatgeek":
        return SeatGeekProvider()
    raise ValueError(f"Unknown provider '{name}'. Options: mock, seatgeek.")
