# -*- coding: utf-8 -*-
"""拼接分段 + 混音 + 交付 MP4 + 规格检查。"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))
from paths import ffmpeg_path

FFMPEG = ffmpeg_path()
RENDERS = ROOT / 'renders'
AUDIO = ROOT / 'audio' / 'final_mix.wav'
if not AUDIO.exists():
    AUDIO = ROOT / 'audio' / 'narration.wav'
CONTENT = json.loads((ROOT / 'content.json').read_text(encoding='utf-8'))
DELIVER = ROOT.parent / CONTENT['contract'].get('deliverName', '成片.mp4')

segs = sorted(RENDERS.glob('seg?.mp4'))
if not segs:
    raw = RENDERS / 'raw.mp4'
    if not raw.exists():
        sys.exit('缺少 renders/raw.mp4，请先渲染')
else:
    lst = RENDERS / 'concat.txt'
    lst.write_text(''.join(f"file '{p.name}'\n" for p in segs), encoding='utf-8')
    raw = RENDERS / 'raw.mp4'
    subprocess.run([FFMPEG, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst),
                    '-c', 'copy', '-movflags', '+faststart', str(raw)], check=True)
    print('concat ->', raw, flush=True)

if not AUDIO.exists():
    sys.exit(f'缺少旁白: {AUDIO}')
final = RENDERS / 'final.mp4'
subprocess.run([FFMPEG, '-y', '-hide_banner', '-loglevel', 'error',
                '-i', str(raw), '-i', str(AUDIO), '-shortest',
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2',
                '-movflags', '+faststart', str(final)], check=True)
shutil.copy2(final, DELIVER)
print('delivered:', DELIVER, DELIVER.stat().st_size, 'bytes', flush=True)
probe = subprocess.run([FFMPEG, '-hide_banner', '-i', str(DELIVER)], capture_output=True, text=True)
for line in probe.stderr.splitlines():
    if any(k in line for k in ('Duration:', 'Stream #0:')):
        print(line.strip(), flush=True)
