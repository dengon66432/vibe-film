# -*- coding: utf-8 -*-
"""分段并行渲染 + 断点续渲 + 拼接。

- 每段带输入指纹（content + timeline + 引擎 JS + fps + 分段边界）：
  输入未变且 MP4 封装完整 → 跳过；内容改过 → 旧段自动失效重渲；
- 坏段（无 moov）自动重渲；
- 默认 2 段并行；并发 Edge 过多导致页面加载超时时，自动减半并发重试失败分段；
- 渲染前跑质量门禁，不通过默认阻断（--skip-gates 可跳过）。
"""
import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
from paths import ffmpeg_path
import gates as vf_gates
import render as R
import state as vf_state
from version import VERSION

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


def meta_path(proj, name):
    return Path(proj) / 'renders' / f'{name}.meta.json'


def segment_fresh(proj, name, render_hash, a, b, fps):
    out = Path(proj) / 'renders' / f'{name}.mp4'
    if not valid_mp4(out):
        return False
    try:
        meta = json.loads(meta_path(proj, name).read_text(encoding='utf-8'))
    except Exception:
        return False
    return (meta.get('hash') == render_hash and abs(meta.get('a', -1) - a) < 1e-9
            and abs(meta.get('b', -1) - b) < 1e-9 and meta.get('fps') == fps)


def work(job):
    proj_s, a, b, name, force, render_hash, fps = job
    proj = Path(proj_s)
    out = proj / 'renders' / f'{name}.mp4'
    if not force and segment_fresh(proj, name, render_hash, a, b, fps):
        print('skip', name, flush=True)
        return name
    if out.exists():
        out.unlink()
    meta_path(proj, name).unlink(missing_ok=True)
    R.frames(proj, out, a, b)
    if not valid_mp4(out):
        raise RuntimeError(f'{name} 渲染后仍未正确封装')
    meta_path(proj, name).write_text(json.dumps({
        'hash': render_hash, 'a': a, 'b': b, 'fps': fps, 'engine': 'canvas',
        'version': VERSION, 'finished_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    return name


def _run_batch(jobs, workers):
    """并发执行一批分段任务，返回失败的任务列表（不抛出，交给上层降级重试）。"""
    failed = []
    with ProcessPoolExecutor(max_workers=max(1, workers)) as ex:
        futs = {ex.submit(work, j): j for j in jobs}
        for fut in as_completed(futs):
            job = futs[fut]
            try:
                print('finished', fut.result(), flush=True)
            except Exception as exc:
                print('failed', job[3], repr(exc), flush=True)
                failed.append(job)
    return failed


def main():
    ap = argparse.ArgumentParser(description='vibe-film Canvas 分段并行渲染')
    ap.add_argument('project')
    ap.add_argument('--workers', type=int, default=2,
                    help='并发段数（默认 2；并发 Edge 过多时受内存/软渲染限制，失败会自动降级重试）')
    ap.add_argument('--force', action='store_true', help='忽略分段指纹强制重渲')
    ap.add_argument('--skip-gates', action='store_true', help='跳过质量门禁（不推荐）')
    a = ap.parse_args()
    started = time.time()
    proj = Path(a.project).resolve()
    content = json.loads((proj / 'content.json').read_text(encoding='utf-8'))
    fps = int((content.get('contract') or {}).get('fps', 60))
    tl = json.loads((proj / 'timeline.json').read_text(encoding='utf-8'))
    end = float(tl['end'])
    render_hash = vf_state.render_inputs_hash(proj, 'canvas')

    if not a.skip_gates:
        g = vf_gates.run_gates(proj)
        if not g['ok']:
            print(vf_gates.format_report(g), flush=True)
            sys.exit('gates 未通过：先修复 content.json / 时间轴，或加 --skip-gates 强制渲染')

    total = round(end * fps)
    n = max(1, int(a.workers))
    bounds = [round(total * i / n) for i in range(n + 1)]
    jobs = []
    for i in range(n):
        lo = bounds[i] / fps
        hi = (bounds[i + 1] if i < n - 1 else total) / fps
        jobs.append((str(proj), lo, hi, f'seg{i}', a.force, render_hash, fps))
    print('segments:', [(round(j[1], 3), round(j[2], 3)) for j in jobs], flush=True)
    try:
        workers = n
        pending = jobs
        attempt = 0
        while pending:
            failed = _run_batch(pending, workers)
            if not failed:
                pending = []
                break
            if workers <= 1 or attempt >= 2:
                raise RuntimeError(f'{len(failed)} 个分段渲染失败：{[j[3] for j in failed]}')
            workers = max(1, workers // 2)
            attempt += 1
            print(f'retry {len(failed)} failed segment(s) with workers={workers}', flush=True)
            pending = failed
        lst = proj / 'renders' / 'concat.txt'
        lst.write_text(''.join(f"file 'seg{i}.mp4'\n" for i in range(n)), encoding='utf-8')
        raw = proj / 'renders' / 'raw.mp4'
        if raw.exists():
            raw.unlink()
        subprocess.run([FFMPEG, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst),
                        '-c', 'copy', '-movflags', '+faststart', str(raw)], check=True)
        (proj / 'renders' / 'raw.meta.json').write_text(json.dumps({
            'hash': render_hash, 'engine': 'canvas', 'fps': fps, 'segments': n,
            'frames': total, 'end': end, 'version': VERSION,
            'finished_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        }, ensure_ascii=False, indent=2), encoding='utf-8')
        vf_state.record_stage(proj, 'render', status='done', inputs_hash=render_hash,
                              outputs=['renders/raw.mp4'], meta={'engine': 'canvas', 'segments': n, 'fps': fps, 'frames': total},
                              started=started)
        print('raw:', raw, raw.stat().st_size, 'bytes', flush=True)
    except Exception as exc:
        vf_state.record_stage(proj, 'render', status='failed', inputs_hash=render_hash, started=started, error=str(exc))
        raise


if __name__ == '__main__':
    main()
