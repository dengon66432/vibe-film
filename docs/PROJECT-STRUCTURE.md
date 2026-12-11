# Vibe Film v2 项目结构

## 一、框架模板（固定，不随题材改动）

路径：`D:/snote/output/vibe-film-framework/`

```text
vibe-film-framework/
├── scaffold.py                 # 用 content.json 创建新工程
├── content.example.json        # 内容配置示例（可复制改写）
├── assets/                     # 新工程复制这些文件
│   ├── index.html              # 固定 1920×1080 页面
│   ├── engine.js               # 固定引擎：调度/相机/转场/字幕/辉光/颗粒
│   ├── shots.js                # 镜头库：deviceHub / radialCards / route / hudWave / endCard
│   ├── motion.js               # Phase 1 动效语法：push / whip / dollyZoom / lightSweep ...
│   ├── edits.js                # Phase 2 剪辑语法：split / pip / matchCut
│   ├── media.js                # Phase 3 媒体清单占位
│   ├── utils.js                # 固定绘图原语：rng / 缓动 / 卡片 / 连线 / 粒子
│   └── engine/
│       ├── make_audio.py       # content.json → TTS → 时间轴 + 主音轨
│       ├── media.py            # Phase 3 口播视频抽帧与抠像
│       ├── asr.py              # Phase 4 ASR 转写导入时间轴
│       ├── mix_sound.py        # Phase 4 程序化音效混音
│       ├── build.py            # 一键入口：audio/media/asr/sound/qc/render/finish/all
│       ├── render.py           # 逐帧 seek → 截图 → ffmpeg（静帧/拼图/转场/det/clip）
│       ├── render_parallel.py  # 分段并行渲染 + 断点续渲 + 拼接
│       ├── finish.py           # 拼接 raw.mp4 + 混入旁白 → 交付 MP4
│       └── qc.py               # 确定性 + 代表帧 + 转场 + 音轨电平 + 报告
└── docs/
    ├── FRAMEWORK.md            # 与 GitHub Vibe Motion 的对照和优化决策
    ├── CONTENT-SCHEMA.md       # content.json 编写规范
    ├── SHOT-CATALOG.md         # 镜头库目录与新增镜头约定
    └── PROJECT-STRUCTURE.md    # 本文件
```

## 二、生成的工程（每部片一个目录）

示例：`D:/snote/output/vf2_test/`

```text
vf2_test/
├── content.json                # ★ 唯一需要人工编辑的内容文件
├── content.js                  # 由 content.json 生成，浏览器直接读取
├── timings.js                  # 由 TTS 真实时长生成的字幕/旁白时间轴
├── timeline.json               # 同上，供 Python 脚本读取
├── index.html                  # 固定页面
├── engine.js                   # 固定引擎
├── shots.js                    # 固定镜头库
├── motion.js                   # 固定动效语法注册表（可选启用）
├── edits.js                    # 固定剪辑语法注册表（可选启用）
├── media.js                    # 媒体清单（可选启用）
├── utils.js                    # 固定绘图原语
├── audio_lines/                # 逐句 TTS 缓存（可复用，改读音时局部重配）
│   ├── 00_00.mp3 / 00_00.wav
│   └── ...
├── audio/
│   └── narration.wav           # 48kHz 单声道主音轨
├── engine/                     # 与框架 assets/engine 一致
├── review/                     # QC 视觉证据
│   ├── qc_scenes.jpg           # 代表帧拼图
│   ├── qc_transition_*.jpg     # 转场检查
│   ├── s_*.png                 # 原尺寸静帧
│   └── final_check.jpg         # 成片抽帧
├── qc/
│   └── report.json             # 自动质检报告
├── renders/
│   ├── seg0.mp4 ~ seg3.mp4     # 并行分段
│   ├── concat.txt              # 拼接清单
│   ├── raw.mp4                 # 无声全片
│   ├── final.mp4               # 工程内成品
│   └── smoke.mp4               # 短试渲（调试用）
└── 上级目录/
    └── 嵌入式职业方向入门_v2.mp4   # 最终交付物
```

## 三、数据流

```text
content.json
   │  make_audio.py
   ├── audio_lines/*.wav  ──► audio/narration.wav
   ├── timings.js         ──► 浏览器：字幕与幕边界
   └── content.js         ──► 浏览器：标题/旁白/镜头参数
                │
                ▼
      engine.js + shots.js + utils.js
                │  render_parallel.py（逐帧 seek(t)）
                ▼
        renders/seg*.mp4 ──► renders/raw.mp4
                │  finish.py（混入 narration.wav）
                ▼
           交付 MP4
```

## 四、职责边界

| 文件 | 谁改 | 作用 |
| --- | --- | --- |
| `content.json` | 我们 | 讲什么、分几幕、每幕用什么镜头、镜头参数 |
| `content.js` / `timings.js` | 脚本生成 | 浏览器读取的内容与时间轴 |
| `engine.js` | 不改 | 固定渲染调度与通用后处理 |
| `shots.js` | 新增镜头时才改 | 可复用镜头库 |
| `utils.js` | 不改 | 固定绘图原语 |
| `engine/*.py` | 不改 | 音频、渲染、拼接、QC、构建 |

## 五、常用命令

```bash
# 新工程
python vibe-film-framework/scaffold.py <content.json> <PROJECT> --audio

# 生成音频/时间轴
python <PROJECT>/engine/build.py <PROJECT> audio

# 可选：口播视频抽帧、ASR 时间轴、声音设计
python <PROJECT>/engine/build.py <PROJECT> media
python <PROJECT>/engine/build.py <PROJECT> asr
python <PROJECT>/engine/build.py <PROJECT> sound

# 自动质检（确定性 + 静帧 + 转场 + 音轨）
python <PROJECT>/engine/build.py <PROJECT> qc

# 并行渲染全片（可续渲）
python <PROJECT>/engine/build.py <PROJECT> render

# 合成交付
python <PROJECT>/engine/build.py <PROJECT> finish
```
