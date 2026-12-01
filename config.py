"""Tunable parameters. Everything you'd argue about lives here."""

# --- Portfolio shape ---
N_POSITIONS   = 16     # target number of holdings
MAX_PER_GROUP = 4      # max from one theme group (4/16 = 25% conviction cap)

# Never hold two ETFs that are near-duplicates (XLK/VGT, SMH/SOXX, GLD/IAU,
# ITA/PPA/XAR). This is what stops "4 tech positions" collapsing into one bet
# wearing four tickers. See the `sub` column in universe.csv.
MAX_PER_SUBSTITUTE = 1

# --- Trading discipline ---
HYSTERESIS_RANKS = 3   # only replace once a holding falls this far past the cutoff

# Turnover ceiling per cycle. 4 of 16 = 25% of the book, so a full
# repositioning paces over ~4 cycles. A CEILING, not a quota -- forcing 4 swaps
# every month would eventually sell ranks 13-16 to buy 17-20, paying spreads to
# get worse.
MAX_SWAPS_PER_CYCLE = 4

# --- Signal blend ---
# 0.0 = pure 12-1. 0.4 = 60/40 with a recent window (3mo compounded with MTD).
# Measured cost of turning it on: funds FAILING the absolute-trend test on pure
# 12-1 climbed 18-26 places -- reversal re-entering through the side door. Which
# is why the trend filter below always runs on PURE 12-1, never the blend.
SIGNAL_BLEND = 0.0

# --- Macro exposure caps --- not a forecast, a refusal to stack one bet
MACRO_CAPS = {
    "GEO_HEDGE": 0.40,   # gold, defense, energy
    "RATE_SENS": 0.30,   # biotech, pharma, clean energy, REITs, utilities, homebuilders
    "GROWTH":    0.35,   # tech, semis, software, comm
    "CYCLICAL":  0.35,   # industrials, materials, financials, discretionary
    "STAPLE":    0.25,   # staples, broad health, agriculture
}
MACRO_CAPS_BIND = True   # False = report only

MIN_ABSOLUTE_MOMENTUM = 0.0   # absolute trend filter
MIN_HOLD_DAYS = 31            # mutual funds only; ETFs are exempt
DEFENSIVE_TICKER = "SGOV"
