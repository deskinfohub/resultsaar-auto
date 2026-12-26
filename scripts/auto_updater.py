#!/usr/bin/env python3
"""
ResultSaar (resultsaar.in) — 24x7 Auto-Updater Bot
Runs via GitHub Actions every 20 minutes at Rs. 0/month.
Fetches latest notices directly from official Indian exam portals,
deduplicates against site/posts.json, updates site/sync_meta.json,
and optionally sends instant Telegram alerts.
"""

import hashlib
import json
import os
import re
from datetime import datetime, timezone, timedelta
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

IST = timezone(timedelta(hours=5, minutes=30))
NOW_IST = datetime.now(IST)
TODAY_STR = NOW_IST.strftime("%d %b %Y")
CURRENT_YEAR = NOW_IST.year

POSTS_PATH = os.path.join("site", "posts.json")
META_PATH = os.path.join("site", "sync_meta.json")
SITEMAP_PATH = os.path.join("site", "sitemap.xml")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "en-IN,en;q=0.9",
}

# Official Indian Exam Notice Boards
SOURCES = [
    {"board": "SSC", "url": "https://ssc.gov.in/", "keywords": ["notice", "result", "admit", "answer", "exam", "recruitment", "cgl", "chsl", "mts", "gd", "cpo", "steno"]},
    {"board": "UPSC", "url": "https://upsc.gov.in/whats-new", "keywords": ["result", "exam", "admit", "recruitment", "answer", "nda", "cds", "epfo", "civil", "capf"]},
    {"board": "Railway", "url": "https://www.rrbcdg.gov.in/", "keywords": ["cen", "ntpc", "je", "alp", "technician", "result", "admit", "answer", "city", "cbt", "rpf"]},
    {"board": "Railway", "url": "https://rrcer.org/", "keywords": ["apprentice", "notice", "merit", "result", "recruitment"]},
    {"board": "Railway", "url": "https://www.rrc-wr.com/", "keywords": ["apprentice", "notice", "merit", "result", "recruitment"]},
    {"board": "Banking", "url": "https://www.ibps.in/", "keywords": ["crp", "clerk", "po", "rrb", "result", "score", "call letter", "admit", "mains", "prelims"]},
    {"board": "Bihar", "url": "https://www.bpsc.bih.nic.in/", "keywords": ["important notice", "result", "admit", "answer", "advt", "recruitment", "cce", "tre", "aedo"]},
    {"board": "UP", "url": "https://uppsc.up.nic.in/", "keywords": ["notice", "result", "admit", "answer", "key", "pcs", "ro", "aro", "recruitment"]},
    {"board": "UP", "url": "https://upsssc.gov.in/", "keywords": ["notice", "result", "admit", "answer", "pet", "mains", "recruitment"]},
]


def classify_category(text: str) -> str:
    t = text.lower()
    if any(k in t for k in ["answer key", "response sheet", "objection"]):
        return "answer_key"
    if any(k in t for k in ["admit card", "call letter", "hall ticket", "city intimation", "e-call"]):
        return "admit_card"
    if any(k in t for k in ["result", "merit list", "scorecard", "score card", "cutoff", "cut-off", "shortlist"]):
        return "results"
    if any(k in t for k in ["syllabus", "exam pattern", "scheme of exam"]):
        return "syllabus"
    if any(k in t for k in ["admission", "counselling", "gate", "clat", "cuet", "neet", "jee"]):
        return "admission"
    return "latest_jobs"


def extract_date_hint(text: str) -> str:
    m = re.search(r"(\d{1,2}[-/.]\d{1,2}[-/.]20\d{2}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+20\d{2})", text, re.I)
    return m.group(1) if m else ""


def clean_title(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text[:180]


def make_id(board: str, title: str, url: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:42]
    short_hash = hashlib.md5((title.lower() + "|" + url).encode("utf-8")).hexdigest()[:6]
    return f"auto-{board.lower()}-{slug}-{short_hash}"


def fetch_source(src: dict) -> list:
    found = []
    try:
        resp = requests.get(src["url"], headers=HEADERS, timeout=18, verify=True)
        if resp.status_code != 200:
            print(f"[WARN] {src['url']} returned HTTP {resp.status_code}")
            return found
        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            txt = clean_title(a.get_text(" ", strip=True))
            if len(txt) < 18 or len(txt) > 175:
                continue
            lower = txt.lower()
            if not any(kw in lower for kw in src["keywords"]):
                continue
            href = urljoin(src["url"], a["href"].strip())
            if not href.startswith("http"):
                continue
            found.append({
                "board": src["board"],
                "title": txt,
                "url": href,
                "source_url": src["url"]
            })
            if len(found) >= 12:
                break
    except Exception as exc:
        print(f"[SKIP] {src['url']}: {exc}")
    return found


def send_telegram(new_items: list):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id or not new_items:
        return
    lines = [f"<b>ResultSaar Auto-Alert ({len(new_items)} New)</b>"]
    for item in new_items[:8]:
        lines.append(f"• [{item['board']}] {item['title']}
  {item['links'][0]['url']}")
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": "
".join(lines), "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=10,
        )
    except Exception as exc:
        print(f"[WARN] Telegram alert failed: {exc}")


def main():
    with open(POSTS_PATH, "r", encoding="utf-8") as f:
        posts = json.load(f)

    existing_keys = set()
    for p in posts:
        existing_keys.add(p.get("title", "").strip().lower())
        for l in p.get("links", []):
            existing_keys.add(l.get("url", "").strip().lower())

    new_entries = []
    for src in SOURCES:
        scraped = fetch_source(src)
        for item in scraped:
            t_key = item["title"].strip().lower()
            u_key = item["url"].strip().lower()
            if t_key in existing_keys or u_key in existing_keys:
                continue
            existing_keys.add(t_key)
            existing_keys.add(u_key)

            cat = classify_category(item["title"])
            date_hint = extract_date_hint(item["title"])
            entry = {
                "id": make_id(item["board"], item["title"], item["url"]),
                "title": item["title"],
                "shortTitle": item["title"][:34],
                "category": cat,
                "board": item["board"],
                "year": CURRENT_YEAR,
                "badge": "AUTO",
                "isTicker": True,
                "isHighlight": False,
                "highlightColor": "#0F2B46",
                "updatedDate": TODAY_STR,
                "notificationDate": date_hint or TODAY_STR,
                "lastDate": "",
                "shortInfo": f"Auto-detected official update from {item['board']} portal ({item['source_url']}). Click the official link below to view the full notice or PDF.",
                "importantDates": [
                    f"Detected on ResultSaar: {NOW_IST.strftime('%d %b %Y, %I:%M %p IST')}",
                    "Check linked official PDF/notice for exact application & exam dates"
                ],
                "applicationFee": ["Refer to linked Official Notification PDF"],
                "ageLimit": ["Refer to linked Official Notification PDF"],
                "vacancies": [{"post": item["title"], "total": "Check Official PDF", "eligibility": "Refer to Official Notice"}],
                "links": [
                    {"label": "Direct Official Notice / PDF Link", "url": item["url"]},
                    {"label": f"{item['board']} Official Website", "url": item["source_url"]}
                ]
            }
            new_entries.append(entry)

    if new_entries:
        posts = new_entries + posts
        # Keep top 500 records to keep JSON ultra-fast
        posts = posts[:500]
        with open(POSTS_PATH, "w", encoding="utf-8") as f:
            json.dump(posts, f, indent=2, ensure_ascii=False)
        send_telegram(new_entries)

    meta = {
        "lastSyncIST": NOW_IST.strftime("%d %b %Y, %I:%M %p IST"),
        "mode": "Auto-Sync Active (Every 20 Mins)",
        "sourcesTracked": len(SOURCES),
        "newPostsLastRun": len(new_entries),
        "totalPosts": len(posts)
    }
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    # Refresh sitemap lastmod
    sitemap = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://resultsaar.in/</loc>
    <lastmod>{NOW_IST.strftime('%Y-%m-%d')}</lastmod>
    <changefreq>hourly</changefreq>
    <priority>1.0</priority>
  </url>
</urlset>
"""
    with open(SITEMAP_PATH, "w", encoding="utf-8") as f:
        f.write(sitemap)

    print(f"[DONE] Synced at {meta['lastSyncIST']} | New posts added: {len(new_entries)} | Total: {len(posts)}")


if __name__ == "__main__":
    main()
