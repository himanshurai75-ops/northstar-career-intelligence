# Northstar v1.0 discovery workbook

The existing paired Google Sheet is the live report. Open Northstar for today, yesterday and Monday to date in IST. All Leads uses the last observation for each normalized URL. A repeat sighting can move a listing to today. A score is evidence from the indicated channel. Missing scores are unknown. Archive records are historical and may be closed. Never apply based on a discovery record alone.

Runs joins seven IST days of plans, Apify receipts, cloud scan logs and Gmail intake receipts. A cloud scan maps to its nearest daily slot. A timestamp confirms a recorded start only. Missing receipts are not proof of failure. The intake receipt series starts 26 December 2026. Activity includes the event stream and cloud and Gmail receipts. Applications and Outreach retain their existing stages.

## Operating conditions

- Cloud discovery runs at 07, 12, 17 and 22 IST using the existing Apps Script. The separate connected Gmail job runs 15 minutes later. It appends start, finish, status, unique listings, new keys, emails checked and sanitized notes to Gmail Runs. Both automations are managed outside this repository.
- The Windows service requires an awake laptop, network, working local database and connected accounts. LinkedIn jobs and posts run daily at 08 and 09. iimjobs runs Monday and Thursday at 10, Naukri Wednesday at 11 and Indeed Friday at noon. Existing Free allowance and reservation checks are mandatory. Network failures during preflight retry after five minutes. Runs that may have started are never automatically repeated for the same slot.
- A five-minute background refresh publishes changed nonempty managed discovery tables for already paired profiles. Keep the normal board sync for edits and applications. Check Runs for delays and service logs for sync failures. Reopen the desktop app after a Windows sign-out and sign-in to load backend changes.
- Filter All Leads by channel or stage. Clear filters to restore the full view. Never sort or edit spilled formula ranges manually. Unhide the original tabs to inspect source detail.

## Reproducing the views

The deployed workbook already has the views. Do not replay the creation batch on it. The JSON file beside this guide is a Sheets API batchUpdate template for an empty reporting layer on a compatible private copy with the original source headers, US locale and GMT timezone. Check all referenced tabs first. Confirm Activity is the managed combined view, back up its formula, and replace ACTIVITY_TAB_ID with its numeric ID. Local Activity must be the separate local event target. Check the five new sheet IDs and names are free. Apply once, validate dates, counts and formula spills, then move Northstar, All Leads, Runs, Activity, Applications and Outreach to the front and hide supporting tabs. Preserve original sheet IDs. Expand All Leads before 14,000 and Runs before 5,000 rows.

Use tools/legacy_discovery.py with the folder of trusted historical discovery exports. It prints JSON rows. Review the links before loading CSV Archive A2:G with RAW values. Keep local data, account credentials, logs, workbook IDs and exports out of Git. No job records or email data are needed to install the views.
