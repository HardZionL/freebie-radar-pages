"""Collect from openly accessible OFFICIAL Zhejiang government policy portals.

This is an alternative to search-engine RSS. Every potential article must be
fetched again from its original government-domain URL before it can enter
the paid AI screening queue. No login, cookies, browser automation or forms.
"""
import datetime as dt
import html
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor,as_completed
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from expiry import explicit_deadline
from collect_zhejiang_policy import canonical_gov,classify_policy,allow_roots,UTC

ROOT=Path(__file__).resolve().parents[1]
MAX_PAGE_BYTES=500_000
MAX_CHILDREN_PER_PORTAL=2
MAX_FINAL_PER_RUN=16

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        old=urlsplit(req.full_url);new=urlsplit(newurl)
        # Do not allow a government page to silently redirect into a commercial
        # or login system; no host change even between gov subdomains.
        if new.scheme!="https" or new.hostname!=old.hostname:
            return None
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def public_gov_page(url):
    p=urlsplit(url)
    host=(p.hostname or "").lower()
    if p.scheme!="https" or p.username or p.password or p.port or p.query or p.fragment:return False
    if not any(host==d or host.endswith("."+d) for d in allow_roots()):return False
    return bool(canonical_gov(url) or p.path=="/")

def get_html(url,getter=None):
    if not public_gov_page(url):raise ValueError("Non-government URL")
    if getter:return getter(url)
    req=Request(url,headers={"Accept":"text/html,application/xhtml+xml",
                              "User-Agent":"ResourceRadar/1.0 (public government documents only)"})
    with build_opener(SafeRedirect()).open(req,timeout=11) as f:
        if urlsplit(f.geturl()).hostname!=urlsplit(url).hostname:
            raise ValueError("Unexpected redirect")
        t=f.headers.get("Content-Type","")
        if t and not any(s in t.lower() for s in ("text/html","application/xhtml+xml")):
            raise ValueError("Not HTML")
        data=f.read(MAX_PAGE_BYTES+1)
        if len(data)>MAX_PAGE_BYTES:raise ValueError("HTML too large")
        content_type=f.headers.get_content_charset() or "utf-8"
        return data.decode(content_type,errors="replace")

class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.anchors=[];self.title=[];self.h1=[];self.body=[]
        self.href=None;self.text=[];self.tagstack=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        self.tagstack.append(tag)
        if tag in ("script","style","noscript"):self.skip+=1
        if tag=="a":self.href=dict(attrs).get("href");self.text=[]
    def handle_data(self,data):
        if self.skip:return
        t=" ".join(data.split())
        if not t:return
        if "title" in self.tagstack:self.title.append(t)
        if "h1" in self.tagstack:self.h1.append(t)
        if self.href is not None:self.text.append(t)
        if len(self.body)<1200:self.body.append(t)
    def handle_endtag(self,tag):
        if tag=="a" and self.href is not None:
            title=" ".join(self.text).strip()[:150]
            if title:self.anchors.append((title,self.href))
            self.href=None;self.text=[]
        if tag in ("script","style","noscript") and self.skip>0:self.skip-=1
        if tag in self.tagstack:
            # Government HTML is often malformed: pop only the last matched tag.
            j=len(self.tagstack)-1-self.tagstack[::-1].index(tag)
            del self.tagstack[j:]
    @classmethod
    def parse(cls,body):
        obj=cls();obj.feed(body);return obj

def portal_manifest(root=ROOT):
    info=json.loads((root/"bootstrap/zhejiang-official-portals.json").read_text(encoding="utf-8"))
    if not isinstance(info,list) or len(info)>24:raise ValueError("Unsafe portal manifest")
    for item in info:
        if item.get("kind") not in ("portal","article") or not public_gov_page(item.get("url","")):
            raise ValueError("Untrusted official portal entry")
        p=urlsplit(item["url"]);host=p.hostname.lower()
        if not (host==item.get("domain") or host.endswith("."+item.get("domain",""))):
            raise ValueError("Unapproved official portal domain")
        if item.get("city") not in {c["name"] for c in __import__("collect_zhejiang_policy").city_sources(root)}:
            raise ValueError("Unapproved Zhejiang locality")
    return info

def verify_article(url,city,title="",getter=None):
    # Only original government sites are used to confirm original publication.
    url=canonical_gov(url)
    if not url:return None
    try:
        raw=get_html(url,getter)
        page=Document.parse(raw)
        heading=" ".join(page.h1[:2])[:180] or " ".join(page.title[:2])[:180] or title
        body=" ".join(page.body)[:6000]
        if len(body)<90:return None
        category=classify_policy(heading,body[:300]) or classify_policy(title,body[:300])
        if not category:return None
        if not any(word in body for word in ("补贴","申领","资助","奖励","津贴","人才","考录","公务员","招聘","消费券","以旧换新","救助","减免","惠民","免费")):
            return None
        if category=="公务员招录" and not __import__("collect_zhejiang_policy").CIVIL_SIGNAL.search(heading):
            # A generic institution mentioning civil-service work in its body
            # is NOT evidence of a civil-service recruiting notice.
            return None
        return {"source_id":"zj-policy-index","title":heading if len(heading)>8 else title,
          "url":url,"summary":(
              "已从政府官方域名读取原文且标题与正文涉及招录；公务员/参公身份、薪酬待遇、报名是否仍开放须依据完整公告及职位表核实。"
              if category=="公务员招录" else
              "已从政府官方域名读取政策原文；具体补贴金额、资格、申领期限、地方执行口径须核对官方公告。"),
          "policyCity":city,"policyType":category,"kind":"recruitment" if category=="公务员招录" else "policy",
          "official_verified":True,"published_at":None,"expires_at":(end.isoformat() if (end:=explicit_deadline(heading) or explicit_deadline(body)) else None),
          "category":"other","price":None,"is_free":False,"score":0}
    except Exception as e:
        return None

def discover(manifest,fetcher=None):
    fetcher=fetcher or get_html
    prospects=[]
    def one(entry):
        local=[]
        url=entry["url"];city=entry["city"]
        if entry["kind"]=="article":
            local.append((city,url,entry["description"]))
            return local
        try:
            page=Document.parse(fetcher(url))
            links=0
            for title,raw in page.anchors[:400]:
                if not classify_policy(title):continue
                dest=canonical_gov(urljoin(url,raw),entry["domain"])
                if not dest or dest==url:continue
                local.append((city,dest,title));links+=1
                if links>=MAX_CHILDREN_PER_PORTAL:break
        except Exception as e:
            print(f"Official Zhejiang portal {city}: {type(e).__name__}; continuing",flush=True)
        return local
    with ThreadPoolExecutor(max_workers=2) as pool:
        for local in pool.map(one,manifest):prospects.extend(local)
    return prospects

def submitted_public_links(root,now,reader=None):
    """Unverified public submissions are discovery only. No login or bypass.
    Read once during daily policy collection, follow only allowlisted original
    Zhejiang government article links; never publish a WeChat claim itself."""
    from collect_zhejiang_policy import city_sources
    from collect_food_offers import fetch as public_fetch
    reader=reader or public_fetch
    try: seeds=json.loads((root/"bootstrap/policy-public-leads.json").read_text(encoding="utf-8"))
    except (OSError,ValueError):return []
    out=[]
    for entry in seeds[:5]:
        try:
            day=dt.date.fromisoformat(entry["submitted"])
            url=entry["url"];p=urlsplit(url)
            if (now.date()-day).days not in range(0,8):continue
            if p.scheme!="https" or p.hostname!="mp.weixin.qq.com" or p.username or p.password or p.port or p.query or p.fragment or not re.fullmatch(r"/s/[A-Za-z0-9_-]{8,64}",p.path):continue
            page=Document.parse(reader(url))
            for label,href in page.anchors[:300]:
                dest=canonical_gov(urljoin(url,href))
                if not dest:continue
                host=urlsplit(dest).hostname
                city=next((c["name"] for c in city_sources(root) if host==c["officialDomain"] or host.endswith("."+c["officialDomain"])),"省级")
                out.append((city,dest,label))
                if len(out)>=4:break
            print("POLICY_SUBMISSION "+json.dumps({"status":"official_links_found" if out else "no_official_links","links":len(out)}),flush=True)
        except Exception as exc:
            print("POLICY_SUBMISSION "+json.dumps({"status":"source_unavailable","reason":type(exc).__name__}),flush=True)
    return out[:4]

def main(path,now=None,fetcher=None,root=ROOT):
    now=now or dt.datetime.now(UTC)
    raw=json.loads(path.read_text(encoding="utf-8"))
    known={x.get("url") for x in raw.get("items",[])}
    entries=portal_manifest(root)
    prospects=submitted_public_links(root,now)+discover(entries,fetcher)
    unique=[];used=set()
    for city,url,title in prospects:
        if url not in known and url not in used:unique.append((city,url,title));used.add(url)
    found=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs={pool.submit(verify_article,url,city,title,fetcher):url for city,url,title in unique[:24]}
        for f in as_completed(jobs):
            r=f.result()
            if r and r["url"] not in known:found.append(r);known.add(r["url"])
    found.sort(key=lambda x:(x["policyCity"],x["url"]))
    raw["items"].extend(found[:MAX_FINAL_PER_RUN])
    path.write_text(json.dumps(raw,ensure_ascii=False),encoding="utf-8")
    print(f"Official Zhejiang portals: {len(entries)} monitored; {len(unique)} candidate links; "
          f"{len(found[:MAX_FINAL_PER_RUN])} verified government article leads",flush=True)
if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("usage: collect_official_portals.py candidates.json")
    main(Path(sys.argv[1]))
