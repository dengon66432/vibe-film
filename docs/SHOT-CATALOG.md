# 镜头库目录

新增镜头前先查这里。镜头函数放在 `shots.js` 的 `SHOTS` 中，只画世界坐标内容。

## deviceHub

**用途**：中心芯片 + 多个外设/分支，适合「一个核心连接多个场景」「概念引入」。
**参数**：
- `hub`: `{x,y,w,h,label,accent}` 中心芯片。
- `satellites`: `[{label,sub,icon,x,y,accent}]` 外设卡片；出现时间按句子顺序自动分配。
- `verbs`: `[{label,sub,accent,x}]` 第二句后出现的动词胶囊。

## radialCards

**用途**：中心枢纽 + 2~4 张方向卡片，适合「职业方向」「分类对比」。
**参数**：
- `hub`: `{x,y,w,h,label,accent}`。
- `cards`: `[{n,title,sub,icon,x,y,accent}]`；当前句对应的卡片高亮。

## route

**用途**：四点路径 + 流动光点 + 可选流程条，适合「学习路线」「步骤闭环」。
**参数**：
- `nodes`: `[[x,y],...]` 路径节点。
- `steps`: `[{n,title,sub},...]`。
- `flow`: `{afterLine,labels,y}`，流程条在第 N 句后出现。

## hudWave

**用途**：波形 HUD + 工具胶囊 + 步骤条 + 放大镜，适合「调试」「工具链」「问题定位」。
**参数**：
- `tools`: 工具名数组。
- `steps`: 步骤名数组。
- `magnifier`: `{afterLine,label,at:[x,y]}`。

## endCard

**用途**：粒子收束 + 大标题 + 行动按钮，适合收尾。
**参数**：
- `chip`: `{label,accent,at,w,h}`。
- `title`: `{text,at,size,after}`。
- `actions`: 按钮文字数组。

## 新增镜头约定

1. key 用小写驼峰，命名表达语义而非外观。
2. 不写死颜色/字体尺寸以外的常量，尽量从 `params` 读。
3. 用 `api.li` / `api.v` 做与旁白的联动，不自己算时间。
4. 相机在 `content.json` 的 `camera` 段声明。
