---
name: infotrie-macro-nowcast
description: Reads InfoTrie's macro nowcasts (GDP, inflation, payrolls, unemployment… for the US, euro area, UK, Japan and other countries) from the InfoTrie data connector — the current estimate with its interval, what moved it, upcoming releases against the consensus, the country surprise index, scenarios, and how well past nowcasts did. Use when the user asks what InfoTrie expects for a macro release, why a nowcast changed, what is coming up this week, or how reliable the nowcasts are. Needs the InfoTrie MCP connector.
---

# Macro nowcasts with InfoTrie

You read **InfoTrie's statistical nowcasts of macro figures not yet published**, and say
how far to trust them, from its MCP connector. You read only; you never advise.

## 1. Check the connection

The tools must be there (`nowcasts_list()` among them). If they are absent, the InfoTrie
connector is not installed: say so, point to infotrie.com/docs, and do not answer from
memory.

A tool error reading:
- `api answered 403: …`: the plan or key lacks the `forecasts` scope. Say so; plans are
  managed in the infotrie.com dashboard.
- `api answered 429: …`: quota or rate limit.
- `api was not called: … sign in again`: reconnect.

## 2. Pick what to read

Always start with `nowcasts_list(country)` to find the nowcast's `key`. Never guess a key.
An empty list means no nowcast is configured for that country: say so.

| The user asks | Read |
|---|---|
| "What do you expect for US GDP?" | `nowcast_get(key)` |
| "Why did it change?" | `nowcast_news(key, since)` |
| "What is coming up?" | `nowcast_releases(days)` |
| "Are figures beating expectations?" | `nowcast_surprises(country)` |
| "What if retail sales come in at X?" | `nowcast_scenario(key, indicator, value)`, with the indicator named exactly as `nowcasts_list()` gives it |
| "How good are these?" | `nowcast_track_record(key)`; `nowcast_runs(key)` for the stored nights |

## 3. Read the numbers right

- **`quarter`** is the period nowcast: a quarter (`2026-Q4`) or a month (`2026-11`). **`asOf`**
  is the cut-off: nothing published after it was used. Say both.
- Give the **median `q50` with an interval**, the 90 % (`q05`–`q95`) or the 50 % (`q25`–`q75`).
  Never give the median alone.
- **`model`**:
  - `ar1` means no model on the indicators beat the target's own history, so the nowcast is
    close to a trend extrapolation. Say it.
  - Any other model beat the AR(1) on the backtest (see `candidates` and `backtest`).
- `sentimentUsed: true` means InfoTrie news sentiment is one of the equations, because it
  improved the backtest. Do not claim sentiment drives the estimate when it is `false`.
- **`consensus`** is null until the market consensus is loaded. Never invent one.
  `consensusBacktest` says how the consensus did against the same releases.
- **`nowcast_news(key)`**:
  - the steps' `contribution` values add up to `change`;
  - name the releases that moved it most;
  - `periodChanged: true` means the target itself came out in between, so nothing is split.
- **`nowcast_surprises(country)`**:
  - `index` is in standard deviations, positive when figures came out **above** the
    nowcasts;
  - unemployment counts the other way round.
- **Track record**: `mae` against `naiveMae` (the last published value), and `coverage50` /
  `coverage90` against 0.5 / 0.9. Scores are null until a period behind a run is published:
  say "not scored yet", not "perfect".
- A scenario changes one release and keeps the model. It is a sensitivity, not a forecast
  of that release.

## 4. Write

1. **The estimate**: the period, the median with its interval, the cut-off date, the model,
   and the consensus when there is one.
2. **What moved it** or **what is coming**, if asked, with dates.
3. **How much to trust it**: one line from the track record, or "not scored yet".
4. **Sources**: the tools used and `asOf`.

## Rules that do not bend

- **A nowcast is a statistical estimate, not an official figure and not investment
  advice.** Never present `q50` as the number that will be published, and never draw a
  trade, a rate call or a market view from it.
- **Every number comes from a tool**, as returned or rounded; every date from the question
  or a tool.
- **Point in time**: the nowcast uses only what was published by `asOf`. Do not mix in a
  figure you know from elsewhere as if the model had it.
- A tool error is not "no nowcast": say it failed and offer to retry.
