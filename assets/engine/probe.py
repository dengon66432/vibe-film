# -*- coding: utf-8 -*-
"""媒体探针与规格核验：ffmpeg 输出解析、响度测量、成片抽帧拼图。

qc.py（渲染前质检）与 finish.py（交付核验）共用，避免两处解析逻辑漂移。
"""

from __future__ import annotations

import io
import re
import subprocess
from pathlib import Path


def parse_probe(text: str) -> dict:
    """解析 `ffmpeg -i` 的 stderr，返回时长 / 分辨率 / 帧率 / 编码信息。"""
    info: dict = {}
    m = re.search(r'Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)', text or '')
    if m:
        info['duration'] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    for line in (text or '').splitlines():
        s = line.strip()
        if 'Video:' in s and 'video_codec' not in info:
            after = s.split('Video:', 1)[1].strip()
            info['video_codec'] = after.split(' ', 1)[0].strip(' ,')
            m2 = re.search(r'(\d{2,5})x(\d{2,5})', after)
            if m2:
                info['width'] = int(m2.group(1))
                info['height'] = int(m2.group(2))
            m3 = re.search(r'([\d.]+)\s*fps', after)
            if m3:
                info['fps'] = float(m3.group(1))
            m4 = re.search(r'\b(yuv[a-z0-9]+|nv12|nv21|rgb24|rgba|gbrp|gray)\b', after)
            if m4:
                info['pix_fmt'] = m4.group(1)
        elif 'Audio:' in s and 'audio_codec' not in info:
            after = s.split('Audio:', 1)[1].strip()
            info['audio_codec'] = after.split(' ', 1)[0].strip(' ,')
            m2 = re.search(r'(\d+)\s*Hz', after)
            if m2:
                info['audio_rate'] = int(m2.group(1))
            m3 = re.search(r'(stereo|mono|5\.1|7\.1)', after)
            if m3:
                info['audio_channels'] = m3.group(1)
    return info


def check_spec(info: dict, expected: dict) -> list[dict]:
    """对照交付规格逐项核验，返回 [{name, ok, detail}]。"""
    checks = []

    def add(name, ok, detail):
        checks.append({'name': name, 'ok': bool(ok), 'detail': detail})

    add('resolution', info.get('width') == expected.get('width') and info.get('height') == expected.get('height'),
        f"{info.get('width')}x{info.get('height')}（期望 {expected.get('width')}x{expected.get('height')}）")
    exp_fps = expected.get('fps')
    got_fps = info.get('fps')
    add('fps', got_fps is not None and exp_fps is not None and abs(float(got_fps) - float(exp_fps)) <= 0.05,
        f"{got_fps} fps（期望 {exp_fps}）")
    add('video_codec', info.get('video_codec') == expected.get('video_codec'),
        f"{info.get('video_codec')}（期望 {expected.get('video_codec')}）")
    add('pix_fmt', info.get('pix_fmt') == expected.get('pix_fmt'),
        f"{info.get('pix_fmt')}（期望 {expected.get('pix_fmt')}）")
    add('audio_codec', info.get('audio_codec') == expected.get('audio_codec'),
        f"{info.get('audio_codec')}（期望 {expected.get('audio_codec')}）")
    exp_end = expected.get('duration')
    got_dur = info.get('duration')
    if exp_end:
        ok = got_dur is not None and abs(float(got_dur) - float(exp_end)) <= 0.8
        add('duration', ok, f"{got_dur}s（时间轴 {exp_end}s，容差 0.8s）")
    return checks


def parse_ebur128(text: str) -> dict:
    """解析 ffmpeg `ebur128=peak=true` 的汇总输出。"""
    lufs = re.findall(r'I:\s*(-?[\d.]+)\s*LUFS', text or '')
    peaks = re.findall(r'Peak:\s*(-?[\d.]+)\s*dBFS', text or '')
    return {
        'integrated_lufs': float(lufs[-1]) if lufs else None,
        'true_peak_dbtp': float(peaks[-1]) if peaks else None,
    }


def parse_volumedetect(text: str) -> dict:
    out = {}
    for line in (text or '').splitlines():
        if 'mean_volume' in line:
            out['mean'] = line.split('mean_volume:')[1].split('dB')[0].strip()
        if 'max_volume' in line:
            out['max'] = line.split('max_volume:')[1].split('dB')[0].strip()
    return out


def measure_audio(path, ffmpeg: str) -> dict:
    """测量音量与响度。返回 {file, levels, loudness}；文件不存在时返回空值。"""
    info = {'file': str(path), 'levels': {}, 'loudness': {'integrated_lufs': None, 'true_peak_dbtp': None}}
    p = Path(path)
    if not p.exists():
        return info
    try:
        vol = subprocess.run([ffmpeg, '-hide_banner', '-nostats', '-i', str(p),
                              '-af', 'volumedetect', '-f', 'null', '-'],
                             capture_output=True, text=True)
        info['levels'] = parse_volumedetect(vol.stderr)
    except Exception:
        pass
    try:
        eb = subprocess.run([ffmpeg, '-hide_banner', '-nostats', '-i', str(p),
                             '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                            capture_output=True, text=True)
        info['loudness'] = parse_ebur128(eb.stderr)
    except Exception:
        pass
    return info


def loudness_warnings(audio_info: dict, check_integrated: bool = True) -> list[str]:
    """按 -14 LUFS ±2.5、真峰值 ≤ -1 dBTP 给出提示（不阻断）。

    check_integrated=False 用于 QC 阶段的原始旁白（交付时 finish 会归一化到目标响度）。
    """
    warnings = []
    lufs = (audio_info.get('loudness') or {}).get('integrated_lufs')
    peak = (audio_info.get('loudness') or {}).get('true_peak_dbtp')
    if check_integrated and lufs is not None and not (-16.5 <= lufs <= -11.5):
        warnings.append(f'响度 {lufs:.1f} LUFS 偏离目标 -14 LUFS（允许 -16.5..-11.5）')
    if peak is not None and peak > -1.0:
        warnings.append(f'真峰值 {peak:.1f} dBTP 高于 -1 dBTP，可能削波')
    return warnings


def loudness_filter(audio_path, ffmpeg: str, target_lufs: float = -14.0,
                    peak_db: float = -1.5, tolerance: float = 0.5, max_iter: int = 3):
    """为交付混音生成响度归一化滤镜：静态增益 + 前视限幅，迭代校准到目标响度。

    edge-tts 等原始旁白通常只有 -25 LUFS 左右、峰值却很高，单靠 loudnorm 单遍会落到
    -16.5 LUFS 达不到 -14；这里用「测量 → 增益 → alimiter → 复测」闭式校准，
    返回可直接传给 ffmpeg `-af` 的滤镜串；已经达标或失败时返回 None（保持原样）。
    """
    p = Path(audio_path)
    if not p.exists():
        return None
    try:
        import tempfile
        import os
        base = measure_audio(p, ffmpeg)
        lufs = (base.get('loudness') or {}).get('integrated_lufs')
        if lufs is None or abs(lufs - target_lufs) <= 1.0:
            return None
        limit = 10 ** (peak_db / 20.0)
        gain = target_lufs - lufs
        best = None
        fd, tmp = tempfile.mkstemp(suffix='.wav')
        os.close(fd)
        try:
            for _ in range(max(1, max_iter)):
                filt = f'volume={gain:.2f}dB,alimiter=limit={limit:.3f}:attack=5:release=50:level=false'
                r = subprocess.run([ffmpeg, '-y', '-v', 'error', '-i', str(p), '-af', filt,
                                    '-ar', '48000', '-ac', '2', tmp], capture_output=True, text=True)
                if r.returncode != 0:
                    break
                after = measure_audio(tmp, ffmpeg)
                new_i = (after.get('loudness') or {}).get('integrated_lufs')
                best = filt
                if new_i is None:
                    break
                delta = target_lufs - new_i
                if abs(delta) <= tolerance:
                    break
                gain += delta
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
        return best
    except Exception:
        return None


def frame_sheet(video, end: float, out_path, ffmpeg: str, times=None) -> bool:
    """从成片抽 4 帧拼成 2x2 检查图（review/final_check.jpg）。需要 Pillow，失败返回 False。"""
    try:
        from PIL import Image, ImageDraw
    except Exception:
        return False
    video = Path(video)
    if not video.exists():
        return False
    end = float(end or 0.0)
    ts = times or [1.0, end / 3, end * 2 / 3, max(0.1, end - 1.5)]
    imgs = []
    for t in ts:
        try:
            data = subprocess.run([ffmpeg, '-v', 'error', '-ss', f'{t:.3f}', '-i', str(video),
                                   '-frames:v', '1', '-f', 'image2pipe', '-vcodec', 'png', '-'],
                                  capture_output=True, check=True).stdout
            imgs.append(Image.open(io.BytesIO(data)).convert('RGB').resize((640, 360), Image.LANCZOS))
        except Exception:
            return False
    sheet = Image.new('RGB', (1280, 720), (10, 10, 10))
    dr = ImageDraw.Draw(sheet)
    for i, (t, im) in enumerate(zip(ts, imgs)):
        x, y = (i % 2) * 640, (i // 2) * 360
        sheet.paste(im, (x, y))
        dr.text((x + 6, y + 338), f'{t:.1f}s', fill=(255, 230, 0))
    out_path = Path(out_path)
    out_path.parent.mkdir(exist_ok=True)
    sheet.save(out_path, quality=90)
    return True
