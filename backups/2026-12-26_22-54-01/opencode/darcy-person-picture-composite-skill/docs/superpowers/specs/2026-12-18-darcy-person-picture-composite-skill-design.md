# 人像合成技能 设计文档（第二版需求）

| 项目 | 内容 |
|------|------|
| 版本 | v1.3 |
| 日期 | 2026-12-18 |
| 状态 | 按《计划调整清单》修订，待用户确认后作为计划 v2 依据 |
| 技能 ID | `darcy-person-picture-composite-skill`（显示名：人像合成） |
| 开发目录 | `C:\Users\DarcyCH\Documents\OpenCode\人像合成skill` |
| 最终安装位置 | `C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill` |
| 上游技能 | `darcy-person-picture-cut-skill`（人像抠图，负责产出透明底人像 A） |
| 修订依据 | `docs/superpowers/plans/2026-12-18-darcy-person-picture-composite-skill-adjustments.md` |

## 0. 变更记录

- **v1.3（2026-12-18）**：按专业合成视角评估与《计划调整清单》修订，重点补齐“自然、不一眼假”的几何与物理基础：
  1. 新增顶层 `scene` 场景几何段与 `scripts/scene.py` 门禁：地平线、承托面、落脚点在地平线之下、参考人物尺度校验、无遮挡声明；不兼容场景（含遮挡穿插）拒绝合成，范围诚实收窄为“摆放区无前景遮挡”；
  2. 重打光改为线性光、保留明暗形体的低强度 dodge/burn；渗边改为采样模糊后的 B 局部颜色并 screen 加光；轮廓光改加光；雾感加线性光 veiling glare 与纵向渐变 `atmosphere.gradient`；
  3. 阴影物理化：接触阴影由真实轮廓落地线生成、投射阴影沿地面投影且远端更虚更淡、合成改为线性光乘法衰减（保 B 纹理）；倒影加纵向压缩、渐进模糊、反光面 `surface_rect`；阴影接口改为 `ShadowLayers(attenuation: ShadowField, reflection: Layer)`；
  4. S2 放置改为预乘 alpha 缩放/旋转再反预乘，杜绝透明区脏色渗边；
  5. 引入色彩管理（ICC→sRGB）与线性光工作流（`srgb_to_linear/linear_to_srgb/white_balance_gains`）；`skin.protect` 默认 0.35 且分档保护；肤色阶段新增 `skin.temperature`；重写肤色蒙版（深/暖光肤色可检出、非肤色区严格为 0）；
  6. 统一角度语义为**光源方位角（主光来向）**；`color_context` 移到 S1 之后并支持 ROI 掩码；阶段顺序调整为 S9 `edges` → S10 `texture` → S11 `lighting_edges` → S12 `shadows`；
  7. 质检指标方法学修正：`quality.compute_stats` 唯一来源、before/after 同几何可比、B 用 ROI/局部邻域、0 分母返回 None、`halo_index` 改为距离场内/外带并新增 `fringe_chroma_index`、`skin_delta_e` 更名 `skin_shift_delta_e`，全部指标降级为参考提示；
  8. 新增性能基准任务与真实素材校准（≥6 类场景）任务；计划同步改写为 v2（23 个任务）。
- v1.2（2026-12-18）：拆分为 S1~S12 独立阶段（一阶段一模块一纯函数一独立测试、默认参数不改输入），新增 FR-20、NFR-12、AC-24。
- v1.1（2026-12-18）：扩充专业参数体系（影调/色彩/肤色/光影/质感/边缘/阴影/质检指标）。
- v1.0（2026-12-18）：初版，基于用户第二版需求与三项确认选择编写。

## 1. 背景与意图

用户是图片处理小白，已能用“人像抠图”技能得到透明背景人像 A。现在需要一个可反复使用的 OpenCode 技能：
把抠好的人像 A 与另一张图片 B（风景、室内、街景，或含其他人像）合成为新图，合成后**自然、不突兀、不一眼假**。

技能由 AI 完成：看图与场景几何判定 → 给构图方案和预览 → 匹配影调/色彩/肤色/环境色/光影/雾感/质感/边缘/阴影倒影 → 质检复核 → 交付；
用户可自然语言微调（“再靠右一点”“人再小一点”“太亮了”“光从左边来”）。**A、B 原图绝不修改**，结果永远写入新文件；全流程本地离线。

## 2. 目标

- 输入：A = 透明底 RGBA PNG 人像（真实人类）；B = png/jpg/jpeg/webp 真实场景图（可含人像）。
- 输入默认目录（2026-12-19 变更，详见 `2026-12-19-default-input-output-directories-design.md`）：B 默认来自 `<父目录>\原图`，A 默认来自 `<父目录>\Output\抠图`；`--portrait`/`--background` 仍显式传入。
- 输出：合成后的新 PNG，默认写到 `<父目录>\Output\合成\<A主名去掉末尾_抠图>__<B主名>_合成.png`（A 去后缀后为空或本无 `_抠图` 时保留原主名），重名自动 `_2`、`_3`；A、B 字节级不变（SHA-256 一致）。
- **AI 先出构图方案**：技能分析 B 的构图、透视（地平线、承托面、参考尺度、遮挡情况）、光源方向，填写 `scene` + `placement` + 融合参数并生成预览；用户可自然语言微调。
- **场景兼容门禁**：只有通过 `scene` 硬校验（摆放区无遮挡、落脚点在地平线下、尺度与参考人物一致、承托面与阴影/倒影设置一致）才合成；不兼容场景明确拒绝并说明原因。
- **本地算法融合**：本地 Python 算法匹配 A 与 B 的几何、影调、色彩、肤色、环境色、光影、雾感、质感、边缘、阴影/倒影；**不使用生成式 AI 改脸或重绘**，人物身份不变。
- **专业质检指标量化（参考提示）**：`compose.py --report` 输出调前/调后 A 与 B 的指标差、光晕指数、彩边指数、肤色漂移 ΔE；指标仅作定位提示与警告，自动迭代以看图复核为准。
- 技能自动复核，最多自动迭代 3 轮；仍不理想时如实说明问题与建议，不谎称成功。
- 输出中文报告：成品路径、构图与参数、质检指标、原图未改、警告、局限。
- 首次安装需联网装 Python 依赖（不需要下载大模型）；之后可离线使用；全局安装，所有项目/会话可用。
- 执行模型必须支持图片输入（能“看图”）；看不到图时停止，禁止盲合。

## 3. 非目标

- 不做 GUI/网页/拖拽 `.bat` 入口。
- 不做视频、动图；不重新抠图（A 必须是透明底 PNG，否则引导先用“人像抠图”技能）。
- 不改人物五官、脸型、身材、表情、发型、服装；不做美颜、瘦脸、换脸、生成式重绘。
- **不做遮挡穿插**：A 永远叠在 B 最前层；不处理“A 被 B 中人物/物体/桌沿/栏杆/草丛挡住”；摆放区存在前景遮挡时换位置或拒绝合成。
- 不替换、删除或美化 B 中已有的人物与物体；B 中人物仅作背景与尺度参照。
- 不做大幅透视/姿态重构、3D 姿态匹配、肢体变形、骨骼调整；仅允许整体缩放、平移、水平翻转、小角度旋转。
- 不模拟镜头色差、镜头畸变校正、HDR 多张合成。
- 不上传图片到云端，不调用云端 API；不自动创建桌面快捷方式。

## 4. 反目标（即使跑通也算失败）

- 修改、覆盖、移动或删除原图 A 或 B。
- 未经用户明确同意覆盖已有输出文件。
- 未先写失败测试就编写生产代码；未实际看图、未运行验证就声称完成。
- 在场景几何/遮挡不兼容时仍强行合成；对不存在的地平线随口填写 `scene` 后交付。
- 合成结果边缘有明显白边/彩边/旧背景色边、人物悬浮无阴影、脚底未落地、比例明显违和、肤色明显偏色、
  明暗/色温/光向与 B 明显割裂、质感明显不匹配，却当作成功交付。
- 生成式修改人物面部导致“不像本人”。
- 看不到图片（无视觉能力）却盲合，或无视觉时编造看图结论。

## 5. 方案对比与已确认的选择

| 决策点 | 选项 | 结论 | 理由 |
|--------|------|------|------|
| 交付形态 | 独立新技能 / 扩展抠图技能 / 只写文档 | **独立新技能** | 用户已选；两技能各管一件事 |
| 技术路线 | 本地算法融合 / 生成式 AI 重绘 / 混合 | **本地算法融合** | 用户已选；离线、免费、可重复、不改脸 |
| 构图方式 | AI 先出方案再微调 / 全自动 / 用户指定 | **AI 先出方案再微调** | 用户已选；兼顾小白省事与可控 |
| 参数调整对象 | 只调 A / 调 A 并允许轻微统一调 B | **以 A 为主，B 允许轻微统一调色（默认 0）** | B 是场景基准 |
| 阴影处理 | 忽略阴影 / 接触阴影 + 投射阴影 + 倒影 | **接触阴影 + 可选投射阴影 + 可选倒影（乘法衰减，保 B 纹理）** | 阴影与接触感是“不悬浮”的关键，但必须符合物理 |
| 场景兼容 | 任意场景硬合 / 几何门禁与拒做 | **几何门禁 `scene` + 不兼容拒做（诚实收窄范围）** | 透视/遮挡不匹配是“一眼假”的头号来源，宁拒不合 |
| 工作色彩空间 | 全程 sRGB 编码直接算 / 线性光工作流 | **sRGB 编码存贮 + 光运算线性化 + ICC→sRGB** | 曝光/白平衡/加光/阴影乘法在线性光才物理正确 |
| 参数体系 | 基础调色 / 专业合成参数体系 | **专业合成参数体系（v1.3 修订）** | 按影调/色彩/肤色/环境色/光影/雾感/质感/边缘/阴影/质检系统化 |
| 运行环境 | 独立 `.venv` | **沿用上游做法：技能目录内独立 `.venv`** | 不污染系统 Python |

放弃的方案及原因：生成式重绘（改身份、需联网/显卡）、云端 API（隐私、需密钥）、OpenCV 全家桶（无必要、轮子风险）、纯自动一步到位（构图不合心意）、仅基础 4 参数（无法处理光向/环境色/质感）、无遮挡处理却硬做通用场景（必然露馅）。

## 6. 用户与使用场景

- 用户画像：Windows 10；只说自然语言，不敲命令；以 OpenCode 对话使用为主。
- 场景 A（换背景/旅行打卡）：A 是抠好人像，B 是风景/街景/室内照片 → 人像自然放进场景。
- 场景 B（合影/同框）：B 本身已有人物 → A 放到 B 的空位，比例与 B 中人物协调，不遮挡 B 的主要人物；摆放区有他人身体/前景遮挡时换位或拒绝。
- 场景 C（微调）：看预览后说“靠右一点 / 小一点 / 颜色太冷了 / 阴影太重 / 光从左边来 / 背景调暖一点”，技能改参数重出。
- 场景 D（多轮保存）：满意后输出最终文件到 `<父目录>\Output\合成`（默认文件名见 §2/FR-13），原图不动。

## 7. 术语

- **A（人像图）**：透明底 RGBA PNG，前景是真实人类（单人；多人抠图结果按整体处理）。
- **B（背景图/场景图）**：被合成进去的底图，可包含人物。
- **主体包围盒**：A 的 alpha 通道 `alpha ≥ 128` 像素（剔除面积小于最大连通块 1% 的离群块）的最小外接矩形。用于构图缩放与定位。
- **scene（场景几何引导）**：AI 看图后填写的场景几何事实：`surface`（承托面类型）、`horizon_y`（地平线/视线高度）、`occlusion_clear`（摆放区及轮廓是否无前景遮挡）、`scale_reference`（可选，B 中可作尺度参照的站立人物头顶/脚底 y 与相对身高）。
- **光源方位角（主光来向）**：所有 `*.angle_deg` 的统一语义：0°=正上方来光，90°=画面右侧来光，-90°=左侧，180°=正下方；阴影投射方向取反（光从右来 → 影向左）。
- **线性光工作流**：阶段输入/输出为 sRGB 编码 float32 [0,1]；曝光、白平衡增益、打光、渗边、雾感、阴影衰减、图层叠加等光运算先转线性光（`srgb_to_linear`）计算，再回编码（`linear_to_srgb`）；输出限幅保色相。
- **构图方案（placement）**：人像位置、大小、翻转、小角度旋转等几何参数。
- **融合参数**：影调、色彩、肤色、环境色、重打光、雾感、质感、边缘、渗边/轮廓光、阴影/倒影参数总称。
- **专业质检指标（match_metrics）**：调前/调后可比指标与警告，仅作参考提示。
- **一眼假**：边缘白边/彩边、悬浮无影、脚底未落地、比例/透视违和、光影方向不一致、色温割裂、质感不匹配等明显拼贴痕迹。

## 8. 交付物与目录结构

```text
人像合成skill/
├── SKILL.md                         # 技能说明与工作流（中文）
├── requirements.txt                 # pillow / numpy / scipy / scikit-image
├── setup.bat                        # 一键创建 .venv 并安装依赖（不含模型下载）
├── scripts/
│   ├── __init__.py
│   ├── core.py                      # I/O、ICC→sRGB、线性光/限幅工具、颜色、肤色蒙版、包围盒、Layer/ColorContext、命名
│   ├── params.py                    # 参数 dataclass、SceneGuide、plan 解析/校验/限幅/序列化
│   ├── scene.py                     # S0 场景几何门禁：suggest_height_ratio / check_scene
│   ├── quality.py                   # S14 只读质检指标（compute_stats 唯一来源）
│   ├── inspect_images.py            # 统计分析与调参建议 CLI（复用 quality.compute_stats）
│   ├── compose.py                   # CLI 入口 + 按固定顺序编排各阶段 + 线性光合成
│   └── stages/                      # 分阶段流水线：一阶段一模块、独立测试
│       ├── __init__.py
│       ├── background.py            # S1 背景微调
│       ├── placement.py             # S2 人像几何放置（预乘 alpha）
│       ├── tone.py                  # S3 影调
│       ├── color.py                 # S4 色彩基础与肤色保护
│       ├── skin.py                  # S5 选择性肤色调整（含肤色白平衡）
│       ├── ambient.py               # S6 环境色融入
│       ├── relight.py               # S7 方向性重打光（线性光、保留形体）
│       ├── atmosphere.py            # S8 大气雾感（线性光 veiling glare + 渐变）
│       ├── edges.py                 # S9 蒙版与边缘处理
│       ├── texture.py               # S10 质感（clarity/锐化/景深/颗粒）
│       ├── lighting_edges.py        # S11 环境光渗边与轮廓光（采样 B、加光）
│       └── shadows.py               # S12 阴影与倒影（乘法衰减场 + 倒影图层）
├── tests/
│   ├── fixtures/                    # 合成小图（脚本生成）
│   ├── helpers.py                   # 测试辅助与 scene 方案构造
│   ├── test_core.py  test_params.py  test_scene.py  test_quality.py
│   ├── test_inspect_images.py  test_compose.py  test_compose_cli.py
│   ├── test_skill_docs.py  test_performance.py  test_integration.py
│   └── stages/                      # 每个阶段一个独立测试文件
│       ├── test_background.py  test_placement.py  test_tone.py  test_color.py
│       ├── test_skin.py  test_ambient.py  test_relight.py  test_atmosphere.py
│       ├── test_edges.py  test_texture.py  test_lighting_edges.py  test_shadows.py
└── docs/
    ├── superpowers/specs/2026-12-18-darcy-person-picture-composite-skill-design.md   # 本文档
    ├── superpowers/plans/2026-12-18-darcy-person-picture-composite-skill.md          # 计划 v2
    ├── superpowers/plans/2026-12-18-darcy-person-picture-composite-skill-adjustments.md  # 调整清单
    └── verification/2026-12-18-…-calibration.md / …-verification.md                 # 校准记录与验证报告
```

全局安装（`.venv` 安装时生成，不复制 `docs`、`tests`）：

```text
C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill\
├── SKILL.md  requirements.txt  setup.bat  .venv\
└── scripts\  __init__.py  core.py  params.py  scene.py  quality.py  inspect_images.py  compose.py
    └── stages\  12 个阶段模块
```

SKILL.md frontmatter：`name: darcy-person-picture-composite-skill`；`description` 写明触发场景（把透明底人像合成到另一张图片/换背景/合影/P 到一起/调色融合）与限制（A 须为真实人类透明底 PNG；摆放区须无前景遮挡；绝不改原图；本地离线；需要能看图的模型）。

## 9. 技能工作流（SKILL.md 要求执行者遵循）

### 9.1 环境检查

1. 技能目录 = SKILL.md 所在目录（下称 `<技能目录>`）。
2. 检查 `<技能目录>\.venv\Scripts\python.exe` 是否存在；不存在则停止，请用户双击运行 `setup.bat`。不要改用系统 Python。
3. 技能依赖图片输入能力：当前模型看不到图片时立即停止，请用户换支持视觉的模型，禁止盲合。

### 9.2 确认图片路径

- 向用户确认 A、B 的真实文件路径（支持中文、空格路径）；聊天附件拿不到路径时索要路径或经同意另存副本；不得假设附件未被压缩。

### 9.3 视觉门禁（必须）

- 用看图工具打开 A、B；看不到图立即停止。
- A 检查：
  - 必须是透明底 PNG 且确实透明（`inspect_images.py` 校验 alpha：全不透明或无 alpha → 拒绝，提示先用“人像抠图”技能抠图）。
  - 主体必须是真实人类；非人类拒绝并说明看到的主体类型。
  - 通过后用 1~2 句说明 A 中是谁、服饰、光线方向/色温/清晰度等观感。
- B 检查并形成 `scene` 事实：
  - 可解码、非损坏；任意真实场景均可（可含人像），但必须能通过 `scene` 门禁。
  - 说明 B 的场景、时间感、光源方向与软硬、色温、景深、主色调、是否有其他人物。
  - **必须判断并记录**：承托面 `surface`（`ground` 地面/地板、`wall` 墙面或背景板、`none` 无承托面）；地面场景的地平线/视线高度 `horizon_y`（0~1）；**摆放区域及其轮廓周围是否无前景遮挡** `occlusion_clear`；如有站立的 B 人物可作尺度参照，记录 `scale_reference`（头顶 `head_y`、脚底 `feet_y`、相对身高 `relative_height`，默认 1.0）。
  - **若摆放区不可避免被 B 的前景物体/他人身体遮挡（桌沿、栏杆、草丛、人群前排等），或无法判断地平线与遮挡情况：不得猜测填值，应换位置或明确拒绝合成并说明原因。**
  - B 含人像时：A 叠在最前层；构图应避开 B 中主要人物与主体（除非用户明确要求，仍须确保不被遮挡）。

### 9.4 运行图片分析

```powershell
& "<技能目录>\.venv\Scripts\python.exe" "<技能目录>\scripts\inspect_images.py" "<A绝对路径>" "<B绝对路径>" [--roi "x0,y0,x1,y1"] [--json]
```

- 输出 A 前景与 B（全图/ROI）的统计指标（10.1、11.1）和调参建议初值，供 AI 与视觉观察互相印证。
- 统计只是参考，不盲信；最终参数由 AI 结合看图判断（尤其主光方向、阴影是否该加、肤色是否自然）。

### 9.5 构图方案与预览

1. AI 根据 B 的构图、透视（`horizon_y`、`surface`、参考尺度）、遮挡情况、已有主体位置、光源方位角，填写 `scene`、`placement` 与融合参数，写入方案 JSON（10.3、11.2）；若给了 `scale_reference`，用 `scene.suggest_height_ratio` 结果作 `height_ratio` 初值。
2. 用 `compose.py` 输出预览图到临时目录（默认 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\` 下），不污染用户目录；向用户展示预览并说明方案（例如“人像放在画面右侧三分之一处，高度约占画面 52%，脚底落在石板路上、位于地平线之下，主光从右上方来，已加接触阴影和向左的投射阴影”）。
3. 若 `scene` 门禁报“场景不兼容”错误：如实转述原因，换位置或请用户换一张 B；不得伪造 `scene` 字段绕过门禁。
4. 用户可自然语言微调；AI 把语言映射为参数修改（11.3）并重新生成预览；用户说“可以/保存”后进入定稿。

### 9.6 结果复核与自动迭代（必须）

AI 用看图工具打开预览/成品，对照 9.7 清单逐项检查，同时读取 `compose.py --report` 的质检指标（11.4）：指标超参考阈值会打印警告，AI 据此定位要复核的区域并重出，**最多自动迭代 3 轮**；每轮按 11.3 第 0 条只改一组参数，重出确认后再改下一组；指标只是提示，**以看图复核为准，不机械追指标**；3 轮后仍不达标则停止并如实说明具体问题与建议。不得把明显“一眼假”的结果说成成功。

### 9.7 质量复核清单

1. **构图与落地**：人物大小与 B 场景/其他人物比例合理（与参考人物尺度一致）；脚底/承托边落在地面/墙面合理位置，位于地平线之下，不悬空；无异常切头切脚、水平线不歪。
2. **遮挡关系**：A 轮廓未被 B 中物体/人物以不合理方式“该挡未挡”（若发现摆放区应有前景遮挡而未被挡，说明场景不兼容，应换位置或拒绝，而非继续修图）。
3. **边缘**：无明显白边、彩边、旧背景色晕、锯齿、硬切；发丝与衣物边缘过渡自然；深/浅背景上都无镶边。
4. **光影方向**：受光面/背光面方向与 B 主光一致；明暗过渡合理；逆光/环境反光时边缘有合理轮廓光（不夸张）。
5. **影调**：明暗、对比度、高光/阴影层次与 B 协调；人像不“发光”“发闷”“过灰/死黑”。
6. **色彩与肤色**：肤色自然，无明显偏青/偏橙/偏绿；色温与 B 协调；整体饱和度不突兀；亮部/暗部有环境色融入感（非死灰调）。
7. **阴影与接触**：人物底部与承接面有接触阴影，不悬浮；投射阴影方向与光源相反、近实远虚、远端更淡、非纯黑死硬；光滑反光面倒影合理（若开启）。
8. **质感**：清晰度、颗粒粗细与 B 接近；无“贴纸感”“高清大图贴进低清糊图”；景深过渡合理。
9. **身份与完整性**：人物五官、服饰、体型与 A 一致，未变形未重绘；A 主体在成品中合理可见（允许用户认可的出画裁切）。

### 9.8 定稿输出与汇报

- 用 `compose.py` 输出到最终路径（默认 `<父目录>\Output\合成\<A主名去掉末尾_抠图>__<B主名>_合成.png`；重名自动 `_2`、`_3`；`--output` 可覆盖；不覆盖已有输出，除非用户明确同意并传 `--force`）。
- 汇报（中文）：成品绝对路径；构图方案与 `scene` 依据（承托面/地平线/落脚点/参考尺度/无遮挡确认）；A 调整的参数及直观说明；B 是否轻微统一调色（默认不动）；质检指标摘要（调前/调后偏差、光晕/彩边指数、肤色漂移 ΔE，注明仅供参考）；原图 A、B SHA-256 校验结果；任何警告；复核结论与局限（如“本技能不支持遮挡穿插”“未做镜头畸变校正”）。

### 9.9 失败处理

- 未安装环境 → 提示运行 `setup.bat`；A 不是透明底 PNG → 引导先用“人像抠图”技能。
- A 非人类 / 看不到图片 → 拒绝处理并说明原因。
- `scene` 门禁拒绝（缺 scene、缺地平线、脚在地平线上、与参考尺度偏差过大、摆放区有遮挡或未确认无遮挡、`surface=none` 却开阴影/倒影）→ 如实说明原因，换位置或换图，不得绕过。
- 格式不支持、文件损坏、不存在、参数错误 → 转述中文错误，退出码非 0。

## 10. 脚本规格

### 10.1 `inspect_images.py`

```text
inspect_images.py <A人像图> <B场景图> [--roi "x0,y0,x1,y1"] [--json]
```

- 校验 A 为 PNG 且含有效透明通道（存在透明像素且非全透明）；校验 B 可解码；否则中文错误、退出码非 0。
- 统计函数统一复用 `scripts/quality.py` 的 `compute_stats`（单一实现，不在本文件重复定义）：
  - A 前景（alpha ≥ 128 的像素）：包围盒（`alpha ≥ 128` 且剔除面积小于最大连通块 1% 的离群块）、前景占比、亮度 L* 均值、对比度、饱和度（chroma）、色温倾向（b* 均值）、平均 RGB、肤色占比与肤色平均 Lab/RGB、锐度、噪点。
  - B：全图同指标；`--roi`（归一化 0~1 矩形，`x0<x1`、`y0<y1`）另输出 ROI 指标；`color_context`（可选 ROI 掩码）给出亮部平均色、暗部平均色、主色调，返回 `#RRGGBB` 与 RGB 三元组。
- 调参建议（`suggestions`，仅参考初值）：`exposure_ev = clip(-0.02·ΔL*, ±1.5)`、`contrast`、`saturation`、`temperature = clip(-3.0·Δb*, ±60)`、`blacks`、`highlights`、`shadows`、`sharpness`、`grain_strength`、`ambient_color`、`ambient_shadows_color`、`light_wrap_color`（仅供参考，实际由 S11 采样 B 局部）、`atmosphere_color`、`skin_luminance`、`skin_saturation`；**不给出** `relight.angle_deg`、`cast_shadow.angle_deg`、`rim_light.angle_deg` 等光向/几何建议（必须由 AI 看图填写）。其中色温系数 `-3.0` 为任务 22 真实素材校准结果：S4 白平衡对前景平均 b* 的实测响应约 0.18~0.21 b*/单位，原 `-0.8` 系数一次仅校正约 15% 色温差（S04 建议 +7.43 无法脱离 Δb* 警告），`-3.0` 一次约校正 55%~60%，其余留给视觉复核微调；`ΔL*`、`Δb*` 等均指 A 前景均值减 B（ROI 或全图）均值。
- 默认输出中文摘要；`--json` 输出合法 JSON（键：`portrait`、`background`、`suggestions`）；UTF-8 输出；参数错误 argparse 返回 2，业务错误打印 `错误: ...` 返回 1。
- 性能：12MP 图片 ≤ 5 秒。

### 10.2 `compose.py`

```text
compose.py --portrait A --background B --plan plan.json [--output OUT.png]
           [--report report.json] [--roi "x0,y0,x1,y1"] [--force]
```

- 输入校验同 10.1；**必须提供 `--plan`**（含 `scene`、`placement` 等；缺 `--plan` 打印中文错误并返回 1），无 `--plan` 不再使用“可直接合成”的默认值。
- 输出路径不得等于 A 或 B；默认输出到 `<父目录>\Output\合成\<A主名去掉末尾_抠图>__<B主名>_合成.png`（`<父目录>` 取技能目录真实路径的上一级），重名自动 `_2`、`_3`；`--output` 显式路径优先；先写同目录临时文件再原子替换；失败不留下半成品 `.tmp`；成功后重新计算 A/B SHA-256 必须与处理前一致，否则报错。
- **分阶段流水线（强制）**：一阶段 = `scripts/stages/` 下一个模块（一个纯函数）+ 一个独立测试文件；输入输出 float32 不就地修改入参；阶段只读取自身参数与只读上下文（调色后 B 的 ROI 色参考等），禁止跨阶段共享可变状态；除 S2 几何放置外，参数全默认时原样返回输入（误差 ≤ 1e-6）。
- 固定顺序（不得调换；调整顺序须先改本文档并重新确认）：

| 阶段 | 模块 | 只做什么 | 输入 → 输出 |
|------|------|----------|-------------|
| S0 输入校验与场景门禁（编排） | `compose.py` + `scene.py` | 读入 A/B、EXIF 转正、ICC→sRGB、格式与透明底校验、记录 SHA-256、解析校验 plan；`check_scene` 硬校验（缺 scene/缺地平线/落脚点不低于地平线+0.03/尺度偏差 >25%/遮挡未确认/`surface=none` 开阴影倒影 → 拒绝）；`scene_warnings(plan)` 生成非阻断场景警告（如 `surface=wall` 开启倒影时提示可能不符合真实透视），并入 report 的 `warnings` | 文件路径 + plan → A 原图 RGBA + B 原图 RGB + 参数；不通过抛 `UserError("场景不兼容，已拒绝合成：…")` |
| S1 背景微调 | `stages/background.py` | 只做 `background_grade`（B 轻微统一调色；曝光/白平衡在线性光） | B → B1 |
| S2 人像放置 | `stages/placement.py` | 只做 `placement`：按主体包围盒缩放、按 `center_x/bottom_y` 定位、翻转、旋转；**预乘 alpha 重采样后反预乘**；越界自然裁切；`scale > 1.2` 警告 | A + B 尺寸 + placement → A_layer（紧凑 Layer，含 x/y） |
| S3 影调 | `stages/tone.py` | 只做 `exposure_ev / contrast / highlights / shadows / whites / blacks / gamma`（曝光在线性光） | A_layer → A_layer |
| S4 色彩基础 | `stages/color.py` | 只做 `temperature / tint / saturation / vibrance / hue_shift`，并按 `skin.protect`（默认 0.35）分档保护：白平衡保护 ≤30%×protect、饱和/色相保护 ≤70%×protect | A_layer → A_layer |
| S5 肤色 | `stages/skin.py` | 只做选择性肤色调整 `skin.temperature / hue_shift / saturation / luminance`（只作用在肤色蒙版支撑区） | A_layer → A_layer |
| S6 环境色融入 | `stages/ambient.py` | 只做分离色调 `ambient.strength / color / shadows_strength / shadows_color`（null 用上下文亮/暗部色；线性光混合） | A_layer + context → A_layer |
| S7 方向性重打光 | `stages/relight.py` | 只做 `relight.enabled / angle_deg / strength`：线性光、低强度、保留明暗形体的 dodge/burn（`ev = 0.5×strength×g×form`） | A_layer → A_layer |
| S8 大气雾感 | `stages/atmosphere.py` | 只做 `atmosphere.strength / color / gradient`：线性光 veiling glare + 纵向渐变 | A_layer + context → A_layer |
| S9 蒙版与边缘 | `stages/edges.py` | 只做 `edge.matte_cleanup / choke_px / feather_px / decontaminate`（顺序：清理→距离场收缩→羽化→内侧前景色去污） | A_layer → A_layer |
| S10 质感 | `stages/texture.py` | 只做 `clarity / sharpness / dof_blur_px / dof_focus_y / dof_range / grain_strength / grain_size_px`（锐化与颗粒在清边之后；颗粒亮度相关+轻微色噪；景深渐变） | A_layer → A_layer（`seed` 固定可复现） |
| S11 边缘光效 | `stages/lighting_edges.py` | 只做 `light_wrap.*`（采样模糊后的 B 局部、线性光 screen）与 `rim_light.*`（线性光 screen、方向余弦权重） | A_layer + B1 + 图层偏移 + context → A_layer |
| S12 阴影与倒影 | `stages/shadows.py` | 只生成阴影衰减场与倒影图层：`build_shadow_layers(...) -> ShadowLayers(attenuation: ShadowField\\|None, reflection: Layer\\|None)`；**不修改 A 图层** | A_layer + B1 尺寸 + context → ShadowLayers |
| S13 合成输出（编排） | `compose.py` | 线性光合成：`lin_bg × (1 - atten)` 乘法衰减 → 倒影 alpha-over → 人像 alpha-over → 回编码 → RGB PNG；原子写出；SHA-256 复核；中文摘要 | B1 + ShadowLayers + A_layer → 成品 PNG |
| S14 质检（只读） | `quality.py` | `evaluate_match(placed_before, placed_after, B1, 成品, roi)`：调前=仅放置后的 A 图层，调后=S11 后 A 图层（同几何可比）；B 统计用 ROI，未给则用人像 bbox 外扩 25% 的局部邻域；输出指标与参考警告，不改像素 | Layer ×2 + B1 + 成品 → match_metrics + warnings |

- **上下文计算时机**：S1 之后立即用 ROI 掩码（无 ROI 用整图）对 B1 计算 `color_context`，S6/S8/S11/S12 共用这一份只读上下文；`light_wrap` 另外直接采样 B1 局部。
- **角度语义**：`relight.angle_deg`、`rim_light.angle_deg`、`cast_shadow.angle_deg` 全部为**光源方位角（来向）**，见 §7。
- 所有参数越界自动限制到合法范围并打印中文警告（未知字段/类型错误/非法 JSON 直接报错）。不访问网络；不修改输入文件。

### 10.3 方案 JSON（plan）结构

`--plan` 必填；未给出的字段取默认值。`scene` 段必填（见 §9.3 与 10.2 门禁）。

```json
{
  "version": 1,
  "scene": {
    "surface": "ground",
    "horizon_y": 0.45,
    "occlusion_clear": true,
    "scale_reference": {
      "head_y": 0.25,
      "feet_y": 0.80,
      "relative_height": 1.0
    }
  },
  "placement": {
    "center_x": 0.5,
    "bottom_y": 0.92,
    "height_ratio": 0.6,
    "flip_horizontal": false,
    "rotate_deg": 0.0
  },
  "portrait_adjust": {
    "exposure_ev": 0.0,
    "contrast": 0.0,
    "highlights": 0.0,
    "shadows": 0.0,
    "whites": 0.0,
    "blacks": 0.0,
    "gamma": 1.0,
    "clarity": 0.0,
    "temperature": 0.0,
    "tint": 0.0,
    "saturation": 0.0,
    "vibrance": 0.0,
    "hue_shift": 0.0,
    "sharpness": 0.0,
    "grain_strength": 0.0,
    "grain_size_px": 1.5,
    "dof_blur_px": 0.0,
    "dof_focus_y": 0.25,
    "dof_range": 0.5
  },
  "skin": {
    "protect": 0.35,
    "temperature": 0.0,
    "hue_shift": 0.0,
    "saturation": 0.0,
    "luminance": 0.0
  },
  "ambient": {
    "strength": 0.0,
    "color": null,
    "shadows_strength": 0.0,
    "shadows_color": null
  },
  "relight": {
    "enabled": false,
    "angle_deg": 0.0,
    "strength": 0.0
  },
  "light_wrap": {
    "enabled": false,
    "strength": 0.2,
    "width_px": 16.0
  },
  "atmosphere": {
    "strength": 0.0,
    "color": null,
    "gradient": 0.0
  },
  "edge": {
    "feather_px": 0.0,
    "choke_px": 0.0,
    "decontaminate": 0.0,
    "matte_cleanup": 0.0
  },
  "contact_shadow": {
    "enabled": false,
    "opacity": 0.45,
    "blur_px": 18.0,
    "offset_y_px": 4.0
  },
  "cast_shadow": {
    "enabled": false,
    "angle_deg": 0.0,
    "length_ratio": 0.8,
    "opacity": 0.35,
    "blur_px": 20.0
  },
  "reflection": {
    "enabled": false,
    "opacity": 0.25,
    "length_ratio": 0.35,
    "blur_px": 6.0,
    "fade": 0.85,
    "squash": 0.6,
    "surface_rect": null
  },
  "rim_light": {
    "enabled": false,
    "strength": 0.3,
    "angle_deg": 0.0,
    "width_px": 12.0,
    "color": null
  },
  "background_grade": {
    "exposure_ev": 0.0,
    "contrast": 0.0,
    "saturation": 0.0,
    "temperature": 0.0
  },
  "notes": ""
}
```

- 坐标/比例均相对成品画布（B 的宽高）；`color` 为 `#RRGGBB` 或 `null`（null 表示自动：亮/暗部色取 S1 后 B1 的上下文，渗边直接采样 B1 局部）。
- `scene`：`surface` 必填，取 `ground`（地面/地板/草地等可站立承托面）、`wall`（贴墙/背景板/无地面的平面背景）、`none`（无承托面拼贴）；`horizon_y` 为 0~1 归一化 y（`ground` 时必填；`ground` 且 `bottom_y ≤ horizon_y + 0.03` 拒绝）；`occlusion_clear` 必填布尔且必须为 `true`；`scale_reference` 可选（`head_y`/`feet_y` 0~1 且 `feet_y > head_y`，`relative_height` 0.5~1.5 默认 1.0）。`surface=none` 时 `contact_shadow.enabled`、`cast_shadow.enabled`、`reflection.enabled` 必须为 false，否则拒绝；`surface=wall` 且开倒影给出警告。
- `reflection.surface_rect`：`null` 或归一化 `[x0, y0, x1, y1]`（`0≤x0<x1≤1`、`0≤y0<y1≤1`），超出范围的倒影被裁掉。
- `ambient.color/shadows_color`、`rim_light.color` 为 `#RRGGBB` 或 `null`；`notes` 为可选中文说明字符串；`background_grade` 幅度受限（曝光 ±0.3EV，其余 ±0.3，温度 ±30）。
- 未知字段、错误类型（含用数字/布尔冒充）、非法 JSON 给出中文 `PlanError`；数值越界自动限制并追加中文警告。

## 11. 专业 P 图参数体系（AI 调参依据）

### 11.1 分析指标（inspect 输出，`quality.compute_stats` 单一实现）

| 指标 | 含义 | 用途 |
|------|------|------|
| 平均亮度 L* / 对比度 / 饱和度 / 色温倾向 b* | Lab 统计（0~100 / L* 标准差 / 平均 chroma / b* 均值） | 影调与色彩初值 |
| 锐度 / 噪点 | 梯度能量 / 高频残差标准差 | 质感匹配初值 |
| 平均 RGB、肤色占比与肤色平均 Lab/RGB | 前景统计（肤色为启发式，供参考） | 肤色与配色参考 |
| 主体包围盒 / 前景占比 | A 构图基准 | 缩放与定位 |
| B 亮部平均色 / 暗部平均色 / 主色调 | `color_context(rgb, mask)`（可 ROI） | ambient、atmosphere 颜色参考；渗边自行采样 B 局部 |
| `--roi` | 归一化矩形 | 建议传人像所在区域，统计更贴近 |

### 11.2 融合参数总表

#### A. 场景（scene，门禁输入，必填）

| 参数 | 范围（默认） | 专业含义 |
|------|--------------|----------|
| `scene.surface` | `ground`/`wall`/`none`（必填） | 承托面类型：地面/地板/草地；墙面/背景板；无承托面拼贴 |
| `scene.horizon_y` | 0~1（`ground` 必填） | 地平线/视平线在画面高度的位置；站立人物脚底必须在其下方（`bottom_y > horizon_y + 0.03`） |
| `scene.occlusion_clear` | 布尔（必填，须 true） | 摆放区及轮廓无前景遮挡；缺失或 false 时拒绝 |
| `scene.scale_reference.head_y` / `.feet_y` | 0~1 且 `feet_y > head_y` | B 中站立的尺度参照人物的头顶/脚底 y，用于推导 `height_ratio` |
| `scene.scale_reference.relative_height` | 0.5~1.5（1.0） | 参照人物真实身高 ÷ A 人物真实身高；`suggest_height_ratio = relative_height × (bottom_y - horizon_y)/(feet_y - horizon_y)`，与 `height_ratio` 偏差 >25% 拒绝 |

#### B. 构图（placement）

| 参数 | 范围（默认） | 专业含义 |
|------|--------------|----------|
| `center_x` | 0~1（0.5） | 人像包围盒中心在 B 宽度的位置 |
| `bottom_y` | 0~1（0.92） | 人像包围盒底边在 B 高度的位置（决定“站哪”/是否出画） |
| `height_ratio` | 0.05~1.5（0.6） | 人像包围盒高度占 B 高度的比例；有参考人物时取 `suggest_height_ratio` 为初值 |
| `flip_horizontal` | 布尔（false） | 水平翻转 |
| `rotate_deg` | -10~10（0） | 轻微旋转，贴合地面坡度/构图 |

> 放置阶段内部做**预乘 alpha** 缩放/旋转后反预乘，透明区残留色不参与插值。

#### C. 影调（Tone）

| 参数 | 范围（默认） | 专业含义 |
|------|--------------|----------|
| `exposure_ev` | -2~2（0） | 线性光曝光增益 `×2^EV` |
| `contrast` | -1~1（0） | 对比度，匹配 B 反差风格 |
| `highlights` | -1~1（0） | 高光：压低过曝/提亮高光区 |
| `shadows` | -1~1（0） | 阴影：提亮暗部/压暗暗部 |
| `whites` | -1~1（0） | 白场：提亮或压低最亮区域 |
| `blacks` | -1~1（0） | 黑场：正值提黑（加雾感），负值压黑 |
| `gamma` | 0.5~2.0（1.0） | 中间调：>1 提亮中间调，<1 压暗中间调（显示编码域） |

#### D. 色彩与肤色（Color / Skin）

| 参数 | 范围（默认） | 专业含义 |
|------|--------------|----------|
| `temperature` | -100~100（0） | 线性光白平衡：正=偏暖黄，负=偏冷蓝（R/B 增益比） |
| `tint` | -100~100（0） | 线性光白平衡：正=偏品红，负=偏绿（G 增益） |
| `saturation` | -1~1（0） | 全局饱和度（Lab chroma 缩放） |
| `vibrance` | -1~1（0） | 自然饱和度：优先低饱和区，高饱和区权重趋 0 |
| `hue_shift` | -30~30（0） | 全局色相微调（度） |
| `skin.protect` | 0~1（**0.35**） | 肤色保护强度：白平衡冲击最多衰减 `0.3×protect`，饱和/色相冲击最多衰减 `0.7×protect`（不屏蔽白平衡） |
| `skin.temperature` | -50~50（0） | 仅肤色区白平衡（线性光），去蜡黄/补血色 |
| `skin.hue_shift` | -15~15（0） | 仅肤色区色相微调（度） |
| `skin.saturation` | -0.5~0.5（0） | 仅肤色区饱和度微调 |
| `skin.luminance` | -0.3~0.3（0） | 仅肤色区明度微调（Lab L*） |

#### E. 环境色融入（ambient，分离色调，线性光）

| 参数 | 范围（默认） | 专业含义 |
|------|--------------|----------|
| `ambient.strength` | 0~1（0） | 亮部/受光面融入 B 环境主光色的强度 |
| `ambient.color` | `#RRGGBB`/null（null） | 环境主光色；null=B1 上下文亮部色 |
| `ambient.shadows_strength` | 0~1（0） | 暗部融入 B 阴影环境色的强度 |
| `ambient.shadows_color` | `#RRGGBB`/null（null） | 阴影环境色；null=B1 上下文暗部色 |

#### F. 光影（Lighting）

| 参数 | 范围（默认） | 专业含义 |
|------|--------------|----------|
| `relight.enabled` | 布尔（false） | 是否启用方向性重打光 |
| `relight.angle_deg` | -180~180（0） | **光源方位角（来向）**：0°=正上方、90°=右侧、-90°=左侧、180°=正下方 |
| `relight.strength` | 0~1（0） | 线性光低强度 dodge/burn 幅度（`ev=0.5×strength×g×form`，保留原明暗形体）；常用 0.15~0.35 |
| `light_wrap.enabled` | 布尔（false） | 是否启用环境光渗边（采样模糊后的 B 局部） |
| `light_wrap.strength` | 0~1（0.2） | 渗边 screen 加光强度 |
| `light_wrap.width_px` | 1~60（16） | 渗边宽度（成品像素） |
| `atmosphere.strength` | 0~1（0） | 线性光雾感（veiling glare）强度：降对比/抬黑位并向雾色靠拢 |
| `atmosphere.color` | `#RRGGBB`/null（null） | 雾色；null=B1 上下文主色调（或亮部色） |
| `atmosphere.gradient` | -1~1（0） | 纵向渐变：正值向下增强、负值向上增强；0 为均匀 |
| `rim_light.enabled` | 布尔（false） | 逆光/侧逆光轮廓光（线性光 screen 加光） |
| `rim_light.strength` | 0~1（0.3） | 轮廓光强度 |
| `rim_light.angle_deg` | -180~180（0） | **光源方位角（来向）**，同 relight |
| `rim_light.width_px` | 1~60（12） | 轮廓光宽度（成品像素） |
| `rim_light.color` | `#RRGGBB`/null（null） | 轮廓光颜色；null=B1 上下文亮部色 |

#### G. 质感（Texture，S10，在 S9 清边之后执行）

| 参数 | 范围（默认） | 专业含义 |
|------|--------------|----------|
| `clarity` | -1~1（0） | 大半径局部对比；负值增加柔和朦胧感 |
| `sharpness` | -1~1（0） | 正=USM 锐化，负=柔化 |
| `grain_strength` | 0~1（0） | 颗粒强度（亮度相关：暗部更明显；含轻微色噪） |
| `grain_size_px` | 1~4（1.5） | 颗粒粗细（空间相关尺度） |
| `dof_blur_px` | 0~40（0） | 景深最大模糊半径（sigma=dof_blur_px/2），0=关闭 |
| `dof_focus_y` | 0~1（0.25） | 焦平面位置（相对人像包围盒高度，0=头顶，1=脚底） |
| `dof_range` | 0~1（0.5） | 焦内范围（相对高度）；之外向最大模糊平滑过渡 |

#### H. 边缘（Edge / Matte，S9）

| 参数 | 范围（默认） | 专业含义 |
|------|--------------|----------|
| `edge.matte_cleanup` | 0~1（0） | 蒙版清理：压掉低透明度残留与孤立杂点 |
| `edge.choke_px` | 0~20（0） | 距离场向内收缩 alpha，去除白边/亮边 |
| `edge.feather_px` | 0~30（0） | alpha 羽化（成品像素） |
| `edge.decontaminate` | 0~1（0） | 边缘去色污染：用内侧前景色替换轮廓带颜色，去除旧背景色/白边 |

> 边缘组默认全为 0；执行顺序固定为 `matte_cleanup → choke_px → feather_px → decontaminate`。

#### I. 阴影与倒影（Shadow / Reflection，S12；乘法衰减场 + 倒影图层）

| 参数 | 范围（默认） | 专业含义 |
|------|--------------|----------|
| `contact_shadow.enabled` | 布尔（false） | 接触阴影：由轮廓底部逐列最低前景像素（footprint）生成 |
| `contact_shadow.opacity` | 0~1（0.45） | 接触阴影衰减峰值 |
| `contact_shadow.blur_px` | 0~100（18） | 接触阴影扩散（模糊）半径 |
| `contact_shadow.offset_y_px` | -50~50（4） | 接触阴影相对轮廓底部的垂直偏移 |
| `cast_shadow.enabled` | 布尔（false） | 投射阴影：轮廓按地面投影映射，远端更虚更淡 |
| `cast_shadow.angle_deg` | -180~180（0） | **光源方位角（来向）**；影向取反：光从右来→影向左，光从上方来→影向下 |
| `cast_shadow.length_ratio` | 0~2（0.8） | 投射阴影长度相对人像显示高度 |
| `cast_shadow.opacity` | 0~1（0.35） | 投射阴影近端不透明度（向远端衰减） |
| `cast_shadow.blur_px` | 0~100（20） | 投射阴影基础模糊（随距离分档增大） |
| `reflection.enabled` | 布尔（false） | 地面/桌面倒影：翻转 + 纵向压缩 + 渐进模糊 + 渐隐 |
| `reflection.opacity` | 0~1（0.25） | 倒影不透明度 |
| `reflection.length_ratio` | 0~1（0.35） | 倒影可见长度相对人像显示高度 |
| `reflection.blur_px` | 0~50（6） | 倒影模糊（远端更大） |
| `reflection.fade` | 0~1（0.85） | 由近到远渐隐程度 |
| `reflection.squash` | 0.2~1.0（0.6） | 倒影纵向透视压缩系数（越小越扁） |
| `reflection.surface_rect` | `[x0,y0,x1,y1]`/null（null） | 反光面区域（画布归一化）；null=人像正下方区域；区域外倒影裁掉 |

#### J. 背景微调（background_grade，S1）

| 参数 | 范围（默认） | 专业含义 |
|------|--------------|----------|
| `background_grade.exposure_ev` | -0.3~0.3（0） | 对 B 的轻微曝光统一（线性光） |
| `background_grade.contrast` | -0.3~0.3（0） | 对 B 的轻微对比度统一 |
| `background_grade.saturation` | -0.3~0.3（0） | 对 B 的轻微饱和度统一 |
| `background_grade.temperature` | -30~30（0） | 对 B 的轻微色温统一（线性光） |

### 11.3 调参原则（写入 SKILL.md 指导 AI）

0. **分组分步调整，禁止一次全改**：按组顺序逐组进行（scene/构图 → 影调 → 色彩 → 肤色 → 环境色融入 → 重打光 → 雾感 → 边缘 → 质感 → 渗边/轮廓光 → 阴影/倒影 → 背景微调）；**每一轮只改一组参数**，重出预览看图确认后再改下一组；用户一次提多条修改时按组拆成多轮。若 `scene` 门禁拒绝，先解决场景兼容问题（换位置/换图），不得靠改 `scene` 假值绕过。
1. **以 B 为基准**：A 往 B 环境靠，不反过来大幅改 B。
2. **先大后小**：先定场景与构图（`scene`、位置/大小/翻转）→ 影调 → 色彩/肤色 → 环境色 → 光影/雾感 → 边缘 → 质感 → 渗边/轮廓光 → 阴影/倒影 → 背景微调。
3. **宁轻勿重**：能小幅度解决就不大改；肤色自然优先于“数值一致”；重打光常用强度 0.15~0.35；`skin.protect` 默认 0.35。
4. **结合看图与指标**：统计建议与质检指标只是起点/提示；以视觉复核为准，不机械追指标。
5. **光向有依据**：`relight.angle_deg`、`rim_light.angle_deg`、`cast_shadow.angle_deg` 全部填**光源来向方位角**，必须依据 B 中可见光源/受光面/阴影方向判断；方向不明确时不开重打光、轮廓光与投射阴影。
6. **阴影/倒影有依据**：B 中没有可承接阴影的地面/墙面时不开投射/接触阴影（`surface=none` 直接禁止）；没有光滑反光表面时不开倒影（用 `surface_rect` 限定反光面）。
7. **默认不动 B**：仅当 B 的色调明显冲突且小幅调整更协调时才微调 B，并如实汇报。
8. **自然语言微调映射示例**：
   - “靠右/靠左” → `center_x` ±0.05~0.1；“大一点/小一点” → `height_ratio` ±0.05~0.1（并复核对齐 `scale_reference` 尺度校验）
   - “太亮/太暗” → `exposure_ev` ∓0.2~0.4；“对比太强/太灰” → `contrast` ∓0.1~0.2
   - “颜色太冷/太暖” → `temperature` ±10~20；“太艳/太灰” → `saturation` ∓0.1~0.2
   - “脸太暗/太黄/太红” → `skin.luminance` / `skin.temperature` / `skin.saturation` / `skin.hue_shift`
   - “光是从左边来的，人像光向不对” → `relight.enabled=true`，`relight.angle_deg=-90`（光从左侧来），`strength` 0.15~0.35
   - “逆光/边缘有点假” → `rim_light.enabled=true`（`angle_deg` 填来光方位）或 `light_wrap.enabled=true` 小幅度
   - “画面有点雾/不够通透” → `atmosphere.strength`（及 `gradient`）或 `blacks`/`clarity`
   - “阴影太重/没有阴影” → 阴影 `opacity`、`enabled`
   - “地上没有影子/有倒影更好” → `cast_shadow` / `reflection`（确认反光面后设 `surface_rect`）
   - “边缘有白边/彩边” → `edge.choke_px` ↑、`edge.decontaminate` ↑、必要时 `edge.matte_cleanup` ↑
   - “有颗粒感/太糊/太锐/脚部太清楚” → `grain_strength`、`sharpness`、`clarity`、`dof_*`
   - “背景有点不一样/整体不搭” → `background_grade` 小幅调整

### 11.4 专业质检指标（match_metrics，compose 输出并写入 --report；仅参考提示）

- 调前 = **仅完成 S2 放置**的 A 图层（与成品同几何）；调后 = S2~S11 后的 A 图层；B 统计优先用 `--roi`，未给时取人像 bbox 外扩 25% 的局部邻域。调前/调后各算一次，观察偏差是否朝 B 靠拢及是否引入新问题。

| 指标 | 定义 | 参考阈值（仅警告，不阻断） |
|------|------|------------------------------|
| 亮度差 ΔL* | 调后 A 前景 L* 均值 − B 局部 L* 均值 | 调后 \|ΔL*\| ≤ 8 |
| 对比度差 Δstd | 调后 A 前景 L* 标准差 − B 局部标准差 | 调后 \|Δstd\| ≤ 8 |
| 饱和度差 Δchroma | 调后 A 前景平均 chroma − B 局部平均 chroma | 调后 \|Δchroma\| ≤ 12 |
| 色温差 Δb* | 调后 A 前景平均 b* − B 局部平均 b* | 调后 \|Δb*\| ≤ 8 |
| 锐度比 | 调后 A 前景锐度 / B 局部锐度 | 0.5~2.0；分母 <1e-6 且分子 >1e-6 返回 null 不告警；均接近 0 取 1.0 |
| 噪点比 | 调后 A 前景噪点 / B 局部噪点 | 0.5~2.0；同上 |
| 边缘光晕指数 `halo_index` | alpha≥0.5 内侧 3px 带与外侧 3px 带的 Lab L* 均值差（正=亮边，负=暗边） | \|halo_index\| ≤ 6 |
| 彩边指数 `fringe_chroma_index` | 同一内/外带的 Lab chroma 均值差（正=外源彩边/旧背景色） | \|fringe\| ≤ 10 |
| 肤色漂移 `skin_shift_delta_e` | 调前/调后肤色像素（同位置、A 前景且原肤色蒙版>0.3）平均 Lab 色差 | ≤ 8（暖光/夕阳下正常变化也会超，仅提示复核） |

- 参考阈值是实现初值，由校准任务（计划 v2 任务 22）按 ≥6 类真实场景复核后回写（先改测试与设计再改常量）；超阈值只在 stdout 与 report 打印 `警告: ...`，不阻断输出。`--report` JSON 结构：`{ "output": "...", "applied": {完整生效 plan（含 scene）}, "match_metrics": { "before": {...}, "after": {...}, "thresholds": {...}, "warnings": [...] }, "input_sha256": {"portrait": "...", "background": "..."}, "warnings": [...] }`；顶层 `warnings` 合并 `scene_warnings(plan)` 非阻断场景警告（如 `surface=wall` 开启倒影）与质检超阈值警告。

## 12. 功能需求（FR）

- **FR-1 输入与校验**：A 支持 PNG（RGBA）；B 支持 png/jpg/jpeg/webp（不区分大小写）；Pillow 实际解码校验；不存在/损坏/不支持格式中文错误、退出码非 0、不产生输出。
- **FR-2 透明底要求**：A 无 alpha 通道或全不透明拒绝并提示先用“人像抠图”技能；全透明同样拒绝。
- **FR-3 视觉门禁与场景事实**：A 主体须为真实人类；B 为任意真实场景；看不到图片时停止，不盲合；AI 必须看图填写 `scene`（surface/horizon_y/occlusion_clear，可选 scale_reference）。
- **FR-4 图片分析**：`inspect_images.py` 输出 10.1、11.1 指标与调参建议，支持 `--roi`、`--json`；统计复用 `quality.compute_stats`。
- **FR-5 构图预览**：技能先给方案并生成预览图（临时目录），说明方案；支持自然语言微调后重出。
- **FR-6 融合参数**：`compose.py` 支持 11.2 全部参数（A~J 组）；`--plan` 必填，缺 `--plan` 报中文错误；对越界限幅并警告。
- **FR-7 场景几何门禁**：`scene.py` 实现 `suggest_height_ratio` 与 `check_scene`；`compose_images` 第一步执行门禁，不通过抛中文 `UserError("场景不兼容，已拒绝合成：…")`，不写出任何输出。
- **FR-8 光影与雾感（物理化）**：重打光为线性光保留形体的低强度 dodge/burn；渗边采样模糊后的 B1 局部并 screen 加光；轮廓光为方向加权 screen 加光；雾感为线性光 veiling glare 加纵向渐变。
- **FR-9 阴影与倒影（物理化）**：接触阴影由轮廓 footprint 生成；投射阴影沿地面投影、远端更虚更淡；阴影以线性光乘法衰减合成（保 B 纹理），倒影为翻转+压缩+渐进模糊+渐隐+`surface_rect` 限制的独立图层；阴影/倒影层在人像之下，不覆盖人像。
- **FR-10 边缘处理**：S9 在质感之前执行蒙版清理→距离场收缩→羽化→内侧前景色去污；S2 放置必须预乘 alpha 重采样。
- **FR-11 影调、色彩与肤色**：曝光/白平衡在线性光；`skin.protect` 默认 0.35 分档保护；肤色阶段含 `skin.temperature`；`skin_mask` 覆盖深/暖光肤色且非肤色区严格为 0。
- **FR-12 质感**：clarity、锐化/柔化、景深渐变（`dof_*`）、亮度相关颗粒+轻微色噪、可复现 seed。
- **FR-13 输出与命名**：默认 `<父目录>\Output\合成\<A主名去掉末尾_抠图>__<B主名>_合成.png`（A 去后缀后为空或本无 `_抠图` 时保留原主名）；重名追加 `_2`、`_3`；`--output` 可覆盖；`--force` 仅在用户明确同意时使用；输出绝不等于 A 或 B；输出 RGB PNG，尺寸与 B 一致（EXIF 已转正、ICC 已转 sRGB）。
- **FR-14 原图保护与原子写出**：处理前后 A、B SHA-256 一致；先临时文件再替换；失败清理临时文件；全流程本地。
- **FR-15 参数校验**：越界自动限制并打印中文警告；未知/非法 JSON 字段或类型给出中文错误。
- **FR-16 输出信息与报告**：成功打印 `已保存: <绝对路径>`、尺寸、参数摘要、质检摘要、警告；错误打印 `错误: <中文原因>` 返回非 0；`--report` 输出生效 plan（含 scene）、调前/调后指标、SHA-256、警告。
- **FR-17 自动复核与迭代**：按 9.6、9.7 执行；最多自动迭代 3 轮；失败如实汇报；指标仅作提示。
- **FR-18 专业质检指标**：`quality.py` 实现 11.4 全部指标；`compose.py` 计算并在 stdout/report 输出警告。
- **FR-19 安装与路径**：`setup.bat` 创建技能目录内 `.venv`、安装依赖、幂等、不下载模型；支持中文/空格路径；stdout/stderr UTF-8。
- **FR-20 分阶段流水线与分步调参**：S1~S12 每个阶段独立模块、独立纯函数、独立测试文件；只处理本阶段参数；默认参数不改输入（S2 除外）；固定顺序由 `compose.py` 串联；计划按阶段分任务 TDD 交付；SKILL 写入 11.3 第 0 条“一轮只改一组参数”。
- **FR-21 全局安装**：安装到 `C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill`，任意目录新会话可发现并加载。
- **FR-22 色彩管理与线性光工作流**：带 ICC 的 A/B 用 `ImageCms` 转 sRGB；无 ICC 按 sRGB；`core` 提供线性光与保色相限幅工具，光类运算统一在线性光完成。
- **FR-23 角度语义统一**：所有 `*.angle_deg` 为光源方位角（来向）；`cast_shadow` 内部把影向取反。
- **FR-24 性能与校准**：实现性能基准测试（4000×3000 ≤25s、2000×1500 ≤10s、12MP inspect ≤5s）；用真实素材完成 ≥6 类场景校准并回写阈值/默认幅度。

## 13. 非功能需求（NFR）

- **NFR-1 平台**：Windows 10 + Python 3.14.11 + CPU（无独立显卡）。
- **NFR-2 隐私**：全本地离线，不上传、不调用云端 API。
- **NFR-3 依赖**：`pillow==13.0.0`、`numpy==2.5.5`、`scipy==1.18.1`、`scikit-image==0.26.0`；开发另加 `pytest==9.2.0`；`PIL.ImageCms` 随 Pillow 提供。
- **NFR-4 性能**：4000×3000（1200 万像素）单次合成（含 PNG 写出）CPU ≤ 25 秒；2000×1500 ≤ 10 秒；12MP `inspect_images.py` ≤ 5 秒；不得为速度牺牲正确性（阴影/渗边仅在局部裁剪缓冲上计算）。
- **NFR-5 可测试性**：核心逻辑（校验、ICC/线性光、统计、各阶段方向性与单调性、几何放置、场景门禁、阴影/倒影、plan 解析、质检）可脱离真实照片用合成小图单测；不依赖视觉模型。
- **NFR-6 可维护性**：模块化、纯函数优先、类型标注、中文 docstring/注释；`quality.compute_stats` 单一实现。
- **NFR-7 安装幂等**：重复运行 `setup.bat` 不破坏现有 `.venv`。
- **NFR-8 文档语言**：所有产出文档用中文；代码标识符保留英文。
- **NFR-9 严格 TDD**：生产代码先写失败测试并实际运行确认红，再最小实现转绿，绿后重构；保留“失败→通过”运行证据；测试验证真实行为，禁止只用 mock 断言替代被测行为；**测试预期必须先手算核对，确属预期错误时记录理由后修正测试（保持行为语义），禁止在生产代码写特判凑测试**。
- **NFR-10 版本管理**：设计、计划、清单、校准/验证记录均为正式产物，保留不删；需求变化先改设计再改计划再改代码。
- **NFR-11 兼容上游**：不修改上游 `darcy-person-picture-cut-skill`；可读取其产出与测试素材。
- **NFR-12 分步实现纪律**：每阶段独立模块/测试/计划任务；前一阶段全绿后才进入下一阶段；阶段间无共享可变状态。
- **NFR-13 视觉能力前提**：执行技能的模型必须支持图片输入；无视觉能力时停止并如实记录阻塞，禁止盲合与编造看图结论。
- **NFR-14 确定性**：同输入同 plan 的输出可复现（颗粒 seed 固定，随机性只来自显式 seed 参数）。

## 14. 验收标准（AC）

- **AC-1 A 校验**：不透明图/无 alpha 图/全透明图被拒绝并中文提示；合法透明底人像通过。
- **AC-2 B 格式**：png/jpg/jpeg/webp 均可合成；损坏/不存在/不支持格式报错、退出码非 0、无输出。
- **AC-3 原图保护**：合成前后 A、B 的 SHA-256 一致。
- **AC-4 输出命名**：默认 `<父目录>\Output\合成\<A主名去掉末尾_抠图>__<B主名>_合成.png`；重名 `_2`、`_3`；`--output` 可覆盖；`--force` 才覆盖；输出永不等于输入路径。
- **AC-5 几何放置与预乘**：按 plan 的 `center_x/bottom_y/height_ratio/flip_horizontal/rotate_deg` 准确放置（误差 ±1px，按实算验证）；包围盒按 `alpha ≥ 128` 且剔除 <1% 最大块离群块；越界自然裁切；透明区垃圾色不渗入缩放/旋转后的边缘（预乘 alpha）。
- **AC-6 场景门禁**：缺失 `scene`、`ground` 缺 `horizon_y`、`bottom_y ≤ horizon_y+0.03`、与 `scale_reference` 推导值偏差 >25%、`occlusion_clear` 非 true/缺失、`surface=none` 开阴影或倒影 → 全部拒绝并给中文原因，无输出文件；合法场景（含 `suggest_height_ratio` 建议值、`wall`、`none` 关阴影）通过；CLI 缺 `--plan` 报错。
- **AC-7 影调参数生效**：各参数方向正确（`exposure_ev` 在线性光期望值附近、对比度/高光/阴影/白场/黑场/gamma 方向与区域正确、`clarity` 局部对比上升）；默认值下 A 不变。
- **AC-8 色彩与肤色参数生效**：`temperature/tint/saturation/vibrance/hue_shift` 方向正确；对肤色区 `skin.protect` 分档保护（白平衡不被屏蔽、饱和度冲击减弱），非肤色区不受影响；`skin.temperature/hue_shift/saturation/luminance` 只作用肤色区。
- **AC-9 肤色蒙版**：常规、暖光、深肤色被检出；蓝/中性灰等非肤色为 0；邻接非肤色区零泄漏。
- **AC-10 边缘处理**：`feather_px` 增大过渡带变宽；`choke_px` 用距离场收缩可见区域；`decontaminate` 用内侧前景色替换边缘颜色（白边变内色）；`matte_cleanup` 去除低透明残留与孤点。
- **AC-11 质感**：锐化/柔化梯度方向正确；`dof_blur_px` 使远离焦平面的区域梯度能量下降、焦内基本不变；颗粒随强度增加、随 `grain_size_px` 变粗、暗部噪点高于亮部、seed 可复现；默认值无操作。
- **AC-12 阴影/倒影**：接触阴影由轮廓底部 footprint 生成（脚下暗、远离脚部衰减）；投射阴影方向与光源来向相反（光从右来→影向左、光从上来→影向下），远端比近端更淡、更模糊；不透明度随参数单调；`build_shadow_layers` 全关返回空；合成用线性光乘法衰减（B 纹理保留），不覆盖人像像素；倒影在人像底边下方，翻转并按 `squash` 压缩，近端更实更浓、远端更虚更淡，受 `surface_rect` 限制。
- **AC-13 环境色与光影效果**：`ambient` 亮/暗部分离染色且线性光混合；`relight` 按光源来向在受光侧提亮、背光侧压暗（保留明暗形体）；`light_wrap` 在边缘向内叠入**B 局部**颜色（左右背景不同则左右渗边不同），中心不受影响；`rim_light` 仅在朝光侧边缘加光；`atmosphere` 降对比/抬黑位并靠向雾色，`gradient` 产生上下差异；强度单调；alpha 不变。
- **AC-14 参数校验**：越界自动限制并警告；非法 JSON/未知字段/错误类型/非法 `surface`/非法 `surface_rect` 给中文错误、退出码非 0。
- **AC-15 原子写出**：失败时不留半成品 `.tmp`；已有输出不被失败运行破坏。
- **AC-16 `inspect_images.py`**：输出 10.1/11.1 指标；`--roi` 生效；`--json` 合法且字段齐全；方向正确；不重复实现统计。
- **AC-17 色彩管理**：带 sRGB ICC 的图片可读且数值不漂移；无 ICC 按 sRGB；线性光往返误差小；ICC 分支代码存在并用测试触达。
- **AC-18 专业质检指标**：`quality.py` 各指标在合成小图上数值正确；`compare_metrics` 0 分母返回 None/1.0；`halo_index` 对亮环为正、暗环为负、均匀边≈0；`fringe_chroma_index` 对彩环为正；`skin_shift_delta_e` 命名与语义一致；`compose --report` 含 applied/match_metrics/input_sha256/warnings；超参考阈值时 stdout 与 report 出现 `警告: ...`；`--report` 不提供时不额外写文件。
- **AC-19 端到端自然度（视觉验收，≥6 类场景）**：透明底人像 + 场景图真实合成并打开查看：覆盖户外平光、逆光/侧逆光、室内暖光、夜景/低光高噪点反光地面、强色偏、合影空位（另含浅景深/深肤色或暖光肤色如有素材）至少 6 类；比例与落脚点合理、边缘无白/彩边、肤色自然、色温与光向协调、阴影方向正确且不悬浮、有反光面时倒影合理、无“贴纸感”；人物五官与 A 一致；被拒的不兼容场景如实记录拒绝原因。
- **AC-20 预览微调流程**：可输出临时预览并说明方案；用户说“靠右一点/小一点/太亮/光从左边来”后能改参数重出。
- **AC-21 质量门禁与迭代上限**：复核清单执行；最多 3 轮自动迭代；不合格如实说明不谎报（流程模拟/人工验收）。
- **AC-22 无视觉模型**：模型看不到图时停止并请用户换模型；无视觉时校准/验收任务记录阻塞、不勾选完成。
- **AC-23 全局安装与离线**：全局安装后新会话可发现并加载；装好后断网可完成一次合成。
- **AC-24 路径与性能**：中文/空格路径正常；4000×3000 ≤25s、2000×1500 ≤10s、12MP inspect ≤5s（实测记录）。
- **AC-25 测试与 TDD**：单元与集成测试全部通过；每个代码任务保留“红→绿”证据；所有测试预期经过复核（无错误预期、无死代码/永真断言）。
- **AC-26 文档**：SKILL.md 中文且覆盖 §9 工作流、`scene` 模板与门禁、11.3 调参原则（含角度语义）、11.4 质检指标（注明参考）；设计/计划/清单互相引用且保留。
- **AC-27 分步流水线**：S1~S12 每阶段独立模块/测试；除 S2 外默认参数不改输入；固定顺序为 10.2 表格顺序（含 S9 edges 在 S10 texture 之前）；`compose.py` 分阶段调用；只改某阶段参数时其他阶段效果不变；每阶段有独立 TDD 证据。
- **AC-28 校准回写**：校准记录含 ≥6 类场景的素材、方案、指标、看图结论、阈值/默认幅度修订（如有，附测试修改证据）。

## 15. 验证计划

- 测试素材：脚本生成合成小图（纯色/渐变/棋盘格/暖冷色块/带 alpha 与透明区垃圾色的人像块/双色 B 等）做单元测试；真实素材用上游 `抠图skill/tests/fixtures` 的 `portrait_抠图.png`、`landscape.png`、`group.png` 等；不足场景用图像生成工具生成新 B（避免隐私照片），不得修改上游原图。
- 测试分层：
  1. 阶段与核心单元测试（每阶段独立测试文件，先红后绿）：校验、ICC/线性光、scene 门禁、参数解析/越界、影调/色彩/肤色、环境色/重打光/雾感、边缘、质感（景深/颗粒）、渗边/轮廓光（双色 B）、预乘放置、阴影/倒影（乘法衰减场与倒影层）、统计与质检指标、命名与输出保护；每阶段验证默认参数无副作用与只改本阶段参数隔离。
  2. 集成与性能测试：真实子进程调用 `inspect_images.py`、`compose.py --plan --report`；`test_performance.py` 实测性能阈值。
  3. 真实素材校准与端到端视觉验收：校准任务（任务 22）覆盖 ≥6 类场景并回写阈值；最终验收（任务 23）≥6 组实际成品逐项对照 9.7 清单与 `--report` 指标。
- 完成前必须实际运行测试并展示结果、实际打开图片检查；未验证不得声称完成。

## 16. 风险与应对

| 风险 | 应对 |
|------|------|
| 本地算法无法像生成式那样“完美重打光” | 线性光低强度 dodge/burn + 环境染色 + 渗边 + 轮廓光 + 物理化阴影/倒影逼近；如实说明局限；光向/场景极端不匹配时建议换图 |
| AI 估错地平线/遮挡/参考尺度导致“合法但假” | `scene` 字段强制显式填写 + 尺度/落脚点硬校验 + 预览复核 + 验收清单；无法判断时要求拒绝而非猜测 |
| 遮挡场景被硬合 | 门禁 `occlusion_clear` 必须 true；SKILL 与汇报明确不支持遮挡穿插；验收记录拒做示例 |
| 参数多、调过头 | 限幅 + 宁轻勿重 + 指标仅作提示 + 分阶段隔离 + 一轮只改一组 |
| 重打光/阴影/轮廓光角度填反 | 统一为“光源方位角（来向）”；SKILL 示例；单测验证光从右来 → 影向左与右亮左暗 |
| 调色过度/偏色 | 线性光白平衡 + 肤色分档保护 + 肤色阶段 + 相对 A 肤色漂移提示 + 视觉复核 |
| 透明区脏色渗边 | S2 预乘 alpha 重采样；S9 去污在内侧；验收检查深/浅背景边缘 |
| ICC/宽色域/16 位图片颜色不对 | `ImageCms` 统一转 sRGB；无 ICC 按 sRGB；图像模式统一转换 |
| A 分辨率过低放大发糊 | scale>1.2 警告；锐度/景深/颗粒匹配；建议换高清 A |
| B 无合适空位/透视差异大 | `scene` 门禁拒绝；建议换 B、裁剪或换位置 |
| 大图性能（阶段多、模糊多） | 阶段按紧凑图层处理；阴影/渗边仅局部裁剪缓冲；降采样后卷积；Pillow C 级模糊；性能基准任务提前到安装前 |
| 指标误报/漏报 | 阈值仅提示不阻断；校准任务按 ≥6 类场景实测后回写；`halo/fringe` 改为距离场带；比值 0 分母返回 null |
| 模型无视觉能力 | SKILL 前置声明；无视觉立即停止；校准/验收任务记录阻塞不勾选 |
| 计划测试预期写错 | 所有预期手算核对；先运行确认红；错误预期记录理由后修正（NFR-9） |
| `setup.bat` 重复运行破坏环境 | 幂等：仅 `.venv` 不存在时创建，依赖已满足可跳过 |

## 17. 留给实现者的决定

- 各阶段数学映射的具体细节（曲线、系数、模糊 sigma、门限、混合公式、肤色蒙版阈值微调等），只要方向、范围、默认值和单测可验证，且数值由计划/实现者实际测试核对。
- 阴影投影、渗边采样、倒影渐进模糊等内部实现细节（可在局部缓冲/降采样上做性能优化），只要满足语义与验收。
- 质检指标的具体公式细节与参考阈值微调（须在校准任务中记录并同步测试与文档）。
- CLI 文案、临时文件命名、阶段内辅助函数拆分；但模块边界、固定顺序、`scene` 字段与门禁规则、参数默认值与范围必须与本文档一致。
- 测试用合成小图的具体构造与校准场景的生成提示词。
- 不提供非必要的便利参数。

