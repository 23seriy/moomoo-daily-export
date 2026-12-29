#!/usr/bin/env python3
"""
Daily read-only Moomoo export for Sergei. Run by launchd on his Mac.

Writes moomoo_portfolio.json into OUTPUT_DIR (a Google Drive synced folder),
so Phoenix can read it via the Google Drive connector.
Read-only: no unlock_trade, no orders. OpenD must be running and logged in;
if it isn't, the script logs and exits without touching the last good file.
"""
import json
import os
import sys
from datetime import datetime

# >>> EDIT THIS: folder inside your Google Drive (synced by Drive for Desktop)
OUTPUT_DIR = os.path.expanduser("~/Google Drive/My Drive/Moomoo")
# If Drive for Desktop uses a different path, check Finder > Google Drive.
# Common alternatives:
#   "~/Library/CloudStorage/GoogleDrive-<your email>/My Drive/Moomoo"

LOG = os.path.expanduser("~/Library/Logs/moomoo_daily.log")
MARKER = os.path.expanduser("~/.moomoo_export_done")

# Once-a-day guard: launchd checks hourly; exit silently if today's
# export already succeeded. Delete ~/.moomoo_export_done to force a run.
_today = datetime.now().strftime("%Y-%m-%d")
if os.path.exists(MARKER) and open(MARKER).read().strip() == _today:
    sys.exit(0)

def log(msg):
    line = f"{datetime.now().isoformat(timespec='seconds')} {msg}"
    print(line)
    with open(LOG, "a") as fh:
        fh.write(line + "\n")

try:
    from moomoo import (OpenSecTradeContext, TrdMarket, TrdEnv,
                    SecurityFirm, Currency, RET_OK)
except ImportError:
    log("ERROR: moomoo-api not installed (pip3 install moomoo-api)")
    sys.exit(1)

def records(df):
    if df is None or getattr(df, "empty", True):
        return []
    return df.astype(object).where(df.notna(), None).to_dict("records")

try:
    ctx = OpenSecTradeContext(filter_trdmarket=TrdMarket.NONE,
                              host="127.0.0.1", port=11111,
                              security_firm=SecurityFirm.FUTUCA)
except Exception as e:
    log(f"ERROR: cannot connect to OpenD ({e}). Is OpenD running/logged in?")
    sys.exit(1)

try:
    ret, accounts = ctx.get_acc_list()
    if ret != RET_OK:
        log(f"ERROR: get_acc_list failed: {accounts}")
        sys.exit(1)

    real = [a for a in records(accounts)
            if str(a.get("trd_env", "")).upper().endswith("REAL")]
    if not real:
        log("ERROR: no REAL accounts (OpenD logged out?)")
        sys.exit(1)

    out = {"exported_at": datetime.now().isoformat(timespec="seconds"),
           "source": "moomoo OpenAPI via local OpenD (read-only, daily)",
           "accounts": []}

    for acc in real:
        acc_id = int(acc["acc_id"])
        entry = {"acc_type": str(acc.get("acc_type", "")),
                 "card_num_last4": str(acc.get("card_num", ""))[-4:]}

        # Moomoo Canada accounts report in CAD; USD conversion is rejected.
        entry["funds"] = None
        for cur in (Currency.CAD, Currency.USD):
            ret, info = ctx.accinfo_query(trd_env=TrdEnv.REAL, acc_id=acc_id,
                                          refresh_cache=True, currency=cur)
            if ret == RET_OK:
                entry["funds"] = records(info)
                break
            entry["funds"] = f"error: {info}"

        ret, pos = ctx.position_list_query(trd_env=TrdEnv.REAL, acc_id=acc_id,
                                           refresh_cache=True)
        if ret == RET_OK:
            keep = ["code", "stock_name", "qty", "can_sell_qty", "average_cost",
                    "nominal_price", "market_val", "unrealized_pl", "pl_ratio",
                    "currency", "position_side"]
            entry["positions"] = [{k: r.get(k) for k in keep}
                                  for r in records(pos)]
        else:
            entry["positions"] = f"error: {pos}"
        out["accounts"].append(entry)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, "moomoo_portfolio.json")
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    os.replace(tmp, path)  # atomic: Phoenix never reads a half-written file
    n = sum(len(a["positions"]) for a in out["accounts"]
            if isinstance(a["positions"], list))
    log(f"OK: wrote {path} ({len(out['accounts'])} accounts, {n} positions)")
    with open(MARKER, "w") as fh:
        fh.write(_today)
finally:
    ctx.close()
