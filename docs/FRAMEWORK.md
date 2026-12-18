# Vibe Film 快速生产框架（v2）

## 1. 为什么要改

我们把 GitHub 上 Vibe Motion 组织与社区的实践，同自己刚做完的《嵌入式职业方向入门》流程做了对照。结论不是换技术栈，而是**换结构**：把「每部片重写一套画面代码」变成「内容配置 + 固定引擎 + 镜头库」。

### 1.1 GitHub 学到的关键做法

| 来源 | 做法 | 对我们的启示 |
| --- | --- | --- |
| `vibe-motion` 组织 README | vibe motion 是创作方式，不是某个库；推荐直接用 HTML + Canvas 做画面，先找动效参考，再用 `sound` skill 找音效 | 不必引入 Remotion/HyperFrames；保留我们的 Canvas 逐帧管线即可 |
| `remotion-code-motion-explainer` | 先建立 production contract；把脚本拆成 clause-level beats，记录输入状态/动作/可见变化/落定状态；输出 `choreography-plan.json`；镜头库先检索再新建；把可编辑组件和 QC 证据作为交付物 | 分镜应该是**数据**，不是写死在函数里；镜头要可复用、可参数化；QC 要留证据 |
| `chao-remotion` | 音频先行：TTS/录音按真实解码时长回写时间轴，锁定帧精确主音轨；逐章预览确认后再推进；专名读音单独修正 | 我们先写 film.js 再生成 TTS，导致画面时间轴与旁白反复对齐；应反过来 |
| `auto-motion` | SRT → 语义拆镜 → 每镜独立目录 → 校验规格 → 拼接；失败镜头单独排查与重渲 | 分段渲染 + 失败段重试是正确方向；必须有 manifest 和续渲 |
| `vibe-motion/sound` | 画面动作映射到音效事件，先给候选试听，按许可筛选 | 音效作为独立事件表，不塞进画面代码 |

### 1.2 我们当前流程的痛点

1. **内容与引擎耦合**：新题材要重写 700 行 `film.js`，镜头逻辑、转场、字幕、辉光全混在一起。
2. **时间轴后置**：`film.js` 里写死 5 个场景边界，TTS 生成后再回头改，改一次旁白就要改画面代码。
3. **渲染串行且不可续**：90 秒 5400 帧串行约 75 分钟；中断后分段文件未封装，需要手工判断哪些段坏了。
4. **QC 靠人眼临时抽查**：没有自动的确定性检查、边界检查、音轨电平检查。
5. **技能文档过时**：仍写 30–60 秒、three.js 水彩幕、WebM 等历史约束。

## 2. v2 结构

```
PROJECT/
├── content.json          # 唯一需要“我们”编辑的内容文件：标题、旁白、镜头参数
├── content.js            # 由 content.json 生成，浏览器直接读，无 fetch
├── timings.js            # 由 TTS 真实时长生成的帧精确时间轴
├── index.html            # 固定页面
├── engine.js             # 固定引擎：调度、相机、转场、字幕、bloom/grain
├── shots.js              # 镜头库：deviceHub / radialCards / route / hudWave / endCard ...
├── utils.js              # 固定工具：rng、缓动、绘制原语
├── audio_lines/          # 逐句 TTS 缓存
├── engine/               # 固定脚本：audio/render/parallel/finish/qc/build
├── review/               # QC 产物
└── renders/              # raw.mp4 / final.mp4 / 分段
```

**核心原则**：`content.json` 决定讲什么、分几幕、每幕用哪个镜头、镜头参数是什么；`engine.js + shots.js` 永远不改。新片只写内容配置，必要时给镜头库新增一个可复用镜头。

## 3. 生产过程（推荐顺序）

1. **写内容**：在 `content.json` 里写标题、音色、语速、每幕的 `lines` 和 `shot`/`params`。这是“内容由我们自己定”的唯一入口。
2. **锁时间轴**：`build.py PROJECT audio` 生成逐句 TTS，按真实时长排布，回写 `timings.js` + `content.js`。此时全片结束时间和每幕边界确定。
3. **快速看图**：`build.py PROJECT qc` 自动出各幕代表帧、最大信息帧、转场拼图和确定性自检；先改内容参数，不改引擎。
4. **并行渲染**：`build.py PROJECT render` 默认 2 段并行（失败自动降级重试），按指纹跳过已完成分段，只补坏段/过期段。
5. **合成与验收**：`build.py PROJECT finish` 拼接、混音、抽帧、音量检查，输出交付 MP4 和 `qc/report.json`。
6. 有把握后可 `build.py PROJECT all` 一次跑完。

## 4. 与 GitHub 实践的逐条落地

| Vibe Motion 实践 | v2 落地位置 |
| --- | --- |
| production contract | `content.json` 的 `contract` 段：分辨率、fps、时长上限、风格、交付名 |
| clause-level beats | 每个 `line` 就是一拍；`shot.params` 描述这一幕的对象/动作/状态 |
| choreography plan 作为数据 | `content.json` 替代手写分镜；`timings.js` 是唯一时间源 |
| 镜头库先检索 | `shots.js` 的 `SHOTS` 注册表；新镜头先查库再新增 |
| 可编辑参数 | 所有颜色、标签、卡片、节点、图标都在 `params` 里 |
| 音频先行 | `make_audio.py` 先于任何渲染，边界来自真实音频时长 |
| 逐章预览 | `qc.py` 按幕出图；确认后再全片渲染 |
| 确定性渲染 | `utils.js` 固定种子；`render.py --det` 乱序重截比对 MD5 |
| QC 证据 | `review/` 静帧/拼图 + `qc/report.json` |
| 分段与重试 | `render_parallel.py` 带 moov 校验与断点续渲 |
| 音效事件表 | `sound-plan.json`（预留，不强制） |

## 5. 不变的红线

- 画面仍是 `t` 的纯函数：`seek(t)` 可乱序调用；禁止 `Math.random()` / `Date.now()` / 跨帧累加。
- 推镜在对数空间插值。
- 暗底亮字深描边，亮底深字浅描边；底部字幕区加 16% 高度渐变保证对比。
- 只交付 H.264/yuv420p + AAC 的 MP4，不生成 WebM。
- ffmpeg / Edge 路径统一由 `engine/paths.py` 解析（环境变量优先），不在源码里写死个人路径；页面加载用 `domcontentloaded`。
- v2.3 起增加治理层：预检、5 维质量门禁、输入指纹、决策日志、结构化自检、交付核验与静态故事板（见 `docs/GOVERNANCE.md`）。

## 6. 新增镜头的方法

1. 在 `shots.js` 的 `SHOTS` 对象里新增 `key: function(g,t,api)`。
2. 函数只画世界坐标内容，不碰 HUD、字幕、bloom、颗粒、转场。
3. 需要相机时，在 `content.json` 的 `camera` 段声明 `fromScale/toScale/focus/follow`，不要在函数里写相机。
4. 用 `api.C`、`api.rr`、`api.panel`、`api.gline`、`api.pulse`、`api.txt`、`api.chip` 等原语，保持风格一致。
5. 在 `docs/shot-catalog.md` 登记用途和参数。

## 7. 四个阶段都已迭代进框架（默认全部关闭）

框架采用**渐进式启用**：只有 `content.json` 声明了对应字段，功能才运行。

- **Phase 1 `motion.js`**：8 个命名动效预设，分 camera / overlay 两类。
- **Phase 2 `edits.js`**：分屏 `split`、画中画 `pip`、匹配剪辑 `matchCut`；引擎支持多图层渲染与转场覆盖。
- **Phase 3 `media.py` + `media.js`**：口播视频抽帧、绿幕/颜色抠像、预加载与媒体层渲染。
- **Phase 4 `asr.py` + `mix_sound.py`**：ASR 转写导入驱动时间轴；`sound-plan.json` 程序化音效混音。

默认路径：用户只填 `content.json` 的 `contract` + `scenes`，不写 `motion/edits/media/sound/timelineSource`，
输出与初版框架逐帧一致。高级示例见 `content.advanced.example.json`。
