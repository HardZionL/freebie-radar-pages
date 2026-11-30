"""Official-domain Zhejiang policy/civil-service discovery for all 11 cities.

Search engine RSS is only an index. It cannot prove an application is currently
open, nor authenticate the exact benefits or civil-service employment status.
This program never submits government forms, fetches arbitrary sites, or uses
a login, personal data, tokens or paid APIs.
"""
import datetime as dt
import html as html_lib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor,as_completed
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode,urlsplit,urlunsplit,urljoin
from html.parser import HTMLParser
from urllib.request import Request,build_opener,HTTPRedirectHandler
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
BING="https://www.bing.com/search"
UTC=dt.timezone.utc
MAX_BYTES=350_000
MAX_PER_RUN=36
MAX_PER_CITY=3
EXTRA_ROOTS=("zj.gov.cn","zhejiang.chinatax.gov.cn",
             "zyshgzb.gov.cn","gwy.zjks.gov.cn","wzdj.gov.cn","chinajob.mohrss.gov.cn","hhtz.gov.cn","gongshu.gov.cn","ninghai.gov.cn")
POLICY_SIGNAL=re.compile(
    r"(?:社会工作师|助理社会工作师|社工证|高级社会工作师|职业资格|职业技能|技能提升|"
    r"技能培训|职称|人才引进|硕士|博士|高校毕业生|应届毕业生|大学生|青年人才|"
    r"毕业生|就业创业|创业担保贷款|租房|购房|人才安家|灵活就业|青年发展|社保|医疗|育儿|生育|养老|残疾|困难群体|消费|住房|技能人才).{0,24}"
    r"(?:补贴|补助|津贴|奖励|减免|资助|贴息|申领|扶持|政策|申请|领取)|"
    r"(?:补贴|补助|津贴|奖励|减免|资助|贴息).{0,24}"
    r"(?:社工|技能|培训|人才|毕业生|大学生|求职|创业|就业|社保|育儿|养老|住房|医疗|消费)|"
    r"职业培训补贴|求职创业补贴|生活补贴|创业资助|消费补贴|育儿补贴|社保补贴|财政补贴|培训消费券",re.I)
CIVIL_SIGNAL=re.compile(
    r"考试录用公务员|公务员考试录用|公务员招录|公开招录公务员|"
    r"面向社会招录公务员|公务员录用公告|聘任制公务员.{0,8}(?:招聘|招录|公告)|"
    r"选调生.{0,12}(?:招录|选调|公告)|"
    r"参照公务员法管理.{0,14}(?:招录|考试录用|公告)|"
    r"(?:参照公务员待遇|公务员同等待遇|按公务员工资待遇)",re.I)
REJECT=re.compile(
    r"补贴.{0,14}公示|发放名单|拨付名单|公示名单|拟录用人员|录用公示|成绩公示|人员名单|身份证|手机号|个人信息|"
    r"考试作弊|培训机构|辅导培训|诈骗|骗局|征求意见稿|办理情况答复|"
    r"笔试成绩|面试成绩|资格复审名单|评审结果公示|应聘人员名单",re.I)
NON_CIVIL=re.compile(r"事业单位公开招聘|事业编招聘|编外招聘|劳务派遣|"
                     r"合同制招聘|派遣人员|招聘辅警|招聘专职消防员",re.I)
# Broad single-word search, STRICT official-domain and title classification.
# Bing interprets long whitespace-separated queries as AND terms and otherwise
# hides legitimate subsidy / recruitment notices from public RSS altogether.
TOPIC_QUERIES=(
    "补贴",
    "人才",
    "公务员",
)
PROVINCE_QUERIES=(
    ("gwy.zjks.gov.cn","公务员"),
    ("zj.gov.cn","补贴"),
)
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def city_sources(root=ROOT):
    raw=json.loads((root/"bootstrap/zhejiang-cities.json").read_text(encoding="utf-8"))
    names=("杭州","宁波","温州","嘉兴","湖州","绍兴","金华","衢州","舟山","台州","丽水")
    domains=("hangzhou.gov.cn","ningbo.gov.cn","wenzhou.gov.cn","jiaxing.gov.cn",
             "huzhou.gov.cn","sx.gov.cn","jinhua.gov.cn","quzhou.gov.cn",
             "zhoushan.gov.cn","zjtz.gov.cn","lishui.gov.cn")
    if len(raw)!=11 or [(x.get("name"),x.get("officialDomain")) for x in raw]!=list(zip(names,domains)):
        raise ValueError("Unexpected Zhejiang city domain registry")
    return raw

def allow_roots(root=ROOT):
    return tuple(x["officialDomain"] for x in city_sources(root))+EXTRA_ROOTS

def canonical_gov(url,expected_domain=None,root=ROOT):
    try:
        p=urlsplit(url.strip()); host=(p.hostname or "").lower()
        allowed=allow_roots(root)
        if p.scheme!="https" or p.username or p.password or p.port:
            return None
        if not any(host==r or host.endswith("."+r) for r in allowed):return None
        if expected_domain and not (host==expected_domain or host.endswith("."+expected_domain)):
            return None
        if not p.path or p.path=="/" or len(p.path)>380 or p.path.lower().endswith(
                (".pdf",".zip",".doc",".docx",".xlsx")):return None
        if re.search(r"[\\\r\n\x00]",p.path):return None
        return urlunsplit(("https",host,p.path,"",""))
    except (TypeError,ValueError,AttributeError):return None

def classify_policy(title,description=""):
    # Recruitment eligibility must be evident in the government result TITLE;
    # references to "公务员" merely within the summary do not count.
    if CIVIL_SIGNAL.search(title) and not REJECT.search(title):
        if NON_CIVIL.search(title) and not re.search(r"聘任制公务员|参照公务员待遇",title):
            return None
        return "公务员招录"
    if REJECT.search(title):return None
    text=title+" "+description[:220]
    if not POLICY_SIGNAL.search(text):return None
    if re.search(r"社工证|社会工作师|持证社区工作者|社会工作人才",text):return "社工证/持证津贴"
    if re.search(r"技能|职业资格|职业培训|职称",text):return "职业资格/技能"
    if re.search(r"创业|就业创业|大学生|高校毕业生|应届毕业生",text):return "大学生就业创业"
    return "人才引进/其他补贴"

def parse_index(xml,now,city=None,expected_domain=None,root=ROOT):
    parsed=ET.fromstring(xml)
    found=[];seen=set()
    for item in parsed.findall(".//item")[:40]:
        url=canonical_gov(item.findtext("link",""),expected_domain,root)
        title=" ".join(html_lib.unescape(item.findtext("title","") or "").split())[:180]
        desc=re.sub(r"<[^>]{0,900}>"," ",item.findtext("description","") or "")
        desc=" ".join(html_lib.unescape(desc).split())[:320]
        kind=classify_policy(title,desc)
        if not url or not title or not kind or url in seen:continue
        years=[int(n) for n in re.findall(r"(?<!\d)20(?:1\d|2\d|3\d)(?!\d)",title)]
        if years and max(years)<now.year-1:continue
        indexed=item.findtext("pubDate","")
        try:
            stamp=parsedate_to_datetime(indexed).astimezone(UTC)
            if stamp<now-dt.timedelta(days=30) or stamp>now+dt.timedelta(days=1):continue
        except (TypeError,ValueError,IndexError,OverflowError):pass
        # Do not use RSS index timestamps as legislative or recruitment dates.
        found.append({
          "source_id":"zj-policy-index","title":title,"url":url,
          "summary":("政府域名公开索引的公务员/参公等招录线索；职位表、编制身份、待遇和报名期限必须以招录机关官方公告核对。"
                     if kind=="公务员招录" else
                     "浙江政府域名公开索引的政策补贴线索；金额、地区、证书目录、适用资格和受理期限均未自动核验，须以政府原文为准。"),
          "policyCity":city or "省级","policyType":kind,
          "kind":"recruitment" if kind=="公务员招录" else "policy",
          "published_at":None,"expires_at":None,"category":"other",
          "price":None,"is_free":False,"score":0,
        })
        seen.add(url)
        if len(found)>=MAX_PER_CITY:break
    return found

def fetch_index(query,opener=None):
    url=BING+"?"+urlencode({"q":query,"format":"rss"})
    req=Request(url,headers={
       "Accept":"application/rss+xml,application/xml",
       "User-Agent":"ResourceRadar/1.0 (Zhejiang official policy index; no login)"})
    with (opener or build_opener(NoRedirect())).open(req,timeout=12) as r:
        host=urlsplit(r.geturl())
        if host.scheme!="https" or host.hostname not in ("www.bing.com","bing.com"):
            raise ValueError("Unexpected search RSS host")
        data=r.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES:raise ValueError("Oversized search RSS")
        return data.decode("utf-8",errors="replace")

def searches(now,root=ROOT):
    # Scan all 11 city official portals every hour with one short query.
    # Across three hours cover subsidies, talent and public-service recruitment.
    # Detailed topic relevance is determined AFTER official-domain validation.
    topic=TOPIC_QUERIES[now.hour%len(TOPIC_QUERIES)]
    out=[(c["name"],c["officialDomain"],f"site:{c['officialDomain']} {topic}")
         for c in city_sources(root)]
    # Provincial civil-service and subsidies checked at least every hour too.
    out.extend(("省级",domain,"site:"+domain+" "+q)
               for domain,q in PROVINCE_QUERIES)
    return out


# Official landing pages are discovery sources, never evidence by themselves.
DIRECT_PORTALS=(
    ("省级","https://rlsbt.zj.gov.cn/"),
    ("省级","https://gwy.zjks.gov.cn/"),
    ("省级","https://chinajob.mohrss.gov.cn/"),
    ("杭州","https://qinqing.hangzhou.gov.cn/"),
    ("宁波","https://qf.ningbo.gov.cn/qfpt/fwbk/zcfw/index.html"),
    ("宁波","https://nhrc.ninghai.gov.cn/"),
    ("绍兴","https://latc.rsj.sx.gov.cn/"),
)
class PublicHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.links=[];self.href=None;self.parts=[];self.title=[];self.in_title=False;self.body=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","noscript"):self.skip+=1
        if tag=="a":
            self.href=dict(attrs).get("href");self.parts=[dict(attrs).get("title") or ""]
        if tag in ("title","h1"):self.in_title=True
    def handle_data(self,data):
        if self.href:self.parts.append(data)
        if self.in_title:self.title.append(data)
        if not self.skip and len(self.body)<10000:self.body.append(data)
    def handle_endtag(self,tag):
        if tag in ("script","style","noscript"):self.skip=max(0,self.skip-1)
        if tag=="a" and self.href:
            self.links.append((self.href," ".join(" ".join(self.parts).split())))
            self.href=None;self.parts=[]
        if tag in ("title","h1"):self.in_title=False

def fetch_public_html(url,root=ROOT):
    p=urlsplit(url)
    if p.scheme!="https" or p.username or p.password or p.port or not any(
        p.hostname==h or (p.hostname or "").endswith("."+h) for h in allow_roots(root)):
        raise ValueError("not an approved public government host")
    req=Request(url,headers={"User-Agent":"ResourceRadar/1.0 (public policy monitoring)","Accept":"text/html"})
    with build_opener(NoRedirect()).open(req,timeout=8) as res:
        if "html" not in res.headers.get("Content-Type","").lower():raise ValueError("not HTML")
        data=res.read(900_000)
        charset=res.headers.get_content_charset() or "utf-8"
        try:html=data.decode(charset,errors="replace")
        except LookupError:html=data.decode("utf-8",errors="replace")
    parser=PublicHTML();parser.feed(html);return parser

def direct_discovery(city,portal,root=ROOT,fetcher=fetch_public_html):
    page=fetcher(portal,root);found=[]
    for href,title in page.links:
        if not title or len(title)<8 or REJECT.search(title):continue
        kind=classify_policy(title)
        url=canonical_gov(urljoin(portal,href),root=root)
        if not kind or not url or not re.search(r"\.(?:html?|shtml)$",urlsplit(url).path,re.I):continue
        if url==portal or re.search(r"/(?:index|list)\.(?:html?|shtml)$",url,re.I):continue
        found.append(dict(source_id="zj-policy-index",title=title[:180],url=url,
            summary="政府公开门户直接发现的政策线索，待官方正文核验与AI审核。",
            policyCity=city,policyType=kind,kind="recruitment" if kind=="公务员招录" else "policy",
            published_at=None,expires_at=None,category="other",price=None))
        if len(found)>=8:break
    return found

def verify_original(record,root=ROOT,fetcher=fetch_public_html):
    """Fail closed: an accessible official HTML title must match policy topic."""
    try:page=fetcher(record["url"],root)
    except Exception:return None
    title=" ".join(" ".join(page.title).split())[:220]
    topic=classify_policy(title)
    if not topic or topic!=record["policyType"] or REJECT.search(title):return None
    body=" ".join(" ".join(page.body).split())
    if len(body)<200 or (not CIVIL_SIGNAL.search(body) if topic=="公务员招录" else not POLICY_SIGNAL.search(body)):return None
    # A title match is source authentication, not a finding of eligibility or current application status.
    r=dict(record);r["title"]=title[:180]
    r["summary"]="已访问官方原网页并核对标题及页面主题；金额、申领资格、报名状态和待遇仍须以官方正文和职位表为准。"
    return r

def main(path,now=None,root=ROOT,fetcher=None):
    now=now or dt.datetime.now(UTC);live=fetcher is None;fetcher=fetcher or fetch_index
    raw=json.loads(path.read_text(encoding="utf-8"))
    seen={str(x.get("url")) for x in raw.get("items",[])}
    all_rows=[];counts={}
    queries=searches(now,root)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(fetcher,q):(city,domain) for city,domain,q in queries}
        for f in as_completed(futures):
            city,domain=futures[f];found=[]
            try:
                found=parse_index(f.result(),now,city,domain,root)
            except Exception as e:
                print(f"Zhejiang official index {city}: {type(e).__name__} (skipped)",flush=True)
            counts[city]=counts.get(city,0)+len(found)
            for record in found:
                if record["url"] not in seen:
                    seen.add(record["url"]);all_rows.append(record)
    if live:
        # Initial public official leads found during real source research. They
        # still pass the exact same live verification and AI gate, never seed
        # the public site directly.
        for city,title,url in (
            ("杭州","2026年杭州重点群体社保补贴申领指南","https://www.hhtz.gov.cn/col/col1229244342/shbx/sbblfw/art/2026/art_46562e95263d4cf59c580645d8d8d25a.html"),
            ("省级","浙江：启动人工智能专项培训行动","https://chinajob.mohrss.gov.cn/h5/c/2026-11-26/650855.shtml"),
        ):
            topic=classify_policy(title) or "职业资格/技能"
            if url not in seen:
                all_rows.append(dict(source_id="zj-policy-index",title=title,url=url,summary="",policyCity=city,policyType=topic,kind="policy",published_at=None,expires_at=None,category="other",price=None))
                seen.add(url)
        portals=[(c["name"],c["url"]) for c in city_sources(root)]+list(DIRECT_PORTALS)
        direct_ok=direct_fail=0
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs={pool.submit(direct_discovery,city,url,root):(city,url) for city,url in portals}
            for future in as_completed(jobs):
                city,url=jobs[future]
                try:
                    found=future.result();direct_ok+=1
                    print(f"Policy direct {city}: {len(found)} matching links",flush=True)
                except Exception as e:
                    direct_fail+=1;print(f"Policy direct {city}: {type(e).__name__}",flush=True);continue
                for record in found:
                    if record["url"] not in seen:
                        seen.add(record["url"]);all_rows.append(record)
        verified=[]
        with ThreadPoolExecutor(max_workers=4) as pool:
            for result in pool.map(lambda r:verify_original(r,root),all_rows[:100]):
                if result:verified.append(result)
        print(f"Policy direct portals: {direct_ok} reached, {direct_fail} failed; official original titles confirmed: {len(verified)}/{len(all_rows)}",flush=True)
        all_rows=verified
    # An unordered concurrent fetch must not change deterministic output order.
    rank={c["name"]:i for i,c in enumerate(city_sources(root))}
    all_rows.sort(key=lambda x:(rank.get(x["policyCity"],11),x["url"]))
    raw["items"].extend(all_rows[:MAX_PER_RUN])
    path.write_text(json.dumps(raw,ensure_ascii=False),encoding="utf-8")
    print(f"Zhejiang 11-city government search: {len(queries)} official-domain queries;"
          f" {sum(counts.values())} eligible indexed links; {len(all_rows[:MAX_PER_RUN])} new policy/recruitment candidates;"
          " government index is NOT real-time eligibility or open application proof",flush=True)

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("usage: collect_zhejiang_policy.py candidates.json")
    main(Path(sys.argv[1]))
