# -*- coding: utf-8 -*-
"""可移植的外部工具路径解析。优先用环境变量，其次自动探测。"""
import os
import shutil
from pathlib import Path


def ffmpeg_path():
    env = os.getenv('VF_FFMPEG')
    if env and Path(env).exists():
        return env
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:
        pass
    for name in ('ffmpeg', 'ffmpeg.exe'):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError('找不到 ffmpeg：请设置环境变量 VF_FFMPEG 或安装 imageio-ffmpeg')


def edge_path():
    """返回可执行文件路径；找不到时返回 None，让 Playwright 使用自带 Chromium。"""
    env = os.getenv('VF_EDGE')
    if env and Path(env).exists():
        return env
    candidates = [
        r'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
        r'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
        '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
        '/usr/bin/microsoft-edge'
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    return None
