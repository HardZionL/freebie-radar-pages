"""Conservative explicit offer/registration deadline extraction (China local time).
Never treat publication dates, ordinary dates, or undated offers as expiry.
"""
import datetime as dt,re,unicodedata
from zoneinfo import ZoneInfo
UTC=dt.timezone.utc
TZ=ZoneInfo('Asia/Shanghai')
DATE=r'(?:(?P<y>20\d{2})\s*(?:年|[-/.])\s*)?(?P<m>\d{1,2})\s*(?:月|[-/.])\s*(?P<d>\d{1,2})(?:日|号)?(?!\d)'
CLOCK=r'(?:\s*(?:(?P<h>\d{1,2})[:：](?P<minute>\d{2})(?::(?P<second>\d{2}))?|(?P<hcn>\d{1,2})\s*[时点](?:(?P<mcn>\d{1,2})分)?))?'
PREFIX=r'(?:报名截止(?:时间)?|申领截止(?:时间)?|申请截止(?:时间)?|领取截止(?:时间)?|兑换截止(?:时间)?|活动截止(?:时间)?|截止(?:日期|时间)?|有效期(?:至|到|截至|截止)?|限免(?:延期)?至|限时至|活动(?:持续)?至|报名(?:持续)?至|领取(?:持续)?至|截止到|结束时间)\s*[:：]?\s*'
SUFFIX=r'\s*(?:报名截止|申领截止|申请截止|领取截止|兑换截止|活动截止|活动结束|截止|到期|失效|前(?:报名|领取|兑换|申请|申领))'
RANGE=r'(?:20\d{2}\s*年\s*)?\d{1,2}\s*月\s*\d{1,2}\s*(?:日|号)?\s*(?:[-—–~～至到])\s*'
PATTERNS=[re.compile(PREFIX+DATE+CLOCK),re.compile(DATE+CLOCK+SUFFIX),re.compile(RANGE+DATE+CLOCK)]
CLOSED=re.compile(r'(?:报名|申领|申请|领取|兑换|活动)(?:阶段|时间|期限|窗口)?(?:已截止|已结束|已关闭|已停止|已经结束|已经截止)|(?:已过期|活动已失效)')
def parse_timestamp(value):
    if not isinstance(value,str):return None
    try:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):
            day=dt.date.fromisoformat(value)
            return dt.datetime.combine(day+dt.timedelta(days=1),dt.time(),TZ).astimezone(UTC)
        x=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
        return (x if x.tzinfo else x.replace(tzinfo=TZ)).astimezone(UTC)
    except (ValueError,OverflowError):return None
def explicit_deadline(text,anchor=None):
    text=unicodedata.normalize('NFKC',str(text or ''))
    anchor=anchor or dt.datetime.now(UTC)
    local=anchor.astimezone(TZ).date()
    found=set()
    for rx in PATTERNS:
        if rx is PATTERNS[2] and not re.search(r'活动|优惠|免单|免费|领取|兑换|报名|申领|限免|促销|有效期',text):continue
        for m in rx.finditer(text):
            v=m.groupdict()
            try:
                month,day=int(v['m']),int(v['d'])
                year=int(v['y']) if v['y'] else local.year
                # Explicit ranges can cross the year boundary; use publication
                # year as anchor, not the time at which the browser is opened.
                if not v['y'] and local.month==12 and month==1:year+=1
                if not v['y'] and local.month==1 and month==12:year-=1
                d=dt.date(year,month,day)
                hour=v['h'] or v['hcn']
                if hour is None:
                    x=dt.datetime.combine(d+dt.timedelta(days=1),dt.time(),TZ)
                else:
                    h=int(hour);minute=int(v['minute'] or v['mcn'] or 0);second=int(v['second'] or 0)
                    if h==24 and minute==0 and second==0:
                        x=dt.datetime.combine(d+dt.timedelta(days=1),dt.time(),TZ)
                    else:x=dt.datetime.combine(d,dt.time(h,minute,second),TZ)
                found.add(x.astimezone(UTC))
            except (ValueError,OverflowError):continue
    # Multiple distinct deadlines can describe different events. Do not invent
    # a single global expiry for a round-up or unrelated policy stages.
    return next(iter(found)) if len(found)==1 else None
def deadline(row,now=None):
    anchor=parse_timestamp(row.get('published') or row.get('published_at') or row.get('firstSeen')) or now
    values=[parse_timestamp(row.get(k)) for k in ('expires','expires_at','validThrough')]
    values+=[explicit_deadline(row.get('title'),anchor)]
    # Do not use arbitrary summaries for multi-event roundups. Food evidence
    # and policy validity are retained source excerpts.
    if not re.search(r'汇总|合集|多家|多款',str(row.get('title',''))):
        values.append(explicit_deadline(row.get('foodEvidence') or row.get('summary'),anchor))
    values.append(explicit_deadline(row.get('validity'),anchor))
    values=[x for x in values if x]
    return min(values) if values else None
def is_expired(row,now):
    d=deadline(row,now)
    if d and d<=now:return True
    # Explicit closed registration in editorial status; never infer from a
    # disclaimer such as "是否已截止须核实".
    return bool(CLOSED.search(str(row.get('status',''))) and not re.search(r'是否|待核|未核|须核实|以.*为准',str(row.get('status',''))))
def annotate(row,now):
    out=dict(row);d=deadline(out,now)
    if d:out['expires']=d.isoformat()
    return out
