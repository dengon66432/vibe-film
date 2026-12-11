# Changelog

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
