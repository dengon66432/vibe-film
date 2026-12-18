# vibe-film · 内容驱动逐帧知识短片框架（v2.3）

只写 `content.json`，固定引擎负责画面、风格、动效、剪辑、口播媒体、音轨与 MP4 交付。
v2.1 加入**反同质化**：视觉风格注册表、三方案关键帧预览选案、可复用 `brief.md`、自检打分；
v2.2 加入**双引擎**：Canvas 逐帧引擎 + Remotion 引擎（含 video-shotcraft 镜头卡素材库）；
v2.3 加入**制作治理**：预检校验、质量门禁、阶段状态与输入指纹、决策日志、结构化自检、交付核验与静态故事板。

> 不是模板库，而是一套「contract 前置 → 三方案选案 → brief → 内容 → 时间轴 → 质量门禁 → 渲染 → 自动 QC → 交付核验 → 故事板」的生产结构。

## 核心特性

- **双渲染引擎**：`contract.engine` 选 `canvas`（确定性逐帧，默认）或 `remotion`
  （复杂 UI 动效/3D/真实页面/video-shotcraft 镜头卡）；共用内容、时间轴与 MP4 交付。
- **shotcraft 镜头卡素材库**：内置 34 张镜头卡 + 7 个 Remotion 组件 + 4 个无状态工具
  （来自 video-shotcraft，Apache-2.0），选卡规则与迁移方法见 `docs/SHOTCRAFT-CARDS.md`。
- **contract 前置**：任何视频请求先确认 contract，确认前不写画面、不生成音频、不渲染。
- **三方案预览选案**：contract 阶段给三套风格差异明显的候选，各出一张关键帧预览，用户看图选案——反同质化的核心一步。
- **视觉风格系统**：`contract.style` 一键切换配色/背景/字体，内置 `vibe` `ink` `terminal` `ember` `blueprint` `editorial` 六种风格，镜头库不写死颜色。
- **内容驱动**：标题、旁白、分镜、镜头参数都写在 `content.json`，引擎与镜头库不随题材改动。
- **音频先行**：TTS 或 ASR 的真实时长决定幕边界和字幕时间轴；逐句 TTS 带内容指纹缓存，改哪句只重配哪句。
- **确定性渲染**：画面是 `t` 的纯函数，`seek(t)` 可乱序调用，`--det` 校验字节一致。弹簧动效用闭式解，无跨帧状态。
- **1080p60 MP4**：逐帧 Playwright 截图 → ffmpeg H.264/yuv420p → AAC 混音 → faststart 交付。
- **渐进式高级能力**：`motion`（含弹簧）、`edits`（分屏/画中画/匹配剪辑）、`media`（口播抽帧抠像）、`asr`、`sound-plan`——默认全部关闭。
- **并行续渲（带指纹）**：默认 2 段并行，失败自动降级重试；分段渲染自动检查封装完整性；内容/时间轴/引擎 JS 变化时旧分段自动失效，输入未变则跳过；视频帧 JPEG(q95) 管道 + 显式 yuv420p 转换，实测比 PNG 快约 4 倍。
- **预检 + 质量门禁**：写错镜头/风格/动效/剪辑源在预检阶段就报错；5 维反同质化评分（镜头多样性、运动活力、文本负载、节奏、画面具体度）+ 时间轴一致性校验，不通过默认阻断渲染。
- **决策日志 + 结构化自检**：追加式 `pipeline/decisions.jsonl` 记录关键选择与备选；`review.py` 把 7 项 rubric 打分、严重度、修复建议落成可审计的 `qc/review.json` 与 `qc/review_log.md`。
- **交付核验 + 静态故事板**：`finish.py` 自动把响度归一化到 -14 LUFS，逐项核对分辨率/帧率/编码/像素格式/时长/响度并写 `qc/delivery_report.json`；`board.py` 生成可离线打开的制作故事板 `qc/board.html`。

## 快速开始

### 1. 环境

Python 3.10+：

```bash
pip install playwright pillow numpy imageio-ffmpeg edge-tts
```

浏览器优先用本机 Edge，找不到时用 Playwright 自带 Chromium。可用环境变量覆盖：

```bash
VF_FFMPEG=/path/to/ffmpeg
VF_EDGE=/path/to/msedge
```

### 2. 写内容 + 定风格

复制 `content.example.json`，只填 `contract` 和 `scenes`。风格见 [docs/STYLE-CATALOG.md](docs/STYLE-CATALOG.md)。

```json
{
  "contract": {
    "title": "片名",
    "voice": "zh-CN-YunxiNeural",
    "fps": 60,
    "style": "vibe",
    "deliverName": "成片.mp4"
  },
  "scenes": [ ... ]
}
```

### 3. 三方案预览选案（反同质化，推荐）

写 `plans.json`，给三套风格候选，渲染关键帧给用户选：

```bash
python <PROJECT>/engine/build.py <PROJECT> preview        # 三张关键帧
python <PROJECT>/engine/build.py <PROJECT> preview --clip  # 额外 3 秒小样
```

用户定案后写 `brief.md`（模板见 [docs/BRIEF-TEMPLATE.md](docs/BRIEF-TEMPLATE.md)），并把关键选择记入决策日志：

```bash
python <PROJECT>/engine/build.py <PROJECT> decisions --category style_selection --subject "视觉风格" \
  --selected ink --option "vibe|默认深蓝，连续使用易同质化" --option "ink|选中：东方书卷气质" \
  --reason "题材是历史人文，ink 更贴合且与上支片区分" --confidence 0.8 --stage proposal
```

### 4. 建工程与时间轴

```bash
python scaffold.py content.example.json ../my-film --audio
```

`scaffold.py` 会先跑预检校验；有结构性错误会直接中止。

### 5. 门禁、QC、渲染、交付

```bash
python ../my-film/engine/build.py ../my-film gates    # 质量门禁（5 维评分 + 时间轴一致性）
python ../my-film/engine/build.py ../my-film qc       # 看图 + 自检证据，至少迭代两轮
python ../my-film/engine/build.py ../my-film review --scores "开场=8,手机可读=8,动作=8,变化=8,构图=8,贴合 brief=8,声画同步=8" --decision pass
python ../my-film/engine/build.py ../my-film render
python ../my-film/engine/build.py ../my-film finish
python ../my-film/engine/build.py ../my-film board    # 静态故事板 qc/board.html
```

有把握时 `build.py ../my-film all` 一次跑完（validate → audio → gates → qc → render → finish → board）。

## 高级能力（按需启用）

只有 `content.json` 声明了对应字段，高级流程才运行：

| 字段 | 能力 | 参考 |
| --- | --- | --- |
| `contract.style` | 六种视觉风格 | `docs/STYLE-CATALOG.md` |
| `contract.targetSeconds` / `contract.gates` | 目标时长与门禁阈值覆盖 | `docs/GOVERNANCE.md` |
| `motion` | 运镜/动效预设（含弹簧 `springIn`/`springPop`） | `docs/CONTENT-SCHEMA.md` |
| `edits` | 分屏、画中画、匹配剪辑 | `content.advanced.example.json` |
| `media` | 口播视频抽帧与抠像 | `content.advanced.example.json` |
| `contract.timelineSource: "asr"` | ASR 转写驱动时间轴 | `docs/CONTENT-SCHEMA.md` |
| `contract.soundPlan` | 程序化音效混音 | `sound-plan.example.json` |

未声明时这些模块默认关闭，输出与初版一致；未声明 `style` 时回退 `vibe`，画面与 v2.0 一致。

## 文档

- [SKILL.md](SKILL.md) — 完整使用流程（contract 前置 → 选案 → brief → 制作 → 治理 → 验收）
- [制作治理](docs/GOVERNANCE.md) — 预检、质量门禁、状态指纹、决策日志、自检、交付核验、故事板
- [Remotion 双引擎](docs/REMOTION-ENGINE.md) — 引擎切换、桥接原理、Edge 渲染要点
- [Shotcraft 镜头卡](docs/SHOTCRAFT-CARDS.md) — 34 卡索引、组件清单、选卡与迁移规则
- [框架决策与迭代记录](docs/FRAMEWORK.md)
- [项目结构](docs/PROJECT-STRUCTURE.md)
- [内容规范](docs/CONTENT-SCHEMA.md)
- [风格目录](docs/STYLE-CATALOG.md)
- [镜头库目录](docs/SHOT-CATALOG.md)
- [制作与自检规则](docs/CRAFT-RULES.md)
- [brief 模板](docs/BRIEF-TEMPLATE.md)
- [贡献指南](CONTRIBUTING.md)

## 交付物

`finish.py` 输出 1920×1080、60fps、H.264 High/yuv420p + AAC 192k、faststart 的 MP4，不生成 WebM；
同时产出 `qc/delivery_report.json`（规格核验 + 哈希 + 响度 + 自检/门禁状态）与 `qc/board.html` 故事板。

## 测试

```bash
python -m unittest discover -s tests -v
```

## License

MIT
