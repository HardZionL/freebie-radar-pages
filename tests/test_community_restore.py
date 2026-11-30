import datetime as dt
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from review import retain_reviewed,merge_reviewed_days,community_source_allowed,recovery_inputs,UTC
class CommunityRestore(unittest.TestCase):
    def test_reviewed_community_survives_without_false_official_badge(self):
        now=dt.datetime(2026,11,30,tzinfo=UTC)
        row=dict(id='a',source='rss-smzdm',url='https://www.smzdm.com/p/123/',reviewStatus='ai-screened',firstSeen=now.isoformat())
        got=retain_reviewed([row],now)
        self.assertEqual(got['a']['evidenceStatus'],'community_source')
        self.assertNotIn('officialEvidence',got['a'])
        self.assertEqual(retain_reviewed([dict(row,reviewStatus='unverified')],now),{})
        self.assertEqual(retain_reviewed([dict(row,source='zj-policy-index')],now),{})
        self.assertEqual(len(merge_reviewed_days([[dict(date='2026-11-29',items=[row])]],now)),1)
        self.assertFalse(community_source_allowed('aws-official-ai'))
        self.assertFalse(community_source_allowed('zj-policy-index'))
        self.assertTrue(community_source_allowed('xhs-public-index'))
    def test_historical_unreviewed_leads_only_queued(self):
        now=dt.datetime(2026,11,30,tzinfo=UTC)
        lead=dict(source='rss-smzdm',title='优惠券',url='https://www.smzdm.com/p/123/',reviewStatus='unverified',firstSeen=now.isoformat())
        self.assertEqual(len(recovery_inputs({'shoppingLeads':[lead]},now)),1)
        self.assertEqual(retain_reviewed([lead],now),{})
if __name__=='__main__':unittest.main()
