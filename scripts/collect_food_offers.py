"""Discover time-sensitive dining deals via bounded public indexes and local-news listings."""
import datetime as dt, json, re, sys, html
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,urljoin,urlencode
from urllib.request import Request,build_opener,HTTPRedirectHandler
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo
from food_offers import BRAND_GROUPS, BRAND_RE, high_value, is_food, normalize
from collect_xhs_index import indexed_note
UTC=dt.timezone.utc
TZ=ZoneInfo('Asia/Shanghai')
LOCAL=('https://hz.bendibao.com/youhui/type9/','https://m.nb.bendibao.com/xiuxian/')
OFFICIAL=('lkcoffee.com','mcdonalds.com.cn','kfc.com.cn','starbucks.com.cn')
DOMAINS={'food-local-news':('bendibao.com',),'food-deals-index':('smzdm.com',),
         'food-media-index':('ifeng.com','sohu.com'),'food-official':OFFICIAL}
MAX_BYTES=650000
MAX_CHECK=12

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def fetch(url):
    req=Request(url,headers={'User-Agent':'ResourceRadar/1.0 (public promotion discovery)','Accept':'text/html,application/rss+xml,application/xml'})
    with build_opener(NoRedirect()).open(req,timeout=8) as r:
        b=r.read(MAX_BYTES+1)
        if len(b)>MAX_BYTES:raise ValueError('response too large')
        return b.decode(r.headers.get_content_charset() or 'utf-8',errors='replace')

def canonical(url):
    try:
        p=urlsplit(url);h=p.hostname or ''
        if p.scheme!='https' or p.username or p.password or p.port or not p.path or p.path=='/' or len(p.path)>300:return None
        for source,roots in DOMAINS.items():
            if any(h==d or h.endswith('.'+d) for d in roots):
                if source=='food-local-news' and not re.fullmatch(r'/(?:youhui|xiuxian|live|news)/(?:\d+/)?\d+\.(?:html|shtm)',p.path):return None
                if source=='food-deals-index' and not re.fullmatch(r'/(?:zz/)?p/[a-z0-9]+/?',p.path,re.I):return None
                if source=='food-media-index' and not re.fullmatch(r'/(?:c/[a-zA-Z0-9]+|a/\d+_\d+)/?',p.path):return None
                if re.search(r'login|register|redirect|search|account|[\\\x00-\x20]',p.path,re.I):return None
                return source,urlunsplit(('https',h,p.path,'',''))
    except (ValueError,TypeError):pass
    note=indexed_note(url)
    return ('xhs-public-index',note) if note else None

def clean(s):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>',' ',str(s or ''))).split())[:500]

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.links=[];self.anchor=None;self.text=[];self.dates=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ('script','style','noscript'):self.skip+=1
        if tag=='a':self.anchor=[a.get('href',''),[]]
        if tag=='meta' and (a.get('property','')+' '+a.get('name','')).lower().strip() in ('article:published_time','publishdate','pubdate','published_time','date','publish_time','og:release_date'):
            self.dates.append(a.get('content',''))
        if tag=='time' and a.get('datetime'):self.dates.append(a['datetime'])
    def handle_endtag(self,tag):
        if tag in ('script','style','noscript'):self.skip=max(0,self.skip-1)
        if tag=='a' and self.anchor is not None:
            self.links.append((self.anchor[0],' '.join(self.anchor[1])));self.anchor=None
    def handle_data(self,data):
        if self.skip:return
        if self.anchor is not None:self.anchor[1].append(data)
        if len(self.text)<3000:self.text.append(data)

def publication(page,url,now):
    body=' '.join(page.text)
    raw=list(page.dates)+re.findall(r'(?:发布时间|发表时间|发布日期|发布于)\s*[:：]?\s*(20\d{2}[-/年]\d{1,2}[-/月]\d{1,2})',body[:25000])
    # Local news often displays its publication timestamp directly under the title.
    raw+=re.findall(r'20\d{2}[-/]\d{1,2}[-/]\d{1,2}\s+\d{1,2}:\d{2}(?::\d{2})?',body[:1800])[:2]
    for value in raw:
        m=re.search(r'(20\d{2})[-/年](\d{1,2})[-/月](\d{1,2})',value)
        if not m:continue
        try:d=dt.datetime(*map(int,m.groups()),tzinfo=TZ)
        except ValueError:continue
        if now.astimezone(TZ).date()-dt.timedelta(days=3)<=d.date()<=now.astimezone(TZ).date():return d.astimezone(UTC)
    return None

def expired_title(title,now):
    # A clearly ended month/day window is never represented as a current offer.
    m=re.search(r'(\d{1,2})月(\d{1,2})日\s*[-—至~到]\s*(?:(\d{1,2})月)?(\d{1,2})日',title)
    if not m:return False
    day=now.astimezone(TZ).date()
    try:
        end=dt.date(day.year,int(m.group(3) or m.group(1)),int(m.group(4)))
        return end<day
    except ValueError:return True

def parse_search(blob):
    root=ET.fromstring(blob)
    if root.tag!='rss':raise ValueError('not RSS')
    return [(clean(x.findtext('title')),x.findtext('link') or '',clean(x.findtext('description'))) for x in root.findall('./channel/item')[:20]]

def parse_listing(blob,url):
    p=Page();p.feed(blob)
    return [(clean(title),urljoin(url,href),'') for href,title in p.links[:500] if title]

def search(query):
    return fetch('https://www.bing.com/search?'+urlencode({'q':query,'format':'rss'}))

def verify(record,now,reader=fetch):
    title,url,summary=record
    target=canonical(url)
    if not target or not high_value(title) or expired_title(title,now):return None
    source,url=target
    if source=='xhs-public-index':
        # Indexed note titles alone cannot establish freshness or active terms.
        # Existing XHS collector remains responsible for this route.
        return None
    try:
        p=Page();p.feed(reader(url))
        date=publication(p,url,now)
        if not date:return None
        body=' '.join(html.unescape(' '.join(p.text)).split())[:50000]
        if not is_food(body):return None
        brands=BRAND_RE.findall(normalize(title))
        if brands and not any(b.lower() in normalize(body).lower() for b in brands):return None
        # Select a relevant excerpt, not navigation boilerplate.
        signal=re.search(r'免单|免费|买一送一|买一赠一|无门槛|\d+(?:\.\d+)?元(?:喝|吃|兑)',body)
        start=max(0,signal.start()-120) if signal else 0
        body=body[start:start+550]
    except Exception:return None
    return dict(source_id=source,title=title[:180],url=url,
                summary=('公开文章线索；'+summary+'；原文片段：'+body+'；资格、城市、领取期限以品牌活动页面为准。')[:700],
                published_at=date.isoformat(),expires_at=None,category='goods',kind='deal',price=None)

def main(path,now=None):
    now=now or dt.datetime.now(UTC)
    raw=json.loads(path.read_text(encoding='utf-8'))
    existing={x.get('url') for x in raw.get('items',[])}
    group=BRAND_GROUPS[(now.hour*2+now.minute//30)%len(BRAND_GROUPS)]
    # Two searches per half hour; alternate all six brand groups, with
    # one regional/public discovery source and one merchant/community source.
    brand=' OR '.join('"'+s+'"' for s in group)
    topic='(免单 OR 免费喝 OR 免费领 OR 买一送一 OR 1元喝 OR 无门槛)'
    target=('site:bendibao.com','site:smzdm.com','site:ifeng.com OR site:sohu.com')[(now.hour//3+now.date().toordinal())%3]
    official=OFFICIAL[(now.hour*2+now.minute//30)%len(OFFICIAL)]
    queries=[target+' ('+brand+') '+topic+' after:'+(now.date()-dt.timedelta(days=3)).isoformat(),
             'site:'+official+' '+topic+' after:'+(now.date()-dt.timedelta(days=3)).isoformat()]
    tasks=[('search',q) for q in queries]
    if now.minute<30:tasks.append(('listing',LOCAL[now.hour%len(LOCAL)]))
    records=[]
    def run(task):
        typ,value=task
        try:return (typ,value,parse_search(search(value)) if typ=='search' else parse_listing(fetch(value),value),'ok')
        except Exception as e:return (typ,value,[],type(e).__name__)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for typ,value,found,status in pool.map(run,tasks):
            records.extend(found)
            print('FOOD_DISCOVERY '+json.dumps(dict(route=typ,status=status,links=len(found)),ensure_ascii=False),flush=True)
    # Dedup before fetching, then require recent original article publication.
    selected=[];seen=set(existing)
    for r in records:
        target=canonical(r[1])
        if not target or target[1] in seen or not high_value(r[0]) or expired_title(r[0],now):continue
        seen.add(target[1]);selected.append(r)
        if len(selected)>=MAX_CHECK:break
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=[x for x in pool.map(lambda r:verify(r,now),selected) if x]
    raw['items'].extend(rows)
    # Distinguish results from network status; per-query status is logged above.
    for source in DOMAINS:
        n=sum(x['source_id']==source for x in rows)
        if n:raw.setdefault('sources',[]).append(dict(id=source,status='ok',fetched=n,inserted=n))
    path.write_text(json.dumps(raw,ensure_ascii=False),encoding='utf-8')
    print('FOOD_RESULT '+json.dumps(dict(brand_group=list(group),discovered=len(records),high_value=len(selected),dated_candidates=len(rows)),ensure_ascii=False),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]))
