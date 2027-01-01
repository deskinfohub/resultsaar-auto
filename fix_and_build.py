"""ResultSaar RC19: compact original site, verified facts, stable routes."""
import json, re, html, sys
from pathlib import Path
from datetime import datetime, timedelta, timezone, date
from urllib.parse import urlsplit
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parent/'scripts'))
from engine import safe, date as official_date, category as infer_category, meaningful, write
from repair_rc13 import repair
from rc20_sources import combine_links, label_for
ROOT=Path(__file__).resolve().parent
SITE=ROOT/'site'; DATA=ROOT/'data'
IST=timezone(timedelta(hours=5,minutes=30))
DOMAIN='https://resultsaar.in'
CATS={'results':'Results','admit_card':'Admit Card','latest_jobs':'Latest Jobs','answer_key':'Answer Key','syllabus':'Syllabus','admission':'Admission','updates':'Other Updates'}
ICONS={'results':'✓','admit_card':'▣','latest_jobs':'▰','answer_key':'✓','syllabus':'▤','admission':'✎','updates':'•'}
def read(path):
    v=json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else []
    return v.get('posts',[]) if isinstance(v,dict) else v
def clean(v):return re.sub(r'\s+',' ',str(v or '')).strip()
def e(v):return html.escape(clean(v),quote=True)
def parse(v):
    s=clean(v); d=official_date(s)
    if d:return d
    try:return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(IST).date().isoformat()
    except (ValueError,TypeError):pass
    m=re.search(r'\b\d{1,2} [A-Za-z]{3,9} 20\d{2}\b',s)
    return official_date(m[0]) if m else ''
def slug(v):return re.sub(r'[^a-z0-9]+','-',clean(v).lower()).strip('-')[:90]
def legacy_link_type(label,url):
    t=label.lower()
    if re.search(r'apply|registration',t):return 'Apply / registration portal'
    if re.search(r'answer|response',t):return 'Answer key / response sheet'
    if re.search(r'admit|call letter|hall ticket|city',t):return 'Admit card / exam information'
    if re.search(r'result|score|marks|cut.?off|merit',t):return 'Result / marks'
    if re.search(r'notification|advertisement|notice|pdf',t) or '.pdf' in url.lower():return 'Official notification / document'
    return 'Official website / notice'
def normalize(p,now):
    if not isinstance(p,dict):return None
    title=clean(p.get('title'))
    title=re.sub(r'\s*\|+\s*Last Date.*$','',title,flags=re.I).strip()
    if len(title)<10 or re.search(r'terms and conditions|privacy policy|contact us|follow us|whatsapp|telegram|sarkari result tools|^home$|^latest jobs$|^results?$|^admit cards?$|^syllabus$|^answer keys?$',title,re.I):return None
    if title.lower().startswith(('http','javascript:')):return None
    id=slug(p.get('id') or title)
    if not id:return None
    category=p.get('category','updates')
    category={'result':'results','latest_job':'latest_jobs'}.get(category,category)
    if category not in CATS:category=infer_category(title)
    if category=='latest_jobs' and re.search(r'\b(admission|counselling|jee ?main|neet ug|cuet)\b',title,re.I):category='admission'
    evidence=p.get('evidence','')
    official=evidence in ('reviewed','official_index','accessed')
    d=parse(p.get('publishedDate') or p.get('publishedAt') or p.get('notificationDate'))
    if d>now:d=''
    links=[]; seen=set()
    def add(label,u):
        if safe(u) and u not in seen:
            seen.add(u);links.append({'label':label,'url':u})
    for k,l in [('notificationUrl','Official notification'),('applyUrl','Apply / registration portal'),('candidateUrl','Candidate portal'),('url','Official notice / document'),('sourceUrl','Official authority')]:add(l,p.get(k))
    for x in p.get('links',[]) if isinstance(p.get('links'),list) else []:
        if isinstance(x,dict):add(clean(x.get('label')),x.get('url'))
    if not links:return None
    r={'id':id,'title':title[:300],'board':clean(p.get('board'))[:80],'category':category,'publishedDate':d,'evidence':evidence if official else 'linked','links':combine_links(links,cat=category)}
    rd=parse(p.get('reportedDate'))
    if rd and rd<=now:
        r['reportedDate']=rd
        r['discoverySource']=clean(p.get('discoverySource'))[:120]
    if official:
        for k in ['url','sourceUrl','notificationUrl','applyUrl','candidateUrl','checkedDate','noticeNumber','startDate','lastDate','qualification','qualificationDetails','fee','age','ageDetails','salary','selection','vacancies','vacancyBreakdown','importantDates','dateConflict','applyMethod','applyType','sourceEvidence','verificationNote','summary']:
            if k in p and p[k] not in ('',None,[]):r[k]=p[k]
        r=repair(r,now)
        for k in ['startDate','lastDate']:
            if k in r:r[k]=parse(r[k])
    # Keep secondary-source facts separate from official-verified fields.
    if isinstance(p.get('reportedFacts'),dict):
        r['reportedFacts']=p['reportedFacts']
        r['factReportSource']=clean(p.get('factReportSource'))[:500]
        r['factReportDate']=clean(p.get('factReportDate'))[:10]
    return r
def notice_date(r):return max(r.get('publishedDate',''),r.get('reportedDate',''))
def title_key(r):
    t=clean(r.get('title')).casefold().replace('\\','')
    t=re.sub(r'\b(?:download|recruitment|online form|out|released|check here)\b','',t)
    return (r.get('category'),re.sub(r'[^a-z0-9]+','',t))
def all_records(now):
    rows={};rank={'linked':0,'accessed':1,'official_index':2,'reviewed':3}
    legacy=read(SITE/'posts.backup.json')
    legacy_by_id={r.get('id'):r for r in legacy if isinstance(r,dict)}
    for p in read(SITE/'posts.json')+read(SITE/'archive.json')+read(DATA/'legacy_index.json')+read(DATA/'discovered.json')+read(DATA/'reviewed.json'):
        r=normalize(p,now)
        if not r:continue
        # Recover factual link labels from existing backups, without importing article bodies.
        backup=legacy_by_id.get(r['id'],{})
        r['links']=combine_links(r['links'],backup.get('links'),cat=r['category'])
        old=rows.get(r['id'])
        if not old:rows[r['id']]=r;continue
        preferred,other=(r,old) if rank.get(r['evidence'],0)>=rank.get(old['evidence'],0) else (old,r)
        preferred['links']=combine_links(preferred['links'],other['links'],cat=preferred['category'])
        if not preferred.get('publishedDate'):preferred['publishedDate']=other.get('publishedDate','')
        if other.get('reportedDate','')>preferred.get('reportedDate',''):
            preferred['reportedDate']=other['reportedDate'];preferred['discoverySource']=other.get('discoverySource','')
        if not preferred.get('reportedFacts') and other.get('reportedFacts'):
            for key in ('reportedFacts','factReportSource','factReportDate'):preferred[key]=other.get(key)
        rows[r['id']]=preferred
    # Attach newly discovered groups to exact same category/title, preserving stable older routes.
    indexed={}
    for r in rows.values():
        if not r['id'].startswith('discovery-'):indexed.setdefault(title_key(r),r)
    remove=[]
    for k,r in rows.items():
        if k.startswith('discovery-') and title_key(r) in indexed:
            old=indexed[title_key(r)]
            old['links']=combine_links(old['links'],r['links'],cat=old['category'])
            if r.get('reportedDate','')>old.get('reportedDate',''):
                old['reportedDate']=r['reportedDate'];old['discoverySource']=r.get('discoverySource','')
            if r.get('reportedFacts') and not old.get('reportedFacts'):
                for key in ('reportedFacts','factReportSource','factReportDate'):old[key]=r.get(key)
            remove.append(k)
    for k in remove:rows.pop(k)
    cutoff=str(date.fromisoformat(now).replace(year=date.fromisoformat(now).year-3))
    return [r for r in rows.values() if not notice_date(r) or notice_date(r)>=cutoff or r.get('lastDate','')>=now]
def display_date(d):
    if not d:return 'Not confirmed'
    try:return date.fromisoformat(d).strftime('%d %b %Y')
    except ValueError:return 'Not confirmed'
def open_job(r,now):
    return r['category']=='latest_jobs' and r['evidence'] in ('reviewed','official_index') and not r.get('dateConflict') and r.get('startDate','9999')<=now<=r.get('lastDate','')
def recent(r,now):
    if open_job(r,now):return True
    if not notice_date(r):return False
    if r['category']=='latest_jobs' and r.get('lastDate') and r['lastDate']<now:return False
    age=(date.fromisoformat(now)-date.fromisoformat(notice_date(r))).days
    return 0<=age<= (90 if r['category']=='latest_jobs' else 45)
CSS="""*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#f2f5f7;color:#13283c;font:15px Arial,Helvetica,sans-serif}a{color:inherit;text-decoration:none}a:hover{text-decoration:underline}button,input{font:inherit}button{cursor:pointer}header{background:#102b46;border-bottom:3px solid #ed8b30;color:white}.wrap{max-width:1180px;margin:auto;padding:0 16px}.head{display:flex;align-items:center;justify-content:space-between;min-height:70px}.brand{display:flex;gap:11px;align-items:center;font-size:25px;font-weight:800;letter-spacing:-.5px}.brand small{display:block;color:#c6d2dd;font-size:12px;font-weight:400;letter-spacing:0;margin-top:3px}.symbol{background:#e88b31;color:white;border-radius:12px;padding:8px;font-size:22px;line-height:1}.menu{display:flex;gap:10px;white-space:nowrap;font-size:13px}.menu a{padding:9px 12px;border:1px solid #637b90;border-radius:7px}nav{background:white;border-bottom:1px solid #dce2e7}.nav{display:flex;gap:8px;overflow:auto;scrollbar-width:none;padding-block:10px}.nav a{flex:none;border:1px solid #d1d8de;border-radius:22px;padding:7px 14px;font-weight:600;font-size:13px}.nav a:hover,.nav a.active{background:#102b46;color:white}.search{display:flex;background:white;border:1px solid #c6d1db;border-radius:8px;margin:16px 0;align-items:center;padding:0 12px;gap:9px}.search input{border:0;outline:0;background:transparent;width:100%;padding:13px 0;min-width:0}.promo{background:linear-gradient(112deg,#122e4a,#1b4267);border:1px solid #f39a38;border-radius:10px;padding:13px 15px;color:white;display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 16px}.promo b{font-size:17px}.promo p{font-size:12px;color:#dce9f1;margin:5px 0 0;line-height:1.4}.cta{background:#e9781d;color:white;padding:10px 13px;border-radius:6px;font-size:13px;font-weight:bold;white-space:nowrap}.featured{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-bottom:16px}.tile{min-height:83px;border-radius:9px;padding:13px;color:white;font-size:15px;font-weight:700;display:flex;flex-direction:column;justify-content:center;box-shadow:0 2px 6px #16304919;overflow-wrap:anywhere}.tile span{display:block;font-size:25px;margin-bottom:6px}.tile:nth-child(6n+1){background:#168b9e}.tile:nth-child(6n+2){background:#5145a0}.tile:nth-child(6n+3){background:#ce6718}.tile:nth-child(6n+4){background:#18865e}.tile:nth-child(6n+5){background:#54748e}.tile:nth-child(6n+6){background:#9c6708}.columns{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px;align-items:start;margin-bottom:16px}.panel{background:white;border:1px solid #cfd9e1;border-radius:9px;overflow:hidden;box-shadow:0 2px 5px #2033460d}.panel h2{background:#102b46;color:white;font-size:17px;margin:0;padding:13px 12px}.list{margin:0;padding:0;list-style:none}.list li{border-bottom:1px solid #e1e6ea}.list a{display:block;font-size:14px;line-height:1.4;padding:11px 12px;overflow-wrap:anywhere}.list a:hover{background:#e9f3fb;text-decoration:none;color:#19598b}.tag{display:inline-block;font-size:9px;background:#a52c36;color:white;padding:2px 4px;border-radius:3px;font-weight:700;margin-left:5px;white-space:nowrap}.tag.deadline{background:#96510d}.more{display:block;text-align:center;padding:12px;font-size:13px;font-weight:bold;color:#245581}.muted{color:#60778a;font-size:13px;line-height:1.5}.foot{border-top:1px solid #cfd9e1;margin-top:20px;padding:22px 0;color:#526878;font-size:12px;line-height:1.7}.foot a{text-decoration:underline}.detail{max-width:900px;margin:18px auto}.detail article{background:white;border:1px solid #d4dee6;border-radius:12px;padding:22px}.crumb{font-size:13px;margin-bottom:13px;color:#516d81}.detail h1{font-size:28px;line-height:1.2;margin:0 0 10px}.detail h2{font-size:17px;color:#163d60;margin:0;padding:12px 14px;background:#eef4f8;border-bottom:1px solid #d5e1ea}.detail .section{border:1px solid #d5e1ea;border-radius:8px;overflow:hidden;margin:15px 0}.facts{display:grid;grid-template-columns:1fr 1fr;gap:12px}.facts .section{margin:0}.content{padding:13px;line-height:1.6;overflow-wrap:anywhere}.content p{margin:0 0 8px}.content ul{margin:0;padding-left:18px}table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:10px 12px;border-bottom:1px solid #e0e7ed;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#f5f8fa;color:#264b68}.official a{color:#145a8c;font-weight:bold;text-decoration:underline}.note{background:#fff7e8;border-left:3px solid #e7952d;padding:11px;font-size:13px;line-height:1.5;margin:12px 0}.archive{background:white;padding:15px;border-radius:9px;margin-bottom:16px}.archive h2{margin:0 0 10px;font-size:18px}.hidden{display:none!important}.count{font-size:12px;color:#63798c}#matches .list a{font-size:15px}@media(max-width:650px){.wrap{padding-inline:10px}.head{min-height:61px}.brand{font-size:21px}.brand small{font-size:10px}.symbol{font-size:18px;padding:7px}.menu{font-size:12px}.menu a{padding:7px}.nav{padding-block:8px;gap:6px}.nav a{font-size:12px;padding:6px 10px}.search{margin:11px 0}.search input{font-size:13px;padding:11px 0}.promo{padding:10px;margin-bottom:11px}.promo b{font-size:13px}.promo p{font-size:10px}.cta{font-size:11px;padding:9px}.featured{gap:7px;margin-bottom:11px}.tile{padding:9px;font-size:11.5px;min-height:64px;line-height:1.3}.tile span{font-size:19px;margin-bottom:4px}.columns{gap:7px;margin-bottom:11px}.panel h2{font-size:12px;padding:10px 6px;white-space:nowrap}.list a{font-size:11.5px;padding:9px 6px;line-height:1.35}.tag{font-size:8px;padding:1px 3px;margin-left:2px}.more{font-size:11px;padding:9px 4px}.detail article{padding:13px}.detail h1{font-size:21px}.facts{grid-template-columns:1fr}.detail h2{font-size:16px}.content,td,th{font-size:13px;padding:10px}.foot{margin-top:10px}}@media(max-width:350px){.panel h2{font-size:10.5px}.list a{font-size:10.5px}.tile{font-size:10.5px}.menu a:first-child{display:none}}"""
CSS+=""".brand-logo{width:clamp(155px,22vw,255px);height:auto;border-radius:6px;display:block}.premium{background:linear-gradient(115deg,#102b46,#204d72);border:2px solid #f29b3a;padding:18px 20px;box-shadow:0 4px 14px #102b4622}.premium b{display:block;font-size:24px;margin-top:8px;letter-spacing:-.3px}.premium p{font-size:14px;max-width:700px}.ad-kicker{font-size:11px;color:#ffcf9a;font-weight:800;letter-spacing:.06em}.ad-points{font-size:12px;margin-top:10px;color:#f9e3c4;font-weight:600}.premium .cta{background:#ff9d32;color:#172c3b;padding:15px 21px;font-size:15px;box-shadow:0 3px 10px #0003}.premium .cta:hover{background:#ffd08a;text-decoration:none}.detail{max-width:1000px}.detail article{padding:20px}.detail .section{border-radius:7px}.detail h2{background:#183c5b;color:#fff;font-size:18px}.detail h1{font-size:30px;color:#112e48}.detail .meta-line{display:flex;flex-wrap:wrap;gap:8px;color:#526878;font-size:13px;margin-bottom:16px}.detail .fact-nav{display:flex;gap:8px;flex-wrap:wrap;margin:15px 0}.fact-nav a{background:#e9f2f8;padding:9px 12px;color:#123e62;border-radius:5px;font-weight:bold}.link-button{display:inline-block!important;background:#eaf5ff;padding:8px 12px;border-radius:5px;white-space:normal;text-decoration:none!important}.link-host{display:block;color:#63778a;font-size:11px;margin-top:4px}.link-count{color:#d9e6ef;font-size:13px;font-weight:normal;margin-left:8px}.official td:first-child{width:55%;font-weight:600}.official tr:nth-child(even){background:#f4f8fb}.action-strip{border:1px solid #bfd5e6;border-radius:7px;padding:14px;margin:14px 0;background:#f3f8fc}.action-strip a{display:inline-block;background:#153e60;color:white;padding:10px 14px;border-radius:5px;font-weight:bold;margin:5px 6px 0 0}.sync-tools{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#5b6e7d;margin:-8px 0 14px;gap:8px}.sync-tools a{color:#245f91;text-decoration:underline}.sync-tools button{border:1px solid #c8d6e0;background:white;padding:6px 10px;border-radius:6px;color:#254d69}@media(max-width:650px){.premium{flex-direction:column;align-items:stretch;padding:13px}.premium b{font-size:19px}.premium p{font-size:12px}.premium .cta{text-align:center;font-size:13px;padding:11px}.ad-points{font-size:10px}.detail article{padding:13px}.detail h1{font-size:23px}.detail .facts{grid-template-columns:1fr}.detail .section h2{font-size:16px}.official td{padding:9px 8px}.official td:first-child{width:50%}.sync-tools{flex-wrap:wrap}.menu{gap:4px}}"""
CSS+='''
@media(max-width:650px){
.featured{gap:5px;margin:8px 0 10px}
.tile{min-height:38px;padding:6px 7px;font-size:11px;line-height:1.2;display:flex;flex-direction:row;align-items:center;justify-content:flex-start;gap:5px}
.tile span{display:inline;font-size:13px;flex:none;margin:0}
}
@media(max-width:360px){.tile{font-size:10px;padding:5px;gap:3px}.tile span{font-size:11px}}
'''
def page(title,body,canon='/',desc='Government job notices, admit cards, results and official links.'):
    nav=''.join(f'<a href="/#{k}" data-cat="{k}">{l}</a>' for k,l in CATS.items() if k!='updates')
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} | ResultSaar</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{DOMAIN}{canon}"><link rel="icon" href="/favicon.svg"><style>{CSS}</style></head><body><header><div class="wrap head"><a class="brand" href="/"><img class="brand-logo" src="/logo.png" alt="ResultSaar by MeritSure" width="240" height="60"></a><div class="menu"><a href="/#archive">Archive</a><a href="https://meritsure.resultsaar.in/">MeritSure ↗</a></div></div></header><nav><div class="wrap nav"><a href="/" class="active">Home</a>{nav}</div></nav><main class="wrap">{body}</main><footer class="wrap foot">ResultSaar is an independent examination information portal, not a government website. Confirm dates and eligibility with the issuing authority before applying. <a href="https://meritsure.resultsaar.in/">MeritSure exam preparation</a> · <a href="/#archive">Archive</a></footer></body></html>'
PROMO='<aside class="promo premium"><div><span class="ad-kicker">MERITSURE · FREE EXAM PREPARATION</span><b>Don’t just fill forms — prepare to crack the exam with MeritSure.</b><p>Practice with mock tests, solved previous-year questions and bilingual study resources for SSC, Railway, Banking, UPSC and State exams.</p><div class="ad-points">✓ English + Hindi &nbsp; ✓ Exam-focused practice &nbsp; ✓ Free resources</div></div><a class="cta" href="https://meritsure.resultsaar.in/">Start preparing free →</a></aside>' 
def short(t):
    t=re.sub(r'\s+(?:Recruitment|Online Form)(?=\s|$)','',t,flags=re.I)
    t=re.sub(r'\s+Download\s+(?:Now|Here)$','',t,flags=re.I)
    return t
def row(r,now):
    badge=''
    if open_job(r,now) and (date.fromisoformat(r['lastDate'])-date.fromisoformat(now)).days<=7:badge=f'<span class="tag deadline">{date.fromisoformat(r["lastDate"]).strftime("%d %b")}</span>'
    elif r['evidence'] in ('reviewed','official_index') and r['publishedDate'] and (date.fromisoformat(now)-date.fromisoformat(r['publishedDate'])).days<=3:badge='<span class="tag">NEW</span>'
    return f'<li><a href="/p/{r["id"]}/" title="{e(r["title"])}">{e(short(r["title"]))}{badge}</a></li>'
def fmt(v):
    if isinstance(v,dict):return '<table>'+''.join(f'<tr><th>{e(k)}</th><td>{fmt(x)}</td></tr>' for k,x in v.items())+'</table>'
    if isinstance(v,list):
        if not v:return '<p class="muted">Not confirmed — see official notice.</p>'
        if all(isinstance(x,(list,tuple)) for x in v):return '<table>'+''.join('<tr>'+''.join(f'<td>{e(y)}</td>' for y in x)+'</tr>' for x in v)+'</table>'
        return '<ul>'+''.join(f'<li>{fmt(x)}</li>' for x in v)+'</ul>'
    return e(v) if v else '<span class="muted">Not confirmed — see official notice.</span>'
def section(h,v):return f'<section class="section"><h2>{h}</h2><div class="content">{fmt(v)}</div></section>'
def detail(r,now):
    title=r['title']; cat=r['category']
    links=r['links']
    preferred={'results':('result','merit','score','cutoff'),'admit_card':('admit','exam city'),'answer_key':('answer',),'latest_jobs':('apply','notification'),'admission':('apply','notification'),'syllabus':('syllabus',)}.get(cat,())
    def order(x):
        t=x['label'].casefold()
        return 2 if 'website' in t or not urlsplit(x['url']).path.strip('/') else 0 if any(t.startswith(p) for p in preferred) else 1
    links=sorted(links,key=order)
    label_ct=Counter(x['label'] for x in links)
    linkrows=''
    for x in links:
        label=x['label'];u=x['url'];host=urlsplit(u).hostname or ''
        path=urlsplit(u).path.rstrip('/').rsplit('/',1)[-1]
        # For multiple identical action labels, display hostname and destination identifier.
        detail_hint=host+(' · '+path[:80] if label_ct[label]>1 and path else '')
        linkrows+=f'<tr><td>{e(label)}<small class="link-host">{e(detail_hint)}</small></td><td><a class="link-button" href="{e(u)}" target="_blank" rel="noopener noreferrer">Open {e(label.split(" — ")[0].lower())} ↗</a></td></tr>'
    status='Official source reviewed' if r['evidence']=='reviewed' else 'Official authority listing' if r['evidence']=='official_index' else 'Official destinations listed; full details awaiting verification'
    disp=display_date(notice_date(r)); datelabel='Reported update' if r.get('reportedDate','')>r.get('publishedDate','') else 'Published'
    b=f'<div class="detail"><div class="crumb"><a href="/">Home</a> / <a href="/#{cat}">{CATS[cat]}</a></div><article><h1>{e(title)}</h1><div class="meta-line"><span>{e(r["board"])}</span><span>· {datelabel}: {disp}</span><span>· {e(status)}</span></div>'
    if r.get('noticeNumber'):b+=f'<p><strong>Advertisement:</strong> {e(r["noticeNumber"])}</p>'
    b+='<div class="fact-nav"><a href="#official-links">Important links ↓</a>'
    if cat=='latest_jobs':b+='<a href="#job-details">Dates, eligibility &amp; vacancies ↓</a>'
    b+='</div>'
    direct=[x for x in links if order(x)==0]
    if direct:
        b+='<div class="action-strip"><strong>Quick access</strong><div>'+''.join(f'<a href="{e(x["url"])}" target="_blank" rel="noopener noreferrer">{e(x["label"])} ↗</a>' for x in direct[:3])+'</div><a href="#official-links">View all official links ({len})</a></div>'.replace('{len}',str(len(links)))
    if cat=='latest_jobs':
        rf=r.get('reportedFacts') or {}
        def reported(key,official):
            if official:return official
            facts=rf.get(key)
            return {'Reported — verify with official notice':facts} if facts else None
        if rf:
            b+='<div class="note">Some facts are automatically reported by '+e(urlsplit(r.get('factReportSource','')).hostname or 'a secondary source')+'. They are not official verification. Check the official notice before applying.</div>'
        dates={}
        if r.get('startDate'):dates['Applications open']=display_date(r['startDate'])
        if r.get('lastDate'):dates['Last date']=display_date(r['lastDate'])
        if isinstance(r.get('importantDates'),dict):dates.update(r['importantDates'])
        b+='<div id="job-details" class="facts">'+section('Important dates',reported('dates', dates or r.get('importantDates')))+section('Application fee',reported('fee',r.get('fee')))+section('Age limit',reported('age',r.get('ageDetails') or r.get('age')))+section('Qualification',reported('qualification',r.get('qualificationDetails') or r.get('qualification')))+'</div>'
        b+=section('Vacancy details',reported('vacancies',r.get('vacancyBreakdown') or r.get('vacancies')))+section('Salary / pay scale',reported('salary',r.get('salary')))+section('Selection process',reported('selection',r.get('selection')))
        if r.get('dateConflict'):b+='<div class="note">Application dates require clarification by the authority. Check the latest notification.</div>'
    elif r.get('summary') and r['evidence']=='reviewed':b+=section('Notice information',r['summary'])
    b+=f'<section id="official-links" class="section official"><h2>Important official links <span class="link-count">{len(links)} destinations</span></h2><table><thead><tr><th>Document or service</th><th>Official link</th></tr></thead><tbody>{linkrows}</tbody></table></section><div class="note">Confirm dates, eligibility and all instructions directly with the issuing authority. Missing information is not guessed.</div>{PROMO}</article></div>'
    return page(title,b,f'/p/{r["id"]}/',title+' — official notice, dates, eligibility and links.')
def main():
    now=datetime.now(IST).date().isoformat()
    rows=all_records(now)
    rows.sort(key=lambda r:(notice_date(r),open_job(r,now),r['id']),reverse=True)
    buckets={k:[r for r in rows if r['category']==k and recent(r,now)] for k in CATS}
    # If a category is sparse, recent-to-older dated notices remain accessible via View all.
    def panel(k):
        a=buckets[k][:35]
        return f'<section class="panel"><h2>{ICONS[k]} {CATS[k]}</h2><ul class="list">'+(''.join(row(r,now) for r in a) if a else '<li class="muted" style="padding:10px">No dated recent notices. Browse archive.</li>')+f'</ul><a class="more" href="#{k}">View all →</a></section>'
    featured=[]
    for k in ('results','admit_card','latest_jobs','results','admit_card','latest_jobs'):
        candidate=next((r for r in buckets[k] if r['id'] not in {x['id'] for x in featured}),None)
        if candidate:featured.append(candidate)
    tiles=''.join(f'<a class="tile" href="/p/{r["id"]}/"><span>{ICONS[r["category"]]}</span>{e(short(r["title"]))}</a>' for r in featured)
    b=f'<div class="search"><span aria-hidden="true">⌕</span><input id="query" type="search" aria-label="Search notices" placeholder="Search jobs, admit cards, results…"></div>{PROMO}<div class="sync-tools"><span id="freshness">Checking last update…</span></div><div id="front"><div class="featured">{tiles}</div><div class="columns">'+''.join(panel(k) for k in ('results','admit_card','latest_jobs'))+'</div><div class="columns">'+''.join(panel(k) for k in ('answer_key','syllabus','admission'))+'</div></div><section id="matches" class="archive hidden"><h2 id="matchtitle">Search results</h2><p class="count" id="count"></p><ul id="matchlist" class="list"></ul><button id="next" type="button">Show more</button><p><a href="/">Back to homepage</a></p></section><div class="archive"><a href="#archive"><b>Browse three-year archive →</b></a><p class="muted">Search all dated and undated authority notices. Older notices are not presented as open applications.</p></div>'
    b+="""<script>
fetch('/sync_meta.json',{cache:'no-store'}).then(r=>r.json()).then(m=>{let s=document.querySelector('#freshness');s.textContent=m.lastSyncIST?'Last successful source check: '+m.lastSyncIST.replace('T',' ').replace('+05:30',' IST'):'Last successful source check not confirmed';}).catch(()=>{document.querySelector('#freshness').textContent='Update status unavailable'});
let records=[],limit=50,mode='',q=document.getElementById('query'),list=document.getElementById('matchlist'),front=document.getElementById('front'),matches=document.getElementById('matches'),next=document.getElementById('next');
async function load(){if(!records.length){let res=await fetch('/feed.json',{cache:'no-cache'});if(!res.ok)throw Error('Feed unavailable');records=await res.json()}}
async function show(reset=true){if(reset)limit=50;mode=location.hash.slice(1);let term=q.value.trim().toLowerCase();if(!mode&&!term){front.classList.remove('hidden');matches.classList.add('hidden');return}front.classList.add('hidden');matches.classList.remove('hidden');list.replaceChildren();document.getElementById('matchtitle').textContent=term?'Search results':(mode==='archive'?'Three-year archive':mode.replaceAll('_',' '));try{await load();let items=records.filter(r=>(!mode||mode==='archive'||r.c===mode)&&(!term||(r.t+' '+r.b).toLowerCase().includes(term)));document.getElementById('count').textContent=items.length+' notices';for(let r of items.slice(0,limit)){let li=document.createElement('li'),a=document.createElement('a');a.href='/p/'+r.i+'/';a.textContent=r.t+(r.d?' · '+r.d:' · date not confirmed');li.append(a);list.append(li)}next.hidden=items.length<=limit}catch(e){document.getElementById('count').textContent='Unable to load notices. Please retry.';next.hidden=true}}
q.addEventListener('input',()=>show());window.addEventListener('hashchange',()=>{q.value='';show();window.scrollTo(0,0)});next.addEventListener('click',()=>{limit+=50;show(false)});if(location.hash)show();
</script>"""
    (SITE/'index.html').write_text(page('Government Jobs, Results & Admit Cards',b),encoding='utf8')
    write(SITE/'feed.json',[{'i':r['id'],'t':r['title'],'b':r['board'],'c':r['category'],'d':notice_date(r)} for r in rows])
    write(SITE/'posts.json',{'posts':[r for r in rows if recent(r,now)]})
    write(SITE/'archive.json',[r for r in rows if not recent(r,now)])
    sitemap=[f'<url><loc>{DOMAIN}/</loc></url>']
    for r in rows:
        out=SITE/'p'/r['id'];out.mkdir(parents=True,exist_ok=True)
        (out/'index.html').write_text(detail(r,now),encoding='utf8')
        sitemap.append(f'<url><loc>{DOMAIN}/p/{r["id"]}/</loc></url>')
    # Existing obsolete pages must not keep publishing old copied HTML.
    valid={r['id'] for r in rows}
    for f in (SITE/'p').glob('*/index.html'):
        if f.parent.name not in valid:f.write_text(page('Notice archive','<div class="archive"><h1>Notice no longer in the current index</h1><a href="/#archive">Search the current archive</a></div>'),encoding='utf8')
    (SITE/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(sitemap)+'</urlset>',encoding='utf8')
    meta_path=SITE/'sync_meta.json';meta=json.loads(meta_path.read_text()) if meta_path.exists() else {}
    meta.update(contentRelease='RC20',asOf=now,totalPosts=len(rows),openCount=sum(open_job(r,now) for r in rows),recentCount=sum(recent(r,now) for r in rows),categories={k:len(v) for k,v in buckets.items()})
    write(meta_path,meta)
    print(json.dumps({k:meta[k] for k in ('contentRelease','totalPosts','openCount','recentCount','categories')},indent=2))
if __name__=='__main__':main()
