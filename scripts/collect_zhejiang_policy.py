"""Keyless Zhejiang government-policy discovery, official domains only.

Bing RSS is a public index, not a Zhejiang government API. The RSS index date
is never assumed to be the legal announcement's original publication date.
Only validated public government URLs and conservative text become candidates;
the existing MiMo pipeline is a discovery filter, NOT an eligibility decision.
"""
import datetime as dt
import html as html_lib
import json
import re
import sys
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode,urlsplit,urlunsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
BING="https://www.bing.com/search"
QUERIES=(
  "site:rlsbt.zj.gov.cn 技能提升补贴 职业资格证书 2026",
  "site:ningbo.gov.cn 社会工作师 职业资格 奖励 补贴",
  "site:hangzhou.gov.cn 社会工作者 社工证 津贴 补贴",
  "site:zj.gov.cn 职业培训补贴 高校毕业生 2026",
)
GOV_ROOTS=("zj.gov.cn","ningbo.gov.cn","hangzhou.gov.cn",
 "zhejiang.chinatax.gov.cn","zyshgzb.gov.cn","gov.cn")
KEYWORDS=re.compile(r"技能提升补贴|职业培训补贴|职业资格.{0,12}(?:补贴|奖励|津贴)|"
                    r"社工.{0,9}(?:津贴|奖励|补贴)|社会工作.{0,14}(?:津贴|奖励|补贴)|"
                    r"持证.{0,9}(?:补助|奖励)|紧缺职业.{0,10}补贴|"
                    r"高校毕业生.{0,12}(?:补贴|资助)|求职创业补贴",re.I)
RISK=re.compile(r"公示名单|身份证号|人员名单|手机号|个人信息|征求意见稿|问卷调查|"
                r"被诈骗|非法|骗取|谨防|机构培训招生",re.I)
MAX_BYTES=350_000
MAX_PER_RUN=8
UTC=dt.timezone.utc

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def canonical_gov(url):
    try:
        p=urlsplit(url.strip())
        host=(p.hostname or "").lower()
        allowed=any(host==r or host.endswith("."+r) for r in GOV_ROOTS)
        if p.scheme!="https" or not allowed or p.username or p.password or p.port:
            return None
        if not p.path or p.path=="/" or len(p.path)>380 or p.path.lower().endswith((".pdf",".zip",".doc",".docx",".xlsx")):
            return None
        if re.search(r"[\\\r\n\x00]",p.path):return None
        return urlunsplit(("https",host,p.path,"",""))
    except (TypeError,ValueError,AttributeError):return None

def parse_index(xml,now):
    root=ET.fromstring(xml)
    entries=root.findall(".//item")
    result=[]
    for item in entries[:40]:
        url=canonical_gov(item.findtext("link",""))
        title=" ".join(html_lib.unescape(item.findtext("title","") or "").split())[:180]
        desc=re.sub(r"<[^>]{0,900}>"," ",item.findtext("description","") or "")
        desc=" ".join(html_lib.unescape(desc).split())[:300]
        if not url or not title or not KEYWORDS.search(title+" "+desc):
            continue
        if RISK.search(title):continue
        years=[int(y) for y in re.findall(r"20(?:1\d|2\d)",title)]
        if years and max(years)<now.year-1:continue
        pub=item.findtext("pubDate","")
        try:
            indexed=parsedate_to_datetime(pub).astimezone(UTC)
            if indexed<now-dt.timedelta(days=30) or indexed>now+dt.timedelta(days=1):
                continue
        except (ValueError,TypeError,OverflowError,IndexError):
            pass
        result.append({"source_id":"zj-policy-index","title":title,"url":url,
          "summary":"浙江政府公开网页索引的政策动态候选；仅供线索发现，"
                    "搜索引擎索引时间并非政策发布时间。具体适用城市、证书目录、金额、资格和申领日期均以政府原文为准。",
          "published_at":None,"expires_at":None,"category":"other","kind":"policy",
          "is_free":False,"price":None,"score":0})
        if len(result)>=MAX_PER_RUN:break
    return result

def fetch_index(query,opener=None):
    u=BING+"?"+urlencode({"q":query,"format":"rss"})
    req=Request(u,headers={"Accept":"application/rss+xml,application/xml",
     "User-Agent":"ResourceRadar/1.0 (public policy index; GitHub Pages)"})
    with (opener or build_opener(NoRedirect())).open(req,timeout=12) as res:
        p=urlsplit(res.geturl())
        if p.scheme!="https" or p.hostname not in ("bing.com","www.bing.com"):
            raise ValueError("Unexpected search endpoint")
        raw=res.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError("Government search RSS exceeds limit")
        return raw.decode("utf-8",errors="replace")

def main(path,now=None):
    now=now or dt.datetime.now(UTC)
    raw=json.loads(path.read_text(encoding="utf-8"))
    known={str(x.get("url")) for x in raw.get("items",[])}
    new=[]
    # One query every six-hour cycle, covers all four topics over 24 hours.
    query=QUERIES[(now.hour//6)%len(QUERIES)]
    try:
        rows=parse_index(fetch_index(query),now)
        for row in rows:
            if row["url"] in known:continue
            known.add(row["url"]);new.append(row)
        print(f"Zhejiang public government index: {len(rows)} eligible index links, {len(new)} new candidates",flush=True)
    except Exception as e:
        print("Zhejiang policy index unavailable ("+type(e).__name__+"); official reference cards remain available",flush=True)
    raw["items"].extend(new[:MAX_PER_RUN])
    path.write_text(json.dumps(raw,ensure_ascii=False),encoding="utf-8")

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("usage: collect_zhejiang_policy.py candidates.json")
    main(Path(sys.argv[1]))
