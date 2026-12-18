# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

import context
import render_parallel as rp


def fake_mp4(path, size=150_000):
    data = b'\x00\x00\x00\x18ftypisom' + b'\x00' * 40 + b'moov' + b'\x00' * (size - 52)
    path.write_bytes(data)


class RenderCacheTest(unittest.TestCase):
    def test_segment_fresh_tracks_fingerprint_and_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / 'proj'
            (proj / 'renders').mkdir(parents=True)
            out = proj / 'renders' / 'seg0.mp4'
            fake_mp4(out)
            self.assertFalse(rp.segment_fresh(proj, 'seg0', 'h1', 0.0, 10.0, 60))
            rp.meta_path(proj, 'seg0').write_text(json.dumps({
                'hash': 'h1', 'a': 0.0, 'b': 10.0, 'fps': 60, 'engine': 'canvas',
            }), encoding='utf-8')
            self.assertTrue(rp.segment_fresh(proj, 'seg0', 'h1', 0.0, 10.0, 60))
            # 内容变化 → 指纹不一致 → 失效重渲
            self.assertFalse(rp.segment_fresh(proj, 'seg0', 'h2', 0.0, 10.0, 60))
            # 分段边界变化 → 失效
            self.assertFalse(rp.segment_fresh(proj, 'seg0', 'h1', 0.0, 12.0, 60))
            # 坏段（无 moov）→ 失效
            out.write_bytes(b'\x00' * 200_000)
            self.assertFalse(rp.segment_fresh(proj, 'seg0', 'h1', 0.0, 10.0, 60))

    def test_valid_mp4_rejects_small_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'x.mp4'
            p.write_bytes(b'moov')
            self.assertFalse(rp.valid_mp4(p))
            fake_mp4(p)
            self.assertTrue(rp.valid_mp4(p))


if __name__ == '__main__':
    unittest.main()
