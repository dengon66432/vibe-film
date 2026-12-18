# -*- coding: utf-8 -*-
"""自动 QC：确定性 + 代表帧 + 转场 + 音轨电平/响度 + 质量门禁 + 报告。

用法：
  python engine/qc.py PROJECT [--force]

说明：成片抽帧与规格核验在 finish.py 交付时完成（review/final_check.jpg、qc/delivery_report.json）。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))
from paths import ffmpeg_path
import gates as vf_gates
import probe as vf_probe
import render as R
import state as vf_state
from version import VERSION

FFMPEG = ffmpeg_path()


def run_qc(project, force: bool = False) -> dict:
    project = Path(project).resolve()
    started = time.time()
    content = json.loads((project / 'content.json').read_text(encoding='utf-8'))
    tl = json.loads((project / 'timeline.json').read_text(encoding='utf-8'))
    review_dir = project / 'review'
    review_dir.mkdir(exist_ok=True)
    qc_dir = project / 'qc'
    qc_dir.mkdir(exist_ok=True)

    inputs_hash = vf_state.qc_inputs_hash(project)
    if not force and vf_state.stage_is_fresh(project, 'qc', inputs_hash, outputs=['qc/report.json']):
        print('[qc] 输入未变化，跳过（--force 强制重跑）', flush=True)
        return json.loads((qc_dir / 'report.json').read_text(encoding='utf-8'))

    scenes = tl['scenes']
    print('[1/5] 确定性自检', flush=True)
    det_ok = R.det(project)

    print('[2/5] 代表帧与拼图', flush=True)
    times = []
    for s in scenes:
        a, b = s['sceneStart'], s['sceneEnd']
        times += [round(a + 1.2, 2), round((a + b) / 2, 2)]
        for ln in s['lines'][:2]:
            times.append(round(ln['at'] + .5, 2))
    times = sorted(set(round(min(t, tl['end'] - .8), 2) for t in times))
    R.stills(project, times)
    R.sheet(project, times[:12], 'qc_scenes')

    print('[3/5] 转场检查', flush=True)
    for s in scenes[:-1]:
        b = s['sceneEnd']
        ts = [round(b - .25 + i * .1, 3) for i in range(6)]
        R.sheet(project, ts, f'qc_transition_{b:.2f}')

    print('[4/5] 音轨电平与响度', flush=True)
    audio_path = project / 'audio' / 'final_mix.wav'
    if not audio_path.exists():
        audio_path = project / 'audio' / 'narration.wav'
    audio = vf_probe.measure_audio(audio_path, FFMPEG)
    print('  audio', audio.get('levels'), audio.get('loudness'), flush=True)
    # 原始旁白在交付时由 finish 归一化到 -14 LUFS；这里只检查削波风险，不因原始响度偏低报警。
    loud_warn = vf_probe.loudness_warnings(audio, check_integrated=False)

    print('[5/5] 质量门禁', flush=True)
    g = vf_gates.run_gates(project)

    failures = []
    if not det_ok:
        failures.append('determinism: --det 乱序重截不一致')
    if not g['ok']:
        reasons = [f"{e['path']}: {e['message']}" for e in (g.get('validation') or {}).get('errors') or []]
        reasons += g.get('violations') or []
        failures.append('gates: ' + ('; '.join(reasons[:5]) or 'validation failed'))
    warnings = list(g.get('warnings') or []) + loud_warn

    contract = content.get('contract') or {}
    deliver = None
    p = project.parent / contract.get('deliverName', '成片.mp4')
    if p.exists():
        deliver = str(p)

    evidence = [str(review_dir / 'qc_scenes.jpg')] + [str(x) for x in sorted(review_dir.glob('qc_transition_*.jpg'))]
    if (review_dir / 'final_check.jpg').exists():
        evidence.append(str(review_dir / 'final_check.jpg'))

    report = {
        'ok': not failures,
        'failures': failures,
        'warnings': warnings,
        'deterministic': det_ok,
        'end': tl['end'],
        'scenes': len(scenes),
        'times_checked': times,
        'audio_levels': audio.get('levels', {}),
        'loudness': audio.get('loudness', {}),
        'gates': {
            'ok': g['ok'],
            'verdict': g['verdict'],
            'score': g['score'],
            'dimensions': {k: v['score'] for k, v in g['dimensions'].items()},
        },
        'deliverable': deliver,
        'style': contract.get('style', 'vibe'),
        'engine': contract.get('engine', 'canvas'),
        'content_hash': vf_state.content_hash(project),
        'timeline_hash': vf_state.timeline_hash(project),
        'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'version': VERSION,
        'evidence': evidence,
    }
    (qc_dir / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

    log = qc_dir / 'review_log.md'
    if not log.exists():
        log.write_text('# 自检记录\n\n（尚未记录自检轮次。看图后运行 `build.py PROJECT review --scores ... --decision ...` 写入第 1 轮。）\n',
                       encoding='utf-8')

    vf_state.record_stage(
        project, 'qc', status='done' if report['ok'] else 'failed',
        inputs_hash=inputs_hash, outputs=['qc/report.json'],
        meta={'deterministic': det_ok, 'verdict': g['verdict'], 'score': g['score']},
        started=started, error=None if report['ok'] else '; '.join(failures),
    )

    try:
        import board
        board.generate(project)
    except Exception as exc:  # 故事板失败不应影响 QC 结论
        print('board skipped:', exc, flush=True)

    print('report:', qc_dir / 'report.json', flush=True)
    print('review log:', log, flush=True)
    return report


def main():
    ap = argparse.ArgumentParser(description='vibe-film 自动 QC')
    ap.add_argument('project', nargs='?', default=None)
    ap.add_argument('--force', action='store_true', help='忽略阶段缓存强制重跑')
    a = ap.parse_args()
    project = Path(a.project).resolve() if a.project else ENGINE.parent
    report = run_qc(project, force=a.force)
    print('QC', 'PASS' if report.get('ok') else 'FAIL', flush=True)
    if not report.get('ok'):
        for f in report.get('failures') or []:
            print('  FAIL', f, flush=True)
    sys.exit(0 if report.get('ok') else 1)


if __name__ == '__main__':
    main()
