"""Public first-party vendor RSS feeds, independent of community discovery."""
import json,sys,re,datetime as dt
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from email.utils import parsedate_to_datetime
from verify_offers import official_url
FEEDS={
    'github-official':'https://github.blog/changelog/feed/',
    'cloudflare-official':'https://blog.cloudflare.com/tag/ai/rss/',
    'azure-official':'https://www.microsoft.com/releasecommunications/api/v2/azure/rss',
}
SIGNAL=re.compile(r'\b(?:free|trial|credits?|discount|coupon|giveaway|student|education|free tier)\b|免费|限免|试用|补贴|学生优惠',re.I)
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def parse_feed(blob,source,now):
    root=ET.fromstring(blob);out=[]
    for item in root.findall('.//item')[:80]:
        title=' '.join((item.findtext('title') or '').split())[:180]
        summary=re.sub(r'<[^>]+>',' ',item.findtext('description') or '')[:700]
        url=official_url(item.findtext('link') or '')
        if not url or not SIGNAL.search(title+' '+summary):continue
        if not any(urlsplit(url).hostname==h or urlsplit(url).hostname.endswith('.'+h)
                   for h in {'github-official':('github.blog',),'cloudflare-official':('cloudflare.com',),'azure-official':('microsoft.com',)}[source]):continue
        try:published=parsedate_to_datetime(item.findtext('pubDate') or '').astimezone(dt.timezone.utc)
        except (ValueError,TypeError,OverflowError):continue
        if not now-dt.timedelta(days=14)<=published<=now+dt.timedelta(days=1):continue
        out.append(dict(source_id=source,title=title,url=url,summary=summary,published_at=published.isoformat(),category='ai',kind='deal',price=None))
        if len(out)>=10:break
    return out
def collect(entry,now):
    source,url=entry
    try:
        req=Request(url,headers={'User-Agent':'ResourceRadar/1.0 (public vendor RSS)','Accept':'application/rss+xml,application/xml'})
        with build_opener(NoRedirect()).open(req,timeout=10) as response:
            blob=response.read(2000001)
        if len(blob)>2000000:raise ValueError('feed too large')
        rows=parse_feed(blob,source,now)
        return rows,dict(id=source,status='ok',fetched=len(rows),inserted=len(rows))
    except Exception as e:
        return [],dict(id=source,status='failed',fetched=0,inserted=0,reason=type(e).__name__)
def main(path):
    raw=json.loads(path.read_text());now=dt.datetime.now(dt.timezone.utc)
    seen={x.get('url') for x in raw.get('items',[])}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for rows,stats in pool.map(lambda e:collect(e,now),FEEDS.items()):
            for row in rows:
                if row['url'] not in seen:raw['items'].append(row);seen.add(row['url'])
            raw.setdefault('sources',[]).append(stats)
            print(json.dumps(stats,ensure_ascii=False),flush=True)
    path.write_text(json.dumps(raw,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':main(Path(sys.argv[1]))
