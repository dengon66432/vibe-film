# -*- coding: utf-8 -*-
"""拼接分段 + 混音 + 交付 MP4 + 规格核验 + 交付报告。

用法：
  python engine/finish.py PROJECT [--strict]

产物：
  交付 MP4（工程上级目录 / contract.deliverName）
  renders/final.mp4
  review/final_check.jpg        成片 4 帧抽检图（需 Pillow）
  qc/delivery_report.json       规格核验 / 哈希 / 响度 / 自检与门禁状态

--strict：自检未通过或门禁未通过时以非零退出码结束（默认只警告并记录）。
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))
from paths import ffmpeg_path
import decisions as vf_decisions
import probe as vf_probe
import review as vf_review
import state as vf_state
from version import VERSION

FFMPEG = ffmpeg_path()


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser(description='vibe-film 合成与交付')
    ap.add_argument('project', nargs='?', default=None)
    ap.add_argument('--strict', action='store_true', help='自检未通过 / 门禁未通过时以非零退出码结束')
    a = ap.parse_args()
    project = Path(a.project).resolve() if a.project else ENGINE.parent
    started = time.time()

    renders = project / 'renders'
    audio = project / 'audio' / 'final_mix.wav'
    if not audio.exists():
        audio = project / 'audio' / 'narration.wav'
    content = json.loads((project / 'content.json').read_text(encoding='utf-8'))
    contract = content.get('contract') or {}
    deliver = project.parent / contract.get('deliverName', '成片.mp4')
    timeline = _read_json(project / 'timeline.json') or {}

    segs = sorted(renders.glob('seg?.mp4'))
    raw = renders / 'raw.mp4'
    if segs:
        lst = renders / 'concat.txt'
        lst.write_text(''.join(f"file '{p.name}'\n" for p in segs), encoding='utf-8')
        subprocess.run([FFMPEG, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst),
                        '-c', 'copy', '-movflags', '+faststart', str(raw)], check=True)
        print('concat ->', raw, flush=True)
    elif not raw.exists():
        sys.exit('缺少 renders/raw.mp4，请先渲染')

    if not audio.exists():
        sys.exit(f'缺少旁白: {audio}')
    final = renders / 'final.mp4'
    loud_filter = vf_probe.loudness_filter(audio, FFMPEG)
    if loud_filter:
        print('loudness normalize:', loud_filter, flush=True)
    # 显式映射：画面取 raw.mp4，声音取旁白/混音——Remotion 的 raw 自带静音轨，不能让它顶替旁白。
    raw_info = vf_probe.parse_probe(
        subprocess.run([FFMPEG, '-hide_banner', '-i', str(raw)], capture_output=True, text=True).stderr)
    raw_pix = raw_info.get('pix_fmt')
    video_args = ['-c:v', 'copy']
    if raw_pix and raw_pix != 'yuv420p':
        # 旧工程 / 未指定 bt709 的 Remotion 输出可能是全范围 yuvj420p：转回有限范围 yuv420p(tv)。
        print(f'pix_fmt normalize: {raw_pix} -> yuv420p(tv)', flush=True)
        video_args = ['-vf', 'scale=in_range=full:out_range=tv,format=yuv420p', '-color_range', 'tv',
                      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '14', '-preset', 'medium']
    mix_cmd = [FFMPEG, '-y', '-hide_banner', '-loglevel', 'error',
               '-i', str(raw), '-i', str(audio), '-map', '0:v:0', '-map', '1:a:0', '-shortest']
    mix_cmd += video_args
    if loud_filter:
        mix_cmd += ['-af', loud_filter]
    mix_cmd += ['-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2',
                '-movflags', '+faststart', str(final)]
    subprocess.run(mix_cmd, check=True)
    shutil.copy2(final, deliver)
    print('delivered:', deliver, deliver.stat().st_size, 'bytes', flush=True)

    # ---- 规格核验 ----
    pr = subprocess.run([FFMPEG, '-hide_banner', '-i', str(final)], capture_output=True, text=True)
    info = vf_probe.parse_probe(pr.stderr)
    expected = {
        'width': 1920, 'height': 1080,
        'fps': contract.get('fps', 60),
        'video_codec': 'h264', 'pix_fmt': 'yuv420p', 'audio_codec': 'aac',
        'duration': timeline.get('end'),
    }
    checks = vf_probe.check_spec(info, expected)
    spec_ok = all(c['ok'] for c in checks)
    for c in checks:
        print(('  [OK]   ' if c['ok'] else '  [FAIL] ') + f"{c['name']}: {c['detail']}", flush=True)

    # ---- 响度与成片抽帧 ----
    audio_info = vf_probe.measure_audio(final, FFMPEG)
    warnings = list(vf_probe.loudness_warnings(audio_info))
    sheet_ok = vf_probe.frame_sheet(deliver, timeline.get('end') or info.get('duration') or 0,
                                    project / 'review' / 'final_check.jpg', FFMPEG)

    # ---- 自检 / 门禁 / 决策状态 ----
    rev = vf_review.review_status(project)
    gates = _read_json(project / 'qc' / 'gates.json')
    decisions = vf_decisions.current_decisions(project)
    if not rev.get('passed'):
        warnings.append('自检未通过或未记录：交付前建议完成 review（build.py PROJECT review ...）')
    if not gates:
        warnings.append('尚未运行质量门禁：建议先跑 build.py PROJECT gates')
    elif not gates.get('ok'):
        warnings.append('质量门禁未通过：' + '; '.join((gates.get('violations') or [])[:2] or ['validation failed']))
    if not decisions:
        warnings.append('尚未记录任何决策：建议用 build.py PROJECT decisions 追加关键选择')

    report = {
        'version': VERSION,
        'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'delivered': str(deliver),
        'size': deliver.stat().st_size,
        'sha256': vf_state.file_sha256(deliver),
        'duration': info.get('duration'),
        'width': info.get('width'),
        'height': info.get('height'),
        'fps': info.get('fps'),
        'video_codec': info.get('video_codec'),
        'pix_fmt': info.get('pix_fmt'),
        'audio_codec': info.get('audio_codec'),
        'audio_rate': info.get('audio_rate'),
        'audio_channels': info.get('audio_channels'),
        'engine': contract.get('engine', 'canvas'),
        'style': contract.get('style', 'vibe'),
        'fps_expected': expected['fps'],
        'timeline_end': timeline.get('end'),
        'spec_ok': spec_ok,
        'checks': checks,
        'review': {
            'passed': bool(rev.get('passed')),
            'rounds': rev.get('rounds', 0),
            'latest_decision': rev.get('latest_decision'),
            'min_score': rev.get('min_score'),
        },
        'gates': ({'ok': gates.get('ok'), 'verdict': gates.get('verdict'), 'score': gates.get('score')}
                  if isinstance(gates, dict) else None),
        'decisions': len(decisions),
        'loudness': audio_info.get('loudness'),
        'final_check': sheet_ok,
        'warnings': warnings,
    }
    qc_dir = project / 'qc'
    qc_dir.mkdir(exist_ok=True)
    (qc_dir / 'delivery_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

    vf_state.record_stage(
        project, 'finish', status='done' if spec_ok else 'failed',
        inputs_hash=vf_state.finish_inputs_hash(project),
        outputs=['renders/final.mp4', 'qc/delivery_report.json'],
        meta={'spec_ok': spec_ok, 'delivered': str(deliver), 'size': report['size']},
        started=started, error=None if spec_ok else 'spec check failed',
    )
    try:
        import board
        board.generate(project)
    except Exception as exc:
        print('board skipped:', exc, flush=True)

    print('delivery report:', qc_dir / 'delivery_report.json', flush=True)
    for w in warnings:
        print('  WARN', w, flush=True)

    strict_fail = bool(a.strict) and (not rev.get('passed') or (isinstance(gates, dict) and not gates.get('ok')))
    if not spec_ok:
        sys.exit('交付规格核验未通过（见 qc/delivery_report.json）')
    if strict_fail:
        sys.exit('--strict：自检或门禁未通过')


if __name__ == '__main__':
    main()
