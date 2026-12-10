# -*- coding: utf-8 -*-
"""Phase 4：把口播 ASR 转写结果导入为帧精确时间轴。

转写 JSON 由 Agent 调用 ASR 工具生成，放在 asr/transcript.json，
支持 [{start,end,text}]、{"segments":[...]} 或 [{start,end,word}]。
若 content.contract.asrAudio 指定音频，会转成 audio/narration.wav 作为主音轨。
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ffmpeg_path

FFMPEG = ffmpeg_path()
SR = 48000


def load_content():
    return json.loads((ROOT / 'content.json').read_text(encoding='utf-8'))


def read_items(path):
    raw = json.loads(path.read_text(encoding='utf-8'))
    if isinstance(raw, dict):
        raw = raw.get('segments') or raw.get('items') or raw.get('words') or []
    items = []
    for it in raw:
        s = it.get('start')
        e = it.get('end')
        text = it.get('text') or it.get('word') or it.get('token') or ''
        if s is None or e is None or not text:
            continue
        items.append({'start': float(s), 'end': float(e), 'text': str(text)})
    items.sort(key=lambda x: x['start'])
    return items


def norm(s):
    return re.sub(r'[\s，。！？、；：,.!?;:]', '', str(s))


def match(items, lines):
    """按文本相似度把台词映射到 ASR 时间片；退化时按顺序分配。"""
    used = [False] * len(items)
    out = []
    for ln in lines:
        target = norm(ln.get('ttsText') or ln['text'])
        best, score = -1, 0.0
        for i, it in enumerate(items):
            if used[i]:
                continue
            src = norm(it['text'])
            if not src:
                continue
            common = sum(1 for ch in set(target) if ch in src)
            v = common / max(1, len(set(target)))
            if v > score:
                best, score = i, v
        if best >= 0 and score >= .25:
            used[best] = True
            out.append(items[best])
        else:
            out.append(None)
    # 未匹配到的按顺序补
    spare = [it for i, it in enumerate(items) if not used[i]]
    for i, v in enumerate(out):
        if v is None and i < len(spare):
            out[i] = spare.pop(0)
    return out


def ensure_audio(content):
    ctr = content['contract']
    dst = ROOT / 'audio' / 'narration.wav'
    dst.parent.mkdir(exist_ok=True)
    src = ctr.get('asrAudio')
    if not src and content.get('media'):
        src = content['media'][0].get('audio') or f"audio/{content['media'][0]['id']}.wav"
    if not src:
        return
    p = Path(src)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        print('ASR 音源不存在，沿用已有 narration.wav:', p)
        return
    tmp = ROOT / 'audio' / 'asr_source.wav'
    shutil.copy2(p, tmp)
    subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', str(tmp),
                    '-ar', str(SR), '-ac', '1', str(dst)], check=True)
    tmp.unlink(missing_ok=True)
    print('narration from ASR audio:', dst)


def build(content, items):
    ctr = content['contract']
    lg = float(ctr.get('lineGap', .35)); sg = float(ctr.get('sceneGap', .8))
    timings = []
    cursor = float(ctr.get('leadIn', 1.1))
    mapping = []
    for si, sc in enumerate(content['scenes']):
        s_lines = match(items, sc['lines'])
        start = cursor
        entries = []
        for li, ln in enumerate(sc['lines']):
            hit = s_lines[li]
            if hit:
                at = round(cursor, 4); dur = round(max(.2, hit['end'] - hit['start']), 4)
                mapping.append({'scene': si, 'line': li, 'asrStart': hit['start'], 'asrEnd': hit['end'], 'at': at})
            else:
                at = round(cursor, 4); dur = 2.0
            entries.append({'at': at, 'text': ln['text'], 'dur': dur})
            cursor += dur + lg
        scene_end = round(cursor - lg + sg, 4)
        cursor = scene_end
        timings.append({'name': sc['name'], 'sceneStart': round(start, 4),
                        'sceneEnd': scene_end, 'lines': entries})
    end = round(cursor + float(ctr.get('tail', .25)), 2)
    (ROOT / 'timings.js').write_text(
        'window.COMBINED_TIMINGS = ' + json.dumps(timings, ensure_ascii=False, indent=2) + ';\n' +
        'window.FILM_END = ' + str(end) + ';\n', encoding='utf-8')
    (ROOT / 'content.js').write_text(
        'window.CONTENT = ' + json.dumps(content, ensure_ascii=False, indent=2) + ';\n', encoding='utf-8')
    (ROOT / 'timeline.json').write_text(
        json.dumps({'end': end, 'scenes': timings}, ensure_ascii=False, indent=2), encoding='utf-8')
    (ROOT / 'asr' ).mkdir(exist_ok=True)
    (ROOT / 'asr' / 'map.json').write_text(
        json.dumps(mapping, ensure_ascii=False, indent=2), encoding='utf-8')
    print('ASR timeline END', end, 'lines', len(mapping))


def main():
    content = load_content()
    if content['contract'].get('timelineSource') != 'asr':
        print('timelineSource 不是 asr，跳过')
        return
    path = ROOT / content['contract'].get('asrTranscript', 'asr/transcript.json')
    if not path.exists():
        raise SystemExit(f'缺少 ASR 转写: {path}')
    ensure_audio(content)
    build(content, read_items(path))


if __name__ == '__main__':
    main()
