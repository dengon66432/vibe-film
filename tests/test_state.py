# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

import context
import state as vf_state


class StateTest(unittest.TestCase):
    def test_record_and_fresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp)
            h = vf_state.audio_inputs_hash(proj)
            self.assertFalse(vf_state.stage_is_fresh(proj, 'audio', h, ['timeline.json']))
            (proj / 'timeline.json').write_text('{}', encoding='utf-8')
            vf_state.record_stage(proj, 'audio', inputs_hash=h, outputs=['timeline.json'], meta={'end': 3.0})
            self.assertTrue(vf_state.stage_is_fresh(proj, 'audio', h, ['timeline.json']))
            # 内容变化 → 指纹变化 → 不再 fresh
            c = context.sample_content()
            c['contract']['title'] = '改过了'
            import json
            (proj / 'content.json').write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8')
            h2 = vf_state.audio_inputs_hash(proj)
            self.assertNotEqual(h2, h)
            self.assertFalse(vf_state.stage_is_fresh(proj, 'audio', h2, ['timeline.json']))

    def test_events_and_corrupt_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp)
            vf_state.record_stage(proj, 'qc', inputs_hash='x', meta={'verdict': 'strong'})
            ev = vf_state.read_events(proj)
            self.assertEqual(ev[-1]['type'], 'stage_done')
            self.assertEqual(ev[-1]['stage'], 'qc')
            (proj / 'pipeline' / 'state.json').write_text('{broken', encoding='utf-8')
            st = vf_state.load_state(proj)
            self.assertEqual(st['stages'], {})
            self.assertFalse(vf_state.stage_is_fresh(proj, 'qc', 'x'))

    def test_render_inputs_hash_tracks_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = context.make_project(tmp, with_assets=True)
            h1 = vf_state.render_inputs_hash(proj, 'canvas')
            h2 = vf_state.render_inputs_hash(proj, 'remotion')
            self.assertNotEqual(h1, h2)
            p = proj / 'shots.js'
            p.write_text(p.read_text(encoding='utf-8') + '\n// tweak\n', encoding='utf-8')
            self.assertNotEqual(vf_state.render_inputs_hash(proj, 'canvas'), h1)


if __name__ == '__main__':
    unittest.main()
