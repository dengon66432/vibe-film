# -*- coding: utf-8 -*-
import tempfile
import unittest

import context
import review as vf_review

FULL = {'开场': 8, '手机可读': 8, '动作': 8, '变化': 8, '构图': 8, '贴合 brief': 8, '声画同步': 8}


class ReviewTest(unittest.TestCase):
    def test_parse_scores(self):
        s = vf_review.parse_scores('开场=8，手机可读=9; 动作:7, 变化=8, 构图=8, 贴合brief=8, 声画同步=8')
        self.assertEqual(s['贴合 brief'], 8.0)
        self.assertEqual(s['手机可读'], 9.0)
        with self.assertRaises(ValueError):
            vf_review.parse_scores('开场=8, 不存在=7')
        with self.assertRaises(ValueError):
            vf_review.parse_scores('开场=abc')

    def test_parse_issue(self):
        f = vf_review.parse_issue('critical|文字叠加|转场时未退场|加 0.25s 提前退场|12.3')
        self.assertEqual(f['severity'], 'critical')
        self.assertEqual(f['fix'], '加 0.25s 提前退场')
        self.assertEqual(f['at'], '12.3')
        # 缺 fix 的 critical 在 record_round 中拒绝；parse_issue 本身允许省略
        self.assertEqual(vf_review.parse_issue('critical|缺修复建议')['fix'], '')
        with self.assertRaises(ValueError):
            vf_review.parse_issue('fatal|x')

    def test_revise_then_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp)
            bad = dict(FULL, 开场=6, 动作=7)
            r1 = vf_review.record_round(proj, bad, 'revise', [
                {'severity': 'critical', 'title': '03:12 新旧文字叠加', 'detail': '上一句未退场',
                 'fix': '给上一句加 0.25s 提前退场', 'at': '12.3'},
            ], '第一轮')
            self.assertFalse(r1['passed'])
            st = vf_review.review_status(proj)
            self.assertFalse(st['passed'])
            self.assertEqual(st['rounds'], 1)
            self.assertEqual(st['critical_findings'], 1)

            r2 = vf_review.record_round(proj, FULL, 'pass', [], '第二轮修复完成')
            self.assertTrue(r2['passed'])
            st = vf_review.review_status(proj)
            self.assertTrue(st['passed'])
            self.assertEqual(st['rounds'], 2)
            self.assertEqual(st['latest_decision'], 'pass')
            md = (proj / 'qc' / 'review_log.md').read_text(encoding='utf-8')
            self.assertIn('## 第 1 轮', md)
            self.assertIn('## 第 2 轮', md)
            self.assertIn('03:12 新旧文字叠加', md)
            self.assertIn('PASS', md)

    def test_pass_requires_high_scores_and_no_critical(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp)
            low = dict(FULL, 开场=7)
            with self.assertRaises(ValueError):
                vf_review.record_round(proj, low, 'pass')
            with self.assertRaises(ValueError):
                vf_review.record_round(proj, FULL, 'pass', [
                    {'severity': 'critical', 'title': 'x', 'fix': 'y'}])
            with self.assertRaises(ValueError):
                vf_review.record_round(proj, FULL, 'pass', [
                    {'severity': 'critical', 'title': 'x', 'detail': 'no fix'}])
            # 允许带非 critical 建议的 pass_with_warnings
            rec = vf_review.record_round(proj, FULL, 'pass_with_warnings', [
                {'severity': 'suggestion', 'title': '可再放大主体', 'fix': '主体 +10%'}])
            self.assertTrue(rec['passed'])

    def test_missing_items_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp)
            partial = {k: v for k, v in FULL.items() if k != '声画同步'}
            with self.assertRaises(ValueError):
                vf_review.record_round(proj, partial, 'revise')

    def test_status_without_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp)
            st = vf_review.review_status(proj)
            self.assertFalse(st['exists'])
            self.assertFalse(st['passed'])
            self.assertEqual(st['rounds'], 0)


if __name__ == '__main__':
    unittest.main()
