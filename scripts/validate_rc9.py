from engine import *
from collections import Counter
live=read(SITE/'posts.json');archive=read(SITE/'archive.json');m=read(SITE/'sync_meta.json');rows=live+archive
assert len(rows)==m['totalPosts'] and len(live)==m['recentCount'] and len(archive)==m['archiveCount']
assert len({r['id'] for r in rows})==len(rows)
assert all(re.fullmatch('[0-9a-f]{20}',r['id']) and safe(r['url']) and safe(r['sourceUrl']) for r in rows)
assert all(not r.get('applyUrl') or safe(r['applyUrl']) for r in rows)
assert all(not set(r)&{'pages','applicationFee','ageLimit','rawText','error','candidates'} for r in rows)
assert all(not r.get('publishedDate') or date(r['publishedDate'])==r['publishedDate'] for r in rows)
assert all(recent(r,m['asOf']) for r in live)
assert all(not recent(r,m['asOf']) for r in archive)
assert sum(lifecycle(r,m['asOf'])=='open' for r in rows)==m['openCount']
assert all(r['evidence'] in ('reviewed','official_index','accessed','lead') for r in rows)
print('PASS: unique IDs, URL safety, date validity, lifecycle, privacy, feed partition, counts')
print('Total:',len(rows),'Latest:',len(live),'Archive:',len(archive),'Open:',m['openCount'],'Categories:',dict(Counter(x['category'] for x in rows)))
