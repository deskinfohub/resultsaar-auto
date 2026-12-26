#!/usr/bin/env python3
"""
ResultSaar (resultsaar.in) — 24x7 Official & Direct-Link Updater v5.3
- Tracks 32 official portals + SarkariResult & FreeJobAlert discovery feeds every 20 minutes.
- Extracts real outbound deep links (.pdf, .gov.in, .nic.in, apply/registration/admit/result URLs)
  from aggregator detail pages whenever available, stripping competitor domains.
- Uses a board-specific section resolver as fallback so links are never all identical roots.
- Keeps all public-facing labels clean (zero AUTO badges).
"""

import hashlib
import json
import os
import re
from datetime import datetime, timezone, timedelta
from urllib.parse import urljoin, urlparse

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

BLOCKED_DOMAINS = (
    "sarkariresult.com", "freejobalert.com", "facebook.com", "twitter.com",
    "x.com", "telegram.me", "t.me", "whatsapp.com", "youtube.com", "instagram.com",
    "play.google.com", "linkedin.com"
)

OFFICIAL_TLDS = (".gov.in", ".nic.in", ".res.in", ".ac.in", ".org.in")
OFFICIAL_ALLOW_HOSTS = (
    "ibps.in", "ibpsreg.ibps.in", "sbi.co.in", "rbi.org.in",
    "rrcer.org", "rrc-wr.com", "rrbcdg.gov.in", "rrbapply.gov.in",
    "consortiumofnlus.ac.in", "agnipathvayu.cdac.in", "uiic.co.in"
)

BOARD_DEFAULTS = {
    "SSC": {
        "advt": "https://ssc.gov.in/portal/notices",
        "apply": "https://ssc.gov.in/login",
        "result": "https://ssc.gov.in/portal/results",
        "fee": ["General / OBC / EWS: Rs. 100/-", "SC / ST / PwBD / All Female / ESM: Rs. 0/-"],
        "age": ["Minimum Age: 18 Years | Maximum Age: 23–32 Years (Post-wise)", "Relaxation: SC/ST +5 Yrs, OBC +3 Yrs, PwBD +10 Yrs"],
        "elig": "10th / 12th / Graduation (Post-wise as per Official SSC Notification)"
    },
    "UPSC": {
        "advt": "https://upsc.gov.in/examinations/active-exams",
        "apply": "https://upsconline.nic.in/",
        "result": "https://www.upsc.gov.in/results/",
        "fee": ["General / OBC / EWS (Male): Rs. 100/- to Rs. 200/- (ORA: Rs. 25/-)", "SC / ST / PwBD / Female: Rs. 0/-"],
        "age": ["21–32 Years (CSE) | 16.5–19.5 (NDA) | 20–25 (CDS/CAPF) | 30–35 (EPFO)", "Relaxation as per UPSC Rules"],
        "elig": "10+2 (NDA) / Bachelor's Degree / Professional Degree (Post-wise)"
    },
    "Railway": {
        "advt": "https://www.rrbcdg.gov.in/",
        "apply": "https://www.rrbapply.gov.in/",
        "result": "https://www.rrbcdg.gov.in/results.php",
        "fee": ["General / OBC / EWS: Rs. 500/- (Apprentice: Rs. 100/-)", "SC / ST / PwBD / Female / EBC: Rs. 250/- (Apprentice: Rs. 0/-)"],
        "age": ["18–33/36 Years (CEN Posts) | 15–24 Years (Act Apprentice)", "Relaxation: SC/ST +5 Yrs, OBC +3 Yrs, PwBD +10 Yrs"],
        "elig": "10th + ITI / 10+2 / Diploma / Graduation (Post-wise)"
    },
    "Banking": {
        "advt": "https://www.ibps.in/current-recruitment/",
        "apply": "https://ibpsreg.ibps.in/",
        "result": "https://www.ibps.in/results/",
        "fee": ["General / OBC / EWS: Rs. 750/- to Rs. 850/-", "SC / ST / PwBD: Rs. 175/- (SBI: Rs. 0/-)"],
        "age": ["18–28 / 20–30 Years (Post-wise)", "Relaxation: SC/ST +5 Yrs, OBC +3 Yrs, PwBD +10 Yrs"],
        "elig": "Bachelor's Degree in any discipline + Computer/Local Language Proficiency"
    },
    "Bihar": {
        "advt": "https://www.bpsc.bih.nic.in/",
        "apply": "https://onlinebpsc.bihar.gov.in/",
        "result": "https://bssc.bihar.gov.in/",
        "fee": ["General / BC / EBC / Other State: Rs. 540/- to Rs. 675/-", "SC / ST / Bihar Domicile Female / PwBD: Rs. 135/- to Rs. 180/-"],
        "age": ["18 / 20 / 21 Years Min | 37 (UR Male), 40 (Female/BC/EBC), 42 (SC/ST)", "Relaxation as per Bihar Govt Rules"],
        "elig": "10+2 / Graduation / B.Ed-TET (Post-wise as per Official Advt)"
    },
    "UP": {
        "advt": "https://uppsc.up.nic.in/Candidate/Notifications.aspx",
        "apply": "https://upsssc.gov.in/",
        "result": "https://uppsc.up.nic.in/Candidate/Results.aspx",
        "fee": ["General / OBC / EWS: Rs. 125/- (UPSSSC: Rs. 185/- | Police: Rs. 400/-)", "SC / ST: Rs. 65/- to Rs. 95/- | PwBD: Rs. 25/-"],
        "age": ["18 / 21 to 40 Years (Police: 18–25/28 Yrs)", "UP Reserved Category Relaxation +5 Years"],
        "elig": "10th / 12th / Graduation (Post-wise as per Official UP Advt)"
    },
    "Defence": {
        "advt": "https://rect.crpf.gov.in/",
        "apply": "https://joinindianarmy.nic.in/",
        "result": "https://www.joinindiannavy.gov.in/",
        "fee": ["General / OBC / EWS: Rs. 100/- to Rs. 550/- (Post-wise)", "SC / ST / Female / ESM: Exempted on most CAPF posts"],
        "age": ["17.5–21 Years (Agniveer) | 18–30 Years (CAPF/Defence Civilian)"],
        "elig": "10th / 12th / Diploma / Graduation + Physical & Medical Standards"
    },
    "Admission": {
        "advt": "https://exams.nta.ac.in/",
        "apply": "https://ctet.nic.in/",
        "result": "https://consortiumofnlus.ac.in/",
        "fee": ["Check Official NTA / Institute Information Bulletin for Category Fee"],
        "age": ["No Upper Age Limit (NEET Min 17 Yrs)"],
        "elig": "10+2 / Graduation / PG (Course-wise as per Official Bulletin)"
    }
}

SOURCES = [
    # 32 Official Portals
    {"board": "SSC", "url": "https://ssc.gov.in/", "advt": "https://ssc.gov.in/portal/notices", "apply": "https://ssc.gov.in/login", "result": "https://ssc.gov.in/portal/results", "keywords": ["notice", "result", "admit", "answer", "exam", "recruitment", "cgl", "chsl", "mts", "gd", "cpo", "steno", "je"]},
    {"board": "UPSC", "url": "https://upsc.gov.in/whats-new", "advt": "https://upsc.gov.in/examinations/active-exams", "apply": "https://upsconline.nic.in/", "result": "https://www.upsc.gov.in/results/", "keywords": ["result", "exam", "admit", "recruitment", "answer", "nda", "cds", "epfo", "civil", "capf", "ies", "ese"]},
    {"board": "Railway", "url": "https://www.rrbcdg.gov.in/", "advt": "https://www.rrbcdg.gov.in/", "apply": "https://www.rrbapply.gov.in/", "result": "https://www.rrbcdg.gov.in/results.php", "keywords": ["cen", "ntpc", "je", "alp", "technician", "result", "admit", "answer", "city", "cbt", "rpf", "group"]},
    {"board": "Railway", "url": "https://rrcer.org/", "advt": "https://rrcer.org/", "apply": "https://www.rrbapply.gov.in/", "result": "https://rrcer.org/", "keywords": ["apprentice", "notice", "merit", "result", "recruitment"]},
    {"board": "Railway", "url": "https://www.rrc-wr.com/", "advt": "https://www.rrc-wr.com/", "apply": "https://www.rrbapply.gov.in/", "result": "https://www.rrc-wr.com/", "keywords": ["apprentice", "notice", "merit", "result", "recruitment"]},
    {"board": "Banking", "url": "https://www.ibps.in/", "advt": "https://www.ibps.in/current-recruitment/", "apply": "https://ibpsreg.ibps.in/", "result": "https://www.ibps.in/results/", "keywords": ["crp", "clerk", "po", "rrb", "result", "score", "call letter", "admit", "mains", "prelims"]},
    {"board": "Banking", "url": "https://sbi.co.in/web/careers", "advt": "https://sbi.co.in/web/careers", "apply": "https://sbi.co.in/web/careers", "result": "https://sbi.co.in/web/careers", "keywords": ["recruitment", "result", "admit", "clerk", "probationary", "specialist", "apprentice"]},
    {"board": "Banking", "url": "https://opportunities.rbi.org.in/", "advt": "https://opportunities.rbi.org.in/", "apply": "https://opportunities.rbi.org.in/", "result": "https://opportunities.rbi.org.in/", "keywords": ["grade", "assistant", "result", "recruitment", "call letter"]},
    {"board": "Banking", "url": "https://uiic.co.in/", "advt": "https://uiic.co.in/", "apply": "https://uiic.co.in/", "result": "https://uiic.co.in/", "keywords": ["recruitment", "assistant", "ao", "result", "admit"]},
    {"board": "Bihar", "url": "https://www.bpsc.bih.nic.in/", "advt": "https://www.bpsc.bih.nic.in/", "apply": "https://onlinebpsc.bihar.gov.in/", "result": "https://www.bpsc.bih.nic.in/", "keywords": ["important notice", "result", "admit", "answer", "advt", "recruitment", "cce", "tre", "aedo"]},
    {"board": "Bihar", "url": "https://bssc.bihar.gov.in/", "advt": "https://bssc.bihar.gov.in/", "apply": "https://onlinebpsc.bihar.gov.in/", "result": "https://bssc.bihar.gov.in/", "keywords": ["notice", "advt", "result", "admit", "inter", "cgl", "recruitment"]},
    {"board": "Bihar", "url": "https://csbc.bihar.gov.in/", "advt": "https://csbc.bihar.gov.in/", "apply": "https://csbc.bihar.gov.in/", "result": "https://csbc.bihar.gov.in/", "keywords": ["notice", "advt", "result", "admit", "constable", "recruitment"]},
    {"board": "Bihar", "url": "https://bpssc.bihar.gov.in/", "advt": "https://bpssc.bihar.gov.in/", "apply": "https://bpssc.bihar.gov.in/", "result": "https://bpssc.bihar.gov.in/", "keywords": ["notice", "advt", "result", "admit", "sub-inspector", "recruitment"]},
    {"board": "UP", "url": "https://uppsc.up.nic.in/", "advt": "https://uppsc.up.nic.in/Candidate/Notifications.aspx", "apply": "https://uppsc.up.nic.in/", "result": "https://uppsc.up.nic.in/Candidate/Results.aspx", "keywords": ["notice", "result", "admit", "answer", "key", "pcs", "ro", "aro", "recruitment"]},
    {"board": "UP", "url": "https://upsssc.gov.in/", "advt": "https://upsssc.gov.in/", "apply": "https://upsssc.gov.in/", "result": "https://upsssc.gov.in/", "keywords": ["notice", "result", "admit", "answer", "pet", "mains", "recruitment"]},
    {"board": "UP", "url": "https://uppbpb.gov.in/", "advt": "https://uppbpb.gov.in/", "apply": "https://uppbpb.gov.in/", "result": "https://uppbpb.gov.in/", "keywords": ["constable", "sub inspector", "result", "admit", "notice", "recruitment"]},
    {"board": "SSC", "url": "https://jssc.nic.in/", "advt": "https://jssc.nic.in/", "apply": "https://jssc.nic.in/", "result": "https://jssc.nic.in/", "keywords": ["notice", "result", "admit", "advt", "cgl", "recruitment"]},
    {"board": "UP", "url": "https://rpsc.rajasthan.gov.in/", "advt": "https://rpsc.rajasthan.gov.in/", "apply": "https://rpsc.rajasthan.gov.in/", "result": "https://rpsc.rajasthan.gov.in/", "keywords": ["ras", "result", "admit", "answer key", "recruitment", "advt"]},
    {"board": "UP", "url": "https://rssb.rajasthan.gov.in/", "advt": "https://rssb.rajasthan.gov.in/", "apply": "https://rssb.rajasthan.gov.in/", "result": "https://rssb.rajasthan.gov.in/", "keywords": ["result", "admit", "recruitment", "cet", "patwari", "ldc"]},
    {"board": "UP", "url": "https://mppsc.mp.gov.in/", "advt": "https://mppsc.mp.gov.in/", "apply": "https://mppsc.mp.gov.in/", "result": "https://mppsc.mp.gov.in/", "keywords": ["state service", "result", "admit", "answer key", "advt"]},
    {"board": "UP", "url": "https://esb.mp.gov.in/", "advt": "https://esb.mp.gov.in/", "apply": "https://esb.mp.gov.in/", "result": "https://esb.mp.gov.in/", "keywords": ["result", "admit", "test", "recruitment", "rulebook"]},
    {"board": "UP", "url": "https://hssc.gov.in/", "advt": "https://hssc.gov.in/", "apply": "https://hssc.gov.in/", "result": "https://hssc.gov.in/", "keywords": ["cet", "result", "admit", "advt", "notice", "recruitment"]},
    {"board": "Defence", "url": "https://rect.crpf.gov.in/", "advt": "https://rect.crpf.gov.in/", "apply": "https://rect.crpf.gov.in/", "result": "https://rect.crpf.gov.in/", "keywords": ["recruitment", "result", "admit", "paramedical", "constable", "si", "hc"]},
    {"board": "Defence", "url": "https://agnipathvayu.cdac.in/", "advt": "https://agnipathvayu.cdac.in/", "apply": "https://agnipathvayu.cdac.in/", "result": "https://agnipathvayu.cdac.in/", "keywords": ["agniveer", "intake", "admit", "result", "notification"]},
    {"board": "Defence", "url": "https://joinindianarmy.nic.in/", "advt": "https://joinindianarmy.nic.in/", "apply": "https://joinindianarmy.nic.in/", "result": "https://joinindianarmy.nic.in/", "keywords": ["agniveer", "rally", "cee", "result", "admit", "notification"]},
    {"board": "Defence", "url": "https://www.joinindiannavy.gov.in/", "advt": "https://www.joinindiannavy.gov.in/", "apply": "https://www.joinindiannavy.gov.in/", "result": "https://www.joinindiannavy.gov.in/", "keywords": ["agniveer", "ssr", "mr", "result", "admit", "notification"]},
    {"board": "Admission", "url": "https://exams.nta.ac.in/", "advt": "https://exams.nta.ac.in/", "apply": "https://exams.nta.ac.in/", "result": "https://exams.nta.ac.in/", "keywords": ["neet", "jee", "cuet", "ugc net", "csir", "admit", "result", "answer key", "public notice"]},
    {"board": "Admission", "url": "https://ctet.nic.in/", "advt": "https://ctet.nic.in/", "apply": "https://ctet.nic.in/", "result": "https://ctet.nic.in/", "keywords": ["ctet", "admit", "result", "answer key", "public notice", "apply"]},
    {"board": "Admission", "url": "https://consortiumofnlus.ac.in/", "advt": "https://consortiumofnlus.ac.in/", "apply": "https://consortiumofnlus.ac.in/", "result": "https://consortiumofnlus.ac.in/", "keywords": ["clat", "admit", "result", "counselling", "notification"]},
    {"board": "SSC", "url": "https://www.sci.gov.in/recruitments/", "advt": "https://www.sci.gov.in/recruitments/", "apply": "https://www.sci.gov.in/recruitments/", "result": "https://www.sci.gov.in/recruitments/", "keywords": ["recruitment", "result", "admit", "assistant", "court"]},
    {"board": "Defence", "url": "https://www.isro.gov.in/Careers.html", "advt": "https://www.isro.gov.in/Careers.html", "apply": "https://www.isro.gov.in/Careers.html", "result": "https://www.isro.gov.in/Careers.html", "keywords": ["scientist", "engineer", "technical", "assistant", "result", "recruitment"]},
    {"board": "Defence", "url": "https://www.drdo.gov.in/drdo/ceptam-notice-board", "advt": "https://www.drdo.gov.in/drdo/ceptam-notice-board", "apply": "https://www.drdo.gov.in/drdo/ceptam-notice-board", "result": "https://www.drdo.gov.in/drdo/ceptam-notice-board", "keywords": ["ceptam", "sta", "technician", "result", "admit", "advt"]},

    # Aggregator Discovery Feeds (2)
    {"board": "DISCOVER", "url": "https://www.sarkariresult.com/", "keywords": ["online form", "admit card", "result", "answer key", "2026", "2027", "recruitment", "vacancy"]},
    {"board": "DISCOVER", "url": "https://www.freejobalert.com/", "keywords": ["online form", "admit card", "result", "answer key", "2026", "2027", "recruitment", "vacancy"]},
]


def detect_board(text: str) -> str:
    t = text.lower()
    if any(k in t for k in ["bpsc", "bssc", "csbc", "bpssc", "bihar", "patna"]):
        return "Bihar"
    if any(k in t for k in ["uppsc", "upsssc", "up police", "uppbpb", "allahabad", "uttar pradesh", "rpsc", "mppsc", "hssc"]):
        return "UP"
    if any(k in t for k in ["rrb", "rrc", "railway", "ntpc", "alp", "rpf", "group d"]):
        return "Railway"
    if any(k in t for k in ["upsc", "ias", "ips", "nda", "cds", "capf", "epfo", "ies"]):
        return "UPSC"
    if any(k in t for k in ["ibps", "sbi", "rbi", "bank", "lic", "niacl", "uiic", "nabard"]):
        return "Banking"
    if any(k in t for k in ["crpf", "cisf", "bsf", "itbp", "army", "navy", "airforce", "agniveer", "drdo", "isro", "coast guard"]):
        return "Defence"
    if any(k in t for k in ["nta", "neet", "jee", "cuet", "ctet", "clat", "gate", "ugc net", "admission"]):
        return "Admission"
    return "SSC"


def is_official_url(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    if not host or any(host == b or host.endswith("." + b) for b in BLOCKED_DOMAINS):
        return False
    return host.endswith(OFFICIAL_TLDS) or any(host == h or host.endswith("." + h) for h in OFFICIAL_ALLOW_HOSTS)


def extract_direct_links_from_detail(detail_url: str, fallback: dict) -> dict:
    """Follows a discovered detail page (capped to a few per run) to harvest real official links."""
    out = {"advt": fallback["advt"], "apply": fallback["apply"], "result": fallback["result"], "extra": []}
    try:
        resp = requests.get(detail_url, headers=HEADERS, timeout=10, verify=True)
        if resp.status_code != 200:
            return out
        soup = BeautifulSoup(resp.text, "html.parser")
        seen = set()
        for a in soup.find_all("a", href=True):
            href = urljoin(detail_url, a["href"].strip())
            if not href.startswith("http") or not is_official_url(href) or href in seen:
                continue
            seen.add(href)
            label_txt = re.sub(r"\s+", " ", a.get_text(" ", strip=True)).strip()
            low = (href + " " + label_txt).lower()
            if href.lower().endswith(".pdf") or any(k in low for k in ["notification", "advertisement", "advt", "notice", "brochure", "prospectus"]):
                if out["advt"] == fallback["advt"]:
                    out["advt"] = href
            elif any(k in low for k in ["apply", "registration", "login", "ora", "form"]):
                if out["apply"] == fallback["apply"]:
                    out["apply"] = href
            elif any(k in low for k in ["result", "admit", "call letter", "score", "answer key", "merit"]):
                if out["result"] == fallback["result"]:
                    out["result"] = href
            else:
                if len(out["extra"]) < 2:
                    out["extra"].append({"label": f"Official Link ({label_txt[:36] or 'Direct'})", "url": href})
    except Exception:
        pass
    return out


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
    if any(k in t for k in ["admission", "counselling", "gate", "clat", "cuet", "neet", "jee", "ctet"]):
        return "admission"
    return "latest_jobs"


def extract_date_hint(text: str) -> str:
    m = re.search(r"(\d{1,2}[-/.]\d{1,2}[-/.]20\d{2}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+20\d{2})", text, re.I)
    return m.group(1) if m else ""


def clean_title(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()[:180]


def make_id(board: str, title: str, url: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:42]
    short_hash = hashlib.md5((title.lower() + "|" + url).encode("utf-8")).hexdigest()[:6]
    return f"{board.lower()}-{slug}-{short_hash}"


def fetch_source(src: dict) -> list:
    found = []
    detail_budget = 6
    try:
        resp = requests.get(src["url"], headers=HEADERS, timeout=16, verify=True)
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

            if src["board"] == "DISCOVER":
                board = detect_board(txt)
                defs = BOARD_DEFAULTS[board]
                resolved = {"advt": defs["advt"], "apply": defs["apply"], "result": defs["result"], "extra": []}
                if detail_budget > 0 and not any(b in href.lower() for b in BLOCKED_DOMAINS):
                    detail_budget -= 1
                    resolved = extract_direct_links_from_detail(href, defs)
                elif detail_budget > 0 and href.lower().endswith((".html", ".htm", ".php", "/")):
                    detail_budget -= 1
                    resolved = extract_direct_links_from_detail(href, defs)
            else:
                board = src["board"]
                defs = BOARD_DEFAULTS.get(board, BOARD_DEFAULTS["SSC"])
                advt_u = href if (href.lower().endswith(".pdf") or is_official_url(href)) else src["advt"]
                resolved = {"advt": advt_u, "apply": src["apply"], "result": src["result"], "extra": []}

            found.append({
                "board": board,
                "title": txt,
                "resolved": resolved,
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
    lines = [f"<b>ResultSaar Alert ({len(new_items)} New)</b>"]
    for item in new_items[:8]:
        lines.append(f"• [{item['board']}] {item['title']}\n  Official: {item['links'][0]['url']}")
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": "\n".join(lines), "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=10,
        )
    except Exception as exc:
        print(f"[WARN] Telegram alert failed: {exc}")


def main():
    with open(POSTS_PATH, "r", encoding="utf-8-sig") as f:
        posts = json.load(f)

    cleaned = False
    for p in posts:
        if p.get("badge") == "AUTO":
            p["badge"] = "NEW"
            cleaned = True
        if "Auto-detected official update from" in p.get("shortInfo", ""):
            p["shortInfo"] = p["shortInfo"].replace("Auto-detected official update from", "Official recruitment update from")
            cleaned = True

    existing_keys = {p.get("title", "").strip().lower() for p in posts}

    new_entries = []
    for src in SOURCES:
        for item in fetch_source(src):
            t_key = item["title"].strip().lower()
            if t_key in existing_keys:
                continue
            existing_keys.add(t_key)

            cat = classify_category(item["title"])
            date_hint = extract_date_hint(item["title"])
            defs = BOARD_DEFAULTS.get(item["board"], BOARD_DEFAULTS["SSC"])
            res = item["resolved"]

            links = [
                {"label": "Download Official Advertisement / Notice", "url": res["advt"]},
                {"label": "Apply Online / Candidate Login", "url": res["apply"]},
                {"label": "Check Result / Admit Card / Answer Key", "url": res["result"]},
            ]
            # Include any extra direct official links discovered on the notice/detail page
            seen_urls = {x["url"] for x in links}
            for ex in res.get("extra", []):
                if ex["url"] not in seen_urls:
                    links.append(ex)
                    seen_urls.add(ex["url"])

            entry = {
                "id": make_id(item["board"], item["title"], res["advt"]),
                "title": item["title"],
                "shortTitle": item["title"][:34],
                "category": cat,
                "board": item["board"],
                "year": CURRENT_YEAR,
                "badge": "NEW",
                "isTicker": True,
                "isHighlight": False,
                "highlightColor": "#0F2B46",
                "updatedDate": TODAY_STR,
                "notificationDate": date_hint or TODAY_STR,
                "lastDate": "",
                "shortInfo": f"Official recruitment / examination update for {item['board']}. Review the Fee, Age Limit, Eligibility, and direct official links below.",
                "importantDates": [
                    f"Updated on ResultSaar: {NOW_IST.strftime('%d %b %Y, %I:%M %p IST')}",
                    "Verify exact schedule on the linked official portal or PDF"
                ],
                "applicationFee": defs["fee"],
                "ageLimit": defs["age"],
                "vacancies": [{"post": item["title"], "total": "Check Official Advt", "eligibility": defs["elig"]}],
                "links": links
            }
            new_entries.append(entry)

    if new_entries or cleaned:
        posts = new_entries + posts
        posts = posts[:1500]
        with open(POSTS_PATH, "w", encoding="utf-8") as f:
            json.dump(posts, f, indent=2, ensure_ascii=False)
        if new_entries:
            send_telegram(new_entries)

    meta = {
        "lastSyncIST": NOW_IST.strftime("%d %b %Y, %I:%M %p IST"),
        "mode": "Live Official Updates • Direct Links",
        "sourcesTracked": len(SOURCES),
        "newPostsLastRun": len(new_entries),
        "totalPosts": len(posts)
    }
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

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

    print(f"[DONE] Updated at {meta['lastSyncIST']} | Sources: {len(SOURCES)} | New: {len(new_entries)} | Total: {len(posts)}")


if __name__ == "__main__":
    main()
