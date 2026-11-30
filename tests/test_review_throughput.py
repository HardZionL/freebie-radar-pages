import datetime as dt
import json, os, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import review as r

def make_rows(n,now,offset=0):
    return [dict(source_id='rss-smzdm',url=f'https://www.smzdm.com/p/{900000+i+offset}/',
                 title=f'测试商品优惠价 {i+offset} 元',summary='公开活动说明',
                 category='goods',kind='deal',published_at=r.iso(now)) for i in range(n)]

class ReviewThroughput(unittest.TestCase):
    def test_limits_and_batches(self):
        self.assertEqual(r.review_limit(True,True),60)
        self.assertEqual(r.review_limit(False,True),120)
        self.assertEqual(r.review_limit(bootstrap=True),120)
        self.assertEqual(r.AI_WORKERS,6)
        now=dt.datetime.now(r.UTC)
        candidates={x['id']:x for x in (r.candidate(v,now) for v in make_rows(150,now))}
        for cap in (60,120):
            chosen=r.fair_order(candidates,cap)
            self.assertEqual(len(chosen),cap)
            self.assertEqual(len({x['id'] for x in chosen}),cap)
            self.assertEqual(len(r.review_batches(chosen)),cap//4)

    def test_six_workers_and_policy_first(self):
        now=dt.datetime.now(r.UTC)
        rows=[r.candidate(v,now) for v in make_rows(112,now)]
        policy=[dict(rows[i],id=f'policy-{i}',source='zj-policy-index',kind='policy') for i in range(8)]
        selected=r.fair_order({x['id']:x for x in policy+rows},120)
        self.assertEqual({x['id'] for x in selected[:8]}, {x['id'] for x in policy})
        lock=threading.Lock()
        gate=threading.Barrier(6)
        active=peak=policy_done=commercial_started=0
        def fake(batch,key,model):
            nonlocal active,peak,policy_done,commercial_started
            is_policy=batch[0]['source']=='zj-policy-index'
            assert all((x['source']=='zj-policy-index')==is_policy for x in batch)
            with lock:
                active+=1;peak=max(peak,active)
                if not is_policy:
                    assert policy_done==8
                    commercial_started+=1
                wait=not is_policy and commercial_started<=6
            try:
                if wait:gate.wait(timeout=5)
                time.sleep(.01)
                return {i:(True,4,'shopping','discount') for i in range(len(batch))}
            finally:
                with lock:
                    active-=1
                    if is_policy:policy_done+=len(batch)
        with patch.object(r,'review_with_retry',side_effect=fake):
            outcomes=list(r.run_review_batches(selected,'dummy','mock'))
        self.assertEqual(sum(len(b) for b,v,e in outcomes if e is None),120)
        self.assertEqual(peak,6)
        self.assertEqual(policy_done,8)

    def test_full_run_keeps_history_and_failed_batches(self):
        now=dt.datetime.now(r.UTC)
        raw=make_rows(144,now)
        old=r.candidate(make_rows(1,now,1000)[0],now)
        history=dict(id=old['id'],source=old['source'],title=old['title'],url=old['url'],
                     firstSeen=r.iso(now),published=r.iso(now),expires=None,
                     reviewStatus='ai-screened',bucket='shopping',quality=4,
                     offerType='product',reason='historical')
        date=(now.astimezone(r.TZ).date()-dt.timedelta(days=1)).isoformat()
        failed=set()
        lock=threading.Lock()
        def fake(batch,key,model):
            # Exactly one failed batch; all its rows must remain pending.
            with lock:
                if not failed:
                    failed.update(x['id'] for x in batch)
                    raise TimeoutError('synthetic timeout')
            return {i:(True,4,'shopping','discount') for i in range(len(batch))}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            r.save(root/'site/data.json',dict(items=[history],daily=[dict(date=date,items=[history])],communityRecoveryVersion=1))
            r.save(root/'state/pending.json',[])
            r.save(root/'raw.json',dict(items=raw,sources=[]))
            with patch.dict(os.environ,{'MIMO_API_KEY':'dummy','MIMO_MODEL':'mock'}), \
                 patch.object(sys,'argv',['review.py',str(root/'raw.json'),'--root',tmp,'--budgeted']), \
                 patch.object(r,'verify_batch',side_effect=lambda rows:[{'status':'no_official_link'} for _ in rows]), \
                 patch.object(r,'load_policy_references',return_value=[]), \
                 patch.object(r,'load_city_directory',return_value=[]), \
                 patch.object(r,'review_with_retry',side_effect=fake):
                r.main()
            data=r.load(root/'site/data.json',{})
            pending=r.load(root/'state/pending.json',[])
            seen=r.load(root/'state/reviewed.json',{})
            self.assertEqual(len(failed),4)
            self.assertEqual(len(seen),116)
            self.assertEqual(len(pending),28)
            self.assertEqual(len(data['items']),117)
            self.assertIn(history['id'],{x['id'] for x in data['items']})
            self.assertTrue(any(d['date']==date and any(x['id']==history['id'] for x in d['items']) for d in data['daily']))
            self.assertTrue(failed <= {r.digest_key(x['url']) for x in pending})
            self.assertEqual(data['shoppingLeads'],[])
if __name__=='__main__':unittest.main()
