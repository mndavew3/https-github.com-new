#!/usr/bin/env python3
"""
Monthly evaluation for the sector-rotation IRA.

    python monthly.py data/<screen>.csv [--asof YYYY-MM-DD]

Ranks the universe on 12-1 momentum and prints the cycle's decision: what to
hold, what to raise, what to deploy, and what is frozen by the 31-day rule.

It computes. You decide and execute.
"""
import argparse, os, sys
from datetime import date, datetime
import pandas as pd

import config

ROOT = os.path.dirname(os.path.abspath(__file__))
UNIVERSE = os.path.join(ROOT, "universe.csv")
LEDGER   = os.path.join(ROOT, "ledger.csv")
HISTORY  = os.path.join(ROOT, "history", "navs.csv")

ALIASES = {
    "ticker":  ["ticker", "symbol"],
    "nav":     ["nav", "price", "last", "close"],
    "ret_1m":  ["1 mo %", "1 month", "ret_1m", "1mo", "1-month"],
    "ret_3m":  ["3 mo %", "3 month", "ret_3m", "3mo"],
    "ret_6m":  ["6 mo %", "6 month", "ret_6m", "6mo"],
    "ret_1y":  ["1 yr % (avg annual)", "1 yr %", "1 year", "ret_1y", "1yr"],
    "mtd":     ["mtd %", "mtd", "month to date"],
}


def load_market_data(path):
    """Read an export and normalise it to canonical column names."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    low = {c.strip().lower(): c for c in df.columns}
    out = pd.DataFrame()
    for canon, names in ALIASES.items():
        src = next((low[n] for n in names if n in low), None)
        if src is None:
            continue
        col = df[src].astype(str).str.strip()
        if canon == "ticker":
            out[canon] = col.str.upper()
        else:
            out[canon] = pd.to_numeric(
                col.str.replace("%", "", regex=False).str.replace(",", "", regex=False)
                   .str.extract(r"(-?\d*\.?\d+)")[0], errors="coerce")
    if "ticker" not in out:
        sys.exit(f"ERROR: no ticker column in {path}. Saw: {list(df.columns)[:12]}")
    for need in ("ret_1m", "ret_1y"):
        if need not in out:
            sys.exit(f"ERROR: {path} has no '{need}'. 12-1 momentum needs both a "
                     f"1-month and a 1-year return. Saw: {list(df.columns)[:12]}")
    return out.dropna(subset=["ticker"]).drop_duplicates("ticker")


def momentum_12_1(row):
    """12-month return with the most recent month divided out.

    The skip is deliberate: at the 1-month horizon these assets REVERSE, so
    including the latest month poisons the signal (-0.53 rank correlation
    measured on this universe).
    """
    y1, m1 = row.get("ret_1y"), row.get("ret_1m")
    if pd.isna(y1) or pd.isna(m1) or (1 + m1 / 100) <= 0:
        return float("nan")
    return ((1 + y1 / 100) / (1 + m1 / 100) - 1) * 100


def pick_target(ranked, keepers, n_positions, min_abs):
    """Keepers claim slots first, then fill by rank under three caps."""
    target, gcount, scount, mcount = [], {}, {}, {}

    def room(r):
        # bracket access -- r.sub resolves to Series.sub (subtraction)
        if gcount.get(r["group"], 0) >= config.MAX_PER_GROUP:
            return False
        if scount.get(r["sub"], 0) >= config.MAX_PER_SUBSTITUTE:
            return False
        if config.MACRO_CAPS_BIND:
            cap = config.MACRO_CAPS.get(r["macro"], 1.0)
            if (mcount.get(r["macro"], 0) + 1) / n_positions > cap + 1e-9:
                return False
        return True

    def take(r):
        target.append(r["ticker"])
        for d, k in ((gcount, "group"), (scount, "sub"), (mcount, "macro")):
            d[r[k]] = d.get(r[k], 0) + 1

    for t in keepers:
        row = ranked[ranked.ticker == t]
        if not row.empty and room(row.iloc[0]):
            take(row.iloc[0])
    for _, r in ranked.iterrows():
        if len(target) >= n_positions:
            break
        if r["ticker"] in target or pd.isna(r["mom"]) or r["mom"] <= min_abs:
            continue
        if room(r):
            take(r)
    return target


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("--asof")
    a = ap.parse_args()
    today = datetime.strptime(a.asof, "%Y-%m-%d").date() if a.asof else date.today()

    uni = pd.read_csv(UNIVERSE)
    mkt = load_market_data(a.data)
    led = (pd.read_csv(LEDGER) if os.path.exists(LEDGER)
           else pd.DataFrame(columns=["ticker", "shares", "value", "purchased", "type"]))

    df = uni.merge(mkt, on="ticker", how="left")
    missing = df[df.ret_1y.isna()].ticker.tolist()
    df["mom"] = df.apply(momentum_12_1, axis=1)

    df["recent"] = (((1 + df.ret_3m / 100) * (1 + df.mtd / 100) - 1) * 100
                    if "ret_3m" in df and "mtd" in df else float("nan"))

    def _z(s):
        sd = s.std()
        return (s - s.mean()) / sd if sd and sd == sd else s * 0

    b = config.SIGNAL_BLEND
    df["score"] = ((1 - b) * _z(df["mom"]) + b * _z(df["recent"])
                   if b > 0 and df["recent"].notna().sum() > 2 else df["mom"])

    ranked = (df[df.group != "DEFENSIVE"]
              .sort_values("score", ascending=False, na_position="last")
              .reset_index(drop=True))
    ranked["rank"] = ranked.index + 1
    rank_of = dict(zip(ranked.ticker, ranked["rank"]))
    held = {r.ticker: r for _, r in led.iterrows()} if len(led) else {}
    cutoff = config.N_POSITIONS + config.HYSTERESIS_RANKS

    def days_held(rec):
        try:
            return (today - datetime.strptime(str(rec.purchased), "%Y-%m-%d").date()).days
        except Exception:
            return None

    frozen, keep, drop = {}, [], []
    for t, rec in held.items():
        is_etf = str(getattr(rec, "type", "etf")).lower() == "etf"
        d = days_held(rec)
        if not is_etf and d is not None and d < config.MIN_HOLD_DAYS:
            frozen[t] = d
            keep.append(t)
            continue
        r = rank_of.get(t)
        (keep if (r is not None and r <= cutoff) else drop).append(t)

    deferred = []
    if len(drop) > config.MAX_SWAPS_PER_CYCLE:
        drop.sort(key=lambda t: rank_of.get(t, 10**6), reverse=True)
        deferred, drop = drop[config.MAX_SWAPS_PER_CYCLE:], drop[:config.MAX_SWAPS_PER_CYCLE]
        keep.extend(deferred)

    target = pick_target(ranked, keep, config.N_POSITIONS, config.MIN_ABSOLUTE_MOMENTUM)
    sells = [t for t in held if t not in target]

    book = float(led["value"].sum()) if "value" in led and len(led) else 0.0
    slot = book / config.N_POSITIONS if book else 0.0
    val = dict(zip(led.ticker, led.value)) if "value" in led and len(led) else {}
    need = book * (config.MAX_SWAPS_PER_CYCLE / config.N_POSITIONS)

    raise_plan, raised = [], 0.0
    for t in sorted(sells, key=lambda x: -rank_of.get(x, 10**6)):
        if raised >= need:
            break
        raise_plan.append(("SELL ALL", t, val.get(t, 0.0)))
        raised += val.get(t, 0.0)
    # Trim the WEAKEST-ranked overweight holdings. Ordering by size of excess
    # would trim a strongly-ranked oversized position before a weak one.
    over = sorted(((t, val[t] - slot) for t in target if t in val and val[t] > slot * 1.02),
                  key=lambda x: -rank_of.get(x[0], 10**6))
    for t, excess in over:
        if raised >= need:
            break
        amt = min(excess, need - raised)
        raise_plan.append(("TRIM", t, amt))
        raised += amt

    # Deploy in rank order, funding anything below slot INCLUDING names already
    # held; remainder after the last full slot cascades to the next name down.
    deploy, cash_left = [], raised
    for _, r in ranked.iterrows():
        if cash_left <= 1:
            break
        t = r["ticker"]
        if t not in target:
            continue
        have = val.get(t, 0.0)
        if have >= slot * 0.98:
            continue
        amt = min(slot - have, cash_left)
        deploy.append((t, have, amt, int(r["rank"])))
        cash_left -= amt

    print("=" * 74)
    print(f"  MONTHLY EVALUATION -- {today}")
    print("=" * 74)
    if missing:
        print(f"\n  ! no data for {len(missing)} tickers: {', '.join(missing[:10])}"
              f"{' ...' if len(missing) > 10 else ''}")

    sig = ("pure 12-1 momentum" if b <= 0 else
           f"{(1-b)*100:.0f}/{b*100:.0f} blend of 12-1 and recent 3mo+MTD")
    print(f"\n  TOP {config.N_POSITIONS + 4} -- ranked on {sig}")
    for _, r in ranked.head(config.N_POSITIONS + 4).iterrows():
        if pd.isna(r["mom"]):
            continue
        mark = "HOLD" if r["ticker"] in held else ("BUY" if r["ticker"] in target else "")
        flag = "" if r["mom"] > config.MIN_ABSOLUTE_MOMENTUM else "  <- fails trend filter"
        print(f"  {r['rank']:3d} {r['ticker']:6s}{r['group']:14s}{r['mom']:8.1f}%  {mark:4s}{flag}")

    print(f"\n  CURRENT HOLDINGS")
    if not held:
        print("    (ledger.csv is empty)")
    for t, rec in sorted(held.items(), key=lambda kv: rank_of.get(kv[0], 999)):
        r, d = rank_of.get(t), days_held(rec)
        status = (f"FROZEN -- {config.MIN_HOLD_DAYS - frozen[t]} more days" if t in frozen
                  else "SELL" if t in sells else "hold")
        if r is None:
            status = "SELL - not in universe"
        print(f"    {t:6s} rank {f'{r:>3}/{len(ranked)}' if r else '  --'}"
              f"   held {str(d)+'d':>6}   {status}")

    print(f"\n  ACTION" + (f"   (book ${book:,.0f}, target ${slot:,.0f}/position)" if book else ""))
    if not raise_plan and not deploy:
        print("    Nothing to do. Close the laptop.")
    if raise_plan:
        print(f"\n  RAISE  ${raised:,.0f}" + (f"  ({raised/book*100:.0f}% of book)" if book else ""))
        for kind, t, amt in raise_plan:
            r = rank_of.get(t)
            print(f"    {kind:9s} {t:6s}  ${amt:>10,.0f}   ({f'rank {r}' if r else 'not in universe'})")
    if deploy:
        print(f"\n  DEPLOY  ${sum(x[2] for x in deploy):,.0f}   (cap ${slot:,.0f} per position)")
        for t, have, amt, rk in deploy:
            to = have + amt
            short = "   <- partial, remainder of the raise" if to < slot * 0.98 else ""
            print(f"    {'BUY ' if have < 1 else 'ADD ':9s} {t:6s}  ${amt:>10,.0f}   rank {rk:>2}"
                  f"   ${have:,.0f} -> ${to:,.0f}{short}")
    if cash_left > 1:
        print(f"\n    unallocated to cash: ${cash_left:,.0f}")
    if frozen:
        print(f"\n    BLOCKED BY 31-DAY RULE: "
              f"{', '.join(f'{t} ({config.MIN_HOLD_DAYS-d}d)' for t, d in frozen.items())}")
    if deferred:
        print(f"    DEFERRED sells (turnover cap): {', '.join(deferred)}")
    queued = [t for t in target if t not in val and t not in [d[0] for d in deploy]]
    if queued:
        print(f"\n    QUEUED for later cycles: {', '.join(queued)}")

    if book:
        macro_of = dict(zip(df.ticker, df.macro))
        exp = {}
        for t, v in val.items():
            k = macro_of.get(t, "UNTAGGED")
            exp[k] = exp.get(k, 0.0) + v
        print(f"\n  MACRO EXPOSURE (current book, by dollars)")
        for k, v in sorted(exp.items(), key=lambda kv: -kv[1]):
            pct, cap = v / book * 100, config.MACRO_CAPS.get(k)
            flag = (f"   [cap {cap*100:.0f}%]" + ("  <-- OVER" if pct > cap * 100 + 0.5 else "")
                    if cap is not None else "")
            print(f"    {k:12s} {pct:5.1f}%  ${v:>10,.0f}{flag}")

    tgt = ranked[ranked.ticker.isin(target)]
    if len(tgt):
        print(f"\n  TARGET COMPOSITION ({len(target)} positions, "
              f"max {config.MAX_PER_GROUP}/group = {config.MAX_PER_GROUP/config.N_POSITIONS*100:.0f}%)")
        for g, n in tgt.groupby("group").size().sort_values(ascending=False).items():
            print(f"    {g:14s} {n}  ({n/config.N_POSITIONS*100:4.1f}%)  "
                  f"{', '.join(tgt[tgt.group == g].ticker)}")

    qualified = ranked[ranked["mom"] > config.MIN_ABSOLUTE_MOMENTUM].shape[0]
    if qualified < config.N_POSITIONS:
        print(f"\n    ! only {qualified} names pass the trend filter -- route "
              f"{config.N_POSITIONS - qualified} position(s) to {config.DEFENSIVE_TICKER}")

    if "nav" in df:
        snap = df[["ticker", "nav"]].dropna().copy()
        snap.insert(0, "asof", today)
        os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
        snap.to_csv(HISTORY, mode="a", header=not os.path.exists(HISTORY), index=False)
        print(f"\n  archived {len(snap)} NAVs to history/navs.csv")
    print()


if __name__ == "__main__":
    main()
