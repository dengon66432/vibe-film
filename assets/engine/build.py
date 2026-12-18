# -*- coding: utf-8 -*-
"""一键生产入口：validate / preview / audio / media / asr / sound / gates / qc / review / decisions / board / render / remotion / finish / all。

用法：
  python engine/build.py PROJECT <step> [args...]
  python engine/build.py PROJECT all [--skip-gates] [--force] [--strict]
"""
import json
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
    'validate': [PY, str(ENGINE / 'validate.py'), '{project}'],
    'gates': [PY, str(ENGINE / 'gates.py'), '{project}'],
    'qc': [PY, str(ENGINE / 'qc.py'), '{project}'],
    'preview': [PY, str(ENGINE / 'preview.py'), '{project}', '{project}/plans.json'],
    'review': [PY, str(ENGINE / 'review.py'), '{project}'],
    'decisions': [PY, str(ENGINE / 'decisions.py'), '{project}'],
    'board': [PY, str(ENGINE / 'board.py'), '{project}'],
    'render': [PY, str(ENGINE / 'render_parallel.py'), '{project}'],
    'remotion': [PY, str(ENGINE / 'remotion.py'), '{project}'],
    'finish': [PY, str(ENGINE / 'finish.py'), '{project}'],
}

STEPS = 'validate|preview|audio|media|asr|sound|gates|qc|review|decisions|board|render|remotion|finish|all'


def run(name, project, extra=None):
    cmd = [x.replace('{project}', str(project)) for x in CMDS[name]] + list(extra or [])
    print('\n###', name, flush=True)
    try:
        subprocess.run(cmd, cwd=str(project), check=True)
    except subprocess.CalledProcessError as exc:
        sys.exit(f'### {name} 失败（exit {exc.returncode}）')


def main():
    if len(sys.argv) < 3:
        sys.exit(f'用法: build.py PROJECT <step> [args...]\nstep: {STEPS}')
    project = Path(sys.argv[1]).resolve()
    step = sys.argv[2]
    extra = sys.argv[3:]
    content = json.loads((project / 'content.json').read_text(encoding='utf-8'))

    if step != 'all':
        if step not in CMDS:
            sys.exit(f'未知步骤: {step}\nstep: {STEPS}')
        run(step, project, extra)
        return

    skip_gates = '--skip-gates' in extra
    force = '--force' in extra
    strict = '--strict' in extra
    contract = content.get('contract') or {}
    timeline = contract.get('timelineSource', 'tts')

    order = ['validate']
    order.append('asr' if timeline == 'asr' else 'audio')
    if content.get('media'):
        order.append('media')
    if content.get('sound') or (project / 'sound-plan.json').exists():
        order.append('sound')
    if not skip_gates:
        order.append('gates')
    order.append('qc')
    engine = contract.get('engine', 'canvas')
    order.append('remotion' if engine == 'remotion' else 'render')
    order.append('finish')
    order.append('board')

    for s in order:
        ex = []
        if s == 'audio' and force:
            ex.append('--force')
        elif s == 'qc' and force:
            ex.append('--force')
        elif s in ('render', 'remotion'):
            if skip_gates:
                ex.append('--skip-gates')
            if s == 'render' and force:
                ex.append('--force')
        elif s == 'finish' and strict:
            ex.append('--strict')
        run(s, project, ex)


if __name__ == '__main__':
    main()
