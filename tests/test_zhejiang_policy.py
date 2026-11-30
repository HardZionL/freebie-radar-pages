import datetime as dt
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from collect_zhejiang_policy import canonical_gov,parse_index,KEYWORDS,UTC,MAX_PER_RUN
class ZhejiangPolicy(unittest.TestCase):
    def test_government_url_exact_domain_and_clean_parameters(self):
        self.assertEqual(canonical_gov("https://www.ningbo.gov.cn/art/2026/11/2/abc.html?tracking=123"),
                         "https://www.ningbo.gov.cn/art/2026/11/2/abc.html")
        self.assertEqual(canonical_gov("https://zhejiang.chinatax.gov.cn/art/2026/7/6/art_8409_84553.html"),
                         "https://zhejiang.chinatax.gov.cn/art/2026/7/6/art_8409_84553.html")
        for bad in ["https://gov.cn.evil.example/articles","http://www.ningbo.gov.cn/art/2026/a.html",
                    "https://evil.example/blog/benefits","https://localhost/art/a.html",
                    "https://www.ningbo.gov.cn/doc.pdf","javascript:alert(1)"]:
            self.assertIsNone(canonical_gov(bad),bad)
    def test_policy_rss_filters_old_fake_or_personal_records(self):
        now=dt.datetime(2026,11,30,tzinfo=UTC)
        content='''<rss><channel>
        <item><title>浙江 2026 社会工作师证书奖励政策</title><link>https://www.ningbo.gov.cn/art/2026/11/30/abc.html</link><pubDate>Mon, 30 Nov 2026 02:00:00 +0000</pubDate></item>
        <item><title>2021 社工证补贴政策</title><link>https://www.ningbo.gov.cn/art/2021/a.html</link></item>
        <item><title>社工证补贴公示名单含身份证</title><link>https://www.ningbo.gov.cn/art/2026/b.html</link></item>
        <item><title>2026 社工证奖励政策</title><link>https://example.com/not-government.html</link></item>
        </channel></rss>'''
        out=parse_index(content,now)
        self.assertEqual(len(out),1)
        self.assertEqual(out[0]["source_id"],"zj-policy-index")
        self.assertIsNone(out[0]["published_at"])
        self.assertEqual(out[0]["kind"],"policy")
        self.assertLessEqual(MAX_PER_RUN,8)
    def test_editorial_seed_has_source_and_no_grant_guarantee(self):
        seed=json.loads((Path(__file__).resolve().parents[1]/"bootstrap/zhejiang-policies.json").read_text())
        self.assertGreaterEqual(len(seed),3)
        for p in seed:
            self.assertTrue(canonical_gov(p["url"]))
            self.assertEqual(p["reviewStatus"],"policy-reference")
            self.assertEqual(p["quality"],0)
            self.assertTrue(p["region"].startswith("浙江省"))
            self.assertTrue(p["conditions"])
            self.assertTrue(p["application"])
        self.assertTrue(KEYWORDS.search("2026 社工证书奖励"))

if __name__=="__main__":unittest.main()
