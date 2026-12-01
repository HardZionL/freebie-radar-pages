import datetime as dt
import json
import unittest
from pathlib import Path
from sys import path
path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from collect_zhejiang_policy import (
 canonical_gov,parse_index,classify_policy,city_sources,searches,UTC,MAX_PER_RUN,
)
from review import load_policy_references, load_city_directory, safe_url, ROOT

class TestZhejiangElevenCities(unittest.TestCase):
    def test_all_11_municipal_domains_are_authoritative_and_distinct(self):
        cities=city_sources(ROOT)
        names=['杭州','宁波','温州','嘉兴','湖州','绍兴','金华','衢州','舟山','台州','丽水']
        self.assertEqual([c['name'] for c in cities],names)
        self.assertEqual(len({c['officialDomain'] for c in cities}),11)
        self.assertEqual(len(load_city_directory(ROOT)),11)
        now=dt.datetime(2026,11,30,5,tzinfo=UTC)
        queries=searches(now,ROOT)
        self.assertEqual(len(queries),13)
        self.assertEqual({c[0] for c in queries if c[0]!='省级'},set(names))
        self.assertEqual(sum(q[0]=='省级' for q in queries),2)
        self.assertTrue(all(q[1] in q[2] for q in queries))
        self.assertEqual(len(searches(now+dt.timedelta(hours=1))),13)
        self.assertNotEqual(queries[0][2],searches(now+dt.timedelta(days=1))[0][2])
    def test_strict_official_urls(self):
        self.assertEqual(canonical_gov('https://www.ningbo.gov.cn/art/2026/11/2/abc.html?tracking=1'),
                         'https://www.ningbo.gov.cn/art/2026/11/2/abc.html')
        self.assertEqual(canonical_gov('https://zzb.huzhou.gov.cn/gbgz/2026/11/x.html'),
                         'https://zzb.huzhou.gov.cn/gbgz/2026/11/x.html')
        self.assertIsNone(canonical_gov('https://www.huzhou.gov.cn/gbgz/2026/x.html',
                                         expected_domain='ningbo.gov.cn'))
        for bad in ['https://zj.gov.cn.evil.test/notice','https://evil.gov.cn/art/2026/x.html',
                    'https://localhost/art/2026/a','http://www.ningbo.gov.cn/art/a',
                    'https://www.ningbo.gov.cn/private/people.pdf',
                    'javascript:alert(1)','https://www.xhs.com/art/2026/coupon']:
            self.assertIsNone(canonical_gov(bad),bad)
    def test_policy_and_civil_servant_categories_and_exclusions(self):
        self.assertEqual(classify_policy('浙江某市社会工作师证书奖励2026年度申请'), '社工证/持证津贴')
        self.assertEqual(classify_policy('2026高校毕业生就业创业补贴申领公告'), '大学生就业创业')
        self.assertEqual(classify_policy('2027年温州市各级机关单位考试录用公务员公告'), '公务员招录')
        self.assertEqual(classify_policy('2027年公开招聘聘任制公务员公告'), '公务员招录')
        self.assertEqual(classify_policy('2027年选调生招录公告'), '公务员招录')
        for title in ('某区事业单位公开招聘2027年人员','编外招聘文员和劳务派遣',
                      '公务员考试拟录用人员名单','招聘辅警待遇高于普通公务员',
                      '某招聘公告公务员考试辅导培训'):
            self.assertIsNone(classify_policy(title),title)
    def test_broad_benefit_categories(self):
        for title,kind in (('浙江育儿补贴申领公告','育儿生育/托育'),('杭州消费券发放公告','消费券/以旧换新'),('宁波医保补助申领','医疗医保/养老'),('金华学生助学金申领','教育助学')):
            self.assertEqual(classify_policy(title),kind)
    def test_external_search_index_is_only_a_lead(self):
        now=dt.datetime(2026,11,30,tzinfo=UTC)
        rss='''<rss><channel>
         <item><title>浙江2026社会工作师证书奖励政策</title><link>https://www.ningbo.gov.cn/art/2026/11/30/a.html</link><pubDate>Mon, 30 Nov 2026 02:00:00 +0000</pubDate></item>
         <item><title>宁波2027年公务员考试录用公告</title><link>https://www.ningbo.gov.cn/art/2026/11/30/b.html</link></item>
         <item><title>事业单位公开招聘人员公告</title><link>https://www.ningbo.gov.cn/art/2026/11/30/c.html</link></item>
         <item><title>2021年社工证补贴政策</title><link>https://www.ningbo.gov.cn/art/2021/a.html</link></item>
         <item><title>2027社会工作师奖励公示名单身份证</title><link>https://www.ningbo.gov.cn/art/2026/11/30/d.html</link></item>
         <item><title>2027考试录用公务员公告</title><link>https://www.hangzhou.gov.cn/art/2026/11/30/e.html</link></item>
        </channel></rss>'''
        out=parse_index(rss,now,city='宁波',expected_domain='ningbo.gov.cn')
        self.assertEqual(len(out),2)
        self.assertEqual({x['kind'] for x in out},{'policy','recruitment'})
        self.assertEqual({x['policyCity'] for x in out},{'宁波'})
        self.assertTrue(all(x['published_at'] is None for x in out))
        self.assertTrue(all(x['source_id']=='zj-policy-index' for x in out))
        self.assertLessEqual(MAX_PER_RUN,36)
    def test_original_and_new_references_never_claim_open_enrollment(self):
        seed=json.loads((ROOT/'bootstrap/zhejiang-policies.json').read_text())
        self.assertEqual(len(seed),6)
        references=load_policy_references(ROOT,dt.datetime(2026,11,30,tzinfo=UTC))
        self.assertEqual(len(references),6)
        self.assertEqual(sum(x['policyType']=='公务员招录' for x in references),3)
        self.assertTrue(all(x['reviewStatus']=='policy-reference' and x['quality']==0 for x in references))
        self.assertTrue(all(x.get('region','').startswith('浙江省') and x.get('conditions') for x in references))
        self.assertTrue(all('截止' in x['status'] for x in references if x['policyType']=='公务员招录'))
        self.assertTrue(all(safe_url(x['url'],x['source'])==x['url'] for x in references))
        next_year=load_policy_references(ROOT,dt.datetime(2027,1,2,tzinfo=UTC))
        self.assertNotIn('zj-policy-national',{x['source'] for x in next_year})

if __name__=='__main__':unittest.main()
