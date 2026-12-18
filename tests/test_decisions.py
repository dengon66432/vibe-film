# -*- coding: utf-8 -*-
import tempfile
import unittest

import context
import decisions as vf_decisions


class DecisionsTest(unittest.TestCase):
    def test_append_and_current_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp)
            e1 = vf_decisions.append_decision(
                proj, 'style_selection', '视觉风格', 'vibe',
                options=[{'option': 'vibe', 'rejected_because': ''}, {'option': 'ink', 'rejected_because': '偏浅'}],
                reason='科技题材更贴合深蓝', confidence=0.7, stage='proposal')
            e2 = vf_decisions.append_decision(
                proj, 'style_selection', '视觉风格', 'ink',
                options=['vibe', 'ink', 'terminal'],
                reason='用户改选水墨，更贴合历史题材', confidence=0.8, stage='proposal')
            self.assertNotEqual(e1['id'], e2['id'])
            cur = vf_decisions.current_decisions(proj)
            self.assertEqual(len(cur), 1)
            self.assertEqual(cur[0]['selected'], 'ink')
            self.assertTrue(cur[0]['revised'])
            self.assertEqual(cur[0]['revisions'], 2)
            # 追加写：文件保留两条历史
            self.assertEqual(len(vf_decisions.load_decisions(proj)), 2)
            self.assertTrue((proj / 'pipeline' / 'decisions.jsonl').exists())

    def test_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp)
            with self.assertRaises(ValueError):
                vf_decisions.append_decision(proj, '', 'x', 'y')
            with self.assertRaises(ValueError):
                vf_decisions.append_decision(proj, 'c', 's', 'y', confidence=1.5)

    def test_selected_auto_added_to_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp)
            e = vf_decisions.append_decision(proj, 'engine_selection', '渲染引擎', 'remotion',
                                             options=['canvas'], reason='需要复杂 3D 镜头', confidence=0.6)
            self.assertEqual([o['option'] for o in e['options_considered']], ['canvas', 'remotion'])

    def test_audit_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp)
            vf_decisions.append_decision(proj, 'style_selection', '风格', 'vibe', options=['vibe'],
                                         reason='best', confidence=1.0)
            cur = vf_decisions.current_decisions(proj)
            warns = vf_decisions.audit_decisions(cur)
            joined = ' | '.join(warns)
            self.assertIn('只记录了 1 个选项', joined)
            self.assertIn('空泛', joined)
            self.assertIn('1.0', joined)


if __name__ == '__main__':
    unittest.main()
