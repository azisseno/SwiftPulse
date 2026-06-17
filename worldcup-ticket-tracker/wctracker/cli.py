"""Command-line interface for the Seattle World Cup ticket tracker.

Run `python -m wctracker --help` (or `./wctrack --help`) for usage.
"""

import argparse
import os
import sys

from . import __version__
from . import matches as matches_mod
from .providers import get_provider
from .storage import Storage
from .tracker import Tracker

DEFAULT_DATA_DIR = os.environ.get(
    "WCTRACKER_DATA_DIR",
    os.path.join(os.path.expanduser("~"), ".wctracker"),
)

# Small ANSI helpers (auto-disabled when output isn't a TTY).
_USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def _c(text, code):
    return f"\033[{code}m{text}\033[0m" if _USE_COLOR else str(text)


def bold(t):
    return _c(t, "1")


def green(t):
    return _c(t, "32")


def red(t):
    return _c(t, "31")


def yellow(t):
    return _c(t, "33")


def dim(t):
    return _c(t, "2")


def money(x):
    return f"${x:,.0f}" if x is not None else "n/a"


_SPARK = "▁▂▃▄▅▆▇█"


def sparkline(values):
    if not values:
        return ""
    lo, hi = min(values), max(values)
    if hi == lo:
        return _SPARK[0] * len(values)
    span = hi - lo
    return "".join(_SPARK[int((v - lo) / span * (len(_SPARK) - 1))] for v in values)


# --------------------------------------------------------------------------- #
# command handlers
# --------------------------------------------------------------------------- #

def cmd_matches(args, ctx):
    print(bold(f"\n{matches_mod.VENUE} -- {matches_mod.CITY}"))
    print(dim("2026 FIFA World Cup -- 6 matches\n"))
    for m in matches_mod.all_matches():
        watched = ctx["storage"].get_watch(m["id"])
        flag = green(" [watching]") if watched else ""
        print(f"  {bold(m['id'])}  {m['date']}  {dim(m['kickoff']):<14} "
              f"{m['round']:<12}  {m['label']}{flag}")
        if m.get("note"):
            print(dim(f"        {m['note']}"))
    print()
    return 0


def _resolve_match(match_id):
    match = matches_mod.get_match(match_id)
    if match is None:
        ids = ", ".join(m["id"] for m in matches_mod.all_matches())
        print(red(f"Unknown match '{match_id}'. Valid ids: {ids}"), file=sys.stderr)
    return match


def cmd_watch_add(args, ctx):
    match = _resolve_match(args.match)
    if match is None:
        return 2
    w = ctx["storage"].add_watch(
        match["id"], target=args.target, section=args.section, min_qty=args.qty
    )
    print(green(f"Watching {match['id']} ({match['label']})"))
    print(f"  target {money(w['target'])} | section: {w['section']} | "
          f"min qty: {w['min_qty']}")
    print(dim("  Run `check` to fetch prices and get alerted when it dips."))
    return 0


def cmd_watch_remove(args, ctx):
    if ctx["storage"].remove_watch(args.match.upper()):
        print(green(f"Removed watch for {args.match.upper()}."))
        return 0
    print(yellow(f"No watch found for {args.match.upper()}."))
    return 1


def cmd_watch_list(args, ctx):
    watches = ctx["storage"].watches()
    if not watches:
        print(dim("No watches yet. Add one, e.g.:"))
        print("  wctrack watch add SEA2 --target 250 --qty 2")
        return 0
    print(bold("\nActive watches\n"))
    for mid, w in watches.items():
        match = matches_mod.get_match(mid)
        label = match["label"] if match else mid
        hist = ctx["storage"].history(mid)
        latest = hist[-1]["price"] if hist else None
        print(f"  {bold(mid)}  {label}")
        print(f"      target {money(w['target'])} | section {w['section']} | "
              f"qty>={w['min_qty']} | latest seen {money(latest)}")
    print()
    return 0


def _print_check_result(r):
    label = f"{r.match['id']} {r.match['label']}"
    if r.listing is None:
        print(f"  {bold(label)}: {yellow('no matching listings')}")
        return
    arrow = ""
    if r.delta is not None:
        if r.delta < 0:
            arrow = green(f"  v {money(abs(r.delta))}")
        elif r.delta > 0:
            arrow = red(f"  ^ {money(r.delta)}")
        else:
            arrow = dim("  =")
    line = (f"  {bold(label)}: {bold(money(r.price))} "
            f"({r.listing['section']}, x{r.listing['qty']}){arrow}")
    print(line)
    if r.hit:
        print(green(f"     ALERT  at/below your {money(r.target)} target -- "
                    f"grab it: {r.listing['url']}"))
    else:
        gap = r.price - r.target
        print(dim(f"     {money(gap)} above your {money(r.target)} target"))


def cmd_check(args, ctx):
    storage = ctx["storage"]
    if args.match:
        match = _resolve_match(args.match)
        if match is None:
            return 2
        if storage.get_watch(match["id"]) is None:
            print(yellow(f"{match['id']} isn't watched. Add it first with "
                         f"`watch add {match['id']} --target <usd>`."))
            return 1
        results = [ctx["tracker"].check_match(match["id"])]
    else:
        if not storage.watches():
            print(dim("No watches to check. Add one with `watch add`."))
            return 0
        results = ctx["tracker"].check_all()

    print(bold("\nPrice check\n"))
    hits = 0
    for r in results:
        _print_check_result(r)
        hits += 1 if r.hit else 0
    print()
    if hits:
        print(green(bold(f"{hits} match(es) at or below target!")))
    else:
        print(dim("No targets hit yet. Keep checking -- resale prices often dip "
                  "closer to kickoff."))
    print()
    return 0


def cmd_prices(args, ctx):
    """One-off cheapest price for every match (no watch required)."""
    provider = ctx["provider"]
    print(bold("\nCheapest current listing per match\n"))
    from .providers import cheapest
    for m in matches_mod.all_matches():
        best = cheapest(provider.get_listings(m))
        if best:
            print(f"  {bold(m['id'])}  {m['label']:<28} {bold(money(best['price']))} "
                  f"{dim('(' + best['section'] + ')')}")
        else:
            print(f"  {bold(m['id'])}  {m['label']:<28} {dim('no listings')}")
    print()
    return 0


def cmd_history(args, ctx):
    match = _resolve_match(args.match)
    if match is None:
        return 2
    hist = ctx["storage"].history(match["id"])
    if not hist:
        print(dim(f"No price history for {match['id']} yet. Run `check` a few times."))
        return 0
    stats = Tracker.stats(hist)
    prices = [h["price"] for h in hist]
    print(bold(f"\n{match['id']} -- {match['label']}\n"))
    print(f"  checks: {stats['count']}   "
          f"min {green(money(stats['min']))}   "
          f"avg {money(stats['avg'])}   "
          f"max {red(money(stats['max']))}   "
          f"latest {bold(money(stats['latest']))}")
    print(f"  trend:  {sparkline(prices)}")
    watch = ctx["storage"].get_watch(match["id"])
    if watch:
        print(dim(f"  target: {money(watch['target'])}"))
    if args.verbose:
        print()
        for h in hist[-args.limit:]:
            print(dim(f"    {h['ts']}  {money(h['price']):>8}  "
                      f"{h['section']} x{h['qty']}  ({h['source']})"))
    print()
    return 0


# --------------------------------------------------------------------------- #
# parser
# --------------------------------------------------------------------------- #

def build_parser():
    p = argparse.ArgumentParser(
        prog="wctrack",
        description="Track 2026 World Cup ticket prices for Seattle matches and "
                    "get alerted when they drop to your target.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("--provider", default="mock",
                   help="price source: mock (default) or seatgeek")
    p.add_argument("--data-dir", default=DEFAULT_DATA_DIR,
                   help=f"where to store state (default: {DEFAULT_DATA_DIR})")

    sub = p.add_subparsers(dest="command")

    sub.add_parser("matches", help="list the six Seattle matches and their ids")

    pw = sub.add_parser("watch", help="manage price watches")
    wsub = pw.add_subparsers(dest="watch_command")
    wa = wsub.add_parser("add", help="watch a match at a target price")
    wa.add_argument("match", help="match id, e.g. SEA2")
    wa.add_argument("--target", "-t", type=float, required=True,
                    help="alert when cheapest ticket <= this many USD")
    wa.add_argument("--section", "-s", default="any",
                    help="restrict to a section name, or 'any' (default)")
    wa.add_argument("--qty", "-q", type=int, default=1,
                    help="minimum number of seats together (default 1)")
    wr = wsub.add_parser("remove", help="stop watching a match")
    wr.add_argument("match")
    wsub.add_parser("list", help="show active watches")

    pc = sub.add_parser("check", help="fetch prices for watched matches + alert")
    pc.add_argument("match", nargs="?", help="optional: check just one match id")

    sub.add_parser("prices", help="show cheapest current listing for every match")

    ph = sub.add_parser("history", help="show recorded price history for a match")
    ph.add_argument("match")
    ph.add_argument("--verbose", "-v", action="store_true", help="list each data point")
    ph.add_argument("--limit", "-n", type=int, default=20,
                    help="rows to show with --verbose (default 20)")
    return p


_HANDLERS = {
    "matches": cmd_matches,
    "prices": cmd_prices,
    "check": cmd_check,
    "history": cmd_history,
}
_WATCH_HANDLERS = {
    "add": cmd_watch_add,
    "remove": cmd_watch_remove,
    "list": cmd_watch_list,
}


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 0

    data_dir = args.data_dir
    storage = Storage(os.path.join(data_dir, "state.json"))
    try:
        provider = get_provider(args.provider, data_dir)
    except (ValueError, RuntimeError) as exc:
        print(red(str(exc)), file=sys.stderr)
        return 2

    ctx = {
        "storage": storage,
        "provider": provider,
        "tracker": Tracker(storage, provider),
    }

    if args.command == "watch":
        handler = _WATCH_HANDLERS.get(args.watch_command)
        if handler is None:
            cmd_watch_list(args, ctx)
            return 0
        return handler(args, ctx)

    return _HANDLERS[args.command](args, ctx)


if __name__ == "__main__":
    raise SystemExit(main())
