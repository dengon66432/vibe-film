# -*- coding: utf-8 -*-
import json
import tempfile
import unittest

import context
import qc
import state as vf_state


class QcSkipTest(unittest.TestCase):
    def test_fresh_qc_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = context.good_content()
            tl = context.make_timeline(c)
            proj = context.make_project(tmp, content=c, timeline=tl, with_assets=True)
            h = vf_state.qc_inputs_hash(proj)
            (proj / 'qc').mkdir()
            (proj / 'qc' / 'report.json').write_text(json.dumps({'ok': True, 'skipped': True}), encoding='utf-8')
            vf_state.record_stage(proj, 'qc', inputs_hash=h, outputs=['qc/report.json'])
            rep = qc.run_qc(proj)
            self.assertTrue(rep['ok'])
            self.assertTrue(rep.get('skipped'))

    def test_changed_content_invalidates_qc_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = context.good_content()
            tl = context.make_timeline(c)
            proj = context.make_project(tmp, content=c, timeline=tl, with_assets=True)
            h = vf_state.qc_inputs_hash(proj)
            (proj / 'qc').mkdir()
            (proj / 'qc' / 'report.json').write_text('{"ok": true}', encoding='utf-8')
            vf_state.record_stage(proj, 'qc', inputs_hash=h, outputs=['qc/report.json'])
            c['contract']['title'] = '改标题'
            (proj / 'content.json').write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8')
            self.assertFalse(vf_state.stage_is_fresh(proj, 'qc', vf_state.qc_inputs_hash(proj), ['qc/report.json']))


if __name__ == '__main__':
    unittest.main()
