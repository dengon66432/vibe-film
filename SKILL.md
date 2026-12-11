---
name: vibe-film
description: "用内容驱动的逐帧渲染工作流制作 Vibe 知识短片：只写 content.json，固定引擎与镜头库负责画面，Playwright 逐帧截图管道进 ffmpeg，混入 TTS 旁白与字幕，交付 1080p60 的 MP4。contract 前置确认后，先给三套差异化视觉方案的关键帧预览供选案，再按 brief 制作、逐镜头自检。当用户要做代码直出的知识短片、Vibe 知识大赏风格视频、逐帧动画科普片、动效短片，或要修改/重渲已有 vibe-film 工程的某一镜时使用。不生成 WebM，交付物只有 MP4。"
agent_created: true
---

# Vibe 知识短片（v2.1 内容驱动 + 反同质化流程）

v2 的关键变化：**内容与引擎分离**。新片只写 `content.json`，不再为每部片重写 `film.js`。
v2.1 的关键变化：**反同质化**——引入视觉风格注册表、三方案关键帧预览选案、可复用 brief、自检打分。
固定框架在 `D:/snote/output/vibe-film-framework/`，其中 `docs/FRAMEWORK.md`
记录了与 GitHub Vibe Motion 实践的对照和结构决策。

> 设计取向借鉴 xilo-opus-video 的「先规划确认、三方案预览、brief 复用、自检打分」，
> 但保留 vibe-film 自身优势：contract 前置硬约束、固定镜头库、音频先行锁时间轴、确定性渲染。
> 明确**避开默认风格**：深蓝底 + 居中大字 + 全体淡入淡出，是没有任何约束时最容易撞车的样子。

## 0. contract 前置（必做，不可跳过）

用户提出任何视频制作请求时，**先交流、先产出 contract、先确认**，然后才进入制作：

1. 与用户确认题材、目标受众、时长上限、视觉风格、旁白音色、交付名。
2. 只追问会改变方案的信息（时长、画幅、音色、风格、交付名），一次最多问 3 个；
   没说的用合理默认值（30–90 秒、1920×1080、60fps、云希 +5%、vibe 风格）并在方案里写明。
3. 把确认结果写成 `content.json` 的 `contract` 段（或独立确认稿），至少含：
   `title / brand / voice / rate / fps / leadIn / lineGap / sceneGap / tail / deliverName / style / engine`，
   以及题材、受众、验收标准。`engine` 取 `canvas`（默认）或 `remotion`（复杂镜头时）。
4. **用户确认 contract 后**，才允许写 `scenes`、生成音频、渲染。
5. 用户未确认 contract 时，不进入工程搭建和任何渲染步骤。

## 1. 三方案预览选案（反同质化核心）

contract 的「风格」不要直接拍板一个。给出**三套风格差异明显**的候选，每套出一个关键帧预览，
让用户看图选案——这是避免千片一面的最有效一步。

1. 从 `docs/STYLE-CATALOG.md` 挑三个气质不同的风格，典型搭配：
   - A 稳妥：最贴近题材（如 `vibe` 深蓝科技 / `blueprint` 工程蓝图）
   - B 换画面语言：`ink` 水墨宣纸 / `editorial` 杂志编辑
   - C 换气质：`terminal` 终端绿 / `ember` 暖阳琥珀
   三套不能只换配色，要有画面语言或气质的差别。
2. 把三套方案写成 `<PROJECT>/plans.json`：
   ```json
   {"plans":[
     {"id":"a","name":"深蓝科技","style":"vibe","t":8.0,"note":"冷峻专业"},
     {"id":"b","name":"水墨宣纸","style":"ink","t":8.0,"note":"东方书卷"},
     {"id":"c","name":"终端绿","style":"terminal","t":8.0,"note":"极客命令行"}
   ]}
   ```
   每套可加 `shot` 字段覆盖某幕镜头（换叙事结构），`t` 是关键帧时刻。
3. 渲染预览（脚本只临时改 `content.js`，渲染后自动恢复，不碰 `content.json`）：
   ```bash
   python <PROJECT>/engine/build.py <PROJECT> preview       # 三张关键帧
   python <PROJECT>/engine/build.py <PROJECT> preview --clip  # 额外 3 秒小样（卖点在运动时）
   ```
   输出 `<PROJECT>/previews/plan-a.png` 等。卖点在运动/卡点/转场时改用 `--clip` 出小样。
4. **自己先看一遍预览图**：字溢出、元素挤在一起、浅底对比度不足等先修，再给用户。
5. 把三个方案 + 预览路径一起给用户选，可混合、修改；用户定了才进入下一步。

## 2. 写 brief.md（可复用提示词）

用户选定方案后，写 `<PROJECT>/brief.md`——这次制作严格按它执行，也是可复用、换主题或拿到别的工具跑的提示词。
必须写实的块：主题、想让观众记住的一句话、原材料、规格（时长/画幅/fps）、品牌色与字体、
声音（音色/语速/节奏）、风格、每镜头画面与动作、转场、禁止清单、旁白时间轴来源。
禁止清单按本片具体列，例如「不要居中大字 + 渐变背景的默认画面」「不要所有元素同时淡入」
「满屏小字」「浅底用白字」。模板见 `docs/BRIEF-TEMPLATE.md`。

## 双引擎：Canvas / Remotion

框架有两套渲染引擎，由 `contract.engine` 选择（默认 `canvas`）：

| engine | 适合 | 渲染命令 |
| --- | --- | --- |
| `canvas`（默认） | 知识短片、确定性逐帧、固定镜头库、六种风格 | `build.py P render` |
| `remotion` | 复杂 UI 动效、真实页面截图、3D 镜头、video-shotcraft 镜头卡、丰富转场 | `build.py P remotion` |

两者共用 content.json / TTS 时间轴 / finish.py 混音交付；区别只在画面渲染层。

**何时切 Remotion**：用户点名 Remotion 或 video-shotcraft 镜头卡；需要 `blur-slide` 文字、
`crash-zoom-punch` 冲镜、`card-flip-reveal`、`basic-3d-scene`、`text-as-mask` 等 Canvas 难做的效果。
简单知识片、要 `--det` 字节一致、无 Node 环境时继续用 canvas。

**Remotion 引擎要点**（详见 `docs/REMOTION-ENGINE.md`）：
- 需要 Node 18+；`remotion.py` 自动 `npm install` 并用**本机 Edge** 渲染
  （`--browser-executable`，否则会卡在下载 113MB Chrome Headless Shell）。
- `build.py P all` 在 `engine=remotion` 时自动走 remotion 分支，再 finish 混音。
- 素材库 `vendor/video-shotcraft/`（Apache-2.0）：34 张镜头卡 + 7 个组件 + 4 个 helpers，
  选卡与迁移规则见 `docs/SHOTCRAFT-CARDS.md`。**用卡必须先读卡全文**（参数表+已知坑），
  不能凭名字重写；按当前 style 重新蒙皮，不用 demo 的品牌色。
- 复杂镜头可从 `vendor/video-shotcraft/assets/lib/` copy 组件进工程；完整 124 卡见在线画廊。

## 渐进式能力（默认只做初版）

框架已包含四个阶段，但**默认全部关闭**。用户只填 `content.json` 的 `contract` + `scenes`
就能成片；只有内容里声明了对应字段，功能才启用：

- `contract.style`：视觉风格（默认 `vibe`，可用值见 `docs/STYLE-CATALOG.md`）。
- `motion`：命名动效预设，含弹簧 `springIn`/`springPop`（见 `docs/CONTENT-SCHEMA.md`）。
- `edits`：分屏、画中画、匹配剪辑。
- `media`：口播视频与抠像。
- `contract.timelineSource: "asr"` + `asr/transcript.json`：口播转写驱动时间轴。
- `contract.soundPlan` + `sound-plan.json`：声音事件设计。

用户没提出这些功能时，**不要主动启用**，也不要增加无关字段。基础示例用
`content.example.json`；需要高级功能时参考 `content.advanced.example.json`。

## 核心原则（不可违背）

1. 画面是 `t` 的纯函数。暴露 `window.seek(t)`、`window.END`、`window.FPS`、`window.READY`。
2. 禁止跨帧状态：`rotation = t * k`，不要 `+=`；粒子位置由「出发时刻 + 索引」算出。
   弹簧用闭式解 `spring(x)=1-e^(-z·w·x)·(cos+…)`，任意帧可单独求值。
3. 禁止 `Math.random()` / `Date.now()`；随机一律用 `rng(seed)`，`--det` 乱序重截必须字节一致。
4. 音频先行：TTS 真实时长决定时间轴和幕边界，画面代码不写死时间。
5. 只交付 MP4：H.264 High/yuv420p + AAC 192k + faststart，不输出 WebM。
6. 推镜在对数空间插值：`scale = exp(lerp(ln(s0), ln(s1), k))`。
7. 风格只通过 `contract.style` 切换，不改镜头参数；镜头库从调色板取色，不写死颜色。

## 新片流程（推荐）

### 1. 建工程

```bash
python D:/snote/output/vibe-film-framework/scaffold.py <content.json> <PROJECT> --audio
```

`content.json` 是唯一需要编辑的内容文件：标题、音色、语速、`lines`、`shot`、`params`、`style`。
写法见 `D:/snote/output/vibe-film-framework/docs/CONTENT-SCHEMA.md`，
可复制 `content.example.json` 起步。镜头库说明见 `docs/SHOT-CATALOG.md`，
风格说明见 `docs/STYLE-CATALOG.md`。
如用户明确需要，才在每幕用 `motion` 数组声明命名动效预设；不声明时运镜走基础 `camera`。

> 若 scaffold 报 WinError 32（content.json 源与目标同路径），把 content.json 复制到上级目录再 scaffold。

### 2. 生成固定工程结构

```
PROJECT/
├── content.json / content.js   内容（前者编辑，后者生成）
├── brief.md                    确认后的可复用提示词
├── plans.json / previews/      三方案与预览图
├── timings.js / timeline.json  旁白真实时长锁定的时间轴
├── index.html                  固定页面
├── engine.js                   固定引擎：调度/相机/转场/字幕/辉光/颗粒
├── utils.js / styles.js        固定工具与风格注册表
├── shots.js                    可复用镜头库
├── motion.js / edits.js        可选：动效与剪辑语法注册表
├── media.js                    可选：口播媒体清单
├── engine/                     audio / media / asr / sound / build / preview / render / render_parallel / finish / qc
├── audio_lines/ audio/         逐句 TTS 缓存与主音轨
├── review/ qc/ renders/        产物
```

如用户明确要求高级功能，才按顺序执行：

```bash
python <PROJECT>/engine/build.py <PROJECT> media   # 口播视频抽帧/抠像
python <PROJECT>/engine/build.py <PROJECT> asr     # ASR 转写导入时间轴
python <PROJECT>/engine/build.py <PROJECT> sound   # sound-plan.json 生成音效混音
```

不声明这些字段时，以上命令都不需要执行。

### 3. 逐镜头静帧自检 + 快速看图（铺全片前必做）

```bash
python <PROJECT>/engine/build.py <PROJECT> qc
```

自动完成：确定性自检、每幕代表帧、12 格拼图、每个转场的 6 帧检查、音轨电平、
`qc/report.json`。先看图，改 `content.json` 的参数，**至少迭代两轮**。

逐镜头自检（每个镜头做完渲 3 张静帧自己看）：
- 文字有没有溢出、元素有没有重叠、主体够不够大、字停留够不够久（至少 2.5 秒）。
- 30 秒以上先渲一版低清小样看节奏和转场，再精修。
- 按 `docs/CRAFT-RULES.md` 的自检 rubric 打 1–10 分，列最严重的 3 个问题和时间点，
  改完只重渲有问题的镜头，重复到每项 8 分以上，把每轮分数记在 `qc/review_log.md`。

### 4. 并行渲染与续渲

```bash
python <PROJECT>/engine/build.py <PROJECT> render   # 默认 4 段并行
python <PROJECT>/engine/render_parallel.py <PROJECT> --workers 6 --force
```

`render_parallel.py` 会检查每段 MP4 是否有 moov 原子，已完成的自动跳过，
中断产生的坏段自动重渲，最后拼接为 `renders/raw.mp4`。

### 5. 合成、验收、交付

```bash
python <PROJECT>/engine/build.py <PROJECT> finish
```

输出 `<交付名>.mp4` 到工程上级目录，并打印分辨率/帧率/时长/音轨。
有把握时可 `build.py <PROJECT> all` 一次跑完。

交付时告诉用户：成片路径、`brief.md` 路径、工程目录，以及关键创作决定、已知不足、渲染用时。
事实类内容里不确定的地方单独列出让用户核对。

## 逐帧渲染细节

- `render.py` 用法：`--stills t...`、`--sheet t...`、`--motion a b`、`--det`、`--clip a b name`。
- 页面加载用 `wait_until='domcontentloaded'`，CDN 偶发慢，`load` 会超时。
- ffmpeg 写死 imageio-ffmpeg 路径：
  `C:/Users/29480/.workbuddy/binaries/python/versions/3.13.12/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe`
- 浏览器用本机 Edge：`C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe`。
- 画中画需要先 `build.py <PROJECT> media` 生成素材帧；静帧照片要转成带静音轨的短视频，
  且源视频保持原尺寸（media 脚本按 content.w/h 缩放），否则 scale+pad 会因目标小于输入报错。
- **画中画片子务必串行渲染**：并行 4 段同时预加载素材帧（每段数百张 PNG）会触发
  `Page.wait_for_function` 180s 超时。改用 `render.py --clip a b segN` 逐段渲染，
  分段边界按 `round(end*60*i/n)/60` 算（与 render_parallel 一致），才能复用已完成段。
- **丝滑度自检**：静帧看不出流畅度，用 `render.py --clip` 渲 3–4 秒小样，抽连续帧拼图
  （`ffmpeg -i x.mp4 -vf "fps=6,scale=320:-1,tile=6x4" -frames:v 1 strip.jpg`）确认无跳变；
  噪点每帧位移过大会被感知成闪烁，这是"不丝滑"最常见的隐藏来源。

## 视觉红线 / 反同质化清单

- **噪点标准（重要）**：颗粒必须是 1:1 细颗粒平铺，强度默认 `.026`；`contract.grain` 可配，设 `0` 完全关闭。
  **禁止**把噪点纹理拉伸放大（会变成粗方块、每帧乱跳，画面既显脏又像在闪）。
  渲染后放大 4 倍抽一块纯背景确认：应只见极轻微细颗粒，看不到方块。
- 字幕白字 + 深色描边 + 底部渐变保证对比（浅底风格靠渐变和描边仍可读，用前看代表帧）。
- bloom 只作用在字幕之前；浅底风格（`ink`）下注意 bloom 别过曝。
- 粒子/纹理等缓存只生成一次；随机必须固定种子。
- 字幕位置在物理坐标 `H*.88`，拼图缩放后看着靠边属正常，看原尺寸静帧判断。
- **主动避开默认画面**：深蓝底 + 居中大字 + 所有元素淡入淡出。每支片在 brief 的禁止清单里
  写明要避开什么。连续作品尽量换 `style` 或至少换配色与运镜。
- 镜头要动：推、拉、跟随，主体至少占画面三分之一；没有明确运镜时默认固定机位容易空。
- 一屏最多一句字，每句至少停留 2.5 秒；文字进出场要有自己的时间，避免新旧文字叠在一起。

## 何时新增镜头 / 风格 / 动效

- 镜头：先查 `docs/SHOT-CATALOG.md`，在 `shots.js` 的 `SHOTS` 新增函数，只画世界坐标内容。
- 风格：先查 `docs/STYLE-CATALOG.md`，在 `styles.js` 新增键，提供 `colors`/`font`/`bgDraw`，保持确定性。
- 动效：在 `motion.js` 的 `MOTIONS` 注册，保持 `t` 纯函数。
- 三者都不在镜头里写一次性逻辑；参数从 `content.json` 读取。

## 环境依赖

Python：`playwright`、`pillow`、`numpy`、`imageio-ffmpeg`、`edge_tts`。
浏览器：本机 Edge，无需 Playwright 自带 Chromium。

## 交付标准

- 1920×1080、60fps、H.264 High/yuv420p + AAC 192k、faststart。
- `--det` 通过；代表帧、转场、片尾、音轨电平全部有证据；自检 rubric 每项 ≥8 分。
- 交付物只有 MP4，说明里不出现 WebM 入口。

## 兼容旧工程

早期 `assets/film_template.js` + `assets/index_template.html` 仍保留，用于修改旧版
`film.js` 工程；新项目一律走 v2 内容驱动框架。未声明 `style` 的工程自动回退 `vibe`，
画面与 v2.0 一致。
