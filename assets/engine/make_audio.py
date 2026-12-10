# -*- coding: utf-8 -*-
"""内容驱动的音频与时间轴生成：content.json -> 逐句 TTS -> narration.wav + timings.js + content.js。"""
import asyncio
import json
import subprocess
import sys
import wave
from pathlib import Path

import edge_tts
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ffmpeg_path

FFMPEG = ffmpeg_path()
SR = 48000


def load():
    return json.loads((ROOT / 'content.json').read_text(encoding='utf-8'))


def wav_duration(path):
    with wave.open(str(path), 'rb') as w:
        return w.getnframes() / w.getframerate()


async def generate(content, force=False):
    ctr = content['contract']
    lines = ROOT / 'audio_lines'
    lines.mkdir(exist_ok=True)
    jobs = []
    for si, sc in enumerate(content['scenes']):
        for li, ln in enumerate(sc['lines']):
            jobs.append((si, li, ln.get('ttsText') or ln['text']))
    sem = asyncio.Semaphore(4)

    async def one(si, li, text):
        mp3 = lines / f'{si:02d}_{li:02d}.mp3'
        wav = lines / f'{si:02d}_{li:02d}.wav'
        if wav.exists() and not force:
            return
        async with sem:
            for attempt in range(3):
                try:
                    await edge_tts.Communicate(text, ctr.get('voice', 'zh-CN-YunxiNeural'),
                                               rate=ctr.get('rate', '+5%')).save(str(mp3))
                    break
                except Exception as exc:
                    if attempt == 2:
                        raise
                    print('retry tts', si, li, exc)
                    await asyncio.sleep(1.5)
            subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', str(mp3), '-ar', str(SR),
                            '-ac', '1', str(wav)], check=True)

    await asyncio.gather(*(one(*j) for j in jobs))
    print('tts lines:', len(jobs))


def build(content):
    ctr = content['contract']
    pos = float(ctr.get('leadIn', 1.1))
    lg = float(ctr.get('lineGap', .35))
    sg = float(ctr.get('sceneGap', .8))
    timings, chunks = [], []
    for si, sc in enumerate(content['scenes']):
        start = pos
        entries = []
        for li, ln in enumerate(sc['lines']):
            wav = ROOT / 'audio_lines' / f'{si:02d}_{li:02d}.wav'
            dur = wav_duration(wav)
            at = round(pos, 4)
            entries.append({'at': at, 'text': ln['text'], 'dur': round(dur, 4)})
            with wave.open(str(wav), 'rb') as w:
                pcm = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype(np.float32) / 32768.0
            chunks.append((at, pcm))
            pos += dur + lg
        scene_end = round(pos - lg + sg, 4)
        pos = scene_end
        timings.append({'name': sc['name'], 'sceneStart': round(start, 4),
                        'sceneEnd': scene_end, 'lines': entries})
    end = round(pos + float(ctr.get('tail', .25)), 2)
    total = int(end * SR) + 2400
    track = np.zeros(total, dtype=np.float32)
    for at, pcm in chunks:
        i = int(round(at * SR))
        track[i:i + len(pcm)] += pcm * .92
    peak = float(np.max(np.abs(track))) or 1.0
    if peak > .95:
        track *= .95 / peak
    pcm16 = np.clip(track * 32767, -32768, 32767).astype('<i2')
    adir = ROOT / 'audio'
    adir.mkdir(exist_ok=True)
    with wave.open(str(adir / 'narration.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm16.tobytes())

    (ROOT / 'timings.js').write_text(
        'window.COMBINED_TIMINGS = ' + json.dumps(timings, ensure_ascii=False, indent=2) + ';\n' +
        'window.FILM_END = ' + str(end) + ';\n', encoding='utf-8')
    (ROOT / 'content.js').write_text(
        'window.CONTENT = ' + json.dumps(content, ensure_ascii=False, indent=2) + ';\n', encoding='utf-8')
    (ROOT / 'timeline.json').write_text(
        json.dumps({'end': end, 'scenes': timings}, ensure_ascii=False, indent=2), encoding='utf-8')
    print('END', end)
    for s in timings:
        print(f"  {s['sceneStart']:6.2f} - {s['sceneEnd']:6.2f}  {s['name']}")


if __name__ == '__main__':
    import sys
    force = '--force' in sys.argv
    c = load()
    asyncio.run(generate(c, force))
    build(c)
