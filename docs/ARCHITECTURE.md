# 架构设计

## 1. 定位

vibe-film 是「内容驱动、逐帧确定性渲染」的知识短片生产框架。

它把视频制作拆成三段：

1. **内容层**：作者只写 `content.json`，描述讲什么、分几幕、用什么镜头。
2. **时间层**：TTS 或 ASR 的真实时长锁定每句/每幕边界，生成 `timings.js`。
3. **渲染层**：固定引擎把 `(content, timings, t)` 变成一帧图像，再批量编码为 MP4。

核心目标是：新增视频不改引擎；新增能力不破坏旧工程。

## 2. 系统上下文

```text
content.json ──make_audio/asr──► audio/narration.wav
       │                              │
       ├──content.js──────────────┐   │
       └──timings.js/timeline.json┤   │
                                  ▼   ▼
                     index.html + engine.js
                     utils/shots/motion/edits/media
                                  │
                          render.py seek(t)
                                  │
                      分段 PNG 管道 → ffmpeg
                                  │
                      raw.mp4 + final_mix.wav
                                  │
                            finish.py → MP4
```

## 3. 分层职责

| 层 | 模块 | 职责 |
| --- | --- | --- |
| 内容 | `content.json` | contract、scenes、lines、可选高级字段 |
| 时间 | `make_audio.py` / `asr.py` | TTS 或 ASR 时长 → 帧精确时间轴 |
| 绘图 | `utils.js` | 固定种子、缓动、卡片、连线、粒子、芯片等原语 |
| 镜头 | `shots.js` | 可复用场景模板，只画世界坐标内容 |
| 动效 | `motion.js` | 命名运镜/视觉预设，camera / overlay 两类 |
| 剪辑 | `edits.js` | 分屏、画中画、匹配剪辑，多图层与转场 |
| 媒体 | `media.py` / `media.js` | 口播视频抽帧、抠像、预加载、媒体层渲染 |
| 引擎 | `engine.js` | 调度、相机、合成层级、字幕、辉光、颗粒、确定性出帧 |
| 渲染 | `render.py` / `render_parallel.py` | 逐帧截图、静帧/拼图/转场/自检、分段续渲 |
| 声音 | `mix_sound.py` | 程序化音效与旁白混音 |
| 交付 | `finish.py` | 拼接、混音、规格检查、交付 MP4 |
| QC | `qc.py` | 确定性、代表帧、转场、音轨、报告 |

## 4. 核心不变量

1. **画面是 `t` 的纯函数**：`seek(t)` 可乱序调用，不依赖上一帧。
2. **无跨帧状态**：旋转 `rotation = t * k`，不写 `+=`。
3. **无未固定随机**：只用 `rng(seed)`；`--det` 乱序重截字节一致。
4. **时间轴唯一**：TTS/ASR 生成的时间轴是字幕、画面高亮、剪辑触发的唯一来源。
5. **推镜对数插值**：`scale = exp(lerp(ln(s0), ln(s1), k))`，避免先平移后猛冲。
6. **默认最小**：不声明高级字段时，模块不加载、不改变画面。
7. **只交付 MP4**：H.264/yuv420p + AAC + faststart。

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
  → audio/asr → timings.js + narration.wav
  → media（可选）→ PNG 帧序列 + media.js
  → sound（可选）→ final_mix.wav
  → qc → 静帧/拼图/转场/报告
  → render_parallel → seg0..N → raw.mp4
  → finish → final.mp4 + 交付 MP4
```

## 6. 渐进式能力设计

高级能力全部是**声明式开启**：

- `motion`：每幕 `motion: [{preset, line|at, duration, ...}]`
- `edits`：每幕 `edits: [{preset, line|at, duration, source, ...}]`
- `media`：顶层 `media: [{id, src, at, duration, mask, ...}]`
- ASR：`contract.timelineSource: "asr"` + `asr/transcript.json`
- 声音：`contract.soundPlan` + `sound-plan.json`

引擎通过字段存在与否决定是否加载对应模块。新用户只需写 `contract + scenes`。

## 7. 扩展点

### 新增镜头

在 `shots.js` 的 `SHOTS` 注册新 key。镜头函数签名：

```js
function(g, t, api) { /* 只画世界坐标内容 */ }
```

`api` 提供 `s / params / li / v / t / U / C / FPS / shot`。
相机、HUD、字幕、转场由引擎负责，不在镜头里写。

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

## 8. 性能与确定性

- 分段并行渲染默认 4 段；每段完成检查 moov 原子，坏段自动重渲。
- 纹理/颗粒/媒体帧只预生成一次，避免每帧重算。
- 粒子位置由固定种子与索引直接计算。
- 媒体帧数由 `duration * fps` 决定，建议单段口播控制在 10 秒内。
- 渲染耗时与帧数线性相关；90 秒片约 5000 帧。

## 9. 可移植性

外部工具路径按以下顺序解析：

1. 环境变量 `VF_FFMPEG` / `VF_EDGE`
2. `imageio_ffmpeg.get_ffmpeg_exe()`
3. 系统 PATH 中的 `ffmpeg`
4. 常见 Edge 安装路径
5. 回退到 Playwright 自带 Chromium

代码中不写死个人绝对路径。

## 10. 兼容与版本

- v2 框架：内容驱动，固定引擎 + 镜头库。
- Phase 1-4 是可选增强，不影响基础工程。
- 旧版 `film.js` 单文件工程不在本仓库支持范围内。
