import sys, unittest, datetime as dt
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from review import fair_order,review_batches,candidate,UTC
from verify_offers import official_url,verify_offer,matching_evidence
from collect_official_portals import portal_manifest
from types import SimpleNamespace
class CoverageEvidence(unittest.TestCase):
    def test_11_city_direct_portals(self):
        self.assertEqual(len({x['city'] for x in portal_manifest()}),11)
    def test_domain_and_user_content(self):
        self.assertIsNone(official_url('https://jd.com.evil.test/p/123'))
        self.assertIsNone(official_url('https://github.com/unknown/unknown'))
        self.assertIsNone(official_url('https://www.jd.com/login/'))
        self.assertEqual(official_url('https://store.steampowered.com/app/123/?ref=x'),'https://store.steampowered.com/app/123/')
    def test_false_price_is_rejected(self):
        self.assertFalse(matching_evidence('Example discount $10','Example discount $20'))
        self.assertTrue(matching_evidence('Example discount $10','Example discount $10'))
    def test_community_lead_requires_official_confirmation(self):
        row={'source':'hn-offers','title':'Example free trial','url':'https://news.ycombinator.com/item?id=12345','summary':''}
        page=SimpleNamespace(links=['https://openai.com/example/'],text=[])
        fake=lambda u:page if 'ycombinator' in u else SimpleNamespace(links=[],text=['Example free trial'])
        self.assertEqual(verify_offer(row,fake,lambda _:())['status'],'issuer_page')
        self.assertEqual(verify_offer(row,lambda _:SimpleNamespace(links=[],text=[]),lambda _:())['status'],'no_official_link')
    def test_first_party_observation_must_be_fresh(self):
        row={'source':'steam-free','title':'Example','url':'https://store.steampowered.com/app/123/','summary':''}
        fail=lambda _:SimpleNamespace(links=[],text=[])
        self.assertEqual(verify_offer(row,fail,lambda _:())['status'],'issuer_mismatch')
        row['issuer_observed_at']=dt.datetime.now(UTC).isoformat()
        self.assertEqual(verify_offer(row,fail,lambda _:())['status'],'issuer_feed')
    def test_fairness_and_separate_prompts(self):
        now=dt.datetime.now(UTC).isoformat()
        rows={}
        for i in range(18):
            src='rss-smzdm' if i<15 else ('hn-offers' if i==15 else 'rss-meta-appinn')
            rows[str(i)]={'id':str(i),'source':src,'title':'Example free trial','hint':'shopping' if i<15 else 'ai','offerType':'product','published':now,'fingerprint':str(i)}
        order=fair_order(rows,6)
        self.assertEqual(len({x['source'] for x in order[:3]}),3)
        mixed=order+[dict(order[0],source='zj-policy-index')]
        self.assertTrue(all(len({x['source']=='zj-policy-index' for x in batch})==1 for batch in review_batches(mixed)))
if __name__=='__main__':unittest.main()
