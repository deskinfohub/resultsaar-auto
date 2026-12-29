from engine import *
import runpy
runpy.run_path(str(ROOT/'scripts/validate_rc10.py'))
rows=read(SITE/'posts.json')+read(SITE/'archive.json')
by_id={r['id']:r for r in rows};by_url={r['url']:r for r in rows}
assert read(SITE/'sync_meta.json')['release']=='RC11'
for k,v in read(DATA/'rc11_patches.json',{}).items():
 assert by_id[k].get('checkedDate','')>=v['checkedDate'],k
for v in read(DATA/'rc11_notices.json',[]):
 assert v['url'] in by_url,v['url']
 assert any(r['url']==v['url'] and r['evidence']=='reviewed' for r in rows),v['url']
for r in rows:
 assert not r.get('candidateUrl') or safe(r['candidateUrl'])
 for key in ('startDate','lastDate','checkedDate'):
  assert not r.get(key) or date(r[key])==r[key],(r['id'],key)
assert read(DATA/'sources.json')==read(SITE/'sources.json')
assert read(SITE/'sync_meta.json')['sourcesTracked']==len(read(DATA/'sources.json'))
print('PASS: RC11 notice evidence, candidate links, dates, source registry')
