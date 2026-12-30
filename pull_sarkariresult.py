import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

POSTS_FILE = Path("site/posts.json")
BACKUP_FILE = Path("site/posts.backup.json")
PER_CATEGORY_LIMIT = 30  # 30 x 6 = up to 180 full, verified posts

SOURCES = [
    ("result", "https://www.sarkariresult.com/result/"),
    ("admit_card", "https://www.sarkariresult.com/admitcard/"),
    ("latest_jobs", "https://www.sarkariresult.com/latestjob/"),
    ("answer_key", "https://www.sarkariresult.com/answerkey/"),
    ("syllabus", "https://www.sarkariresult.com/syllabus/"),
    ("admission", "https://www.sarkariresult.com/admission/"),
]

SKIP_DOMAINS = (
    "sarkariresult.com", "sarkariresults.org", "t.me", "telegram",
    "whatsapp.com", "facebook.com", "instagram.com", "twitter.com",
    "x.com", "youtube.com", "play.google.com", "apps.apple.com",
    "sarkariresulttools", "pdfresizer"
)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
    "Connection": "keep-alive",
})

def clean(txt: str) -> str:
    return re.sub(r"\s+", " ", txt or "").strip()

def make_id(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:55]
    h = hashlib.md5(title.lower().encode("utf-8")).hexdigest()[:6]
    return f"{slug}-{h}"

def fetch(url: str) -> str:
    for attempt in range(2):
        try:
            r = SESSION.get(url, timeout=15)
            if r.status_code == 200 and r.text:
                return r.text
        except Exception:
            time.sleep(0.8)
    return ""

def parse_sr_post_date(text: str, now: datetime) -> tuple[str, str]:
    """Parse SarkariResult '29 December 2026 | 04:15 PM' into (iso_utc, display_date)."""
    m = re.search(r"(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})", text)
    if m:
        raw = m.group(1)
        for fmt in ("%d %B %Y", "%d %b %Y"):
            try:
                dt = datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc)
                return dt.strftime("%Y-%m-%dT%H:%M:%SZ"), dt.strftime("%d %b %Y")
            except ValueError:
                continue
    return now.strftime("%Y-%m-%dT%H:%M:%SZ"), now.strftime("%d %b %Y")

def scrape_detail(title: str, cat: str, url: str, last_date: str, now: datetime) -> dict:
    html_text = fetch(url)
    pub_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    disp_date = now.strftime("%d %b %Y")
    short_info = f"Official update for {title}. Check Important Dates, Fee, Age Limit, and Direct Links below."
    dates, fees, ages, links = [], [], [], []
    seen_urls = set()

    if html_text:
        soup = BeautifulSoup(html_text, "html.parser")

        # 1. Extract Post Date & Short Information
        for tr in soup.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) < 2:
                continue
            k = clean(tds[0].get_text(" ", strip=True)).lower()
            v = clean(tds[1].get_text(" ", strip=True))
            if "post date" in k and v:
                pub_iso, disp_date = parse_sr_post_date(v, now)
            elif "short information" in k and len(v) > 25:
                short_info = re.sub(r"sarkari\s*result(\.com)?", "ResultSaar.in", v, flags=re.I)

        # 2. Extract Important Dates, Application Fee, Age Limit
        for td in soup.find_all("td"):
            txt = clean(td.get_text(" ", strip=True))
            low = txt.lower()
            lis = [clean(li.get_text(" ", strip=True)) for li in td.find_all("li") if len(clean(li.get_text(" ", strip=True))) > 4]
            if not lis:
                continue
            if "important dates" in low and not dates:
                dates = lis[:12]
                if not last_date:
                    for d_line in dates:
                        m = re.search(r"last\s*date.*?(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})", d_line, re.I)
                        if m:
                            last_date = m.group(1)
                            break
            elif "application fee" in low and not fees:
                fees = lis[:10]
            elif "age limit" in low and not ages:
                ages = lis[:8]

        # 3. Extract Official Links (skipping SarkariResult self-links/socials)
        for tr in soup.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) < 2:
                continue
            row_label = clean(tds[0].get_text(" ", strip=True))
            if any(bad in row_label.lower() for bad in ("android app", "ios app", "telegram", "whatsapp", "sarkari result", "tools", "channel")):
                continue
            for a in tr.find_all("a", href=True):
                href = a["href"].strip()
                if not href.startswith("http") or href in seen_urls:
                    continue
                if any(bad in href.lower() for bad in SKIP_DOMAINS):
                    continue
                lbl = row_label if len(row_label) > 3 and "click here" not in row_label.lower() else clean(a.get_text(" ", strip=True))
                if not lbl or lbl.lower() in ("click here", "download"):
                    lbl = "Official Link"
                links.append({"label": lbl[:80], "url": href})
                seen_urls.add(href)
                if len(links) >= 8:
                    break
            if len(links) >= 8:
                break

    if not links:
        links = [{"label": "Official Notice / Details", "url": url}]

    return {
        "id": make_id(title),
        "title": title,
        "category": cat,
        "board": title.split()[0].upper() if title.split() else "GOVT",
        "year": now.year,
        "publishedAt": pub_iso,
        "updatedDate": disp_date,
        "notificationDate": disp_date,
        "lastDate": last_date,
        "shortInfo": short_info,
        "importantDates": dates,
        "applicationFee": fees,
        "ageLimit": ages,
        "vacancies": [],
        "links": links,
        "_source_url": url,
        "_enriched": True,
        "isTicker": False,
        "isHighlight": False,
    }

def main():
    now = datetime.now(timezone.utc)
    if POSTS_FILE.exists() and not BACKUP_FILE.exists():
        shutil.copy2(POSTS_FILE, BACKUP_FILE)
        print(f"Backed up old posts.json to {BACKUP_FILE}")

    all_posts = []
    seen_titles = set()

    for cat, list_url in SOURCES:
        print(f"\nFetching category [{cat}] from {list_url} ...")
        html_text = fetch(list_url)
        if not html_text:
            print(f"  [WARN] Failed to load {list_url}")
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
            norm = re.sub(r"[^a-z0-9]+", "", title.lower())
            if norm in seen_titles:
                continue
            seen_titles.add(norm)
            full_li = clean(li.get_text(" ", strip=True))
            m = re.search(r"Last\s*Date\s*:?\s*([0-9]{1,2}/[0-9]{1,2}/[0-9]{4})", full_li, re.I)
            last_date = m.group(1) if m else ""
            candidates.append((title, href, last_date))
            if len(candidates) >= PER_CATEGORY_LIMIT:
                break

        print(f"  Found {len(candidates)} posts. Pulling full details...")
        for idx, (title, href, last_date) in enumerate(candidates, 1):
            print(f"  [{idx}/{len(candidates)}] {title[:65]}")
            post = scrape_detail(title, cat, href, last_date, now)
            all_posts.append(post)
            time.sleep(0.25)

    # Mark top 8 overall as homepage highlight tiles and top 5 as ticker
    for p in all_posts[:8]:
        p["isHighlight"] = True
    for p in all_posts[:5]:
        p["isTicker"] = True

    POSTS_FILE.write_text(json.dumps({"posts": all_posts}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {len(all_posts)} complete SarkariResult posts to {POSTS_FILE}. Rebuilding site...")
    subprocess.run([sys.executable, "fix_and_build.py"], check=True)

if __name__ == "__main__":
    main()
