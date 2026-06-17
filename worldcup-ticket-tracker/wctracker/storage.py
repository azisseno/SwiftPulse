"""Local persistence for watches and price history (a single JSON file).

State shape:
{
  "watches": {
     "<match_id>": {
         "match_id": "SEA2",
         "target": 250.0,
         "section": "any",
         "min_qty": 2,
         "created": "2026-06-17T12:00:00"
     }, ...
  },
  "history": {
     "<match_id>": [
        {"ts": "2026-06-17T12:00:00", "price": 312.40, "section": "Upper Corner",
         "qty": 2, "source": "MockMarket"}, ...
     ], ...
  }
}
"""

import json
import os
from datetime import datetime


class Storage:
    def __init__(self, path):
        self.path = path
        self._data = {"watches": {}, "history": {}}
        self.load()

    # -- io ----------------------------------------------------------------- #
    def load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as fh:
                    loaded = json.load(fh)
                self._data["watches"] = loaded.get("watches", {})
                self._data["history"] = loaded.get("history", {})
            except (OSError, ValueError):
                pass
        return self

    def save(self):
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(self._data, fh, indent=2)

    # -- watches ------------------------------------------------------------ #
    def add_watch(self, match_id, target, section="any", min_qty=1):
        self._data["watches"][match_id] = {
            "match_id": match_id,
            "target": round(float(target), 2),
            "section": section,
            "min_qty": int(min_qty),
            "created": datetime.now().isoformat(timespec="seconds"),
        }
        self.save()
        return self._data["watches"][match_id]

    def remove_watch(self, match_id):
        existed = self._data["watches"].pop(match_id, None) is not None
        self.save()
        return existed

    def watches(self):
        return dict(self._data["watches"])

    def get_watch(self, match_id):
        return self._data["watches"].get(match_id)

    # -- history ------------------------------------------------------------ #
    def record_price(self, match_id, listing, ts=None):
        entry = {
            "ts": ts or datetime.now().isoformat(timespec="seconds"),
            "price": listing["price"],
            "section": listing["section"],
            "qty": listing["qty"],
            "source": listing["source"],
        }
        self._data["history"].setdefault(match_id, []).append(entry)
        self.save()
        return entry

    def history(self, match_id):
        return list(self._data["history"].get(match_id, []))
