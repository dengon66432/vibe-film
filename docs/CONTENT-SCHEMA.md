# content.json 编写说明

只编辑这一个文件即可产出新片。引擎、镜头库、脚本都不要改。

## 顶层字段

```json
{
  "contract": {
    "title": "片名",
    "brand": "右上角品牌字样",
    "voice": "zh-CN-YunxiNeural",
    "rate": "+5%",
    "fps": 60,
    "leadIn": 1.1,
    "lineGap": 0.35,
    "sceneGap": 0.8,
    "tail": 0.25,
    "deliverName": "交付文件名.mp4"
  },
  "scenes": [ ... ]
}
```

- `engine`：渲染引擎，`canvas`（默认）或 `remotion`。remotion 用于复杂镜头/UI 动效，见 `docs/REMOTION-ENGINE.md`。
- `cardStyle`：Remotion 引擎的文字入场卡 id，当前内置 `blur-slide`（见 `docs/SHOTCRAFT-CARDS.md`）。
- `fps`：目前固定 60，改 30 需同步调整渲染脚本。
- `leadIn`：第一句旁白前的留白；`lineGap`：句间停顿；`sceneGap`：幕间停顿；`tail`：末尾留白。单位秒。
- 全片结束时间 = 最后一句说完 + `tail`，由 TTS 实际时长决定，不再手写。
- `style`：视觉风格 id，可选。不写则用 `vibe`（深蓝科技，与旧工程一致）。可用值见 `docs/STYLE-CATALOG.md`。
  风格决定调色板、背景质感与字体；镜头库不写死颜色，全部通过调色板取色，所以换风格不需要改镜头参数。
- `grain`：噪点强度，可选，默认 `.026`。颗粒以 1:1 细颗粒平铺；设 `0` 完全关闭噪点。
  不要调大到能看见方块——粗颗粒每帧位移会被感知成画面闪烁，破坏丝滑度。
- `targetSeconds`：目标总时长（秒），可选。设置后 `gates` 会核对成片时长，偏差超过 15% 直接判违规。
- `gates`：质量门禁阈值覆盖，可选。可用键：`maxCps`（默认 6.5 字/秒）、`minSceneSeconds`（3.5）、
  `maxSceneSeconds`（28）、`maxStaticRatio`（0.6）、`maxSameShotRatio`（0.6）、`minScore`（4.0）、
  `strict`（false）、`allowStatic`（false）。详见 `docs/GOVERNANCE.md`。

> v2.3 起，写错的字段值（未知镜头/风格/动效/剪辑预设、非法锚点、未声明的 media 引用等）会在
> `validate` / `scaffold` / `gates` 阶段直接报错，而不是等到渲染时才抛异常。

## 一幕的字段

```json
{
  "name": "开场 · 藏在设备里的小电脑",
  "shot": "deviceHub",
  "hud": { "no": "01", "title": "嵌入式 · 职业入门" },
  "camera": {
    "fromScale": 1.0,
    "toScale": 1.085,
    "focus": [960, 540],
    "drift": [9, 7],
    "follow": 0
  },
  "params": { ... },
  "lines": [
    { "text": "遥控器、洗衣机、电动车里，都藏着一台小电脑。" },
    { "text": "感知、判断、控制，这就是嵌入式。" }
  ]
}
```

- `shot`：必须是 `shots.js` 中 `SHOTS` 的 key。
- `hud.no`：显示为 `no / 05 · name`，其中 05 自动取总幕数。
- `camera.follow`：非零时按当前句进度横向平移镜头，适合路线/流程类镜头。
- `motion`：Phase 1 动效语法，数组，每项是一个命名预设。见下方「Motion presets」。
- `params`：镜头专用参数，见 `docs/shot-catalog.md`。
- `lines`：旁白句子；字幕与画面高亮都按这些句子的真实开始时间触发。

## 可用镜头（当前）

| shot | 用途 |
| --- | --- |
| `deviceHub` | 中心节点 + 多个外设/分支 + 动词标签 |
| `radialCards` | 中心枢纽 + 四张方向卡片 |
| `route` | 四步路径 + 可选流程条 |
| `hudWave` | 波形 + 工具胶囊 + 步骤条 + 放大镜 |
| `endCard` | 粒子收束 + 大标题 + 行动按钮 |

## Motion presets（Phase 1）

`motion` 里的每一项这样写：

```json
{ "preset": "whip", "line": 0, "duration": 0.45, "distance": 90 }
```

用 `line`（0 起的句序号，时间由 TTS 真实时间轴解析）或 `at`（绝对秒）触发；`duration` 是作用时长。
预设分两类：`camera` 在画面绘制前叠加变换，`overlay` 在画面绘制后、HUD 前叠加效果。

| preset | kind | 主要参数 | 作用 |
| --- | --- | --- | --- |
| `push` | camera | `amount`, `focus`, `duration` | 在对数空间追加推镜 |
| `whip` | camera | `distance`, `direction`, `lift`, `rot` | 快速横向甩镜，两端归零 |
| `dollyZoom` | camera | `amount`, `shift`, `focus` | 推拉变焦，主体尺度近似不变 |
| `drift` | camera | `x`, `y`, `speed` | 缓慢正弦漂移 |
| `lightSweep` | overlay | `color`, `angle`, `width`, `y` | 斜向光带扫过 |
| `particleBurst` | overlay | `at`, `count`, `seed`, `color` | 定点确定性粒子爆发 |
| `glitch` | overlay | `seed`, `slices`, `jitter` | 轻微 RGB 切片抖动 |
| `vignettePulse` | overlay | `inner`, `outer` | 暗角脉冲 |
| `springIn` | camera | `feel`, `amount`, `focus` | 闭式弹簧推入，无回弹状态 |
| `springPop` | overlay | `feel`, `at`, `count`, `color` | 弹簧式粒子迸发 |

`springIn` / `springPop` 的 `feel` 取 `snappy`（按钮/指示条，快而利落）、`normal`（卡片/镜头，默认）、`heavy`（大字/Logo，沉、几乎不回弹）、`bouncy`（贴纸，明显回弹）。弹簧用闭式解，任意帧可单独求值，无跨帧状态。

新增预设必须写进 `motion.js` 的 `MOTIONS` 注册表，并保持 `t` 纯函数；不要在镜头里写一次性动效。

## Phase 2：editing grammar（`edits`，可选）

`content.json` 每幕可声明 `edits` 数组。不声明则完全不运行，输出与初版一致。

```json
"edits": [
  { "preset": "split", "line": 1, "duration": 4.0,
    "direction": "horizontal", "ratio": 0.5, "source": "radialCards" },
  { "preset": "pip", "line": 0, "duration": 5.5,
    "source": { "type": "media", "id": "host" }, "rect": [1380,140,460,260] },
  { "preset": "matchCut", "duration": 0.45, "fromFocus": [500,340], "toFocus": [1420,760] }
]
```

| preset | 层级 | 作用 |
| --- | --- | --- |
| `split` | 布局 | 分屏；`direction` 取 `vertical`/`horizontal`，`ratio` 控制比例 |
| `pip` | 布局 | 画中画；`rect`、`radius`、`alpha` 控制面板 |
| `matchCut` | 转场 | 匹配剪辑；`fromFocus`/`toFocus` 让两个画面在同一位置接力 |

`source` 可以是镜头名字符串，也可以是 `{type:'shot',...}` 或 `{type:'media',id}`。

## Phase 3：media 层（`media`，可选）

顶层 `media` 数组声明口播视频。`media` 不存在时不加载任何媒体。

```json
"media": [{
  "id": "host",
  "src": "host.mp4",
  "at": 10.0,
  "duration": 8.0,
  "w": 720,
  "h": 720,
  "mask": { "type": "chroma", "color": "#00ff00", "similarity": 0.18, "blend": 0.08 }
}]
```

先用 `build.py PROJECT media` 抽帧并生成 `media.js`，再在 `edits` 里用
`source: {type:'media', id:'host'}` 放到分屏或画中画里。`mask.type` 支持 `none`、`chroma`、`color`。

## Phase 4：ASR 时间轴与声音（可选）

- 顶层 `contract.timelineSource: "asr"` 时，`asr.py` 读取 `asr/transcript.json`，用口播转写结果锁定时间轴，并把口播音频转成 `audio/narration.wav`。
- 转写 JSON 支持 `[{start,end,text}]`、`{"segments":[...]}`、`[{start,end,word}]`。
- `contract.soundPlan` 指向音效事件表（默认 `sound-plan.json`），`sound-plan.json` 中每条事件可用 `at`、`scene`、`line` 定位，`cue` 支持 `whoosh/tick/click/impact/pad/sweep`。
- `build.py PROJECT sound` 生成 `audio/final_mix.wav`；`finish.py` 优先使用它。

## 写作建议

- 每幕 2–4 句，每句 8–30 字；每幕总时长控制在 12–25 秒。
- 一句话只表达一个动作或一个状态变化，便于画面给出可见结果。
- 需要专名读音修正时，在句里加 `ttsText` 字段；字幕仍用 `text`。
- 不写画面代码。如果发现现有镜头表达不了，先改 `params`；确实不行再新增可复用镜头。
