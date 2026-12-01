"""Discover time-sensitive dining deals via bounded public indexes and local-news listings."""
import datetime as dt, json, re, sys, html, base64
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,urljoin,urlencode,parse_qs
from urllib.request import Request,build_opener,HTTPRedirectHandler
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo
from expiry import explicit_deadline
from food_offers import BRAND_GROUPS, BRAND_RE, high_value, is_food, normalize, RISK, food_review_signal, DISCOVERY_SIGNAL, CHANCE_SIGNAL
from collect_xhs_index import indexed_note
UTC=dt.timezone.utc
TZ=ZoneInfo('Asia/Shanghai')
LOCAL=('https://hz.bendibao.com/youhui/type9/','https://m.nb.bendibao.com/xiuxian/')
OFFICIAL=('lkcoffee.com','mcdonalds.com.cn','kfc.com.cn','starbucks.com.cn')
DOMAINS={'food-local-news':('bendibao.com',),'food-deals-index':('smzdm.com',),
         'food-media-index':('ifeng.com','sohu.com','news.qq.com'),'food-wechat-public':('mp.weixin.qq.com',),'food-official':OFFICIAL}
MAX_BYTES=650000
MAX_CHECK=24
CORE_QUERIES=('瑞幸 库迪 咖啡 优惠','沪上阿姨 古茗 茶百道 奶茶 优惠','喜茶 霸王茶姬 蜜雪冰城 茶饮 优惠')
ROOT=Path(__file__).resolve().parents[1]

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
        # Bing sometimes wraps public article links. Decode only the documented
        # public result wrapper; never follow arbitrary redirect URLs.
        w=urlsplit(url)
        if w.scheme=='https' and w.hostname=='www.bing.com' and w.path=='/ck/a' and not w.username and not w.password and not w.port:
            vals=parse_qs(w.query).get('u',[])
            if len(vals)!=1 or not vals[0].startswith('a1') or len(vals[0])>4096:return None
            token=vals[0][2:];url=base64.urlsafe_b64decode(token+'='*((-len(token))%4)).decode('utf-8')

        p=urlsplit(url);h=p.hostname or ''
        if p.scheme not in ('https','http') or p.username or p.password or p.port or not p.path or p.path=='/' or len(p.path)>300:return None
        for source,roots in DOMAINS.items():
            if any(h==d or h.endswith('.'+d) for d in roots):
                if source=='food-local-news' and not re.fullmatch(r'/(?:youhui|xiuxian|live|news)/(?:\d+/)?\d+\.(?:html|shtm)',p.path):return None
                if source=='food-deals-index' and not re.fullmatch(r'/(?:zz/)?p/[a-z0-9]+/?',p.path,re.I):return None
                if source=='food-wechat-public' and (h!='mp.weixin.qq.com' or not re.fullmatch(r'/s/[A-Za-z0-9_-]{8,64}',p.path)):return None
                if source=='food-media-index' and not re.fullmatch(r'/(?:c/[a-zA-Z0-9]+|a/\d+_\d+|rain/a/[0-9A-Z]+)/?',p.path):return None
                if re.search(r'login|register|redirect|search|account|[\\\x00-\x20]',p.path,re.I):return None
                return source,urlunsplit(('https',h,p.path,'',''))
    except (ValueError,TypeError,UnicodeError):pass
    note=indexed_note(url)
    return ('xhs-public-index',note) if note else None

def clean(s):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>',' ',str(s or ''))).split())[:500]

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.links=[];self.anchor=None;self.text=[];self.dates=[];self.skip=0;self.blocks=[];self.block=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ('script','style','noscript'):self.skip+=1
        if tag in ('p','h1','h2','h3','h4','li','section','br') and self.block:
            self.blocks.append(' '.join(self.block));self.block=[]
        if tag=='a':self.anchor=[a.get('href',''),[]]
        if tag=='meta' and (a.get('property','')+' '+a.get('name','')).lower().strip() in ('article:published_time','publishdate','pubdate','published_time','date','publish_time','og:release_date'):
            self.dates.append(a.get('content',''))
        if tag=='time' and a.get('datetime'):self.dates.append(a['datetime'])
    def handle_endtag(self,tag):
        if tag in ('script','style','noscript'):self.skip=max(0,self.skip-1)
        if tag in ('p','h1','h2','h3','h4','li','section') and self.block:
            self.blocks.append(' '.join(self.block));self.block=[]
        if tag=='a' and self.anchor is not None:
            self.links.append((self.anchor[0],' '.join(self.anchor[1])));self.anchor=None
    def handle_data(self,data):
        if self.skip:return
        if self.anchor is not None:self.anchor[1].append(data)
        if len(self.text)<3000:self.text.append(data)
        if len(self.blocks)<1500:self.block.append(data)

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

def likely_food(title,summary=''):
    text=normalize(title+' '+summary)
    return is_food(text) or bool(re.search(r'福利|免单|免费兑换|优惠活动汇总',text) and BRAND_RE.search(text))

def evidence_passage(page, title, now):
    # Bound claims to one paragraph or a small adjacent block, not the entire
    # article. Reject lottery/paid membership contexts, expired dates, and
    # vague amounts. Prefer a direct claim with a named brand in the passage.
    blocks=[clean(x) for x in page.blocks+[ ' '.join(page.block)] if clean(x)]
    for i,block in enumerate(blocks):
        if not re.search(r'免单|免费|买[一1][送赠][一1]|第二杯|无门槛|\d+(?:\.\d+)?元|满\d+',block):continue
        for start,end in ((i,i+1),(max(0,i-1),i+1),(i,min(len(blocks),i+2))):
            passage='；'.join(blocks[start:end])[:500]
            if expired_title(passage,now) or RISK.search(passage) or re.search(r'抽|奖品|有机会|付费开卡|储值|积分换购',passage):continue
            if not BRAND_RE.search(passage) and not BRAND_RE.search(title):continue
            value=high_value(passage)
            if value and is_food(passage):return passage
            # Titles can identify a brand while a separate paragraph states
            # the explicit terms, but only for a single-brand article.
            brands=set(BRAND_RE.findall(normalize(title)))
            if len(brands)==1 and not re.search(r'汇总|合集|多款|多家',title):
                joined=next(iter(brands))+' '+passage
                if high_value(joined):return joined
    return None

def verify(record,now,reader=fetch):
    title,url,summary=record
    target=canonical(url)
    if not target or not likely_food(title,summary) or expired_title(title,now):return None
    source,url=target
    if source=='xhs-public-index':
        # Indexed note titles alone cannot establish freshness or active terms.
        # Existing XHS collector remains responsible for this route.
        return None
    try:
        p=Page();p.feed(reader(url))
        date=publication(p,url,now)
        if not date:return None
        body=review_passage(p,title,now)
        if not body:return None
        display=title[:180]
    except Exception:return None
    return dict(source_id=source,title=display,url=url,
                summary=body[:700],published_at=date.isoformat(),expires_at=(end.isoformat() if (end:=explicit_deadline(title,date) or (explicit_deadline(body,date) if not re.search(r'汇总|合集|多家|多款',title) else None)) else None),
                category='goods',kind='deal',price=None)

def review_passage(page,title,now):
    blocks=[clean(x) for x in page.blocks+[' '.join(page.block)] if clean(x)]
    picks=[]
    for i,block in enumerate(blocks):
        if not DISCOVERY_SIGNAL.search(block):continue
        window='；'.join(blocks[max(0,i-2):min(len(blocks),i+5)])[:680]
        if not food_review_signal(title,window) or expired_title(window,now):continue
        score=2*bool(BRAND_RE.search(window))+3*bool(high_value(title,window))-2*bool(CHANCE_SIGNAL.search(window))
        if re.search(r'活动时间|有效期|活动规则|领取|小程序|先到先得',window):score+=2
        picks.append((score,i,window))
    if not picks:
        full=' '.join(page.text)[:60000]
        m=DISCOVERY_SIGNAL.search(full)
        if m:
            window=full[max(0,m.start()-160):m.start()+480]
            if food_review_signal(title,window):picks.append((0,0,window))
    return max(picks,key=lambda x:(x[0],-x[1]))[2] if picks else None


def discovery_queries(now):
    slot=now.hour*2+now.minute//30
    day=(now.astimezone(TZ).date()-dt.timedelta(days=3)).isoformat()
    # Each round always covers coffee and tea; shorter terms avoid giant OR queries.
    scope='(site:bendibao.com OR site:ifeng.com OR site:sohu.com OR site:smzdm.com)'
    topic='(免单 OR 免费喝 OR 低价 OR 买一送一 OR 1元 OR 无门槛)'
    group=BRAND_GROUPS[slot%len(BRAND_GROUPS)]
    pair=group[(slot//len(BRAND_GROUPS)*2)%len(group):][:2]
    official=OFFICIAL[slot%len(OFFICIAL)]
    return [('core','瑞幸 咖啡 免单'),('core','沪上阿姨 奶茶 免费兑换'),('core','奶茶 免单 活动 汇总'),
      ('brand','库迪 古茗 优惠' if slot%2==0 else '喜茶 霸王茶姬 优惠'),
      ('round_robin',pair[0]+' 免单 优惠'),('local','site:bendibao.com 奶茶 免单'),
      ('media','site:ifeng.com 奶茶 免单 活动'),('media','site:news.qq.com 咖啡 奶茶 优惠'),
      ('public_wechat','site:mp.weixin.qq.com 奶茶 免费兑换'),('official','site:'+official+' 优惠')]



def main(path,now=None):
    now=now or dt.datetime.now(UTC)
    raw=json.loads(path.read_text(encoding='utf-8'))
    existing={x.get('url') for x in raw.get('items',[])}
    queries=discovery_queries(now)
    tasks=[('search:'+route,q) for route,q in queries]
    tasks.append(('listing',LOCAL[now.hour%len(LOCAL)]))
    records=[]
    def run(task):
        typ,value=task
        try:return (typ,value,parse_search(search(value)) if typ.startswith('search:') else parse_listing(fetch(value),value),'ok')
        except Exception as e:return (typ,value,[],type(e).__name__)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for typ,value,found,status in pool.map(run,tasks):
            records.extend(found)
            print('FOOD_DISCOVERY '+json.dumps(dict(route=typ,status=status,links=len(found)),ensure_ascii=False),flush=True)
    # A small dated editorial input only supplies a real URL to recheck, never
    # a published offer. It expires automatically; no synthetic deal is added.
    try:
        seeds=json.loads((ROOT/'bootstrap/food-public-leads.json').read_text(encoding='utf-8'))
        for seed in seeds:
            if dt.date.fromisoformat(seed['date'])>=now.astimezone(TZ).date()-dt.timedelta(days=3):
                records.insert(0,(seed['title'],seed['url'],''))
    except (OSError,ValueError,KeyError,TypeError):pass
    selected=[];seen=set(existing);canonical_count=0;related_count=0;rejected_url=0;duplicate=0;unrelated=0
    for r in records:
        target=canonical(r[1])
        if not target:rejected_url+=1;continue
        if target[1] in seen:duplicate+=1;continue
        canonical_count+=1
        if not likely_food(r[0],r[2]) or expired_title(r[0],now):unrelated+=1;continue
        related_count+=1;seen.add(target[1]);selected.append(r)
        if len(selected)>=MAX_CHECK:break
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=[x for x in pool.map(lambda r:verify(r,now),selected) if x]
    raw['items'].extend(rows)
    # Distinguish results from network status; per-query status is logged above.
    for source in DOMAINS:
        n=sum(x['source_id']==source for x in rows)
        if n:raw.setdefault('sources',[]).append(dict(id=source,status='ok',fetched=n,inserted=n))
    path.write_text(json.dumps(raw,ensure_ascii=False),encoding='utf-8')
    print('FOOD_RESULT '+json.dumps(dict(core_queries=len(CORE_QUERIES),discovered=len(records),canonical_checked=canonical_count,relevant=related_count,article_checks=len(selected),dated_candidates=len(rows),rejected_url=rejected_url,duplicate=duplicate,unrelated=unrelated),ensure_ascii=False),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]))
