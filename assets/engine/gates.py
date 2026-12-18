# -*- coding: utf-8 -*-
"""质量门禁：反同质化评分 + 时间轴一致性 + 节奏 / 文本负载校验。

借鉴 OpenMontage 的 slideshow_risk / variation_checker / delivery_promise /
verify_scene_pacing 思路，按 vibe-film 的 content.json 结构重写为 5 个维度
（0–5 分，越低越好）：

  shot_variety      镜头类型是否单一、是否连续同镜头
  motion_vitality   画面是否有意运动（推拉 / 跟随 / 漂移 / 动效），是否连续静止
  text_load         单句语速（字/秒）、句长、每幕句数（需要时间轴）
  scene_rhythm      幕时长是否过短 / 过长、目标时长是否达成（需要时间轴）
  specificity       params 是否为空、画面信息是否空洞

判定：<2.0 strong / <3.0 acceptable / <4.0 revise / >=4.0 fail
硬违规（时间轴与 content 不一致、时长偏离 targetSeconds）直接 ok=False。

用法：
  python engine/gates.py PROJECT [--strict] [--json] [--no-write]
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

import state as vf_state
from validate import validate_content
from version import VERSION

DEFAULTS = {
    'maxCps': 6.5,              # 单句语速上限（字/秒）
    'minSceneSeconds': 3.5,     # 单幕最短时长
    'maxSceneSeconds': 28.0,    # 单幕最长时长
    'maxStaticRatio': 0.6,      # 静止幕占比上限
    'maxSameShotRatio': 0.6,    # 单一镜头占比上限
    'minScore': 4.0,            # 综合分达到该值判定 fail（阻断）
    'strict': False,            # strict 模式下 revise 也阻断
    'allowStatic': False,       # 是否允许全片无运镜 / 动效（默认不允许）
}

# 视觉维度权重更高：反同质化首先是画面问题，其次才是文本与节奏。
WEIGHTS = {
    'shot_variety': 0.25,
    'motion_vitality': 0.25,
    'text_load': 0.15,
    'scene_rhythm': 0.15,
    'specificity': 0.20,
}

_WS_RE = re.compile(r'\s+')


def resolve_config(content: dict) -> dict:
    cfg = dict(DEFAULTS)
    user = (content.get('contract') or {}).get('gates')
    if isinstance(user, dict):
        for k in DEFAULTS:
            if k in user:
                cfg[k] = user[k]
    return cfg


def _num(v, default=0.0) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def _char_count(text: str) -> int:
    return len(_WS_RE.sub('', text or ''))


def scene_motion(scene: dict) -> dict:
    """判断一幕是否有意运动，返回 {moving, reasons}。"""
    reasons = []
    cam = scene.get('camera') or {}
    if isinstance(cam, dict):
        f0 = _num(cam.get('fromScale'), 1.0)
        f1 = _num(cam.get('toScale'), 1.0)
        if abs(f1 - f0) >= 0.01:
            reasons.append('camera_scale')
        if abs(_num(cam.get('follow'), 0.0)) >= 0.5:
            reasons.append('camera_follow')
        drift = cam.get('drift') or [0, 0]
        if isinstance(drift, list) and len(drift) == 2 and (abs(_num(drift[0])) >= 1 or abs(_num(drift[1])) >= 1):
            reasons.append('camera_drift')
    motion = scene.get('motion')
    if isinstance(motion, list) and motion:
        reasons.append('motion_presets')
    return {'moving': bool(reasons), 'reasons': reasons}


# ---------------------------------------------------------------------------
# 5 个维度
# ---------------------------------------------------------------------------

def _score_shot_variety(scenes: list[dict], cfg: dict) -> dict:
    if len(scenes) < 3:
        return {'score': 0.0, 'reason': '幕数少于 3，暂不评估镜头多样性'}
    shots = [s.get('shot', '?') for s in scenes]
    counts = Counter(shots)
    top_shot, top_n = counts.most_common(1)[0]
    ratio = top_n / len(scenes)

    longest = 1
    run = 1
    for i in range(1, len(shots)):
        if shots[i] == shots[i - 1]:
            run += 1
            longest = max(longest, run)
        else:
            run = 1

    score = 0.0
    reasons = []
    if ratio > cfg['maxSameShotRatio']:
        score += 2.0
        reasons.append(f"镜头 '{top_shot}' 占 {ratio:.0%}（上限 {cfg['maxSameShotRatio']:.0%}）")
    if longest >= 3:
        score += 1.5
        reasons.append(f'连续 {longest} 幕使用同一镜头')
    if len(counts) <= 2 and len(scenes) >= 4:
        score += 1.0
        reasons.append(f'{len(scenes)} 幕只用了 {len(counts)} 种镜头')
    return {'score': round(min(5.0, score), 2), 'reason': '; '.join(reasons) or f'{len(counts)} 种镜头，分布均衡'}


def _score_motion(scenes: list[dict], cfg: dict) -> dict:
    if not scenes:
        return {'score': 5.0, 'reason': '没有幕'}
    flags = [scene_motion(s)['moving'] for s in scenes]
    static_n = sum(1 for f in flags if not f)
    static_ratio = static_n / len(scenes)

    longest = 1
    run = 1
    for i in range(1, len(flags)):
        if not flags[i] and not flags[i - 1]:
            run += 1
            longest = max(longest, run)
        else:
            run = 1

    score = 0.0
    reasons = []
    if static_n == len(scenes):
        score = 5.0
        reasons.append('所有幕都没有运镜或动效（固定机位空镜）')
    elif static_ratio > 0.75:
        score += 4.0
        reasons.append(f'{static_n}/{len(scenes)} 幕静止（{static_ratio:.0%}）')
    elif static_ratio > cfg['maxStaticRatio']:
        score += 2.5
        reasons.append(f'{static_n}/{len(scenes)} 幕静止（上限 {cfg["maxStaticRatio"]:.0%}）')
    if longest >= 3 and static_n != len(scenes):
        score += 1.5
        reasons.append(f'连续 {longest} 幕静止')
    return {'score': round(min(5.0, score), 2), 'reason': '; '.join(reasons) or '运镜与动效覆盖良好'}


def _score_text_load(scenes: list[dict], timeline: dict | None, cfg: dict) -> dict:
    if not timeline:
        return {'score': 0.0, 'reason': '未生成时间轴，语速检查跳过（先跑 audio / asr）'}
    tscenes = timeline.get('scenes') or []
    cps_list = []
    long_lines = 0
    total_lines = 0
    for ts in tscenes:
        for ln in ts.get('lines') or []:
            total_lines += 1
            text = ln.get('text', '')
            dur = _num(ln.get('dur'), 0.0)
            if dur > 0.05:
                cps_list.append(_char_count(text) / dur)
            if _char_count(text) > 40:
                long_lines += 1

    if not cps_list:
        return {'score': 0.0, 'reason': '时间轴没有可用的句子时长，语速检查跳过'}

    over = [c for c in cps_list if c > cfg['maxCps']]
    ratio = len(over) / len(cps_list)
    score = 0.0
    reasons = []
    if ratio > 0.5:
        score += 4.0
    elif ratio > 0.25:
        score += 2.5
    elif over:
        score += 1.0
    if over:
        reasons.append(f'{len(over)}/{len(cps_list)} 句超过 {cfg["maxCps"]} 字/秒（最高 {max(over):.1f}）')
    if total_lines and long_lines / total_lines > 0.2:
        score += 1.5
        reasons.append(f'{long_lines}/{total_lines} 句超过 40 字')
    crowded = [i for i, s in enumerate(scenes) if len(s.get('lines') or []) > 5]
    if crowded:
        score += 1.0
        reasons.append(f'{len(crowded)} 幕超过 5 句旁白（幕内句数过多）')
    return {'score': round(min(5.0, score), 2),
            'reason': '; '.join(reasons) or f'语速正常（最高 {max(cps_list):.1f} 字/秒）'}


def _score_rhythm(scenes: list[dict], timeline: dict | None, cfg: dict, content: dict) -> dict:
    if not timeline:
        return {'score': 0.0, 'reason': '未生成时间轴，节奏检查跳过（先跑 audio / asr）'}
    tscenes = timeline.get('scenes') or []
    if not tscenes:
        return {'score': 5.0, 'reason': '时间轴没有幕信息'}
    durs = [max(0.0, _num(s.get('sceneEnd')) - _num(s.get('sceneStart'))) for s in tscenes]
    short = [d for d in durs if d < cfg['minSceneSeconds']]
    long_ = [d for d in durs if d > cfg['maxSceneSeconds']]

    score = 0.0
    reasons = []
    if durs and len(short) / len(durs) > 0.3:
        score += 3.0
        reasons.append(f'{len(short)}/{len(durs)} 幕短于 {cfg["minSceneSeconds"]}s（最短 {min(durs):.1f}s）')
    elif short:
        score += 1.5
        reasons.append(f'{len(short)}/{len(durs)} 幕短于 {cfg["minSceneSeconds"]}s')
    if long_:
        score += 1.5
        reasons.append(f'{len(long_)}/{len(durs)} 幕超过 {cfg["maxSceneSeconds"]}s（最长 {max(durs):.1f}s）')

    target = (content.get('contract') or {}).get('targetSeconds')
    end = _num(timeline.get('end'), 0.0)
    if isinstance(target, (int, float)) and not isinstance(target, bool) and target > 0:
        dev = abs(end - target) / target
        if dev > 0.15:
            score += 2.0
            reasons.append(f'总时长 {end:.1f}s 偏离目标 {target:.1f}s（{dev:.0%}）')
    return {'score': round(min(5.0, score), 2),
            'reason': '; '.join(reasons) or f'节奏正常（{len(durs)} 幕，{min(durs):.1f}–{max(durs):.1f}s）'}


def _score_specificity(scenes: list[dict]) -> dict:
    if not scenes:
        return {'score': 5.0, 'reason': '没有幕'}
    empty = [i for i, s in enumerate(scenes) if not isinstance(s.get('params'), dict) or not s.get('params')]
    ratio = len(empty) / len(scenes)
    score = 0.0
    if ratio > 0.5:
        score = 4.0
    elif ratio > 0.25:
        score = 2.5
    elif empty:
        score = 1.0
    reason = (f'{len(empty)}/{len(scenes)} 幕 params 为空，画面缺少具体内容' if empty
              else '每幕都有具体 params')
    return {'score': round(score, 2), 'reason': reason}


# ---------------------------------------------------------------------------
# 时间轴一致性（相当于 OpenMontage 的 pacing / 交付承诺核对）
# ---------------------------------------------------------------------------

def check_timeline(content: dict, timeline: dict) -> dict:
    violations: list[str] = []
    if not isinstance(timeline, dict) or not isinstance(timeline.get('scenes'), list):
        return {'checked': True, 'ok': False, 'violations': ['timeline.json 结构无效']}
    tscenes = timeline['scenes']
    cscenes = content.get('scenes') or []
    if len(tscenes) != len(cscenes):
        violations.append(f'时间轴有 {len(tscenes)} 幕，content.json 有 {len(cscenes)} 幕：请重跑 audio / asr')

    prev_end = None
    for i in range(min(len(tscenes), len(cscenes))):
        ts, cs = tscenes[i], cscenes[i]
        tag = f'第 {i + 1} 幕'
        if ts.get('name') != cs.get('name'):
            violations.append(f'{tag}幕名不一致（timeline={ts.get("name")!r}，content={cs.get("name")!r}）')
        start, end = _num(ts.get('sceneStart')), _num(ts.get('sceneEnd'))
        if not (end > start):
            violations.append(f'{tag} sceneEnd({end}) 必须大于 sceneStart({start})')
        if prev_end is not None and abs(start - prev_end) > 0.02:
            kind = '重叠' if start < prev_end else '空隙'
            violations.append(f'{tag}与上一幕之间有{kind}（{start - prev_end:+.2f}s）')
        prev_end = end

        clines = cs.get('lines') or []
        tlines = ts.get('lines') or []
        if len(tlines) != len(clines):
            violations.append(f'{tag}句子数不一致（timeline={len(tlines)}，content={len(clines)}）：请重跑 audio / asr')
        last_at = -1.0
        for j in range(min(len(tlines), len(clines))):
            tl, cl = tlines[j], clines[j]
            if str(tl.get('text', '')).strip() != str(cl.get('text', '')).strip():
                violations.append(f'{tag}第 {j + 1} 句文本与 content.json 不一致：时间轴已过期，请重跑 audio / asr')
            at, dur = _num(tl.get('at')), _num(tl.get('dur'))
            if at < start - 0.01 or at > end + 0.01:
                violations.append(f'{tag}第 {j + 1} 句开始时间 {at:.2f}s 超出幕范围 [{start:.2f}, {end:.2f}]')
            if dur <= 0.05:
                violations.append(f'{tag}第 {j + 1} 句时长 {dur:.2f}s 无效')
            if at + dur > end + 0.05:
                violations.append(f'{tag}第 {j + 1} 句结束 {at + dur:.2f}s 超出幕结束 {end:.2f}s')
            if at < last_at - 0.001:
                violations.append(f'{tag}第 {j + 1} 句开始时间早于上一句')
            last_at = at

    end = timeline.get('end')
    if not isinstance(end, (int, float)) or isinstance(end, bool):
        violations.append('timeline.json 缺少 end')
    elif prev_end is not None and end < prev_end - 0.02:
        violations.append(f'timeline.end({end}) 小于最后一幕结束({prev_end:.2f})')
    return {'checked': True, 'ok': len(violations) == 0, 'violations': violations}


# ---------------------------------------------------------------------------
# 汇总
# ---------------------------------------------------------------------------

def evaluate_gates(content: dict, timeline: dict | None = None, cfg: dict | None = None,
                   validation: dict | None = None, root=None) -> dict:
    cfg = dict(resolve_config(content) if cfg is None else cfg)
    validation = validation if validation is not None else validate_content(content, root=root)

    violations: list[str] = []
    warnings: list[str] = []

    timeline_checks = {'checked': False, 'ok': True, 'violations': []}
    if timeline is not None:
        timeline_checks = check_timeline(content, timeline)
        violations.extend(timeline_checks['violations'])

    scenes = content.get('scenes') if isinstance(content.get('scenes'), list) else []
    scenes = [s for s in scenes if isinstance(s, dict)]

    dims = {
        'shot_variety': _score_shot_variety(scenes, cfg),
        'motion_vitality': _score_motion(scenes, cfg),
        'text_load': _score_text_load(scenes, timeline, cfg),
        'scene_rhythm': _score_rhythm(scenes, timeline, cfg, content),
        'specificity': _score_specificity(scenes),
    }
    avg = round(sum(dims[k]['score'] * WEIGHTS[k] for k in dims), 2) if dims else 5.0

    fail_at = float(cfg['minScore'])
    if avg < 2.0:
        verdict = 'strong'
    elif avg < 3.0:
        verdict = 'acceptable'
    elif avg < fail_at:
        verdict = 'revise'
    else:
        verdict = 'fail'

    # 全片静止：违反「镜头要动」的硬约束（除非显式允许）
    moving_n = sum(1 for s in scenes if scene_motion(s)['moving'])
    if scenes and moving_n == 0 and not cfg.get('allowStatic'):
        violations.append('所有幕都没有运镜或动效（固定机位空镜）：至少给关键幕加 camera 推拉/跟随或 motion 预设，'
                          '或在 contract.gates.allowStatic 显式允许')

    # 目标时长硬约束
    target = (content.get('contract') or {}).get('targetSeconds')
    if timeline and isinstance(target, (int, float)) and not isinstance(target, bool) and target > 0:
        end = _num(timeline.get('end'), 0.0)
        dev = abs(end - target) / target
        if dev > 0.15:
            violations.append(f'总时长 {end:.1f}s 偏离 targetSeconds={target:.1f}s 超过 15%（{dev:.0%}）')
        elif dev > 0.08:
            warnings.append(f'总时长 {end:.1f}s 与 targetSeconds={target:.1f}s 相差 {dev:.0%}')

    if verdict == 'revise':
        warnings.append('质量评分处于 revise 区间：建议调整镜头/运镜/文本后再进入渲染')
    if verdict == 'fail':
        violations.append(f'反同质化评分 {avg} 达到 fail 阈值 {fail_at}：画面存在明显的幻灯片 / 空镜风险')

    strict = bool(cfg.get('strict'))
    ok = bool(validation.get('ok')) and timeline_checks.get('ok', True) and not violations
    if ok and strict and verdict == 'revise':
        ok = False
        violations.append('strict 模式下 revise 判定视为不通过')

    return {
        'ok': ok,
        'verdict': verdict,
        'score': avg,
        'dimensions': dims,
        'violations': violations,
        'warnings': warnings,
        'config': cfg,
        'validation': validation,
        'timeline_checks': timeline_checks,
    }


def run_gates(project, strict: bool = False, write: bool = True) -> dict:
    """读取工程并执行门禁；写 qc/gates.json 与阶段状态。"""
    import time
    project = Path(project).resolve()
    started = time.time()
    content = json.loads((project / 'content.json').read_text(encoding='utf-8'))
    tl_path = project / 'timeline.json'
    timeline = json.loads(tl_path.read_text(encoding='utf-8')) if tl_path.exists() else None
    cfg = resolve_config(content)
    if strict:
        cfg['strict'] = True
    report = evaluate_gates(content, timeline, cfg=cfg, root=project)
    report['generated_at'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    report['version'] = VERSION
    report['content_hash'] = vf_state.content_hash(project)
    report['timeline_hash'] = vf_state.timeline_hash(project)

    if write:
        qc_dir = project / 'qc'
        qc_dir.mkdir(exist_ok=True)
        (qc_dir / 'gates.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        vf_state.record_stage(
            project, 'gates', status='done' if report['ok'] else 'failed',
            inputs_hash=vf_state.sha256_text(f"gates:{report['content_hash']}:{report['timeline_hash']}:{cfg.get('strict')}"),
            outputs=['qc/gates.json'],
            meta={'verdict': report['verdict'], 'score': report['score']},
            started=started,
            error=None if report['ok'] else '; '.join(report['violations'][:3]) or 'validation failed',
        )
    return report


def format_report(report: dict) -> str:
    lines = []
    status = 'OK' if report['ok'] else 'FAILED'
    lines.append(f"[gates] {status}  verdict={report['verdict']}  score={report['score']}")
    for name, d in report.get('dimensions', {}).items():
        lines.append(f"  {name:16s} {d['score']:.2f}  {d['reason']}")
    v = report.get('validation') or {}
    for e in v.get('errors', []):
        lines.append(f"  ERROR {e['path']}: {e['message']}")
    for x in report.get('violations', []):
        lines.append(f'  VIOLATION {x}')
    for x in report.get('warnings', []):
        lines.append(f'  WARN  {x}')
    return '\n'.join(lines)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    project = Path(args[0]).resolve()
    report = run_gates(project, strict='--strict' in sys.argv, write='--no-write' not in sys.argv)
    if '--json' in sys.argv:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_report(report))
    sys.exit(0 if report['ok'] else 1)


if __name__ == '__main__':
    main()
