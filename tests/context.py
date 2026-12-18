# -*- coding: utf-8 -*-
"""测试公共环境：把 assets/engine 加入 sys.path，并提供最小工程构造工具。"""

import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ENGINE = REPO / 'assets' / 'engine'
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

# 部分引擎模块在 import 时解析 ffmpeg/Edge 路径；测试不真正调用它们，
# 用当前 Python 解释器占位，保证在无 ffmpeg 的环境也能导入。
os.environ.setdefault('VF_FFMPEG', sys.executable)
os.environ.setdefault('VF_EDGE', sys.executable)

ASSET_FILES = ('engine.js', 'shots.js', 'motion.js', 'edits.js', 'styles.js', 'utils.js', 'index.html')


def sample_content():
    return json.loads((REPO / 'content.example.json').read_text(encoding='utf-8'))


def advanced_content():
    return json.loads((REPO / 'content.advanced.example.json').read_text(encoding='utf-8'))


def good_content():
    return {
        'contract': {'title': '测试片', 'deliverName': '测试片.mp4', 'fps': 60, 'style': 'ink'},
        'scenes': [
            {'name': '开场', 'shot': 'deviceHub', 'camera': {'fromScale': 1.0, 'toScale': 1.08},
             'params': {'hub': {'label': 'A'}}, 'lines': [{'text': '这是第一个测试句子。'}]},
            {'name': '展开', 'shot': 'radialCards', 'camera': {'fromScale': 1.0, 'toScale': 1.05},
             'params': {'cards': [1]}, 'lines': [{'text': '这是第二个测试句子。'}]},
            {'name': '路线', 'shot': 'route', 'camera': {'fromScale': 1.0, 'toScale': 1.04},
             'params': {'nodes': [1]}, 'lines': [{'text': '这是第三个测试句子。'}]},
            {'name': '收尾', 'shot': 'endCard', 'camera': {'fromScale': 1.06, 'toScale': 1.0},
             'params': {'title': {}}, 'lines': [{'text': '这是第四个测试句子。'}]},
        ],
    }


def make_timeline(content, line_dur=3.0, scene_gap=0.8, lead_in=1.0, line_gap=0.35, tail=0.25):
    cursor = float(lead_in)
    scenes = []
    for sc in content['scenes']:
        start = round(cursor, 4)
        lines = []
        for ln in sc['lines']:
            lines.append({'at': round(cursor, 4), 'text': ln['text'], 'dur': line_dur})
            cursor += line_dur + line_gap
        scene_end = round(cursor - line_gap + scene_gap, 4)
        cursor = scene_end
        scenes.append({'name': sc['name'], 'sceneStart': start, 'sceneEnd': scene_end, 'lines': lines})
    end = round(cursor + tail, 2)
    return {'end': end, 'scenes': scenes}


def make_project(tmpdir, content=None, timeline=None, with_assets=False):
    proj = Path(tmpdir) / 'proj'
    proj.mkdir(parents=True, exist_ok=True)
    content = sample_content() if content is None else content
    (proj / 'content.json').write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding='utf-8')
    if timeline is not None:
        (proj / 'timeline.json').write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding='utf-8')
    if with_assets:
        for name in ASSET_FILES:
            shutil.copy2(REPO / 'assets' / name, proj / name)
    return proj
