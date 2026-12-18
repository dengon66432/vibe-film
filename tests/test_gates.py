# -*- coding: utf-8 -*-
import copy
import unittest

import context
from gates import check_timeline, evaluate_gates, resolve_config
from validate import validate_content


class GatesTest(unittest.TestCase):
    def _eval(self, content, timeline=None, cfg=None):
        return evaluate_gates(content, timeline, cfg=cfg, root=context.REPO / 'assets')

    def test_good_content_passes(self):
        c = context.good_content()
        tl = context.make_timeline(c, line_dur=3.0)
        r = self._eval(c, tl)
        self.assertTrue(r['ok'], r['violations'])
        self.assertEqual(r['verdict'], 'strong')
        self.assertLess(r['score'], 2.0)
        self.assertEqual(r['validation']['counts']['scenes'], 4)

    def test_validate_errors_block_gates(self):
        c = context.good_content()
        c['scenes'][0]['shot'] = 'missing'
        tl = context.make_timeline(c)
        r = self._eval(c, tl)
        self.assertFalse(r['ok'])
        self.assertFalse(r['validation']['ok'])

    def test_all_static_blocked_unless_allowed(self):
        c = context.good_content()
        for sc in c['scenes']:
            sc['shot'] = 'deviceHub'
            sc.pop('camera', None)
            sc['params'] = {}
        tl = context.make_timeline(c)
        r = self._eval(c, tl)
        self.assertFalse(r['ok'])
        self.assertEqual(r['dimensions']['motion_vitality']['score'], 5.0)
        self.assertTrue(any('运镜或动效' in v for v in r['violations']))
        self.assertEqual(r['dimensions']['shot_variety']['score'], 4.5)
        self.assertEqual(r['dimensions']['specificity']['score'], 4.0)

        c2 = copy.deepcopy(c)
        c2['contract']['gates'] = {'allowStatic': True}
        r2 = self._eval(c2, tl)
        self.assertTrue(r2['ok'], r2['violations'])
        self.assertEqual(r2['verdict'], 'revise')

        c3 = copy.deepcopy(c2)
        c3['contract']['gates']['strict'] = True
        r3 = self._eval(c3, tl)
        self.assertFalse(r3['ok'])
        self.assertTrue(any('strict' in v for v in r3['violations']))

    def test_stale_timeline_detected(self):
        c = context.good_content()
        tl = context.make_timeline(c)
        tl['scenes'][1]['lines'][0]['text'] = '被改过的句子'
        r = self._eval(c, tl)
        self.assertFalse(r['ok'])
        self.assertTrue(any('不一致' in v for v in r['violations']))

    def test_timeline_gap_detected(self):
        c = context.good_content()
        tl = context.make_timeline(c)
        for s in tl['scenes'][1:]:
            s['sceneStart'] += 0.5
            s['sceneEnd'] += 0.5
        tl['end'] += 0.5
        r = check_timeline(c, tl)
        self.assertFalse(r['ok'])
        self.assertTrue(any('空隙' in v for v in r['violations']))

    def test_line_outside_scene_detected(self):
        c = context.good_content()
        tl = context.make_timeline(c)
        tl['scenes'][0]['lines'][0]['at'] = tl['scenes'][0]['sceneEnd'] + 1
        r = check_timeline(c, tl)
        self.assertFalse(r['ok'])

    def test_text_load_flags_fast_lines(self):
        c = context.good_content()
        tl = context.make_timeline(c, line_dur=1.0)
        r = self._eval(c, tl)
        self.assertGreaterEqual(r['dimensions']['text_load']['score'], 2.5)
        self.assertIn('字/秒', r['dimensions']['text_load']['reason'])

    def test_target_seconds(self):
        c = context.good_content()
        c['contract']['targetSeconds'] = 10
        tl = context.make_timeline(c)
        r = self._eval(c, tl)
        self.assertFalse(r['ok'])
        self.assertTrue(any('targetSeconds' in v for v in r['violations']))

    def test_config_override(self):
        c = context.good_content()
        c['contract']['gates'] = {'maxCps': 2.0}
        cfg = resolve_config(c)
        self.assertEqual(cfg['maxCps'], 2.0)
        self.assertEqual(cfg['minSceneSeconds'], 3.5)
        tl = context.make_timeline(c, line_dur=3.0)
        r = self._eval(c, tl)
        self.assertGreater(r['dimensions']['text_load']['score'], 0)

    def test_good_timeline_passes(self):
        c = context.good_content()
        tl = context.make_timeline(c)
        r = check_timeline(c, tl)
        self.assertTrue(r['ok'], r['violations'])

    def test_validation_runs_without_timeline(self):
        c = context.good_content()
        r = self._eval(c, None)
        self.assertTrue(r['ok'])
        self.assertFalse(r['timeline_checks']['checked'])


if __name__ == '__main__':
    unittest.main()
