# -*- coding: utf-8 -*-
"""Phase 3：口播视频预处理器。视频 -> 60fps PNG 帧序列（可抠像）+ 音频 + 浏览器清单。"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ffmpeg_path

FFMPEG = ffmpeg_path()
SR = 48000


def load():
    return json.loads((ROOT / 'content.json').read_text(encoding='utf-8'))


def key_filter(mask, w, h):
    chain = [f'scale={w}:{h}:force_original_aspect_ratio=decrease',
             f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black@0']
    m = mask or {}
    typ = m.get('type', 'none')
    if typ in ('chroma', 'color'):
        color = m.get('color', '#00ff00').replace('#', '0x')
        sim = m.get('similarity', .18)
        blend = m.get('blend', .08)
        fn = 'chromakey' if typ == 'chroma' else 'colorkey'
        chain.append(f'{fn}={color}:{sim}:{blend}')
    chain.append('format=rgba')
    return ','.join(chain)


def prepare(entry, fps):
    mid = entry['id']
    src = ROOT / entry['src']
    if not src.exists():
        raise SystemExit(f'{mid}: 找不到视频 {src}')
    outdir = ROOT / 'media' / mid / 'frames'
    outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob('*.png'):
        old.unlink()
    w = int(entry.get('w', 720)); h = int(entry.get('h', 720))
    vf = key_filter(entry.get('mask'), w, h)
    cmd = [FFMPEG, '-y', '-v', 'error', '-ss', str(entry.get('at', 0)),
           '-t', str(entry.get('duration', 6)), '-i', str(src),
           '-vf', vf, '-r', str(fps), str(outdir / '%06d.png')]
    subprocess.run(cmd, check=True)
    frames = sorted(outdir.glob('*.png'))
    audio_path = ROOT / 'audio' / f'{mid}.wav'
    audio_path.parent.mkdir(exist_ok=True)
    subprocess.run([FFMPEG, '-y', '-v', 'error', '-ss', str(entry.get('at', 0)),
                    '-t', str(entry.get('duration', 6)), '-i', str(src),
                    '-vn', '-ar', str(SR), '-ac', '1', str(audio_path)], check=True)
    manifest = {
        'id': mid, 'w': w, 'h': h, 'fps': fps, 'count': len(frames),
        'at': entry.get('at', 0), 'duration': entry.get('duration', 6),
        'alpha': entry.get('mask', {}).get('type', 'none') != 'none',
        'audio': f'audio/{mid}.wav'
    }
    (ROOT / 'media' / mid / 'manifest.json').write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'{mid}: {len(frames)} frames -> {outdir}')
    return manifest


def main():
    force = '--force' in sys.argv
    content = load()
    entries = content.get('media') or []
    fps = int(content['contract'].get('fps', 60))
    if not entries:
        print('no media declared')
        return
    manifests = {}
    for e in entries:
        manifest_path = ROOT / 'media' / e['id'] / 'manifest.json'
        if manifest_path.exists() and not force:
            manifests[e['id']] = json.loads(manifest_path.read_text(encoding='utf-8'))
            print('cached', e['id'])
        else:
            manifests[e['id']] = prepare(e, fps)
    (ROOT / 'media.js').write_text(
        'window.MEDIA_MANIFEST = ' + json.dumps(manifests, ensure_ascii=False, indent=2) + ';\n',
        encoding='utf-8')
    print('media.js written')


if __name__ == '__main__':
    main()
