# -*- coding: utf-8 -*-
"""用内容配置创建新工程：python scaffold.py content.json PROJECT [--audio]"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / 'assets'


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src = Path(sys.argv[1]).resolve()
    dst = Path(sys.argv[2]).resolve()
    if not src.exists():
        sys.exit(f'找不到内容文件: {src}')
    if dst.exists() and any(dst.iterdir()) and '--force' not in sys.argv:
        sys.exit(f'{dst} 非空，若确认覆盖请加 --force')
    dst.mkdir(parents=True, exist_ok=True)
    for item in ASSETS.iterdir():
        target = dst / item.name
        if item.is_dir():
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)
    shutil.copy2(src, dst / 'content.json')
    for d in ['review', 'renders', 'audio_lines', 'audio', 'qc']:
        (dst / d).mkdir(exist_ok=True)
    print('scaffolded:', dst)
    if '--audio' in sys.argv:
        subprocess.run([sys.executable, str(dst / 'engine' / 'make_audio.py')], cwd=str(dst), check=True)


if __name__ == '__main__':
    main()
