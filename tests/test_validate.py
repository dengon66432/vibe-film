# -*- coding: utf-8 -*-
import copy
import unittest

import context
from validate import validate_content


def codes(report):
    return {e['code'] for e in report['errors']}


class ValidateTest(unittest.TestCase):
    def test_examples_are_valid(self):
        r = validate_content(context.sample_content(), root=context.REPO / 'assets')
        self.assertTrue(r['ok'], r['errors'])
        self.assertEqual(r['counts']['scenes'], 5)
        self.assertEqual(r['counts']['lines'], 16)
        # 默认 vibe 风格给出反同质化提示
        self.assertIn('contract.style.default', {w['code'] for w in r['warnings']})

        r2 = validate_content(context.advanced_content(), root=context.REPO / 'assets')
        self.assertTrue(r2['ok'], r2['errors'])

    def test_unknown_shot(self):
        c = context.sample_content()
        c['scenes'][0]['shot'] = 'nope'
        r = validate_content(c, root=context.REPO / 'assets')
        self.assertFalse(r['ok'])
        self.assertIn('scene.shot.unknown', codes(r))

    def test_unknown_style_and_engine_and_fps(self):
        c = context.sample_content()
        c['contract']['style'] = 'neon'
        c['contract']['engine'] = 'flash'
        c['contract']['fps'] = 24
        r = validate_content(c, root=context.REPO / 'assets')
        self.assertFalse(r['ok'])
        self.assertTrue({'contract.style', 'contract.engine', 'contract.fps'} <= codes(r))

    def test_deliver_name_rules(self):
        c = context.sample_content()
        c['contract']['deliverName'] = '成片.webm'
        r = validate_content(c, root=context.REPO / 'assets')
        self.assertIn('contract.deliverName.ext', codes(r))
        c['contract']['deliverName'] = '../evil.mp4'
        r = validate_content(c, root=context.REPO / 'assets')
        self.assertIn('contract.deliverName.path', codes(r))

    def test_empty_lines_and_missing_name(self):
        c = context.sample_content()
        c['scenes'][0]['lines'] = []
        del c['scenes'][1]['name']
        r = validate_content(c, root=context.REPO / 'assets')
        self.assertFalse(r['ok'])
        self.assertIn('scene.lines.empty', codes(r))
        self.assertIn('scene.name', codes(r))

    def test_unknown_motion_preset_and_anchor(self):
        c = context.sample_content()
        c['scenes'][0]['motion'] = [
            {'preset': 'whip', 'line': 0, 'duration': 0.4},
            {'preset': 'zoomBoom', 'line': 99},
        ]
        r = validate_content(c, root=context.REPO / 'assets')
        self.assertIn('motion.preset', codes(r))
        self.assertIn('anchor.line', codes(r))

    def test_edit_media_must_exist(self):
        c = context.advanced_content()
        c['media'][0]['id'] = 'other'
        r = validate_content(c, root=context.REPO / 'assets')
        self.assertIn('edit.source.media', codes(r))

        c2 = copy.deepcopy(context.advanced_content())
        del c2['media']
        r2 = validate_content(c2, root=context.REPO / 'assets')
        self.assertIn('edit.source.media', codes(r2))

    def test_unknown_edit_preset_and_source_shot(self):
        c = context.sample_content()
        c['scenes'][0]['edits'] = [{'preset': 'wipe', 'source': 'nope'}]
        r = validate_content(c, root=context.REPO / 'assets')
        self.assertIn('edit.preset', codes(r))
        self.assertIn('edit.source', codes(r))

    def test_gates_config_types(self):
        c = context.sample_content()
        c['contract']['gates'] = {'strict': 'yes', 'maxCps': -1, 'weird': 1}
        r = validate_content(c, root=context.REPO / 'assets')
        self.assertIn('contract.gates.bool', codes(r))
        self.assertIn('contract.gates.value', codes(r))
        self.assertIn('contract.gates.unknown', {w['code'] for w in r['warnings']})


if __name__ == '__main__':
    unittest.main()
