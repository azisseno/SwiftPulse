# ⚽ Seattle World Cup 2026 — Ticket Price Tracker

A small, dependency-free Python tool to help you snag **cheap tickets** to the
2026 FIFA World Cup matches played in **Seattle** (Lumen Field, officially
"Seattle Stadium" during the tournament).

You tell it which match you want and the most you're willing to pay; it records
the cheapest listing each time you check, charts the trend, and **alerts you the
moment a ticket drops to or below your target price**. Resale prices for
non-marquee games often soften as kickoff approaches — this helps you catch that
dip instead of refreshing a marketplace by hand.

> ⚠️ **Heads up on data:** out of the box the tool uses a built-in **price
> simulator** (`mock` provider) so you can try it instantly with no signup.
> There is no free public API for live World Cup resale prices. To track *real*
> prices, wire up the included **SeatGeek** provider (free API key) — see
> [Live prices](#live-prices). Always buy through official/authorized channels
> ([FIFA Official Ticketing](https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026/tickets)).

## The six Seattle matches

| ID | Date (2026) | Round | Match |
|------|-------------|--------------|-------------------------|
| SEA1 | Jun 15 | Group Stage | Belgium vs Egypt |
| SEA2 | Jun 19 | Group Stage | USA vs Australia *(host)* |
| SEA3 | Jun 21 | Group Stage | TBD |
| SEA4 | Jun 25 | Group Stage | TBD |
| SEA5 | Jul 1 | Round of 32 | TBD |
| SEA6 | Jul 6 | Round of 16 | TBD |

Dates reflect the best publicly reported schedule; a few kickoff times and the
later-round matchups weren't consistently confirmed across sources, so they're
marked **TBD**. The schedule lives in one easy-to-edit file —
[`wctracker/matches.py`](wctracker/matches.py) — update it as FIFA finalizes
details. Verify against [fifa.com](https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026).

## Quick start

No install needed — just Python 3.8+:

```bash
cd worldcup-ticket-tracker

# 1. See the matches and their IDs
./wctrack matches

# 2. Watch the USA game; alert me when 2 seats together hit $250 or less
./wctrack watch add SEA2 --target 250 --qty 2

# 3. Watch a cheaper group game at $200
./wctrack watch add SEA3 --target 200

# 4. Check prices (run this daily, or from cron — see below)
./wctrack check
```

Example `check` output:

```
Price check

  SEA3 Group Stage (teams TBD): $129 (Upper Corner, x1)  v $5
     ALERT  at/below your $200 target -- grab it: https://...
  SEA2 USA vs Australia: $318 (Upper Corner, x2)  v $84
     $68 above your $250 target

1 match(es) at or below target!
```

## Commands

| Command | What it does |
|--------------------------------------------|--------------|
| `wctrack matches` | List the six Seattle matches and their IDs |
| `wctrack watch add <ID> --target <USD>` | Watch a match; `--section`, `--qty` optional |
| `wctrack watch list` | Show active watches and the latest price seen |
| `wctrack watch remove <ID>` | Stop watching a match |
| `wctrack check [ID]` | Fetch prices for all watches (or one) + alert |
| `wctrack history <ID> [-v]` | Min/avg/max + a trend sparkline (`-v` lists points) |
| `wctrack prices` | Cheapest current listing for every match (no watch needed) |

Run `./wctrack --help` or `./wctrack <command> --help` for all options.
You can also run it as a module: `python -m wctracker ...`.

### Filtering by section and quantity

```bash
# Only the lower bowl, and I need 4 seats together
./wctrack watch add SEA6 --target 600 --section "Lower Side" --qty 4
```

## Automate the checks (get alerted without lifting a finger)

Run `check` on a schedule with cron. This example checks every 6 hours and logs
hits:

```cron
0 */6 * * * cd /path/to/worldcup-ticket-tracker && ./wctrack check >> ~/wc-alerts.log 2>&1
```

Each watch and the full price history are stored as JSON under `~/.wctracker/`
(override with `--data-dir` or the `WCTRACKER_DATA_DIR` env var), so history
accumulates across runs.

## Live prices

The default `mock` provider simulates a realistic market so you can learn the
tool immediately. For real listings, use the **SeatGeek** provider:

```bash
# free client id from https://seatgeek.com/account/develop
export SEATGEEK_CLIENT_ID=your_id_here
./wctrack --provider seatgeek prices
```

Adding another marketplace (StubHub, Ticketmaster, FIFA official resale, …) is a
drop-in: implement one `get_listings(match)` method on a `TicketProvider`
subclass in [`wctracker/providers.py`](wctracker/providers.py) and register it in
`get_provider()`. The rest of the tool — watches, history, alerts — works
unchanged.

## How it's built

```
wctracker/
  matches.py    # the Seattle schedule (single source of truth — edit freely)
  providers.py  # data sources: MockProvider (default) + SeatGeekProvider template
  storage.py    # JSON persistence of watches + price history
  tracker.py    # core logic: refresh, record, evaluate target alerts
  cli.py        # argparse command-line interface
tests/
  test_tracker.py
```

## Tests

```bash
python3 tests/test_tracker.py        # 16 tests, stdlib unittest, no deps
# or, if you have pytest: pytest
```

## Disclaimer

This is a personal price-watching aid using simulated data by default. It is not
affiliated with FIFA or any ticket marketplace. Buy only through official or
authorized resellers, and respect each marketplace's API terms of service when
wiring up a live provider.
