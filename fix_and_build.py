import html
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

DOMAIN = "https://resultsaar.in"
MERITSURE_URL = "https://meritsure.resultsaar.in"
SITE_DIR = Path("site")
POSTS_FILE = SITE_DIR / "posts.json"
OUT_POSTS_DIR = SITE_DIR / "p"
INITIAL_PER_BOX = 25
MAX_PER_BOX = 100
NEW_HOURS = 72
MAX_NEW_PER_BOX = 5
LAST_DATE_WARN_DAYS = 5
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
IST = timezone(timedelta(hours=5, minutes=30))

TILE_COLORS = [
    "#868a08", "#0404b4", "#fb5e03", "#8c0101",
    "#fb0303", "#0b610b", "#ff00bf", "#0080ff"
]

JUNK_EXACT = {
    "home", "latest jobs", "admit card", "result", "results", "answer key",
    "syllabus", "admission", "contact us", "privacy policy", "disclaimer",
    "about us", "click here", "read more", "view more", "view all", "login",
    "register", "sarkari result", "freejobalert", "get details", "apply online"
}

MERITSURE_BANNER_HTML = f"""
    <section class="ms-hero">
      <div class="ms-hero-left">
        <div class="ms-pill"><span class="ms-dot"></span> FREE FOR ALL ASPIRANTS • MERITSURE.RESULTSAAR.IN</div>
        <h2>Don't Just Fill Forms — Crack the Exam on MeritSure</h2>
        <p>Attempt <strong>Real-Pattern Mock Tests</strong>, <strong>Solved PYQs</strong>, <strong>Bilingual Current Affairs</strong> &amp; <strong>Static GK</strong> for SSC, UPSC, Railway, Banking &amp; State Exams — 100% Free.</p>
        <div class="ms-tags">
          <span>✔ All-India Rank &amp; Analysis</span>
          <span>✔ Hindi + English</span>
          <span>✔ Zero Login Friction</span>
        </div>
      </div>
      <div class="ms-hero-right">
        <a class="ms-hero-btn" href="{MERITSURE_URL}" target="_blank" rel="noopener noreferrer">Check Your Rank Free →</a>
        <span class="ms-subnote">Takes 10 seconds • Works on Mobile &amp; PC</span>
      </div>
    </section>"""

HEADER_LOGO_CSS = """
    .hdr{background:#ab183d;color:#fff;text-align:center;padding:12px 10px}
    .hdr-logo-link{display:inline-flex;align-items:center;justify-content:center;background:transparent;padding:0;border-radius:0;text-decoration:none;box-shadow:none}
    .hdr-logo-img{height:54px;max-width:100%;width:auto;display:block;object-fit:contain}
    .hdr-sub{margin:5px 0 0;font-size:13px;font-weight:700;letter-spacing:1px;color:#fff}
    .sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
"""

MERITSURE_CSS = """
    nav a.ms-nav{background:#ea580c;color:#fff}
    nav a.ms-nav:hover{background:#c2410c}
    .ms-hero{display:flex;align-items:center;justify-content:space-between;gap:18px;background:linear-gradient(135deg,#0b1f3a 0%,#133663 65%,#1e3a5f 100%);color:#fff;padding:15px 20px;margin:12px 0;border:2px solid #ea580c;border-radius:6px;box-shadow:0 4px 14px rgba(11,31,58,.2)}
    .ms-hero-left{flex:1}
    .ms-pill{display:inline-flex;align-items:center;gap:6px;background:rgba(234,88,12,.18);border:1px solid #fb923c;color:#fed7aa;font-size:10.5px;font-weight:700;padding:3px 9px;border-radius:99px;letter-spacing:.4px;margin-bottom:6px}
    .ms-dot{width:7px;height:7px;border-radius:50%;background:#22c55e;box-shadow:0 0 0 3px rgba(34,197,94,.3);display:inline-block}
    .ms-hero h2{margin:0 0 5px;font-size:18px;color:#fff;line-height:1.3}
    .ms-hero p{margin:0 0 8px;font-size:12.5px;color:#e2e8f0;line-height:1.45}
    .ms-tags{display:flex;flex-wrap:wrap;gap:8px}
    .ms-tags span{background:rgba(255,255,255,.1);color:#fde68a;font-size:11px;font-weight:600;padding:3px 8px;border-radius:3px}
    .ms-hero-right{display:flex;flex-direction:column;align-items:center;gap:6px;min-width:210px}
    .ms-hero-btn{background:#ea580c;color:#fff !important;text-decoration:none !important;font-weight:700;font-size:13.5px;padding:11px 18px;border-radius:5px;white-space:nowrap;box-shadow:0 3px 10px rgba(234,88,12,.45)}
    .ms-hero-btn:hover{background:#c2410c}
    .ms-subnote{font-size:10.5px;color:#cbd5e1;text-align:center}
    .ld-badge{background:#b45309;color:#fff;font-size:10px;font-weight:700;padding:1px 5px;border-radius:2px;display:inline-block;margin-left:5px;text-decoration:none;vertical-align:middle}
    .disclaimer-box{margin-top:22px;border:2px solid #ab183d;background:#fff8f8;padding:14px 16px;font-size:13px;line-height:1.6;color:#222}
    .disclaimer-box h3{margin:0 0 6px;color:#ab183d;font-size:15px}
    .footer-links{display:flex;flex-wrap:wrap;justify-content:center;gap:14px;margin:10px 0 6px;font-weight:700}
    .footer-links a{color:#0000ee;text-decoration:none}
    @media(max-width:720px){.ms-hero{flex-direction:column;text-align:center;padding:12px 10px}.ms-tags{justify-content:center}.ms-hero h2{font-size:15px}.ms-hero-right{width:100%}.ms-hero-btn{width:100%;text-align:center}.hdr-logo-img{height:38px}}
"""

def clean_text(val) -> str:
    s = str(val or "")
    s = re.sub(r"\b(open_in_new|arrow_forward|launch|north_east)\b", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def strip_last_date_from_title(title: str) -> tuple[str, str]:
    m = re.search(
        r"\|\|?\s*Last\s*Date\s*:?\s*([0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{2,4}|[0-9]{1,2}\s+[A-Za-z]{3,9}\s+[0-9]{4})",
        title,
        flags=re.IGNORECASE,
    )
    extracted = ""
    if m:
        extracted = m.group(1).strip()
        title = title[:m.start()].strip(" |-")
    return title, extracted

def is_junk_title(title: str) -> bool:
    t = title.lower().strip()
    if len(t) < 10 or t in JUNK_EXACT:
        return True
    if t.startswith(("http://", "https://", "javascript:", "mailto:")):
        return True
    return False

def esc(val) -> str:
    return html.escape(clean_text(val))

def slugify(text: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9]+", "-", clean_text(text).lower()).strip("-")
    return text[:90] or "post"

def parse_date(val) -> datetime | None:
    if not val:
        return None
    s = clean_text(val)
    if not s or s.lower() in ("n/a", "na", "none", "district wise", "various", "date tba"):
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    m_time = re.search(r"(\d{1,2}:\d{2}\s*(?:AM|PM))", s, re.I)
    t_str = re.sub(r"\s+", " ", m_time.group(1).upper()) if m_time else ""
    for pat, fmts_t, fmts_d in (
        (r"(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})", ("%d %B %Y %I:%M %p", "%d %b %Y %I:%M %p"), ("%d %B %Y", "%d %b %Y")),
        (r"([A-Za-z]{3,9}\s+\d{1,2},\s*\d{4})", ("%B %d, %Y %I:%M %p", "%b %d, %Y %I:%M %p"), ("%B %d, %Y", "%b %d, %Y")),
    ):
        m = re.search(pat, s)
        if m:
            d_str = re.sub(r",\s*", ", ", m.group(1))
            if t_str:
                for fmt in fmts_t:
                    try:
                        return datetime.strptime(f"{d_str} {t_str}", fmt).replace(tzinfo=IST).astimezone(timezone.utc)
                    except ValueError:
                        pass
            for fmt in fmts_d:
                try:
                    return datetime.strptime(d_str, fmt).replace(tzinfo=IST).astimezone(timezone.utc)
                except ValueError:
                    pass
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%y"):
        try:
            return datetime.strptime(s[:20], fmt).replace(tzinfo=IST).astimezone(timezone.utc)
        except ValueError:
            pass
    return None

def classify(post: dict) -> str:
    raw = str(post.get("category") or post.get("section") or post.get("type") or "").lower()
    if "admit" in raw or "hall" in raw:
        return "admit_card"
    if "result" in raw or "merit" in raw or "score" in raw:
        return "result"
    if "answer" in raw:
        return "answer_key"
    if "syllabus" in raw:
        return "syllabus"
    if "admission" in raw:
        return "admission"
    return "latest_job"

def is_new_72h(dt: datetime | None, now: datetime) -> bool:
    if not dt:
        return False
    return 0 <= (now - dt).total_seconds() <= (NEW_HOURS * 3600)

def last_date_badge(last_dt: datetime | None, now: datetime) -> str:
    if not last_dt:
        return ""
    days_left = (last_dt.date() - now.date()).days
    if 0 <= days_left <= LAST_DATE_WARN_DAYS:
        label = "Today" if days_left == 0 else last_dt.strftime("%d %b")
        return f'<span class="ld-badge">Last Date: {label}</span>'
    return ""

def render_footer(year: int) -> str:
    return f"""
    <section class="disclaimer-box" id="disclaimer">
      <h3>Disclaimer – ResultSaar.in</h3>
      <p><strong>ResultSaar.in</strong> is an independent informational portal for government job notifications, admit cards, exam results, answer keys, syllabus, and admission updates. We are <strong>not affiliated with any Government Ministry, Department, Board, or Commission</strong> (such as UPSC, SSC, RRB, IBPS, or State PSCs).</p>
      <p>All details published on ResultSaar.in are compiled from official employment news, recruitment boards, and public notices for quick reference only. Candidates are strongly advised to verify all dates, eligibility criteria, fees, and links from the <strong>official website/notification PDF</strong> before applying.</p>
    </section>
    <footer>
      <div class="footer-links">
        <a href="/">Home</a>
        <a href="/#latest-jobs">Latest Jobs</a>
        <a href="/#results">Results</a>
        <a href="/#admit-card">Admit Card</a>
        <a href="/#answer-key">Answer Key</a>
        <a href="/#syllabus">Syllabus</a>
        <a href="/#admission">Admission</a>
        <a href="/#disclaimer">Disclaimer</a>
        <a href="{MERITSURE_URL}" target="_blank" rel="noopener noreferrer">MeritSure App</a>
      </div>
      <div>© {year} ResultSaar.in — All Rights Reserved.</div>
    </footer>"""

def render_bullets(data, fallback: str) -> str:
    out = []
    if isinstance(data, dict):
        for k, v in data.items():
            if clean_text(v):
                out.append(f"<li><b>{esc(k)}:</b> {esc(v)}</li>")
    elif isinstance(data, list):
        for item in data:
            if clean_text(item):
                out.append(f"<li>{esc(item)}</li>")
    elif isinstance(data, str) and clean_text(data):
        out.append(f"<li>{esc(data)}</li>")
    if not out:
        out.append(f"<li>{fallback}</li>")
    return "<ul>" + "".join(out) + "</ul>"

def render_detail_page(p: dict, title: str, slug: str, iso_date: str, display_date: str, now_year: int) -> str:
    e_title = esc(title)
    short_info = esc(
        p.get("shortInfo") or p.get("short_info") or p.get("summary")
        or f"Official update for {title}. Candidates can check Important Dates, Application Fee, Age Limit, Vacancy Details, and Direct Official Links below."
    )
    org = esc(p.get("board") or p.get("organization") or p.get("department") or "Government Recruitment")
    canonical = f"{DOMAIN}/p/{slug}/"

    dates_data = p.get("importantDates") or p.get("important_dates") or p.get("dates") or []
    fees_data = p.get("applicationFee") or p.get("application_fee") or p.get("fee") or []
    age_data = p.get("ageLimit") or p.get("age_limit") or []
    vacancies = p.get("vacancies") or []
    links = p.get("links") or []

    vac_rows = ""
    if isinstance(vacancies, list):
        for v in vacancies:
            if isinstance(v, dict):
                vac_rows += (
                    f"<tr>"
                    f"<td><b>{esc(v.get('post') or title)}</b></td>"
                    f"<td style='text-align:center'>{esc(v.get('total') or 'See Notice')}</td>"
                    f"<td>{esc(v.get('eligibility') or 'Read Official Notification')}</td>"
                    f"</tr>"
                )
    if not vac_rows:
        vac_rows = f"<tr><td><b>{e_title}</b></td><td style='text-align:center'>See Notice</td><td>Read Official Notification for full post-wise eligibility.</td></tr>"

    link_rows = ""
    if isinstance(links, list):
        for item in links:
            if isinstance(item, dict) and item.get("url"):
                lbl = esc(item.get("label") or "Official Link")
                href = html.escape(str(item.get("url")).strip())
                link_rows += f"<tr><td class='lnk-lbl'>{lbl}</td><td class='lnk-val'><a href='{href}' target='_blank' rel='noopener noreferrer'>Click Here</a></td></tr>"
    elif isinstance(links, dict):
        for lbl, href in links.items():
            if href:
                link_rows += f"<tr><td class='lnk-lbl'>{esc(lbl)}</td><td class='lnk-val'><a href='{html.escape(str(href).strip())}' target='_blank' rel='noopener noreferrer'>Click Here</a></td></tr>"

    if not link_rows and p.get("_source_url"):
        src_href = html.escape(str(p.get("_source_url")).strip())
        link_rows += f"<tr><td class='lnk-lbl'>Official Notice / Details</td><td class='lnk-val'><a href='{src_href}' target='_blank' rel='noopener noreferrer'>Click Here</a></td></tr>"

    link_rows += (
        f"<tr style='background:#fff7ed'>"
        f"<td class='lnk-lbl' style='color:#008080'>Free Mock Tests, PYQs &amp; Notes (MeritSure)</td>"
        f"<td class='lnk-val'><a href='{MERITSURE_URL}' target='_blank' rel='noopener noreferrer' style='color:#ea580c'>Open MeritSure App</a></td>"
        f"</tr>"
    )

    raw_detail = str(p.get("detailHtml") or "")
    detail_low = raw_detail.lower()
    detail_text_len = len(re.sub(r"<[^>]+>", "", raw_detail).strip())
    is_clean_detail = (
        detail_text_len >= 150
        and "<svg" not in detail_low
        and "follow fja" not in detail_low
        and "about the author" not in detail_low
    )

    fallback_table = f"""
    <table class="sr-table">
      <tr>
        <td colspan="2" class="sr-banner">
          <h1>{org}</h1>
          <p>{e_title}</p>
          <p style="color:#ff0000;font-size:15px">WWW.RESULTSAAR.IN</p>
        </td>
      </tr>
      <tr class="split-row">
        <td style="width:50%">
          <div class="sec-green">Important Dates</div>
          {render_bullets(dates_data, "Check Official Notification for exact schedule.")}
        </td>
        <td style="width:50%">
          <div class="sec-green">Application Fee</div>
          {render_bullets(fees_data, "Check Official Notification for category-wise fee.")}
        </td>
      </tr>
      <tr>
        <td colspan="2">
          <div class="sec-green">Age Limit Details</div>
          {render_bullets(age_data, "Age relaxation extra as per recruitment rules.")}
        </td>
      </tr>
      <tr>
        <td colspan="2" style="padding:0">
          <div class="sec-green" style="padding:10px">Vacancy &amp; Eligibility Details</div>
          <table class="vac-table">
            <tr><th style="width:34%">Post Name</th><th style="width:18%">Total Post</th><th>Eligibility</th></tr>
            {vac_rows}
          </table>
        </td>
      </tr>
      <tr>
        <td colspan="2" style="text-align:center">
          <div class="sec-green" style="margin:0">Some Useful Important Links</div>
        </td>
      </tr>
      {link_rows}
    </table>"""

    main_table_html = (
        f'<div class="sr-rich-wrap">{raw_detail}</div>'
        f'<table class="sr-table" style="margin-top:-1px">'
        f'<tr style="background:#fff7ed">'
        f'<td class="lnk-lbl" style="color:#008080">Free Mock Tests, PYQs &amp; Notes (MeritSure)</td>'
        f'<td class="lnk-val"><a href="{MERITSURE_URL}" target="_blank" rel="noopener noreferrer" style="color:#ea580c">Open MeritSure App</a></td>'
        f'</tr></table>'
        if is_clean_detail
        else fallback_table
    )

    ld_json = json.dumps({
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": title,
        "description": clean_text(p.get("shortInfo") or title),
        "datePosted": iso_date,
        "hiringOrganization": {"@type": "Organization", "name": clean_text(p.get("board") or "Government Recruitment")},
        "jobLocationType": "INDIA"
    }, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{e_title} – ResultSaar.in</title>
  <meta name="description" content="{short_info[:155]}">
  <link rel="canonical" href="{canonical}">
  <link rel="icon" type="image/png" href="/favicon.png">
  <link rel="apple-touch-icon" href="/favicon.png">
  <meta property="og:site_name" content="ResultSaar.in">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{e_title} – ResultSaar.in">
  <meta property="og:description" content="{short_info[:155]}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{DOMAIN}/logo.png">
  <meta name="robots" content="index, follow">
  <script type="application/ld+json">{ld_json}</script>
  <style>
    *{{box-sizing:border-box}}
    body{{font-family:Arial,Helvetica,sans-serif;margin:0;background:#fff;color:#000;font-size:14.5px;line-height:1.55}}
    .wrap{{max-width:1000px;margin:0 auto;padding:0 6px}}
    {HEADER_LOGO_CSS}
    nav{{background:#000;display:flex;flex-wrap:wrap;justify-content:center}}
    nav a{{color:#fff;text-decoration:none;font-weight:700;font-size:13.5px;padding:10px 12px;border-right:1px solid #333}}
    nav a:hover{{background:#ab183d}}
    {MERITSURE_CSS}
    .post-meta{{margin:14px 0;border-collapse:collapse;width:100%;table-layout:fixed}}
    .post-meta td{{padding:6px 8px;vertical-align:top;overflow-wrap:anywhere}}
    .lbl-red{{color:#ff0000;font-weight:700;width:170px}}
    .title-main{{color:#0000ff;font-size:19px;font-weight:700}}
    .sr-table{{width:100%;border-collapse:collapse;margin:14px 0 22px;border:1px solid #888;table-layout:fixed}}
    .sr-table td,.sr-table th{{border:1px solid #888;padding:11px 12px;vertical-align:top;overflow-wrap:anywhere}}
    .sr-rich-wrap{{overflow-x:auto;margin:14px 0 0}}
    .sr-rich-wrap table{{width:100% !important;border-collapse:collapse;border:1px solid #888;margin:0 0 12px}}
    .sr-rich-wrap td,.sr-rich-wrap th{{border:1px solid #888;padding:10px 12px;vertical-align:top;overflow-wrap:anywhere}}
    .sr-rich-wrap h1,.sr-rich-wrap h2,.sr-rich-wrap h3{{margin:4px 0;font-family:Georgia,"Times New Roman",serif}}
    .sr-rich-wrap ul{{margin:0;padding-left:20px}}
    .sr-rich-wrap li{{margin-bottom:6px}}
    .sr-rich-wrap svg,.sr-rich-wrap img,.sr-rich-wrap button{{display:none !important}}
    .fja-clean h2,.fja-clean h3{{color:#008000;font-size:17px;margin:14px 0 6px}}
    .fja-clean p{{margin:6px 0}}
    .sr-banner{{text-align:center;background:#fff;font-family:Georgia,"Times New Roman",serif}}
    .sr-banner h1{{margin:0;font-size:21px;color:#ff00ff;font-weight:700}}
    .sr-banner p{{margin:5px 0 0;font-weight:700;color:#008000;font-size:17px}}
    .sec-green{{font-family:Georgia,"Times New Roman",serif;color:#008000;font-size:19px;font-weight:700;text-align:center;margin:0 0 8px}}
    .sr-table ul{{margin:0;padding-left:20px}}
    .sr-table li{{margin-bottom:6px}}
    .vac-table{{width:100%;border-collapse:collapse;table-layout:fixed}}
    .vac-table th{{background:#f3f4f6;color:#000;font-weight:700;text-align:center;font-size:14px}}
    .lnk-lbl{{font-family:Georgia,"Times New Roman",serif;color:#ff00ff;font-weight:700;text-align:center;width:50%;font-size:18px}}
    .lnk-val{{font-family:Georgia,"Times New Roman",serif;text-align:center;font-weight:700;font-size:18px}}
    .lnk-val a{{color:#0000a0;text-decoration:none}}
    .lnk-val a:hover{{text-decoration:underline}}
    footer{{text-align:center;padding:12px;margin-top:10px;border-top:2px solid #ab183d;font-size:13px;color:#333}}
    @media(max-width:650px){{body{{font-size:12.5px}}nav a{{font-size:10.5px;padding:7px 6px}}.lbl-red{{width:95px;font-size:11.5px}}.title-main{{font-size:15px}}.sr-table td,.sr-table th{{padding:7px 6px;font-size:11.5px}}.sec-green{{font-size:15px}}.lnk-lbl,.lnk-val{{font-size:13px}}}}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="hdr">
      <a class="hdr-logo-link" href="/">
        <img class="hdr-logo-img" src="/logo.png" alt="ResultSaar by MeritSure">
      </a>
      <div class="hdr-sub">WWW.RESULTSAAR.IN</div>
    </header>
    <nav>
      <a href="/">Home</a>
      <a href="/#latest-jobs">Latest Jobs</a>
      <a href="/#results">Results</a>
      <a href="/#admit-card">Admit Card</a>
      <a href="/#answer-key">Answer Key</a>
      <a href="/#syllabus">Syllabus</a>
      <a href="/#admission">Admission</a>
      <a class="ms-nav" href="{MERITSURE_URL}" target="_blank" rel="noopener noreferrer">MeritSure App</a>
    </nav>

    {MERITSURE_BANNER_HTML}

    <table class="post-meta">
      <tr><td class="lbl-red">Name of Post:</td><td class="title-main">{e_title}</td></tr>
      <tr><td class="lbl-red">Post Date / Update:</td><td>{esc(display_date)}</td></tr>
      <tr><td class="lbl-red">Short Information:</td><td>{short_info}</td></tr>
    </table>

    {main_table_html}

    {render_footer(now_year)}
  </div>
</body>
</html>"""

def render_homepage(buckets: dict, all_items: list, now: datetime) -> str:
    def render_list(items, box_id: str):
        capped = items[:MAX_PER_BOX]
        initial_rows = []
        extra_rows = []
        new_count = 0
        for idx, it in enumerate(capped):
            new_b = ""
            if new_count < MAX_NEW_PER_BOX and is_new_72h(it["new_dt"], now):
                new_b = '<span class="new-badge">NEW</span>'
                new_count += 1
            ld_b = last_date_badge(it["last_dt"], now)
            li = f'<li><a href="/p/{it["slug"]}/">{esc(it["title"])}</a>{new_b}{ld_b}</li>'
            if idx < INITIAL_PER_BOX:
                initial_rows.append(li)
            else:
                extra_rows.append(li)
        body = "\n".join(initial_rows) or "<li>No updates yet.</li>"
        if extra_rows:
            body += f'\n</ul><ul class="more-list" id="more-{box_id}" hidden>\n' + "\n".join(extra_rows) + "\n</ul>"
            btn = f'<button type="button" class="view-more-btn" data-target="more-{box_id}" data-count="{len(extra_rows)}">View more ({len(extra_rows)})</button>'
            return body + "\n" + btn
        return body + "\n</ul>"

    highlights = [i for i in all_items if i["isHighlight"]][:8]
    if len(highlights) < 8:
        used = {i["slug"] for i in highlights}
        highlights.extend([i for i in all_items if i["slug"] not in used][: 8 - len(highlights)])

    tiles_html = "".join(
        f'<a class="tile" style="background:{TILE_COLORS[idx % len(TILE_COLORS)]}" href="/p/{it["slug"]}/">{esc(it["title"])}</a>'
        for idx, it in enumerate(highlights)
    )

    tickers = [i for i in all_items if i["isTicker"]][:5] or all_items[:5]
    ticker_links = " &nbsp;||&nbsp; ".join(
        f'<a href="/p/{it["slug"]}/">{esc(it["title"])}</a>' for it in tickers
    )

    search_index = json.dumps(
        [{"t": clean_text(i["title"]), "s": i["slug"]} for i in all_items],
        ensure_ascii=False
    )

    brand_schema = json.dumps({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebSite", "name": "ResultSaar", "alternateName": "ResultSaar.in", "url": f"{DOMAIN}/"},
            {"@type": "Organization", "name": "ResultSaar by MeritSure", "url": f"{DOMAIN}/", "logo": f"{DOMAIN}/logo.png"}
        ]
    }, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ResultSaar.in : Sarkari Result, Latest Online Form | Result {now.year}</title>
  <meta name="description" content="ResultSaar.in provides Sarkari Result, Latest Govt Jobs, Admit Cards, Answer Keys, Syllabus, Admissions and Online Forms for SSC, UPSC, Railway, Banking & State Exams.">
  <link rel="canonical" href="{DOMAIN}/">
  <link rel="icon" type="image/png" href="/favicon.png">
  <link rel="apple-touch-icon" href="/favicon.png">
  <meta property="og:site_name" content="ResultSaar.in">
  <meta property="og:type" content="website">
  <meta property="og:title" content="ResultSaar.in : Sarkari Result, Latest Online Form | Result {now.year}">
  <meta property="og:description" content="Latest Govt Jobs, Admit Cards, Exam Results, Answer Keys, Syllabus & Admissions by MeritSure.">
  <meta property="og:url" content="{DOMAIN}/">
  <meta property="og:image" content="{DOMAIN}/logo.png">
  <meta name="robots" content="index, follow">
  <script type="application/ld+json">{brand_schema}</script>
  <style>
    *{{box-sizing:border-box}}
    body{{font-family:Arial,Helvetica,sans-serif;margin:0;background:#fff;color:#000;font-size:14.5px}}
    .wrap{{max-width:1040px;margin:0 auto;padding:0 6px}}
    {HEADER_LOGO_CSS}
    nav{{background:#000;display:flex;flex-wrap:wrap;justify-content:center}}
    nav a{{color:#fff;text-decoration:none;font-weight:700;font-size:13.5px;padding:11px 15px;border-right:1px solid #333}}
    nav a:hover{{background:#ab183d}}
    {MERITSURE_CSS}
    .tagline{{text-align:center;font-weight:700;font-size:15px;margin:10px 0 6px;color:#000}}
    .tagline span{{color:#ff0000}}
    .ticker{{border:1px solid #ccc;background:#f9f9f9;padding:8px 10px;margin:6px 0 10px;font-size:14px;text-align:center;line-height:1.6}}
    .ticker a{{color:#0000ee}}
    .search-wrap{{margin:8px 0 12px;text-align:center}}
    #searchBox{{width:100%;max-width:560px;padding:9px 12px;font-size:14px;font-family:inherit;border:2px solid #ab183d}}
    #searchResults{{max-width:560px;margin:0 auto;text-align:left;border:1px solid #ab183d;border-top:none;display:none;max-height:280px;overflow:auto;background:#fff}}
    #searchResults a{{display:block;padding:9px 10px;border-bottom:1px solid #eee;color:#0000ee;text-decoration:none;font-size:14px}}
    .tiles{{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:10px 0 16px}}
    .tile{{color:#fff;text-decoration:none;font-weight:700;font-size:14px;text-align:center;padding:12px 8px;display:flex;align-items:center;justify-content:center;min-height:66px;line-height:1.3;overflow-wrap:anywhere}}
    .tile:hover{{opacity:.92}}
    .grid-3{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-bottom:18px}}
    .box{{border:2px solid #e09132;background:#fff;min-width:0}}
    .box h2{{margin:0;background:#ab183d;color:#fff;text-align:center;padding:8px 6px;font-size:21px;font-weight:700}}
    .box ul{{margin:0;padding:12px 14px 8px 26px;line-height:1.45}}
    .box ul.more-list{{padding-top:0}}
    .box li{{margin-bottom:13px;font-size:15px;font-weight:400;overflow-wrap:anywhere}}
    .box a{{color:#0000ee;text-decoration:underline;font-weight:400}}
    .box a:visited{{color:#551a8b}}
    .view-more-btn{{display:block;width:calc(100% - 20px);margin:4px 10px 10px;padding:7px 10px;background:#fff7ed;color:#ab183d;border:1px solid #e09132;font-weight:700;font-size:12.5px;cursor:pointer;border-radius:3px}}
    .view-more-btn:hover{{background:#ffedd5}}
    .new-badge{{background:#ff0000;color:#fff;font-size:9.5px;font-weight:700;padding:1px 4px;border-radius:2px;text-decoration:none;display:inline-block;margin-left:5px;vertical-align:middle}}
    footer{{text-align:center;padding:14px;margin-top:10px;border-top:2px solid #ab183d;font-size:13px;color:#333}}
    @media(max-width:820px){{nav a{{font-size:10px;padding:7px 5px}}.tiles{{grid-template-columns:repeat(2,1fr);gap:4px}}.tile{{font-size:11px;padding:8px 5px;min-height:48px}}.grid-3{{grid-template-columns:repeat(3,1fr);gap:4px}}.box h2{{font-size:13px;padding:6px 2px}}.box ul{{padding:6px 4px 6px 14px;line-height:1.3}}.box li{{font-size:10px;margin-bottom:6px}}.view-more-btn{{font-size:10px;padding:4px;width:calc(100% - 8px);margin:4px}}footer{{font-size:11px}}}}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="hdr">
      <h1 class="sr-only">ResultSaar – Sarkari Result, Latest Govt Jobs, Admit Card &amp; Results</h1>
      <a class="hdr-logo-link" href="/">
        <img class="hdr-logo-img" src="/logo.png" alt="ResultSaar by MeritSure">
      </a>
      <div class="hdr-sub">WWW.RESULTSAAR.IN</div>
    </header>

    <nav>
      <a href="/">Home</a>
      <a href="#latest-jobs">Latest Jobs</a>
      <a href="#results">Results</a>
      <a href="#admit-card">Admit Card</a>
      <a href="#answer-key">Answer Key</a>
      <a href="#syllabus">Syllabus</a>
      <a href="#admission">Admission</a>
      <a class="ms-nav" href="{MERITSURE_URL}" target="_blank" rel="noopener noreferrer">MeritSure App</a>
    </nav>

    <div class="tagline">ResultSaar : <span>ResultSaar.in</span> Latest Govt Jobs, Online Form, Admit Card &amp; Results</div>

    <div class="ticker">{ticker_links}</div>

    {MERITSURE_BANNER_HTML}

    <div class="search-wrap">
      <input id="searchBox" type="search" placeholder="Search SSC, Railway, UPSC, Bihar, Banking..." autocomplete="off">
      <div id="searchResults"></div>
    </div>

    <div class="tiles">{tiles_html}</div>

    <main class="grid-3">
      <section class="box" id="results">
        <h2>Result</h2>
        <ul>{render_list(buckets["result"], "results")}
      </section>
      <section class="box" id="admit-card">
        <h2>Admit Card</h2>
        <ul>{render_list(buckets["admit_card"], "admit-card")}
      </section>
      <section class="box" id="latest-jobs">
        <h2>Latest Job</h2>
        <ul>{render_list(buckets["latest_job"], "latest-jobs")}
      </section>
    </main>

    <div class="grid-3">
      <section class="box" id="answer-key">
        <h2>Answer Key</h2>
        <ul>{render_list(buckets["answer_key"], "answer-key")}
      </section>
      <section class="box" id="syllabus">
        <h2>Syllabus</h2>
        <ul>{render_list(buckets["syllabus"], "syllabus")}
      </section>
      <section class="box" id="admission">
        <h2>Admission</h2>
        <ul>{render_list(buckets["admission"], "admission")}
      </section>
    </div>

    {render_footer(now.year)}
  </div>

  <script>
    const DATA = {search_index};
    const box = document.getElementById("searchBox");
    const res = document.getElementById("searchResults");
    box.addEventListener("input", () => {{
      const q = box.value.trim().toLowerCase();
      if (!q) {{ res.style.display = "none"; res.innerHTML = ""; return; }}
      const hits = DATA.filter(x => x.t.toLowerCase().includes(q)).slice(0, 25);
      res.innerHTML = hits.length
        ? hits.map(x => `<a href="/p/${{x.s}}/">${{x.t}}</a>`).join("")
        : `<div style="padding:8px;color:#555">No matching exams found.</div>`;
      res.style.display = "block";
    }});
    document.querySelectorAll(".view-more-btn").forEach(btn => {{
      btn.addEventListener("click", () => {{
        const target = document.getElementById(btn.dataset.target);
        if (!target) return;
        const open = !target.hasAttribute("hidden");
        if (open) {{
          target.setAttribute("hidden", "");
          btn.textContent = "View more (" + btn.dataset.count + ")";
        }} else {{
          target.removeAttribute("hidden");
          btn.textContent = "Show less";
        }}
      }});
    }});
  </script>
</body>
</html>"""

def main():
    if not POSTS_FILE.exists():
        raise SystemExit(f"Error: {POSTS_FILE} not found.")

    raw = json.loads(POSTS_FILE.read_text(encoding="utf-8"))
    posts = raw.get("posts", raw) if isinstance(raw, dict) else raw
    now = datetime.now(timezone.utc)

    idx_file = SITE_DIR / "index.html"
    if OUT_POSTS_DIR.exists():
        shutil.rmtree(OUT_POSTS_DIR)
    OUT_POSTS_DIR.mkdir(parents=True, exist_ok=True)

    seen_slugs, seen_titles, cleaned = set(), set(), []
    skipped_junk = 0
    buckets = {
        "latest_job": [], "admit_card": [], "result": [],
        "answer_key": [], "syllabus": [], "admission": []
    }
    sitemap_urls = [f"<url><loc>{DOMAIN}/</loc><lastmod>{now.strftime('%Y-%m-%d')}</lastmod><priority>1.0</priority></url>"]

    for idx, p in enumerate(posts):
        if not isinstance(p, dict):
            skipped_junk += 1
            continue
        raw_title = clean_text(p.get("title") or p.get("name") or "")
        title, extracted_ld = strip_last_date_from_title(raw_title)
        if is_junk_title(title):
            skipped_junk += 1
            continue

        norm_title = re.sub(r"[^a-z0-9]+", "", title.lower())
        if norm_title in seen_titles:
            skipped_junk += 1
            continue
        seen_titles.add(norm_title)

        base_slug = slugify(p.get("id") or p.get("slug") or title)
        slug, i = base_slug, 2
        while slug in seen_slugs:
            slug = f"{base_slug}-{i}"
            i += 1
        seen_slugs.add(slug)

        pub_dt = parse_date(p.get("publishedAt") or p.get("notificationDate"))
        upd_dt = parse_date(p.get("updatedDate") or p.get("date"))
        raw_dt = pub_dt or upd_dt

        # Guard against stale-dated entries jumping ahead without promoting old years to Dec 31
        if raw_dt and raw_dt > now + timedelta(days=1):
            raw_dt = now

        has_real_date = raw_dt is not None
        effective_dt = raw_dt or EPOCH
        iso_date = effective_dt.strftime("%Y-%m-%d")
        display_date = clean_text(p.get("notificationDate") or p.get("publishedAt") or p.get("updatedDate") or "Date TBA")
        last_dt = parse_date(p.get("lastDate") or extracted_ld)
        cat = classify(p)

        post_dir = OUT_POSTS_DIR / slug
        post_dir.mkdir(parents=True, exist_ok=True)
        (post_dir / "index.html").write_text(
            render_detail_page(p, title, slug, iso_date, display_date, now.year),
            encoding="utf-8"
        )

        list_order = p.get("_list_order") if isinstance(p.get("_list_order"), int) else idx
        item = {
            "title": title, "slug": slug, "cat": cat,
            "dt": effective_dt, "has_date": has_real_date,
            "new_dt": pub_dt or upd_dt, "last_dt": last_dt,
            "iso": iso_date, "order": list_order,
            "isTicker": bool(p.get("isTicker")), "isHighlight": bool(p.get("isHighlight")),
        }
        cleaned.append(item)
        buckets[cat].append(item)
        sitemap_urls.append(f"<url><loc>{DOMAIN}/p/{slug}/</loc><lastmod>{iso_date}</lastmod><priority>0.8</priority></url>")

    sort_key = lambda x: (1 if x["has_date"] else 0, x["dt"], -x["order"])
    for k in buckets:
        buckets[k].sort(key=sort_key, reverse=True)
    cleaned.sort(key=sort_key, reverse=True)

    idx_file.write_text(render_homepage(buckets, cleaned, now), encoding="utf-8")
    (SITE_DIR / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(sitemap_urls) + "\n</urlset>\n",
        encoding="utf-8"
    )
    (SITE_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {DOMAIN}/sitemap.xml\n", encoding="utf-8")
    print(f"Done! Built {len(cleaned)} clean pages (removed {skipped_junk} junk/duplicates).")

if __name__ == "__main__":
    main()
