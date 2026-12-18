---
name: darcy-person-picture-cut-skill
description: 人像抠图。当用户提供一张人像图片（png/jpg/jpeg/webp）并要求抠出主体、去除背景、生成透明背景图片时使用。输出保存到原图同目录的 output/ 子文件夹，原图保持不变。
---

# 人像抠图

## 使用场景
用户给出人像图片路径（或在工作目录中放置人像图片）并要求抠图 / 去背景。

## 执行步骤
1. 确认输入图片存在，且扩展名为 .png / .jpg / .jpeg / .webp（大小写不敏感）。
2. 用 Skill 自带 venv 的 Python 运行脚本（全平台通用写法，PowerShell 与 Git Bash 均可）：

   PowerShell:
   ```powershell
   & "C:\Users\DarcyCH\.codebuddy\skills\darcy-person-picture-cut-skill\.venv\Scripts\python.exe" "C:\Users\DarcyCH\.codebuddy\skills\darcy-person-picture-cut-skill\scripts\cutout.py" "<输入图片路径>"
   ```

   Git Bash:
   ```bash
   "C:/Users/DarcyCH/.codebuddy/skills/darcy-person-picture-cut-skill/.venv/Scripts/python.exe" "C:/Users/DarcyCH/.codebuddy/skills/darcy-person-picture-cut-skill/scripts/cutout.py" "<输入图片路径>"
   ```

3. 脚本默认使用人像模型 `u2net_human_seg`，首次运行会自动下载模型（约 176 MB），之后可离线运行。
4. 输出文件：`<输入图片所在目录>/output/<原文件名>.png`（RGBA 透明背景）。原图不会被修改。
5. 把输出路径告诉用户。

## 边缘精修（alpha matting）
- 默认开启 alpha matting 边缘精修，让主体边缘更清晰、减少发虚；不需要额外模型下载。
- 若更看重速度（Alpha matting 会明显变慢），可在命令末尾加 `--no-alpha-matting` 关闭精修，恢复旧的快速抠图行为。
- 三个阈值可通过 CLI 调整：`--fg-threshold`（前景阈值，默认 240）、`--bg-threshold`（背景阈值，默认 10）、`--erode-size`（腐蚀尺寸，默认 10）。参数放在输入图片路径之后，例如：
  ```bash
  "C:/Users/DarcyCH/.codebuddy/skills/darcy-person-picture-cut-skill/.venv/Scripts/python.exe" "C:/Users/DarcyCH/.codebuddy/skills/darcy-person-picture-cut-skill/scripts/cutout.py" "<输入图片路径>" --fg-threshold 240 --bg-threshold 10 --erode-size 10
  ```
- 少数图片 solver 不收敛时，rembg 会自动回退到去色结果，边缘效果可能等同未精修；这是 rembg 内置行为，本 Skill 不做额外处理。

## 风景图处理
- 脚本用 `u2net_human_seg` 的分割结果计算人像主体占比，默认低于 5% 判定为风景图（如风景、街景、建筑）。
- 判定为风景图时**不进行抠图**：不生成输出文件，打印「未检测到人像主体，已跳过」，退出码为 3。
- 若实际人像被误判为风景（或风景被误抠），可用 `--min-subject-ratio <数值>` 调整阈值，例如 0.02 表示 2%、0.1 表示 10%。

## 错误处理
- 退出码：0=成功抠图；2=输入错误（文件不存在/格式不支持）；3=风景图跳过；1=其他失败。
- 文件不存在 / 格式不支持：脚本打印「错误: ...」并以退出码 2 结束，按提示更正输入。
- 模型下载失败：提示用户检查网络，或先执行 `"C:\Users\DarcyCH\.codebuddy\skills\darcy-person-picture-cut-skill\.venv\Scripts\python.exe" -m rembg d u2net_human_seg` 预下载。

## 约束
- 只处理人像，主体必须是人；风景图不抠图、跳过。
- 输出一律 PNG（透明通道），不输出 JPEG。
- 绝不覆盖或删除输入原图。
