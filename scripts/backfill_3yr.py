#!/usr/bin/env python3
"""
ResultSaar (resultsaar.in) — 3-Year Archive Backfill Script (2024–2026/27)
Run this once on your laptop to pull the last 3 years of listings from SarkariResult's
6 category archive pages, map them to official .gov.in/.nic.in portals, attach
Fee/Age/Qualification defaults, deduplicate, and merge into site/posts.json.
"""

import hashlib
import json
import os
import re
from datetime import datetime, timezone, timedelta

import requests
from bs4 import BeautifulSoup

IST = timezone(timedelta(hours=5, minutes=30))
NOW_IST = datetime.now(IST)
TODAY_STR = NOW_IST.strftime("%d %b %Y")

POSTS_PATH = os.path.join("site", "posts.json")
META_PATH = os.path.join("site", "sync_meta.json")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "en-IN,en;q=0.9",
}

TARGET_YEARS = {2024, 2025, 2026, 2027}

SECTIONS = [
    ("latest_jobs", "https://www.sarkariresult.com/latestjob/"),
    ("results", "https://www.sarkariresult.com/result/"),
    ("admit_card", "https://www.sarkariresult.com/admitcard/"),
    ("answer_key", "https://www.sarkariresult.com/answerkey/"),
    ("admission", "https://www.sarkariresult.com/admission/"),
    ("syllabus", "https://www.sarkariresult.com/syllabus/"),
]

BOARD_DEFAULTS = {
    "SSC": {
        "apply": "https://ssc.gov.in/login",
        "result": "https://ssc.gov.in/portal/results",
        "fee": ["General / OBC / EWS: Rs. 100/-", "SC / ST / PwBD / All Female / ESM: Rs. 0/-"],
        "age": ["Minimum Age: 18 Years | Maximum Age: 23–32 Years (Post-wise)", "Relaxation: SC/ST +5 Yrs, OBC +3 Yrs, PwBD +10 Yrs"],
        "elig": "10th / 12th / Graduation (Post-wise as per Official Notification)"
    },
    "UPSC": {
        "apply": "https://upsconline.nic.in/",
        "result": "https://www.upsc.gov.in/results/",
        "fee": ["General / OBC / EWS (Male): Rs. 100/- to Rs. 200/- (ORA: Rs. 25/-)", "SC / ST / PwBD / Female: Rs. 0/-"],
        "age": ["21–32 Years (CSE) | 16.5–19.5 (NDA) | 20–25 (CDS/CAPF) | 30–35 (EPFO)", "Relaxation as per UPSC Rules"],
        "elig": "10+2 (NDA) / Bachelor's Degree / Professional Degree (Post-wise)"
    },
    "Railway": {
        "apply": "https://www.rrbapply.gov.in/",
        "result": "https://www.rrbcdg.gov.in/",
        "fee": ["General / OBC / EWS: Rs. 500/- (Apprentice: Rs. 100/-)", "SC / ST / PwBD / Female / EBC: Rs. 250/- (Apprentice: Rs. 0/-)"],
        "age": ["18–33/36 Years (CEN Posts) | 15–24 Years (Act Apprentice)", "Relaxation: SC/ST +5 Yrs, OBC +3 Yrs, PwBD +10 Yrs"],
        "elig": "10th + ITI / 10+2 / Diploma / Graduation (Post-wise)"
    },
    "Banking": {
        "apply": "https://www.ibps.in/",
        "result": "https://www.ibps.in/",
        "fee": ["General / OBC / EWS: Rs. 750/- to Rs. 850/-", "SC / ST / PwBD: Rs. 175/- (SBI: Rs. 0/-)"],
        "age": ["18–28 / 20–30 Years (Post-wise)", "Relaxation: SC/ST +5 Yrs, OBC +3 Yrs, PwBD +10 Yrs"],
        "elig": "Bachelor's Degree in any discipline + Computer/Local Language Proficiency"
    },
    "Bihar": {
        "apply": "https://onlinebpsc.bihar.gov.in/",
        "result": "https://www.bpsc.bih.nic.in/",
        "fee": ["General / BC / EBC / Other State: Rs. 540/- to Rs. 675/-", "SC / ST / Bihar Domicile Female / PwBD: Rs. 135/- to Rs. 180/-"],
        "age": ["18 / 20 / 21 Years Min | 37 (UR Male), 40 (Female/BC/EBC), 42 (SC/ST)", "Relaxation as per Bihar Govt Rules"],
        "elig": "10+2 / Graduation / B.Ed-TET (Post-wise as per Official Advt)"
    },
    "UP": {
        "apply": "https://uppsc.up.nic.in/",
        "result": "https://uppsc.up.nic.in/",
        "fee": ["General / OBC / EWS: Rs. 125/- (UPSSSC: Rs. 185/- | Police: Rs. 400/-)", "SC / ST: Rs. 65/- to Rs. 95/- | PwBD: Rs. 25/-"],
        "age": ["18 / 21 to 40 Years (Police: 18–25/28 Yrs)", "UP Reserved Category Relaxation +5 Years"],
        "elig": "10th / 12th / Graduation (Post-wise as per Official UP Advt)"
    },
    "Defence": {
        "apply": "https://rect.crpf.gov.in/",
        "result": "https://rect.crpf.gov.in/",
        "fee": ["General / OBC / EWS: Rs. 100/- to Rs. 550/- (Post-wise)", "SC / ST / Female / ESM: Exempted on most CAPF posts"],
        "age": ["17.5–21 Years (Agniveer) | 18–30 Years (CAPF/Defence Civilian)"],
        "elig": "10th / 12th / Diploma / Graduation + Physical & Medical Standards"
    },
    "Admission": {
        "apply": "https://exams.nta.ac.in/",
        "result": "https://exams.nta.ac.in/",
        "fee": ["Check Official NTA / Institute Information Bulletin for Category Fee"],
        "age": ["No Upper Age Limit (NEET Min 17 Yrs)"],
        "elig": "10+2 / Graduation / PG (Course-wise as per Official Bulletin)"
    }
}


def detect_board(text: str) -> str:
    t = text.lower()
    if any(k in t for k in ["bpsc", "bssc", "csbc", "bpssc", "bihar", "patna"]):
        return "Bihar"
    if any(k in t for k in ["uppsc", "upsssc", "up police", "uppbpb", "allahabad", "uttar pradesh", "rpsc", "mppsc", "hssc", "uksssc", "rssb"]):
        return "UP"
    if any(k in t for k in ["rrb", "rrc", "railway", "ntpc", "alp", "rpf", "group d"]):
        return "Railway"
    if any(k in t for k in ["upsc", "ias", "ips", "nda", "cds", "capf", "epfo", "ies"]):
        return "UPSC"
    if any(k in t for k in ["ibps", "sbi", "rbi", "bank", "lic", "niacl", "uiic", "nabard", "sidbi", "oicl"]):
        return "Banking"
    if any(k in t for k in ["crpf", "cisf", "bsf", "itbp", "army", "navy", "airforce", "agniveer", "drdo", "isro", "afcat"]):
        return "Defence"
    if any(k in t for k in ["nta", "neet", "jee", "cuet", "ctet", "clat", "gate", "ugc net", "admission", "htet", "uptet"]):
        return "Admission"
    return "SSC"


def extract_year(text: str, href: str) -> int:
    years = re.findall(r"(202[3-7])", text + " " + href)
    if years:
        return max(int(y) for y in years)
    return 0


def extract_last_date(text: str) -> str:
    m = re.search(r"Last\s*Date\s*[:\-]?\s*([0-9]{1,2}[/-][0-9]{1,2}[/-]20[0-9]{2})", text, re.I)
    return m.group(1) if m else ""


def clean_title(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()[:180]


def make_id(board: str, title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
    short_hash = hashlib.md5(title.lower().encode("utf-8")).hexdigest()[:6]
    return f"{board.lower()}-{slug}-{short_hash}"


def main():
    if not os.path.exists(POSTS_PATH):
        print(f"[ERROR] {POSTS_PATH} not found. Run this script from inside your ResultSaar folder.")
        return

    with open(POSTS_PATH, "r", encoding="utf-8") as f:
        posts = json.load(f)

    existing_titles = {p.get("title", "").strip().lower() for p in posts}
    added = []

    for cat, url in SECTIONS:
        print(f"[FETCH] {cat} -> {url}")
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            if resp.status_code != 200:
                print(f"  [WARN] HTTP {resp.status_code} on {url}")
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            sec_count = 0
            for a in soup.find_all("a", href=True):
                raw_txt = clean_title(a.get_text(" ", strip=True))
                href = a["href"].strip()
                if len(raw_txt) < 18 or len(raw_txt) > 175:
                    continue
                if any(skip in raw_txt.lower() for skip in ["sarkari result", "privacy policy", "contact us", "disclaimer", "home", "android app", "telegram", "whatsapp"]):
                    continue

                yr = extract_year(raw_txt, href)
                if yr not in TARGET_YEARS:
                    continue

                title_clean = re.sub(r"\s*\|\s*Last\s*Date.*", "", raw_txt, flags=re.I).strip()
                t_key = title_clean.lower()
                if t_key in existing_titles:
                    continue
                existing_titles.add(t_key)

                board = detect_board(title_clean)
                defs = BOARD_DEFAULTS[board]
                last_dt = extract_last_date(raw_txt)

                entry = {
                    "id": make_id(board, title_clean),
                    "title": title_clean,
                    "shortTitle": title_clean[:34],
                    "category": cat,
                    "board": board,
                    "year": 2026 if yr == 2027 else yr,
                    "badge": "NEW" if yr >= 2026 else str(yr),
                    "isTicker": False,
                    "isHighlight": False,
                    "highlightColor": "#0F2B46",
                    "updatedDate": TODAY_STR if yr >= 2026 else f"Archive {yr}",
                    "notificationDate": f"{yr} Cycle",
                    "lastDate": last_dt,
                    "shortInfo": f"Official {board} recruitment / examination update for {yr}. Check Fee, Age Limit, Eligibility, and direct official links below.",
                    "importantDates": [
                        f"Exam / Recruitment Year: {yr}",
                        f"Last Date: {last_dt}" if last_dt else "Verify exact schedule on the official portal linked below"
                    ],
                    "applicationFee": defs["fee"],
                    "ageLimit": defs["age"],
                    "vacancies": [{"post": title_clean, "total": "Check Official Advt", "eligibility": defs["elig"]}],
                    "links": [
                        {"label": "Download Official Advertisement / Notice", "url": defs["apply"]},
                        {"label": "Apply Online / Candidate Login", "url": defs["apply"]},
                        {"label": "Check Result / Admit Card / Answer Key", "url": defs["result"]}
                    ]
                }
                added.append(entry)
                sec_count += 1
                if sec_count >= 180:
                    break
            print(f"  [OK] Added {sec_count} records from {cat}")
        except Exception as exc:
            print(f"  [SKIP] {url}: {exc}")

    if added:
        # Keep your detailed curated posts at the top, append 3-year backfill cleanly
        posts = posts + added
        posts = posts[:1500]
        with open(POSTS_PATH, "w", encoding="utf-8") as f:
            json.dump(posts, f, indent=2, ensure_ascii=False)

        if os.path.exists(META_PATH):
            with open(META_PATH, "r", encoding="utf-8") as f:
                meta = json.load(f)
            meta["lastSyncIST"] = NOW_IST.strftime("%d %b %Y, %I:%M %p IST")
            meta["totalPosts"] = len(posts)
            with open(META_PATH, "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2, ensure_ascii=False)

    print(f"\n[DONE] Added {len(added)} new 3-year records | Total in site/posts.json: {len(posts)}")


if __name__ == "__main__":
    main()
