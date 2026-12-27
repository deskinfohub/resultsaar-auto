from engine import *
import runpy
runpy.run_path(str(ROOT/'scripts/validate_rc9.py'))
rows=read(SITE/'posts.json')+read(SITE/'archive.json')
by_id={r['id']:r for r in rows}
changes=read(DATA/'rc10_enrichments.json')
assert all(k in by_id for k in changes)
for r in rows:
 for field in ('notificationUrl','applyUrl'):
  assert not r.get(field) or safe(r[field]),(r['id'],field)
 for source in r.get('sourceEvidence',[]):
  assert safe(source['url']) and source['label']
 for field in ('vacancyBreakdown','importantDates'):
  assert all(isinstance(x,list) and len(x)==2 for x in r.get(field,[]))
for k,v in changes.items():
 r=by_id[k]
 assert r.get('checkedDate','')>=v['checkedDate']
 assert r.get('sourceEvidence')
print('PASS: RC10 reviewed enrichments, source URLs, schema compatibility')
print('Detailed notification records:',sum(bool(r.get('notificationUrl')) for r in rows))
print('Enriched records:',len(changes))
