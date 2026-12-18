# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

import context
import make_audio


class AudioCacheTest(unittest.TestCase):
    def test_fingerprint_sensitivity(self):
        a = make_audio.line_fingerprint('你好', 'zh-CN-YunxiNeural', '+5%')
        self.assertEqual(a, make_audio.line_fingerprint('你好', 'zh-CN-YunxiNeural', '+5%'))
        self.assertNotEqual(a, make_audio.line_fingerprint('你好呀', 'zh-CN-YunxiNeural', '+5%'))
        self.assertNotEqual(a, make_audio.line_fingerprint('你好', 'zh-CN-XiaoxiaoNeural', '+5%'))
        self.assertNotEqual(a, make_audio.line_fingerprint('你好', 'zh-CN-YunxiNeural', '+10%'))

    def test_plan_lines_reuse_adopt_regenerate_prune(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_root = make_audio.ROOT
            make_audio.ROOT = root
            try:
                content = {
                    'contract': {'voice': 'v1', 'rate': '+5%'},
                    'scenes': [
                        {'name': 's0', 'shot': 'deviceHub', 'lines': [{'text': '第一句'}, {'text': '第二句'}]},
                        {'name': 's1', 'shot': 'route', 'lines': [{'text': '第三句'}]},
                    ],
                }
                lines_dir = root / 'audio_lines'
                lines_dir.mkdir()
                for key in ('00_00', '00_01', '01_00'):
                    (lines_dir / f'{key}.wav').write_bytes(b'RIFF')

                # 1) 旧工程：有 wav 无 index → 采纳现有文件，不排任务
                jobs, idx = make_audio.plan_lines(content)
                self.assertEqual(jobs, [])
                self.assertTrue(idx['00_00'].get('adopted'))
                make_audio.save_index(idx)

                # 2) 指纹一致 → 复用
                jobs, idx = make_audio.plan_lines(content)
                self.assertEqual(jobs, [])

                # 3) 改文本 → 只重配该句
                content['scenes'][0]['lines'][1]['text'] = '第二句改了'
                jobs, idx = make_audio.plan_lines(content)
                self.assertEqual([j[3] for j in jobs], ['00_01'])
                self.assertEqual(jobs[0][2], '第二句改了')

                # 4) 换音色 → 全部重配
                content['contract']['voice'] = 'v2'
                jobs, idx = make_audio.plan_lines(content)
                self.assertEqual({j[3] for j in jobs}, {'00_00', '00_01', '01_00'})

                # 5) 删除一句 → 不再使用的索引键被清理（00_01 被删，00_00 被新句复用）
                del content['scenes'][0]['lines'][0]
                jobs, idx = make_audio.plan_lines(content)
                self.assertNotIn('00_01', idx)
                self.assertIn('00_00', idx)
                self.assertIn('01_00', idx)
            finally:
                make_audio.ROOT = old_root

    def test_plan_lines_tts_text_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_root = make_audio.ROOT
            make_audio.ROOT = root
            try:
                (root / 'audio_lines').mkdir()
                content = {'contract': {'voice': 'v', 'rate': '+0%'},
                           'scenes': [{'name': 's', 'shot': 'deviceHub',
                                       'lines': [{'text': '重庆', 'ttsText': '崇庆'}]}]}
                jobs, _ = make_audio.plan_lines(content)
                self.assertEqual(jobs[0][2], '崇庆')
                self.assertEqual(jobs[0][3], '00_00')
            finally:
                make_audio.ROOT = old_root


if __name__ == '__main__':
    unittest.main()
