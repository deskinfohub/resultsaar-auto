import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from engine import *
rows=read(SITE/'posts.json')+read(SITE/'archive.json')
by={r['id']:r for r in rows}
old=read(DATA/'rc17_baseline.json')
patches=read(DATA/'rc17_verified_records.json')+read(DATA/'rc18_verified_records.json')
assert {r['id'] for r in old}<={r['id'] for r in rows}
for p in patches:
 r=by[p['id']]
 assert r['checkedDate']>=p['checkedDate']
 if r['checkedDate']==p['checkedDate']:
  for k in ('vacancies','qualification','fee','selection','age','salary','verificationNote'):
   if p.get(k):assert r.get(k)==p[k],(r['id'],k)
assert by['24ef4dbe2b62dc22175f']['qualificationDetails'].lower().find('two years')!=-1
assert by['a7819cda44006e2bce5b']['vacancies'].startswith('500')
assert by['37180a4d17feae6f9025']['vacancies'].startswith('158')
assert by['34e94163014f72c70350']['vacancies']=='43'
assert read(SITE/'sync_meta.json').get('contentRelease')=='RC18'
assert all(p['id'] in {x['id'] for x in read(DATA/'reviewed.json')} for p in patches)
print('PASS: all previous IDs retained, RC18 verified content visible, reviewed data persists, release marker.')
