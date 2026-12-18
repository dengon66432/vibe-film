# Remotion 第二渲染引擎（双引擎）

vibe-film 现在有两套渲染引擎，通过 `contract.engine` 切换：

| engine | 技术栈 | 适合 | 渲染命令 |
| --- | --- | --- | --- |
| `canvas`（默认） | Canvas 2D + `seek(t)` 纯函数 + Playwright 截图 | 知识短片、确定性逐帧、五种固定镜头、六种风格 | `build.py P render` |
| `remotion` | React + Remotion 组件 + 本机 Edge | 复杂 UI 动效、真实页面截图、3D 镜头、视频素材卡片、丰富转场 | `build.py P remotion` |

**两者共用**：`content.json` 内容、TTS 音频时间轴（`timings.js`）、`finish.py` 混音与 MP4 交付标准。
**区别**：画面渲染层——canvas 走 Python 截图管道，remotion 走 `npx remotion render`。

## 何时用 Remotion 引擎

- 需要 video-shotcraft 镜头卡里的复杂效果：`blur-slide` 文字、`crash-zoom-punch` 冲镜、
  `card-flip-reveal`、`basic-3d-scene`、`text-as-mask` 等 Canvas 难做的镜头。
- 需要真实页面截图、3D 相机、视频素材卡片（ClipCard）、弹簧节奏等 React/Remotion 生态能力。
- 用户点名要用 Remotion 或 video-shotcraft 的镜头卡时。
- 简单知识片、要求确定性字节一致、无 Node 环境时，继续用 canvas。

## 环境

- Node 18+（本机已验证 Node 22）、npm。首次渲染会 `npm install`（约 2 分钟）。
- **必须用本机 Edge 作为浏览器**：Remotion 默认会下载 113MB 的 Chrome Headless Shell，
  慢且易被网络中断。`remotion.py` 已自动加 `--browser-executable` 指向本机 Edge。
- 安全软件可能拦截 `wmic.exe`（Remotion 的系统探测），这只是警告，不影响渲染。

## 用法

### 1. content.json 声明引擎

```json
{
  "contract": {
    "title": "片名",
    "engine": "remotion",
    "style": "ember",
    "cardStyle": "blur-slide",
    "fps": 60,
    "deliverName": "成片.mp4"
  },
  "scenes": [ ... ]
}
```

- `engine`: `canvas`（默认）或 `remotion`
- `style`: 与 canvas 共用六种风格，自动映射到 Remotion 配色
- `cardStyle`: 文字入场镜头卡 id，当前内置 `blur-slide`（见 SHOTCRAFT-CARDS.md）

> v2.3 起，Remotion 引擎渲染前同样执行质量门禁（不通过默认阻断，`--skip-gates` 可跳过），
> 渲染完成后记录 `pipeline/state.json` 的 `render` 阶段与 `renders/raw.meta.json` 指纹。

### 2. 建工程（与 canvas 一样）

```bash
python scaffold.py content.json ../my-film --audio
```

scaffold 会把 `assets/remotion/` 最小工程复制进 `my-film/remotion/`。

### 3. 渲染与交付

```bash
# 方式 A：单独渲染
python ../my-film/engine/build.py ../my-film remotion   # 出 renders/raw.mp4（无声）
python ../my-film/engine/build.py ../my-film finish     # 混旁白 -> 交付 MP4

# 方式 B：一键（engine=remotion 时 all 自动走 remotion 分支）
python ../my-film/engine/build.py ../my-film all
```

## 桥接原理

`engine/remotion.py` 做三件事：

1. 读 `content.json` + `timeline.json`，生成 `remotion/src/vibe-props.json`
   （把真实 TTS 时间轴换算成帧：`startFrame = sceneStart * fps`，句子 `at * fps`）。
2. 在 `工程/remotion/` 里按需 `npm install`，覆盖 props。
3. 调 `npx remotion render src/index.ts VibeFilm renders/raw.mp4 --browser-executable <Edge> --color-space bt709`。
   `--color-space bt709` 必须保留：默认 `color-space=default` 会产出全范围 `yuvj420p`，不符合交付规格 `yuv420p`。
   Remotion 的 raw.mp4 自带静音音轨，`finish.py` 会显式 `-map 0:v:0 -map 1:a:0` 用旁白替换它并统一做响度归一化，
   raw.mp4 交回 `finish.py` 混入 `audio/narration.wav`——与 canvas 引擎完全相同的交付路径。

## 当前 Remotion 组件能力

`assets/remotion/src/VibeComposition.tsx` 目前实现：
- 按风格配色的渐变背景（六种风格共用映射）
- 角标（品牌 / 幕编号 / 幕标题）
- 当前句主体文字，用 **blur-slide 镜头卡语法**：y / blur / opacity 三通道共用同一进度 `p`，
  中文按语义切段（不能用 `split(' ')`），词间 stagger 5 帧
- 底部字幕渐变条 + 字幕

复杂镜头（3D、真实页面、视频卡片）目前通过素材库组件扩展，见 SHOTCRAFT-CARDS.md。

## 目录结构

```
assets/remotion/           最小 Remotion 工程模板（scaffold 复制进每个工程）
├── package.json           Remotion 4.0.484 + React 19
├── tsconfig.json
└── src/
    ├── index.ts           registerRoot
    ├── Root.tsx           <Composition id="VibeFilm">
    ├── VibeComposition.tsx 通用画面组件
    └── vibe-props.json    占位 props（桥接脚本覆盖）

vendor/video-shotcraft/    video-shotcraft 素材库（Apache-2.0）
├── assets/lib/            7 个 Remotion 组件 + 4 helpers（可 copy 进工程）
├── references/shots/      34 张镜头卡（已拉取部分，API 限额内）
└── SOURCE.txt             来源与授权

engine/remotion.py         桥接脚本
```

## 已知限制

- Remotion 引擎当前只做了基础文字镜头（blur-slide），复杂镜头需按 SHOTCRAFT-CARDS.md
  把库里的组件/卡源码接入 VibeComposition 或新建 Composition。
- 画中画 `edits` / `media` 等 canvas 专有字段在 Remotion 引擎下暂不自动生效。
- `--det` 确定性自检是 canvas 引擎的校验（Playwright 乱序重截）；Remotion 侧靠其自身的
  帧号驱动 + 固定种子，不做 `--det`。
