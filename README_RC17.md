# ResultSaar RC17 — cumulative population repair (27 Dec 2026)

This is a source and local-preview release for the existing ResultSaar Cloudflare Pages / GitHub setup. It preserves the original layout, branding and ExamSaar promotion. It is not a redesign, a replacement host, or a paid service.

## Changes
* The old publisher's RC11-marker condition could skip previously prepared detail enrichment. RC17 always merges the complete candidate baseline, existing live records, and reviewed updates, preserves all original IDs, and preserves newer checked-date reviewed records.
* Compact homepage lists public-facing open/upcoming jobs and recent candidate notices. Application facts live on the individual recruitment page. Technical counters and ticker remain hidden on the homepage.
* The archive and search default to the latest three calendar years (2024–2026 on the release date); unknown-date entries can be inspected using the Unknown filter. Older or undated source records are retained in the underlying index, not silently removed.
* 15 content patches, including 8 historical cycles added (SSC and RRB). RCF Finance now includes the essential experience requirement, official notification, application link, selection weights and post-wise reservation. Bank of Maharashtra has dates, categories, fees, eligibility and salary. NABARD, Sainik Bank and SSC CGL 2024 use reviewed public copies of advertisements where the employer-hosted original PDF was unavailable; links and evidence limitations are explicitly labelled. Older Railway counts and dates are labelled original, not necessarily final.
* Additional source registrations, contextual RCF/IBPS retrieval, separate recruitment cycles and conflicting date detection. The existing GitHub Actions schedule remains every 20 minutes, using supported official sources. Actual execution and hosting sync still need verification.

## Snapshot and limits
As packaged: 1,671 retained records (1,663 prior IDs plus 8 new records); 445 with dates in 2024–2026, 1,111 undated; 163 classified recruitment records across all dates, 64 dated in the three-year window; 14 listed open as of December 27; 75 registered sources, 10 successful in the inherited last run. These are inventory counts, not proof of coverage. Only 19 recruitment records have all six headline fields (vacancy, qualification, fee, age, salary, selection). Missing facts are flagged, never invented. Full three-year history, comprehensive detail enrichment and SarkariResult coverage parity remain incomplete. No new infrastructure is required.

## Preview
Extract the ZIP into a new folder. In that folder run:
```powershell
powershell -ExecutionPolicy Bypass -File .\Preview.ps1
```
Open RCF Officer (Finance), Bank of Maharashtra and NABARD from the homepage or search. Check the archive year filters and Railway NTPC 2024.

## Publish
After checking preview, run:
```powershell
powershell -ExecutionPolicy Bypass -File .\Publish.ps1 -Deploy
```
Requires the existing Python, Git and authorized GitHub account. It clones the current main branch from deskinfohub/resultsaar-auto, checks the expected ancestor, merges and validates data, commits, and pushes normally (no force push). Existing automatic Cloudflare Pages deployment is assumed. If main changed during the operation, the push intentionally fails rather than overwriting updated data. Rerun from a fresh clone. The script prints the previous commit for rollback. Confirm the deployed source serves RC17: https://resultsaar.in/sync_meta.json should contain contentRelease RC17. Then check the homepage and RCF page.

## Test results
Python schema/source/merge tests, JavaScript simulated-DOM checks and offline sync passed. A simulated older RC11 dataset with removed RCF details recovered correctly from the cumulative merge. Browser rendering on a real mobile browser was not tested; browser executable was unavailable. No authenticated production deploy or live side-by-side comparison could be verified from this environment. Do not represent this release as complete parity or real-time automatic coverage.
