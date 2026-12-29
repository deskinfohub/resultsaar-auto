"""ResultSaar RC9: conservative, provenance-preserving static feed engine."""
import json,re,hashlib,datetime as dt,os,html,urllib.parse as up
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/'site'; DATA=ROOT/'data'
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
def today():return dt.datetime.now(IST).date().isoformat()
def read(p,default=None):
 try:return json.loads(p.read_text(encoding='utf-8-sig'))
 except FileNotFoundError:return default
def write(p,d):
 p.parent.mkdir(parents=True,exist_ok=True)
 t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')),encoding='utf8');os.replace(t,p)
def clean(t):return re.sub(r'\s+',' ',str(t or '')).strip()
def safe(u):
 try:
  p=up.urlsplit(u); h=(p.hostname or '').lower().removeprefix('www.')
  return p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and (h.endswith(('.gov.in','.nic.in','.ac.in','.res.in')) or any(h==x or h.endswith('.'+x) for x in ('ibps.in','sbi.co.in','sbi.bank.in','bank.sbi','rbi.org.in','rrcer.org','rrc-wr.com','sscnwr.org','uiic.co.in','rcfltd.com','bankofmaharashtra.in','bankofmaharashtra.bank.in','canarabank.bank.in','aiimspatna.edu.in','nabard.org','indiapostpaymentsbank.com','ippbonline.bank.in')))
 except (ValueError,TypeError):return False
def canon(u):return up.urlunsplit(up.urlsplit(u)._replace(fragment=''))
def date(s):
 s=clean(s).replace('–','-');s=re.sub(r'(?<=\d)(?:st|nd|rd|th|[ˢⁿʳᵗ][ᵗᵈʰ]?)\b','',s,flags=re.I);s=s.replace(',',' ');s=clean(s)
 for f in ('%Y-%m-%d','%d-%m-%Y','%d/%m/%Y','%d.%m.%Y','%d %b %Y','%d %B %Y','%d %b %y','%d-%b-%Y','%d-%b-%y','%b/%d/%Y','%B %d %Y','%b %d %Y','%d.%m.%y'):
  try:
   d=dt.datetime.strptime(s,f).date()
   if 2000<=d.year<=2100:return d.isoformat()
  except ValueError:pass
 return ''
D=r'(?:\d{4}-\d{2}-\d{2}|\d{1,2}[-/.]\d{1,2}[-/.]20\d{2}|\d{1,2}[- ](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[- ,]+(?:20\d{2}|\d{2}))'
def title_date(t):
 # Leading date in official index or explicit upload/publication date. Never an exam or filename date.
 m=re.match('^('+D+r')\s*[-:–]?\s+',t,re.I) or re.search(r'(?:uploaded (?:on|in)|posted date\s*:?|published on)\s*('+D+')',t,re.I)
 return date(m[1]) if m else ''
def title_clean(t):
 t=clean(t)
 t=re.sub('^'+D+r'\s*[-:–]?\s+','',t,flags=re.I)
 t=re.sub(r'^(?:click here to\s+(?:view/download|veiw/download|view|download)|link to\s+(?:view|download)|download)\s*[:\-–]*\s*','',t,flags=re.I)
 t=re.sub(r'\s*[-–]?\s*(?:uploaded (?:on|in)|posted date\s*:?)\s*'+D+r'\s*$','',t,flags=re.I)
 return t.strip(' -–:')[:350]
def category(t):
 t=t.lower()
 if re.search('उत्तर कुंजी|उत्तरकुंजी|answer key|response sheet|model answer',t):return 'answer_key'
 if re.search('प्रवेश पत्र|admit card|call letter|hall ticket|admission certificate|city intimation|exam city',t):return 'admit_card'
 if re.search('चयन परिणाम|परीक्षा परिणाम|अन्तिम चयन|result|merit (?:list|index)|score ?card|scores? of|cut[ -]?off|shortlist|selection list|provisional allotment|selected candidates?|panel of',t):return 'results'
 if re.search('संशोधन|निरस्तीकरण|अस्वीकृत|corrigendum|addendum|amendment|updated vacanc|revised vacanc|document verification|interview|schedule|appointment letter|cancellation|form correction|compassionate ground|status of',t):return 'updates'
 if re.search('syllabus|exam pattern',t):return 'syllabus'
 if re.search('admission|counselling',t):return 'admission'
 if re.search('सीधी भर्ती|भर्ती.*विज्ञप्ति|recruitment|vacanc|advertisement|\badvt\b|invites? application|applications? for|online form|apprentice|registration',t):return 'latest_jobs'
 return 'updates'
def meaningful(t):
 return len(t)>=17 and not re.search(r'privacy policy|contact us|open_in_new|fraudulent websites|trade mark|social responsibility|renewal of .*license|copyright|tender|procurement|website disclaimer',t,re.I) and bool(re.search(r'भर्ती|विज्ञप्ति|परिणाम|प्रवेश पत्र|उत्तर कुंजी|recruit|result|admit|answer key|response sheet|exam|selection|vacanc|apprentice|candidate|notification|notice|interview|verification|score|cut.off|syllabus|admission|advertisement|\badvt\b|call letter|corrigendum|merit|registration|allotment|application',t,re.I))
def doclink(u):
 p=up.urlsplit(u); path=up.unquote(p.path).lower()
 return safe(u) and ('.pdf' in path or (p.hostname in ('ssc.gov.in','www.ssc.gov.in') and path=='/api/attachment/downloaded' and '.pdf' in p.query.lower()) or (p.hostname in ('canarabank.bank.in','www.canarabank.bank.in') and path.startswith('/documents/d/guest/')) or bool(re.search(r'/(?:notice|notification|recruitment|result|advertisement|admit|call-letter|careers?)[-_][^/]{5,}|recruitment\d+\.html|/documents/\d+/',path)))
def board(u,b='Other'):
 h=(up.urlsplit(u).hostname or '').removeprefix('www.')
 if 's3waas.gov.in' in h:return b
 if h.startswith(('rrb','rrc')):return 'Railway'
 if h.startswith(('bpsc','bssc','csbc','bpssc')):return 'Bihar'
 if h.startswith('ssc'):return 'SSC'
 if 'upsc' in h:return 'UPSC'
 if h.startswith(('rpsc','rssb')):return 'Rajasthan'
 if h.startswith(('mppsc','esb.mp')):return 'Madhya Pradesh'
 if 'sci.gov.in' in h:return 'Courts'
 if h.startswith(('drdo','rac.gov','isro')):return 'Science & PSU'
 if any(x in h for x in ('ibps','sbi.','rbi.org','nabard')):return 'Banking'
 return b
def record(t,u,b='Other',published='',status='lead',source='',**kw):
 t0=clean(t);t=title_clean(t0)
 if not safe(u) or (not meaningful(t) and not (status=='reviewed' and len(t)>=17)):return None
 u=canon(u)
 # Multiple entries on the same source listing must remain separate.
 key=u+'|'+re.sub(r'[^\w]+',' ',t.casefold()) if not doclink(u) else u
 return dict(id=hashlib.sha256(key.encode()).hexdigest()[:20],title=t,board=b,category=kw.pop('category',category(t)),publishedDate=date(published) or title_date(t0),url=u,sourceUrl=source if safe(source) else u,evidence=status,**kw)
def merge(*sets):
 out={}
 rank={'lead':0,'accessed':1,'official_index':2,'reviewed':3}
 for rows in sets:
  for r in rows:
   if not r or not safe(r.get('url','')):continue
   k=r['id'];old=out.get(k)
   if old and rank.get(old['evidence'],0)>rank.get(r['evidence'],0):continue
   if old and old.get('evidence')=='reviewed' and r.get('evidence')=='reviewed' and old.get('checkedDate','')>r.get('checkedDate',''):continue
   if old and not r.get('publishedDate') and old.get('publishedDate'):r=dict(r,publishedDate=old['publishedDate'])
   out[k]=r
 return sorted(out.values(),key=lambda r:(r.get('publishedDate') or '',r['id']),reverse=True)
def lifecycle(r,now):
 if r['category']!='latest_jobs':return ''
 a,b=r.get('startDate',''),r.get('lastDate','')
 if r.get('dateConflict') or r['evidence'] not in ('reviewed','official_index') or not b or not a or a>b:return 'check'
 if now<a:return 'upcoming'
 if now>b:return 'closed'
 return 'open'
def recent(r,now):
 d=r.get('publishedDate') or (r.get('startDate') if r['category']=='latest_jobs' else '')
 if lifecycle(r,now) in ('open','upcoming'):return True
 return bool(d and (dt.date.fromisoformat(now)-dt.date.fromisoformat(d)).days in range(91 if r['category']=='latest_jobs' else 31) and r['evidence']!='lead')
def publish(rows,meta,now=None):
 now=now or today();rows=merge(rows)
 from repair_rc13 import repair
 rows=[repair(r,now) for r in rows]
 live=[r for r in rows if recent(r,now)]
 archive=[r for r in rows if not recent(r,now)]
 write(SITE/'posts.json',live);write(SITE/'archive.json',archive)
 meta=dict(meta,release='RC11',contentRelease='RC18',asOf=now,totalPosts=len(rows),recentCount=len(live),archiveCount=len(archive),openCount=sum(lifecycle(r,now)=='open' for r in rows))
 write(SITE/'sync_meta.json',meta)
 return meta
