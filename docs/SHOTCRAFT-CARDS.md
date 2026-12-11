# Shotcraft 镜头卡索引与选卡规则

素材来源：[video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft)（Apache-2.0），
本地副本在 `vendor/video-shotcraft/`，由 `vendor/fetch_shotcraft.py` 从 GitHub API 拉取。
在线画廊（可看动态样片挑卡）：https://vincentwei1021.github.io/video-shotcraft/

## 核心原则

1. **用镜头卡必须先读卡全文，不能凭名字新写**。卡片记录了调校过的参数表（缓动、时值、
   错峰、位移幅度）和"已知坑"，凭理解重写＝丢掉全部积累。
2. **视觉语言从内容自身生长**：镜头卡只继承运动语法、节奏和参数，配色/字体/材质必须按
   当前片子的 `style` 重新蒙皮，不要照搬 demo 的 video-shotcraft 品牌色。
3. **一个镜头只讲一个动效**；同一手法全片只当一次主角。关键信息落定后留 hold/rest。
4. **确定性与画布引擎一致**：Remotion 侧也禁 `Math.random()`/`Date.now()`，伪随机固定种子
   （mulberry32，seed 从 index 派生）。vendor 里的 `helpers/rand.ts` 与我们 `utils.js` 的
   `U.rng` 是同一算法。

## 素材库内容（本地已拉取 34 张卡 + 11 个组件/工具）

### 组件 `vendor/video-shotcraft/assets/lib/`（copy 进 Remotion 工程后可改）

| 组件 | 用途 |
| --- | --- |
| `PageCam.tsx` | 2.5D 页面相机——所有"真实页面"镜头的地基 |
| `ClipCard.tsx` | 把外部 mp4 包成可被镜头卡运镜的"卡片主角"，含无缝循环 |
| `DigitRoll.tsx` | 数字滚动 |
| `FlashCut.tsx` | 闪切 |
| `FlatPanel.tsx` | 平面面板（需 three + @react-three/fiber） |
| `VerticalTicker.tsx` | 3D 无限滚动墙 |
| `Caption.tsx` | 字幕 |
| `helpers/motion.ts` | `velocityAt` / `lagged` / `dampedSettle`——无状态的运动信号工具 |
| `helpers/rand.ts` | mulberry32 确定性随机 |
| `helpers/camera.tsx` | 相机工具（需 three） |
| `helpers/shake.ts` | 抖动 |

`helpers/motion.ts` 的三个纯函数最值得迁移到 Canvas 引擎：
- `velocityAt(posAt, frame)`：从纯轨迹取速度/朝向，驱动拉伸、拖影、抖动强度。
- `lagged(stateAt, frame, delay)`：跟随层只是主状态在 `frame-delay` 的采样，零跨帧状态。
- `dampedSettle(t, freq, damping)`：闭式阻尼振荡，做回弹/收尾。

### 镜头卡 `vendor/video-shotcraft/references/shots/`（已拉取 34 张）

**camera（10）** 镜头运动
`basic-3d-scene` 3D 空间卡片对位 · `crash-zoom-punch` 六帧冲镜 · `cursor-flyover` 光标飞越四角 ·
`depth-layer-moves` 多层视差 · `graze-face-tour` 低空掠过 UI · `overhead-camera-moves` 俯拍揭示 ·
`space-camera-moves` 爆炸视图/ drone 俯冲 · `steep-tilt-glide` 60° 斜滑 ·
`tension-camera-moves` 子弹时间环绕/抽离 · `terminal-3d` 三个 3D 终端间飞行

**data（5）** 数据可视化
`before-after-slider-scrub` 前后对比滑块 · `chart-live-moves` 示波器/点阵重聚/轴震 ·
`gauge-readout-moves` 仪表自检 · `scroll-brake-moves` 长页精确刹停 · `timeline-travel` 时间轴飞行

**effects（15）** 光效/强调/入场
`assemble-then-type-flyin` 空壳飞入后逐字 3D 落位 · `aurora-bloom-bg-flip` 极光后背景猛切 ·
`brand-frame-snap` 品牌框生长 · `fui-hud-moves` 准星锁定 · `glow-flyline-moves` 光晕/飞线 ·
`icon-performance-moves` 强调弹跳 · `impact-feedback` 打击反馈 ·
`light-play-moves` 聚光/掠光 · `radial-ripple-phone-chips` 同心涟漪 · `riso-print-hits` 套印错位 ·
`scan-bracket-sweep` 扫描框 · `scanline-annotate-focus` 扫描线标注 ·
`scanline-assemble-flyin` 扫描线装配 · `slam-entrance-moves` 高能入场 · `spotlight-sweep-moves` 聚光扫过

**interaction（3）** 交互反馈
`autolayout-gap-dial` 间距旋钮 · `canvas-materialize-moves` 表格化画布/提示词生成图 ·
`chip-grid-single-select-blackout` 单选变黑

> 完整 124 张卡见在线画廊：https://vincentwei1021.github.io/video-shotcraft/library.html
> 本地只拉到 34 张（GitHub 匿名 API 限 60 次/小时）。需要更多卡时，用
> `vendor/fetch_shotcraft.py` 继续拉取（它会跳过已下载的），或按卡名从在线画廊读描述。

## 选卡规则

1. **先定画面语言，再选卡**：从 brief 的风格/气质出发，在对应分类里挑 1–2 张候选。
2. **一张卡一个职能**：标题揭晓用 `blur-slide` 类低能量卡；冲击点用 `crash-zoom-punch`；
   数据用 `chart-live-moves`；收尾用 outro 类。不要一幕堆三种手法。
3. **能量曲线**：开场低→中段起伏→收尾稳。主角镜头用重手法，其余用默认解让位。
4. **读卡全文**：确认 frontmatter 的时长/能量、参数表、"已知坑"，再按"参考实现"找 demo 源码。
   本地素材库只到卡级；demo 源码按卡的"参考实现"路径从仓库读（在线或 API）。
5. **按当前 style 蒙皮**：卡的 demo 配色是它自己的品牌，换成当前片子 style 的调色板。
6. **卡点片**：选卡后按 `references/music-beat-sync.md` 把关键动作落到拍上。

## 从卡到画面

- **Remotion 引擎**：把卡的实现思路落到 `VibeComposition.tsx` 或新建 Composition，
  组件从 `vendor/video-shotcraft/assets/lib/` copy（只 copy 用到的，改成本片风格）。
- **Canvas 引擎**：卡的参数表可迁移到 `motion.js` 预设或 `shots.js` 镜头——
  用 `U.rng` 固定种子、`t` 纯函数、缓动用 `U.ss/io3`。例如 blur-slide 的三通道共用 p
  已体现在 Remotion 的 `WordReveal`；要迁移到 canvas 就用 `U.ss(t, at, at+window)` 同一 p
  驱动 y/blur/opacity，中文按标点切段而非 `split(' ')`。

## 授权

video-shotcraft 为 Apache-2.0。copy 组件/卡思路时保留 `vendor/video-shotcraft/SOURCE.txt`
的来源说明；画面里的 video-shotcraft 品牌 logo/文案必须换成用户自己的。
Remotion 引擎本身有独立许可（个人与小团队免费，公司可能需付费），商用时自行确认。
