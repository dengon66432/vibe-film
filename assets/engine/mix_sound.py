# -*- coding: utf-8 -*-
"""Phase 4：声音设计。sound-plan.json -> 程序化音效 + 旁白 -> final_mix.wav。"""
import json
import math
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SR = 48000


def load():
    content = json.loads((ROOT / 'content.json').read_text(encoding='utf-8'))
    plan_path = ROOT / content.get('soundPlan', 'sound-plan.json')
    plan = json.loads(plan_path.read_text(encoding='utf-8')) if plan_path.exists() else []
    return content, plan


def timeline():
    return json.loads((ROOT / 'timeline.json').read_text(encoding='utf-8'))


def resolve_at(ev, tl):
    if ev.get('at') is not None:
        return float(ev['at'])
    if ev.get('line') is not None:
        si, li = ev.get('scene', 0), int(ev['line'])
        try:
            return float(tl['scenes'][si]['lines'][li]['at'])
        except Exception:
            return 0.0
    if ev.get('scene') is not None:
        return float(tl['scenes'][int(ev['scene'])]['sceneStart'])
    return 0.0


def synth(cue, dur, gain, seed=7):
    n = max(1, int(dur * SR))
    x = np.arange(n, dtype=np.float32) / SR
    rnd = np.random.default_rng(seed)
    env = np.clip(np.sin(math.pi * np.linspace(0, 1, n, dtype=np.float32)), 0, 1)
    if cue in ('whoosh', 'sweep'):
        noise = rnd.standard_normal(n).astype(np.float32)
        kernel = np.ones(32, dtype=np.float32) / 32
        noise = np.convolve(noise, kernel, mode='same')
        f = np.linspace(220, 1400 if cue == 'whoosh' else 600, n, dtype=np.float32)
        return gain * (noise * .7 + np.sin(2 * math.pi * np.cumsum(f) / SR) * .3) * env
    if cue in ('tick', 'click'):
        f = 1400 if cue == 'tick' else 900
        return gain * (np.sin(2 * math.pi * f * x) * .8 + rnd.standard_normal(n) * .2) * np.exp(-x * 18)
    if cue == 'impact':
        return gain * (np.sin(2 * math.pi * 90 * x) + rnd.standard_normal(n) * .35) * np.exp(-x * 7)
    if cue == 'pad':
        return gain * (np.sin(2 * math.pi * 110 * x) + np.sin(2 * math.pi * 164.8 * x) +
                       np.sin(2 * math.pi * 220 * x)) / 3 * env
    return np.zeros(n, dtype=np.float32)


def main():
    content, plan = load()
    tl = timeline()
    with wave.open(str(ROOT / 'audio' / 'narration.wav'), 'rb') as w:
        n = w.getnframes()
        raw = w.readframes(n)
        track = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768.0
    total = int(tl['end'] * SR) + 2400
    out = np.zeros(total, dtype=np.float32)
    out[:min(len(track), total)] = track[:min(len(track), total)]
    for i, ev in enumerate(plan):
        at = resolve_at(ev, tl)
        dur = float(ev.get('duration', .3))
        s = synth(ev.get('cue', 'tick'), dur, float(ev.get('gain', .2)), seed=100 + i)
        st = int(round(at * SR))
        en = min(total, st + len(s))
        if st < total:
            out[st:en] += s[:en - st]
    peak = float(np.max(np.abs(out))) or 1.0
    if peak > .95:
        out *= .95 / peak
    dst = ROOT / 'audio' / 'final_mix.wav'
    with wave.open(str(dst), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(out, -1, 1) * 32767).astype('<i2').tobytes())
    print('sound mix:', dst, 'events', len(plan))


if __name__ == '__main__':
    main()
