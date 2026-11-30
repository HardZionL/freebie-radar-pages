"""First-party evidence gate. No arbitrary destinations, credentials, or bypasses."""
import re, html, datetime as dt
from html.parser import HTMLParser
from urllib.parse import urlsplit,urlunsplit,urljoin,urlencode
from xml.etree import ElementTree as ET
from urllib.request import Request,build_opener,HTTPRedirectHandler
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from functools import lru_cache

# Narrow, named issuer domains, not generic .com or search result hosts.
ISSUERS=('openrouter.ai','steampowered.com','epicgames.com','gog.com',
         'aws.amazon.com','github.com','github.blog','cloud.google.com',
         'developers.google.com','azure.microsoft.com','developer.microsoft.com',
         'microsoft.com','openai.com','anthropic.com',
         'aliyun.com','cloud.tencent.com','volcengine.com','xiaomimimo.com',
         'deepseek.com','jd.com','tmall.com','taobao.com','meituan.com',
         'ele.me','iqiyi.com','v.qq.com','youku.com','bilibili.com',
         'music.163.com','qqmusic.qq.com','apple.com','adobe.com',
         'jetbrains.com','digitalocean.com','vultr.com','linode.com',
         'hetzner.com','oracle.com','cloudflare.com','lkcoffee.com','mcdonalds.com.cn','kfc.com.cn','starbucks.com.cn')
DIRECT={'openrouter-free','steam-free','epic-free','gog-free','aws-official-ai','github-official','cloudflare-official','azure-official'}
OFFER=re.compile(r'免费|限免|优惠|折扣|红包|补贴|试用|赠送|学生|领取|free|trial|discount|coupon|credit|giveaway|promotion|100%\s*off',re.I)
STOP=re.compile(r'^(?:free|trial|discount|coupon|offer|giveaway|promotion|official|steam|epic|openrouter|aws|new|the|and|for|with|game|games)$',re.I)
GENERIC=re.compile(r'/(?:login|signin|register|search|redirect|oauth|account|user|users)(?:/|$)',re.I)

def official_url(url):
    try:
        p=urlsplit(url); h=(p.hostname or '').lower()
        if p.scheme!='https' or p.username or p.password or p.port or not p.path or p.path=='/' or GENERIC.search(p.path):return None
        if not any(h==d or h.endswith('.'+d) for d in ISSUERS):return None
        if len(p.path)>500 or re.search(r'[\x00-\x20\\]',p.path):return None
        # GitHub repos, issues and gists are user content, not official GitHub offers.
        if h=='github.com' and not p.path.startswith(('/features/','/education/','/pricing','/student')):return None
        return urlunsplit(('https',h,p.path,'',''))
    except (TypeError,ValueError):return None

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kw):return None
class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.links=[];self.text=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','noscript'):self.skip+=1
        if tag=='a':
            h=dict(attrs).get('href')
            if h and len(self.links)<300:self.links.append(h)
    def handle_endtag(self,tag):
        if tag in ('script','style','noscript'):self.skip=max(0,self.skip-1)
    def handle_data(self,data):
        if not self.skip and len(self.text)<3000:self.text.append(data.strip())

@lru_cache(maxsize=256)
def read_page(url):
    req=Request(url,headers={'User-Agent':'ResourceRadar/1.0 (public offer verification)','Accept':'text/html,application/xhtml+xml'})
    with build_opener(NoRedirect()).open(req,timeout=7) as response:
        if 'html' not in response.headers.get('Content-Type','').lower():raise ValueError('not HTML')
        data=response.read(700001)
        if len(data)>700000:raise ValueError('too large')
        page=Page();page.feed(data.decode(response.headers.get_content_charset() or 'utf-8',errors='replace'))
        return page

def matching_evidence(title,body):
    # Require a non-generic identifier from the lead and an offer signal nearby.
    # This only supports relevant issuer evidence, not guaranteed redemption.
    tokens=[x for x in re.findall(r'[A-Za-z][A-Za-z0-9.+-]{2,}|[\u4e00-\u9fff]{2,}',title) if not STOP.match(x)]
    body=body.lower()
    # Numeric advertised prices/percentages must occur in official evidence.
    claims=re.findall(r'(?:[¥￥$]\s*\d+(?:\.\d+)?|\d+(?:\.\d+)?\s*(?:元|%|折)|满\s*\d+\s*(?:减|-)\s*\d+)',title)
    norm=lambda s:re.sub(r'\s+','',s).replace('￥','¥')
    if any(norm(claim) not in norm(body) for claim in claims):return False
    for t in tokens[:25]:
        if re.fullmatch(r'[\u4e00-\u9fff]+',t):
            ts=[t[i:i+4] for i in range(max(0,len(t)-3))] if len(t)>=4 else []
            ts=[x for x in ts if not OFFER.search(x)]
        else:ts=[t.lower()]
        for token in ts:
            m=re.search(re.escape(token),body)
            if m and OFFER.search(body[max(0,m.start()-350):m.end()+350]):return True
    return False

# A second discovery route, never a substitute for fetching issuer evidence.
ALIASES=(('京东','jd.com'),('淘宝','taobao.com'),('天猫','tmall.com'),('美团','meituan.com'),
 ('饿了么','ele.me'),('爱奇艺','iqiyi.com'),('腾讯视频','v.qq.com'),('哔哩哔哩','bilibili.com'),
 ('Steam','steampowered.com'),('Epic','epicgames.com'),('OpenRouter','openrouter.ai'),
 ('AWS','aws.amazon.com'),('GitHub','github.blog'),('Cloudflare','cloudflare.com'),
 ('Azure','microsoft.com'),('阿里云','aliyun.com'),('腾讯云','cloud.tencent.com'),
 ('火山引擎','volcengine.com'),('DeepSeek','deepseek.com'),('Claude','anthropic.com'),
 ('OpenAI','openai.com'),('JetBrains','jetbrains.com'),('瑞幸','lkcoffee.com'),('麦当劳','mcdonalds.com.cn'),('肯德基','kfc.com.cn'),('星巴克','starbucks.com.cn'))
@lru_cache(maxsize=100)
def search_issuer(title):
    for alias,domain in ALIASES:
        if alias.lower() not in title.lower():continue
        q='site:'+domain+' '+title[:100]
        url='https://www.bing.com/search?'+urlencode({'q':q,'format':'rss'})
        try:
            req=Request(url,headers={'User-Agent':'ResourceRadar/1.0 (public issuer index)','Accept':'application/rss+xml'})
            with build_opener(NoRedirect()).open(req,timeout=6) as res:
                raw=res.read(350001)
            if len(raw)>350000:return ()
            root=ET.fromstring(raw)
            out=[]
            for item in root.findall('.//item')[:12]:
                link=official_url(item.findtext('link') or '')
                h=urlsplit(link).hostname if link else None
                if h and (h==domain or h.endswith('.'+domain)) and link not in out:out.append(link)
                if len(out)>=2:break
            return tuple(out)
        except Exception:return ()
    return ()

def verify_offer(row,reader=read_page,searcher=search_issuer):
    # Government candidates have already passed the separate official original gate.
    if row['source']=='zj-policy-index':return {'status':'government_original','url':row['url']}
    original=official_url(row['url'])
    observed=row.get('issuer_observed_at')
    try:
        fresh=dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=24)<=dt.datetime.fromisoformat(observed)<=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=5)
    except (ValueError,TypeError):fresh=False
    if row['source'] in DIRECT and original and fresh:
        # These adapters directly query the issuer's own feed/API. No inference of eligibility.
        return {'status':'issuer_feed','url':original}
    targets=[]
    if original:targets.append(original)
    for u in re.findall(r'https://[^\s<>"，。；]+',row.get('summary','')):
        v=official_url(u.rstrip(').,;'))
        if v and v not in targets:targets.append(v)
    # Community source URL is validated by review.safe_url before this call.
    source_failed=False
    if not targets and not row['source'].startswith('xhs-'):
        try:
            source_page=reader(row['url'])
            for link in source_page.links:
                v=official_url(urljoin(row['url'],link))
                if v and v not in targets:targets.append(v)
                if len(targets)>=3:break
        except Exception:source_failed=True
    if not targets:
        targets.extend(searcher(row['title']))
    if not targets:return {'status':'source_unreachable' if source_failed else 'no_official_link'}
    failed=0
    for url in targets[:3]:
        try:
            page=reader(url)
            body=' '.join(page.text)[:100000]
            if matching_evidence(row['title'],body):
                signal=OFFER.search(body)
                start=max(0,signal.start()-250) if signal else 0
                return {'status':'issuer_page','url':url,'excerpt':body[start:start+1500]}
        except Exception:failed+=1
    return {'status':'issuer_unreachable' if failed==min(len(targets),3) else 'issuer_mismatch'}

def verify_batch(rows,workers=6):
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(verify_offer,rows))
