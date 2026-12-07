# dsh-pet 素材来源与授权（PROVENANCE）

## 来源

- 仓库：https://github.com/PC2005-cloud/dsh-pet （克隆于 2026-12-07，v0.4.x）
- 素材目录：`dsh-pet/assets/webm/`（115 个 VP9-alpha webm，640×360@24fps）
- 本地副本：`assets/source-webm-dsh/`（逐字节复制，未改动）

## 授权链

| 层 | 授权 | 依据 |
|---|---|---|
| dsh-pet 代码 | MIT | 仓库 LICENSE |
| 动画/提示词/源视频 | 允许开源使用，遵循角色形象授权 | 仓库 README「许可」节 |
| 角色形象「大肥鱼」 | **CC BY-NC-SA 4.0**（署名·非商业·相同方式共享） | README 引 bilibili 声明原文：「大肥鱼是遵守CC BY-NC-SA 4.0协议的形象，不可以以任何形式商业化。」 |

## 本项目的使用边界

- **私人学习研究用途，不传播、不商用**（符合 CC BY-NC-SA 的非商业条款）。
- 转换产物 `assets/pets/dsh_whale/frames/` 为派生素材：
  - 仅本地使用；**不推送公开仓库**（推送即构成分发，超出"私人"边界）。
  - 若将来要分发，须整体按 CC BY-NC-SA 4.0 提供并保留本署名。
- 转换管线：`tools/convert_dsh_animations.py`（libvpx-vp9 解 alpha → 全局框裁剪 → 原尺寸 PNG，不降采样）。

## 署名（credit 行，随包携带）

> 动画素材 © PC2005-cloud/dsh-pet · 形象「大肥鱼」CC BY-NC-SA 4.0 · 仅供私人使用，请勿分发