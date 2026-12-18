---
name: vibe-film
description: "用内容驱动的逐帧渲染工作流制作 Vibe 知识短片：只写 content.json，固定引擎与镜头库负责画面，Playwright 逐帧截图管道进 ffmpeg，混入 TTS 旁白与字幕，交付 1080p60 的 MP4。contract 前置确认后，先给三套差异化视觉方案的关键帧预览供选案，再按 brief 制作、逐镜头自检；v2.3 增加预检校验、质量门禁、决策日志、结构化自检与静态故事板。当用户要做代码直出的知识短片、Vibe 知识大赏风格视频、逐帧动画科普片、动效短片，或要修改/重渲已有 vibe-film 工程的某一镜时使用。不生成 WebM，交付物只有 MP4。"
agent_created: true
---

# Vibe 知识短片（v2.3 内容驱动 + 反同质化 + 制作治理）

v2 的关键变化：**内容与引擎分离**。新片只写 `content.json`，不再为每部片重写 `film.js`。
v2.1 的关键变化：**反同质化**——引入视觉风格注册表、三方案关键帧预览选案、可复用 brief、自检打分。
v2.2 的关键变化：**双引擎**——Canvas 逐帧引擎 + Remotion 引擎（video-shotcraft 镜头卡素材库）。
v2.3 的关键变化：**制作治理**——预检校验、5 维质量门禁、阶段状态与输入指纹、追加式决策日志、结构化自检、交付核验、静态故事板。
固定框架在本仓库根目录，`docs/FRAMEWORK.md` 记录了与 GitHub Vibe Motion 实践的对照和结构决策，`docs/GOVERNANCE.md` 是治理层完整说明。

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
   可选：`targetSeconds`（目标时长）、`gates`（门禁阈值覆盖，见 `docs/GOVERNANCE.md`）。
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
6. 用户定案后，把关键选择写入决策日志（同一 `category + subject` 再次记录视为修订）：
   ```bash
   python <PROJECT>/engine/build.py <PROJECT> decisions \
     --category style_selection --subject "视觉风格" --selected ink \
     --option "vibe|默认深蓝，连续使用易同质化" --option "ink|选中：东方书卷气质" \
     --reason "题材是历史人文，ink 更贴合且与上支片区分" --confidence 0.8 --stage proposal
   ```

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

两者共用 content.json / TTS 时间轴 / 质量门禁 / finish.py 混音交付；区别只在画面渲染层。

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

## 质量治理（v2.3，默认随流程执行）

治理层不增加新的内容字段，只把「内容对不对、画面会不会像幻灯片、改动会不会误复用旧产物」变成可执行检查：

| 命令 | 作用 | 产物 |
| --- | --- | --- |
| `build.py P validate` | 预检：contract / 镜头 / 风格 / 动效 / 剪辑源 / 锚点 / 媒体引用 | 终端报错，退出码 1 |
| `build.py P gates` | 5 维反同质化评分 + 时间轴一致性（过期/空隙/越界）+ targetSeconds | `qc/gates.json` |
| `build.py P decisions ...` | 追加式决策日志（选项 / 理由 / 置信度，支持修订） | `pipeline/decisions.jsonl` |
| `build.py P review ...` | 结构化自检：7 项打分、严重度、修复建议、轮次 | `qc/review.json` + `qc/review_log.md` |
| `build.py P board` | 静态故事板（阶段、门禁、分镜、决策、自检、证据） | `qc/board.html` |

要点：

- **门禁默认阻断**：`gates` 不通过（校验错误、时间轴过期、全片静止、评分 fail 等）时，`qc`、`render`、`remotion` 都会失败；
  修内容而不是加 `--skip-gates`。阈值可在 `contract.gates` 覆盖（见 `docs/GOVERNANCE.md`）。
- **指纹续跑**：`audio` 输入未变会跳过；TTS 逐句按 `(文本, 音色, 语速)` 指纹复用，改哪句只重配哪句；
  分段渲染按 `renders/segN.meta.json` 指纹判断，内容/时间轴/引擎 JS 变化后旧段自动重渲。
- **自检**：`review` 的 `pass` 要求 7 项全部 ≥8 分且无 `critical`；每个 `critical` 必须带修复建议。
  `finish` 默认只警告未通过；需要强约束时用 `finish --strict`。
- **交付核验**：`finish` 自动核对分辨率 / 帧率 / 编码 / 像素格式 / 时长与响度，写 `qc/delivery_report.json` 并抽 `review/final_check.jpg`。
- 完整规则、阈值与示例见 `docs/GOVERNANCE.md`。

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
8. 治理检查是流程的一部分：先 `validate`，再 `gates`，渲染前 `qc`，交付前 `review`；不跳过门禁。

## 新片流程（推荐）

### 1. 建工程

```bash
python scaffold.py <content.json> <PROJECT> --audio
```

`scaffold.py` 会先跑预检校验，有错误直接中止（`--allow-invalid` 可跳过）。
`content.json` 是唯一需要编辑的内容文件：标题、音色、语速、`lines`、`shot`、`params`、`style`。
写法见 `docs/CONTENT-SCHEMA.md`，可复制 `content.example.json` 起步。镜头库说明见 `docs/SHOT-CATALOG.md`，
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
├── engine/                     校验/门禁/状态/决策/自检/故事板 + audio/media/asr/sound/build/preview/render/finish/qc
├── pipeline/                   state.json / decisions.jsonl / events.jsonl
├── audio_lines/ audio/         逐句 TTS 缓存（index.json 指纹）与主音轨
├── review/ qc/ renders/        产物（qc/gates.json、report.json、review.json、delivery_report.json、board.html）
```

如用户明确要求高级功能，才按顺序执行：

```bash
python <PROJECT>/engine/build.py <PROJECT> media   # 口播视频抽帧/抠像
python <PROJECT>/engine/build.py <PROJECT> asr     # ASR 转写导入时间轴
python <PROJECT>/engine/build.py <PROJECT> sound   # sound-plan.json 生成音效混音
```

不声明这些字段时，以上命令都不需要执行。

### 3. 门禁 + 逐镜头静帧自检 + 快速看图（铺全片前必做）

```bash
python <PROJECT>/engine/build.py <PROJECT> gates
python <PROJECT>/engine/build.py <PROJECT> qc
```

`gates` 给出 5 维评分（镜头多样性 / 运动活力 / 文本负载 / 节奏 / 画面具体度）并核对时间轴是否过期；
不通过先改 `content.json` 参数，不要硬渲。
`qc` 自动完成：确定性自检、每幕代表帧、12 格拼图、每个转场的 6 帧检查、音轨电平/响度、
`qc/report.json`，并自动刷新 `qc/board.html`。先看图，改 `content.json` 的参数，**至少迭代两轮**。

逐镜头自检（每个镜头做完渲 3 张静帧自己看）：
- 文字有没有溢出、元素有没有重叠、主体够不够大、字停留够不够久（至少 2.5 秒）。
- 30 秒以上先渲一版低清小样看节奏和转场，再精修。
- 按 `docs/CRAFT-RULES.md` 的自检 rubric 打 1–10 分，列最严重的 3 个问题和时间点，
  改完只重渲有问题的镜头，重复到每项 8 分以上。每轮用 `review` 命令记录：

```bash
python <PROJECT>/engine/build.py <PROJECT> review \
  --scores "开场=8,手机可读=8,动作=8,变化=8,构图=8,贴合 brief=8,声画同步=8" \
  --decision pass --summary "第二轮：文字叠加已修复"
# 未达标时：--decision revise --issue "critical|标题|详情|修复建议|时间点"
```

### 4. 并行渲染与续渲

```bash
python <PROJECT>/engine/build.py <PROJECT> render   # 默认 2 段并行（先自动跑 gates；失败自动降级重试）
python <PROJECT>/engine/render_parallel.py <PROJECT> --workers 2 --force
```

`render_parallel.py` 检查每段 MP4 是否有 moov 原子，并核对 `segN.meta.json` 指纹：
输入未变且封装完整 → 跳过；内容/时间轴/引擎 JS 改过 → 旧段自动失效重渲；中断产生的坏段自动重渲；
最后拼接为 `renders/raw.mp4`。

### 5. 合成、验收、交付

```bash
python <PROJECT>/engine/build.py <PROJECT> finish
python <PROJECT>/engine/build.py <PROJECT> board
```

输出 `<交付名>.mp4` 到工程上级目录；逐项核验 1920×1080 / 60fps / H.264 / yuv420p / AAC / 时长 / 响度，
写 `qc/delivery_report.json`，抽 `review/final_check.jpg`，并刷新故事板。
有把握时可 `build.py <PROJECT> all` 一次跑完（validate → audio → gates → qc → render → finish → board）。

交付时告诉用户：成片路径、`brief.md` 路径、工程目录、`qc/board.html` 故事板、关键创作决定、已知不足、渲染用时。
事实类内容里不确定的地方单独列出让用户核对。

## 逐帧渲染细节

- `render.py` 用法：`--stills t...`、`--sheet t...`、`--motion a b`、`--det`、`--clip a b name`。
- 页面加载用 `wait_until='domcontentloaded'`，CDN 偶发慢，`load` 会超时。
- ffmpeg / Edge 路径由 `engine/paths.py` 自动解析：`VF_FFMPEG` / `VF_EDGE` → imageio-ffmpeg / 常见安装路径 → PATH / Playwright Chromium；**不要**在源码里写死个人绝对路径。
- 画中画需要先 `build.py <PROJECT> media` 生成素材帧；静帧照片要转成带静音轨的短视频，
  且源视频保持原尺寸（media 脚本按 content.w/h 缩放），否则 scale+pad 会因目标小于输入报错。
- **画中画片子务必串行渲染**：并发多段同时预加载素材帧（每段数百张 PNG）会触发
  `Page.wait_for_function` 超时（实测本机 3 段以上并发 Edge 会卡在 `window.READY`）。
  改用 `render.py --clip a b segN` 逐段渲染，分段边界按 `round(end*fps*i/n)/fps` 算（与 render_parallel 一致），才能复用已完成段。
- **逐帧格式**：视频帧用 JPEG(q95) 管道（`VF_FRAME_QUALITY` 可调），静帧/`--det` 仍用 PNG；ffmpeg 管道显式转 `yuv420p(tv)`，否则会产出 `yuvj420p` 导致交付规格核验失败。
- **交付响度**：`finish.py` 自动把旁白/混音校准到 -14 LUFS（静态增益 + 前视限幅迭代），并显式 `-map 0:v:0 -map 1:a:0` 混入旁白（Remotion raw 自带静音轨）；`qc.py` 只对原始旁白查削波风险。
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
- 镜头要动：推、拉、跟随，主体至少占画面三分之一；全片静止会被门禁直接拦下（`allowStatic` 除外）。
- 一屏最多一句字，每句至少停留 2.5 秒；文字进出场要有自己的时间，避免新旧文字叠在一起。

## 何时新增镜头 / 风格 / 动效

- 镜头：先查 `docs/SHOT-CATALOG.md`，在 `shots.js` 的 `SHOTS` 新增函数，只画世界坐标内容。
- 风格：先查 `docs/STYLE-CATALOG.md`，在 `styles.js` 新增键，提供 `colors`/`font`/`bgDraw`，保持确定性。
- 动效：在 `motion.js` 的 `MOTIONS` 注册，保持 `t` 纯函数。
- 三者都不在镜头里写一次性逻辑；参数从 `content.json` 读取。
- 新增后 `validate.py` 会自动识别新 key（从 JS 注册表探测），无需改 Python 名单。

## 环境依赖

Python：`playwright`、`pillow`、`numpy`、`imageio-ffmpeg`、`edge_tts`。
浏览器：本机 Edge，无需 Playwright 自带 Chromium。
治理层脚本（validate / gates / state / decisions / review / board / probe）只依赖标准库；测试：`python -m unittest discover -s tests`。

## 交付标准

- 1920×1080、`contract.fps`（默认 60）、H.264 High/yuv420p + AAC 192k、faststart。
- `validate` 通过、`gates` 通过、`--det` 通过；代表帧、转场、片尾、音轨电平/响度全部有证据；自检 rubric 每项 ≥8 分且 `review` 记录为 pass。
- `qc/delivery_report.json` 中 `spec_ok=true`；交付物只有 MP4，说明里不出现 WebM 入口。

## 兼容旧工程

- 早期 `assets/film_template.js` + `assets/index_template.html` 仍保留，用于修改旧版
  `film.js` 工程；新项目一律走 v2 内容驱动框架。未声明 `style` 的工程自动回退 `vibe`，画面与 v2.0 一致。
- v2.2 旧工程升级到 v2.3：重新 scaffold 或把新的 `engine/*.py` 覆盖进工程 `engine/` 即可；
  旧 `segN.mp4` 没有指纹文件，首次会重渲一次；旧 `audio_lines/*.wav` 无索引时先采纳现有文件；
  旧 `qc/review_log.md` 模板可继续手写，`review` 命令会从第 1 轮起追加结构化记录。
