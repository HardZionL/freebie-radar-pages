"""Conservative dining promotion rules. No accounts, redemption or invented savings."""
import re, unicodedata

BRAND_GROUPS=(
 ('瑞幸','库迪','幸运咖','挪瓦咖啡','Manner','M Stand','Tims','星巴克','肯悦咖啡','皮爷咖啡'),
 ('蜜雪冰城','沪上阿姨','茶百道','古茗','霸王茶姬','喜茶','奈雪','茶颜悦色','爷爷不泡茶','茉莉奶白'),
 ('CoCo都可','一点点','1点点','益禾堂','书亦烧仙草','甜啦啦','乐乐茶','茉莉奶白'),
 ('7分甜','七分甜','柠季','LINLEE','丘大叔','茉酸奶','阿嬷手作','一只酸奶牛','一鸣真鲜奶吧','新时沏','悸动烧仙草'),
 ('麦当劳','肯德基','汉堡王','塔斯汀','华莱士','德克士','赛百味','必胜客','达美乐'),
 ('海底捞','绝味鸭脖','周黑鸭','袁记云饺','杨国福','张亮麻辣烫','DQ冰淇淋','好利来','鲍师傅','泸溪河','米村拌饭'),
)
BRANDS=tuple(dict.fromkeys(b for group in BRAND_GROUPS for b in group))
BRAND_RE=re.compile('|'.join((r'(?<![A-Za-z])'+re.escape(b)+r'(?![A-Za-z])' if b.isascii() else re.escape(b)) for b in sorted(BRANDS,key=len,reverse=True)),re.I)
GENERIC=re.compile(r'奶茶|茶饮|咖啡|饮品|餐饮|快餐|汉堡|冰淇淋|甜品|炸鸡|外卖|闪购')
RISK=re.compile(r'抽奖|抽选|抽签|中奖|随机|概率|最高可|最高得|最高领|至高|瓜分|拉人|返佣|代领|代充|进群|私信|刷单|账号|破解|返现|加盟|招聘|股价|财报|原材料|咖啡豆|咖啡机|奶茶粉|奶茶杯|二手')
FREE=re.compile(r'免费(?:领|喝|吃|兑|兑换|赠送)|免单|0\s*元(?:喝|吃|领|兑|兑换|券|购|饮品|奶茶|咖啡)|0元购|(?:生日|新客|新人|会员|学生)(?:免费|免单)')
BOGO=re.compile(r'买\s*(?:一|1)\s*(?:赠|送)\s*(?:一|1)|第二(?:杯|份|件)(?:免费|0\s*元)|两杯(?:只需|仅需|到手)\s*(?:[¥￥])?\d')
PRICE=re.compile(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(?:元|块)(?:\s*(?:喝|吃|购|领|兑|兑换|抢|秒杀|一杯|两杯|一份|饮品|咖啡|奶茶))?')
PROMO=re.compile(r'券后|到手|限时|秒杀|特价|活动|新人|新客|学生|生日|会员|补贴|专享|优惠|团购|兑换|立减|满减|红包|买一送一')
NO_MIN=re.compile(r'(?:(\d+(?:\.\d+)?)\s*元\s*无门槛|无门槛\s*(?:立减|抵扣|红包|优惠券)?\s*(\d+(?:\.\d+)?)\s*元)')
HALF=re.compile(r'满\s*(\d+(?:\.\d+)?)\s*(?:减|立减|-)\s*(\d+(?:\.\d+)?)')
LOWEST=re.compile(r'起(?:售|步)?|低至|最低|至低|最高')
PREMIUM=re.compile(r'星巴克|M Stand|Manner|Tims|皮爷咖啡|喜茶|奈雪|霸王茶姬|茉酸奶|阿嬷手作',re.I)
FOOD_SOURCES=('food-local-news','food-deals-index','food-media-index','food-wechat-public','food-official')

def normalize(value):
    return unicodedata.normalize('NFKC',str(value or ''))

def is_food(title):
    t=normalize(title)
    # Do not reclassify generic grocery or unrelated technology posts.
    return bool(BRAND_RE.search(t) or re.search(r'奶茶|茶饮|咖啡|饮品|餐饮券|炸鸡|汉堡|冰淇淋',t)) and not re.search(r'咖啡机|咖啡豆|速溶|挂耳|奶茶粉|杯子|吸管|财报|股价|加盟|招聘',t)

def _high_value_text(title):
    """Return a rule class or None. Price thresholds are editorial, not claims."""
    t=normalize(title)
    if not is_food(t):return None
    if RISK.search(t) or re.search(r'有机会|机会获得|奖品|付费开卡|储值|积分兑换|积分换购|免单概率|不保证|可能获得',t):return None
    # Deterministic offers only. No "up to", lottery, or random awards.
    if FREE.search(t):return 'free'
    if BOGO.search(t) and not re.search(r'两杯(?:只需|仅需|到手)',t):return 'bogo'
    for m in NO_MIN.finditer(t):
        if float(m.group(1) or m.group(2))>=5:return 'no_min'
    for m in HALF.finditer(t):
        threshold,discount=map(float,m.groups())
        if threshold>0 and threshold<=40 and discount>=5 and discount/threshold>=.5:return 'deep_cut'
    if LOWEST.search(t):return None
    # Only explicit per-serving or promotional price, not a bare amount off.
    for m in PRICE.finditer(t):
        value=float(m.group(1))
        before=t[max(0,m.start()-8):m.start()]
        after=t[m.end():m.end()+9]
        if re.search(r'满\s*$|减\s*$|省\s*$|抵\s*$|价值\s*$',before) or re.match(r'优惠券|代金券|红包|抵扣|立减|券包|减|起|折',after):continue
        if re.search(r'券后|到手|秒杀|特价|仅需|只需|实付',before) or (PROMO.search(t) or value<=1) and re.search(r'喝|吃|购|兑|抢|一杯|一份|饮品|咖啡|奶茶',m.group(0)+after):
            if value<=5:return 'low_price'
            if value<=9.9 and PREMIUM.search(t) and PROMO.search(t):return 'premium_low_price'
    return None

def high_value(title,summary=''):
    # Treat title and bounded evidence as separate claims. Do not join unrelated
    # amounts and brands, or turn lotteries into guaranteed offers.
    if not is_food(title) or RISK.search(normalize(title)) or re.search(r'有机会|奖品|付费开卡|储值|积分兑换|积分换购',normalize(title)):
        return None
    direct=_high_value_text(title)
    if direct:return direct
    for clause in re.split(r'[\n。；;！？]',normalize(summary)):
        if not clause or len(clause)>350:continue
        value=_high_value_text(clause)
        if value:return value
    return None

def is_food_source(source):
    return source in FOOD_SOURCES

# Discovery signals are intentionally broader than publication rules.
DISCOVERY_SIGNAL=re.compile(r'免单|免费(?:领|喝|吃|兑|兑换|赠送|派发)|(?<![\d.])0\s*元|买\s*[一1]\s*[送赠]\s*[一1]|第二(?:杯|份)免费|无门槛|(?:券后|到手|限时|秒杀|特价|实付|兑换).{0,12}\d+(?:\.\d+)?\s*元|(?:0\.01|0\.1|1|2\.9|3\.9|4\.9)\s*元(?:喝|吃|兑|购)')
CHANCE_SIGNAL=re.compile(r'抽奖|抽中|中奖|抽取|抽免单|随机|概率|猜拳|有机会|奖池|奖品|开奖|获胜')
PAY_SIGNAL=re.compile(r'付费抽|消费后抽|下单抽|储值|充值|付费开卡|积分换购|积分兑换')
def food_review_signal(title,summary=''):
    text=normalize(title+' '+summary)
    return bool((BRAND_RE.search(text) or GENERIC.search(text)) and DISCOVERY_SIGNAL.search(text)
                and not re.search(r'咖啡机|咖啡豆|奶茶粉|加盟|股价|财报|招聘|账号出售|代充',normalize(title)))
def food_public_gate(title,summary=''):
    text=normalize(title+' '+summary)
    if CHANCE_SIGNAL.search(text) or PAY_SIGNAL.search(text):return None
    direct=high_value(title,summary)
    if direct:return direct
    # A generic headline is allowed when the body itself names a brand and a qualifying offer.
    for clause in re.split(r'[\n。；;！？]',normalize(summary)):
        if len(clause)<=350:
            value=_high_value_text(clause)
            if value:return value
    return None
