# -*- coding: utf-8 -*-
"""静态故事板（Backlot-lite）：把工程状态汇总成一份可离线打开的制作报告。

借鉴 OpenMontage Backlot「living storyboard」的思路，但不引入 FastAPI / SSE 服务：
所有信息都从工程文件派生，生成自包含的 `qc/board.html` + `qc/board.json`，
双击即可查看，不依赖网络与服务器。

数据来源：
  content.json / timeline.json / previews/plans.json
  qc/gates.json / qc/report.json / qc/review.json / qc/delivery_report.json
  pipeline/state.json / pipeline/decisions.jsonl / pipeline/events.jsonl
  review/*.jpg / previews/*.png / renders/final.mp4

用法：
  python engine/board.py PROJECT [--json]
"""

from __future__ import annotations

import html
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

import decisions as vf_decisions
import review as vf_review
import state as vf_state
from version import VERSION

STAGE_ORDER = ['validate', 'preview', 'audio', 'asr', 'media', 'sound', 'gates', 'qc', 'render', 'finish', 'review']
STAGE_LABELS = {
    'validate': '预检', 'preview': '方案预览', 'audio': 'TTS 音频', 'asr': 'ASR 时间轴',
    'media': '口播媒体', 'sound': '音效混音', 'gates': '质量门禁', 'qc': '自动 QC',
    'render': '逐帧渲染', 'finish': '合成交付', 'review': '自检打分',
}

# 故事板是深色底：accent 取各风格配色的提亮版本，保证深底上的可读性。
STYLE_PALETTES = {
    'vibe': ('#5ce1ff', '#050b16', '#09162b'),
    'ink': ('#5fb3a6', '#f2ece0', '#e8dfcd'),
    'terminal': ('#46f0a0', '#020805', '#04120b'),
    'ember': ('#ff8f5e', '#1a0d08', '#3d1a0d'),
    'blueprint': ('#8fd4ff', '#071a33', '#0d2b52'),
    'editorial': ('#ff6b61', '#111114', '#1c1c20'),
}


def _read_json(path: Path, default=None):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        pass
    return default


def _rel(project: Path, path: Path) -> str:
    """相对 qc/board.html 的路径（证据图片用）。"""
    try:
        return Path(os.path.relpath(path.resolve(), (project / 'qc').resolve())).as_posix()
    except Exception:
        return path.name


def _num(v, default=0.0) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def collect(project) -> dict:
    project = Path(project).resolve()
    content = _read_json(project / 'content.json', {}) or {}
    timeline = _read_json(project / 'timeline.json')
    gates = _read_json(project / 'qc' / 'gates.json')
    qc = _read_json(project / 'qc' / 'report.json')
    delivery = _read_json(project / 'qc' / 'delivery_report.json')
    plans = _read_json(project / 'previews' / 'plans.json')
    state = vf_state.load_state(project)
    events = vf_state.read_events(project, limit=20)
    dec_current = vf_decisions.current_decisions(project)
    dec_audit = vf_decisions.audit_decisions(dec_current)
    rev_status = vf_review.review_status(project)
    review = vf_review.load_review(project)

    contract = content.get('contract') or {}
    cscenes = content.get('scenes') if isinstance(content.get('scenes'), list) else []
    tscenes = (timeline or {}).get('scenes') if isinstance(timeline, dict) else None

    scenes = []
    total_lines = 0
    for i, sc in enumerate(cscenes):
        if not isinstance(sc, dict):
            continue
        ts = tscenes[i] if isinstance(tscenes, list) and i < len(tscenes) else {}
        tlines = ts.get('lines') or []
        lines = []
        for j, ln in enumerate(sc.get('lines') or []):
            if not isinstance(ln, dict):
                continue
            tl = tlines[j] if j < len(tlines) else {}
            lines.append({
                'text': ln.get('text', ''),
                'at': tl.get('at'),
                'dur': tl.get('dur'),
            })
            total_lines += 1
        cam = sc.get('camera') if isinstance(sc.get('camera'), dict) else {}
        scenes.append({
            'index': i,
            'name': sc.get('name', ''),
            'shot': sc.get('shot', ''),
            'hud': sc.get('hud') if isinstance(sc.get('hud'), dict) else {},
            'start': ts.get('sceneStart'),
            'end': ts.get('sceneEnd'),
            'camera': {k: cam.get(k) for k in ('fromScale', 'toScale', 'focus', 'drift', 'follow') if k in cam},
            'motion': [m.get('preset') for m in (sc.get('motion') or []) if isinstance(m, dict)],
            'edits': [e.get('preset') for e in (sc.get('edits') or []) if isinstance(e, dict)],
            'params_keys': list((sc.get('params') or {}).keys()) if isinstance(sc.get('params'), dict) else [],
            'lines': lines,
        })

    # 证据文件
    review_dir = project / 'review'
    evidence = []

    def add_evidence(label, path):
        if path.exists():
            evidence.append({'label': label, 'path': _rel(project, path)})

    add_evidence('代表帧拼图', review_dir / 'qc_scenes.jpg')
    for p in sorted(review_dir.glob('qc_transition_*.jpg')):
        add_evidence('转场检查 ' + p.stem.replace('qc_transition_', ''), p)
    add_evidence('成片抽帧', review_dir / 'final_check.jpg')
    for p in sorted((project / 'previews').glob('plan-*.png')):
        add_evidence('方案预览 ' + p.stem.replace('plan-', ''), p)

    style = contract.get('style', 'vibe')
    palette = STYLE_PALETTES.get(style, STYLE_PALETTES['vibe'])

    stages = []
    st_map = state.get('stages', {})
    for name in STAGE_ORDER:
        st = st_map.get(name)
        stages.append({
            'name': name,
            'label': STAGE_LABELS.get(name, name),
            'status': st.get('status') if st else 'pending',
            'duration_s': st.get('duration_s') if st else None,
            'finished_at': st.get('finished_at') if st else None,
            'meta': st.get('meta') if st else None,
        })

    return {
        'version': VERSION,
        'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'project': project.name,
        'title': contract.get('title', '未命名'),
        'brand': contract.get('brand', ''),
        'style': style,
        'palette': {'accent': palette[0], 'bg0': palette[1], 'bg1': palette[2]},
        'engine': contract.get('engine', 'canvas'),
        'fps': contract.get('fps', 60),
        'deliverName': contract.get('deliverName', '成片.mp4'),
        'duration': _num((timeline or {}).get('end'), 0.0) if timeline else None,
        'targetSeconds': contract.get('targetSeconds'),
        'scene_count': len(scenes),
        'line_count': total_lines,
        'scenes': scenes,
        'stages': stages,
        'gates': gates,
        'qc': ({k: qc.get(k) for k in ('ok', 'deterministic', 'failures', 'warnings', 'audio_levels', 'loudness')}
               if isinstance(qc, dict) else None),
        'review': {
            'status': rev_status,
            'rounds': review.get('rounds') or [],
            'rubric': review.get('rubric') or vf_review.RUBRIC,
        },
        'decisions': dec_current,
        'decision_audit': dec_audit,
        'plans': (plans or {}).get('plans') if isinstance(plans, dict) else None,
        'events': events,
        'evidence': evidence,
        'delivery': delivery,
    }


# ---------------------------------------------------------------------------
# HTML rendering
# ---------------------------------------------------------------------------

def _e(v) -> str:
    return html.escape(str(v if v is not None else ''), quote=True)


def _fmt_t(v) -> str:
    return f'{_num(v):.2f}s' if isinstance(v, (int, float)) and not isinstance(v, bool) else '—'


def _score_color(score: float) -> str:
    if score < 2.0:
        return '#34d399'
    if score < 3.0:
        return '#a3e635'
    if score < 4.0:
        return '#fbbf24'
    return '#f87171'


def _pill(text, kind='neutral') -> str:
    return f'<span class="pill pill-{kind}">{_e(text)}</span>'


def render_html(data: dict) -> str:
    accent = data['palette']['accent']
    gates = data.get('gates') or {}
    verdict = gates.get('verdict') or '—'
    verdict_kind = {'strong': 'ok', 'acceptable': 'ok', 'revise': 'warn', 'fail': 'bad'}.get(verdict, 'neutral')
    rev = (data.get('review') or {}).get('status') or {}
    rev_passed = bool(rev.get('passed'))
    delivery = data.get('delivery') or {}
    qc = data.get('qc') or {}

    def pill(text, kind='neutral'):
        return _pill(text, kind)

    # ---- stat cards ----
    stats = [
        ('幕数', str(data['scene_count'])),
        ('句数', str(data['line_count'])),
        ('总时长', _fmt_t(data['duration']) if data.get('duration') else '未生成'),
        ('门禁评分', f"{gates.get('score', '—')} · {verdict}" if gates else '未运行'),
        ('自检轮次', f"{rev.get('rounds', 0)} · {'通过' if rev_passed else '未通过'}" if rev.get('exists') else '未记录'),
        ('决策数', str(len(data.get('decisions') or []))),
    ]
    stat_html = ''.join(
        f'<div class="stat"><div class="stat-k">{_e(k)}</div><div class="stat-v">{_e(v)}</div></div>'
        for k, v in stats)

    # ---- stage rail ----
    stage_html = ''
    for st in data['stages']:
        status = st['status'] or 'pending'
        cls = {'done': 'st-done', 'failed': 'st-failed', 'pending': 'st-pending'}.get(status, 'st-pending')
        dur = f" · {st['duration_s']}s" if st.get('duration_s') is not None else ''
        stage_html += (f'<div class="stage {cls}"><div class="st-name">{_e(st["label"])}</div>'
                       f'<div class="st-meta">{_e(status)}{_e(dur)}</div></div>')

    # ---- gates ----
    if gates:
        dim_rows = ''
        for name, d in (gates.get('dimensions') or {}).items():
            sc = _num(d.get('score'))
            col = _score_color(sc)
            dim_rows += (
                f'<div class="dim"><div class="dim-head"><span>{_e(name)}</span><b style="color:{col}">{sc:.2f}</b></div>'
                f'<div class="bar"><i style="width:{min(100, sc / 5 * 100):.0f}%;background:{col}"></i></div>'
                f'<div class="dim-why">{_e(d.get("reason", ""))}</div></div>')
        issue_html = ''
        for v in gates.get('violations') or []:
            issue_html += f'<li class="bad">{_e(v)}</li>'
        for w in gates.get('warnings') or []:
            issue_html += f'<li class="warn">{_e(w)}</li>'
        for e in (gates.get('validation') or {}).get('errors') or []:
            issue_html += f'<li class="bad">{_e(e.get("path"))}: {_e(e.get("message"))}</li>'
        gates_html = (
            f'<div class="gates-head">{pill("verdict " + str(verdict), verdict_kind)}'
            f'<span class="score-big" style="color:{_score_color(_num(gates.get("score")))}">{_num(gates.get("score")):.2f}</span>'
            f'<span class="muted">/ 5.00（越低越好）</span></div>'
            f'<div class="dims">{dim_rows}</div>'
            + (f'<ul class="issues">{issue_html}</ul>' if issue_html else '<div class="muted">无违规与警告</div>'))
    else:
        gates_html = '<div class="muted">尚未运行 gates —— 执行 <code>build.py PROJECT gates</code> 生成。</div>'

    # ---- scenes ----
    scene_cards = ''
    for sc in data['scenes']:
        badges = pill('#' + str(sc['index'] + 1), 'neutral') + ' ' + pill(sc['shot'], 'accent')
        for m in sc['motion']:
            badges += ' ' + pill('motion: ' + str(m), 'violet')
        for e in sc['edits']:
            badges += ' ' + pill('edit: ' + str(e), 'amber')
        cam = sc.get('camera') or {}
        cam_txt = []
        if cam.get('fromScale') is not None or cam.get('toScale') is not None:
            cam_txt.append(f"scale {cam.get('fromScale', 1)}→{cam.get('toScale', 1)}")
        if cam.get('follow'):
            cam_txt.append(f"follow {cam.get('follow')}")
        if cam.get('drift'):
            cam_txt.append('drift ' + '/'.join(str(x) for x in cam['drift']))
        time_txt = (f"{_fmt_t(sc.get('start'))} – {_fmt_t(sc.get('end'))}（{_num(sc.get('end')) - _num(sc.get('start')):.1f}s）"
                    if sc.get('start') is not None else '时间轴未生成')
        lines_html = ''
        for ln in sc['lines']:
            at = f"{_num(ln['at']):.2f}s" if ln.get('at') is not None else '—'
            dur = f" · {_num(ln['dur']):.1f}s" if ln.get('dur') is not None else ''
            lines_html += f'<li><span class="t">{_e(at)}{_e(dur)}</span><span>{_e(ln["text"])}</span></li>'
        scene_cards += (
            f'<article class="scene"><header><div class="scene-name">{_e(sc["name"])}</div>'
            f'<div class="badges">{badges}</div></header>'
            f'<div class="scene-meta"><span>{_e(time_txt)}</span><span>{_e(" · ".join(cam_txt) or "无相机参数")}</span></div>'
            f'<ol class="lines">{lines_html}</ol>'
            f'<div class="params">params: {_e(", ".join(sc["params_keys"]) or "（空）")}</div></article>')
    if not scene_cards:
        scene_cards = '<div class="muted">content.json 中没有可展示的幕。</div>'

    # ---- decisions ----
    dec_html = ''
    for d in data.get('decisions') or []:
        opts = ''
        for o in d.get('options_considered') or []:
            why = f" — {o.get('rejected_because')}" if o.get('rejected_because') else ''
            cls = 'opt-sel' if o.get('option') == d.get('selected') else 'opt'
            opts += f'<li class="{cls}">{_e(o.get("option"))}{_e(why)}</li>'
        conf = d.get('confidence')
        conf_txt = f'{float(conf):.2f}' if isinstance(conf, (int, float)) else '—'
        rev_tag = ' <span class="pill pill-warn">revised</span>' if d.get('revised') else ''
        dec_html += (
            f'<div class="decision"><div class="dec-head"><b>{_e(d.get("selected"))}</b>{rev_tag}'
            f'<span class="muted">{_e(d.get("category"))} / {_e(d.get("subject"))}</span></div>'
            f'<ul class="opts">{opts}</ul>'
            f'<div class="dec-reason">{_e(d.get("reason") or "（未填写理由）")}</div>'
            f'<div class="dec-foot">stage: {_e(d.get("stage") or "—")} · confidence: {_e(conf_txt)} · {_e(d.get("ts"))}</div></div>')
    if not dec_html:
        dec_html = '<div class="muted">还没有决策记录 —— 用 <code>build.py PROJECT decisions ...</code> 追加。</div>'
    audit_html = ''.join(f'<li class="warn">{_e(w)}</li>' for w in data.get('decision_audit') or [])

    # ---- review ----
    if rev.get('exists'):
        latest = rev.get('latest') or {}
        rows = ''
        for k in (data.get('review') or {}).get('rubric') or vf_review.RUBRIC:
            sc = _num((latest.get('scores') or {}).get(k))
            col = _score_color(5.0 if sc < 8 else 0.0)
            col = '#34d399' if sc >= 8 else ('#fbbf24' if sc >= 6 else '#f87171')
            rows += (f'<tr><td>{_e(k)}</td><td><b style="color:{col}">{sc:g}</b></td>'
                     f'<td><div class="bar"><i style="width:{min(100, sc * 10):.0f}%;background:{col}"></i></div></td></tr>')
        find = ''
        for f in latest.get('findings') or []:
            at = f"（{f.get('at')}）" if f.get('at') else ''
            fix = f" → {f.get('fix')}" if f.get('fix') else ''
            find += f'<li class="{_e(f.get("severity"))}">[{_e(f.get("severity"))}] {_e(f.get("title"))}{_e(at)}：{_e(f.get("detail"))}{_e(fix)}</li>'
        review_html = (
            f'<div class="gates-head">{pill("review " + ("passed" if rev_passed else "not passed"), "ok" if rev_passed else "bad")}'
            f'<span class="muted">第 {rev.get("rounds")} 轮 · 最新结论 {_e(rev.get("latest_decision"))} · 最低分 {_e(rev.get("min_score"))}</span></div>'
            f'<table class="scores"><tbody>{rows}</tbody></table>'
            + (f'<ul class="issues">{find}</ul>' if find else '<div class="muted">本轮无 findings</div>'))
    else:
        review_html = '<div class="muted">尚未记录自检轮次 —— 用 <code>build.py PROJECT review --scores ... --decision ...</code> 记录。</div>'

    # ---- evidence ----
    ev_html = ''
    for ev in data.get('evidence') or []:
        ev_html += (f'<figure><img src="{_e(ev["path"])}" alt="{_e(ev["label"])}" loading="lazy">'
                    f'<figcaption>{_e(ev["label"])}</figcaption></figure>')
    if not ev_html:
        ev_html = '<div class="muted">还没有静帧 / 拼图证据 —— 先运行 <code>build.py PROJECT qc</code>。</div>'

    # ---- events ----
    ev_rows = ''
    for e in reversed(data.get('events') or []):
        ev_rows += f'<tr><td>{_e(e.get("ts"))}</td><td>{_e(e.get("type"))}</td><td>{_e(e.get("stage", ""))}</td><td>{_e(e.get("selected", e.get("verdict", e.get("error", ""))))}</td></tr>'
    if not ev_rows:
        ev_rows = '<tr><td colspan="4" class="muted">暂无事件</td></tr>'

    # ---- delivery ----
    if delivery:
        ok = delivery.get('spec_ok')
        deliver_html = (
            f'<div class="gates-head">{pill("spec " + ("ok" if ok else "fail"), "ok" if ok else "bad")}'
            f'<span class="muted">{_e(delivery.get("delivered"))} · {_e(delivery.get("size"))} bytes · sha256 {_e(str(delivery.get("sha256", ""))[:16])}…</span></div>'
            f'<div class="muted">{_e(delivery.get("width"))}×{_e(delivery.get("height"))} · {_e(delivery.get("fps"))}fps · '
            f'{_e(delivery.get("video_codec"))}/{_e(delivery.get("pix_fmt"))} · {_e(delivery.get("audio_codec"))}</div>')
    else:
        deliver_html = '<div class="muted">尚未交付 —— 运行 <code>build.py PROJECT finish</code> 后生成 qc/delivery_report.json。</div>'

    plans_html = ''
    if data.get('plans'):
        plans_html = '<div class="plans">' + ''.join(
            f'<span class="pill pill-neutral">{_e(p.get("id"))}: {_e(p.get("name"))} · {_e(p.get("style"))}</span>'
            for p in data['plans']) + '</div>'

    subtitle = f'{data.get("brand") or ""} · {data.get("style")} · {data.get("engine")} · {data.get("fps")}fps'
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(data["title"])} · 制作故事板</title>
<style>
:root{{--accent:{accent};--bg:#0a1020;--card:#111a2c;--card2:#0d1526;--line:rgba(148,180,230,.16);--text:#e8f1ff;--muted:#8fa6c8;}}
*{{box-sizing:border-box}}
body{{margin:0;background:radial-gradient(1200px 600px at 15% -10%, rgba(60,120,200,.20), transparent),var(--bg);color:var(--text);
font-family:"Microsoft YaHei","PingFang SC","Noto Sans SC",system-ui,sans-serif;line-height:1.55}}
.wrap{{max-width:1280px;margin:0 auto;padding:28px 22px 60px}}
header.top{{display:flex;flex-wrap:wrap;gap:16px;justify-content:space-between;align-items:flex-end;border-bottom:1px solid var(--line);padding-bottom:18px;margin-bottom:20px}}
h1{{font-size:30px;margin:0 0 6px;letter-spacing:1px}}
.sub{{color:var(--muted);font-size:14px}}
.pill{{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;border:1px solid var(--line);margin:2px 4px 2px 0;white-space:nowrap}}
.pill-ok{{background:rgba(52,211,153,.14);border-color:rgba(52,211,153,.5);color:#6ee7b7}}
.pill-warn{{background:rgba(251,191,36,.12);border-color:rgba(251,191,36,.5);color:#fcd34d}}
.pill-bad{{background:rgba(248,113,113,.14);border-color:rgba(248,113,113,.55);color:#fca5a5}}
.pill-accent{{border-color:var(--accent);color:var(--accent);background:rgba(255,255,255,.03)}}
.pill-violet{{border-color:rgba(155,140,255,.55);color:#c4b5fd}}
.pill-amber{{border-color:rgba(255,195,107,.55);color:#fcd34d}}
.pill-neutral{{color:var(--muted)}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:22px}}
.stat{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}}
.stat-k{{font-size:12px;color:var(--muted);letter-spacing:1px}}
.stat-v{{font-size:20px;font-weight:600;margin-top:4px}}
section{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin-bottom:18px}}
h2{{font-size:16px;margin:0 0 14px;color:var(--accent);letter-spacing:1.5px;font-weight:600}}
.muted{{color:var(--muted);font-size:13px}}
code{{background:rgba(148,180,230,.12);padding:1px 6px;border-radius:5px;font-size:12px}}
.stages{{display:flex;flex-wrap:wrap;gap:8px}}
.stage{{flex:1 1 100px;border:1px solid var(--line);border-radius:10px;padding:8px 10px;background:var(--card2)}}
.st-name{{font-size:13px;font-weight:600}}
.st-meta{{font-size:11px;color:var(--muted);margin-top:2px}}
.st-done{{border-color:rgba(52,211,153,.45)}}
.st-done .st-meta{{color:#6ee7b7}}
.st-failed{{border-color:rgba(248,113,113,.55)}}
.st-failed .st-meta{{color:#fca5a5}}
.gates-head{{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:12px}}
.score-big{{font-size:30px;font-weight:700}}
.dims{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}}
.dim{{background:var(--card2);border:1px solid var(--line);border-radius:10px;padding:10px 12px}}
.dim-head{{display:flex;justify-content:space-between;font-size:13px}}
.bar{{height:6px;background:rgba(148,180,230,.14);border-radius:4px;overflow:hidden;margin:6px 0}}
.bar i{{display:block;height:100%;border-radius:4px}}
.dim-why{{font-size:12px;color:var(--muted)}}
.issues{{margin:12px 0 0;padding-left:18px;font-size:13px}}
.issues li.bad,.issues li.critical{{color:#fca5a5}}
.issues li.warn,.issues li.suggestion{{color:#fcd34d}}
.issues li.nitpick,.issues li.investigation{{color:var(--muted)}}
.scenes{{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:14px}}
.scene{{background:var(--card2);border:1px solid var(--line);border-radius:12px;padding:14px}}
.scene header{{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:flex-start}}
.scene-name{{font-weight:600;font-size:15px}}
.scene-meta{{display:flex;justify-content:space-between;gap:8px;color:var(--muted);font-size:12px;margin:6px 0 8px;flex-wrap:wrap}}
.lines{{margin:0;padding-left:20px;font-size:13px}}
.lines li{{margin:4px 0}}
.lines .t{{color:var(--accent);font-family:Consolas,monospace;font-size:12px;margin-right:6px}}
.params{{margin-top:8px;color:var(--muted);font-size:12px}}
.decision{{border-left:2px solid var(--accent);padding:6px 0 6px 12px;margin-bottom:12px}}
.dec-head{{display:flex;gap:10px;align-items:center;flex-wrap:wrap}}
.dec-head b{{font-size:15px}}
.opts{{margin:6px 0;padding-left:18px;font-size:13px;color:var(--muted)}}
.opt-sel{{color:var(--text);font-weight:600}}
.dec-reason{{font-size:13px}}
.dec-foot{{font-size:11px;color:var(--muted);margin-top:4px}}
table.scores{{border-collapse:collapse;width:100%;font-size:13px}}
table.scores td{{padding:5px 8px;border-bottom:1px solid var(--line)}}
table.scores td:nth-child(2){{width:60px}}
table.events{{width:100%;border-collapse:collapse;font-size:12px;color:var(--muted)}}
table.events td{{padding:4px 6px;border-bottom:1px solid var(--line)}}
.gallery{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}}
figure{{margin:0;background:var(--card2);border:1px solid var(--line);border-radius:10px;overflow:hidden}}
figure img{{display:block;width:100%;height:auto}}
figcaption{{padding:8px 10px;font-size:12px;color:var(--muted)}}
.plans{{margin-top:10px}}
footer{{color:var(--muted);font-size:12px;text-align:center;margin-top:26px}}
</style>
</head>
<body>
<div class="wrap">
<header class="top">
  <div>
    <h1>{_e(data["title"])}</h1>
    <div class="sub">{_e(subtitle)}</div>
    <div class="plans">{plans_html}</div>
  </div>
  <div>
    {pill('gates: ' + str(verdict), verdict_kind)}
    {pill('review: ' + ('passed' if rev_passed else ('not passed' if rev.get('exists') else 'none')), 'ok' if rev_passed else ('bad' if rev.get('exists') else 'neutral'))}
    {pill('delivery: ' + ('ok' if delivery.get('spec_ok') else ('fail' if delivery else 'none')), 'ok' if delivery.get('spec_ok') else ('bad' if delivery else 'neutral'))}
    {pill('engine: ' + str(data['engine']), 'accent')}
  </div>
</header>

<div class="stats">{stat_html}</div>

<section><h2>阶段状态</h2><div class="stages">{stage_html}</div></section>

<section><h2>质量门禁 GATES</h2>{gates_html}</section>

<section><h2>分镜 SCENES</h2><div class="scenes">{scene_cards}</div></section>

<section><h2>决策记录 DECISIONS</h2>{dec_html}{('<ul class="issues">' + audit_html + '</ul>') if audit_html else ''}</section>

<section><h2>自检打分 REVIEW</h2>{review_html}</section>

<section><h2>交付 DELIVERY</h2>{deliver_html}</section>

<section><h2>视觉证据 EVIDENCE</h2><div class="gallery">{ev_html}</div></section>

<section><h2>最近事件 EVENTS</h2><table class="events"><tbody>{ev_rows}</tbody></table></section>

<footer>vibe-film v{_e(data["version"])} · 生成于 {_e(data["generated_at"])} · 本页为静态只读报告，由 engine/board.py 生成</footer>
</div>
</body>
</html>
'''


def generate(project) -> dict:
    project = Path(project).resolve()
    data = collect(project)
    qc_dir = project / 'qc'
    qc_dir.mkdir(exist_ok=True)
    html_path = qc_dir / 'board.html'
    json_path = qc_dir / 'board.json'
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    html_path.write_text(render_html(data), encoding='utf-8')
    vf_state.log_event(project, 'board', html=str(html_path))
    return {'html': str(html_path), 'json': str(json_path), 'data': data}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    project = Path(args[0]).resolve()
    out = generate(project)
    if '--json' in sys.argv:
        print(json.dumps(out['data'], ensure_ascii=False, indent=2))
    else:
        print('board:', out['html'])
        print('json :', out['json'])


if __name__ == '__main__':
    main()
