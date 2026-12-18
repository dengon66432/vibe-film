# Changelog

## 2.3.0 - 制作治理：预检 · 门禁 · 状态指纹 · 决策 · 自检 · 交付核验 · 故事板

借鉴 OpenMontage 的「schema 校验 + 反幻灯片门禁 + checkpoint + decision_log + reviewer + Backlot」思路，
按 vibe-film 的轻量本地定位重写为纯标准库治理层，不引入服务端与外部依赖。

- **预检校验**：新增 `engine/validate.py` + `engine/catalog.py`，从 `shots.js / motion.js / edits.js / styles.js` 实时探测注册表 key，校验 contract、镜头、风格、动效/剪辑预设、锚点、媒体引用、参数范围；`scaffold.py` 创建工程前自动预检，有错误直接中止。
- **质量门禁**：新增 `engine/gates.py`，5 维反同质化评分（`shot_variety / motion_vitality / text_load / scene_rhythm / specificity`，加权 0–5 分，越低越好）+ 时间轴一致性校验（过期时间轴、空隙/重叠、句子越界）+ `targetSeconds` 偏差；硬违规直接 `ok=false`（含全片静止，可用 `contract.gates.allowStatic` 显式允许）；阈值可用 `contract.gates` 覆盖；`qc / render / remotion` 自动执行并在不通过时阻断。
- **阶段状态与输入指纹**：新增 `engine/state.py`，记录 `pipeline/state.json` 与追加式 `pipeline/events.jsonl`；`audio / qc` 输入未变自动跳过；分段渲染新增 `renders/segN.meta.json` 指纹，内容/时间轴/引擎 JS 变化时旧分段自动失效重渲；`remotion` 同样记录状态与指纹。
- **TTS 逐句指纹缓存**：`make_audio.py` 新增 `audio_lines/index.json`，按 `(文本, 音色, 语速)` 指纹复用；改哪句只重配哪句；旧工程无索引时先采纳现有 wav。
- **决策日志**：新增 `engine/decisions.py`，追加式 `pipeline/decisions.jsonl`，按 `(category, subject)` 识别修订，记录 `options_considered / reason / confidence`，附带审计提示（单选项、空泛理由、全 1.0 置信度）。
- **结构化自检**：新增 `engine/review.py`，7 项 rubric 打分 + 严重度分级 + critical 必须带修复建议；`pass` 要求全部 ≥8 分且无 critical；同步写 `qc/review.json` 与 `qc/review_log.md`。
- **交付核验**：新增 `engine/probe.py`；`finish.py` 重构为函数式，逐项核对分辨率/帧率/编码/像素格式/时长，`ebur128` 测响度与真峰值，抽 `review/final_check.jpg`，写 `qc/delivery_report.json`（含 SHA-256、自检/门禁状态、警告），支持 `--strict`。
- **交付响度归一化（真机实测发现）**：`probe.loudness_filter()` 对交付混音做「测量 → 静态增益 → 前视限幅 → 复测」迭代校准到 -14 LUFS；实测 edge-tts 原始旁白 -24.9 LUFS → 交付 -14.4 LUFS / -4.4 dBTP。`qc.py` 对原始旁白只查削波风险，不再误报响度偏低。
- **逐帧采集提速（真机实测发现）**：`render.frames()` 视频帧改用 JPEG(q95) 管道并显式 `scale=in_range=full:out_range=tv,format=yuv420p` 转回有限范围（否则会产出 yuvj420p）；1080p 实测由 ~1.14s/帧降到 ~0.27s/帧（约 4 倍），静帧与 `--det` 仍用 PNG 保证像素级一致；`VF_FRAME_QUALITY` 可调。
- **并行渲染健壮性（真机实测发现）**：`render_parallel.py` 默认并发改为 2 段；并发 Edge 过多导致页面加载超时时自动减半并发重试失败分段（实测本机 3+ 并发会卡在 `window.READY` 超时，2 段稳定）；`remotion.py` 同样记录状态与指纹。
- **Remotion 交付修复（真机实测发现）**：Remotion 默认 `color-space=default` 输出 `yuvj420p`，`remotion.py` 显式加 `--color-space bt709` 产出 `yuv420p(tv)`；Remotion raw 自带静音音轨，`finish.py` 改为显式 `-map 0:v:0 -map 1:a:0` 确保混入旁白，并对非 `yuv420p` 的 raw 自动转码（`scale=in_range=full:out_range=tv,format=yuv420p`）兜底。
- **阶段状态补全**：`validate.py` 与 `review.py` 也记录阶段状态，故事板阶段轨可完整反映预检与自检。
- **静态故事板**：新增 `engine/board.py`，生成可离线打开的 `qc/board.html` + `qc/board.json`（阶段轨、门禁条形图、分镜卡片、决策、自检、交付、视觉证据、事件）；`qc` / `finish` 自动刷新。
- **QC 增强**：`qc.py` 支持 `PROJECT` 参数与 `--force`，确定性结果写入报告布尔值（不再依赖 stdout），报告新增 `ok / failures / warnings / loudness / gates`，失败时退出码 1；`render.py --det` 返回结果并影响退出码。
- **构建入口**：`build.py` 新增 `validate / gates / review / decisions / board` 步骤并支持参数透传；`all` 顺序为 validate → audio/asr → [media] → [sound] → gates → qc → render/remotion → finish → board；子步骤失败时干净退出。
- **文档**：新增 `docs/GOVERNANCE.md`；更新 README、SKILL.md、ARCHITECTURE、PROJECT-STRUCTURE、CONTENT-SCHEMA、CRAFT-RULES、REMOTION-ENGINE、FRAMEWORK、CONTRIBUTING；修正 SKILL.md 中残留的个人绝对路径与写死 ffmpeg 路径描述。
- **测试**：新增 `tests/`（46 个 stdlib unittest 用例，覆盖校验、门禁、状态指纹、决策、自检、故事板、探针、TTS 缓存、分段指纹、QC 跳过）；`python -m unittest discover -s tests` 全部通过；并在真机完成 canvas 与 remotion 双引擎全链路实测（详见 `docs/GOVERNANCE.md` 与测试记录）。

## 2.2.0 - Remotion 双引擎 + shotcraft 镜头卡素材库

参考 video-shotcraft（Vincentwei1021，Apache-2.0）的 124 张镜头卡体系，把 Remotion 作为第二渲染引擎接入，Canvas 引擎保持不变。

- **双引擎**：`contract.engine` 选 `canvas`（默认）或 `remotion`；两者共用 content.json / TTS 时间轴 / finish.py 混音交付。`build.py all` 自动按 engine 分支。
- **Remotion 引擎**：最小工程模板 `assets/remotion/`（Remotion 4 + React 19）、桥接脚本 `engine/remotion.py`（content+timeline → vibe-props.json → `npx remotion render`）；用本机 Edge 作浏览器（`--browser-executable`），避免下载 113MB Chrome Headless Shell。
- **通用画面组件**：`VibeComposition.tsx` 实现按风格渐变背景、角标、blur-slide 文字入场（y/blur/opacity 三通道共用同一进度，中文按标点切段）、底部字幕。
- **素材库**：`vendor/video-shotcraft/` 拉取 34 张镜头卡 + 7 个 Remotion 组件（PageCam/ClipCard/DigitRoll/FlashCut/FlatPanel/VerticalTicker/Caption）+ 4 个无状态 helpers（含 mulberry32，与 U.rng 同算法）；`vendor/fetch_shotcraft.py` 可按需续拉。
- **文档**：新增 `REMOTION-ENGINE.md`、`SHOTCRAFT-CARDS.md`；SKILL.md/CONTENT-SCHEMA.md/README 增加双引擎与选卡规则。
- **验证**：最小工程全片渲染 5121 帧成功（85.35s），finish 混音输出 MP4；Canvas 引擎无回归。

## 2.1.0 - 反同质化升级

设计取向借鉴 xilo-opus-video 的「先规划确认、三方案预览、brief 复用、自检打分」，保留 vibe-film 自身的 contract 前置、固定镜头库、音频先行与确定性渲染。

- **视觉风格系统**：新增 `assets/styles.js` 注册表，六种风格（vibe/ink/terminal/ember/blueprint/editorial）；`contract.style` 一键切换配色、背景质感与字体；镜头库不写死颜色，从调色板取色。未声明 style 自动回退 vibe，旧工程零变化。
- **三方案预览选案**：新增 `engine/preview.py` + `build.py preview`，按 plans.json 渲染三套风格的关键帧或 3 秒小样，供 contract 阶段看图选案；预览只临时改 content.js，渲染后自动恢复。
- **可复用 brief.md**：新增 `docs/BRIEF-TEMPLATE.md`，用户定案后写结构化提示词，指导制作并支持换主题复用。
- **自检打分**：QC 自动生成 `qc/review_log.md` 模板；新增 `docs/CRAFT-RULES.md`，含 7 项 1–10 分 rubric、弹簧四档手感、反同质化清单、验收清单。
- **弹簧动效**：`motion.js` 新增 `springIn`/`springPop`，闭式解、无跨帧状态、`--det` 通过。
- **文档**：`SKILL.md` 升级为 v2.1 流程；`CONTENT-SCHEMA.md` 增加 style 与弹簧说明；新增 `STYLE-CATALOG.md`。
- **验证**：三风格渲染、弹簧动效、`--det` 确定性、QC 报告与 review_log 全部通过。

## 2.0.0

- 重构为内容驱动框架：`content.json` + 固定引擎 + 镜头库。
- 音频先行：TTS 真实时长锁定时间轴。
- 逐帧确定性渲染、分段并行续渲、自动 QC、MP4 交付。
- Phase 1：motion presets，运镜与动效语法化。
- Phase 2：editing grammar，分屏、画中画、匹配剪辑。
- Phase 3：media 层，口播视频抽帧与抠像。
- Phase 4：ASR 时间轴导入与程序化声音设计。
- 渐进式启用：高级功能默认关闭，基础用户只需填写内容。
