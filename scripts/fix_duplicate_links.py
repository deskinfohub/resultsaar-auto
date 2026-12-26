import json, os
POSTS_PATH = os.path.join("site", "posts.json")
BOARD_SECTIONS = {
    "SSC": {"advt": "https://ssc.gov.in/portal/notices", "apply": "https://ssc.gov.in/login", "result": "https://ssc.gov.in/portal/results"},
    "UPSC": {"advt": "https://upsc.gov.in/examinations/active-exams", "apply": "https://upsconline.nic.in/", "result": "https://www.upsc.gov.in/results/"},
    "Railway": {"advt": "https://www.rrbcdg.gov.in/", "apply": "https://www.rrbapply.gov.in/", "result": "https://www.rrbcdg.gov.in/results.php"},
    "Banking": {"advt": "https://www.ibps.in/current-recruitment/", "apply": "https://ibpsreg.ibps.in/", "result": "https://www.ibps.in/results/"},
    "Bihar": {"advt": "https://www.bpsc.bih.nic.in/", "apply": "https://onlinebpsc.bihar.gov.in/", "result": "https://www.bpsc.bih.nic.in/"},
    "UP": {"advt": "https://uppsc.up.nic.in/Candidate/Notifications.aspx", "apply": "https://uppsc.up.nic.in/", "result": "https://uppsc.up.nic.in/Candidate/Results.aspx"},
    "Defence": {"advt": "https://rect.crpf.gov.in/", "apply": "https://rect.crpf.gov.in/", "result": "https://rect.crpf.gov.in/"},
    "Admission": {"advt": "https://exams.nta.ac.in/", "apply": "https://exams.nta.ac.in/", "result": "https://exams.nta.ac.in/"},
}
CATEGORY_LABELS = {
    "latest_jobs": ("Download Official Advertisement / Notice", "Apply Online / Candidate Login", "Check Result / Notification Status"),
    "results": ("View Original Advertisement / Notice", "Candidate Portal / Login", "Download Result / Merit List"),
    "admit_card": ("View Original Advertisement / Notice", "Candidate Login", "Download Admit Card / City Slip"),
    "answer_key": ("View Original Advertisement / Notice", "Candidate Login", "Download Answer Key / Objections"),
    "admission": ("Download Prospectus / Information Bulletin", "Apply Online / Registration", "Check Counselling / Merit Result"),
    "syllabus": ("Download Official Syllabus / Scheme", "Official Exam Portal", "Check Latest Exam Notices"),
}
with open(POSTS_PATH, "r", encoding="utf-8-sig") as f: posts = json.load(f)
updated = 0
for post in posts:
    links = post.get("links", [])
    if len(links) < 3 or len({x.get("url") for x in links}) > 1: continue
    board = post.get("board", "SSC"); cat = post.get("category", "latest_jobs")
    sec = BOARD_SECTIONS.get(board, BOARD_SECTIONS["SSC"]); labels = CATEGORY_LABELS.get(cat, CATEGORY_LABELS["latest_jobs"])
    res = "https://ssc.gov.in/portal/admit-card" if (cat == "admit_card" and board == "SSC") else ("https://ssc.gov.in/portal/answer-key" if (cat == "answer_key" and board == "SSC") else sec["result"])
    post["links"] = [{"label": labels[0], "url": sec["advt"]}, {"label": labels[1], "url": sec["apply"]}, {"label": labels[2], "url": res}]
    updated += 1
with open(POSTS_PATH, "w", encoding="utf-8") as f: json.dump(posts, f, indent=2, ensure_ascii=False)
still_same = sum(len({x.get("url") for x in p.get("links", [])}) == 1 for p in posts)
print(f"[DONE] Updated {updated} posts ^| Remaining identical 3-button URLs: {still_same}/{len(posts)}")
