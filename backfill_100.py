import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bs4 import BeautifulSoup
from auto_update import (
    POSTS_FILE,
    SARKARI_SOURCES,
    clean,
    extract_detail_and_verify,
    fetch,
    norm_key,
)

PER_TAB_LIMIT = 100

def main():
    now = datetime.now(timezone.utc)
    fallback_old = (now - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")

    raw = json.loads(POSTS_FILE.read_text(encoding="utf-8")) if POSTS_FILE.exists() else {"posts": []}
    posts = raw.get("posts", raw) if isinstance(raw, dict) else raw
    seen = {norm_key(str(p.get("title", ""))) for p in posts if isinstance(p, dict)}

    added_posts = []

    for cat, list_url in SARKARI_SOURCES:
        print(f"\n=== Backfilling [{cat}] (up to {PER_TAB_LIMIT}) ===")
        html_text = fetch(list_url, timeout=20)
        if not html_text:
            print(f"  [WARN] Could not load {list_url}")
            continue

        soup = BeautifulSoup(html_text, "html.parser")
        candidates = []
        for li in soup.select("div#post ul li, ul li"):
            a = li.find("a", href=True)
            if not a:
                continue
            title = clean(a.get_text(" ", strip=True))
            href = a["href"].strip()
            if len(title) < 12 or not href.startswith("http") or "sarkariresult.com" not in href.lower():
                continue
            k = norm_key(title)
            if k in seen:
                continue
            seen.add(k)
            m = re.search(r"Last\s*Date\s*:?\s*([0-9]{1,2}/[0-9]{1,2}/[0-9]{4})", clean(li.get_text(" ", strip=True)), re.I)
            last_date = m.group(1) if m else ""
            candidates.append((title, href, last_date))
            if len(candidates) >= PER_TAB_LIMIT:
                break

        print(f"  Found {len(candidates)} new past posts to fetch...")
        for idx, (title, href, last_date) in enumerate(candidates, 1):
            print(f"  [{cat} {idx}/{len(candidates)}] {title[:60]}")
            item = extract_detail_and_verify(title, cat, href, last_date, now, "sarkariresult")
            # Prevent un-dated past posts from showing the 72h NEW badge
            if item["publishedAt"] == now.strftime("%Y-%m-%dT%H:%M:%SZ") and idx > 10:
                item["publishedAt"] = fallback_old
            added_posts.append(item)
            time.sleep(0.25)

    if added_posts:
        posts.extend(added_posts)
        POSTS_FILE.write_text(json.dumps({"posts": posts}, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nBackfill complete! Added {len(added_posts)} full past notifications. Rebuilding site...")
    subprocess.run([sys.executable, "fix_and_build.py"], check=True)

if __name__ == "__main__":
    main()
