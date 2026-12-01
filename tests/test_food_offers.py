import datetime as dt,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from food_offers import high_value,BRANDS
from collect_food_offers import canonical,verify,expired_title,discovery_queries
from review import candidate,fair_order,UTC
class FoodOffers(unittest.TestCase):
    def test_high_value_only(self):
        self.assertGreaterEqual(len(BRANDS),50)
        for title in ('瑞幸新客0元兑换咖啡','沪上阿姨1元喝新品奶茶','霸王茶姬买一送一','古茗5元无门槛券','茶百道满20减10','喜茶券后8.9元一杯'):
            self.assertIsNotNone(high_value(title),title)
        for title in ('瑞幸普通8折券','蜜雪冰城常规4元柠檬水','沪上阿姨抽奖免费喝','古茗最高100元优惠','茶百道满30减5','库迪9.9元常规售价','咖啡机免费领取','星巴克第二杯半价'):
            self.assertIsNone(high_value(title),title)
    def test_canonical_and_fresh_article(self):
        now=dt.datetime(2026,11,30,8,tzinfo=UTC)
        url='https://hz.bendibao.com/youhui/20261130/123456.shtm'
        self.assertEqual(canonical(url+'?tracking=x'),('food-local-news',url))
        self.assertIsNone(canonical('https://bendibao.com.evil.test/youhui/123.shtm'))
        self.assertIsNone(canonical('https://hz.bendibao.com/youhui/type9/'))
        r=('沪上阿姨1元喝新品奶茶',url,'')
        self.assertIsNotNone(verify(r,now,lambda _: '<meta property="article:published_time" content="2026-11-30"><p>沪上阿姨活动，1元喝。</p>'))
        self.assertIsNone(verify(r,now,lambda _: '<meta property="article:published_time" content="2025-11-30"><p>沪上阿姨活动。</p>'))
        self.assertTrue(expired_title('11月25日-29日奶茶免费喝',now))
    def test_core_every_round_and_summary_evidence(self):
        for h in range(24):
            for m in (0,30):
                queries=discovery_queries(dt.datetime(2026,11,30,h,m,tzinfo=UTC))
                self.assertEqual(sum(k=='core' for k,_ in queries),3)
                self.assertTrue(any('瑞幸' in q for _,q in queries))
                self.assertTrue(any('沪上阿姨' in q for _,q in queries))
        now=dt.datetime(2026,11,30,8,tzinfo=UTC)
        url='https://feng.ifeng.com/c/8yTHT989sEh'
        article='<meta property="article:published_time" content="2026-11-30"><p>瑞幸抽奖免单。</p><p>沪上阿姨限时活动1元喝奶茶。</p>'
        row=verify(('奶茶优惠活动汇总',url,''),now,lambda _:article)
        self.assertIsNotNone(row)
        self.assertIn('沪上阿姨',row['summary'])
        chance=verify(('瑞幸免单活动',url,''),now,lambda _: '<meta property="article:published_time" content="2026-11-30"><p>瑞幸抽奖有机会免费喝咖啡。</p>')
        self.assertIsNotNone(chance)
        self.assertEqual(candidate(chance,now)['foodDeal'],'needs_review')
        self.assertEqual(high_value('沪上阿姨新品活动','沪上阿姨限时1元喝奶茶'), 'low_price')
        self.assertIsNone(high_value('瑞幸普通8折券','瑞幸抽奖有机会免费喝咖啡'))
    def test_review_gate(self):
        now=dt.datetime(2026,11,30,8,tzinfo=UTC)
        row=dict(source_id='food-local-news',url='https://hz.bendibao.com/youhui/20261130/123456.shtm',title='沪上阿姨1元喝新品奶茶',summary='公开活动',category='goods',published_at=now.isoformat())
        c=candidate(row,now)
        self.assertEqual(c['foodDeal'],'low_price')
        self.assertIsNone(candidate(dict(row,title='沪上阿姨普通8折券'),now))
        self.assertEqual(fair_order({c['id']:c},6)[0]['id'],c['id'])
        self.assertEqual(candidate(dict(row,title='沪上阿姨福利汇总',summary='活动期间免费兑换奶茶，抽奖中奖后到账'),now)['foodDeal'],'needs_review')
        self.assertIsNotNone(candidate(dict(row,title='新品活动资讯',summary='沪上阿姨限时1元喝奶茶'),now))
if __name__=='__main__':unittest.main()
