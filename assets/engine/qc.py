# -*- coding: utf-8 -*-
"""自动 QC：确定性 + 代表帧 + 转场 + 音轨电平 + 报告。"""
import io
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))
from paths import ffmpeg_path
import render as R

FFMPEG = ffmpeg_path()
REVIEW = ROOT / 'review'
REVIEW.mkdir(exist_ok=True)


def main():
    tl = json.loads((ROOT / 'timeline.json').read_text(encoding='utf-8'))
    scenes = tl['scenes']
    print('[1/5] 确定性自检', flush=True)
    R.det(ROOT)

    print('[2/5] 代表帧与拼图', flush=True)
    times = []
    for s in scenes:
        a, b = s['sceneStart'], s['sceneEnd']
        times += [round(a + 1.2, 2), round((a + b) / 2, 2)]
        for ln in s['lines'][:2]:
            times.append(round(ln['at'] + .5, 2))
    times = sorted(set(round(min(t, tl['end'] - .8), 2) for t in times))
    R.stills(ROOT, times)
    R.sheet(ROOT, times[:12], 'qc_scenes')

    print('[3/5] 转场检查', flush=True)
    for s in scenes[:-1]:
        b = s['sceneEnd']
        ts = [round(b - .25 + i * .1, 3) for i in range(6)]
        R.sheet(ROOT, ts, f'qc_transition_{b:.2f}')

    print('[4/5] 音轨电平', flush=True)
    audio = ROOT / 'audio' / 'narration.wav'
    levels = {}
    if audio.exists():
        vol = subprocess.run([FFMPEG, '-hide_banner', '-nostats', '-i', str(audio),
                              '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True)
        for line in vol.stderr.splitlines():
            if 'mean_volume' in line:
                levels['mean'] = line.split('mean_volume:')[1].split('dB')[0].strip()
            if 'max_volume' in line:
                levels['max'] = line.split('max_volume:')[1].split('dB')[0].strip()
        print('  audio', levels, flush=True)

    print('[5/5] 成片抽帧（如已生成）', flush=True)
    deliver = None
    content = json.loads((ROOT / 'content.json').read_text(encoding='utf-8'))
    p = ROOT.parent / content['contract'].get('deliverName', '成片.mp4')
    if p.exists():
        deliver = str(p)
        ts = [1.0, tl['end'] / 3, tl['end'] * 2 / 3, tl['end'] - 1.5]
        imgs = []
        for t in ts:
            data = subprocess.run([FFMPEG, '-v', 'error', '-ss', f'{t:.3f}', '-i', deliver,
                                   '-frames:v', '1', '-f', 'image2pipe', '-vcodec', 'png', '-'],
                                  capture_output=True, check=True).stdout
            imgs.append(Image.open(io.BytesIO(data)).convert('RGB').resize((640, 360), Image.LANCZOS))
        sheet = Image.new('RGB', (1280, 720), (10, 10, 10))
        dr = ImageDraw.Draw(sheet)
        for i, (t, im) in enumerate(zip(ts, imgs)):
            x, y = (i % 2) * 640, (i // 2) * 360
            sheet.paste(im, (x, y))
            dr.text((x + 6, y + 338), f'{t:.1f}s', fill=(255, 230, 0))
        sheet.save(REVIEW / 'final_check.jpg', quality=90)

    report = {
        'end': tl['end'], 'scenes': len(scenes), 'times_checked': times,
        'deterministic': 'see stdout', 'audio_levels': levels, 'deliverable': deliver,
        'style': content['contract'].get('style', 'vibe'),
        'evidence': [str(REVIEW / 'qc_scenes.jpg')] + [str(x) for x in REVIEW.glob('qc_transition_*.jpg')]
    }
    qc_dir = ROOT / 'qc'
    qc_dir.mkdir(exist_ok=True)
    (qc_dir / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

    # 自检打分模板：每轮 QC 后人工/自动填写，每项打到 8 分以上。
    log = qc_dir / 'review_log.md'
    if not log.exists():
        rubric = ['开场', '手机可读', '动作', '变化', '构图', '贴合 brief', '声画同步']
        lines = ['# 自检记录', '', '## 第 1 轮', '',
                 '| 项 | 分(1-10) | 问题与时间点到 |',
                 '| --- | --- | --- |']
        lines += ['| ' + r + ' |  |  |' for r in rubric]
        lines += ['', '最严重 3 个问题：', '1. ', '2. ', '3. ', '', '修复：', '']
        log.write_text('\n'.join(lines), encoding='utf-8')

    print('report:', qc_dir / 'report.json', flush=True)
    print('review log:', log, flush=True)


if __name__ == '__main__':
    main()
