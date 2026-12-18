# -*- coding: utf-8 -*-
"""结构化自检协议：把「看抽帧图 → 打分 → 列问题 → 修复 → 复审」落成可审计的记录。

借鉴 OpenMontage reviewer 的严重度分级、CHAI 原则（准确 / 完整 / 可执行）
与「最多两轮修订」思路，适配 vibe-film 的 7 项 rubric：

  qc/review.json  结构化记录（轮次、分数、findings、结论）
  qc/review_log.md  人类可读记录（自动追加，与 review.json 同步）

规则：
- pass / pass_with_warnings：7 项全部 >= 8 分，且本轮没有 critical 问题；
- revise：允许任意分数，但必须列出待修问题；
- 每个 critical 问题必须给出修复建议（proposed fix）。

用法：
  python engine/review.py PROJECT --show
  python engine/review.py PROJECT \\
      --scores "开场=8,手机可读=8,动作=8,变化=8,构图=8,贴合 brief=8,声画同步=8" \\
      --decision pass --summary "第二轮：文字叠加已修复"
  python engine/review.py PROJECT --scores "开场=6,手机可读=8,动作=7,变化=8,构图=8,贴合 brief=8,声画同步=8" \\
      --decision revise --issue "critical|03:12 新旧文字叠加|转场时上一句未退场|给上一句加 0.25s 提前退场|12.3"
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))
import state as vf_state

RUBRIC = ['开场', '手机可读', '动作', '变化', '构图', '贴合 brief', '声画同步']
DECISIONS = ('pass', 'pass_with_warnings', 'revise')
SEVERITIES = ('critical', 'suggestion', 'nitpick', 'investigation')
PASS_SCORE = 8.0


def _norm_key(k: str) -> str:
    return ''.join(str(k).split()).replace('（', '(').replace('）', ')')


_RUBRIC_MAP = {_norm_key(k): k for k in RUBRIC}


def parse_scores(text: str) -> dict:
    """解析 "开场=8,手机可读=8,..." 为 {rubric_key: float}。"""
    scores: dict[str, float] = {}
    for part in str(text or '').replace('，', ',').replace('；', ';').replace(';', ',').split(','):
        part = part.strip()
        if not part:
            continue
        sep = '=' if '=' in part else ('：' if '：' in part else (':' if ':' in part else None))
        if not sep:
            raise ValueError(f'无法解析评分项 {part!r}，格式应为 项=分')
        k, v = part.split(sep, 1)
        key = _RUBRIC_MAP.get(_norm_key(k))
        if not key:
            raise ValueError(f'未知评分项 {k.strip()!r}，可用：{", ".join(RUBRIC)}')
        try:
            scores[key] = float(v.strip())
        except ValueError:
            raise ValueError(f'评分项 {k.strip()!r} 的分数不是数字：{v!r}')
    return scores


def parse_issue(text: str) -> dict:
    """解析 "severity|标题|详情|修复建议|时间点" 为 finding。"""
    parts = [p.strip() for p in str(text or '').split('|')]
    if len(parts) < 2:
        raise ValueError(f'无法解析问题 {text!r}，格式应为 严重度|标题|详情|修复|时间点')
    sev = parts[0].lower()
    if sev not in SEVERITIES:
        raise ValueError(f'未知严重度 {parts[0]!r}，可用：{", ".join(SEVERITIES)}')
    return {
        'severity': sev,
        'title': parts[1],
        'detail': parts[2] if len(parts) > 2 else '',
        'fix': parts[3] if len(parts) > 3 else '',
        'at': parts[4] if len(parts) > 4 else '',
    }


def normalize_finding(f: dict) -> dict:
    sev = str(f.get('severity', 'suggestion')).lower()
    if sev not in SEVERITIES:
        raise ValueError(f'未知严重度 {sev!r}')
    return {
        'severity': sev,
        'title': str(f.get('title', '')).strip(),
        'detail': str(f.get('detail', '')).strip(),
        'fix': str(f.get('fix', '')).strip(),
        'at': str(f.get('at', '')).strip(),
    }


def review_path(project) -> Path:
    return Path(project) / 'qc' / 'review.json'


def load_review(project) -> dict:
    p = review_path(project)
    if not p.exists():
        return {'rubric': list(RUBRIC), 'rounds': []}
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or not isinstance(data.get('rounds'), list):
            raise ValueError
        data.setdefault('rubric', list(RUBRIC))
        return data
    except Exception:
        return {'rubric': list(RUBRIC), 'rounds': []}


def _round_passed(scores: dict, decision: str, findings: list[dict]) -> bool:
    if decision not in ('pass', 'pass_with_warnings'):
        return False
    if any(float(scores.get(k, 0)) < PASS_SCORE for k in RUBRIC):
        return False
    return not any(f.get('severity') == 'critical' for f in findings)


def _md_cell(s: str) -> str:
    return str(s or '').replace('|', '｜').replace('\n', ' ').strip()


def append_markdown(project, rec: dict) -> Path:
    p = Path(project) / 'qc' / 'review_log.md'
    p.parent.mkdir(exist_ok=True)
    if not p.exists():
        p.write_text('# 自检记录\n', encoding='utf-8')
    scores = rec['scores']
    findings = rec.get('findings') or []
    lines = [f"", f"## 第 {rec['round']} 轮", '',
             '| 项 | 分(1-10) | 问题与时间点到 |', '| --- | --- | --- |']
    for k in RUBRIC:
        hits = [f for f in findings if f.get('title') and _md_cell(f.get('title')) in k]
        lines.append(f"| {k} | {scores.get(k, ''):g} | {'; '.join(_md_cell(h.get('title')) for h in hits)} |")
    lines.append('')
    if findings:
        lines.append('最严重问题：')
        for i, f in enumerate(findings, 1):
            at = f"（at {f['at']}）" if f.get('at') else ''
            fix = f" → 修复：{f['fix']}" if f.get('fix') else ''
            lines.append(f"{i}. [{f['severity']}] {f['title']}{at} — {f['detail']}{fix}")
    else:
        lines.append('问题：无')
    lines.append('')
    decision = rec['decision'].upper()
    summary = f"（{rec['summary']}）" if rec.get('summary') else ''
    lines.append(f'结论：{decision}{summary}')
    lines.append('')
    with p.open('a', encoding='utf-8') as fh:
        fh.write('\n'.join(lines))
    return p


def record_round(project, scores: dict, decision: str, findings=None, summary: str = '',
                 ts: str | None = None) -> dict:
    """追加一轮自检记录。返回记录；不满足结论约束时抛出 ValueError。"""
    if decision not in DECISIONS:
        raise ValueError(f'未知结论 {decision!r}，可用：{", ".join(DECISIONS)}')
    missing = [k for k in RUBRIC if k not in scores]
    if missing:
        raise ValueError('缺少评分项：' + ', '.join(missing))
    clean_scores = {}
    for k in RUBRIC:
        v = float(scores[k])
        if not (0 <= v <= 10):
            raise ValueError(f'{k} 的分数必须在 0..10 之间')
        clean_scores[k] = v
    clean_findings = [normalize_finding(f) for f in (findings or [])]
    for f in clean_findings:
        if not f['title']:
            raise ValueError('finding 缺少标题')
        if f['severity'] == 'critical' and not f['fix']:
            raise ValueError(f'critical 问题必须给出修复建议（proposed fix）：{f["title"]}')
    low = [k for k in RUBRIC if clean_scores[k] < PASS_SCORE]
    crit = [f for f in clean_findings if f['severity'] == 'critical']
    if decision in ('pass', 'pass_with_warnings'):
        if low:
            raise ValueError(f'不能给出 {decision}：以下项低于 {PASS_SCORE:g} 分：{", ".join(low)}')
        if crit:
            raise ValueError(f'不能给出 {decision}：仍有 {len(crit)} 个 critical 问题未解决')

    review = load_review(project)
    rounds = review.get('rounds', [])
    rec = {
        'round': len(rounds) + 1,
        'ts': ts or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'scores': clean_scores,
        'findings': clean_findings,
        'decision': decision,
        'summary': str(summary or '').strip(),
    }
    rec['passed'] = _round_passed(clean_scores, decision, clean_findings)
    rounds.append(rec)
    review['rounds'] = rounds
    review['rubric'] = list(RUBRIC)
    p = review_path(project)
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding='utf-8')
    append_markdown(project, rec)
    vf_state.log_event(project, 'review_round', round=rec['round'], decision=decision,
                       passed=rec['passed'], min_score=min(clean_scores.values()))
    vf_state.record_stage(
        project, 'review', status='done' if rec['passed'] else 'failed',
        inputs_hash=vf_state.content_hash(project),
        outputs=['qc/review.json', 'qc/review_log.md'],
        meta={'round': rec['round'], 'decision': decision, 'passed': rec['passed'],
              'min_score': min(clean_scores.values())},
        error=None if rec['passed'] else f'round {rec["round"]} decision={decision}',
    )
    if rec['round'] >= 3 and decision == 'revise':
        print('提示：已超过两轮仍为 revise——先收敛最严重的问题，或在说明后记录 pass_with_warnings。')
    return rec


def review_status(project) -> dict:
    review = load_review(project)
    rounds = review.get('rounds') or []
    if not rounds:
        return {'exists': False, 'passed': False, 'rounds': 0, 'latest_decision': None,
                'min_score': None, 'critical_findings': 0, 'latest': None}
    latest = rounds[-1]
    scores = latest.get('scores') or {}
    crit = [f for f in latest.get('findings') or [] if f.get('severity') == 'critical']
    passed = _round_passed(scores, latest.get('decision', 'revise'), latest.get('findings') or [])
    return {
        'exists': True,
        'passed': passed,
        'rounds': len(rounds),
        'latest_decision': latest.get('decision'),
        'min_score': min([float(scores.get(k, 0)) for k in RUBRIC]) if scores else None,
        'critical_findings': len(crit),
        'latest': latest,
    }


def main():
    ap = argparse.ArgumentParser(description='vibe-film 结构化自检记录')
    ap.add_argument('project')
    ap.add_argument('--show', action='store_true', help='查看当前自检状态')
    ap.add_argument('--json', action='store_true', help='以 JSON 输出（配合 --show）')
    ap.add_argument('--scores', help='7 项评分：开场=8,手机可读=8,...')
    ap.add_argument('--decision', choices=DECISIONS)
    ap.add_argument('--issue', action='append', default=[], metavar='SEV|标题|详情|修复|时间点')
    ap.add_argument('--summary', default='')
    ap.add_argument('--from-json', metavar='FILE', help='从 JSON 文件读取一轮记录')
    a = ap.parse_args()
    project = Path(a.project).resolve()

    if a.from_json:
        data = json.loads(Path(a.from_json).read_text(encoding='utf-8'))
        try:
            rec = record_round(project, data.get('scores') or {}, data.get('decision', 'revise'),
                               data.get('findings') or [], data.get('summary', ''))
        except ValueError as exc:
            sys.exit(f'review: {exc}')
        print(f"review round {rec['round']} recorded: {rec['decision']} passed={rec['passed']}")
        return

    if a.show or not (a.scores and a.decision):
        st = review_status(project)
        if a.json:
            print(json.dumps(st, ensure_ascii=False, indent=2))
        elif not st['exists']:
            print('(还没有自检记录；用 --scores 与 --decision 记录第 1 轮)')
        else:
            print(f"rounds={st['rounds']} latest={st['latest_decision']} passed={st['passed']} "
                  f"min_score={st['min_score']} critical={st['critical_findings']}")
        return

    try:
        scores = parse_scores(a.scores)
        findings = [parse_issue(x) for x in a.issue]
        rec = record_round(project, scores, a.decision, findings, a.summary)
    except ValueError as exc:
        sys.exit(f'review: {exc}')
    print(f"review round {rec['round']} recorded: {rec['decision']} passed={rec['passed']} "
          f"min_score={min(rec['scores'].values()):g}")


if __name__ == '__main__':
    main()
