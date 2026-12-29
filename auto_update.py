import hashlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

POSTS_FILE = Path("site/posts.json")
SR_PER_CAT = 25
FJA_PER_CAT = 15

SARKARI_SOURCES = [
    ("result", "https://www.sarkariresult.com/result/"),
    ("admit_card", "https://www.sarkariresult.com/admitcard/"),
    ("latest_jobs", "https://www.sarkariresult.com/latestjob/"),
    ("answer_key", "https://www.sarkariresult.com/answerkey/"),
    ("syllabus", "https://www.sarkariresult.com/syllabus/"),
    ("admission", "https://www.sarkariresult.com/admission/"),
]

FREEJOB_SOURCES = [
    ("latest_jobs", "https://www.freejobalert.com/latest-notifications/"),
    ("admit_card", "https://www.freejobalert.com/admit-card/"),
    ("result", "https://www.freejobalert.com/exam-results/"),
    ("answer_key", "https://www.freejobalert.com/answer-key/"),
    ("syllabus", "https://www.freejobalert.com/syllabus/"),
]

SKIP_DOMAINS = (
    "sarkariresult.com", "sarkariresults.org", "freejobalert.com",
    "t.me", "telegram", "whatsapp.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "youtube.com", "play.google.com", "apps.apple.com",
    "sarkariresulttools", "pdfresizer"
)

OFFICIAL_HINTS = (
    ".gov.in", ".nic.in", ".ac.in", ".org.in", ".edu.in", ".res.in",
    "ibps.in", "nta.ac.in", "upsc.gov.in", "ssc.gov.in", "indianrailways",
    "rrbcdg", "sbi.co.in", "rbi.org.in", ".pdf"
)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept-Language": "en-IN,en;q=0.9",
})

def clean(txt: str) -> str:
    return re.sub(r"\s+", " ", txt or "").strip()

def norm_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", title.lower())

def make_id(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:55]
    h = hashlib.md5(title.lower().encode("utf-8")).hexdigest()[:6]
    return f"{slug}-{h}"

def fetch(url: str, timeout: int = 14) -> str:
    try:
        r = SESSION.get(url, timeout=timeout)
        if r.status_code == 200 and r.text:
            return r.text
    except Exception:
        pass
    return ""

def verify_official_url(url: str) -> bool:
    """Source 3: Verify that the official portal/PDF link is reachable."""
    try:
        r = SESSION.head(url, timeout=7, allow_redirects=True)
        if 200 <= r.status_code < 400:
            return True
        if r.status_code in (403, 405):
            # Many .gov.in servers block HEAD; fallback to lightweight streamed GET
            r2 = SESSION.get(url, timeout=8, stream=True, allow_redirects=True)
            ok = 200 <= r2.status_code < 400
            r2.close()
            return ok
    except Exception:
        return False
    return False

def parse_post_date(text: str, now: datetime) -> tuple[str, str]:
    m = re.search(r"(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})", text)
    if m:
        for fmt in ("%d %B %Y", "%d %b %Y"):
            try:
                dt = datetime.strptime(m.group(1), fmt).replace(tzinfo=timezone.utc)
                return dt.strftime("%Y-%m-%dT%H:%M:%SZ"), dt.strftime("%d %b %Y")
            except ValueError:
                continue
    return now.strftime("%Y-%m-%dT%H:%M:%SZ"), now.strftime("%d %b %Y")

def extract_detail_and_verify(title: str, cat: str, source_url: str, last_date: str, now: datetime, source_name: str) -> dict:
    html_text = fetch(source_url)
    pub_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    disp_date = now.strftime("%d %b %Y")
    short_info = f"Official update for {title}. Check Important Dates, Fee, Age Limit, and Verified Official Links below."
    dates, fees, ages, raw_links = [], [], [], []
    seen_urls = set()

    if html_text:
        soup = BeautifulSoup(html_text, "html.parser")

        for tr in soup.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) < 2:
                continue
            k = clean(tds[0].get_text(" ", strip=True)).lower()
            v = clean(tds[1].get_text(" ", strip=True))
            if "post date" in k and v:
                pub_iso, disp_date = parse_post_date(v, now)
            elif "short information" in k and len(v) > 25:
                short_info = re.sub(r"(sarkari\s*result|free\s*job\s*alert)(\.com)?", "ResultSaar.in", v, flags=re.I)

        for td in soup.find_all("td"):
            low = clean(td.get_text(" ", strip=True)).lower()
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

        for tr in soup.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) < 2:
                continue
            row_label = clean(tds[0].get_text(" ", strip=True))
            if any(bad in row_label.lower() for bad in ("android app", "ios app", "telegram", "whatsapp", "sarkari result", "freejobalert", "tools", "channel")):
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
                raw_links.append({"label": lbl[:80], "url": href})
                seen_urls.add(href)
                if len(raw_links) >= 6:
                    break
            if len(raw_links) >= 6:
                break

    # Source 3: Verify official links live
    verified_links = []
    other_links = []
    is_official_verified = False

    for lk in raw_links:
        u = lk["url"]
        if any(h in u.lower() for h in OFFICIAL_HINTS):
            if verify_official_url(u):
                verified_links.append({"label": f"{lk['label']} (Official Verified)", "url": u})
                is_official_verified = True
            else:
                other_links.append(lk)
        else:
            other_links.append(lk)

    final_links = verified_links + other_links
    if not final_links:
        final_links = [{"label": "Official Notice / Details", "url": source_url}]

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
        "links": final_links,
        "source": source_name,
        "officialVerified": is_official_verified,
        "_source_url": source_url,
        "_enriched": True,
        "isTicker": False,
        "isHighlight": False,
    }

def pull_sarkariresult(seen: set, now: datetime) -> list[dict]:
    results = []
    for cat, list_url in SARKARI_SOURCES:
        html_text = fetch(list_url)
        if not html_text:
            continue
        soup = BeautifulSoup(html_text, "html.parser")
        count = 0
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
            results.append(extract_detail_and_verify(title, cat, href, last_date, now, "sarkariresult"))
            count += 1
            time.sleep(0.2)
            if count >= SR_PER_CAT:
                break
        print(f"[SarkariResult] {cat}: {count} new posts")
    return results

def pull_freejobalert(seen: set, now: datetime) -> list[dict]:
    results = []
    for cat, list_url in FREEJOB_SOURCES:
        html_text = fetch(list_url)
        if not html_text:
            continue
        soup = BeautifulSoup(html_text, "html.parser")
        count = 0
        for tr in soup.select("table tr"):
            tds = tr.find_all("td")
            if len(tds) < 4:
                continue
            board = clean(tds[1].get_text(" ", strip=True))
            post = clean(tds[2].get_text(" ", strip=True))
            last_date = clean(tds[-2].get_text(" ", strip=True)) if len(tds) >= 5 else ""
            a = tr.find("a", href=True)
            href = a["href"].strip() if a else ""
            title = f"{board} {post}".strip()
            if len(title) < 12 or not href.startswith("http") or title.lower().startswith("post date"):
                continue
            k = norm_key(title)
            if k in seen:
                continue
            seen.add(k)
            ld = last_date if re.search(r"\d{2}[-/]\d{2}[-/]\d{4}", last_date) else ""
            results.append(extract_detail_and_verify(title, cat, href, ld, now, "freejobalert"))
            count += 1
            time.sleep(0.2)
            if count >= FJA_PER_CAT:
                break
        print(f"[FreeJobAlert]  {cat}: {count} new posts")
    return results

def main():
    now = datetime.now(timezone.utc)
    raw = json.loads(POSTS_FILE.read_text(encoding="utf-8")) if POSTS_FILE.exists() else {"posts": []}
    posts = raw.get("posts", raw) if isinstance(raw, dict) else raw

    seen = {norm_key(str(p.get("title", ""))) for p in posts if isinstance(p, dict)}

    new_sr = pull_sarkariresult(seen, now)
    new_fja = pull_freejobalert(seen, now)
    new_posts = new_sr + new_fja

    if new_posts:
        posts = new_posts + posts
        POSTS_FILE.write_text(json.dumps({"posts": posts}, indent=2, ensure_ascii=False), encoding="utf-8")

    verified_count = sum(1 for p in new_posts if p.get("officialVerified"))
    print(f"\n3-Source Update Complete: +{len(new_sr)} SarkariResult, +{len(new_fja)} FreeJobAlert ({verified_count} Official-Source Verified).")
    subprocess.run([sys.executable, "fix_and_build.py"], check=True)

if __name__ == "__main__":
    main()
