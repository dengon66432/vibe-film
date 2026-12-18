# 贡献指南

欢迎新增镜头、动效预设、剪辑手法和媒体能力。请先读 [架构设计](docs/ARCHITECTURE.md)。

## 原则

1. 不写一次性代码。新能力必须成为可复用注册表项。
2. 不引入跨帧状态，不使用 `Math.random()` / `Date.now()`。
3. 不破坏默认路径：不声明新字段时，输出必须保持原样。
4. 不把个人绝对路径写进源码，使用 `paths.py` 解析外部工具。

## 新增镜头

1. 在 `assets/shots.js` 的 `SHOTS` 注册新 key。
2. 函数只画世界坐标内容，签名 `function(g, t, api)`。
3. 相机、HUD、字幕、转场交给引擎。
4. 在 `docs/SHOT-CATALOG.md` 登记用途和参数。

## 新增动效

1. 在 `assets/motion.js` 的 `MOTIONS` 注册。
2. 指定 `kind: 'camera'` 或 `'overlay'`。
3. 保持 `t` 纯函数与固定种子。
4. 在 `docs/CONTENT-SCHEMA.md` 登记参数。

## 新增剪辑

1. 在 `assets/edits.js` 的 `EDITS` 注册。
2. 指定 `kind: 'layout'` 或 `'transition'`。
3. layout 使用 base/secondary 两个画布；transition 使用 from/to 两个画布。
4. 在 `docs/CONTENT-SCHEMA.md` 登记参数。

## 测试

治理层单元测试（仅依赖标准库）：

```bash
python -m unittest discover -s tests -v
```

成片链路至少运行：

```bash
python <PROJECT>/engine/build.py <PROJECT> validate
python <PROJECT>/engine/build.py <PROJECT> gates
python <PROJECT>/engine/render.py <PROJECT> --det
python <PROJECT>/engine/render.py <PROJECT> --stills 2 14 30 52
python <PROJECT>/engine/render.py <PROJECT> --clip 2 4 smoke
```

涉及音频或媒体时，再跑 `build.py <PROJECT> audio|media|sound|qc`；交付前跑 `finish` 与 `board`。

## 提交规范

- `feat: 新增能力`
- `fix: 修复问题`
- `docs: 文档更新`
- `refactor: 结构调整`
- `test: 测试与验证`

## 许可

提交即表示同意以 MIT License 发布你的贡献。
