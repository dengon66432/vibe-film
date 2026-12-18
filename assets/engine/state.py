# -*- coding: utf-8 -*-
"""阶段状态（checkpoint）与输入指纹：支持断点续跑、可追溯、可审计。

设计借鉴 OpenMontage 的 checkpoint 思想，但保持 vibe-film 的轻量：
不引入 Python 编排器，只把每个阶段最近一次运行的输入指纹、产物与耗时
记录到 `pipeline/state.json`，事件流写到 `pipeline/events.jsonl`。
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from version import VERSION

ASSET_FILES = ('engine.js', 'shots.js', 'motion.js', 'edits.js', 'styles.js', 'utils.js', 'index.html')


def _now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def pipeline_dir(project) -> Path:
    return Path(project) / 'pipeline'


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def sha256_json(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return sha256_text(raw)


def file_sha256(path) -> str | None:
    p = Path(path)
    if not p.exists() or not p.is_file():
        return None
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def content_hash(project) -> str | None:
    p = Path(project) / 'content.json'
    return sha256_text(p.read_text(encoding='utf-8')) if p.exists() else None


def timeline_hash(project) -> str | None:
    p = Path(project) / 'timeline.json'
    return sha256_text(p.read_text(encoding='utf-8')) if p.exists() else None


def assets_hash(project) -> str:
    """引擎与注册表 JS 的整体指纹：改镜头库/动效后，旧分段与旧 QC 自动失效。"""
    h = hashlib.sha256()
    for name in ASSET_FILES:
        h.update(name.encode('utf-8'))
        h.update((file_sha256(Path(project) / name) or '-').encode('utf-8'))
    return h.hexdigest()


def audio_inputs_hash(project) -> str:
    return sha256_text(f'audio:{VERSION}:{content_hash(project)}')


def qc_inputs_hash(project) -> str:
    return sha256_text(
        f'qc:{VERSION}:{content_hash(project)}:{timeline_hash(project)}:{assets_hash(project)}'
    )


def render_inputs_hash(project, engine: str = 'canvas') -> str:
    return sha256_text(
        f'render:{engine}:{VERSION}:{content_hash(project)}:{timeline_hash(project)}:{assets_hash(project)}'
    )


def finish_inputs_hash(project) -> str:
    raw = Path(project) / 'renders' / 'raw.mp4'
    audio = Path(project) / 'audio' / 'final_mix.wav'
    if not audio.exists():
        audio = Path(project) / 'audio' / 'narration.wav'
    return sha256_text(
        f'finish:{VERSION}:{content_hash(project)}:{file_sha256(raw)}:{file_sha256(audio)}'
    )


# ---------------------------------------------------------------------------
# State persistence
# ---------------------------------------------------------------------------

def state_path(project) -> Path:
    return pipeline_dir(project) / 'state.json'


def load_state(project) -> dict:
    p = state_path(project)
    if not p.exists():
        return {'version': 1, 'framework': VERSION, 'stages': {}}
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError('state is not an object')
        if not isinstance(data.get('stages'), dict):
            data['stages'] = {}
        return data
    except Exception:
        # 损坏的状态文件不应阻塞生产，退化为空状态重新记录。
        return {'version': 1, 'framework': VERSION, 'stages': {}}


def save_state(project, state: dict) -> None:
    p = state_path(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    state['updated_at'] = _now()
    state['framework'] = VERSION
    tmp = p.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(p)


def log_event(project, type_: str, **fields) -> None:
    p = pipeline_dir(project) / 'events.jsonl'
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {'ts': _now(), 'type': type_}
    rec.update(fields)
    with p.open('a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')


def read_events(project, limit: int = 50) -> list[dict]:
    p = pipeline_dir(project) / 'events.jsonl'
    if not p.exists():
        return []
    out: list[dict] = []
    for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out[-limit:] if limit else out


def record_stage(project, stage: str, status: str = 'done', inputs_hash: str | None = None,
                 outputs=None, meta=None, started: float | None = None, error: str | None = None) -> dict:
    """记录一个阶段的运行结果，并追加事件。status: done / failed / skipped。"""
    state = load_state(project)
    started = time.time() if started is None else started
    entry = {
        'status': status,
        'finished_at': _now(),
        'duration_s': round(max(0.0, time.time() - started), 2),
        'inputs_hash': inputs_hash,
        'outputs': [str(x) for x in (outputs or [])],
        'meta': dict(meta or {}),
    }
    if error:
        entry['error'] = str(error)
    state.setdefault('stages', {})[stage] = entry
    save_state(project, state)
    extra = {'error': str(error)} if error else {}
    log_event(project, f'stage_{status}', stage=stage, inputs_hash=inputs_hash,
              duration_s=entry['duration_s'], **extra)
    return entry


def get_stage(project, stage: str) -> dict | None:
    return load_state(project).get('stages', {}).get(stage)


def stage_is_fresh(project, stage: str, inputs_hash: str, outputs=()) -> bool:
    """阶段最近一次成功运行且输入指纹一致、产物仍存在 → 可跳过。"""
    st = get_stage(project, stage)
    if not st or st.get('status') != 'done':
        return False
    if st.get('inputs_hash') != inputs_hash:
        return False
    for rel in outputs:
        if not (Path(project) / rel).exists():
            return False
    return True
