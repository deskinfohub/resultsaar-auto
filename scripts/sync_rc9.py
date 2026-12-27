"""Bounded source checks; no third-party copy; no guessed deadlines."""
from engine import *
import argparse,concurrent.futures,urllib.request as ur,urllib.error,urllib.robotparser as rp,time
from html.parser import HTMLParser
UA='ResultSaarNoticeIndex/9.0 (+https://resultsaar.in/)'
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
 if up.urlsplit(u).hostname in ('www.ibps.in','ibps.in') and up.urlsplit(u).path.rstrip('/')=='/recruitment':
  for tr in tree.all('tr'):
   cells=[x.text() for x in tr.all('td')]
   if len(cells)<4:continue
   a,z=date(cells[-2]),date(cells[-1])
   if not a or not z or a>z:continue
   t=clean(' – '.join(cells[:2]))
   if not meaningful(t):continue
   links=[up.urljoin(u,x.attrs.get('href','')) for x in tr.all('a')]
   link=next((x for x in links if safe(x) and x!=u),u)
   r=record(t,u,b,'','official_index',source=u,category='latest_jobs',startDate=a,lastDate=z,checkedDate=today(),summary='Registration dates from the official IBPS listing.',linkLabel='Official recruitment listing')
   if safe(link) and link!=u:r['applyUrl']=link
   if r:out.append(r)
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
  if not meaningful(t):continue
  # A date on the link or in its table row is publication evidence, not a deadline.
  if not doclink(link) and not (d and up.urlsplit(link).hostname==up.urlsplit(u).hostname and len(up.urlsplit(link).path.strip('/'))>8):continue
  if not d:d=title_date(t)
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
  previous=merge(previous,fresh);write(DATA/'discovered.json',previous)
  meta={'lastAttemptIST':dt.datetime.now(IST).isoformat(timespec='minutes'),'sourceCandidates':health,'sourcesTracked':len(srcs),'successfulSources':sum(x['status']=='ok' for x in health)}
  old=read(SITE/'sync_meta.json',{})
  meta['lastSyncIST']=meta['lastAttemptIST'] if meta['successfulSources'] else old.get('lastSyncIST','')
 else:
  meta={'lastSyncIST':'','lastAttemptIST':'','sourcesTracked':len(srcs),'successfulSources':0,'sourceCandidates':[],'note':'Initial packaged snapshot; live automation not yet run on this release.'}
 m=publish(merge(base,previous,reviewed),meta,args.as_of)
 print(json.dumps({k:v for k,v in m.items() if k!='sourceCandidates'},indent=2))
if __name__=='__main__':main()
