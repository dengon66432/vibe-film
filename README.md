# vibe-film

内容驱动的逐帧知识短片框架：只写 `content.json`，固定引擎负责画面、动效、剪辑、口播媒体、音轨与 MP4 交付。

vibe-film 不是模板库，而是一套「内容 → 时间轴 → 确定性渲染 → 自动 QC → MP4」的生产结构。初版只需要内容；高级能力按需启用。

## 核心特性

- **内容驱动**：标题、旁白、分镜、镜头参数都写在 `content.json`，引擎与镜头库不随题材改动。
- **音频先行**：TTS 或 ASR 的真实时长决定幕边界和字幕时间轴。
- **确定性渲染**：画面是 `t` 的纯函数，`seek(t)` 可乱序调用，`--det` 校验字节一致。
- **1080p60 MP4**：逐帧 Playwright 截图 → ffmpeg H.264/yuv420p → AAC 混音 → faststart 交付。
- **渐进式高级能力**：
  - `motion`：运镜与动效预设（可选）
  - `edits`：分屏、画中画、匹配剪辑（可选）
  - `media`：口播视频与抠像（可选）
  - `asr` + `sound-plan.json`：口播 ASR 时间轴与声音设计（可选）
- **并行续渲**：分段渲染自动检查封装完整性，跳过已完成段，重渲坏段。
- **自动 QC**：确定性、代表帧、转场、音轨电平、交付抽帧，一份报告汇总。

## 快速开始

### 1. 环境

Python 3.10+，需要：

```bash
pip install playwright pillow numpy imageio-ffmpeg edge-tts
```

浏览器优先使用本机 Edge；找不到时使用 Playwright 自带 Chromium。可用环境变量覆盖：

```bash
VF_FFMPEG=/path/to/ffmpeg      # 可选
VF_EDGE=/path/to/msedge         # 可选
```

### 2. 写内容

复制 `content.example.json`，只填写 `contract` 和 `scenes`。这是初版唯一需要编辑的文件。

```json
{
  "contract": {
    "title": "片名",
    "voice": "zh-CN-YunxiNeural",
    "fps": 60,
    "deliverName": "成片.mp4"
  },
  "scenes": [
    {
      "name": "第一幕",
      "shot": "radialCards",
      "hud": { "no": "01", "title": "第一幕" },
      "camera": { "fromScale": 1, "toScale": 1.05, "focus": [960, 540] },
      "params": { "cards": [] },
      "lines": [{ "text": "一句旁白。" }]
    }
  ]
}
```

字段规范见 [docs/CONTENT-SCHEMA.md](docs/CONTENT-SCHEMA.md)。

### 3. 建工程并生成时间轴

```bash
python scaffold.py content.example.json ../my-film --audio
```

### 4. 看图、渲染、交付

```bash
python ../my-film/engine/build.py ../my-film qc
python ../my-film/engine/build.py ../my-film render
python ../my-film/engine/build.py ../my-film finish
```

也可一次完成：`build.py ../my-film all`。

## 高级能力（按需启用）

只有 `content.json` 声明了对应字段，高级流程才运行：

| 字段 | 能力 | 参考 |
| --- | --- | --- |
| `motion` | 运镜与动效预设 | `content.advanced.example.json` |
| `edits` | 分屏、画中画、匹配剪辑 | `content.advanced.example.json` |
| `media` | 口播视频抽帧与抠像 | `content.advanced.example.json` |
| `contract.timelineSource: "asr"` | ASR 转写驱动时间轴 | `docs/CONTENT-SCHEMA.md` |
| `contract.soundPlan` | 程序化音效混音 | `sound-plan.example.json` |

未声明时，这些模块默认关闭，输出与初版一致。

## 文档

- [架构设计](docs/ARCHITECTURE.md)
- [框架决策与迭代记录](docs/FRAMEWORK.md)
- [项目结构](docs/PROJECT-STRUCTURE.md)
- [内容规范](docs/CONTENT-SCHEMA.md)
- [镜头库目录](docs/SHOT-CATALOG.md)
- [贡献指南](CONTRIBUTING.md)

## 交付物

`finish.py` 输出 1920×1080、60fps、H.264 High/yuv420p + AAC 192k、faststart 的 MP4。
不生成 WebM。

## License

[MIT](LICENSE)
