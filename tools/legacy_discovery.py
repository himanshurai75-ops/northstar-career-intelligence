"""Project public listing fields from legacy discovery exports only."""
import csv,json,sys
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit

def project(folder):
    seen={}
    for pat in ('career-opportunities*.csv','dataset_linkedin-jobs-scraper*.csv','Career Intelligence Hub*RAW_LINKEDIN_POSTS*.csv','Career Intelligence Hub*HIRING_POSTS_SHORTLIST*.csv'):
        for p in sorted(folder.glob(pat)):
            with p.open(encoding='utf-8-sig',errors='replace',newline='') as f:
                for r in csv.DictReader(f):
                    url=(r.get('sourceUrl') or r.get('url') or r.get('post_url') or r.get('applyUrl') or '').strip()
                    if not url.startswith(('https://','http://')) or not urlsplit(url).hostname or urlsplit(url).username: continue
                    when=r.get('discoveredAt') or r.get('scrapedAt') or r.get('found_at') or r.get('found_date') or r.get('posted_at')
                    if not when: continue
                    dt=datetime.fromisoformat(when.replace('Z','+00:00'))
                    if dt.tzinfo: dt=dt.astimezone(timezone(timedelta(hours=5,minutes=30)))
                    row=[dt.strftime('%Y-%m-%d %H:%M:%S'),r.get('source') or 'LinkedIn',r.get('title') or r.get('job_title') or 'LinkedIn post',r.get('company') or r.get('companyName') or r.get('company_name') or '',r.get('location') or '',url,r.get('postedAt') or r.get('posted_at') or '']
                    if url not in seen or row[0]>seen[url][0]: seen[url]=row
    return sorted(seen.values(),reverse=True)
if __name__=='__main__':
    print(json.dumps(project(Path(sys.argv[1]))))
