# Vibe Film v2.3 项目结构

## 一、框架模板（固定，不随题材改动）

路径：本仓库根目录（`vibe-film/`）

```text
vibe-film/
├── scaffold.py                 # 用 content.json 创建新工程（先跑预检校验）
├── content.example.json        # 内容配置示例（可复制改写）
├── content.advanced.example.json
├── sound-plan.example.json
├── tests/                      # 治理层单元测试（python -m unittest discover -s tests）
├── assets/                     # 新工程复制这些文件
│   ├── index.html              # 固定 1920×1080 页面
│   ├── engine.js               # 固定引擎：调度/相机/转场/字幕/辉光/颗粒
│   ├── shots.js                # 镜头库：deviceHub / radialCards / route / hudWave / endCard
│   ├── motion.js               # Phase 1 动效语法：push / whip / dollyZoom / lightSweep / springIn ...
│   ├── edits.js                # Phase 2 剪辑语法：split / pip / matchCut
│   ├── media.js                # Phase 3 媒体清单占位
│   ├── styles.js               # 六种视觉风格注册表
│   ├── utils.js                # 固定绘图原语：rng / 缓动 / 卡片 / 连线 / 粒子
│   ├── remotion/               # Remotion 最小工程模板（v2.2）
│   └── engine/
│       ├── version.py          # 框架版本号
│       ├── catalog.py          # 从 JS 注册表探测 shots/motions/edits/styles
│       ├── validate.py         # 预检校验（v2.3）
│       ├── gates.py            # 5 维质量门禁 + 时间轴一致性（v2.3）
│       ├── state.py            # 阶段状态 / 输入指纹 / 事件流（v2.3）
│       ├── decisions.py        # 追加式决策日志（v2.3）
│       ├── review.py           # 结构化自检（v2.3）
│       ├── board.py            # 静态故事板（v2.3）
│       ├── probe.py            # ffmpeg 解析 / 规格核验 / 响度 / 抽帧（v2.3）
│       ├── paths.py            # 可移植的 ffmpeg / Edge 路径解析
│       ├── make_audio.py       # content.json → TTS（逐句指纹）→ 时间轴 + 主音轨
│       ├── media.py            # Phase 3 口播视频抽帧与抠像
│       ├── asr.py              # Phase 4 ASR 转写导入时间轴
│       ├── mix_sound.py        # Phase 4 程序化音效混音
│       ├── preview.py          # 三方案预览（v2.1）
│       ├── build.py            # 一键入口：validate/gates/review/decisions/board/audio/media/asr/sound/qc/preview/render/remotion/finish/all
│       ├── render.py           # 逐帧 seek → 截图 → ffmpeg（静帧/拼图/转场/det/clip）
│       ├── render_parallel.py  # 带指纹分段并行渲染 + 断点续渲 + 拼接
│       ├── remotion.py         # Remotion 第二引擎桥接
│       ├── qc.py               # 确定性 + 代表帧 + 转场 + 响度 + 门禁 + 报告
│       └── finish.py           # 拼接 raw.mp4 + 混音 + 规格核验 + 交付报告
├── vendor/video-shotcraft/     # 34 张镜头卡 + 7 个 Remotion 组件 + 4 个 helpers（Apache-2.0）
└── docs/
    ├── GOVERNANCE.md           # 制作治理完整说明（v2.3）
    ├── FRAMEWORK.md            # 与 GitHub Vibe Motion 的对照和优化决策
    ├── ARCHITECTURE.md         # 架构设计
    ├── CONTENT-SCHEMA.md       # content.json 编写规范
    ├── STYLE-CATALOG.md        # 风格目录
    ├── SHOT-CATALOG.md         # 镜头库目录与新增镜头约定
    ├── SHOTCRAFT-CARDS.md      # shotcraft 镜头卡索引与选卡规则
    ├── REMOTION-ENGINE.md      # Remotion 双引擎
    ├── CRAFT-RULES.md          # 制作与自检规则
    ├── BRIEF-TEMPLATE.md       # brief.md 模板
    └── PROJECT-STRUCTURE.md    # 本文件
```

## 二、生成的工程（每部片一个目录）

示例：`../my-film/`

```text
my-film/
├── content.json                # ★ 唯一需要人工编辑的内容文件
├── content.js                  # 由 content.json 生成，浏览器直接读取
├── timings.js                  # 由 TTS 真实时长生成的字幕/旁白时间轴
├── timeline.json               # 同上，供 Python 脚本读取
├── brief.md                    # 确认后的可复用提示词（可选）
├── plans.json / previews/      # 三方案与预览图（可选）
├── index.html                  # 固定页面
├── engine.js                   # 固定引擎
├── shots.js                    # 固定镜头库
├── motion.js                   # 固定动效语法注册表（可选启用）
├── edits.js                    # 固定剪辑语法注册表（可选启用）
├── media.js                    # 媒体清单（可选启用）
├── styles.js                   # 风格注册表
├── utils.js                    # 固定绘图原语
├── remotion/                   # Remotion 工程（engine=remotion 时使用）
├── audio_lines/                # 逐句 TTS 缓存
│   ├── 00_00.mp3 / 00_00.wav
│   └── index.json              # 逐句指纹索引（文本/音色/语速）
├── audio/
│   └── narration.wav           # 48kHz 单声道主音轨（可选 final_mix.wav）
├── engine/                     # 与框架 assets/engine 一致
├── pipeline/                   # 治理层状态（v2.3）
│   ├── state.json              # 阶段 checkpoint / 输入指纹 / 耗时
│   ├── decisions.jsonl         # 追加式决策日志
│   └── events.jsonl            # 追加式事件流
├── review/                     # QC 视觉证据
│   ├── qc_scenes.jpg           # 代表帧拼图
│   ├── qc_transition_*.jpg     # 转场检查
│   ├── s_*.png                 # 原尺寸静帧
│   └── final_check.jpg         # 成片抽帧（finish 生成）
├── qc/
│   ├── gates.json              # 质量门禁报告（v2.3）
│   ├── report.json             # 自动质检报告
│   ├── review.json             # 结构化自检记录（v2.3）
│   ├── review_log.md           # 人类可读自检记录
│   ├── delivery_report.json    # 交付核验报告（v2.3）
│   ├── board.html              # 静态故事板（v2.3，可离线打开）
│   └── board.json              # 故事板数据
├── renders/
│   ├── seg0.mp4 ~ seg3.mp4     # 并行分段
│   ├── segN.meta.json          # 分段指纹（v2.3）
│   ├── concat.txt              # 拼接清单
│   ├── raw.mp4                 # 无声全片
│   ├── raw.meta.json           # 全片指纹
│   └── final.mp4               # 工程内成品
└── 上级目录/
    └── 交付名.mp4               # 最终交付物（contract.deliverName）
```

## 三、数据流

```text
content.json
   │  validate.py（预检）
   │  make_audio.py（逐句指纹缓存）
   ├── audio_lines/*.wav + index.json ──► audio/narration.wav
   ├── timings.js         ──► 浏览器：字幕与幕边界
   └── content.js         ──► 浏览器：标题/旁白/镜头参数
                │
                ▼
      engine.js + shots.js + utils.js
                │  gates.py（评分 + 时间轴一致性）
                │  qc.py（确定性/静帧/转场/响度）
                │  review.py（自检打分）
                │  render_parallel.py（逐帧 seek(t)，带分段指纹）
                ▼
        renders/seg*.mp4 ──► renders/raw.mp4
                │  finish.py（混音 + 规格核验 + 交付报告）
                ▼
           交付 MP4 + qc/delivery_report.json
                │  board.py（静态故事板）
                ▼
            qc/board.html
```

## 四、职责边界

| 文件 | 谁改 | 作用 |
| --- | --- | --- |
| `content.json` | 我们 | 讲什么、分几幕、每幕用什么镜头、镜头参数、门禁阈值 |
| `content.js` / `timings.js` | 脚本生成 | 浏览器读取的内容与时间轴 |
| `engine.js` | 不改 | 固定渲染调度与通用后处理 |
| `shots.js` | 新增镜头时才改 | 可复用镜头库 |
| `utils.js` | 不改 | 固定绘图原语 |
| `engine/*.py` | 不改 | 校验、治理、音频、渲染、拼接、QC、交付、构建 |
| `pipeline/*` / `qc/*` / `review/*` | 脚本生成 | 状态、审计、证据与报告 |

## 五、常用命令

```bash
# 新工程（创建前自动预检）
python scaffold.py <content.json> <PROJECT> --audio

# 预检 / 门禁
python <PROJECT>/engine/build.py <PROJECT> validate
python <PROJECT>/engine/build.py <PROJECT> gates

# 生成音频/时间轴（逐句指纹缓存）
python <PROJECT>/engine/build.py <PROJECT> audio

# 可选：口播视频抽帧、ASR 时间轴、声音设计
python <PROJECT>/engine/build.py <PROJECT> media
python <PROJECT>/engine/build.py <PROJECT> asr
python <PROJECT>/engine/build.py <PROJECT> sound

# 自动质检（确定性 + 静帧 + 转场 + 响度 + 门禁）
python <PROJECT>/engine/build.py <PROJECT> qc

# 记录决策与自检
python <PROJECT>/engine/build.py <PROJECT> decisions --list
python <PROJECT>/engine/build.py <PROJECT> review --scores "开场=8,..." --decision pass

# 并行渲染全片（先跑 gates；带指纹续渲）
python <PROJECT>/engine/build.py <PROJECT> render

# 合成交付（规格核验 + 交付报告）
python <PROJECT>/engine/build.py <PROJECT> finish

# 静态故事板
python <PROJECT>/engine/build.py <PROJECT> board

# 测试治理层
python -m unittest discover -s tests
```
