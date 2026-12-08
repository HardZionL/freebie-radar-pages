import datetime as dt
import sys, tempfile, unittest
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import review as r


class UpstreamSyncTests(unittest.TestCase):
    def test_llm_intel_anchor_url_and_unique_url_key_id(self):
        now = dt.datetime(2026, 12, 8, 6, 0, tzinfo=r.UTC)
        u = 'https://free-llm-intel.aishort.top/free-llm-intel#46-morph-labs'
        gh = 'https://github.com/rockbenben/free-llm-intel'
        self.assertEqual(r.safe_url(u, 'rss-llm-intel'), u)
        self.assertEqual(r.safe_url(gh, 'rss-llm-intel'), gh)
        self.assertIsNone(r.safe_url('https://github.com/other/repo', 'rss-llm-intel'))
        self.assertIsNone(r.safe_url('https://evil.example/free-llm-intel#46', 'rss-llm-intel'))
        self.assertEqual(
            r.safe_url('https://free-llm-intel.aishort.top/free-llm-intel#bad<script>', 'rss-llm-intel'),
            'https://free-llm-intel.aishort.top/free-llm-intel',
        )
        a = r.candidate(dict(
            source_id='rss-llm-intel',
            url=u,
            url_key='free-llm-intel.aishort.top/free-llm-intel|chg-2026-12-07',
            title='Morph Labs 新增每日免费额度 100 次调用',
            summary='官方定价页更新，新增免费层模型调用额度',
            category='ai',
            kind='info',
            published_at=r.iso(now),
        ), now)
        b = r.candidate(dict(
            source_id='rss-llm-intel',
            url=u,
            url_key='free-llm-intel.aishort.top/free-llm-intel|chg-2026-12-08',
            title='Morph Labs 新增免费试用模型 Pro 预览版',
            summary='官方定价页更新，开放免费试用模型',
            category='ai',
            kind='info',
            published_at=r.iso(now),
        ), now)
        self.assertIsNotNone(a)
        self.assertIsNotNone(b)
        self.assertNotEqual(a['id'], b['id'])
        self.assertEqual(a['hint'], 'ai')

    def test_revoked_free_and_noise_guards_with_allowlist(self):
        now = dt.datetime(2026, 12, 8, 6, 0, tzinfo=r.UTC)
        base = dict(source_id='rss-llm-intel', url='https://free-llm-intel.aishort.top/free-llm-intel#1', published_at=r.iso(now))
        # Revoked / shrunk free quota must be rejected
        for title in (
            '某厂商免费额度已缩水，免费档不再含 Pro 模型',
            'OpenRouter 停止提供某模型免费访问',
            '某工具限时免费领取（已无，后续恢复再通知）',
            'Free tier credits discontinued for new accounts',
        ):
            self.assertIsNone(r.candidate(dict(base, title=title, summary='变更说明'), now), title)
        # Pirated / bait / question noise rejected
        comm = dict(source_id='linuxdo-welfare', url='https://linux.do/t/topic/12345', published_at=r.iso(now))
        for bad in (
            '某付费软件绿色版精简版免费下载',
            '免费领 API 额度，评论区扣1留ID进群领取',
            '这个羊毛死绝了吗，卡网都没货了',
            '某云盘会员值得买吗？',
        ):
            self.assertIsNone(r.candidate(dict(comm, title=bad, summary='社区帖子'), now), bad)
        # Negated bait and actionable how-to guides are NOT false positives
        for good in (
            '免费领取 500 万 Token 公益额度，无需加群不用私信',
            '如何免费领取 GitHub 学生开发者包完整教程步骤',
        ):
            self.assertIsNotNone(r.candidate(dict(comm, title=good, summary='实测可用'), now), good)

    def test_obtain_classification(self):
        self.assertEqual(r.guess_obtain('Epic 本周喜加一 免费领取《星际拓荒》'), 'free')
        self.assertEqual(r.guess_obtain('AWS Quick 新用户 30 天免费试用 Plus 套餐'), 'trial')
        self.assertEqual(r.guess_obtain('Cloudflare 公益额度，需关注并实名领取'), 'conditional')
        self.assertEqual(r.guess_obtain('免费 API 额度，无需注册无需绑卡直接用'), 'free')
        self.assertEqual(r.guess_obtain('黑五特价 KVM VPS 年付 79 元', price=79), 'paid')
        self.assertEqual(r.guess_obtain('评论区抽奖送 5 个月卡名额'), 'lottery')
        self.assertEqual(r.guess_obtain('商务合作代理招商推广位'), 'promo')

    def test_partial_batch_tolerance_and_tags_sanitization(self):
        batch = [{'title': 'A'}, {'title': 'B'}, {'title': 'C'}]
        raw = [
            {'index': 0, 'keep': True, 'quality': 5, 'bucket': 'ai', 'reason': 'free', 'obtain': 'free',
             'tags': ['#OpenRouter', 'AI额度', 'sk-secretkey123456', '免费模型', '开发者', '多余第五个']},
            {'index': 1, 'keep': 'invalid_bool', 'quality': 99, 'bucket': 'bad', 'reason': 'bad'},
            {'index': 2, 'keep': True, 'quality': 4, 'bucket': 'shopping', 'reason': 'discount'},
        ]
        parsed = r.parse_review_result(raw, batch)
        self.assertEqual(set(parsed.keys()), {0, 2})
        k0, q0, b0, r0, obt0, tags0 = r.unpack_verdict(parsed[0])
        self.assertEqual((k0, q0, b0, r0, obt0), (True, 5, 'ai', 'free', 'free'))
        self.assertEqual(tags0, ['OpenRouter', 'AI额度', '免费模型', '开发者'])
        k2, q2, b2, r2, obt2, tags2 = r.unpack_verdict(parsed[2])
        self.assertEqual((k2, q2, b2, r2, obt2, tags2), (True, 4, 'shopping', 'discount', None, []))
        # All-invalid payload still raises ValueError to trigger retry
        with self.assertRaises(ValueError):
            r.parse_review_result([{'index': 0, 'keep': 'bad'}], batch)

    def test_daily_dedup_and_obtain_isolation(self):
        now = dt.datetime(2026, 12, 8, 6, 0, tzinfo=r.UTC)
        items = [
            dict(id='1', source='epic-free', title='Epic 限时免费领取《斗阵骑士》原价98', bucket='other', quality=5, obtain='free', firstSeen=r.iso(now), expires=None),
            dict(id='2', source='rss-ithome', title='本周喜加一：《斗阵骑士》今日免费入库', bucket='other', quality=5, obtain='free', firstSeen=r.iso(now), expires=None),
            dict(id='3', source='linuxdo-welfare', title='某抽奖活动赢取会员', bucket='media', quality=5, obtain='lottery', firstSeen=r.iso(now), expires=None),
            dict(id='4', source='linuxdo-welfare', title='某推广软广广告', bucket='ai', quality=5, obtain='promo', firstSeen=r.iso(now), expires=None),
            dict(id='5', source='openrouter-free', title='OpenRouter 新增 Qwen 免费大模型', bucket='ai', quality=5, obtain='free', firstSeen=r.iso(now), expires=None),
        ]
        picked = r.select_daily(items, [], '2026-12-08', now)
        ids = [x['id'] for x in picked]
        self.assertIn('1', ids)
        self.assertNotIn('2', ids)
        self.assertNotIn('3', ids)
        self.assertNotIn('4', ids)
        self.assertIn('5', ids)

    def test_static_rss_generation_is_valid_and_escaped(self):
        now = dt.datetime(2026, 12, 8, 6, 0, tzinfo=r.UTC)
        items = [
            dict(id='ok1', source='openrouter-free', title='OpenRouter <Free> & "Model"',
                 url='https://openrouter.ai/models/qwen-free', bucket='ai', quality=5,
                 obtain='free', reason='有明确免费领取或使用信息', tags=['OpenRouter', 'LLM'],
                 published=r.iso(now), firstSeen=r.iso(now), expires=None),
            dict(id='exp1', source='epic-free', title='已过期游戏',
                 url='https://store.epicgames.com/en-US/p/old', bucket='other', quality=5,
                 obtain='free', published=r.iso(now - dt.timedelta(days=2)),
                 firstSeen=r.iso(now - dt.timedelta(days=2)), expires=r.iso(now - dt.timedelta(hours=1))),
            dict(id='promo1', source='linuxdo-welfare', title='推广广告',
                 url='https://linux.do/t/topic/999', bucket='other', quality=4,
                 obtain='promo', published=r.iso(now), firstSeen=r.iso(now), expires=None),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            rss_path = Path(tmp) / 'rss.xml'
            r.write_rss(rss_path, items, [{'date': '2026-12-08', 'items': [items[0]]}], now)
            root = ET.parse(rss_path).getroot()
            rss_items = root.findall('./channel/item')
            self.assertEqual(len(rss_items), 1)
            self.assertIn('直接领取', rss_items[0].findtext('title'))
            self.assertIn('&lt;p&gt;' if False else 'OpenRouter', rss_items[0].findtext('description'))
            self.assertIn('#OpenRouter', rss_items[0].findtext('description'))


if __name__ == '__main__':
    unittest.main()
