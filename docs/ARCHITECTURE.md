# 架构设计

## 1. 定位

vibe-film 是「内容驱动、逐帧确定性渲染」的知识短片生产框架。

它把视频制作拆成四段：

1. **内容层**：作者只写 `content.json`，描述讲什么、分几幕、用什么镜头。
2. **时间层**：TTS 或 ASR 的真实时长锁定每句/每幕边界，生成 `timings.js`。
3. **渲染层**：固定引擎把 `(content, timings, t)` 变成一帧图像，再批量编码为 MP4。
4. **治理层**（v2.3）：预检校验、质量门禁、阶段状态与输入指纹、决策日志、结构化自检、交付核验与静态故事板——全部从工程文件派生，不引入服务端，不改变默认画面。

核心目标是：新增视频不改引擎；新增能力不破坏旧工程；每一步质量要求都可执行、可留痕、可复核。

## 2. 系统上下文

```text
content.json ──validate──► 预检（结构 / 注册表 / 锚点）
       │
       ├──make_audio/asr──► audio/narration.wav + timeline.json
       │        │                │
       │        │                ├──gates──► qc/gates.json（5 维评分 + 时间轴一致性）
       │        │                │
       ├──content.js──────────┐  │
       └──timings.js──────────┤  │
                              ▼  ▼
                 index.html + engine.js
                 utils/shots/motion/edits/media
                              │
                       qc.py ─┼─► review/*.jpg + qc/report.json ──► qc/board.html
                              │
                      render.py seek(t)
                              │
                  分段 PNG 管道 → ffmpeg（带 segN.meta.json 指纹）
                              │
                  raw.mp4 + final_mix.wav
                              │
                   finish.py ─┴─► 交付 MP4 + qc/delivery_report.json + final_check.jpg
                                          │
                    pipeline/state.json / decisions.jsonl / events.jsonl ──► board.py
```

## 3. 分层职责

| 层 | 模块 | 职责 |
| --- | --- | --- |
| 内容 | `content.json` | contract、scenes、lines、可选高级字段与门禁阈值 |
| 校验 | `engine/validate.py` + `catalog.py` | 预检 content.json；从 JS 注册表探测 shots/motions/edits/styles |
| 时间 | `make_audio.py` / `asr.py` | TTS（逐句指纹缓存）或 ASR 时长 → 帧精确时间轴 |
| 治理 | `engine/gates.py` | 5 维反同质化评分 + 时间轴一致性 + targetSeconds |
| 状态 | `engine/state.py` | 阶段 checkpoint、输入指纹、事件流 |
| 审计 | `engine/decisions.py` | 追加式决策日志与审计提示 |
| 评审 | `engine/review.py` | 结构化自检（rubric / 严重度 / 修复建议 / 轮次） |
| 探针 | `engine/probe.py` | ffmpeg 输出解析、规格核验、响度、成片抽帧拼图 |
| 报告 | `engine/board.py` | 静态故事板 `qc/board.html` + `qc/board.json` |
| 绘图 | `utils.js` | 固定种子、缓动、卡片、连线、粒子、芯片等原语 |
| 镜头 | `shots.js` | 可复用场景模板，只画世界坐标内容 |
| 动效 | `motion.js` | 命名运镜/视觉预设，camera / overlay 两类 |
| 剪辑 | `edits.js` | 分屏、画中画、匹配剪辑，多图层与转场 |
| 媒体 | `media.py` / `media.js` | 口播视频抽帧、抠像、预加载、媒体层渲染 |
| 引擎 | `engine.js` | 调度、相机、合成层级、字幕、辉光、颗粒、确定性出帧 |
| 渲染 | `render.py` / `render_parallel.py` / `remotion.py` | 逐帧截图、静帧/拼图/转场/自检、带指纹分段续渲、Remotion 桥接 |
| 声音 | `mix_sound.py` | 程序化音效与旁白混音 |
| 交付 | `finish.py` | 拼接、混音、规格核验、交付报告、成片抽帧 |
| QC | `qc.py` | 确定性、代表帧、转场、音轨电平/响度、门禁汇总、报告 |
| 入口 | `build.py` | 一键串联与参数透传 |

## 4. 核心不变量

1. **画面是 `t` 的纯函数**：`seek(t)` 可乱序调用，不依赖上一帧。
2. **无跨帧状态**：旋转 `rotation = t * k`，不写 `+=`。
3. **无未固定随机**：只用 `rng(seed)`；`--det` 乱序重截字节一致。
4. **时间轴唯一**：TTS/ASR 生成的时间轴是字幕、画面高亮、剪辑触发的唯一来源；时间轴与 content 不一致时门禁直接失败。
5. **推镜对数插值**：`scale = exp(lerp(ln(s0), ln(s1), k))`，避免先平移后猛冲。
6. **默认最小**：不声明高级字段时，模块不加载、不改变画面。
7. **只交付 MP4**：H.264/yuv420p + AAC + faststart。
8. **输入指纹决定缓存**：音频、QC、分段渲染、交付报告都按输入指纹判断复用；内容、时间轴或引擎 JS 任一变化，旧产物自动失效（v2.3）。
9. **门禁默认阻断**：校验失败、时间轴过期、全片静止或评分 fail 时，渲染与交付流程默认中止；要跳过必须显式 `--skip-gates`（v2.3）。

## 5. 渲染管线

### 5.1 单帧流程

```text
seek(t)
  → 定位 sceneIdx(t)
  → renderScene(bufA, idx, t)
      → drawBg
      → renderLayer(base)
          → camera + camera motions
          → shot(g,t,api)
          → overlay motions
      → 若存在 layout edit：
          → renderLayer(secondary) 或 renderMediaLayer
          → edits.compose（分屏/画中画）
      → HUD
  → 若处于转场窗口：
      → 默认交叉溶解 或 matchCut.compose
  → bloom
  → 字幕区渐变 + 字幕
  → grain
  → 片尾淡出
```

### 5.2 全片流程

```text
content.json
  → validate（预检）
  → audio/asr → timings.js + narration.wav（逐句指纹缓存）
  → media（可选）→ PNG 帧序列 + media.js
  → sound（可选）→ final_mix.wav
  → gates → qc/gates.json（评分 + 时间轴一致性）
  → qc → 静帧/拼图/转场/响度/门禁 → qc/report.json + qc/board.html
  → review（人工/Agent 看图打分）→ qc/review.json + qc/review_log.md
  → render_parallel（带指纹分段续渲）→ seg0..N → raw.mp4
  → finish → final.mp4 + 交付 MP4 + qc/delivery_report.json + review/final_check.jpg
  → board → qc/board.html
```

`build.py PROJECT all` 按上述顺序执行；任何一步失败立即停止并保留已完成阶段的指纹，重跑时自动续跑。

## 6. 质量治理层（v2.3）

治理层全部只依赖 Python 标准库，产物都在工程内，可离线复核：

- **预检**：`validate.py` 校验 contract 字段类型/范围、`shot` 必须是 `shots.js` 注册项、`motion/edits` 预设与 `line/at` 锚点、`media` 引用、`deliverName` 只允许 `.mp4` 文件名。`scaffold.py` 建工程前先跑预检。
- **门禁**：`gates.py` 5 个维度（`shot_variety / motion_vitality / text_load / scene_rhythm / specificity`）加权 0–5 分，越低越好；`<2.0 strong / <3.0 acceptable / <4.0 revise / >=4.0 fail`。时间轴过期、空隙/重叠、句子越界、`targetSeconds` 偏差 >15%、全片静止（除非 `contract.gates.allowStatic`）都是硬违规。
- **状态与指纹**：`state.py` 把阶段结果写到 `pipeline/state.json`，事件追加到 `pipeline/events.jsonl`。`audio` 输入未变则跳过；`qc` 输入未变则跳过（`--force` 覆盖）；`renders/segN.meta.json` 记录每段输入指纹与边界，旧分段在内容变化后自动失效；TTS 逐句指纹存 `audio_lines/index.json`。
- **决策日志**：`decisions.py` 追加写 `pipeline/decisions.jsonl`，身份为 `(category, subject)`，重复记录即修订并保留历史；审计提示覆盖单选项、空泛理由、全 1.0 置信度。
- **自检协议**：`review.py` 记录 7 项 rubric 分数、`critical/suggestion/nitpick/investigation` findings 与修复建议；`pass / pass_with_warnings` 要求全部 ≥8 分且无 critical；同步输出 `qc/review.json` 与 `qc/review_log.md`。
- **交付核验**：`finish.py` 用 `probe.py` 核对 1920×1080、`contract.fps`、h264、yuv420p、aac、时长误差 ≤0.8s，`ebur128` 测响度/真峰值，写 `qc/delivery_report.json`；`--strict` 时自检/门禁未通过即非零退出。
- **故事板**：`board.py` 从 content / timeline / gates / report / review / delivery / state / decisions / events / 证据图片派生出自包含的 `qc/board.html`，双击即可离线查看。

完整阈值、命令与示例见 `docs/GOVERNANCE.md`。

## 7. 渐进式能力设计

高级能力全部是**声明式开启**：

- `motion`：每幕 `motion: [{preset, line|at, duration, ...}]`
- `edits`：每幕 `edits: [{preset, line|at, duration, source, ...}]`
- `media`：顶层 `media: [{id, src, at, duration, mask, ...}]`
- ASR：`contract.timelineSource: "asr"` + `asr/transcript.json`
- 声音：`contract.soundPlan` + `sound-plan.json`
- 门禁：`contract.targetSeconds` / `contract.gates`（阈值覆盖）

引擎通过字段存在与否决定是否加载对应模块。新用户只需写 `contract + scenes`。

## 8. 扩展点

### 新增镜头

在 `shots.js` 的 `SHOTS` 注册新 key。镜头函数签名：

```js
function(g, t, api) { /* 只画世界坐标内容 */ }
```

`api` 提供 `s / params / li / v / t / U / C / FPS / shot`。
相机、HUD、字幕、转场由引擎负责，不在镜头里写。
`catalog.py` 会自动探测到新 key，`validate.py` 无需改 Python 名单。

### 新增动效

在 `motion.js` 的 `MOTIONS` 注册：

```js
M.foo = { kind: 'camera' | 'overlay', apply: function(g,t,api,p) {} }
```

### 新增剪辑

在 `edits.js` 的 `EDITS` 注册：

```js
E.foo = { kind: 'layout' | 'transition', compose: function(...) {} }
```

layout 接收 base / secondary 两个画布；transition 接收 from / to 两个画布和进度 k。

### 新增媒体源

媒体由 `media.py` 预处理为带 alpha 的 PNG 序列；浏览器只按帧号取图。
新增媒体效果时，不改 `seek(t)` 的确定性约束。

### 新增治理规则

- 阈值：优先让用户在 `contract.gates` 覆盖；默认值集中在 `gates.py` 的 `DEFAULTS`。
- 新检查：在 `gates.py` 增加维度或硬违规，并在 `tests/test_gates.py` 补用例。
- 新报告字段：写进 `qc/report.json` / `qc/delivery_report.json`，`board.py` 会自动读取展示。

## 9. 性能与确定性

- 分段并行渲染默认 2 段（并发 Edge 过多时自动减半并发重试）；每段完成检查 moov 原子与 `segN.meta.json` 指纹，坏段/过期段自动重渲。
- 视频帧用 JPEG(q95) 走管道（比 PNG 快约 4 倍，实测 ~0.27s/帧 vs ~1.14s/帧），并显式 `scale=in_range=full:out_range=tv,format=yuv420p` 转回有限范围；静帧与 `--det` 仍用 PNG 保证像素级一致。
- 纹理/颗粒/媒体帧只预生成一次，避免每帧重算。
- 粒子位置由固定种子与索引直接计算。
- 媒体帧数由 `duration * fps` 决定，建议单段口播控制在 10 秒内。
- 渲染耗时与帧数线性相关；90 秒片约 5400 帧。
- 治理层全部是纯 Python 文件读写与少量 ffmpeg 探测，耗时在秒级，不进入逐帧路径。

## 10. 可移植性

外部工具路径按以下顺序解析：

1. 环境变量 `VF_FFMPEG` / `VF_EDGE`
2. `imageio_ffmpeg.get_ffmpeg_exe()`
3. 系统 PATH 中的 `ffmpeg`
4. 常见 Edge 安装路径
5. 回退到 Playwright 自带 Chromium

代码中不写死个人绝对路径；`scaffold.py` 与 `build.py` 全部使用相对/传入路径。

## 11. 兼容与版本

- v2 框架：内容驱动，固定引擎 + 镜头库。
- v2.1：风格注册表、三方案预览、brief、自检 rubric。
- v2.2：Remotion 第二引擎 + video-shotcraft 素材库。
- v2.3：制作治理层（validate / gates / state / decisions / review / board / probe）。
- Phase 1-4 是可选增强，不影响基础工程。
- 旧版 `film.js` 单文件工程不在本仓库支持范围内。
