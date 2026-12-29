"""Bounded source checks; no third-party copy; no guessed deadlines."""
from engine import *
import argparse,concurrent.futures,urllib.request as ur,urllib.error,urllib.robotparser as rp,time
from html.parser import HTMLParser
UA='ResultSaarNoticeIndex/18.0 (+https://resultsaar.in/)'
class Node:
 def __init__(self,tag='',attrs=(),parent=None):self.tag=tag;self.attrs=dict(attrs);self.parent=parent;self.children=[]
 def text(self):return clean(' '.join(x.text() if isinstance(x,Node) else x for x in self.children))
 def all(self,tag):
  for x in self.children:
   if isinstance(x,Node):
    if x.tag==tag:yield x
    yield from x.all(tag)
class Tree(HTMLParser):
 VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
 def __init__(self,s):super().__init__(convert_charrefs=True);self.root=Node();self.node=self.root;self.feed(s);self.close()
 def handle_starttag(self,t,a):
  if t in ('tr','td','th','li','p','a') and self.node.tag==t:self.node=self.node.parent
  n=Node(t,a,self.node);self.node.children.append(n)
  if t not in self.VOID:self.node=n
 def handle_startendtag(self,t,a):self.handle_starttag(t,a);self.handle_endtag(t)
 def handle_endtag(self,t):
  n=self.node
  while n.parent:
   if n.tag==t:self.node=n.parent;return
   n=n.parent
 def handle_data(self,s):
  if self.node.tag not in ('script','style'):self.node.children.append(s)
class Redirect(ur.HTTPRedirectHandler):
 def __init__(self,allowed):self.allowed=allowed
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  if not self.allowed(newurl):raise ValueError('Redirect outside approved hosts')
  return super().redirect_request(req,fp,code,msg,headers,newurl)
def get(u,allowed=safe,limit=3_000_000):
 if not allowed(u):raise ValueError('Unapproved URL')
 op=ur.build_opener(Redirect(allowed))
 with op.open(ur.Request(u,headers={'User-Agent':UA,'Accept':'text/html,application/xhtml+xml,*/*;q=0.5'}),timeout=10) as f:
  b=f.read(limit+1)
  if len(b)>limit:raise ValueError('Response exceeds limit')
  return b.decode(f.headers.get_content_charset() or 'utf8','replace'),f.url
def parse_page(s,u,b):
 tree=Tree(s).root;out=[];seen=set()
 # Explicit registration windows, in a named official IBPS table only.
 if up.urlsplit(u).hostname in ('www.ibps.in','ibps.in') and up.urlsplit(u).path.rstrip('/') in ('/recruitment','/index.php/recruitment'):
  for tr in tree.all('tr'):
   cells=[x.text() for x in tr.all('td')]
   if len(cells)<4:continue
   a,z=date(cells[-2]),date(cells[-1])
   if not a or not z or a>z:continue
   t=clean(' – '.join(cells[:2]))
   if not meaningful(t):continue
   links=[up.urljoin(u,x.attrs.get('href','')) for x in tr.all('a')]
   link=next((x for x in links if safe(x) and x!=u),u)
   r=record(t,'https://www.ibps.in/recruitment/',b,'','official_index',source=u,category='latest_jobs',startDate=a,lastDate=z,checkedDate=today(),summary='Registration dates from the official IBPS listing.',linkLabel='Official recruitment listing')
   if safe(link) and link!=u:r['applyUrl']=link
   if r:out.append(r)
 # IIM Trichy publishes a sequence of recruitment headings with explicitly labelled
 # advertisement/open/close dates and document links. Do not mix adjacent vacancies.
 if up.urlsplit(u).hostname in ('www.iimtrichy.ac.in','iimtrichy.ac.in') and 'careers-non-teaching' in up.urlsplit(u).path:
  sections=[];current=None
  def walk(n):
   nonlocal current
   for x in n.children:
    if not isinstance(x,Node):
     if current is not None:current[1].append(x)
     continue
    if x.tag in ('h1','h2','h3','h4'):
     current=[x.text(),[],[]];sections.append(current)
    elif x.tag=='a' and current is not None:
     current[2].append((x.text(),up.urljoin(u,x.attrs.get('href',''))));current[1].append(x.text())
    else:walk(x)
  walk(tree)
  def field(text,label):
   m=re.search(label+r'\s*:\s*([A-Za-z]+\s+\d{1,2}(?:st|nd|rd|th)?[,]?\s+202[0-9]|'+D+r')',text,re.I)
   return date(m[1]) if m else ''
  for title,parts,links in sections:
   if not meaningful(title) or re.search(r'archive|result|selection|interview',title,re.I):continue
   tx=clean(' '.join(parts));posted=field(tx,'Date of advertisement');start=field(tx,'Opening date for online application');end=field(tx,'Closing date for submission of online application')
   notice=next((v for label,v in links if safe(v) and doclink(v) and not re.search('result|selection',label,re.I)), '')
   apply=next((v for label,v in links if safe(v) and re.search('apply online',label,re.I)), '')
   if not (notice and posted and start and end and start<=end):continue
   r=record(title,notice,b,posted,'official_index',source=u,category='latest_jobs',startDate=start,lastDate=end,checkedDate=today(),notificationUrl=notice,summary='Advertisement and application dates from the official institute recruitment page.')
   if r:
    if apply:r['applyUrl']=apply
    if r['id'] not in seen:seen.add(r['id']);out.append(r)
 # RCF publishes job-specific tables under a heading, with generic link labels.
 if up.urlsplit(u).hostname in ('rcfltd.com','www.rcfltd.com'):
  def blocks(node):
   for x in node.children:
    if isinstance(x,Node):
     if x.tag in ('h2','h3','h4','h5','h6','table'):yield x
     else:yield from blocks(x)
  heading='';start='';end='';apply='';notice=''
  def emit():
   if not (heading and start and end and start<=end and notice and meaningful(heading)):return
   r=record(heading,notice,b,'','official_index',source=u,category='latest_jobs',startDate=start,lastDate=end,checkedDate=today(),notificationUrl=notice,summary='Registration window and notice link from the RCF recruitment page.')
   if r:
    if apply:r['applyUrl']=apply
    if r['id'] not in seen:seen.add(r['id']);out.append(r)
  def first_date(t):
   m=re.search(D,t,re.I);return date(m[0]) if m else ''
  for x in blocks(tree):
   if x.tag!='table':
    emit();heading=x.text();start=end=apply=notice='';continue
   for tr in x.all('tr'):
    cells=list(tr.all('td'))
    if len(cells)<2:continue
    label=cells[0].text().casefold();value=cells[1].text()
    if 'commencement' in label and 'registration' in label:start=first_date(value)
    elif 'last date' in label and 'registration' in label:end=first_date(value)
    elif 'apply online' in label or 'download advertisement' in label or 'download detailed advertisement' in label or 'download revised detailed advertisement' in label:
     href=next((up.urljoin(u,a.attrs.get('href','')) for a in cells[1].all('a') if safe(up.urljoin(u,a.attrs.get('href','')))), '')
     if 'apply online' in label and href:apply=href
     elif doclink(href):notice=href
  emit()
 for a in tree.all('a'):
  link=up.urljoin(u,a.attrs.get('href',''));t=a.text()
  if not safe(link) or link.rstrip('/')==u.rstrip('/'):continue
  # Generic PDF labels often reside in dated notice rows; use the specific subject cell.
  row=a.parent
  while row and row.tag!='tr':row=row.parent
  d=title_date(t)
  if row:
   cells=[x.text() for x in row.all('td')]
   dates=[date(x) for x in cells if date(x)]
   if len(dates)==1:d=dates[0]
   if not meaningful(t) or t.lower() in ('important notice','advertisement','view advertisement','view notice'):
    choices=[x for x in cells if meaningful(x)]
    if choices:t=max(choices,key=len)
  # For notice cards with a labelled publication date, keep the exact enclosing subject.
  if not d or not meaningful(t):
   n=a.parent
   for _ in range(4):
    if not n:break
    if n.tag in ('li','p','div','article') and len(list(n.all('a')))==1:
     tx=n.text()
     m=re.search(r'(?:^|\s)(?:Date|Posted on|Published on|Upload date)\s*[:–-]\s*('+D+r')',tx,re.I)
     if m:
      subject=clean(re.sub(r'(?:Date|Posted on|Published on|Upload date)\s*[:–-]\s*'+D,'',tx,flags=re.I))
      subject=clean(re.sub(r'\b(?:View|Download|Read More|Click Here|More\.\.)\s*$','',subject,flags=re.I))
      if 17<=len(subject)<=350 and meaningful(subject):
       d=d or date(m[1]);t=t if meaningful(t) else subject;break
    n=n.parent
  # NTA often labels its official PDF anchors Read More. Recover only a single
  # contextual notice subject, never a date inferred from a filename.
  if not meaningful(t) and up.urlsplit(link).hostname in ('nta.ac.in','www.nta.ac.in') and '/download/notice/' in up.urlsplit(link).path.lower():
   n=a.parent
   for _ in range(5):
    if not n:break
    if n.tag in ('li','p','div') and len(list(n.all('a')))==1:
     subject=clean(re.sub(r'\b(?:Read More|Download|View PDF)\s*$','',n.text(),flags=re.I))
     if 17<=len(subject)<=350 and meaningful(subject):t=subject;break
    n=n.parent
  if not meaningful(t):continue
  # A date on the link or in its table row is publication evidence, not a deadline.
  if not doclink(link) and not (d and up.urlsplit(link).hostname==up.urlsplit(u).hostname and len(up.urlsplit(link).path.strip('/'))>8):continue
  if not d:
   d=title_date(t)
   if not d and re.match(r'^(?:Detailed advertisement|Advertisement|Advt\.?(?: No\.?)?)',t,re.I) and category(t)=='latest_jobs':
    m=re.search(r'\bdated\s*[:–-]?\s*('+D+r')',t,re.I)
    if m:d=date(m[1])
  r=record(t,link,board(link,b),d,'official_index' if d else 'lead',source=u,checkedDate=today())
  if r and r['id'] not in seen:seen.add(r['id']);out.append(r)
 return out
def check(src):
 u,b=src['url'],src['board']
 try:
  s,v=get(u);rows=parse_page(s,v,b)
  return rows,dict(url=u,board=b,status='ok' if rows else 'no_matching_links',candidates=len(rows))
 except Exception as e:return [],dict(url=u,board=b,status='failed',error=str(e)[:180],candidates=0)
def secondary():
 # Competitor pages are only link discovery: no third-party dates, prose or titles become public.
 # Crawl at most six pages per domain; stop if robots cannot be retrieved or disallows.
 found=[];health=[]
 for seed in ('https://www.sarkariresult.com/','https://www.freejobalert.com/'):
  host=up.urlsplit(seed).hostname
  def allowed(x):return up.urlsplit(x).scheme=='https' and up.urlsplit(x).hostname==host
  try:
   robots,_=get(seed+'robots.txt',allowed,200000)
   robot=rp.RobotFileParser();robot.parse(robots.splitlines())
   pending=[seed];seen=set();official=[]
   while pending and len(seen)<6:
    u=pending.pop(0)
    if u in seen or not robot.can_fetch(UA,u):continue
    seen.add(u);time.sleep(max(1,robot.crawl_delay(UA) or 0))
    s,v=get(u,allowed);tree=Tree(s).root
    for a in tree.all('a'):
     link=up.urljoin(v,a.attrs.get('href',''))
     if doclink(link):official.append(link)
     elif allowed(link) and re.search('job|recruit|result|admit|answer|202[67]',up.urlsplit(link).path,re.I) and len(pending)<30:pending.append(link)
   # Fetch official HTML only. Generic PDFs discovered here are not published without official title/context.
   for u in list(dict.fromkeys(official))[:10]:
    try:
     if '.pdf' in up.urlsplit(u).path.lower():
      # Confirm a real PDF, not an HTML error or a third-party description.
      with ur.build_opener(Redirect(safe)).open(ur.Request(u,headers={'User-Agent':UA,'Range':'bytes=0-1023'}),timeout=10) as f:
       data=f.read(1024);v=f.url
      if data.startswith(b'%PDF-'):
       name=up.unquote(up.urlsplit(v).path.rsplit('/',1)[-1]).split('.pdf')[0]
       name=clean(re.sub(r'[_-]+',' ',name))
       if meaningful(name):
        r=record('Official PDF – '+name,v,board(v),'','accessed',category='updates',source=v,summary='PDF signature checked after secondary discovery. Label is derived from the official filename, not a verified notice title.')
        if r:found.append(r)
     else:
      s,v=get(u);found+=parse_page(s,v,board(v))
    except Exception:pass
   health.append(dict(url=seed,status='discovery_only',candidates=len(official)))
  except Exception as e:health.append(dict(url=seed,status='failed',error=str(e)[:180],candidates=0))
 return found,health
def cycle_url(u):
 if not u:return ''
 p=up.urlsplit(u);return (p.hostname or '').lower()+re.sub(r'/index\.php$','',p.path.rstrip('/'),flags=re.I).rstrip('/')
def reconcile_cycles(fresh,existing):
 byid={x['id']:x for x in existing}
 def doc_key(u):
  p=up.urlsplit(u);return (p.hostname or '').removeprefix('www.').lower(),up.unquote(p.path),p.query
 bydoc={doc_key(x['url']):x for x in existing if doclink(x['url'])}

 byapp={(cycle_url(x.get('applyUrl','')),x.get('startDate')):x for x in existing if x.get('applyUrl') and x.get('startDate')}
 out=[]
 for r in fresh:
  r=dict(r)
  if doclink(r['url']) and doc_key(r['url']) in bydoc:r['id']=bydoc[doc_key(r['url'])]['id']
  if r['category']=='latest_jobs' and r.get('startDate'):
   match=byapp.get((cycle_url(r.get('applyUrl','')),r['startDate'])) if r.get('applyUrl') else None
   old=match or byid.get(r['id'])
   if old and old.get('startDate') and old['startDate']!=r['startDate']:
    # An identical generic IBPS title can reappear in a later recruitment cycle.
    r['id']=hashlib.sha256((r['id']+'|'+r['startDate']).encode()).hexdigest()[:20]
   elif old and old.get('startDate')==r.get('startDate'):
    r['id']=old['id']
    if old['evidence']=='reviewed':
     # Never replace detailed review with a thin index. If a new registration window
     # disagrees, retain the original evidence and surface the conflict for verification.
     merged=dict(old)
     if r.get('lastDate') and r['lastDate']!=old.get('lastDate'):
      merged['dateConflict']=True
      merged['summary']='The official source lists a different closing date ('+r['lastDate']+'). Confirm the latest deadline before applying.'
      merged['checkedDate']=r.get('checkedDate',old.get('checkedDate',''))
     r=merged
  out.append(r)
 return out
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--offline',action='store_true');ap.add_argument('--as-of');ap.add_argument('--skip-secondary',action='store_true');args=ap.parse_args()
 base=read(DATA/'legacy_index.json',[]);reviewed=read(DATA/'reviewed.json',[]);previous=read(DATA/'discovered.json',[])
 srcs=read(DATA/'sources.json',[]);health=[];fresh=[]
 if not args.offline:
  with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
   for new,h in ex.map(check,srcs):fresh+=new;health.append(h);print(h['status'],h['url'],h['candidates'],flush=True)
  if not args.skip_secondary:
   new,h=secondary();fresh+=new;health+=h
  # Failed checks do not erase previous data. Do not claim automatic sync succeeded if all sources failed.
  existing=read(SITE/'posts.json',[])+read(SITE/'archive.json',[])
  fresh=reconcile_cycles(fresh,merge(previous,existing,reviewed))
  # Persist conflict flags on matching reviewed rows, keeping other verified details.
  reviewed=merge(reviewed,[r for r in fresh if r.get('evidence')=='reviewed'])
  write(DATA/'reviewed.json',reviewed)
  previous=merge(previous,fresh);write(DATA/'discovered.json',previous)
  before={x['id'] for x in existing};new_public=[r for r in fresh if r['id'] not in before and r['evidence'] in ('reviewed','official_index') and (r.get('publishedDate') or r.get('startDate'))]
  meta={'newOfficialRecords':len({r['id'] for r in new_public}),'lastAttemptIST':dt.datetime.now(IST).isoformat(timespec='minutes'),'sourceCandidates':health,'sourcesTracked':len(srcs),'successfulSources':sum(x['status']=='ok' for x in health)}
  old=read(SITE/'sync_meta.json',{})
  meta['lastSyncIST']=meta['lastAttemptIST'] if meta['successfulSources'] else old.get('lastSyncIST','')
 else:
  meta=read(SITE/'sync_meta.json',{}) or {'lastSyncIST':'','lastAttemptIST':'','sourcesTracked':len(srcs),'successfulSources':0,'sourceCandidates':[],'note':'No completed automated check.'}
 existing=read(SITE/'posts.json',[])+read(SITE/'archive.json',[])
 m=publish(merge(existing,base,previous,reviewed),meta,args.as_of)
 print(json.dumps({k:v for k,v in m.items() if k!='sourceCandidates'},indent=2))
if __name__=='__main__':main()
