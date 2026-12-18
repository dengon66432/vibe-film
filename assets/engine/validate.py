# -*- coding: utf-8 -*-
"""content.json 预检校验（Preflight）：在写画面 / 生成音频 / 渲染之前拦住结构性错误。

用法：
  python engine/validate.py PROJECT [--json]

校验只依赖标准库；注册表 key 从同目录的 shots.js / motion.js / edits.js / styles.js 探测。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))
from catalog import read_registries

RATE_RE = re.compile(r'^[+-]\d{1,3}%$')

CONTRACT_KEYS = {
    'title', 'brand', 'voice', 'rate', 'fps', 'leadIn', 'lineGap', 'sceneGap', 'tail',
    'deliverName', 'style', 'engine', 'grain', 'cardStyle', 'timelineSource', 'soundPlan',
    'targetSeconds', 'gates', 'asrTranscript', 'asrAudio',
}
SCENE_KEYS = {'name', 'shot', 'hud', 'camera', 'params', 'motion', 'edits', 'lines'}
CAMERA_KEYS = {'fromScale', 'toScale', 'focus', 'drift', 'follow'}
GATE_KEYS = {'maxCps', 'minSceneSeconds', 'maxSceneSeconds', 'maxStaticRatio',
             'maxSameShotRatio', 'minScore', 'strict', 'allowStatic'}


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _err(errors: list, code: str, path: str, message: str) -> None:
    errors.append({'code': code, 'path': path, 'message': message})


def _warn(warnings: list, code: str, path: str, message: str) -> None:
    warnings.append({'code': code, 'path': path, 'message': message})


def _check_anchor(item: dict, prefix: str, line_count: int, errors: list) -> None:
    """校验 line / at 触发锚点。"""
    if 'line' in item:
        if not _is_int(item['line']) or not (0 <= item['line'] < line_count):
            _err(errors, 'anchor.line', f'{prefix}.line',
                 f'line 必须是 0..{line_count - 1} 的整数，当前为 {item.get("line")!r}')
    if 'at' in item:
        if not _is_num(item['at']) or item['at'] < 0:
            _err(errors, 'anchor.at', f'{prefix}.at', f'at 必须是非负秒数，当前为 {item.get("at")!r}')


def _check_edit_source(src, prefix: str, shots: set, media_ids: set, errors: list) -> None:
    if src is None:
        return
    if isinstance(src, str):
        if src not in shots:
            _err(errors, 'edit.source', prefix, f'未知镜头源 {src!r}，可用：{", ".join(sorted(shots))}')
        return
    if not isinstance(src, dict):
        _err(errors, 'edit.source', prefix, 'source 必须是镜头名字符串或对象')
        return
    typ = src.get('type')
    if typ == 'media' or (typ != 'shot' and ('id' in src or 'media' in src)):
        mid = src.get('id') or src.get('media')
        if not mid:
            _err(errors, 'edit.source.media', prefix, 'media 源缺少 id')
        elif mid not in media_ids:
            _err(errors, 'edit.source.media', prefix,
                 f'引用了未声明的媒体 {mid!r}（顶层 media 中不存在）')
        return
    shot = src.get('shot')
    if not shot:
        _err(errors, 'edit.source.shot', prefix, 'source 对象缺少 shot 字段')
    elif shot not in shots:
        _err(errors, 'edit.source.shot', prefix, f'未知镜头源 {shot!r}')


def validate_content(content, registries: dict | None = None, root=None) -> dict:
    """校验 content.json 结构。返回 {ok, errors, warnings, counts, registries}。"""
    if registries is None:
        registries = read_registries(root or ENGINE.parent)
    shots = set(registries.get('shots', []))
    motions = set(registries.get('motions', []))
    edits = set(registries.get('edits', []))
    styles = set(registries.get('styles', []))

    errors: list[dict] = []
    warnings: list[dict] = []
    counts = {'scenes': 0, 'lines': 0}

    if not isinstance(content, dict):
        _err(errors, 'root.type', '$', 'content.json 顶层必须是对象')
        return {'ok': False, 'errors': errors, 'warnings': warnings, 'counts': counts,
                'registries': {k: len(v) for k, v in registries.items()}}

    # ---------------- contract ----------------
    contract = content.get('contract')
    if not isinstance(contract, dict):
        _err(errors, 'contract.missing', 'contract', '缺少 contract 对象')
        contract = {}

    title = contract.get('title')
    if not isinstance(title, str) or not title.strip():
        _err(errors, 'contract.title', 'contract.title', 'title 必须是非空字符串')

    for key in contract:
        if key not in CONTRACT_KEYS:
            _warn(warnings, 'contract.unknown', f'contract.{key}', f'未知 contract 字段 {key!r}，将被忽略')

    deliver = contract.get('deliverName', '成片.mp4')
    if not isinstance(deliver, str) or not deliver.strip():
        _err(errors, 'contract.deliverName', 'contract.deliverName', 'deliverName 必须是非空字符串')
    else:
        if not deliver.lower().endswith('.mp4'):
            _err(errors, 'contract.deliverName.ext', 'contract.deliverName', '只交付 MP4，deliverName 必须以 .mp4 结尾')
        if '/' in deliver or '\\' in deliver or '..' in deliver:
            _err(errors, 'contract.deliverName.path', 'contract.deliverName', 'deliverName 只能是文件名，不能包含路径')

    fps = contract.get('fps', 60)
    if not _is_int(fps) or fps not in (30, 60):
        _err(errors, 'contract.fps', 'contract.fps', f'fps 目前只支持 30 或 60，当前为 {fps!r}')

    if 'style' in contract and contract['style'] not in styles:
        _err(errors, 'contract.style', 'contract.style',
             f'未知风格 {contract["style"]!r}，可用：{", ".join(sorted(styles))}')

    engine = contract.get('engine', 'canvas')
    if engine not in ('canvas', 'remotion'):
        _err(errors, 'contract.engine', 'contract.engine', f'engine 只能是 canvas 或 remotion，当前为 {engine!r}')

    timeline_source = contract.get('timelineSource', 'tts')
    if timeline_source not in ('tts', 'asr'):
        _err(errors, 'contract.timelineSource', 'contract.timelineSource',
             f'timelineSource 只能是 tts 或 asr，当前为 {timeline_source!r}')

    if 'voice' in contract and (not isinstance(contract['voice'], str) or not contract['voice'].strip()):
        _err(errors, 'contract.voice', 'contract.voice', 'voice 必须是非空字符串')
    if 'rate' in contract and (not isinstance(contract['rate'], str) or not RATE_RE.match(contract['rate'])):
        _err(errors, 'contract.rate', 'contract.rate', f'rate 格式应为 +5% / -10% 这类字符串，当前为 {contract["rate"]!r}')

    for key, lo, hi in (('leadIn', 0, 10), ('lineGap', 0, 3), ('sceneGap', 0, 5), ('tail', 0, 5)):
        if key in contract:
            v = contract[key]
            if not _is_num(v) or not (lo <= v <= hi):
                _err(errors, f'contract.{key}', f'contract.{key}', f'{key} 必须在 {lo}..{hi} 秒之间，当前为 {v!r}')

    if 'grain' in contract:
        g = contract['grain']
        if not _is_num(g) or not (0 <= g <= 0.2):
            _err(errors, 'contract.grain', 'contract.grain', f'grain 必须在 0..0.2 之间，当前为 {g!r}')
        elif g > 0.06:
            _warn(warnings, 'contract.grain.high', 'contract.grain', 'grain 偏大，细颗粒会被感知成闪烁，建议 ≤ 0.026')

    if 'targetSeconds' in contract:
        ts = contract['targetSeconds']
        if not _is_num(ts) or ts <= 0:
            _err(errors, 'contract.targetSeconds', 'contract.targetSeconds', 'targetSeconds 必须是正数')

    if 'gates' in contract:
        gc = contract['gates']
        if not isinstance(gc, dict):
            _err(errors, 'contract.gates', 'contract.gates', 'gates 必须是对象')
        else:
            for k, v in gc.items():
                if k not in GATE_KEYS:
                    _warn(warnings, 'contract.gates.unknown', f'contract.gates.{k}', f'未知 gates 字段 {k!r}')
                elif k in ('strict', 'allowStatic'):
                    if not isinstance(v, bool):
                        _err(errors, 'contract.gates.bool', f'contract.gates.{k}', f'{k} 必须是布尔值')
                elif not _is_num(v) or v < 0:
                    _err(errors, 'contract.gates.value', f'contract.gates.{k}', f'{k} 必须是非负数')

    if contract.get('style') == 'vibe':
        _warn(warnings, 'contract.style.default', 'contract.style',
              '使用默认风格 vibe：注意反同质化，连续作品尽量换风格或至少换配色')

    # ---------------- media ----------------
    media = content.get('media', [])
    media_ids: set[str] = set()
    if media is not None and not isinstance(media, list):
        _err(errors, 'media.type', 'media', 'media 必须是数组')
        media = []
    for mi, m in enumerate(media or []):
        mp = f'media[{mi}]'
        if not isinstance(m, dict):
            _err(errors, 'media.item', mp, 'media 项必须是对象')
            continue
        mid = m.get('id')
        if not isinstance(mid, str) or not mid.strip():
            _err(errors, 'media.id', f'{mp}.id', 'media 项缺少 id')
        elif mid in media_ids:
            _err(errors, 'media.id.dup', f'{mp}.id', f'media id 重复：{mid!r}')
        else:
            media_ids.add(mid)
        if not isinstance(m.get('src'), str) or not m['src'].strip():
            _err(errors, 'media.src', f'{mp}.src', 'media 项缺少 src')
        if 'at' in m and (not _is_num(m['at']) or m['at'] < 0):
            _err(errors, 'media.at', f'{mp}.at', 'at 必须是非负秒数')
        if 'duration' in m and (not _is_num(m['duration']) or m['duration'] <= 0):
            _err(errors, 'media.duration', f'{mp}.duration', 'duration 必须是正数')

    # ---------------- scenes ----------------
    scenes = content.get('scenes')
    if not isinstance(scenes, list) or not scenes:
        _err(errors, 'scenes.empty', 'scenes', 'scenes 必须是非空数组')
        scenes = []
    counts['scenes'] = len(scenes)

    seen_names: dict[str, int] = {}
    for i, sc in enumerate(scenes):
        sp = f'scenes[{i}]'
        if not isinstance(sc, dict):
            _err(errors, 'scene.type', sp, '幕必须是对象')
            continue

        for key in sc:
            if key not in SCENE_KEYS:
                _warn(warnings, 'scene.unknown', f'{sp}.{key}', f'未知幕字段 {key!r}，将被忽略')

        name = sc.get('name')
        if not isinstance(name, str) or not name.strip():
            _err(errors, 'scene.name', f'{sp}.name', 'name 必须是非空字符串')
        else:
            if name in seen_names:
                _warn(warnings, 'scene.name.dup', f'{sp}.name', f'幕名重复：{name!r}（与 scenes[{seen_names[name]}]）')
            seen_names.setdefault(name, i)

        shot = sc.get('shot')
        if not isinstance(shot, str) or not shot:
            _err(errors, 'scene.shot.missing', f'{sp}.shot', '缺少 shot')
        elif shot not in shots:
            _err(errors, 'scene.shot.unknown', f'{sp}.shot',
                 f'未知镜头 {shot!r}，可用：{", ".join(sorted(shots))}')

        lines = sc.get('lines')
        line_count = 0
        if not isinstance(lines, list) or not lines:
            _err(errors, 'scene.lines.empty', f'{sp}.lines', '每幕至少需要一句 lines')
            lines = []
        for li, ln in enumerate(lines):
            lp = f'{sp}.lines[{li}]'
            if not isinstance(ln, dict):
                _err(errors, 'line.type', lp, 'line 必须是对象')
                continue
            line_count += 1
            text = ln.get('text')
            if not isinstance(text, str) or not text.strip():
                _err(errors, 'line.text', f'{lp}.text', 'text 必须是非空字符串')
            elif len(text.strip()) > 40:
                _warn(warnings, 'line.long', f'{lp}.text', f'单句 {len(text.strip())} 字偏长，字幕会折行且停留时间变长')
            if 'ttsText' in ln and not isinstance(ln['ttsText'], str):
                _err(errors, 'line.ttsText', f'{lp}.ttsText', 'ttsText 必须是字符串')
        counts['lines'] += line_count

        hud = sc.get('hud')
        if hud is not None and not isinstance(hud, dict):
            _err(errors, 'scene.hud', f'{sp}.hud', 'hud 必须是对象')

        cam = sc.get('camera')
        if cam is not None:
            if not isinstance(cam, dict):
                _err(errors, 'scene.camera', f'{sp}.camera', 'camera 必须是对象')
            else:
                for k in cam:
                    if k not in CAMERA_KEYS:
                        _warn(warnings, 'scene.camera.unknown', f'{sp}.camera.{k}', f'未知 camera 字段 {k!r}')
                for k in ('fromScale', 'toScale'):
                    if k in cam and (not _is_num(cam[k]) or not (0.5 <= cam[k] <= 3)):
                        _err(errors, 'scene.camera.scale', f'{sp}.camera.{k}', f'{k} 必须在 0.5..3 之间')
                for k in ('focus', 'drift'):
                    if k in cam:
                        v = cam[k]
                        if not isinstance(v, list) or len(v) != 2 or not all(_is_num(x) for x in v):
                            _err(errors, 'scene.camera.vec2', f'{sp}.camera.{k}', f'{k} 必须是 [x, y] 两个数字')
                if 'follow' in cam and not _is_num(cam['follow']):
                    _err(errors, 'scene.camera.follow', f'{sp}.camera.follow', 'follow 必须是数字')

        params = sc.get('params')
        if params is None:
            _warn(warnings, 'scene.params.empty', f'{sp}.params', '未提供 params，镜头可能没有可画的内容')
        elif not isinstance(params, dict):
            _err(errors, 'scene.params', f'{sp}.params', 'params 必须是对象')
        elif not params:
            _warn(warnings, 'scene.params.empty', f'{sp}.params', 'params 为空对象，镜头可能没有可画的内容')

        motion = sc.get('motion')
        if motion is not None:
            if not isinstance(motion, list):
                _err(errors, 'scene.motion', f'{sp}.motion', 'motion 必须是数组')
            else:
                for mi, m in enumerate(motion):
                    mp = f'{sp}.motion[{mi}]'
                    if not isinstance(m, dict):
                        _err(errors, 'motion.item', mp, 'motion 项必须是对象')
                        continue
                    preset = m.get('preset')
                    if preset not in motions:
                        _err(errors, 'motion.preset', f'{mp}.preset',
                             f'未知动效 {preset!r}，可用：{", ".join(sorted(motions))}')
                    _check_anchor(m, mp, line_count, errors)
                    if 'duration' in m and (not _is_num(m['duration']) or m['duration'] <= 0):
                        _err(errors, 'motion.duration', f'{mp}.duration', 'duration 必须是正数')

        edit_list = sc.get('edits')
        if edit_list is not None:
            if not isinstance(edit_list, list):
                _err(errors, 'scene.edits', f'{sp}.edits', 'edits 必须是数组')
            else:
                for ei, e in enumerate(edit_list):
                    ep = f'{sp}.edits[{ei}]'
                    if not isinstance(e, dict):
                        _err(errors, 'edit.item', ep, 'edits 项必须是对象')
                        continue
                    preset = e.get('preset')
                    if preset not in edits:
                        _err(errors, 'edit.preset', f'{ep}.preset',
                             f'未知剪辑手法 {preset!r}，可用：{", ".join(sorted(edits))}')
                    _check_anchor(e, ep, line_count, errors)
                    if 'duration' in e and (not _is_num(e['duration']) or e['duration'] <= 0):
                        _err(errors, 'edit.duration', f'{ep}.duration', 'duration 必须是正数')
                    if 'source' in e:
                        _check_edit_source(e['source'], f'{ep}.source', shots, media_ids, errors)

    return {
        'ok': len(errors) == 0,
        'errors': errors,
        'warnings': warnings,
        'counts': counts,
        'registries': {k: len(v) for k, v in registries.items()},
    }


def load_content(project) -> dict:
    return json.loads((Path(project) / 'content.json').read_text(encoding='utf-8'))


def format_report(report: dict) -> str:
    lines = []
    if report['ok']:
        lines.append('[validate] OK  scenes=%d lines=%d' % (report['counts']['scenes'], report['counts']['lines']))
    else:
        lines.append('[validate] FAILED  errors=%d warnings=%d' % (len(report['errors']), len(report['warnings'])))
    for e in report['errors']:
        lines.append(f"  ERROR {e['path']}: {e['message']}")
    for w in report['warnings']:
        lines.append(f"  WARN  {w['path']}: {w['message']}")
    return '\n'.join(lines)


def main():
    import time
    started = time.time()
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    project = Path(args[0]).resolve()
    report = validate_content(load_content(project), root=project)
    try:
        import state as vf_state
        vf_state.record_stage(
            project, 'validate', status='done' if report['ok'] else 'failed',
            inputs_hash=vf_state.content_hash(project),
            outputs=[], meta={'errors': len(report['errors']), 'warnings': len(report['warnings'])},
            started=started,
            error=None if report['ok'] else '; '.join(e['message'] for e in report['errors'][:3]),
        )
    except Exception:
        pass  # 状态记录失败不影响校验结论
    if '--json' in sys.argv:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_report(report))
    sys.exit(0 if report['ok'] else 1)


if __name__ == '__main__':
    main()
