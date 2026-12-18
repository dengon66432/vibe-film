# -*- coding: utf-8 -*-
import json
import tempfile
import unittest

import context
import board
import decisions as vf_decisions
import gates as vf_gates
import review as vf_review
import state as vf_state

FULL = {'开场': 8, '手机可读': 8, '动作': 8, '变化': 8, '构图': 8, '贴合 brief': 8, '声画同步': 8}


class BoardTest(unittest.TestCase):
    def test_generate_board_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = context.good_content()
            c['contract']['title'] = '测试 <b>片</b>'
            tl = context.make_timeline(c)
            proj = context.make_project(tmp, content=c, timeline=tl, with_assets=True)
            g = vf_gates.run_gates(proj)
            self.assertTrue(g['ok'], g['violations'])
            vf_review.record_round(proj, FULL, 'pass', [], '第一轮通过')
            vf_decisions.append_decision(proj, 'style_selection', '视觉风格', 'ink',
                                         options=['ink', 'vibe'], reason='题材偏人文', confidence=0.8)
            (proj / 'review').mkdir(exist_ok=True)
            (proj / 'review' / 'qc_scenes.jpg').write_bytes(b'fake')
            out = board.generate(proj)
            html = (proj / 'qc' / 'board.html').read_text(encoding='utf-8')
            self.assertIn('测试 &lt;b&gt;片&lt;/b&gt;', html)
            self.assertNotIn('测试 <b>片</b>', html)
            self.assertIn('质量门禁', html)
            self.assertIn('视觉风格', html)
            self.assertIn('ink', html)
            self.assertIn('review passed', html)
            self.assertIn('../review/qc_scenes.jpg', html)
            data = json.loads((proj / 'qc' / 'board.json').read_text(encoding='utf-8'))
            self.assertEqual(data['scene_count'], 4)
            self.assertEqual(data['gates']['verdict'], 'strong')
            self.assertTrue(data['review']['status']['passed'])
            self.assertEqual(len(data['decisions']), 1)
            self.assertEqual(len(data['stages']), len(board.STAGE_ORDER))
            self.assertTrue((proj / 'pipeline' / 'events.jsonl').exists())

    def test_board_without_outputs_degrades_gracefully(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp, content=context.good_content())
            out = board.generate(proj)
            html = (proj / 'qc' / 'board.html').read_text(encoding='utf-8')
            self.assertIn('尚未运行 gates', html)
            self.assertIn('尚未记录自检轮次', html)
            self.assertIn('尚未交付', html)
            self.assertIn('分镜 SCENES', html)
            self.assertTrue(out['json'].endswith('board.json'))


if __name__ == '__main__':
    unittest.main()
