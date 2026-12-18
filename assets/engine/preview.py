# -*- coding: utf-8 -*-
"""方案预览：为三套候选方案渲染关键帧静帧或 2-4 秒小样，供 contract 阶段选案。

用法：
  python preview.py PROJECT plans.json
  python preview.py PROJECT plans.json --clip   # 额外渲染每个方案的 3 秒小样

plans.json 结构：
  {
    "plans": [
      {"id":"a","name":"深蓝科技","style":"vibe","t":8.0,"note":"..."},
      {"id":"b","name":"水墨宣纸","style":"ink","t":8.0,"note":"..."},
      {"id":"c","name":"终端绿","style":"terminal","t":8.0,"note":"..."}
    ]
  }
每套方案可覆盖 contract.style；t 为关键帧时刻。预览只改 content.js，不动 content.json，
渲染完自动恢复，保证正式制作始终以 content.json 为准。
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render as R
import state as vf_state

ENGINE = Path(__file__).resolve().parent


def write_content_js(proj, content):
    (proj / 'content.js').write_text(
        'window.CONTENT = ' + json.dumps(content, ensure_ascii=False, indent=2) + ';\n',
        encoding='utf-8')


def _timeline_end(proj):
    p = proj / 'timeline.json'
    if p.exists():
        try:
            end = json.loads(p.read_text(encoding='utf-8')).get('end')
            if isinstance(end, (int, float)) and end > 0:
                return float(end)
        except Exception:
            pass
    return None


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    started = time.time()
    proj = Path(sys.argv[1]).resolve()
    plans_path = Path(sys.argv[2]).resolve()
    want_clip = '--clip' in sys.argv

    content = json.loads((proj / 'content.json').read_text(encoding='utf-8'))
    plans = json.loads(plans_path.read_text(encoding='utf-8'))['plans']
    pdir = proj / 'previews'
    pdir.mkdir(exist_ok=True)
    backup = (proj / 'content.js').read_text(encoding='utf-8')
    tl_end = _timeline_end(proj)
    written = []

    try:
        for pl in plans:
            pid, style, t = pl['id'], pl.get('style'), float(pl.get('t', 8.0))
            variant = json.loads(json.dumps(content))  # deep copy
            if style:
                variant['contract']['style'] = style
            write_content_js(proj, variant)

            # 取一个靠近 t 且在片内的时刻
            end = tl_end or float(pl.get('end', 90))
            t = max(0.6, min(t, end - 1.0))
            R.stills(proj, [round(t, 2)])
            src = proj / 'review' / f's_{t:07.2f}.png'
            if src.exists():
                dst = pdir / f'plan-{pid}.png'
                shutil.copy2(src, dst)
                written.append(dst.name)
                print(f'preview plan-{pid}: {dst}  style={style or "default"}')
            if want_clip:
                out = pdir / f'plan-{pid}.mp4'
                R.frames(proj, out, max(0.0, t - 0.3), min(end, t + 2.7))
                written.append(out.name)
                print(f'preview clip plan-{pid}: {out}')
    finally:
        (proj / 'content.js').write_text(backup, encoding='utf-8')

    (pdir / 'plans.json').write_text(
        json.dumps({'plans': plans}, ensure_ascii=False, indent=2), encoding='utf-8')
    vf_state.record_stage(proj, 'preview', status='done',
                          inputs_hash=vf_state.content_hash(proj),
                          outputs=[f'previews/{x}' for x in written] + ['previews/plans.json'],
                          meta={'plans': [p.get('id') for p in plans]}, started=started)
    print('content.js restored; previews written to', pdir)


if __name__ == '__main__':
    main()
