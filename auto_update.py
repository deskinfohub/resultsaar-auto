import hashlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

POSTS_FILE = Path("site/posts.json")
SR_PER_CAT = 25
FJA_PER_CAT = 15
IST = timezone(timedelta(hours=5, minutes=30))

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

BAD_ROW_WORDS = (
    "android app", "ios app", "apple ios", "telegram", "whatsapp",
    "join sarkari", "sarkari result tools", "signature resizer",
    "pdf compress", "follow us", "download mobile app", "freejobalert"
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
    for _ in range(2):
        try:
            r = SESSION.get(url, timeout=timeout)
            if r.status_code == 200 and r.text:
                return r.text
        except Exception:
            time.sleep(0.6)
    return ""

def verify_official_url(url: str) -> bool:
    """Source 3: Verify that the official portal/PDF link is reachable."""
    try:
        r = SESSION.head(url, timeout=7, allow_redirects=True)
        if 200 <= r.status_code < 400:
            return True
        if r.status_code in (403, 405):
            r2 = SESSION.get(url, timeout=8, stream=True, allow_redirects=True)
            ok = 200 <= r2.status_code < 400
            r2.close()
            return ok
    except Exception:
        return False
    return False

def parse_post_date(text: str, fallback_dt: datetime) -> tuple[str, str]:
    """Parse exact release date + time (e.g. '29 December 2026 | 04:15 PM') in IST -> UTC."""
    txt = clean(text)
    m_date = re.search(r"(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})", txt)
    m_time = re.search(r"(\d{1,2}:\d{2}\s*(?:AM|PM))", txt, re.I)

    if m_date:
        d_str = m_date.group(1)
        if m_time:
            t_str = re.sub(r"\s+", " ", m_time.group(1).upper())
            for fmt in ("%d %B %Y %I:%M %p", "%d %b %Y %I:%M %p"):
                try:
                    dt_ist = datetime.strptime(f"{d_str} {t_str}", fmt).replace(tzinfo=IST)
                    dt_utc = dt_ist.astimezone(timezone.utc)
                    return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ"), dt_ist.strftime("%d %b %Y | %I:%M %p")
                except ValueError:
                    continue
        for fmt in ("%d %B %Y", "%d %b %Y"):
            try:
                dt_ist = datetime.strptime(d_str, fmt).replace(tzinfo=IST)
                dt_utc = dt_ist.astimezone(timezone.utc)
                return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ"), dt_ist.strftime("%d %b %Y")
            except ValueError:
                continue

    return fallback_dt.strftime("%Y-%m-%dT%H:%M:%SZ"), fallback_dt.strftime("%d %b %Y")

def extract_clean_sr_table(soup: BeautifulSoup) -> str:
    """Extract the full SarkariResult main table safely without wiping nested tables."""
    best_table = None
    best_score = 0
    for tbl in soup.find_all("table"):
        txt = tbl.get_text(" ", strip=True).lower()
        if len(txt) < 150:
            continue
        score = 0
        for kw, pts in (
            ("some useful important links", 4),
            ("important links", 3),
            ("important dates", 3),
            ("vacancy details", 2),
            ("application fee", 2),
            ("age limit", 1),
            ("how to", 1),
            ("click here", 2),
        ):
            if kw in txt:
                score += pts
        if score >= 3:
            if score > best_score or (score == best_score and best_table and len(txt) < len(best_table.get_text(" ", strip=True))):
                best_table = tbl
                best_score = score

    if not best_table:
        return ""

    t_soup = BeautifulSoup(str(best_table), "html.parser")
    table = t_soup.find("table")
    if not table:
        return ""

    for tag in table.find_all(["script", "style", "iframe", "ins", "noscript", "form"]):
        tag.decompose()

    # Only filter leaf rows — never decompose an outer <tr> that wraps a nested <table>
    for tr in list(table.find_all("tr")):
        if tr.find("table"):
            continue
        row_txt = clean(tr.get_text(" ", strip=True)).lower()
        if len(row_txt) < 220 and any(bad in row_txt for bad in BAD_ROW_WORDS):
            tr.decompose()
            continue
        links = tr.find_all("a", href=True)
        if links and len(row_txt) < 180 and all(any(d in a["href"].lower() for d in SKIP_DOMAINS) for a in links):
            if "official" not in row_txt and "www.sarkariresult.com" not in row_txt:
                tr.decompose()

    for a in table.find_all("a", href=True):
        href = a["href"].strip()
        if any(d in href.lower() for d in SKIP_DOMAINS):
            a.unwrap()
        else:
            a["target"] = "_blank"
            a["rel"] = "noopener noreferrer"

    for tag in table.find_all(True):
        for attr in ("width", "height", "cellspacing", "cellpadding", "border"):
            tag.attrs.pop(attr, None)

    if len(clean(table.get_text(" ", strip=True))) < 150:
        return ""

    table["class"] = "sr-table sr-full-table"
    html_str = str(table)
    html_str = re.sub(r"WWW\.SARKARIRESULT\.COM", "WWW.RESULTSAAR.IN", html_str, flags=re.I)
    html_str = re.sub(r"Sarkari\s*Result®?\s*(Official)?", "ResultSaar.in", html_str, flags=re.I)
    html_str = re.sub(r"SarkariResult\.com", "ResultSaar.in", html_str, flags=re.I)
    return html_str

def extract_clean_fja_content(soup: BeautifulSoup) -> str:
    """Extract main content tables/lists from FreeJobAlert detail pages and rebrand cleanly."""
    body = soup.select_one("div.entry-content, div.post-content, article")
    if not body:
        return ""
    b_soup = BeautifulSoup(str(body), "html.parser")
    for tag in b_soup.find_all(["script", "style", "iframe", "ins", "noscript", "form", "img"]):
        tag.decompose()
    for a in b_soup.find_all("a", href=True):
        href = a["href"].strip()
        if any(d in href.lower() for d in SKIP_DOMAINS):
            a.unwrap()
        else:
            a["target"] = "_blank"
            a["rel"] = "noopener noreferrer"
    for tbl in b_soup.find_all("table"):
        tbl["class"] = "sr-table sr-full-table"
        for tag in tbl.find_all(True):
            for attr in ("width", "height", "cellspacing", "cellpadding", "border"):
                tag.attrs.pop(attr, None)
    html_str = str(b_soup)
    html_str = re.sub(r"freejobalert(\.com)?", "ResultSaar.in", html_str, flags=re.I)
    return html_str if len(clean(b_soup.get_text(" ", strip=True))) >= 150 else ""

def extract_detail_and_verify(title: str, cat: str, source_url: str, last_date: str, fallback_dt: datetime, source_name: str):
    html_text = fetch(source_url)
    if not html_text:
        return None

    pub_iso = fallback_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    disp_date = fallback_dt.strftime("%d %b %Y")
    short_info = f"Official update for {title}. Check Important Dates, Fee, Age Limit, Vacancy Details, and Verified Official Links below."
    dates, fees, ages, raw_links = [], [], [], []
    seen_urls = set()

    soup = BeautifulSoup(html_text, "html.parser")
    detail_html = (
        extract_clean_sr_table(soup)
        if source_name == "sarkariresult"
        else extract_clean_fja_content(soup)
    )

    for tr in soup.find_all("tr"):
        if tr.find("table"):
            continue
        tds = tr.find_all("td")
        if len(tds) < 2:
            continue
        k = clean(tds[0].get_text(" ", strip=True)).lower()
        v = clean(tds[1].get_text(" ", strip=True))
        if "post date" in k and v:
            pub_iso, disp_date = parse_post_date(v, fallback_dt)
        elif "short information" in k and len(v) > 25:
            short_info = re.sub(r"(sarkari\s*result|free\s*job\s*alert)(\.com)?", "ResultSaar.in", v, flags=re.I)

    for td in soup.find_all(["td", "div"]):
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
        if tr.find("table"):
            continue
        tds = tr.find_all("td")
        if len(tds) < 2:
            continue
        row_label = clean(tds[0].get_text(" ", strip=True))
        if any(bad in row_label.lower() for bad in BAD_ROW_WORDS):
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

    if not detail_html and not dates and not raw_links:
        return None

    verified_links, other_links = [], []
    is_official_verified = False
    for lk in raw_links:
        u = lk["url"]
        if any(h in u.lower() for h in OFFICIAL_HINTS) and verify_official_url(u):
            verified_links.append({"label": f"{lk['label']} (Official Verified)", "url": u})
            is_official_verified = True
        else:
            other_links.append(lk)

    final_links = verified_links + other_links or [{"label": "Official Notice / Details", "url": source_url}]

    return {
        "id": make_id(title),
        "title": title,
        "category": cat,
        "board": title.split()[0].upper() if title.split() else "GOVT",
        "year": fallback_dt.year,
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
        "detailHtml": detail_html,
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
        for idx, li in enumerate(soup.select("div#post ul li, ul li")):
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
            # Descending fallback timestamps preserve exact top-to-bottom release order if date is missing
            fallback_dt = now - timedelta(minutes=idx * 5)
            item = extract_detail_and_verify(title, cat, href, last_date, fallback_dt, "sarkariresult")
            if item:
                results.append(item)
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
        for idx, tr in enumerate(soup.select("table tr")):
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
            fallback_dt = now - timedelta(minutes=idx * 5)
            item = extract_detail_and_verify(title, cat, href, ld, fallback_dt, "freejobalert")
            if item:
                results.append(item)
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

    # Auto-clean any broken empty detailHtml entries from earlier runs
    wiped_broken = 0
    for p in posts:
        if isinstance(p, dict) and p.get("detailHtml"):
            visible_len = len(re.sub(r"<[^>]+>", "", str(p["detailHtml"])).strip())
            if visible_len < 150:
                p["detailHtml"] = ""
                wiped_broken += 1

    seen = {norm_key(str(p.get("title", ""))) for p in posts if isinstance(p, dict)}

    new_sr = pull_sarkariresult(seen, now)
    new_fja = pull_freejobalert(seen, now)
    new_posts = new_sr + new_fja

    # Upgrade up to 50 existing posts missing full detailHtml (also refreshes exact release time)
    upgraded = 0
    for p in posts:
        if upgraded >= 50:
            break
        if isinstance(p, dict) and not p.get("detailHtml"):
            src = p.get("_source_url", "")
            if "sarkariresult.com" in src.lower():
                html_text = fetch(src)
                if html_text:
                    soup = BeautifulSoup(html_text, "html.parser")
                    tbl_html = extract_clean_sr_table(soup)
                    if tbl_html:
                        p["detailHtml"] = tbl_html
                        upgraded += 1
                    for tr in soup.find_all("tr"):
                        if tr.find("table"):
                            continue
                        tds = tr.find_all("td")
                        if len(tds) >= 2 and "post date" in clean(tds[0].get_text(" ", strip=True)).lower():
                            pub_iso, disp_date = parse_post_date(tds[1].get_text(" ", strip=True), now)
                            p["publishedAt"] = pub_iso
                            p["updatedDate"] = disp_date
                            break
                time.sleep(0.15)
            elif "freejobalert.com" in src.lower():
                html_text = fetch(src)
                if html_text:
                    fja_html = extract_clean_fja_content(BeautifulSoup(html_text, "html.parser"))
                    if fja_html:
                        p["detailHtml"] = fja_html
                        upgraded += 1
                time.sleep(0.15)

    if new_posts or upgraded or wiped_broken:
        posts = new_posts + posts
        POSTS_FILE.write_text(json.dumps({"posts": posts}, indent=2, ensure_ascii=False), encoding="utf-8")

    verified_count = sum(1 for p in new_posts if p.get("officialVerified"))
    print(f"\n3-Source Update Complete: +{len(new_sr)} SarkariResult, +{len(new_fja)} FreeJobAlert ({verified_count} Official Verified), cleared {wiped_broken} broken tables, upgraded {upgraded} pages.")
    subprocess.run([sys.executable, "fix_and_build.py"], check=True)

if __name__ == "__main__":
    main()
