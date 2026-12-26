# ResultSaar (resultsaar.in) — 24x7 Auto-Mode Setup Guide (Rs. 0/Month)

## What This Starter Kit Includes
- `site/` — Live website (`index.html`, `posts.json` with verified Dec 2026 dates + 2023–2026 archive, `config.json`, `sync_meta.json`, `_headers`, `robots.txt`, `sitemap.xml`).
- `scripts/auto_updater.py` — Checks 9 official Indian exam portals (SSC, UPSC, RRB, RRC ER, RRC WR, IBPS, BPSC, UPPSC, UPSSSC), deduplicates, auto-classifies, and updates `site/posts.json`.
- `.github/workflows/auto-sync.yml` — Runs `auto_updater.py` automatically every 20 minutes on GitHub Actions.
- `local-admin/admin.html` — Offline editor for manual edits and toggling the ExamSaar promo banner.

## Step 1: Push to a Free GitHub Repository (3 Minutes)
1. Create a new repository on GitHub (e.g., `resultsaar-auto`).
2. Extract this ZIP on your Windows laptop.
3. Open PowerShell inside the extracted folder and run:
   ```powershell
   git init
   git add .
   git commit -m "Initial ResultSaar Auto-Mode setup"
   git branch -M main
   git remote add origin https://github.com/YOUR_USERNAME/resultsaar-auto.git
   git push -u origin main
   ```

## Step 2: Connect GitHub to Cloudflare Pages (2 Minutes)
1. In Cloudflare Dashboard -> **Workers & Pages** -> **+ Create application** -> **From Git repository**.
2. Select `resultsaar-auto`.
3. Set **Build command** = *(leave empty)* and **Build output directory** = `site`.
4. Click **Save and Deploy**.
5. Remove `resultsaar.in` from the old manual worker (`lucky-cherry-492a` -> Domains -> Remove) and add `resultsaar.in` (and `www.resultsaar.in`) under the new Git-connected project's **Custom domains**.

## Step 3: Verify Auto-Sync Bot on GitHub (1 Minute)
1. Open your GitHub repo -> **Actions** tab -> click **ResultSaar Auto-Sync Official Portals**.
2. Click **Run workflow** once to test immediately.
3. Every 20 minutes from now on, GitHub Actions checks official portals -> commits new notices to `site/posts.json` -> Cloudflare automatically deploys `https://resultsaar.in` in ~30 seconds.

## Step 4 (Optional): Instant Telegram Alerts on Your Phone
1. Create a bot via `@BotFather` on Telegram to get `TELEGRAM_BOT_TOKEN` and your `TELEGRAM_CHAT_ID`.
2. In GitHub repo -> **Settings** -> **Secrets and variables** -> **Actions** -> **New repository secret**:
   - Add `TELEGRAM_BOT_TOKEN`
   - Add `TELEGRAM_CHAT_ID`
3. Whenever a new official notice drops, you get an instant Telegram alert with the direct official link.
