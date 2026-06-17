"""Core tracking logic: refresh prices, store history, evaluate alerts."""

from . import matches as matches_mod
from .providers import cheapest


class CheckResult:
    """Outcome of checking one watched match."""

    def __init__(self, match, watch, listing, prev_min):
        self.match = match
        self.watch = watch
        self.listing = listing          # cheapest matching listing (or None)
        self.prev_min = prev_min        # previous recorded price (or None)

    @property
    def price(self):
        return self.listing["price"] if self.listing else None

    @property
    def target(self):
        return self.watch["target"]

    @property
    def hit(self):
        """True when the cheapest matching listing is at/below the target."""
        return self.listing is not None and self.price <= self.target

    @property
    def delta(self):
        """Change vs. the previous check (negative = price dropped)."""
        if self.listing is None or self.prev_min is None:
            return None
        return round(self.price - self.prev_min, 2)


class Tracker:
    def __init__(self, storage, provider):
        self.storage = storage
        self.provider = provider

    def check_match(self, match_id):
        """Fetch + record the cheapest matching listing for one watched match."""
        watch = self.storage.get_watch(match_id)
        if watch is None:
            raise KeyError(f"No watch for match '{match_id}'.")
        match = matches_mod.get_match(match_id)
        if match is None:
            raise KeyError(f"Unknown match '{match_id}'.")

        prev = self.storage.history(match_id)
        prev_min = prev[-1]["price"] if prev else None

        listings = self.provider.get_listings(match)
        best = cheapest(listings, section=watch["section"], min_qty=watch["min_qty"])
        if best is not None:
            self.storage.record_price(match_id, best)
        return CheckResult(match, watch, best, prev_min)

    def check_all(self):
        """Check every watched match. Returns a list of CheckResult."""
        return [self.check_match(mid) for mid in self.storage.watches()]

    @staticmethod
    def stats(history):
        """min / max / latest / average over a history list."""
        if not history:
            return None
        prices = [h["price"] for h in history]
        return {
            "count": len(prices),
            "min": min(prices),
            "max": max(prices),
            "latest": prices[-1],
            "avg": round(sum(prices) / len(prices), 2),
        }
