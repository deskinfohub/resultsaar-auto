"""Merge the packaged cumulative dataset into current public and reviewed data.
Do not discard fresher records or replace the live database with a ZIP snapshot."""
from engine import *
def main():
 current=read(SITE/'posts.json',[])+read(SITE/'archive.json',[])
 base=read(DATA/'rc17_baseline.json',[])
 changes=read(DATA/'rc17_verified_records.json',[])+read(DATA/'rc18_verified_records.json',[])
 assert base and changes
 for r in changes:
  for k in ('url','sourceUrl','notificationUrl','applyUrl'):
   assert not r.get(k) or safe(r[k]),(r['id'],k)
  assert all(safe(x['url']) for x in r.get('sourceEvidence',[]))
  assert r.get('checkedDate')=='2026-12-27'
 # All reviewed details from the candidate are retained independently of old release markers.
 reviewed=merge(read(DATA/'reviewed.json',[]),[r for r in base if r['evidence']=='reviewed'],changes)
 write(DATA/'reviewed.json',reviewed)
 rows=merge(current,base,read(DATA/'legacy_index.json',[]),read(DATA/'discovered.json',[]),reviewed)
 # Preserve baseline nonreviewed records and every current ID.
 assert {r['id'] for r in current+base}<={r['id'] for r in rows}
 meta=read(SITE/'sync_meta.json',{})
 sources=read(DATA/'sources.json',[])
 known={s['url'] for s in sources}
 for s in read(DATA/'rc11_sources.json',[])+read(DATA/'rc17_sources.json',[])+read(DATA/'rc18_sources.json',[]):
  if s['url'] not in known:
   assert safe(s['url']);sources.append(s);known.add(s['url'])
 write(DATA/'sources.json',sources);write(SITE/'sources.json',sources)
 meta['sourcesTracked']=len(sources);meta['contentRelease']='RC18'
 m=publish(rows,meta)
 print('RC18 merged:',m['totalPosts'],'records,',m['openCount'],'listed open')
if __name__=='__main__':main()
