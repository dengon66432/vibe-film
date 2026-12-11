# -*- coding: utf-8 -*-
"""Remotion 第二渲染引擎：content.json + timeline.json -> vibe-props.json -> npx remotion render。

输出无声 raw.mp4 到 renders/，与 canvas 引擎一致，交给 finish.py 混入旁白。
用法：python engine/remotion.py PROJECT
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
ROOT_FRAMEWORK = ENGINE.parents[1]  # vibe-film-framework
REMOTION_SRC = ROOT_FRAMEWORK / 'assets' / 'remotion'

# 与 styles.js 保持一致的配色（供 Remotion 端读取）
STYLE_COLORS = {
    'vibe': ('#050b16', '#09162b', '#5ce1ff', '#eaf6ff', 'rgba(150,195,240,.78)', '"Microsoft YaHei","PingFang SC",sans-serif'),
    'ink': ('#f2ece0', '#e8dfcd', '#1f5a50', '#1a1e24', 'rgba(40,46,58,.92)', '"Songti SC","SimSun",serif'),
    'terminal': ('#020805', '#04120b', '#46f0a0', '#c8ffd8', 'rgba(120,220,160,.72)', '"Consolas","Courier New",monospace'),
    'ember': ('#1a0d08', '#3d1a0d', '#ff7a45', '#fff1dc', 'rgba(255,205,160,.78)', '"Microsoft YaHei",sans-serif'),
    'blueprint': ('#071a33', '#0d2b52', '#8fd4ff', '#eaf4ff', 'rgba(180,215,255,.8)', '"Microsoft YaHei",sans-serif'),
    'editorial': ('#111114', '#1c1c20', '#e8453c', '#f6f2ea', 'rgba(230,224,214,.7)', '"Georgia",serif'),
}


def build_props(project):
    content = json.loads((project / 'content.json').read_text(encoding='utf-8'))
    tl = json.loads((project / 'timeline.json').read_text(encoding='utf-8'))
    ctr = content['contract']
    fps = int(ctr.get('fps', 60))
    style = ctr.get('style', 'vibe')
    bg0, bg1, accent, text, muted, font = STYLE_COLORS.get(style, STYLE_COLORS['vibe'])

    scenes = []
    for i, (sc, ts) in enumerate(zip(content['scenes'], tl['scenes'])):
        lines = []
        for entry in ts['lines']:
            lines.append({
                'at': entry['at'],
                'dur': entry.get('dur', 3.0),
                'text': entry['text'],
            })
        scenes.append({
            'name': sc['name'],
            'startFrame': round(ts['sceneStart'] * fps),
            'endFrame': round(ts['sceneEnd'] * fps),
            'title': (sc.get('hud') or {}).get('title') or sc['name'],
            'no': (sc.get('hud') or {}).get('no') or ('0' + str(i + 1)),
            'accent': accent,
            'lines': lines,
        })

    props = {
        'fps': fps,
        'endFrame': round(tl['end'] * fps),
        'title': ctr.get('title', 'Vibe Film'),
        'brand': ctr.get('brand', 'VIBE'),
        'style': style,
        'bg0': bg0, 'bg1': bg1, 'accent': accent,
        'text': text, 'muted': muted, 'font': font,
        'cardStyle': ctr.get('cardStyle', 'blur-slide'),
        'scenes': scenes,
    }
    return props


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    project = Path(sys.argv[1]).resolve()
    props = build_props(project)

    # scaffold 已把 remotion 模板复制到工程内；若缺失则从框架补一份（兼容旧工程）
    rdir = project / 'remotion'
    if not (rdir / 'src' / 'index.ts').exists():
        rdir.mkdir(parents=True, exist_ok=True)
        src = REMOTION_SRC if REMOTION_SRC.exists() else ROOT_FRAMEWORK / 'remotion'
        for item in ['package.json', 'tsconfig.json', 'src']:
            s, d = src / item, rdir / item
            if s.is_dir():
                shutil.copytree(s, d, dirs_exist_ok=True)
            else:
                shutil.copy2(s, d)

    npm = shutil.which('npm') or shutil.which('npm.cmd')
    if not (rdir / 'node_modules' / 'remotion').exists():
        print('installing remotion deps...', flush=True)
        subprocess.run([npm or 'npm', 'install', '--no-audit', '--no-fund'], cwd=str(rdir), check=True, shell=(npm is None))

    (rdir / 'src' / 'vibe-props.json').write_text(
        json.dumps(props, ensure_ascii=False, indent=2), encoding='utf-8')

    out = project / 'renders' / 'raw.mp4'
    out.parent.mkdir(exist_ok=True)
    npx = shutil.which('npx') or shutil.which('npx.cmd')
    # 用本机 Edge 作为浏览器，避免 Remotion 首次下载 113MB Chrome Headless Shell（慢且易被网络中断）
    edge = shutil.which('msedge.exe') or 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
    print('rendering remotion ->', out, flush=True)
    cmd = [npx or 'npx', 'remotion', 'render', 'src/index.ts', 'VibeFilm', str(out)]
    if Path(edge).exists():
        cmd += ['--browser-executable', edge]
    subprocess.run(cmd, cwd=str(rdir), check=True, shell=(npx is None))
    print('remotion raw:', out, out.stat().st_size if out.exists() else 0, flush=True)


if __name__ == '__main__':
    main()
