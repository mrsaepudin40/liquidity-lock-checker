# Liquidity lock rules

How a pool snapshot is scored: the schema, the flag weights, the
hard blockers, and the verdict bands. The checker
(`scripts/check.py`) implements exactly these rules.

## Snapshot schema

One JSON object. Required: `token`, `pair`, `chain`, `locked_pct`.
Everything else is optional, but a missing fact scores as risk,
never as safe.

| Field | Type | Meaning |
| --- | --- | --- |
| `token` | string | Token symbol or name, e.g. `SAFECOIN` |
| `pair` | string | Pool pair, e.g. `SAFECOIN / WBNB` |
| `chain` | string | Chain, e.g. `BSC` |
| `as_of` | string | Date the snapshot was taken, e.g. `2026-11-29` |
| `locked_pct` | number 0–100 | Share of LP tokens in a lock contract |
| `burned_pct` | number 0–100 | Share of LP tokens sent to the dead address |
| `lock_expires_days` | number or `null` | Days until the lock ends; `null` = no lock / unknown |
| `locker` | string or `null` | Lock service name when known |
| `locker_verified` | bool or `null` | `true` only when a known verified locker; `false` when not; `null` when unknown |
| `lp_total_usd` | number or `null` | Pool's total liquidity in USD |
| `owner_renounced` | bool or `null` | Contract owner renounced |
| `mintable` | bool or `null` | Contract can mint new supply |
| `sell_tax_pct` | number or `null` | Sell tax in percent |
| `can_sell` | bool or `null` | Token can be sold (`false` = honeypot) |

`unlocked_pct` is derived, never supplied: `100 - locked_pct -
burned_pct`.

## Hard blockers

Any one of these ends the check at DO NOT TRADE, whatever the
score:

1. **No lock, no burn** — `locked_pct == 0` and `burned_pct == 0`.
   The whole pool can be pulled by the deployer at any moment.
2. **Mintable + owner live** — `mintable == true` and
   `owner_renounced == false`. Supply can be inflated and dumped
   on holders.
3. **Cannot sell** — `can_sell == false`. Buying strands the funds.

## Flag weights

Score is 0–100 (higher = riskier), capped at 100. Weights add up.

| Weight | Flag | Condition |
| --- | --- | --- |
| +35 | `majority_unlocked` | unlocked share > 50% |
| +20 | `large_unlocked_share` | unlocked share > 25% |
| +10 | `some_unlocked_share` | unlocked share > 10% |
| +30 | `lock_expires_under_7d` | lock expires in under 7 days |
| +15 | `lock_expires_under_30d` | lock expires in under 30 days |
| +15 | `lock_expiry_unknown` | liquidity locked but no expiry known |
| +10 | `locker_unverified` | locker named but not a verified service |
| +5 | `locker_unverified_unknown` | locker verification status unknown |
| +15 | `owner_not_renounced` | owner is NOT renounced |
| +20 | `mintable` | token contract can mint new supply |
| +25 | `sell_tax_over_25` | sell tax above 25% |
| +10 | `sell_tax_over_10` | sell tax above 10% |
| +10 | `thin_liquidity` | pool under $15,000 total liquidity |

Green flags (no weight, shown for what checked out): unlocked
share 10% or less; lock of 180 days or more; locked share 95% or
more; any burned share; verified locker; owner renounced; not
mintable; sell tax 5% or less; pool of $100,000 or more.

## Verdict bands

| Score | Verdict | Meaning |
| --- | --- | --- |
| 0–19 | SAFE TO TRADE | No red flag found in the supplied facts |
| 20–49 | TRADE WITH CARE | Real risk — small size only, re-check before adding |
| 50–100 | DO NOT TRADE | Do not buy from this pool |
| any hard blocker | DO NOT TRADE | Regardless of score |

## Worked examples

- **SAFECOIN** (sample-pool-safe): 95% locked + 5% burned, 365-day
  lock, verified locker, renounced owner, not mintable, 3% sell
  tax, $250,000 pool — no flags, **0/100, SAFE TO TRADE**.
- **RISKYCOIN** (sample-pool-risky): 75% locked + 5% burned, lock
  ends in 25 days, 20% unlocked — +10 unlocked share, +15 lock
  expiry — **25/100, TRADE WITH CARE**.
- **RUGCOIN** (sample-pool-danger): 0% locked, 0% burned,
  mintable, owner live, 30% sell tax, $8,000 pool — two hard
  blockers, flags totalling 105 capped at **100/100, DO NOT TRADE**.
