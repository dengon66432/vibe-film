# -*- coding: utf-8 -*-
"""一键生产入口：audio / qc / render / finish / all。"""
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
PY = sys.executable

CMDS = {
    'audio': [PY, str(ENGINE / 'make_audio.py')],
    'media': [PY, str(ENGINE / 'media.py')],
    'sound': [PY, str(ENGINE / 'mix_sound.py')],
    'asr': [PY, str(ENGINE / 'asr.py')],
    'qc': [PY, str(ENGINE / 'qc.py')],
    'preview': [PY, str(ENGINE / 'preview.py'), '{project}', '{project}/plans.json'],
    'render': [PY, str(ENGINE / 'render_parallel.py'), '{project}'],
    'remotion': [PY, str(ENGINE / 'remotion.py'), '{project}'],
    'finish': [PY, str(ENGINE / 'finish.py')],
}


def run(name, project):
    cmd = [x.replace('{project}', str(project)) for x in CMDS[name]]
    print('\n###', name, flush=True)
    subprocess.run(cmd, cwd=str(project), check=True)


def main():
    if len(sys.argv) < 3:
        sys.exit('用法: build.py PROJECT audio|qc|render|finish|all')
    project = Path(sys.argv[1]).resolve()
    step = sys.argv[2]
    import json
    content = json.loads((project / 'content.json').read_text(encoding='utf-8'))
    if step == 'all':
        timeline = content.get('contract', {}).get('timelineSource', 'tts')
        order = ['asr' if timeline == 'asr' else 'audio']
        if content.get('media'):
            order.append('media')
        if content.get('sound') or (project / 'sound-plan.json').exists():
            order.append('sound')
        order += ['qc']
        # 双引擎：contract.engine=remotion 走 Remotion 渲染，否则走 Canvas 逐帧
        engine = content.get('contract', {}).get('engine', 'canvas')
        order += ['remotion' if engine == 'remotion' else 'render']
        order += ['finish']
    else:
        order = [step]
    for s in order:
        run(s, project)


if __name__ == '__main__':
    main()
