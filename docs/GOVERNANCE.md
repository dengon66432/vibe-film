# 制作治理：预检 · 门禁 · 状态 · 决策 · 自检 · 交付 · 故事板

> 版本：v2.3.0
> 设计来源：借鉴 OpenMontage 的「schema 校验 + 质量门禁 + checkpoint + decision_log + reviewer + Backlot」，
> 但按 vibe-film「轻量、本地、无服务端、确定性」的定位做了大幅简化——全部只用 Python 标准库（Pillow / numpy 等仅原有渲染链路需要）。

## 1. 为什么要加治理层

v2.2 的引擎已经稳定，但「内容对不对、画面会不会像幻灯片、改了内容旧分段会不会被误复用、自检有没有真的做」全靠人记。
v2.3 把这些隐性要求变成**可执行、可留痕、可复核**的检查：

| 风险 | 治理手段 | 产物 |
| --- | --- | --- |
| content.json 写错（未知镜头/风格/动效/剪辑源、格式错误） | 预检校验 `validate.py` | 终端报错 / `--json` |
| 画面同质化、固定机位空镜、语速过快、时间轴过期 | 质量门禁 `gates.py` | `qc/gates.json` |
| 改了 content 却复用旧分段 / 重跑全部 TTS | 输入指纹 + 分段指纹 + 逐句 TTS 指纹 | `pipeline/state.json`、`renders/seg*.meta.json`、`audio_lines/index.json` |
| 关键选择无据可查（风格、引擎、镜头方案） | 追加式决策日志 `decisions.py` | `pipeline/decisions.jsonl` |
| 自检打分口头化、无严重度、无修复建议 | 结构化自检 `review.py` | `qc/review.json` + `qc/review_log.md` |
| 交付规格、响度、自检状态分散 | 交付核验 `finish.py` + `probe.py` | `qc/delivery_report.json`、`review/final_check.jpg` |
| 工程状态要翻一堆文件 | 静态故事板 `board.py` | `qc/board.html`、`qc/board.json` |

## 2. 预检校验（validate）

```bash
python <PROJECT>/engine/build.py <PROJECT> validate
```

校验内容（全部来自 `content.json`，注册表 key 从 `shots.js / motion.js / edits.js / styles.js` 实时探测）：

- `contract`：`title` 必填；`fps` 仅 30/60；`style / engine / timelineSource` 取值合法；`rate` 形如 `+5%`；`leadIn / lineGap / sceneGap / tail / grain / targetSeconds` 范围；`deliverName` 必须以 `.mp4` 结尾且不能带路径。
- `scenes`：`name` 非空、`shot` 必须是已注册镜头、`lines` 至少一句且 `text` 非空、`camera` 数值范围、`motion` 预设与 `line/at` 锚点合法、`edits` 预设与 `source` 合法（`media` 源必须在顶层 `media` 中声明）。
- 未知字段给 warning；`style` 为默认 `vibe` 时给反同质化提示。

`scaffold.py` 在创建工程前自动跑预检，有错误直接中止（`--allow-invalid` 可跳过）。

## 3. 质量门禁（gates）

```bash
python <PROJECT>/engine/build.py <PROJECT> gates            # 有错误时退出码 1
python <PROJECT>/engine/build.py <PROJECT> gates --strict   # revise 也阻断
```

5 个维度，每项 0–5 分（越低越好），加权平均：`shot_variety .25 / motion_vitality .25 / text_load .15 / scene_rhythm .15 / specificity .20`。

| 维度 | 检查什么 | 触发示例 |
| --- | --- | --- |
| `shot_variety` | 单一镜头占比、连续同镜头、镜头种类数 | 5 幕里 4 幕都是 `deviceHub` |
| `motion_vitality` | 每幕是否有意运动（`camera` 缩放差 ≥0.01、`follow`、`drift`、或 `motion` 预设） | 全片固定机位 |
| `text_load` | 单句字/秒（默认 ≤6.5）、超 40 字长句占比、单幕 >5 句（需要时间轴） | 一句 30 字只有 2 秒 |
| `scene_rhythm` | 单幕过短（<3.5s）/过长（>28s）、`targetSeconds` 偏差（>15% 违规） | 一幕 40 秒 |
| `specificity` | `params` 为空或缺失的幕占比 | 只写 `shot` 不填 `params` |

判定：`<2.0 strong` / `<3.0 acceptable` / `<4.0 revise`（警告）/ `>=4.0 fail`（阻断）。
**硬违规**（直接 `ok=false`）：校验失败、时间轴与 content 不一致（过期时间轴、空隙/重叠、句子越界）、`targetSeconds` 偏差超限、全片静止（除非显式 `contract.gates.allowStatic: true`）。

可在 `content.json` 覆盖阈值：

```json
"contract": {
  "targetSeconds": 60,
  "gates": {
    "maxCps": 6.0,
    "minSceneSeconds": 3.0,
    "maxSceneSeconds": 24,
    "maxStaticRatio": 0.5,
    "maxSameShotRatio": 0.5,
    "minScore": 4.0,
    "strict": false,
    "allowStatic": false
  }
}
```

`render_parallel.py` 与 `remotion.py` 渲染前自动跑门禁，不通过直接阻断（`--skip-gates` 可临时跳过，不推荐）。
`qc.py` 会把门禁结果写进 `qc/report.json`，任一门禁失败时 `qc` 退出码为 1。

## 4. 阶段状态与输入指纹（state）

- `pipeline/state.json`：每个阶段（`validate / preview / audio / asr / media / sound / gates / qc / render / finish / review`）最近一次运行的 `status / inputs_hash / outputs / duration_s / meta`。
- `pipeline/events.jsonl`：追加式事件流（`stage_done / stage_failed / decision / review_round / board`），故事板「最近事件」即读它。
- 输入指纹：
  - `audio` = 版本 + `content.json` 哈希；
  - `qc` = 版本 + content + `timeline.json` + 引擎 JS 哈希；
  - `render` = 版本 + content + timeline + 引擎 JS + 引擎类型；
  - `finish` = 版本 + content + `raw.mp4` 哈希 + 主音轨哈希。
- **断点续跑**：`audio` 输入未变且产物齐全时直接跳过；`qc` 输入未变时跳过（`--force` 强制重跑）。
- **分段指纹**：`renders/segN.meta.json` 记录该段的 `hash / a / b / fps`；内容、时间轴或引擎 JS 任一变化都会让旧分段失效并自动重渲——修复了 v2.2 中「改了内容但旧分段仍被复用」的隐患。
- **并行度**：默认 2 段并行；若并发 Edge 过多导致页面加载超时，自动减半并发重试失败分段（最多降级 2 次）。
- **TTS 逐句指纹**：`audio_lines/index.json` 记录每句 `(文本, 音色, 语速)` 指纹；改哪句只重配哪句；旧工程已有 wav 但无索引时先采纳现有文件，不强制重配。

## 5. 决策日志（decisions）

```bash
# 追加一条决策（同一 category + subject 再次记录 = 修订，旧记录保留）
python <PROJECT>/engine/build.py <PROJECT> decisions \
  --category style_selection --subject "视觉风格" --selected ink \
  --option "vibe|默认深蓝，连续使用易同质化" --option "ink|选中：东方书卷气质" \
  --reason "题材是历史人文，ink 更贴合且与上支片区分" --confidence 0.8 --stage proposal

python <PROJECT>/engine/build.py <PROJECT> decisions --list
```

建议至少记录：风格选择、引擎选择、关键镜头/动效方案、被否决的备选及原因。
`--list` 会附带审计提示：只记 1 个选项、理由空泛（如「best」「最佳」）、所有置信度都是 1.0。

## 6. 结构化自检（review）

7 项 rubric：`开场 / 手机可读 / 动作 / 变化 / 构图 / 贴合 brief / 声画同步`，每项 1–10 分。

```bash
# 记录第 1 轮（未达标 → revise）
python <PROJECT>/engine/build.py <PROJECT> review \
  --scores "开场=6,手机可读=8,动作=7,变化=8,构图=8,贴合 brief=8,声画同步=8" \
  --decision revise --issue "critical|03:12 新旧文字叠加|转场时上一句未退场|给上一句加 0.25s 提前退场|12.3"

# 修复后第 2 轮（pass）
python <PROJECT>/engine/build.py <PROJECT> review \
  --scores "开场=8,手机可读=8,动作=8,变化=8,构图=8,贴合 brief=8,声画同步=8" \
  --decision pass --summary "第二轮：文字叠加已修复"

python <PROJECT>/engine/build.py <PROJECT> review --show
```

规则：

- `pass` / `pass_with_warnings`：7 项全部 ≥8 分，且本轮没有 `critical`；
- `revise`：允许低分与 critical，但每个 critical 必须写修复建议；
- 严重度：`critical / suggestion / nitpick / investigation`；
- 每轮同时追加到 `qc/review_log.md`（人类可读）与 `qc/review.json`（机器可读）；
- 连续 3 轮仍 revise 会提示先收敛问题。

`finish.py` 默认只警告自检未通过；`finish --strict` 会在自检未通过或门禁未通过时以非零退出码结束。

## 7. 交付核验（finish + probe）

`finish.py` 拼接、混音后：

1. **响度归一化**：先测原始旁白/混音的综合响度；偏离 -14 LUFS 时用「静态增益 + 前视限幅（alimiter -1.5 dB）」迭代校准（最多 3 轮）后再编码 AAC，保证交付响度达标且不削波；已达标时保持原样；
2. 用 `ffmpeg -i` 解析成片规格，逐项核对：`1920x1080`、`contract.fps`、`h264`、`yuv420p`、`aac`、时长与时间轴误差 ≤0.8s；
3. 用 `ebur128` 测成片综合响度与真峰值（目标 -14 LUFS ±2.5、真峰值 ≤ -1 dBTP，超出给 warning）；`qc.py` 对原始旁白只查削波风险；
4. 从成片抽 4 帧生成 `review/final_check.jpg`；
5. 写 `qc/delivery_report.json`：交付路径、大小、SHA-256、规格核验明细、响度、自检状态、门禁状态、决策数、警告列表。

## 8. 静态故事板（board）

```bash
python <PROJECT>/engine/build.py <PROJECT> board
```

生成自包含、可离线双击打开的 `qc/board.html`（+ `qc/board.json`），展示：

- 片名 / 风格 / 引擎 / fps / 总时长 / 门禁分 / 自检状态 / 交付状态；
- 阶段状态轨（哪些阶段已跑、耗时、失败）；
- 5 维门禁条形图与违规/警告；
- 分镜卡片（镜头、时间范围、相机、motion/edits、逐句旁白与时间点、params 键）；
- 决策记录（选中项、备选与否决原因、理由、置信度、是否修订）；
- 自检 7 项分数、findings、轮次；
- 交付信息；
- 视觉证据（`qc_scenes.jpg`、转场图、`final_check.jpg`、方案预览图）；
- 最近事件。

`qc.py` 与 `finish.py` 结束时会自动刷新故事板。

## 9. 一键流程（all）

```bash
python <PROJECT>/engine/build.py <PROJECT> all
# 等价于：validate → audio/asr → [media] → [sound] → gates → qc → render/remotion → finish → board
```

可选参数：`--force`（强制重跑 audio / qc / render）、`--skip-gates`（跳过门禁，不推荐）、`--strict`（finish 严格校验自检与门禁）。

## 10. 新增脚本一览

| 脚本 | 作用 |
| --- | --- |
| `engine/catalog.py` | 从 JS 注册表探测 shots / motions / edits / styles |
| `engine/validate.py` | content.json 预检校验 |
| `engine/gates.py` | 5 维反同质化评分 + 时间轴一致性 |
| `engine/state.py` | 阶段状态、输入指纹、事件流 |
| `engine/decisions.py` | 追加式决策日志 + 审计 |
| `engine/review.py` | 结构化自检记录 |
| `engine/board.py` | 静态故事板 HTML/JSON |
| `engine/probe.py` | ffmpeg 输出解析、规格核验、响度、抽帧拼图 |
| `engine/version.py` | 框架版本号单一来源 |

测试：`python -m unittest discover -s tests`（46 个用例，仅依赖标准库）。
