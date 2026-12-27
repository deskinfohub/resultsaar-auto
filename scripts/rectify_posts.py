import json, os, re

POSTS_PATH = os.path.join("site", "posts.json")
DROP = (
    "20 admit cards, results & keys last 24 hrs",
    "sarkari result",
    "freejobalert.com",
    "policies, rules & guidelines",
    "ibps social responsibility",
    "recruitment results & archive",
    "???? ?? ???????? ????????",
)
PRE_RE = re.compile(
    r"^(your |the post of |admit card:\s*|important notice:\s*download admit card for\s*|"
    r"click here to (view/download|view|download)(\s+date\s*wise)?\s*|"
    r"link to download(\s+admit card for)?\s*)",
    re.I,
)
SUF_RE = re.compile(r"\s*\(link\d+\)\s*$", re.I)
ICO_RE = re.compile(r"\b(open_in_new|arrow_forward|launch|exit_to_app)\b", re.I)

def clean_title(raw):
    t = ICO_RE.sub("", raw or "")
    t = PRE_RE.sub("", t)
    t = SUF_RE.sub("", t)
    t = re.sub(r"Syllabus(\d{4})", r"Syllabus \1", t)
    t = re.sub(r"\s+", " ", t).strip(" -|ú")
    return (t[0].upper() + t[1:]) if t and t[0].islower() else t

def fix_category(title, cat):
    low = title.lower()
    if cat == "syllabus" and "online form" in low:
        return "latest_jobs"
    if "answer key" in low and cat != "answer_key":
        return "answer_key"
    if "syllabus" in low and "online form" not in low and cat != "syllabus":
        return "syllabus"
    return cat

with open(POSTS_PATH, "r", encoding="utf-8-sig") as f:
    posts = json.load(f)

cleaned, seen, removed = [], set(), 0
for x in posts:
    t = clean_title(x.get("title", ""))
    low = t.lower()
    if len(t) < 10 or any(k in low for k in DROP):
        removed += 1
        continue
    cat = fix_category(t, x.get("category", "latest_jobs"))
    key = (cat, low)
    if key in seen:
        removed += 1
        continue
    seen.add(key)
    x["title"], x["category"] = t, cat
    cleaned.append(x)

with open(POSTS_PATH, "w", encoding="utf-8") as f:
    json.dump(cleaned, f, indent=2, ensure_ascii=False)

print(f"Kept {len(cleaned)}, removed {removed}")


