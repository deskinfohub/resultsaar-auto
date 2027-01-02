"""Bounded official and secondary discovery, preserving existing archive records."""
from pathlib import Path
import sys, json, datetime as dt, concurrent.futures, time
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from engine import read,write,merge,IST,DATA,SITE
from sync_rc9 import check
from rc20_sources import secondary, combine_links

def main():
    sources=[]  # Owner requested a single discovery source, SarkariResult.com.
    existing=read(DATA/'discovered.json',[])
    health=[]; fresh=[]
    # Per-source failure never removes existing records.
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for records,status in pool.map(check,sources):
            fresh.extend(records);health.append(status)
            print(status['status'],status['url'],status['candidates'],flush=True)
    # Uses robots.txt and official links only, rather than copying article text.
    records,status=secondary()
    fresh.extend(records);health.extend(status)
    for h in status:print(h['status'],h['url'],h['candidates'],flush=True)
    combined=merge(existing,fresh)
    # A repeated failed source must not remove prior grouped links.
    all_by_id={r['id']:r for r in combined}
    for r in existing+fresh:
        target=all_by_id.get(r['id'])
        if target and r.get('reportedFacts') and (not target.get('reportedFacts') or r.get('factReportDate','') >= target.get('factReportDate','')):
            for key in ('reportedFacts','factReportSource','factReportDate'):target[key]=r.get(key)
        if target and r.get('links'):
            target['links']=combine_links(target.get('links'),r.get('links'),cat=target.get('category',''))
            if r.get('reportedDate','')>target.get('reportedDate',''):
                target['reportedDate']=r['reportedDate'];target['discoverySource']=r.get('discoverySource','')
    combined=list(all_by_id.values())
    before={r['id'] for r in existing}
    write(DATA/'discovered.json',combined)
    old=read(SITE/'sync_meta.json',{})
    now=dt.datetime.now(IST).isoformat(timespec='minutes')
    success=sum(h['status']=='ok' for h in health)
    old.update(sourceMode="sarkariresult-only",lastAttemptIST=now,lastSyncIST=now if success else old.get('lastSyncIST',''),sourcesTracked=len(health),successfulSources=success,newOfficialRecords=len({r['id'] for r in fresh if r['id'] not in before and r.get('evidence') in ('reviewed','official_index') and r.get('publishedDate')}),sourceCandidates=health)
    write(SITE/'sync_meta.json',old)
    print('Sync metadata:',{k:old[k] for k in ['lastAttemptIST','successfulSources','newOfficialRecords']},flush=True)
if __name__=='__main__':main()
