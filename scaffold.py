# -*- coding: utf-8 -*-
"""用内容配置创建新工程：python scaffold.py content.json PROJECT [--audio] [--allow-invalid]

创建前先跑预检校验（validate.py）；有错误时默认中止，--allow-invalid 可跳过。
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / 'assets'
sys.path.insert(0, str(ASSETS / 'engine'))
from validate import format_report, validate_content  # noqa: E402


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src = Path(sys.argv[1]).resolve()
    dst = Path(sys.argv[2]).resolve()
    if not src.exists():
        sys.exit(f'找不到内容文件: {src}')
    if dst.exists() and any(dst.iterdir()) and '--force' not in sys.argv:
        sys.exit(f'{dst} 非空，若确认覆盖请加 --force')

    try:
        content = json.loads(src.read_text(encoding='utf-8'))
    except Exception as exc:
        sys.exit(f'content.json 不是合法 JSON: {exc}')
    report = validate_content(content, root=ASSETS)
    print(format_report(report), flush=True)
    if not report['ok'] and '--allow-invalid' not in sys.argv:
        sys.exit('预检未通过：修正 content.json 后再 scaffold（或加 --allow-invalid 跳过）')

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
    for d in ['review', 'renders', 'audio_lines', 'audio', 'qc', 'pipeline']:
        (dst / d).mkdir(exist_ok=True)
    print('scaffolded:', dst)
    if '--audio' in sys.argv:
        subprocess.run([sys.executable, str(dst / 'engine' / 'make_audio.py')], cwd=str(dst), check=True)
    else:
        print('next: python', dst / 'engine' / 'build.py', dst, 'audio')
        print('      python', dst / 'engine' / 'build.py', dst, 'qc')


if __name__ == '__main__':
    main()
