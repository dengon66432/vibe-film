# -*- coding: utf-8 -*-
"""注册表探测：从 JS 源文件读取镜头 / 动效 / 剪辑 / 风格的 key。

Python 侧不维护第二份名单——JS 注册表是唯一事实来源，避免校验器和引擎漂移。
"""

from __future__ import annotations

import re
from pathlib import Path

_PATTERNS = {
    'shots': ('shots.js', r'^\s*S\.([A-Za-z_]\w*)\s*=\s*function\b'),
    'motions': ('motion.js', r'^\s*M\.([A-Za-z_]\w*)\s*=\s*\{'),
    'edits': ('edits.js', r'^\s*E\.([A-Za-z_]\w*)\s*=\s*\{'),
    'styles': ('styles.js', r'^\s*S\.([A-Za-z_]\w*)\s*=\s*\{'),
}


def _extract(path: Path, pattern: str) -> list[str]:
    if not path.exists():
        return []
    text = path.read_text(encoding='utf-8', errors='replace')
    return re.findall(pattern, text, flags=re.M)


def read_registries(root) -> dict[str, list[str]]:
    """读取 root 下的 JS 注册表，返回 {shots, motions, edits, styles} key 列表。"""
    root = Path(root)
    out: dict[str, list[str]] = {}
    for name, (fname, pat) in _PATTERNS.items():
        out[name] = _extract(root / fname, pat)
    return out
