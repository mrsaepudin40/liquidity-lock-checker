#!/usr/bin/env python3
"""Liquidity lock checker — score a token pool's liquidity lock from a
supplied snapshot and say whether the pool is safe to trade.

Reads one JSON snapshot (see reference/lock-rules.md), writes one JSON
report. Python 3 standard library only. No network calls, no API key,
no file access beyond the --input and --output paths.

Usage:
    python3 scripts/check.py --input pool.json --output report.json
"""

import argparse
import json
import sys

VERSION = "1.0.0"

# Verdict bands on the 0-100 risk score (higher = riskier).
SAFE_MAX = 19        # 0-19   SAFE TO TRADE
CARE_MAX = 49        # 20-49  TRADE WITH CARE
# 50-100  DO NOT TRADE

# (weight, key, reason) — one entry per flag that fired.
FLAGS = []


def flag(weight, key, reason):
    FLAGS.append({"flag": key, "weight": weight, "reason": reason})
    return weight


def check_pool(pool):
    """Score one pool snapshot dict. Returns the report dict."""
    del FLAGS[:]
    score = 0
    hard_blockers = []
    green = []

    token = pool.get("token", "?")
    pair = pool.get("pair", "?")
    chain = pool.get("chain", "?")
    locked = pool.get("locked_pct")
    burned = pool.get("burned_pct", 0)
    unlock_days = pool.get("lock_expires_days")  # None = no lock / unknown
    lp_usd = pool.get("lp_total_usd")
    owner_renounced = pool.get("owner_renounced")
    mintable = pool.get("mintable")
    locker = pool.get("locker")  # e.g. "Team Finance", "Unicrypt", "PinkLock", null
    locker_verified = pool.get("locker_verified")
    sell_tax_pct = pool.get("sell_tax_pct")
    can_sell = pool.get("can_sell")

    if locked is None:
        raise ValueError("snapshot is missing locked_pct")
    if not (0 <= locked <= 100):
        raise ValueError("locked_pct must be between 0 and 100")
    if not (0 <= burned <= 100):
        raise ValueError("burned_pct must be between 0 and 100")
    if locked + burned > 100:
        raise ValueError("locked_pct + burned_pct must not exceed 100")

    unlocked = round(100 - locked - burned, 2)

    # --- Hard blockers: end the check at once, whatever the score. ---
    if locked == 0 and burned == 0:
        hard_blockers.append(
            "No liquidity is locked or burned — the whole pool can be "
            "pulled by the deployer at any moment."
        )
    if mintable is True and owner_renounced is False:
        hard_blockers.append(
            "Token is mintable and the owner is NOT renounced — supply "
            "can be inflated and dumped on holders."
        )
    if can_sell is False:
        hard_blockers.append(
            "Token cannot be sold (honeypot) — buying it strands the funds."
        )

    # --- Unlocked share of the pool. ---
    if unlocked > 50:
        score += flag(35, "majority_unlocked",
                      "More than half the liquidity (%s%%) is free to pull." % unlocked)
    elif unlocked > 25:
        score += flag(20, "large_unlocked_share",
                      "%s%% of the liquidity is unlocked." % unlocked)
    elif unlocked > 10:
        score += flag(10, "some_unlocked_share",
                      "%s%% of the liquidity is unlocked." % unlocked)
    else:
        green.append("Only %s%% of liquidity is unlocked." % unlocked)

    # --- Lock expiry. ---
    if locked > 0:
        if unlock_days is None:
            score += flag(15, "lock_expiry_unknown",
                          "Liquidity is locked but no expiry date is known — "
                          "the lock may end tomorrow.")
        elif unlock_days < 7:
            score += flag(30, "lock_expires_under_7d",
                          "Lock expires in %s day(s) — the pull window opens "
                          "almost immediately." % unlock_days)
        elif unlock_days < 30:
            score += flag(15, "lock_expires_under_30d",
                          "Lock expires in %s day(s)." % unlock_days)
        elif unlock_days >= 180:
            green.append("Lock runs for %s more days." % unlock_days)

    # --- Lock quality. ---
    if locked >= 95 and burned >= 0:
        green.append("%s%% of liquidity is locked." % locked)
    if burned > 0:
        green.append("%s%% of LP tokens are burned (gone forever)." % burned)
    if locker:
        if locker_verified is True:
            green.append("Lock held by verified locker %s." % locker)
        elif locker_verified is False:
            score += flag(10, "locker_unverified",
                          "Locker %s is not a verified lock service — the "
                          "lock claim is unconfirmed." % locker)
        else:
            score += flag(5, "locker_unverified_unknown",
                          "Locker %s verification status unknown." % locker)

    # --- Owner / mint. ---
    if owner_renounced is True:
        green.append("Contract owner renounced.")
    elif owner_renounced is False:
        score += flag(15, "owner_not_renounced",
                      "Owner is NOT renounced — owner-only functions are "
                      "still live.")
    if mintable is True:
        score += flag(20, "mintable",
                      "Token contract can mint new supply.")
    elif mintable is False:
        green.append("Token is not mintable.")

    # --- Sell tax / honeypot signal. ---
    if sell_tax_pct is not None:
        if sell_tax_pct > 25:
            score += flag(25, "sell_tax_over_25",
                          "Sell tax is %s%% — above the 25%% cut-off." % sell_tax_pct)
        elif sell_tax_pct > 10:
            score += flag(10, "sell_tax_over_10",
                          "Sell tax is %s%%." % sell_tax_pct)
        elif sell_tax_pct <= 5:
            green.append("Sell tax is %s%%." % sell_tax_pct)

    # --- Pool size (thin pools rug faster and slip harder). ---
    if lp_usd is not None:
        if lp_usd < 15000:
            score += flag(10, "thin_liquidity",
                          "Pool is only $%s — below the $15,000 minimum." % lp_usd)
        elif lp_usd >= 100000:
            green.append("Pool holds $%s of liquidity." % lp_usd)

    score = min(score, 100)

    if hard_blockers:
        verdict = "DO NOT TRADE"
    elif score <= SAFE_MAX:
        verdict = "SAFE TO TRADE"
    elif score <= CARE_MAX:
        verdict = "TRADE WITH CARE"
    else:
        verdict = "DO NOT TRADE"

    return {
        "skill": "liquidity-lock-checker",
        "version": VERSION,
        "token": token,
        "pair": pair,
        "chain": chain,
        "as_of": pool.get("as_of"),
        "risk_score": score,
        "verdict": verdict,
        "locked_pct": locked,
        "burned_pct": burned,
        "unlocked_pct": unlocked,
        "lock_expires_days": unlock_days,
        "lp_total_usd": lp_usd,
        "hard_blockers": hard_blockers,
        "flags": FLAGS,
        "green_flags": green,
        "notes": [
            "A SAFE TO TRADE verdict is not a guarantee: a lock can be "
            "real and the token can still fail, and facts the snapshot "
            "does not list cannot be scored. Re-check before every trade.",
            "Unknown is unknown, not safe: a missing expiry or an "
            "unverified locker adds risk instead of assuming the best.",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check a token pool's liquidity lock from a snapshot.")
    parser.add_argument("--input", required=True,
                        help="pool snapshot JSON file")
    parser.add_argument("--output", required=True,
                        help="report JSON file to write")
    args = parser.parse_args(argv)

    try:
        with open(args.input, "r", encoding="utf-8") as fh:
            pool = json.load(fh)
    except (OSError, ValueError) as exc:
        print("error: cannot read input snapshot: %s" % exc, file=sys.stderr)
        return 2
    if not isinstance(pool, dict):
        print("error: snapshot must be one JSON object", file=sys.stderr)
        return 2
    for field in ("token", "pair", "chain", "locked_pct"):
        if field not in pool:
            print("error: snapshot is missing required field %r" % field,
                  file=sys.stderr)
            return 2

    try:
        report = check_pool(pool)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
        fh.write("\n")

    print("%s — risk %d/100 — %s" % (report["token"], report["risk_score"],
                                     report["verdict"]))
    for blocker in report["hard_blockers"]:
        print("HARD BLOCKER: %s" % blocker)
    for item in report["flags"]:
        print("  +%d %s: %s" % (item["weight"], item["flag"], item["reason"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
