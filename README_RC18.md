# RC18 — latest vacancies and live synchronization repair
Date: 27 December 2026 IST. Existing layout and branding preserved.

## Changes
- 10 new official recruitment advertisements; 28 public-facing homepage jobs (21 open according to advertised application dates, 1 upcoming, 4 dates unconfirmed, 2 closed), rather than showing only currently open applications. Recent = up to 90 days, plus open/upcoming, capped at 35 on homepage. Full three-year category view retained. The whole index holds 23 open records, including two filtered private/internal notices.
- Restore last successful source check in a compact top bar. Delayed/failed checks are labelled, never falsely presented as live. Browser polls metadata every 60 seconds and reloads changed index data; prior notices remain when retrieval fails.
- The existing GitHub Actions workflow runs on relevant code push, manually, and at minute 7/27/47 each hour. Reuses existing hosting/repository; no added service. Scheduled runs may be delayed, and execution remains subject to GitHub limits and settings. No billing changes.
- 86 configured sources (11 added). Added official dated notice card handling, Hindi job categories and institute recruitment section parsing; registration dates taken only from explicitly labelled fields. Official-source failures preserve existing records. Secondary discovery disabled in scheduled runs to avoid long unreliable fetches. It remains optional in the updater when explicitly run.
- 42 earlier non-reviewed items classified as updates rather than false vacancies. No original IDs removed. All new recruitment records have official links, incomplete fields remain unverified. NITK opening date not confirmed, so not counted open. Some notifications have only partial factual fields.
- Actual checks from GitHub and Cloudflare production were not accessible in this environment. Offline merge, simulated source parsing, UI and index validation passed. Independently verify first scheduled run; no claim of full parity or instant live coverage.

## Apply
Extract into a new folder; run Preview.ps1 from PowerShell. After preview, run Publish.ps1 -Deploy. It preserves existing remote rows and merges the cumulative data. GitHub Actions tab opens after successful push; confirm automatic workflow run succeeds. If no run appears, enable the existing workflow and use Run workflow once on main (do not change billing settings).
Run Check-Live.ps1 after the Cloudflare Pages build to verify the live RC18 metadata and most recent successful check. A new manual or scheduled run can add zero records if no verified new notices were found. Source count is not successful-source count.
