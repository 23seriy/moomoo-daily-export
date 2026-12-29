# moomoo-daily-export

Read-only daily export of a moomoo (Canada) portfolio via the local OpenD gateway.

`moomoo_daily.py` connects to OpenD on `127.0.0.1:11111`, reads account funds
(CAD) and positions for all real accounts, and writes `moomoo_portfolio.json`
atomically into a Google Drive synced folder. No trading unlock, no orders.

## Setup (macOS)

1. Install moomoo OpenD (GUI version) into `/Applications` and log in.
   Keep it running; the script needs it listening on port 11111.
2. `pip3 install moomoo-api`
3. Put `moomoo_daily.py` in your home folder (`~/moomoo_daily.py`).
   Do not put it in Downloads/Desktop/Documents: macOS privacy protection
   blocks launchd jobs from reading those folders.
4. Put `com.sergei.moomoo-daily.plist` in `~/Library/LaunchAgents/`
   (edit the username in the script path), then:
   `launchctl load ~/Library/LaunchAgents/com.sergei.moomoo-daily.plist`

The launchd job checks every hour; a once-a-day marker
(`~/.moomoo_export_done`) makes it export only on the first successful
run of the day, so a missed run catches up the same day.
Delete the marker to force a run. Log: `~/Library/Logs/moomoo_daily.log`.
