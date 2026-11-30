import datetime as dt
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review import build_pending,candidate,iso,UTC
from collect_official_portals import public_gov_page,portal_manifest,discover,verify_article

class PendingAndOfficial(unittest.TestCase):
    def test_candidates_are_persistent_until_reviewed(self):
        now=dt.datetime(2026,11,30,tzinfo=UTC)
        entry={'source_id':'rss-smzdm','url':'https://www.smzdm.com/p/112233/',
               'title':'外卖通用优惠券 满30减15','summary':'公开活动，条件需核实',
               'category':'goods','published_at':iso(now)}
        first=build_pending([], [entry,entry], {}, {},now)
        self.assertEqual(len(first),1)
        self.assertEqual(len(build_pending(first,[],{}, {},now+dt.timedelta(hours=1))),1)
        self.assertEqual(first[0]['queued_at'],
                         build_pending(first,[],{}, {},now+dt.timedelta(hours=1))[0]['queued_at'])
        accepted=candidate(entry,now)
        self.assertEqual(build_pending(first,[],{}, {accepted['id']:accepted},now),[])
        self.assertEqual(build_pending(first,[],{accepted['fingerprint']:iso(now)}, {},now),[])
        self.assertEqual(build_pending(first,[],{}, {},now+dt.timedelta(days=8)),[])
    def test_official_leads_require_original_page_confirmation(self):
        now=dt.datetime(2026,11,30,tzinfo=UTC)
        lead={'source_id':'zj-policy-index','url':'https://www.ningbo.gov.cn/art/2026/11/notice.html',
              'title':'2026社会工作师持证补贴申请','summary':'索引不能直接作为核验',
              'kind':'policy','policyType':'社工证/持证津贴','policyCity':'宁波'}
        self.assertIsNone(candidate(lead,now))
        self.assertEqual(build_pending([], [lead], {}, {},now),[])
        lead['official_verified']=True
        self.assertIsNotNone(candidate(lead,now))
        self.assertEqual(len(build_pending([], [lead], {}, {},now)),1)
    def test_official_page_and_domain_restrictions(self):
        p=portal_manifest()
        self.assertGreaterEqual(len(p),6)
        self.assertTrue(public_gov_page('https://latc.rsj.sx.gov.cn/'))
        for bad in ['https://evil.gov.cn.fake.test/notice','http://www.ningbo.gov.cn/a.html',
                    'https://localhost/a.html','https://www.ningbo.gov.cn/login?next=abc']:
            self.assertFalse(public_gov_page(bad),bad)
        page='<html><body><a href="/art/2026/11/a.html">2026年高校毕业生就业创业补贴申领办法</a><a href="https://evil.test/p">2026社会工作师补贴</a></body></html>'
        found=discover([dict(city='宁波',domain='ningbo.gov.cn',
          url='https://www.ningbo.gov.cn/news/list.html',kind='portal')],
          fetcher=lambda _:page)
        self.assertEqual(len(found),1)
        self.assertEqual(found[0][1],'https://www.ningbo.gov.cn/art/2026/11/a.html')
    def test_direct_government_original_before_ai(self):
        html='''<html><head><title>2026高校毕业生就业创业补贴申领办法</title></head>
          <body><h1>2026高校毕业生就业创业补贴申领办法</h1>
          <p>申请补贴需要符合地方实际规定、毕业证书和有效社保记录、创业开展时间、材料审核以及有关申报证明要求，
          具体资格、发放金额、申领期限以当地政府实际文件为准。有关补助政策适用于规定的高校毕业生群体。</p></body></html>'''
        item=verify_article('https://www.ningbo.gov.cn/art/2026/11/policy.html',
                            '宁波',getter=lambda _:html)
        self.assertIsNotNone(item)
        self.assertTrue(item['official_verified'])
        self.assertEqual(item['policyCity'],'宁波')
        self.assertIsNone(verify_article('https://other.example/foo','宁波',getter=lambda _:html))
        fake='''<html><body><h1>2027年事业单位公开招聘公告</h1>
        <p>事业单位招聘教师，该职位不属于公务员编制，不实行参照公务员法管理，
        工作待遇和招聘人数以事业单位公告为准，要求另行核实。</p></body></html>'''
        self.assertIsNone(verify_article('https://www.huzhou.gov.cn/art/2026/staff.html',
                                         '湖州',getter=lambda _:fake))
if __name__=='__main__':unittest.main()
