"""ResultSaar RC19: compact original site, verified facts, stable routes."""
import json, re, html, sys
from pathlib import Path
from datetime import datetime, timedelta, timezone, date
from urllib.parse import urlsplit
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parent/'scripts'))
from engine import safe, date as official_date, category as infer_category, meaningful, write
from repair_rc13 import repair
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
def link_type(label,url):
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
        if isinstance(x,dict):add(link_type(clean(x.get('label')),clean(x.get('url'))),x.get('url'))
    if not links:return None
    r={'id':id,'title':title[:300],'board':clean(p.get('board'))[:80],'category':category,'publishedDate':d,'evidence':evidence if official else 'linked','links':links[:12]}
    if official:
        for k in ['url','sourceUrl','notificationUrl','applyUrl','candidateUrl','checkedDate','noticeNumber','startDate','lastDate','qualification','qualificationDetails','fee','age','ageDetails','salary','selection','vacancies','vacancyBreakdown','importantDates','dateConflict','applyMethod','applyType','sourceEvidence','verificationNote','summary']:
            if k in p and p[k] not in ('',None,[]):r[k]=p[k]
        r=repair(r,now)
        for k in ['startDate','lastDate']:
            if k in r:r[k]=parse(r[k])
    # No third-party article HTML, narrative, fees, age tables or inferred deadlines.
    return r
def all_records(now):
    rows={}
    for p in read(SITE/'posts.json')+read(SITE/'archive.json')+read(DATA/'legacy_index.json')+read(DATA/'discovered.json')+read(DATA/'reviewed.json'):
        r=normalize(p,now)
        if not r:continue
        old=rows.get(r['id'])
        if not old or {'linked':0,'accessed':1,'official_index':2,'reviewed':3}.get(r['evidence'],0)>={'linked':0,'accessed':1,'official_index':2,'reviewed':3}.get(old['evidence'],0):rows[r['id']]=r
    cutoff=str(date.fromisoformat(now).replace(year=date.fromisoformat(now).year-3))
    # Keep dated 3-year coverage and undated official links, which appear in archive only.
    return [r for r in rows.values() if not r['publishedDate'] or r['publishedDate']>=cutoff or r.get('lastDate','')>=now]
def display_date(d):
    if not d:return 'Not confirmed'
    try:return date.fromisoformat(d).strftime('%d %b %Y')
    except ValueError:return 'Not confirmed'
def open_job(r,now):
    return r['category']=='latest_jobs' and r['evidence'] in ('reviewed','official_index') and not r.get('dateConflict') and r.get('startDate','9999')<=now<=r.get('lastDate','')
def recent(r,now):
    if open_job(r,now):return True
    if not r['publishedDate']:return False
    if r['category']=='latest_jobs' and r.get('lastDate') and r['lastDate']<now:return False
    age=(date.fromisoformat(now)-date.fromisoformat(r['publishedDate'])).days
    return 0<=age<= (90 if r['category']=='latest_jobs' else 45)
CSS="""*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#f2f5f7;color:#13283c;font:15px Arial,Helvetica,sans-serif}a{color:inherit;text-decoration:none}a:hover{text-decoration:underline}button,input{font:inherit}button{cursor:pointer}header{background:#102b46;border-bottom:3px solid #ed8b30;color:white}.wrap{max-width:1180px;margin:auto;padding:0 16px}.head{display:flex;align-items:center;justify-content:space-between;min-height:70px}.brand{display:flex;gap:11px;align-items:center;font-size:25px;font-weight:800;letter-spacing:-.5px}.brand small{display:block;color:#c6d2dd;font-size:12px;font-weight:400;letter-spacing:0;margin-top:3px}.symbol{background:#e88b31;color:white;border-radius:12px;padding:8px;font-size:22px;line-height:1}.menu{display:flex;gap:10px;white-space:nowrap;font-size:13px}.menu a{padding:9px 12px;border:1px solid #637b90;border-radius:7px}nav{background:white;border-bottom:1px solid #dce2e7}.nav{display:flex;gap:8px;overflow:auto;scrollbar-width:none;padding-block:10px}.nav a{flex:none;border:1px solid #d1d8de;border-radius:22px;padding:7px 14px;font-weight:600;font-size:13px}.nav a:hover,.nav a.active{background:#102b46;color:white}.search{display:flex;background:white;border:1px solid #c6d1db;border-radius:8px;margin:16px 0;align-items:center;padding:0 12px;gap:9px}.search input{border:0;outline:0;background:transparent;width:100%;padding:13px 0;min-width:0}.promo{background:linear-gradient(112deg,#122e4a,#1b4267);border:1px solid #f39a38;border-radius:10px;padding:13px 15px;color:white;display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 16px}.promo b{font-size:17px}.promo p{font-size:12px;color:#dce9f1;margin:5px 0 0;line-height:1.4}.cta{background:#e9781d;color:white;padding:10px 13px;border-radius:6px;font-size:13px;font-weight:bold;white-space:nowrap}.featured{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-bottom:16px}.tile{min-height:83px;border-radius:9px;padding:13px;color:white;font-size:15px;font-weight:700;display:flex;flex-direction:column;justify-content:center;box-shadow:0 2px 6px #16304919;overflow-wrap:anywhere}.tile span{display:block;font-size:25px;margin-bottom:6px}.tile:nth-child(6n+1){background:#168b9e}.tile:nth-child(6n+2){background:#5145a0}.tile:nth-child(6n+3){background:#ce6718}.tile:nth-child(6n+4){background:#18865e}.tile:nth-child(6n+5){background:#54748e}.tile:nth-child(6n+6){background:#9c6708}.columns{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px;align-items:start;margin-bottom:16px}.panel{background:white;border:1px solid #cfd9e1;border-radius:9px;overflow:hidden;box-shadow:0 2px 5px #2033460d}.panel h2{background:#102b46;color:white;font-size:17px;margin:0;padding:13px 12px}.list{margin:0;padding:0;list-style:none}.list li{border-bottom:1px solid #e1e6ea}.list a{display:block;font-size:14px;line-height:1.4;padding:11px 12px;overflow-wrap:anywhere}.list a:hover{background:#e9f3fb;text-decoration:none;color:#19598b}.tag{display:inline-block;font-size:9px;background:#a52c36;color:white;padding:2px 4px;border-radius:3px;font-weight:700;margin-left:5px;white-space:nowrap}.tag.deadline{background:#96510d}.more{display:block;text-align:center;padding:12px;font-size:13px;font-weight:bold;color:#245581}.muted{color:#60778a;font-size:13px;line-height:1.5}.foot{border-top:1px solid #cfd9e1;margin-top:20px;padding:22px 0;color:#526878;font-size:12px;line-height:1.7}.foot a{text-decoration:underline}.detail{max-width:900px;margin:18px auto}.detail article{background:white;border:1px solid #d4dee6;border-radius:12px;padding:22px}.crumb{font-size:13px;margin-bottom:13px;color:#516d81}.detail h1{font-size:28px;line-height:1.2;margin:0 0 10px}.detail h2{font-size:17px;color:#163d60;margin:0;padding:12px 14px;background:#eef4f8;border-bottom:1px solid #d5e1ea}.detail .section{border:1px solid #d5e1ea;border-radius:8px;overflow:hidden;margin:15px 0}.facts{display:grid;grid-template-columns:1fr 1fr;gap:12px}.facts .section{margin:0}.content{padding:13px;line-height:1.6;overflow-wrap:anywhere}.content p{margin:0 0 8px}.content ul{margin:0;padding-left:18px}table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:10px 12px;border-bottom:1px solid #e0e7ed;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#f5f8fa;color:#264b68}.official a{color:#145a8c;font-weight:bold;text-decoration:underline}.note{background:#fff7e8;border-left:3px solid #e7952d;padding:11px;font-size:13px;line-height:1.5;margin:12px 0}.archive{background:white;padding:15px;border-radius:9px;margin-bottom:16px}.archive h2{margin:0 0 10px;font-size:18px}.hidden{display:none!important}.count{font-size:12px;color:#63798c}#matches .list a{font-size:15px}@media(max-width:650px){.wrap{padding-inline:10px}.head{min-height:61px}.brand{font-size:21px}.brand small{font-size:10px}.symbol{font-size:18px;padding:7px}.menu{font-size:12px}.menu a{padding:7px}.nav{padding-block:8px;gap:6px}.nav a{font-size:12px;padding:6px 10px}.search{margin:11px 0}.search input{font-size:13px;padding:11px 0}.promo{padding:10px;margin-bottom:11px}.promo b{font-size:13px}.promo p{font-size:10px}.cta{font-size:11px;padding:9px}.featured{gap:7px;margin-bottom:11px}.tile{padding:9px;font-size:11.5px;min-height:64px;line-height:1.3}.tile span{font-size:19px;margin-bottom:4px}.columns{gap:7px;margin-bottom:11px}.panel h2{font-size:12px;padding:10px 6px;white-space:nowrap}.list a{font-size:11.5px;padding:9px 6px;line-height:1.35}.tag{font-size:8px;padding:1px 3px;margin-left:2px}.more{font-size:11px;padding:9px 4px}.detail article{padding:13px}.detail h1{font-size:21px}.facts{grid-template-columns:1fr}.detail h2{font-size:16px}.content,td,th{font-size:13px;padding:10px}.foot{margin-top:10px}}@media(max-width:350px){.panel h2{font-size:10.5px}.list a{font-size:10.5px}.tile{font-size:10.5px}.menu a:first-child{display:none}}"""
def page(title,body,canon='/',desc='Government job notices, admit cards, results and official links.'):
    nav=''.join(f'<a href="/#{k}" data-cat="{k}">{l}</a>' for k,l in CATS.items() if k!='updates')
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} | ResultSaar</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{DOMAIN}{canon}"><link rel="icon" href="/favicon.svg"><style>{CSS}</style></head><body><header><div class="wrap head"><a class="brand" href="/"><span class="symbol">✓</span><span>ResultSaar<small>Verified Sarkari Jobs &amp; Updates</small></span></a><div class="menu"><a href="/#archive">Archive</a><a href="https://meritsure.resultsaar.in/">MeritSure ↗</a></div></div></header><nav><div class="wrap nav"><a href="/" class="active">Home</a>{nav}</div></nav><main class="wrap">{body}</main><footer class="wrap foot">ResultSaar is an independent examination information portal, not a government website. Confirm dates and eligibility with the issuing authority before applying. <a href="https://meritsure.resultsaar.in/">MeritSure exam preparation</a> · <a href="/#archive">Archive</a></footer></body></html>'
PROMO='<aside class="promo"><div><b>Prepare for your exam with MeritSure</b><p>Mock tests, previous-year questions and bilingual study resources.</p></div><a class="cta" href="https://meritsure.resultsaar.in/">Explore free resources →</a></aside>'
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
    title=r['title']; linkrows=''.join(f'<tr><td>{e(x["label"])}</td><td><a href="{e(x["url"])}" target="_blank" rel="noopener noreferrer">Open official link ↗</a></td></tr>' for x in r['links'])
    status='Official source reviewed' if r['evidence']=='reviewed' else 'Official authority listing' if r['evidence']=='official_index' else 'Official link available; details not independently confirmed'
    b=f'<div class="detail"><div class="crumb"><a href="/">Home</a> / <a href="/#{r["category"]}">{CATS[r["category"]]}</a></div><article><h1>{e(title)}</h1><p class="muted">{e(r["board"])} · Published: {display_date(r["publishedDate"])} · {e(status)}</p>'
    if r.get('noticeNumber'):b+=f'<p>Notice number: {e(r["noticeNumber"])}</p>'
    if r['category']=='latest_jobs':
        dates={}
        if r.get('startDate'):dates['Applications open']=display_date(r['startDate'])
        if r.get('lastDate'):dates['Last date']=display_date(r['lastDate'])
        b+='<div class="facts">'+section('Important dates',dates or r.get('importantDates'))+section('Application fee',r.get('fee'))+section('Age limit',r.get('ageDetails') or r.get('age'))+section('Qualification',r.get('qualificationDetails') or r.get('qualification'))+'</div>'
        b+=section('Vacancy details',r.get('vacancyBreakdown') or r.get('vacancies'))+section('Salary / pay scale',r.get('salary'))+section('Selection process',r.get('selection'))
        if r.get('dateConflict'):b+='<div class="note">Application dates require clarification by the authority. Check the latest notification.</div>'
    else:
        b+=section('Notice information',r.get('summary') if r['evidence']=='reviewed' else None)
    b+=f'<section class="section official"><h2>Important official links</h2><table>{linkrows}</table></section><div class="note">Always check the official document for complete, current instructions. Unverified fields are not filled with estimated information.</div>{PROMO}</article></div>'
    return page(title,b,f'/p/{r["id"]}/',title+' — official notice, dates, eligibility and links.')
def main():
    now=datetime.now(IST).date().isoformat()
    rows=all_records(now)
    rows.sort(key=lambda r:(open_job(r,now),r['publishedDate'],r['id']),reverse=True)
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
    b=f'<div class="search"><span aria-hidden="true">⌕</span><input id="query" type="search" aria-label="Search notices" placeholder="Search jobs, admit cards, results…"></div>{PROMO}<div id="front"><div class="featured">{tiles}</div><div class="columns">'+''.join(panel(k) for k in ('results','admit_card','latest_jobs'))+'</div><div class="columns">'+''.join(panel(k) for k in ('answer_key','syllabus','admission'))+'</div></div><section id="matches" class="archive hidden"><h2 id="matchtitle">Search results</h2><p class="count" id="count"></p><ul id="matchlist" class="list"></ul><button id="next" type="button">Show more</button><p><a href="/">Back to homepage</a></p></section><div class="archive"><a href="#archive"><b>Browse three-year archive →</b></a><p class="muted">Search all dated and undated authority notices. Older notices are not presented as open applications.</p></div>'
    b+="""<script>
let records=[],limit=50,mode='',q=document.getElementById('query'),list=document.getElementById('matchlist'),front=document.getElementById('front'),matches=document.getElementById('matches'),next=document.getElementById('next');
async function load(){if(!records.length){let res=await fetch('/feed.json',{cache:'no-cache'});if(!res.ok)throw Error('Feed unavailable');records=await res.json()}}
async function show(reset=true){if(reset)limit=50;mode=location.hash.slice(1);let term=q.value.trim().toLowerCase();if(!mode&&!term){front.classList.remove('hidden');matches.classList.add('hidden');return}front.classList.add('hidden');matches.classList.remove('hidden');list.replaceChildren();document.getElementById('matchtitle').textContent=term?'Search results':(mode==='archive'?'Three-year archive':mode.replaceAll('_',' '));try{await load();let items=records.filter(r=>(!mode||mode==='archive'||r.c===mode)&&(!term||(r.t+' '+r.b).toLowerCase().includes(term)));document.getElementById('count').textContent=items.length+' notices';for(let r of items.slice(0,limit)){let li=document.createElement('li'),a=document.createElement('a');a.href='/p/'+r.i+'/';a.textContent=r.t+(r.d?' · '+r.d:' · date not confirmed');li.append(a);list.append(li)}next.hidden=items.length<=limit}catch(e){document.getElementById('count').textContent='Unable to load notices. Please retry.';next.hidden=true}}
q.addEventListener('input',()=>show());window.addEventListener('hashchange',()=>{q.value='';show();window.scrollTo(0,0)});next.addEventListener('click',()=>{limit+=50;show(false)});if(location.hash)show();
</script>"""
    (SITE/'index.html').write_text(page('Government Jobs, Results & Admit Cards',b),encoding='utf8')
    write(SITE/'feed.json',[{'i':r['id'],'t':r['title'],'b':r['board'],'c':r['category'],'d':r['publishedDate']} for r in rows])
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
    meta.update(contentRelease='RC19',asOf=now,totalPosts=len(rows),openCount=sum(open_job(r,now) for r in rows),recentCount=sum(recent(r,now) for r in rows),categories={k:len(v) for k,v in buckets.items()})
    write(meta_path,meta)
    print(json.dumps({k:meta[k] for k in ('contentRelease','totalPosts','openCount','recentCount','categories')},indent=2))
if __name__=='__main__':main()
