import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from sync_rc9 import *
r=parse_page('<div><h4>Release of Admit Card for Joint CSIR UGC NET December 2026 Examination</h4><a href="/Download/Notice/Notice_20261211184016.pdf">Read More</a></div>','https://nta.ac.in/','Admission')
assert len(r)==1 and r[0]['category']=='admit_card' and not r[0]['publishedDate'] and r[0]['evidence']=='lead'
assert doclink('https://ssc.gov.in/api/attachment/downloaded?fileName=notice.pdf')
assert doclink('https://www.canarabank.bank.in/documents/d/guest/official-notice')
assert not doclink('https://example.com/api/attachment/downloaded?fileName=notice.pdf')
assert not parse_page('<div><a href="/Download/Notice/Notice_20261211184016.pdf">Read More</a></div>','https://nta.ac.in/','Admission')
print('PASS: official link detection, contextual notice title, no invented publication date')
html='''<h5>Advertisement for the recruitment of Officer Finance E1</h5><table><tr><td>Commencement of On-Line registration of application</td><td>24.12.2026 at 8:00 am</td></tr><tr><td>Last date for on-line registration of application</td><td>09.01.2027 at 5:00 pm</td></tr><tr><td>Apply Online</td><td><a href="https://ibpsreg.ibps.in/rcffodec26/">Click Here</a></td></tr><tr><td>Download Advertisement</td><td><a href="/files/finance.pdf">Click Here</a></td></tr></table>'''
r=parse_page(html,'https://www.rcfltd.com/hrrecruitment/recruitment-1','Science & PSU')
assert len(r)==1 and r[0]['startDate']=='2026-12-24' and r[0]['lastDate']=='2027-01-09' and r[0]['notificationUrl'].endswith('finance.pdf')
old=dict(r[0],id='24ef4dbe2b62dc22175f',evidence='reviewed',qualification='CA',lastDate='2027-01-08')
merged=reconcile_cycles(r,[old])[0]
assert merged['id']==old['id'] and merged['qualification']=='CA' and merged['dateConflict']
new=dict(r[0],id=old['id'],startDate='2027-01-01')
assert reconcile_cycles([new],[old])[0]['id']!=old['id']
ibps='<table><tr><td>RCF</td><td>Recruitment for Officer Finance</td><td>24-Dec-26</td><td>09-Jan-27</td></tr></table>'
assert parse_page(ibps,'https://www.ibps.in/index.php/recruitment/','Banking')[0]['lastDate']=='2027-01-09'
print('PASS: RCF contextual recruitment parser, alternate IBPS path, cycle identity and conflict preservation')
# Simulated newly published official recruitment: explicit dates and official PDF.
new_html='<h2>Recruitment of Academic Associates</h2><p>Date of advertisement: December 26th, 2026</p><p>Opening date for online application: December 27th, 2026</p><p>Closing date for submission of online application: January 20, 2027</p><p><a href="/notice-new.pdf">Click here</a></p><p><a href="https://ntcareers.iimtrichy.ac.in/jobportal/login">Apply online</a></p>'
r=parse_page(new_html,'https://www.iimtrichy.ac.in/en/careers-non-teaching','Education')
assert len(r)==1 and r[0]['publishedDate']=='2026-12-26' and r[0]['startDate']=='2026-12-27' and r[0]['lastDate']=='2027-01-20'
assert lifecycle(r[0],'2026-12-27')=='open'
assert len(merge(r,r))==1
# Date must not be guessed from a PDF filename or undated link.
assert not parse_page('<h2>Recruitment of Academic Associates</h2><a href="/20261227.pdf">Click here</a>','https://www.iimtrichy.ac.in/en/careers-non-teaching','Education')
assert category('उप निरीक्षक नागरिक पुलिस एवं समकक्ष पदों पर सीधी भर्ती की विज्ञप्ति')=='latest_jobs'
# Card with a single official notice link and its own labelled date.
r=parse_page('<div>Recruitment of Assistant Officers <span>Date : 26-12-2026</span><a href="/notice.pdf">View</a></div>','https://www.uppbpb.gov.in/home/notice','UP')
assert len(r)==1 and r[0]['publishedDate']=='2026-12-26' and r[0]['evidence']=='official_index'
print('PASS: dated official card, Hindi categories, IIM heading dates, automatic new recruitment deduplication')
