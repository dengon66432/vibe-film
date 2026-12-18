# -*- coding: utf-8 -*-
"""内容驱动的音频与时间轴生成：content.json -> 逐句 TTS -> narration.wav + timings.js + content.js。

逐句缓存带内容指纹（文本 / 音色 / 语速）：改了某句只重配那一句；
旧工程已有 wav 但没有指纹记录时先采纳现有文件，不强制重配。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import subprocess
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ffmpeg_path
import state as vf_state

FFMPEG = ffmpeg_path()
SR = 48000
OUTPUTS = ['timeline.json', 'timings.js', 'content.js', 'audio/narration.wav']


def load():
    return json.loads((ROOT / 'content.json').read_text(encoding='utf-8'))


def wav_duration(path):
    with wave.open(str(path), 'rb') as w:
        return w.getnframes() / w.getframerate()


def line_fingerprint(text: str, voice: str, rate: str) -> str:
    raw = json.dumps({'text': text, 'voice': voice, 'rate': rate}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]


def index_path() -> Path:
    return ROOT / 'audio_lines' / 'index.json'


def load_index() -> dict:
    p = index_path()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_index(idx: dict) -> None:
    p = index_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding='utf-8')


def plan_lines(content: dict) -> tuple[list, dict]:
    """返回待生成任务列表与更新后的缓存索引（纯函数，便于测试）。"""
    ctr = content.get('contract') or {}
    voice = ctr.get('voice', 'zh-CN-YunxiNeural')
    rate = ctr.get('rate', '+5%')
    idx = load_index()
    jobs = []
    keep = set()
    for si, sc in enumerate(content.get('scenes') or []):
        for li, ln in enumerate(sc.get('lines') or []):
            key = f'{si:02d}_{li:02d}'
            keep.add(key)
            text = ln.get('ttsText') or ln['text']
            fp = line_fingerprint(text, voice, rate)
            entry = idx.get(key)
            wav = ROOT / 'audio_lines' / f'{key}.wav'
            if wav.exists():
                if entry is None:
                    # 迁移旧工程：已有 wav 但没有指纹记录，先采纳，避免无谓重配。
                    idx[key] = {'fingerprint': fp, 'text': text, 'voice': voice, 'rate': rate, 'adopted': True}
                    continue
                if entry.get('fingerprint') == fp:
                    continue
            jobs.append((si, li, text, key, fp))
    for key in list(idx):
        if key not in keep:
            idx.pop(key)
    return jobs, idx


async def generate(content, force=False):
    import edge_tts

    ctr = content.get('contract') or {}
    voice = ctr.get('voice', 'zh-CN-YunxiNeural')
    rate = ctr.get('rate', '+5%')
    lines = ROOT / 'audio_lines'
    lines.mkdir(exist_ok=True)
    jobs, idx = plan_lines(content)
    total = sum(len(sc.get('lines') or []) for sc in content.get('scenes') or [])
    if force:
        jobs = []
        for si, sc in enumerate(content.get('scenes') or []):
            for li, ln in enumerate(sc.get('lines') or []):
                text = ln.get('ttsText') or ln['text']
                jobs.append((si, li, text, f'{si:02d}_{li:02d}', line_fingerprint(text, voice, rate)))
    print(f'tts lines: total={total} reuse={max(0, total - len(jobs))} generate={len(jobs)}', flush=True)
    if not jobs:
        save_index(idx)
        return
    sem = asyncio.Semaphore(4)

    async def one(si, li, text, key, fp):
        mp3 = lines / f'{key}.mp3'
        wav = lines / f'{key}.wav'
        async with sem:
            for attempt in range(3):
                try:
                    await edge_tts.Communicate(text, voice, rate=rate).save(str(mp3))
                    break
                except Exception as exc:
                    if attempt == 2:
                        raise
                    print('retry tts', si, li, exc)
                    await asyncio.sleep(1.5)
            subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', str(mp3), '-ar', str(SR),
                            '-ac', '1', str(wav)], check=True)
        idx[key] = {'fingerprint': fp, 'text': text, 'voice': voice, 'rate': rate}

    await asyncio.gather(*(one(*j) for j in jobs))
    save_index(idx)


def build(content):
    import numpy as np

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
    return end


def main():
    started = time.time()
    force = '--force' in sys.argv
    c = load()
    inputs_hash = vf_state.audio_inputs_hash(ROOT)
    if not force and vf_state.stage_is_fresh(ROOT, 'audio', inputs_hash, OUTPUTS):
        print('audio: 输入未变化，跳过（--force 强制重跑）', flush=True)
        return
    try:
        asyncio.run(generate(c, force))
        end = build(c)
    except Exception as exc:
        vf_state.record_stage(ROOT, 'audio', status='failed', inputs_hash=inputs_hash, started=started, error=str(exc))
        raise
    vf_state.record_stage(ROOT, 'audio', status='done', inputs_hash=inputs_hash, outputs=OUTPUTS,
                          meta={'end': end}, started=started)


if __name__ == '__main__':
    main()
