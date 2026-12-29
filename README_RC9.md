# ResultSaar RC9 — consolidated repair
Snapshot: 27 December 2026 (IST).

## Contents and honest status
- 1,309 distinct indexed records: 184 recent/current records and 1,125 archive records at the snapshot date.
- 30 manually source-checked records, including recruitment windows from the official IBPS ongoing-recruitment table, BPSC, UPSC and ISRO. Eleven registration windows are listed open; UPSC Advertisement 16/2026 opens 14 January 2027. One conflicting SBI deadline is intentionally not marked open.
- The legacy index preserves accessed official PDF links, but it is **not** a claim that every old notice is active or every extracted fact has been verified. No raw PDF excerpts or candidate lists are shipped in public data.
- Source register: 67 official URLs, plus bounded Sarkari Result and FreeJobAlert fallback for discovery of official documents only. No copied competitor prose, no TLS bypass.
- Frontend: compact home, search across all records, category and board/year/evidence filters, archive, record detail, official links, mobile CSS and dismissible ExamSaar entry.
- Automation: GitHub Actions scheduled every 20 minutes; GitHub may delay schedules. The actual remote run, source availability, and Cloudflare deployment still need confirmation. No guarantees of coverage of every government notice.
- No paid services required by the code. Existing GitHub/Cloudflare plan quotas apply. Email/Telegram alerts are not enabled by this replacement worker.

## One-command preview
Extract ZIP and run Preview.ps1 in PowerShell (Python at the user's existing Python 3.12 installation). A browser opens on an available local port.
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Preview.ps1
```

## Publish only after preview
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Publish.ps1 -Deploy
```
This clones the existing deskinfohub/resultsaar-auto main branch into a new Desktop directory, validates the release, replaces the site, scripts and sanitized data, commits and pushes. Git authentication must already be configured. It does not force push or modify the original working directory. It removes any raw archive tracked in the current tree; old Git history is not rewritten. Keep the printed rollback commit. Cloudflare requires its existing Git-connected output directory `site`. Open GitHub Actions and use Run workflow once if an immediate sync is needed.

## Source-side operation
```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -X utf8 scripts/sync_rc9.py
```
The engine uses the Python standard library, no pip installation. Failed source checks preserve the last data. Date extraction is restricted to explicit publication/posted dates or a dated official table row. Newly discovered archive leads may be unreviewed. Explicit registration windows are parsed automatically from the IBPS registration table; other application fields are intentionally not guessed. For manual reviewed records, update data/reviewed.json with verified evidence and retain source links. Rebuild offline with `python scripts/sync_rc9.py --offline`. Date windows age out in the frontend as well as at each sync.

## Validation
`python scripts/validate_rc9.py`, `python -m unittest discover -s tests -v`, `node tests/test_ui.js` passed. The Node test uses a simulated DOM, not a real browser; the execution environment had no functioning Chromium binary. No live GitHub/Cloudflare or full network crawler test was performed. The user's earlier source files are preserved separately in RC8, not copied to the public repo.

## Official sources used for manually checked records
- https://www.ibps.in/recruitment/
- https://www.ibps.in/crp-updates/
- https://www.ibps.in/index.php/careers/
- https://www.upsc.gov.in/advertisements/
- https://www.upsc.gov.in/uploads/2026/12/AdvtNo-16-2026-Engl-241226.pdf
- https://bpsc.bihar.gov.in/advertisement/
- https://bpsc.bihar.gov.in/wp-content/uploads/BPSC_content/Notices/Important-Notice_BPSC-20261126-zjoft8.pdf
- https://www.isro.gov.in/Careers.html
- https://www.isro.gov.in/NESACRecruitment25.html
- https://nta.ac.in/Download/Notice/Notice_20261208114953.pdf
