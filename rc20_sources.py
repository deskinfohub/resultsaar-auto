"""ResultSaar: bounded category/detail discovery of factual official links.
No source prose or HTML is published; no bypass of robots, 403 or challenges.
"""
import re, time, hashlib, datetime as dt, concurrent.futures
from urllib.parse import urlsplit, urljoin, urlunsplit, unquote
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'scripts'))
from engine import safe, clean, date, category, meaningful, board, IST, canon
from sync_rc9 import get, Tree, UA, rp
SOURCES = {
 'https://www.sarkariresult.com/': {'results':'result/','admit_card':'admitcard/','latest_jobs':'latestjob/','answer_key':'answerkey/','syllabus':'syllabus/','admission':'admission/'},
 'https://www.freejobalert.com/': {'latest_jobs':'STATE-GOVERNMENT-JOBS/'}
}
CATS=('results','admit_card','latest_jobs','answer_key','syllabus','admission')
# Preserve individual official link destinations; descriptive labels are built from
# factual action/region/post identifiers, not copied editorial prose.
ACTIONS=[('scorecard',r'score[ -]?card|marks|score'),('cutoff',r'cut[ -]?off'),('merit list',r'merit|shortlist|roll[ -]?number|provisional allotment|reserve list'),('result',r'result|selected candidates|selection list'),('admit card',r'admit|call letter|hall ticket'),('exam city',r'exam city|city intimation'),('answer key',r'answer key|response sheet'),('apply online',r'apply|registration|online form'),('notification',r'notification|advertisement|corrigendum|notice'),('syllabus',r'syllabus|exam pattern')]
REGIONS=['Ahmedabad','Ajmer','Bengaluru','Bangalore','Bhopal','Bhubaneswar','Bilaspur','Chandigarh','Chennai','Gorakhpur','Guwahati','Jammu','Kolkata','Malda','Mumbai','Muzaffarpur','Patna','Prayagraj','Allahabad','Ranchi','Secunderabad','Siliguri','Thiruvananthapuram','Delhi','North','South','East','West']
def label_for(label,url,cat=''):
    label=clean(label)
    p=urlsplit(url)
    path=unquote(p.path)
    context=label+' '+re.sub(r'[-_/]+',' ',path)
    action=next((name for name,pattern in ACTIONS if re.search(pattern,context,re.I)),None)
    if not action:
        if re.search(r'official website|authority|homepage',label,re.I) or not path.strip('/'):action='official website'
        elif '.pdf' in path.lower():action='official PDF'
        else:action={'results':'result portal','admit_card':'admit card portal','answer_key':'answer key portal','latest_jobs':'recruitment portal'}.get(cat,'official resource')
    qualifiers=[]
    for x in REGIONS:
        if re.search(r'\b'+re.escape(x)+r'\b',context,re.I):qualifiers.append(x)
    m=re.search(r'\b(?:scale|grade|tier|paper|phase|part|list|stage)\s*[-:]?\s*(?:III|II|IV|I|[1-9])\b',context,re.I)
    if m:qualifiers.append(m[0].title())
    if re.search(r'female|women',context,re.I):qualifiers.append('Female')
    elif re.search(r'\bmale\b',context,re.I):qualifiers.append('Male')
    if re.search(r'\b(?:final|mains|preliminary|prelims|interview)\b',context,re.I):
        qualifiers.append(re.search(r'\b(?:final|mains|preliminary|prelims|interview)\b',context,re.I)[0].title())
    # No inferred date or exam title; differentiate otherwise identical links in display.
    return action.capitalize()+(' — '+', '.join(dict.fromkeys(qualifiers)) if qualifiers else '')
def combine_links(*sets,cat=''):
    rows={}
    for group in sets:
        for x in group or []:
            if not isinstance(x,dict) or not safe(x.get('url')):continue
            u=x['url']; k=canon(u).rstrip('/')
            new={'label':label_for(x.get('label',''),u,cat),'url':u}
            old=rows.get(k)
            if not old or len(new['label'])>len(old['label']):rows[k]=new
    return list(rows.values())
def extract_date(tree,now):
    for n in tree.all('meta'):
        k=n.attrs.get('property',n.attrs.get('name','')).lower()
        if k in ('article:published_time','article:modified_time','datepublished','datemodified','date'):
            d=n.attrs.get('content','')[:10]
            if date(d) and d<=now:return d
    for n in tree.all('time'):
        d=n.attrs.get('datetime','')[:10]
        if date(d) and d<=now:return d
    # Only explicit published/updated dates, never exam/application dates.
    t=tree.text()
    m=re.search(r'(?:updated|published|post date|posted on)\s*[:|–-]?\s*((?:\d{1,2}\s+[A-Za-z]{3,9}\s+20\d{2})|(?:[A-Za-z]{3,9}\s+\d{1,2},?\s+20\d{2}))',t,re.I)
    d=date(m[1]) if m else ''
    return d if d and d<=now else ''
def parse_detail(html,url,cat_hint='',index_title='',index_date='',now=None):
    now=now or dt.datetime.now(IST).date().isoformat()
    tree=Tree(html).root
    title=next((h.text() for h in tree.all('h1') if len(h.text())>=10),index_title)
    title=re.sub(r'\s*(?:[-–|]\s*(?:check|download|apply|read|know|see)\b.*|\|\s*(?:freejobalert|sarkari result).*)$','',clean(title),flags=re.I)
    if len(title)<10 or not (meaningful(title) or cat_hint in CATS):return None
    cat=category(title)
    if cat not in CATS:cat=cat_hint if cat_hint in CATS else 'updates'
    roots=list(tree.all('article')) or list(tree.all('main')) or [tree]
    links=[]
    for root in roots:
        for a in root.all('a'):
            u=urljoin(url,a.attrs.get('href',''))
            if not safe(u):continue
            label=a.text(); row=a.parent
            while row and row.tag not in ('tr','li','p','div'):row=row.parent
            if row:
                text=row.text()
                if len(text)<220:label=text+' '+label
            if len(label)>400:label=a.text()
            if re.search(r'privacy|terms of use|social media|whatsapp|telegram|twitter|facebook',label,re.I):continue
            links.append(dict(label=label,url=u))
    links=combine_links(links,cat=cat)
    if not links:return None
    # Exclude articles containing only a general authority homepage, not notice-specific link.
    substantive=[x for x in links if urlsplit(x['url']).path.strip('/') or urlsplit(x['url']).query]
    if not substantive:return None
    primary=substantive[0]['url']
    d=extract_date(tree,now) or (index_date if date(index_date) and index_date<=now else '')
    return {'id':'discovery-'+hashlib.sha256(canon(url).encode()).hexdigest()[:20],
            'title':title[:250],'category':cat,'board':board(primary),'url':primary,'sourceUrl':primary,
            'evidence':'lead','publishedDate':'','reportedDate':d,'discoverySource':urlsplit(url).hostname,
            'links':links}
def discover_one(seed,paths,max_articles=42):
    host=urlsplit(seed).hostname
    def allowed(u):
        try:
            p=urlsplit(u);return p.scheme=='https' and p.hostname==host and not p.username and not p.password and p.port in (None,443)
        except ValueError:return False
    h={'url':seed,'status':'failed','candidates':0,'notices':0,'links':0,'articleErrors':0}
    out=[]; started=time.monotonic()
    try:
        robots,_=get(urljoin(seed,'robots.txt'),allowed,500000)
        robot=rp.RobotFileParser();robot.parse(robots.splitlines())
        delay=max(1,robot.crawl_delay(UA) or 0)
        if delay>15:raise ValueError('Source crawl delay exceeds hourly batch budget')
        def fetch(u):
            if not robot.can_fetch(UA,u):raise PermissionError('robots.txt disallows URL')
            time.sleep(delay)
            return get(u,allowed,5_000_000)
        # Access homepage first; if blocked, stop, never probe alternate paths.
        home,v=fetch(seed)
        if re.search(r'just a moment|verify you are human|access denied',home[:4000],re.I):raise PermissionError('Source denies automated access')
        listings=[('',home,v)]
        for cat,path in paths.items():
            if time.monotonic()-started>150:break
            u=urljoin(seed,path)
            if not robot.can_fetch(UA,u):continue
            try:
                s,v=fetch(u);listings.append((cat,s,v))
            except Exception as exc:
                if '403' in str(exc) or '429' in str(exc):raise
                h['articleErrors']+=1
        queues={cat:[] for cat in CATS}
        for hint,s,v in listings:
            for a in Tree(s).root.all('a'):
                u=canon(urljoin(v,a.attrs.get('href','')));t=a.text()
                if not allowed(u) or not robot.can_fetch(UA,u) or u.rstrip('/')==v.rstrip('/'):continue
                path=urlsplit(u).path
                if not re.search(r'/(?:articles/[^/]+|[^/]*(?:202[4-9]|recruitment|result|admit-card|answer-key|online-form)[^/]+)(?:/|$)',path,re.I):continue
                if not meaningful(t) and not re.search(r'get details|read more|click here',t,re.I):continue
                c=category(t)
                if c not in CATS:c=hint if hint in CATS else category(path.replace('-',' '))
                if c not in CATS:continue
                # Row date may be a listing date only when explicitly in first cell.
                parent=a.parent
                while parent and parent.tag!='tr':parent=parent.parent
                cells=list(parent.all('td')) if parent else []
                d=date(cells[0].text()) if cells else ''
                if u not in {x[0] for x in queues[c]}:queues[c].append((u,t,d))
        seen=set()
        while len(seen)<max_articles and time.monotonic()-started<175 and any(queues.values()):
            for c in CATS:
                if not queues[c] or len(seen)>=max_articles or time.monotonic()-started>=175:continue
                u,t,d=queues[c].pop(0)
                if u in seen:continue
                seen.add(u)
                try:
                    s,v=fetch(u)
                    if re.search(r'just a moment|verify you are human|access denied',s[:4000],re.I):raise PermissionError('Source denies automated access')
                    r=parse_detail(s,v,c,t,d)
                    if r:out.append(r)
                except Exception as exc:
                    h['articleErrors']+=1
                    if isinstance(exc,PermissionError) or '403' in str(exc) or '429' in str(exc):raise
        h.update(status='ok' if out else 'no_matching_links',candidates=len(seen),notices=len(out),links=sum(len(x['links']) for x in out))
    except Exception as exc:
        h.update(status='partial' if out else 'failed',error=str(exc)[:200],notices=len(out),links=sum(len(x['links']) for x in out))
    return out,h
def secondary():
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as p:
        results=list(p.map(lambda item:discover_one(*item),SOURCES.items()))
    return [r for rows,h in results for r in rows],[h for rows,h in results]
