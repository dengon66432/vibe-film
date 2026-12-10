# -*- coding: utf-8 -*-
"""分段并行渲染 + 断点续渲 + 拼接。坏段（无 moov）自动重渲。"""
import argparse
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
from paths import ffmpeg_path
import render as R

FFMPEG = ffmpeg_path()


def valid_mp4(path):
    if not path.exists() or path.stat().st_size < 100000:
        return False
    with path.open('rb') as f:
        head = f.read(200000)
        if b'moov' in head:
            return True
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - 200000))
        return b'moov' in f.read()


def work(job):
    proj_s, a, b, name, force = job
    proj = Path(proj_s)
    out = proj / 'renders' / f'{name}.mp4'
    if not force and valid_mp4(out):
        print('skip', name, flush=True)
        return name
    if out.exists():
        out.unlink()
    R.frames(proj, out, a, b)
    if not valid_mp4(out):
        raise RuntimeError(f'{name} 渲染后仍未正确封装')
    return name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    proj = Path(a.project).resolve()
    end = float(json.loads((proj / 'timeline.json').read_text(encoding='utf-8'))['end'])
    fps = 60
    total = round(end * fps)
    n = a.workers
    bounds = [round(total * i / n) for i in range(n + 1)]
    jobs = []
    for i in range(n):
        lo = bounds[i] / fps
        hi = (bounds[i + 1] if i < n - 1 else total) / fps
        jobs.append((str(proj), lo, hi, f'seg{i}', a.force))
    print('segments:', [(round(j[1], 3), round(j[2], 3)) for j in jobs], flush=True)
    with ProcessPoolExecutor(max_workers=n) as ex:
        for done in ex.map(work, jobs):
            print('finished', done, flush=True)
    lst = proj / 'renders' / 'concat.txt'
    lst.write_text(''.join(f"file 'seg{i}.mp4'\n" for i in range(n)), encoding='utf-8')
    raw = proj / 'renders' / 'raw.mp4'
    if raw.exists():
        raw.unlink()
    subprocess.run([FFMPEG, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst),
                    '-c', 'copy', '-movflags', '+faststart', str(raw)], check=True)
    print('raw:', raw, raw.stat().st_size, 'bytes', flush=True)


if __name__ == '__main__':
    main()
