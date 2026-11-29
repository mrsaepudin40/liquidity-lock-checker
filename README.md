# liquidity-lock-checker

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-blue)](scripts/check.py)
[![API key: not required](https://img.shields.io/badge/API%20key-not%20required-brightgreen)](reference/lock-rules.md)

Check a token pool's liquidity lock before trading it: locked and
burned share, lock expiry, locker, owner renounced, mintable, sell
tax — scored from **0 to 100**, with a verdict of **SAFE TO
TRADE**, **TRADE WITH CARE**, or **DO NOT TRADE**.

## What it does

Feed it a pool snapshot (a JSON file in the format in
`reference/lock-rules.md`) and it returns a check report with one
verdict.

- **Hard blockers end it at once.** No lock or burn at all,
  mintable with the owner still live, or a token that cannot be
  sold means DO NOT TRADE, whatever the score.
- **Every flag is shown with its weight and reason.** The user
  sees exactly what is wrong with the pool, not just a number.
- **Unknown is unknown, not a guess.** A missing expiry or an
  unverified locker adds risk instead of assuming the best.
- **Green flags count too.** A long lock, a verified locker, a
  renounced owner, and a burned share are shown for what checked
  out.
- **The unlocked share is explicit.** `unlocked_pct` is the
  liquidity free to pull right now — the money at risk in a rug.
- **A SAFE TO TRADE verdict is not a guarantee.** It means no red
  flag was found in the supplied facts — the report still says to
  re-check before every trade.

## Run it

```bash
python3 scripts/check.py --input pool.json --output report.json
```

Python 3, standard library only. No network calls, no API key,
nothing to install. The checker is pure scoring on the input's
own facts, so it works for any pool the snapshot names.
`examples/sample-pool-safe.json` is an invented snapshot for
testing; its check report is in `examples/sample-report-safe.json`.
Sample data is clearly labelled and is not a real pool.

## Verified examples

| Pool | Risk | Verdict |
| --- | --- | --- |
| SAFECOIN — 95% locked, 5% burned, 365-day lock | 0/100 | SAFE TO TRADE |
| RISKYCOIN — 75% locked, lock ends in 25 days | 25/100 | TRADE WITH CARE |
| RUGCOIN — 0% locked, mintable, owner live, 30% tax | 100/100 | DO NOT TRADE (+2 hard blockers) |

## Files

- `SKILL.md` — the agent skill: the full workflow for gathering
  a pool snapshot, running the checker, presenting the check, and
  trading with verification.
- `scripts/check.py` — the complete checker in dependency-free
  Python 3.
- `reference/lock-rules.md` — the snapshot schema, the flag
  weights, the hard blockers, and the verdict bands.
- `examples/` — three sample snapshots and their exact check
  reports, one per verdict band.

## Provenance

Built from proven trading practice: never buy a pool whose
liquidity is not locked or burned; treat a lock expiring in days
as an open pull window; never trust a locker name the locker
itself does not confirm. The rules come from real trading-bot
experience: almost every new radar pool rugs its liquidity
within minutes or hours, and the bot's own filters demand locked
liquidity and at least $15,000 of pool depth before a trade is
even considered.
