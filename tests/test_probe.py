# -*- coding: utf-8 -*-
import unittest

import context
import probe

SAMPLE = """Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'final.mp4':
  Metadata:
    major_brand     : isom
  Duration: 00:01:25.35, start: 0.000000, bitrate: 9218 kb/s
  Stream #0:0[0x1](und): Video: h264 (High) (avc1 / 0x31637661), yuv420p(tv, progressive), 1920x1080 [SAR 1:1 DAR 16:9], 9002 kb/s, 60 fps, 60 tbr, 15360 tbn (default)
  Stream #0:1[0x2](und): Audio: aac (LC) (mp4a / 0x6134706D), 48000 Hz, stereo, fltp, 192 kb/s (default)
"""

EBUR = """Integrated loudness:
  I:         -16.2 LUFS
  Threshold: -26.5 LUFS
Loudness range:
  LRA:         3.1 LU
True peak:
  Peak:       -1.5 dBFS
"""

VOL = """[Parsed_volumedetect_0 @ 0x1] mean_volume: -20.1 dB
[Parsed_volumedetect_0 @ 0x1] max_volume: -2.0 dB
"""


class ProbeTest(unittest.TestCase):
    def test_parse_probe(self):
        info = probe.parse_probe(SAMPLE)
        self.assertAlmostEqual(info['duration'], 85.35, places=2)
        self.assertEqual(info['video_codec'], 'h264')
        self.assertEqual(info['pix_fmt'], 'yuv420p')
        self.assertEqual(info['width'], 1920)
        self.assertEqual(info['height'], 1080)
        self.assertEqual(info['fps'], 60.0)
        self.assertEqual(info['audio_codec'], 'aac')
        self.assertEqual(info['audio_rate'], 48000)
        self.assertEqual(info['audio_channels'], 'stereo')

    def test_check_spec(self):
        info = probe.parse_probe(SAMPLE)
        expected = {'width': 1920, 'height': 1080, 'fps': 60, 'video_codec': 'h264',
                    'pix_fmt': 'yuv420p', 'audio_codec': 'aac', 'duration': 85.35}
        checks = probe.check_spec(info, expected)
        self.assertTrue(all(c['ok'] for c in checks), checks)

        bad = probe.check_spec(info, dict(expected, fps=30, width=1280, duration=60))
        failed = {c['name'] for c in bad if not c['ok']}
        self.assertEqual(failed, {'resolution', 'fps', 'duration'})

    def test_loudness_parse_and_warnings(self):
        loud = probe.parse_ebur128(EBUR)
        self.assertEqual(loud['integrated_lufs'], -16.2)
        self.assertEqual(loud['true_peak_dbtp'], -1.5)
        self.assertEqual(probe.parse_volumedetect(VOL), {'mean': '-20.1', 'max': '-2.0'})
        self.assertTrue(probe.loudness_warnings({'loudness': {'integrated_lufs': -9.0, 'true_peak_dbtp': -0.2}}))
        self.assertEqual(probe.loudness_warnings({'loudness': {'integrated_lufs': -14.0, 'true_peak_dbtp': -1.5}}), [])
        # QC 阶段原始旁白偏小不报警，只查削波风险
        quiet = {'loudness': {'integrated_lufs': -25.0, 'true_peak_dbtp': -3.6}}
        self.assertTrue(probe.loudness_warnings(quiet))
        self.assertEqual(probe.loudness_warnings(quiet, check_integrated=False), [])
        clipped = {'loudness': {'integrated_lufs': -14.0, 'true_peak_dbtp': -0.2}}
        self.assertTrue(probe.loudness_warnings(clipped, check_integrated=False))

    def test_loudness_filter_handles_missing_file(self):
        self.assertIsNone(probe.loudness_filter('/nonexistent/audio.wav', 'ffmpeg'))


if __name__ == '__main__':
    unittest.main()
