---
name: liquidity-lock-checker
description: Check a token pool's liquidity lock from a supplied snapshot — locked and burned share, lock expiry, locker, owner renounced, mintable, sell tax — with a SAFE TO TRADE, TRADE WITH CARE, or DO NOT TRADE verdict. No network, no API key.
summary: Read a pool's lock facts before trading it, score the rug risk, and say plainly whether to trade, trade with care, or walk away.
version: 1.0.0
tags:
  - liquidity
  - lock
  - rug-pull
  - pool
  - trading
  - crypto
  - onchain
keywords:
  - liquidity lock check
  - locked liquidity
  - rug pull
  - LP burn
  - lock expiry
  - honeypot
  - pool safety
use_cases:
  - Check a new pool's liquidity lock before buying the token
  - See how much of a pool is free to pull and when the lock ends
  - Decide whether a thin or freshly launched pool is worth the risk
  - Explain to a user exactly why a pool is unsafe to trade
docs_url: https://github.com/mrsaepudin40/liquidity-lock-checker
---

# Liquidity Lock Checker

Check a token pool's liquidity lock before trading it: locked and
burned share, lock expiry, locker, owner renounced, mintable, sell
tax — scored 0 to 100, with a verdict of SAFE TO TRADE, TRADE WITH
CARE, or DO NOT TRADE.

Use this skill when the user asks whether a pool is safe to trade,
how much of its liquidity is locked, when the lock expires, whether
the deployer can still pull the liquidity or mint more tokens, or
whether a new token looks like a rug pull.

Do NOT use it to screen a free-mint offer (that is the
free-mint-scam-screen's job), to audit a wallet's approvals (that
is the token-approval-audit's job), to value a token, or to predict
a price. A SAFE TO TRADE verdict is not a guarantee: a lock can be
real and the token can still fail, and facts the snapshot does not
list cannot be scored.

## What this skill does NOT do

This skill never trades, signs, approves, or pays anything on its
own. Every state-changing action — a buy, a sell, an approval —
needs the user's explicit instruction for that exact token, on
that chain, at that time. A check report is not an instruction
to trade. A SAFE TO TRADE verdict is not an instruction to buy.

It never fetches the lock facts itself and never checks a contract
on its own. The facts in the snapshot — locked share, expiry,
locker, owner, mintable, tax — are gathered by the agent from the
block explorer and the lock service; the checker only scores the
facts in the input file.

## Requirements

Python 3, a terminal, and read and write access to the working
files. No network calls, no API key, nothing to install. The
checker is `scripts/check.py`, standard library only,
self-contained. The lock facts in the input are gathered by the
agent from the explorer and the locker; the checker only does the
scoring on the numbers in the input file.

## Workflow

### 1. Gather the pool snapshot

Ask for the token, the pair, and the chain, then read the pool's
lock facts from the block explorer and the lock service — the LP
holder list, the lock contract, the token contract — and build
one JSON object in the format in `reference/lock-rules.md`:

- `token`, `pair`, `chain`: what is being checked.
- `as_of`: the date the snapshot was taken.
- `locked_pct`: the share of LP tokens held in a lock contract.
- `burned_pct`: the share of LP tokens sent to the dead address.
- `lock_expires_days`: days until the lock ends (`null` when
  there is no lock or the expiry is unknown).
- `locker`: the lock service name when known (`null` when the
  lock is a plain contract or unknown), and `locker_verified`
  (`true` only when the service is a known verified locker,
  `false` when it is not, `null` when unknown).
- `lp_total_usd`: the pool's total liquidity in USD.
- `owner_renounced`: `true` / `false` / `null`.
- `mintable`: `true` / `false` / `null`.
- `sell_tax_pct`: the sell tax in percent (`null` when unknown).
- `can_sell`: `true` / `false` / `null` (`false` means the token
  cannot be sold at all).

A locker counts as verified only when it is a known lock service
(Team Finance, Unicrypt, PinkLock, and the like) and the lock
shows on that service's own page. A name copied from the token's
website alone makes it named, not verified. When a fact cannot
be confirmed, put `null`, not a guess. When the user has no real
pool yet, offer `examples/sample-pool-safe.json` as a test first,
and say clearly that it is invented sample data, not a real pool.

Refuse a snapshot that is not JSON, or that lacks `token`,
`pair`, `chain`, or `locked_pct`. Never invent a locked share,
an expiry date, a locker, or whether the owner is renounced.

### 2. Run the checker

Run the checker from the skill folder. It writes a check report
and prints the verdict.

```bash
python3 scripts/check.py --input pool.json --output report.json
```

The checker reads only the input file given on the command
line. It makes no network calls and reads no other file. If it
exits with an error, report the error exactly and do not
hand-write a check report to replace it.

### 3. Present the check and get the go-ahead

Report the check before any trade:

- The verdict: SAFE TO TRADE, TRADE WITH CARE, or DO NOT
  TRADE, with the risk score.
- The unlocked share: `unlocked_pct`, the liquidity free to pull
  right now.
- The lock expiry, when there is one, and what happens when it
  ends.
- Every hard blocker, when there is one: no lock or burn at
  all, mintable with the owner still live, or a token that
  cannot be sold.
- Every flag, with its weight and reason, so the user sees
  exactly what is wrong with the pool.
- The green flags, when there are any, so the user sees what
  checked out.

A DO NOT TRADE verdict means do not buy that token from that
pool. A TRADE WITH CARE verdict means trade only a small size
the user can afford to lose, and re-check the lock before
adding. A SAFE TO TRADE verdict still means re-check before
every trade — a lock expiring next week changes the answer.
Get the user's explicit go-ahead before any trade, even for a
report that says SAFE TO TRADE.

### 4. Trade and verify

After the user's explicit instruction to trade, trade only the
token, pair, and size the user named. Then read the lock back
from the explorer and the locker and confirm nothing changed
between the check and the trade. When the lock facts moved, or
a trade fails, stop, report the reason, and do not retry by
changing the inputs. Never mark a pool safe from the attempt
alone.

## Files

- `SKILL.md` — this workflow.
- `scripts/check.py` — the complete checker in dependency-free
  Python 3. Run it as shown above. It takes `--input` and
  `--output`.
- `reference/lock-rules.md` — the snapshot schema, the flag
  weights, the hard blockers, and the verdict bands.
- `examples/sample-pool-safe.json` — an invented pool with 95%
  locked, 5% burned, a 365-day lock, renounced owner, 3% sell
  tax. Its check report is in `examples/sample-report-safe.json`.
- `examples/sample-pool-risky.json` — an invented pool with 75%
  locked, 5% burned, a 25-day lock, 20% of liquidity free to
  pull. Its check report is in `examples/sample-report-risky.json`.
- `examples/sample-pool-danger.json` — an invented pool with
  nothing locked or burned, mintable, owner live, 30% sell tax.
  Its check report is in `examples/sample-report-danger.json`.

## Provenance

Built from proven trading practice: never buy a pool whose
liquidity is not locked or burned; treat a lock expiring in
days as an open pull window; never trust a locker name the
locker itself does not confirm. The rules come from real
trading-bot experience: almost every new radar pool rugs its
liquidity within minutes or hours, and the bot's own filters
demand locked liquidity and at least $15,000 of pool depth
before a trade is even considered.
