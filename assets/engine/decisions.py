# -*- coding: utf-8 -*-
"""决策日志（append-only）：记录每个关键制作选择，供审核与复盘。

借鉴 OpenMontage 的 decision_log 设计：
- 追加写入 pipeline/decisions.jsonl，不覆盖历史；
- 决策身份是 (category, subject) 对，同一对再次记录视为修订（revised）；
- 每条记录包含 options_considered / reason / confidence，便于审计。

用法：
  python engine/decisions.py PROJECT --list [--json]
  python engine/decisions.py PROJECT --category style_selection --subject "视觉风格" \\
      --selected ink --option "vibe|默认深蓝，连续使用易同质化" --option "ink|选中：东方书卷气质" \\
      --reason "题材是历史人文，ink 更贴合且与上支片区分" --confidence 0.8 --stage proposal
  python engine/decisions.py PROJECT --json entry.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))
import state as vf_state

BOILERPLATE_REASONS = {
    '', 'best', 'best option', 'best choice', 'ok', 'default', 'good', 'nice',
    '最佳', '最好', '最佳选项', '默认', '好', '因为好', '效果好', '比较合适',
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def log_path(project) -> Path:
    return Path(project) / 'pipeline' / 'decisions.jsonl'


def normalize_options(options) -> list[dict]:
    out = []
    for o in options or []:
        if isinstance(o, str):
            out.append({'option': str(o), 'rejected_because': ''})
        elif isinstance(o, dict):
            name = o.get('option', o.get('name', ''))
            out.append({'option': str(name), 'rejected_because': str(o.get('rejected_because', o.get('why_not', '')))})
    return [o for o in out if o['option']]


def append_decision(project, category: str, subject: str, selected: str, options=None,
                    reason: str = '', confidence=None, stage: str = '', user_visible: bool = True,
                    ts: str | None = None) -> dict:
    """追加一条决策记录。同一 (category, subject) 再次追加即为修订。"""
    category = str(category or '').strip()
    subject = str(subject or '').strip()
    selected = str(selected or '').strip()
    if not category or not subject or not selected:
        raise ValueError('category / subject / selected 均不能为空')
    opts = normalize_options(options)
    if not opts:
        opts = [{'option': selected, 'rejected_because': ''}]
    elif selected not in [o['option'] for o in opts]:
        opts.append({'option': selected, 'rejected_because': ''})
    if confidence is not None:
        confidence = float(confidence)
        if not (0.0 <= confidence <= 1.0):
            raise ValueError('confidence 必须在 0..1 之间')
    ts = ts or _now()
    entry = {
        'id': hashlib.sha1(f'{ts}|{category}|{subject}|{selected}'.encode('utf-8')).hexdigest()[:12],
        'ts': ts,
        'category': category,
        'subject': subject,
        'selected': selected,
        'options_considered': opts,
        'reason': str(reason or '').strip(),
        'confidence': confidence,
        'stage': str(stage or '').strip(),
        'user_visible': bool(user_visible),
    }
    p = log_path(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('a', encoding='utf-8') as f:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    vf_state.log_event(project, 'decision', category=category, subject=subject, selected=selected)
    return entry


def load_decisions(project) -> list[dict]:
    p = log_path(project)
    if not p.exists():
        return []
    out = []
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
    return out


def current_decisions(project) -> list[dict]:
    """按 (category, subject) 取最新一条，并标记是否经过修订。"""
    entries = load_decisions(project)
    latest: dict[tuple, dict] = {}
    counts: dict[tuple, int] = {}
    for e in entries:
        key = (e.get('category', ''), e.get('subject', ''))
        latest[key] = e
        counts[key] = counts.get(key, 0) + 1
    out = []
    for key, e in latest.items():
        item = dict(e)
        item['revisions'] = counts[key]
        item['revised'] = counts[key] > 1
        out.append(item)
    return out


def audit_decisions(entries: list[dict]) -> list[str]:
    """审核决策质量，返回问题提示列表（借鉴 OpenMontage reviewer 的决策日志检查）。"""
    warnings: list[str] = []
    confidences = []
    for e in entries:
        label = f"{e.get('category', '?')} / {e.get('subject', '?')}"
        opts = e.get('options_considered') or []
        if len(opts) < 2:
            warnings.append(f'{label}：只记录了 1 个选项，未体现备选方案')
        reason = str(e.get('reason', '')).strip()
        if reason.lower() in BOILERPLATE_REASONS or len(reason) < 4:
            warnings.append(f'{label}：选择理由过于空泛（“{reason or "空"}”）')
        if isinstance(e.get('confidence'), (int, float)):
            confidences.append(e['confidence'])
    if confidences and all(c >= 0.999 for c in confidences):
        warnings.append('所有决策的 confidence 都是 1.0，不真实——至少风格/方案选择存在权衡')
    return warnings


def main():
    ap = argparse.ArgumentParser(description='vibe-film 决策日志')
    ap.add_argument('project')
    ap.add_argument('--list', action='store_true', help='列出当前决策（按 category/subject 取最新）')
    ap.add_argument('--json', action='store_true', help='以 JSON 输出（配合 --list）')
    ap.add_argument('--from-json', metavar='FILE', help='从 JSON 文件追加一条决策')
    ap.add_argument('--category')
    ap.add_argument('--subject')
    ap.add_argument('--selected')
    ap.add_argument('--option', action='append', default=[], metavar='OPT|WHY', help='备选项，可多次；格式 "选项|未选原因"')
    ap.add_argument('--reason', default='')
    ap.add_argument('--confidence', type=float)
    ap.add_argument('--stage', default='')
    ap.add_argument('--internal', action='store_true', help='内部决策（user_visible=false）')
    a = ap.parse_args()
    project = Path(a.project).resolve()

    if a.from_json:
        data = json.loads(Path(a.from_json).read_text(encoding='utf-8'))
        entry = append_decision(project, data.get('category'), data.get('subject'), data.get('selected'),
                                options=data.get('options_considered') or data.get('options'),
                                reason=data.get('reason', ''), confidence=data.get('confidence'),
                                stage=data.get('stage', ''), user_visible=data.get('user_visible', True))
        print('decision logged:', entry['id'], entry['category'], '/', entry['subject'], '->', entry['selected'])
        return

    if a.list or not (a.category and a.subject and a.selected):
        entries = current_decisions(project)
        if a.json:
            print(json.dumps({'decisions': entries, 'audit': audit_decisions(entries)}, ensure_ascii=False, indent=2))
        else:
            if not entries:
                print('(还没有决策记录)')
            for e in entries:
                flag = ' [revised]' if e.get('revised') else ''
                print(f"- {e.get('category')} / {e.get('subject')}: {e.get('selected')}{flag}  ({e.get('reason', '')})")
            for w in audit_decisions(entries):
                print('  WARN', w)
        return

    opts = []
    for raw in a.option:
        if '|' in raw:
            opt, why = raw.split('|', 1)
        else:
            opt, why = raw, ''
        opts.append({'option': opt.strip(), 'rejected_because': why.strip()})
    entry = append_decision(project, a.category, a.subject, a.selected, options=opts,
                            reason=a.reason, confidence=a.confidence, stage=a.stage,
                            user_visible=not a.internal)
    print('decision logged:', entry['id'], entry['category'], '/', entry['subject'], '->', entry['selected'])


if __name__ == '__main__':
    main()
