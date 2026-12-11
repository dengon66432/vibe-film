# -*- coding: utf-8 -*-
"""从 GitHub contents API 按需拉取 video-shotcraft 的文本素材到本地 vendor 目录。
只拉源码/卡片/规则/索引等文本文件，跳过 mp4/png 等大素材。
"""
import base64
import json
import time
import urllib.request
from pathlib import Path

REPO = 'Vincentwei1021/video-shotcraft'
OUT = Path(__file__).resolve().parent / 'video-shotcraft'
API = 'https://api.github.com/repos/' + REPO + '/contents/'
HEADERS = {'User-Agent': 'vibe-film-vendor', 'Accept': 'application/vnd.github+json'}
SKIP_EXT = {'.mp4', '.webm', '.mov', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.woff', '.woff2', '.ttf', '.mp3', '.wav', '.pdf'}

# 只拉这些路径（目录递归 / 单文件）
TARGETS = [
    'assets/lib/',                 # 组件 + helpers（核心素材）
    'references/shots/',           # 124 张镜头卡（技巧核心）
    'references/aesthetic-rules.md',
    'references/pipeline.md',
    'references/sound-design.md',
    'references/music-beat-sync.md',
    'references/workbench.md',
    'references/shot-index.md',
    'gallery/api/library.json',    # 镜头卡索引
    'template/src/',               # 完整工程骨架
    'template/remotion.config.ts',
    'template/package.json',
    'template/tsconfig.json',
    'template/TEMPLATE.md',
    'assets/audio/ATTRIBUTION.md',
    'README.md',
]


def get_json(path):
    url = API + path
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.load(r)
        except Exception as e:
            if attempt == 2:
                print('  ERR', path, type(e).__name__, e, flush=True)
                return None
            time.sleep(2)


def download(path):
    data = get_json(path)
    if not data:
        return
    if isinstance(data, list):
        for it in data:
            p = it['path']
            if it['type'] == 'dir':
                download(p)
            elif it['type'] == 'file' and Path(p).suffix.lower() not in SKIP_EXT:
                download(p)
        return
    if data.get('type') != 'file':
        return
    content = data.get('content')
    if not content:
        return
    raw = base64.b64decode(content)
    dest = OUT / data['path']
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)
    print('  ok', data['path'], len(raw), flush=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for t in TARGETS:
        print('TARGET', t, flush=True)
        if t.endswith('/'):
            listing = get_json(t.rstrip('/'))
            if not listing:
                continue
            for it in listing:
                p = it['path']
                if it['type'] == 'dir':
                    download(p)
                elif it['type'] == 'file' and Path(p).suffix.lower() not in SKIP_EXT:
                    download(p)
        else:
            download(t)
    (OUT / 'SOURCE.txt').write_text(
        'Source: https://github.com/' + REPO + '\nLicense: Apache-2.0\n'
        'Fetched by vibe-film vendor/fetch_shotcraft.py\n', encoding='utf-8')
    print('DONE', flush=True)


if __name__ == '__main__':
    main()
