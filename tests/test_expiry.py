import datetime as dt,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from expiry import explicit_deadline,deadline,is_expired,annotate,UTC
from review import candidate
class ExpiryTests(unittest.TestCase):
    def test_day_and_hour_boundaries(self):
        now=dt.datetime(2026,12,1,5,tzinfo=UTC)
        self.assertEqual(explicit_deadline('活动截止2026年12月1日',now),dt.datetime(2026,12,1,16,tzinfo=UTC))
        self.assertEqual(explicit_deadline('报名截止时间：12月1日12:00',now),dt.datetime(2026,12,1,4,tzinfo=UTC))
        self.assertTrue(is_expired({'title':'报名截止时间：12月1日12:00'},now))
        self.assertFalse(is_expired({'validThrough':'2026-12-01'},now))
        self.assertTrue(is_expired({'validThrough':'2026-12-01'},dt.datetime(2026,12,1,16,tzinfo=UTC)))
    def test_adjacent_clock_variants(self):
        now=dt.datetime(2026,12,1,5,tzinfo=UTC)
        for text in ('报名截止时间：12月1日12:00','活动截止12月1日 12:00','兑换截止12月1日12时','领取截止2026-12-01 12:00','12月1日12:00报名截止'):
            self.assertEqual(explicit_deadline(text,now),dt.datetime(2026,12,1,4,tzinfo=UTC),text)
        self.assertEqual(explicit_deadline('活动截止12月11日12时30分',now),dt.datetime(2026,12,11,4,30,tzinfo=UTC))
        self.assertEqual(explicit_deadline('11月30日-12月3日奶茶活动汇总',now),dt.datetime(2026,12,3,16,tzinfo=UTC))
    def test_no_invented_deadline(self):
        now=dt.datetime(2026,12,1,5,tzinfo=UTC)
        for text in ('12月1日发布新品','截至11月30日销量突破百万','奶茶优惠活动','活动截止12月1日；领取截止12月3日'):
            self.assertIsNone(explicit_deadline(text,now),text)
        self.assertFalse(is_expired({'title':'长期政策参考'},now))
        self.assertTrue(is_expired({'status':'报名已截止 · 官方历史公告'},now))
        self.assertFalse(is_expired({'status':'报名是否已截止须核实'},now))
    def test_candidate_and_historical_annotate(self):
        now=dt.datetime(2026,12,1,5,tzinfo=UTC)
        row=dict(source_id='rss-smzdm',title='商品优惠活动截止2026年11月30日',url='https://www.smzdm.com/p/12345/',summary='公开促销',published_at='2026-11-30T00:00:00Z')
        self.assertIsNone(candidate(row,now))
        self.assertEqual(annotate({'title':'限免延期至12月31日','published':'2026-12-01T00:00:00Z'},now)['expires'],'2026-12-31T16:00:00+00:00')
if __name__=='__main__':unittest.main()
