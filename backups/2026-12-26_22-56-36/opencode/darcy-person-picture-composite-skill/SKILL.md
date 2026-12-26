---
name: darcy-person-picture-composite-skill
description: 当用户要把透明底人像 PNG 自然合成到另一张场景图（换背景、合影空位、P 到场景里、人像融入背景、色调与光影融合）时使用。要求执行模型支持看图；本地离线，不生成式重绘、不改五官；人像 A 必须是真实人类透明底 PNG。
---

# 人像合成技能（darcy-person-picture-composite-skill）

把一张透明底真实人像 PNG（A）自然地合成进另一张真实场景图（B），通过固定阶段流水线统一构图、影调、色彩、肤色、环境色、光影、雾感、边缘、质感、渗边、阴影倒影与背景微调，输出新的成品 PNG。

## 1. 适用与硬限制

- **适用**：换背景、合影空位补人、把人物 P 到场景里、让人像融入背景、统一色调与光影。
- **A（人像）**：必须是**真实人类**的**透明底 PNG**。若 A 无 alpha、全不透明、全透明或主体不是真实人类（动物/物体/动漫等），必须拒绝合成，并提示先用“人像抠图”技能 `darcy-person-picture-cut-skill` 处理成透明底人像。
- **B（场景）**：任意真实场景图，支持 png / jpg / jpeg / webp，可以已含其他人物或物体。
- **不做遮挡穿插**：仅支持摆放区无前景遮挡的场景。A 永远叠在最前层；若摆放区或轮廓周围不可避免被前景物体/他人身体遮挡（桌沿、栏杆、草丛、人群前排等），应换位置或拒绝合成。
- **不改五官、不美颜、不重绘**：只做非生成式像素调色、光影融合与边缘/质感处理；人物五官、服饰、体型必须与 A 一致。
- **全本地离线**：不访问网络、不下载模型、不调用在线服务；A、B 原图绝不修改，结果永远写入新文件。
- **必须能看图**：执行模型必须支持图片输入并能实际打开查看 A、B、预览与成品。**看不到图**时立即停止，请用户换用支持视觉的模型，**禁止盲合**，禁止编造任何看图结论、`scene` 判断或复核结果。
- **局限**：不做镜头畸变校正；不生成 A 中原本不可见的身体/衣物；遮挡穿插不支持。

## 2. 环境检查（开始前必须执行）

1. 技能目录 = 本 `SKILL.md` 所在目录，记作 `<技能目录>`（在任何机器上都用实际绝对路径替换）。若 `<技能目录>` 是链接/目录联接（Junction），取链接目标的真实路径。
2. 本技能默认目录均在 `<技能目录>`（即技能所在当前目录）下：
   - 默认输入（原图）目录：`<技能目录>\原图`（场景图 B 与透明底人像 A 均从此目录选取）
   - 默认成品输出目录：`<技能目录>\Output`
3. 检查 `<技能目录>\.venv\Scripts\python.exe` 是否存在。**不存在就停止**，提示用户双击技能目录下的 `setup.bat` 创建环境；**不得改用系统 Python 或其他环境的 Python**。
4. 所有脚本一律用技能自带虚拟环境调用，格式为：

   ```powershell
   & "<技能目录>\.venv\Scripts\python.exe" "<技能目录>\scripts\<脚本>.py" ...
   ```

   `setup.bat` 幂等、只在技能目录内创建 `.venv` 并安装 `requirements.txt` 依赖（Pillow/numpy/scipy/scikit-image/pytest），不下载任何模型、不删除已有环境；支持中文和空格路径。
5. 所有路径参数使用双引号包裹；支持中文与空格路径。

## 3. 视觉门禁（必须先看图，再填 scene）

用看图工具分别打开 A 和 B，看不到图立即停止（见 §1）。看图后记录以下事实，作为后续方案与复核依据：

### 3.1 检查 A

- 确认透明底确实存在（脚本另会校验 alpha：无 alpha、全不透明、全透明均会报错拒绝；若失败，引导用户先用“人像抠图”技能）。
- 确认为真实人类；用 1~2 句描述：人物特征与服饰、光线方向/色温、清晰度/噪点观感。
- 主体非人类或无法判断：拒绝并说明看到的主体类型。

### 3.2 检查 B 并确定 `scene`（必须如实看图判断，不得伪造）

- 描述 B：场景类型、时间感、主光方向（来向）与软硬、色温、景深、主色调、是否有其他人物。
- 必须判断并填写以下 `scene` 字段：

| 字段 | 取值与判断方法 |
|------|----------------|
| `surface` | `ground`（地面/地板/草地等可站立承托面）、`wall`（贴墙/背景板/无地面的平面背景）、`none`（无承托面拼贴）。必填。 |
| `horizon_y` | 地平线/视平线在画面高度中的归一化位置（0~1，顶部为 0、底部为 1）。`surface=ground` 时必填；脚底/落脚点 `bottom_y` 必须大于 `horizon_y + 0.03`，否则会被门禁拒绝。 |
| `occlusion_clear` | 布尔，必须为 `true`：已确认摆放区域及人像轮廓周围没有前景遮挡。有遮挡或**无法判断**时不得猜值，应换位置或拒绝合成。 |
| `scale_reference` | 可选；B 中有站立的参照人物时填写 `{ "head_y": 头顶 y, "feet_y": 脚底 y, "relative_height": 参照人物真实身高 ÷ A 人物真实身高（默认 1.0） }`，并用 `scene.suggest_height_ratio` 的结果作为 `height_ratio` 初值。`head_y`/`feet_y` 取 0~1 且 `feet_y > head_y`。 |

- 门禁硬规则（只读校验，不通过即拒绝且不产生输出）：
  - 缺少 `scene`、`ground` 缺 `horizon_y` → 拒绝。
  - `bottom_y ≤ horizon_y + 0.03`（脚落在地平线上或以上，会显得悬空）→ 拒绝。
  - 给了 `scale_reference` 但 `height_ratio` 与按参考人物推导的 `expected` 偏差超过 25% → 拒绝。
  - `occlusion_clear` 缺失或不是 `true` → 拒绝（提示本技能不支持遮挡穿插，请换位置或换图）。
  - `surface=none` 却开启接触阴影、投射阴影或倒影 → 拒绝。
  - `surface=wall` 且开启倒影 → 非阻断警告（墙面倒影可能不符合真实透视），需如实转述并复核。
- **任何情况下不得伪造 `scene` 字段绕过门禁**；判断不了地平线/遮挡/尺度时，换位置、换图或拒绝。
- B 含其他人物时：A 叠最前层，构图避开 B 中主要人物与主体（除非用户明确要求，仍须确保无遮挡）。

## 4. 标准工作流（严格按顺序）

### 步骤 ① 确认输入

- 用户明确给出路径时优先使用用户路径（支持中文与空格）。
- 用户未指定路径时使用默认输入目录 `<技能目录>\原图`：场景图 B 与透明底人像 A 都从该目录选。先列出 `<技能目录>\原图` 内容；若存在同名配对（如 `<技能目录>\原图\P1033776.JPG` 与 `<技能目录>\原图\P1033776_抠图.png`），可作为默认候选向用户确认；目录中有多张图或无法同名配对时，列出候选让用户选，**不得擅自猜测配对**。
- 选定后仍必须把 A、B 的绝对路径显式传给 `--portrait`、`--background`（两个参数始终必填）。若用户只发来附件而无路径，索要路径，或在征得同意后另存副本到临时目录再处理。原图只读，绝不修改。

### 步骤 ② 视觉门禁

按 §3 用看图工具打开 A、B，完成 A 的观感描述与 B 的 `scene` 事实判断；记录光线来向、色温、景深、承托面、地平线、遮挡情况与参考尺度。**任何 `scene` 值都必须来自实际看图，不得猜测或伪造。**

### 步骤 ③ 运行图片分析

```powershell
& "<技能目录>\.venv\Scripts\python.exe" "<技能目录>\scripts\inspect_images.py" "<A绝对路径>" "<B绝对路径>" [--roi "x0,y0,x1,y1"] [--json]
```

- `--roi "x0,y0,x1,y1"` 为 B 上的归一化矩形（0≤x0<x1≤1、0≤y0<y1≤1），建议传人像即将摆放的区域；不传则用整图统计。
- 输出 A 前景与 B（全图/ROI）统计（L*、对比度、彩度、色温 b*、肤色占比、平均 RGB、锐度、噪点、亮/暗/主色调）和调参建议初值。
- 统计与建议**仅供参考、不盲信**；尤其光向、阴影是否该加、肤色是否自然必须由看图决定。`inspect_images.py` 不会建议 `angle_deg`，角度必须由 AI 看图填写。

### 步骤 ④ 填写方案 JSON（`--plan` 必填）

- `compose.py` 必须提供 `--plan`；不给 `--plan` 会打印 `错误:` 并退出，不再使用默认方案。
- 方案为 UTF-8 JSON 对象：`scene` 段必填；其余子段可省略（省略的字段取默认值），也可写全。完整模板（字段与默认值同设计文档 10.3/11.2）：

```json
{
  "version": 1,
  "scene": {
    "surface": "ground",
    "horizon_y": 0.45,
    "occlusion_clear": true,
    "scale_reference": null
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

- 坐标/比例均相对成品画布（即 B 的宽高）；`color` 为 `#RRGGBB` 或 `null`（`null` 表示自动：环境亮/暗部色取 S1 后 B 的上下文，渗边直接采样 B 局部，轮廓光用上下文亮部色）。
- `reflection.surface_rect` 为 `null` 或归一化 `[x0, y0, x1, y1]`（`0≤x0<x1≤1`、`0≤y0<y1≤1`）；区域外的倒影被裁掉。
- `notes` 可选，写中文说明（如方案理由、用户确认要点）。
- 未知字段、错误类型（数字/布尔冒充等）、非法 JSON 会报中文错误；数值越界会自动限制到合法范围并打印 `警告: ...`，应按警告如实告知用户。
- `scale_reference` 为可选字段：B 中没有可用的站立参照人物时写 `null`（如上模板）。若 B 中有参照人物，则写 `{ "head_y": ..., "feet_y": ..., "relative_height": ... }`，先算 `suggest_height_ratio = relative_height × (bottom_y - horizon_y) / (feet_y - horizon_y)` 作为 `height_ratio` 初值（例如 `horizon_y=0.4`、`head_y=0.2`、`feet_y=0.85`、`relative_height=1.0`、`bottom_y=0.9` 时初值约为 `1.11`），再按构图微调并确保与推导值偏差不超过 25%，否则门禁会拒绝。
- `surface=none` 时不要开启接触阴影、投射阴影或倒影；没有可靠光源依据时不要开启重打光、轮廓光与投射阴影；没有光滑反光面依据时不要开启倒影。

### 步骤 ⑤ 构图预览

```powershell
& "<技能目录>\.venv\Scripts\python.exe" "<技能目录>\scripts\compose.py" --portrait "<A绝对路径>" --background "<B绝对路径>" --plan "<方案JSON路径>" --output "C:\Users\DarcyCH\AppData\Local\Temp\opencode\预览.png" --report "C:\Users\DarcyCH\AppData\Local\Temp\opencode\报告.json" [--roi "x0,y0,x1,y1"] [--force]
```

- 预览、报告等中间产物写到临时目录，默认 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\`，不污染用户目录；`--force` 只用于覆盖临时预览，**最终成品不得随意 `--force` 覆盖用户已有文件**。
- 未指定 `--output` 时最终成品默认写到 `<技能目录>\Output\<A主名去掉末尾_抠图>__<B主名>_合成.png`；重名自动追加 `_2`、`_3`，不覆盖已有文件。本步骤预览仍应显式用 `--output` 写到临时目录。
- 用看图工具打开预览，向用户展示并**用中文说明方案**：人像在画面中的位置（如左侧/右侧三分之一处）、高度占比、脚底落在何处及是否在地平线之下、主光来向、已启用的阴影/倒影/边缘光等。
- 若报 `错误: 场景不兼容，已拒绝合成：…`：如实转述具体原因，换位置、换 B 或拒绝，**不得伪造 `scene` 绕过门禁**。
- 用户可自然语言微调：按 §7 映射表改参数，生成新预览并确认；用户说“可以/保存”后再定稿。

### 步骤 ⑥ 复核与自动迭代（必须）

用看图工具打开预览/成品，对照 §8 复核清单 9 项逐项检查；同时读取 `--report` 的质检指标（§9）：指标超参考阈值会打印 `警告:` 并写入报告。按以下规则自动迭代：

- **最多 3 轮**自动迭代（发现问题 → 改一组参数 → 重出预览 → 再看图确认，为一轮）。
- **一轮只改一组**参数：组顺序为 scene/构图 → 影调 → 色彩 → 肤色 → 环境色融入 → 重打光 → 雾感 → 边缘 → 质感 → 渗边/轮廓光 → 阴影/倒影 → 背景微调；用户一次提多条，也拆成多轮逐组改。
- 指标**仅供参考**，以看图复核为准，不机械追指标；不要为了指标好看而破坏自然观感。
- 3 轮后仍不达标：停止迭代，如实说明具体问题、已尝试的修改与建议（如换 B、换构图、改光线条件），**不得把明显“一眼假”的结果说成成功**。

### 步骤 ⑦ 定稿与汇报

- 输出到最终路径：默认目录 `<技能目录>\Output`，默认文件名 `<A主名去掉末尾_抠图>__<B主名>_合成.png`。其中 A 取 `--portrait` 文件主名，若主名以 `_抠图` 结尾且去掉后非空则去掉该后缀（本无 `_抠图` 或去掉后为空则保留原主名）；B 取 `--background` 文件主名。示例：A=`<技能目录>\原图\P1056508_抠图.png` + B=`<技能目录>\原图\P1033776.JPG` → `<技能目录>\Output\P1056508__P1033776_合成.png`。重名自动追加 `_2`、`_3`；`--output` 显式路径优先（预览/报告仍写临时目录）；不覆盖已有文件，除非用户明确同意才传 `--force`。
- 成品输出为 RGB PNG，尺寸与 B 一致（已处理 EXIF 方向与 ICC→sRGB）。
- 成功后程序会打印 `已保存: <绝对路径>`；警告打印 `警告: ...`；业务错误打印 `错误: <中文原因>` 且退出码非 0。
- 用中文向用户汇报以下全部内容：
  1. 成品绝对路径与尺寸。
  2. `scene` 依据：承托面 `surface`、地平线 `horizon_y`、落脚点 `bottom_y`、参考尺度（如有）、无遮挡确认 `occlusion_clear`。
  3. 对 A 生效的参数及直观说明（如“把人像压暗 0.3EV、暖色 -10 以匹配室内灯光”）。
  4. B 是否做了轻微统一调色（`background_grade` 默认 0 不动 B；若动了说明幅度）。
  5. 质检摘要：调前/调后偏差、`halo_index`、`fringe_chroma_index`、`skin_shift_delta_e`，并注明**仅供参考**。
  6. 原图 A、B 的 SHA-256 校验结果（处理前后一致，原图未被修改）；如校验失败程序会报错中止。
  7. 所有警告（参数越界限幅、场景警告、指标超阈值、`surface=wall` 开倒影等）。
  8. 复核结论与局限（如“本技能不支持遮挡穿插”“未做镜头畸变校正”“某某细节仍不够自然”）。

## 5. 角度语义（必须单列并严格遵守）

`relight.angle_deg`、`rim_light.angle_deg`、`cast_shadow.angle_deg` 全部使用同一个约定：**光源方位角（来向）**，即光**从哪里来**，不是影子往哪里去。

| 角度值 | 含义 | 光从哪来 | 影子/明暗表现 |
|--------|------|----------|----------------|
| `0°` | 正上方 | 头顶正上方来光 | 影子向下（脚底下方）；上亮下暗 |
| `90°` | 右侧 | 画面右侧来光 | 影子向左；人物右侧受光、左侧偏暗 |
| `-90°` | 左侧 | 画面左侧来光 | 影子向右；人物左侧受光、右侧偏暗 |
| `180°` | 正下方 | 底部反射光/底光 | 影子向上；下亮上暗，一般很少用 |

- 光从右上方来 → 填 `45°`；光从左上方来 → 填 `-45°`。
- `cast_shadow` 的**影向与光源来向相反**（工具内部已取反，不要自己填反）：例如主光从右上方来，`cast_shadow.angle_deg=45`，影子自动向左下方投射；主光从左侧来（`-90`），影子自动向右。
- 对照示例（主光从右上方来）：`relight.enabled=true`、`relight.angle_deg=45`、`relight.strength=0.2`；`rim_light.enabled=true`、`rim_light.angle_deg=45`（逆光/侧逆光时）；`cast_shadow.enabled=true`、`cast_shadow.angle_deg=45`。主光从左侧来时，三者均填 `-90`。光从正上方来时填 `0°`，影子自然向下。
- 角度必须依据 B 中可见光源/受光面/阴影方向判断；方向不明确时**不要**开启重打光、轮廓光或投射阴影。

## 6. 参数速查（全部参数、范围、默认值与白话含义）

坐标、比例均相对成品画布（B 的宽高）。未列出的字段不存在；`light_wrap` 没有颜色字段（它直接采样 B 局部颜色）；`contact_shadow` 没有宽度字段。

### A. 场景（scene，门禁必填，非融合样式参数）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `scene.surface` | `ground` / `wall` / `none`（必填） | 承托面：地面/地板/草地；墙面/背景板；无承托面拼贴 |
| `scene.horizon_y` | 0~1（`ground` 必填） | 地平线/视平线高度；脚底 `bottom_y` 必须大于 `horizon_y + 0.03` |
| `scene.occlusion_clear` | 布尔（必填，须 `true`） | 摆放区及轮廓无前景遮挡；缺失或 false 拒绝 |
| `scene.scale_reference.head_y` / `.feet_y` | 0~1 且 `feet_y > head_y` | B 中站立参照人物的头顶/脚底位置 |
| `scene.scale_reference.relative_height` | 0.5~1.5（1.0） | 参照人物真实身高 ÷ A 人物真实身高；用于推导 `height_ratio`，偏差 >25% 拒绝 |

### B. 构图（placement）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `center_x` | 0~1（0.5） | 人像包围盒中心在 B 宽度上的位置（0 最左，1 最右） |
| `bottom_y` | 0~1（0.92） | 人像包围盒底边在 B 高度上的位置（0 顶部，1 底部；决定“站哪”） |
| `height_ratio` | 0.05~1.5（0.6） | 人像包围盒高度占 B 高度的比例；有参考人物时取推导初值 |
| `flip_horizontal` | 布尔（false） | 是否水平翻转人像以匹配场景方向 |
| `rotate_deg` | -10~10（0） | 轻微旋转（度），贴合地面坡度或构图 |

> 放置阶段内部先用预乘 alpha 做缩放/旋转再反预乘，透明区残留色不会渗入边缘。

### C. 影调（portrait_adjust）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `exposure_ev` | -2~2（0） | 整体曝光增减（EV，线性光 ×2^EV） |
| `contrast` | -1~1（0） | 对比度强弱，匹配 B 的反差风格 |
| `highlights` | -1~1（0） | 高光区域压暗/提亮（负=压高光，正=提亮高光） |
| `shadows` | -1~1（0） | 阴影暗部提亮/压暗（正=提亮暗部） |
| `whites` | -1~1（0） | 白场/最亮区域提亮或压低 |
| `blacks` | -1~1（0） | 黑场：正值提黑（加雾感），负值压黑 |
| `gamma` | 0.5~2.0（1.0） | 中间调：>1 提亮中间调，<1 压暗中间调 |
| `clarity` | -1~1（0） | 大半径局部对比：正=通透，负=柔和朦胧 |

### D. 色彩（portrait_adjust）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `temperature` | -100~100（0） | 色温/白平衡：正=偏暖黄，负=偏冷蓝（线性光 R/B 增益） |
| `tint` | -100~100（0） | 色调/白平衡：正=偏品红，负=偏绿（G 增益） |
| `saturation` | -1~1（0） | 全局饱和度（Lab 彩度缩放） |
| `vibrance` | -1~1（0） | 自然饱和度：优先调整低饱和区，高饱和区权重趋 0 |
| `hue_shift` | -30~30（0） | 全局色相微调（度） |

### E. 肤色（skin）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `protect` | 0~1（0.35） | 肤色保护强度：白平衡冲击最多衰减 `0.3×protect`，饱和/色相冲击最多衰减 `0.7×protect`（不屏蔽白平衡，肤色仍随环境轻微变化） |
| `skin.temperature` | -50~50（0） | 只改肤色区色温（线性光），去蜡黄/补血色 |
| `skin.hue_shift` | -15~15（0） | 只改肤色区色相（度） |
| `skin.saturation` | -0.5~0.5（0） | 只改肤色区饱和度 |
| `skin.luminance` | -0.3~0.3（0） | 只改肤色区明度（Lab L*） |

### F. 环境色融入（ambient）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `ambient.strength` | 0~1（0） | 亮部/受光面融入 B 环境主光色的强度（线性光分离色调） |
| `ambient.color` | `#RRGGBB` / null（null） | 环境主光色；null=B 调色后上下文的亮部色 |
| `ambient.shadows_strength` | 0~1（0） | 暗部融入 B 阴影环境色的强度 |
| `ambient.shadows_color` | `#RRGGBB` / null（null） | 阴影环境色；null=上下文暗部色 |

### G. 光影与雾感（relight / light_wrap / atmosphere / rim_light）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `relight.enabled` | 布尔（false） | 是否开启方向性重打光（线性光低强度 dodge/burn，保留原明暗形体） |
| `relight.angle_deg` | -180~180（0） | **光源方位角（来向）**，见 §5 |
| `relight.strength` | 0~1（0） | 重打光幅度；常用 0.15~0.35，宁轻勿重 |
| `light_wrap.enabled` | 布尔（false） | 是否开启环境光渗边（采样模糊后的 B 局部分布加光） |
| `light_wrap.strength` | 0~1（0.2） | 渗边加光强度 |
| `light_wrap.width_px` | 1~60（16） | 渗边宽度（成品像素） |
| `atmosphere.strength` | 0~1（0） | 线性光雾感（veiling glare）强度：降对比、抬黑位并向雾色靠拢 |
| `atmosphere.color` | `#RRGGBB` / null（null） | 雾色；null=B 上下文主色调或亮部色 |
| `atmosphere.gradient` | -1~1（0） | 纵向渐变：正值向下雾更浓，负值向上更浓，0 为均匀 |
| `rim_light.enabled` | 布尔（false） | 是否开启逆光/侧逆光轮廓光（线性光 screen 加光） |
| `rim_light.strength` | 0~1（0.3） | 轮廓光强度 |
| `rim_light.angle_deg` | -180~180（0） | **光源方位角（来向）**，同 relight |
| `rim_light.width_px` | 1~60（12） | 轮廓光宽度（成品像素） |
| `rim_light.color` | `#RRGGBB` / null（null） | 轮廓光颜色；null=上下文亮部色 |

### H. 质感（portrait_adjust 中的质感字段，S10 在 S9 清边之后执行）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `clarity` | -1~1（0） | 大半径局部对比；正=立体通透，负=柔和朦胧 |
| `sharpness` | -1~1（0） | 正=USM 锐化，负=柔化 |
| `grain_strength` | 0~1（0） | 颗粒强度（暗部更明显，含轻微色噪） |
| `grain_size_px` | 1~4（1.5） | 颗粒粗细（空间相关尺度） |
| `dof_blur_px` | 0~40（0） | 景深最大模糊半径（sigma=dof_blur_px/2，0=关闭） |
| `dof_focus_y` | 0~1（0.25） | 焦平面位置（相对人像包围盒高度，0=头顶，1=脚底） |
| `dof_range` | 0~1（0.5） | 焦内清晰范围（相对高度），之外向最大模糊平滑过渡 |

### I. 边缘（edge，S9）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `edge.matte_cleanup` | 0~1（0） | 蒙版清理：压掉低透明度残留与孤立杂点 |
| `edge.choke_px` | 0~20（0） | 距离场向内收缩 alpha，去白边/亮边 |
| `edge.feather_px` | 0~30（0） | alpha 羽化（成品像素） |
| `edge.decontaminate` | 0~1（0） | 边缘去色污染：用内侧前景色替换轮廓带颜色，去旧背景色/白边 |

> 边缘组默认全部为 0；执行顺序固定为 `matte_cleanup`（清理）→ `choke_px`（收缩）→ `feather_px`（羽化）→ `decontaminate`（去污）。

### J. 阴影与倒影（contact_shadow / cast_shadow / reflection，S12 生成、S13 合成）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `contact_shadow.enabled` | 布尔（false） | 接触阴影：由轮廓底部逐列最低前景像素生成，让脚底/底边“落地” |
| `contact_shadow.opacity` | 0~1（0.45） | 接触阴影峰值强度（线性光乘法衰减，保留 B 纹理） |
| `contact_shadow.blur_px` | 0~100（18） | 接触阴影扩散（模糊）半径 |
| `contact_shadow.offset_y_px` | -50~50（4） | 接触阴影相对轮廓底部的垂直偏移（正=向下） |
| `cast_shadow.enabled` | 布尔（false） | 投射阴影：轮廓沿地面投影，近实远虚、远端更淡 |
| `cast_shadow.angle_deg` | -180~180（0） | **光源方位角（来向）**；影向自动取反（光从右来→影向左，光从上来→影向下） |
| `cast_shadow.length_ratio` | 0~2（0.8） | 投射阴影长度相对人像显示高度 |
| `cast_shadow.opacity` | 0~1（0.35） | 投射阴影近端不透明度（向远端衰减） |
| `cast_shadow.blur_px` | 0~100（20） | 投射阴影基础模糊（随距离分档增大） |
| `reflection.enabled` | 布尔（false） | 地面/桌面倒影：翻转 + 纵向压缩 + 渐进模糊 + 渐隐 |
| `reflection.opacity` | 0~1（0.25） | 倒影不透明度 |
| `reflection.length_ratio` | 0~1（0.35） | 倒影可见长度相对人像显示高度 |
| `reflection.blur_px` | 0~50（6） | 倒影模糊（远端更大） |
| `reflection.fade` | 0~1（0.85） | 由近到远渐隐程度 |
| `reflection.squash` | 0.2~1.0（0.6） | 倒影纵向透视压缩系数（越小越扁） |
| `reflection.surface_rect` | `[x0,y0,x1,y1]` / null（null） | 反光面区域（画布归一化）；null=人像正下方区域；区域外倒影裁掉 |

### K. 背景微调（background_grade，S1）

| 参数 | 范围（默认） | 白话含义 |
|------|--------------|----------|
| `background_grade.exposure_ev` | -0.3~0.3（0） | 对 B 的轻微曝光统一（线性光） |
| `background_grade.contrast` | -0.3~0.3（0） | 对 B 的轻微对比度统一 |
| `background_grade.saturation` | -0.3~0.3（0） | 对 B 的轻微饱和度统一 |
| `background_grade.temperature` | -30~30（0） | 对 B 的轻微色温统一（线性光） |

> `background_grade` 默认 0 不动 B；仅当 B 的色调明显冲突且小幅统一更协调时才微调 B，并如实汇报。

## 7. 调参原则与自然语言微调映射

0. **分组分步调整，禁止一次全改**：按组顺序逐组进行（scene/构图 → 影调 → 色彩 → 肤色 → 环境色融入 → 重打光 → 雾感 → 边缘 → 质感 → 渗边/轮廓光 → 阴影/倒影 → 背景微调）；**每一轮只改一组参数**，重出预览看图确认后再改下一组；用户一次提多条修改时按组拆成多轮。若 `scene` 门禁拒绝，先解决场景兼容问题（换位置/换图），不得靠改 `scene` 假值绕过。
1. **以 B 为基准**：A 往 B 的环境靠，不反过来大幅改 B。
2. **先大后小**：先定场景与构图（`scene`、位置/大小/翻转/旋转）→ 影调 → 色彩/肤色 → 环境色 → 光影/雾感 → 边缘 → 质感 → 渗边/轮廓光 → 阴影/倒影 → 背景微调。
3. **宁轻勿重**：能小幅度解决就不大改；肤色自然优先于“数值一致”；重打光常用强度 0.15~0.35；`skin.protect` 默认 0.35。
4. **结合看图与指标**：统计建议与质检指标只是起点/提示（仅供参考）；以视觉复核为准，不机械追指标。
5. **光向有依据**：`relight.angle_deg`、`rim_light.angle_deg`、`cast_shadow.angle_deg` 全部填**光源来向方位角**，必须依据 B 中可见光源/受光面/阴影方向判断；方向不明确时不开重打光、轮廓光与投射阴影。
6. **阴影/倒影有依据**：B 中没有可承接阴影的地面/墙面时不开投射/接触阴影（`surface=none` 直接禁止）；没有光滑反光表面时不开倒影（用 `surface_rect` 限定反光面）；`surface=wall` 开倒影会有警告，应复核或关闭。
7. **默认不动 B**：仅当 B 的色调明显冲突且小幅调整更协调时才用 `background_grade` 微调 B，并如实汇报。
8. **自然语言微调映射表**（用户只提自然语言，AI 负责换算为参数并每次只改一组，改后重出预览确认）：

| 用户自然语言 | 对应参数与建议幅度 |
|--------------|--------------------|
| “靠右一点 / 靠左一点” | `placement.center_x` ±0.05~0.1 |
| “大一点 / 小一点” | `placement.height_ratio` ±0.05~0.1（并复核对齐 `scale_reference` 尺度校验） |
| “太亮 / 太暗” | `portrait_adjust.exposure_ev` ∓0.2~0.4 |
| “对比太强 / 太灰” | `portrait_adjust.contrast` ∓0.1~0.2 |
| “颜色太冷 / 太暖” | `portrait_adjust.temperature` ±10~20 |
| “太艳 / 太灰” | `portrait_adjust.saturation` ∓0.1~0.2 |
| “脸太暗 / 太黄 / 太红” | `skin.luminance` / `skin.temperature` / `skin.saturation` / `skin.hue_shift` 小幅调整 |
| “光是从左边来的，人像光向不对” | `relight.enabled=true`、`relight.angle_deg=-90`（光源来向为左侧）、`relight.strength=0.15~0.35` |
| “逆光/边缘有点假” | `rim_light.enabled=true`（`angle_deg` 填来光方位）或 `light_wrap.enabled=true` 小幅度 |
| “画面有点雾 / 不够通透” | `atmosphere.strength`（及 `gradient`）或 `portrait_adjust.blacks` / `clarity` |
| “阴影太重 / 没有阴影” | 对应阴影的 `opacity`、`enabled` |
| “地上没有影子 / 想要倒影更好” | `cast_shadow` / `reflection`（确认反光面后设 `surface_rect`） |
| “边缘有白边 / 彩边” | `edge.choke_px` ↑、`edge.decontaminate` ↑，必要时 `edge.matte_cleanup` ↑ |
| “有颗粒感 / 太糊 / 太锐 / 脚部太清楚” | `grain_strength`、`sharpness`、`clarity`、`dof_blur_px`/`dof_focus_y`/`dof_range` |
| “背景有点不一样 / 整体不搭” | `background_grade` 小幅调整 |

## 8. 质量复核清单（9.7，逐项看图检查）

每次预览/成品都必须打开图逐项检查，不能只读指标：

1. **构图与落地**：人物大小与 B 场景/其他人物比例合理（与参考人物尺度一致）；脚底/承托边落在地面/墙面合理位置，位于地平线之下，不悬空；无异常切头切脚、水平线不歪。
2. **遮挡关系**：A 轮廓未被 B 中物体/人物以不合理方式“该挡未挡”；若发现摆放区应有前景遮挡而未被挡，说明场景不兼容，应换位置或拒绝，而不是继续修图。
3. **边缘**：无明显白边、彩边、旧背景色晕、锯齿、硬切；发丝与衣物边缘过渡自然；深/浅背景上都无镶边。
4. **光影方向**：受光面/背光面方向与 B 主光一致；明暗过渡合理；逆光/环境反光时边缘有合理轮廓光（不夸张）。
5. **影调**：明暗、对比度、高光/阴影层次与 B 协调；人像不“发光”“发闷”“过灰/死黑”。
6. **色彩与肤色**：肤色自然，无明显偏青/偏橙/偏绿；色温与 B 协调；整体饱和度不突兀；亮部/暗部有环境色融入感（非死灰调）。
7. **阴影与接触**：人物底部与承接面有接触阴影，不悬浮；投射阴影方向与光源相反、近实远虚、远端更淡、非纯黑死硬；光滑反光面倒影合理（若开启）。
8. **质感**：清晰度、颗粒粗细与 B 接近；无“贴纸感”“高清大图贴进低清糊图”；景深过渡合理。
9. **身份与完整性**：人物五官、服饰、体型与 A 一致，未变形未重绘；A 主体在成品中合理可见（允许用户认可的出画裁切）。

## 9. 专业质检指标（match_metrics，仅供参考，仅警告不阻断）

- 调前 = 仅完成 S2 放置后的 A 图层（与成品同几何）；调后 = 完成 S2~S11 后的 A 图层。B 参考统计优先用 `--roi`，未给时取人像包围盒外扩 25% 的局部邻域。调前/调后各算一次，观察偏差是否朝 B 靠拢以及是否引入新问题。
- `compose.py --report` 输出的 `match_metrics` 含 `before`、`after`（字段：`delta_l`、`delta_std`、`delta_chroma`、`delta_b`、`sharpness_ratio`、`noise_ratio`）、`halo_index`、`fringe_chroma_index`、`skin_shift_delta_e`、`thresholds`、`warnings`；报告还含 `output`、`applied`、`input_sha256`、顶层 `warnings`。

| 指标 | 含义 | 参考阈值（仅警告） |
|------|------|--------------------|
| 亮度差 ΔL*（`delta_l`） | 调后 A 前景 L* 均值 − B 局部 L* 均值 | 调后 \|ΔL*\| ≤ 8 |
| 对比度差 Δstd（`delta_std`） | 调后 A 前景 L* 标准差 − B 局部标准差 | 调后 \|Δstd\| ≤ 8 |
| 饱和度差 Δchroma（`delta_chroma`） | 调后 A 前景平均 chroma − B 局部平均 chroma | 调后 \|Δchroma\| ≤ 12 |
| 色温差 Δb*（`delta_b`） | 调后 A 前景平均 b* − B 局部平均 b* | 调后 \|Δb*\| ≤ 8 |
| 锐度比（`sharpness_ratio`） | 调后 A 前景锐度 ÷ B 局部锐度 | 0.5~2.0；分母 <1e-6 且分子 >1e-6 返回 null 不告警；均接近 0 取 1.0 |
| 噪点比（`noise_ratio`） | 调后 A 前景噪点 ÷ B 局部噪点 | 0.5~2.0；同上 |
| 边缘光晕指数 `halo_index` | alpha≥0.5 内侧 3px 带与外侧 3px 带的 Lab L* 均值差（正=亮边，负=暗边） | \|halo_index\| ≤ 6 |
| 彩边指数 `fringe_chroma_index` | 同一内/外带的 Lab chroma 均值差（正=外源彩边/旧背景色） | \|fringe_chroma_index\| ≤ 10 |
| 肤色漂移 `skin_shift_delta_e` | 调前/调后肤色像素（同位置、A 前景且原肤色蒙版 >0.3）平均 Lab 色差 ΔE | ≤ 8（暖光/夕阳下正常变化也可能超，仅提示复核） |

- 超阈值时只在 stdout 与 report 中打印 `警告: ...`，**不阻断输出**；指标只是提示，**以看图复核为准**，不机械追指标。
- 完整报告结构：`{ "output": "...", "applied": {生效 plan（含 scene）}, "match_metrics": { "before": {...}, "after": {...}, "halo_index": ..., "fringe_chroma_index": ..., "skin_shift_delta_e": ..., "thresholds": {...}, "warnings": [...] }, "input_sha256": {"portrait": "...", "background": "..."}, "warnings": [...] }`。

## 10. 常见失败与处理（统一如实转述中文错误）

| 情况 | 处理 |
|------|------|
| 未装环境（`.venv` 不存在） | 停止并提示用户双击技能目录下 `setup.bat`；不得改用系统 Python。 |
| A 无 alpha / 全不透明 / 全透明 | 拒绝合成，提示先用“人像抠图”技能 `darcy-person-picture-cut-skill` 生成透明底 PNG。 |
| A 非真实人类 | 拒绝并说明看到的主体类型。 |
| 看不到图 / 模型无视觉能力 | 立即停止，请用户换支持视觉的模型；禁止盲合、禁止编造看图结论。 |
| 缺少 `scene` | 门禁拒绝“缺少 scene 场景几何信息”；先按 §3 看图判断并补全，无法判断则换图/拒绝，不得伪造。 |
| `ground` 缺 `horizon_y` | 门禁拒绝“地面场景缺少 scene.horizon_y”；重新看图确定地平线，不得编造。 |
| `bottom_y ≤ horizon_y + 0.03` | 门禁拒绝“脚底不高于地平线+0.03”；上移构图或换图/换承托面。 |
| `scale_reference` 推导高度与 `height_ratio` 偏差 >25% | 门禁拒绝；按 `suggest_height_ratio` 重设 `height_ratio` 或修正参考尺度。 |
| `occlusion_clear` 缺失或 false | 门禁拒绝“摆放区存在前景遮挡或未确认无遮挡”；本技能不支持遮挡穿插，换位置或换图。 |
| `surface=none` 却开接触/投射阴影或倒影 | 门禁拒绝；关闭这些效果或换有承托面的场景。 |
| `surface=wall` 开倒影 | 非阻断 `警告:`（墙面倒影可能不符合真实透视）；复核后关闭或确认保留并告知用户。 |
| 缺 `--plan` | 打印 `错误:` 缺少 `--plan` 参数并返回非 0；不得绕过方案直接合成。 |
| 输出已存在 | 未传 `--output` 时默认输出到 `<技能目录>\Output`，重名自动改名 `_2`、`_3`；若显式 `--output` 已存在且未传 `--force`，报 `错误: 输出文件已存在...`；只有用户明确同意才传 `--force`。 |
| 输入/输出格式不支持、文件损坏、路径不存在 | 转述中文 `错误:` 与退出码非 0，不产生输出。 |
| 非法 JSON / 未知字段 / 类型错误 | 报中文 `错误:`（解析失败/字段错误），修正方案 JSON 后重试。 |
| 参数越界 | 自动限幅并打印 `警告: 参数 ... 超出范围 ... 已限制为 ...`；如实告知用户已截断。 |
| 原图 SHA-256 前后不一致 | 程序报错中止；检查磁盘/权限或文件是否被其他程序修改，不交付成品。 |
| 3 轮迭代后仍不自然 | 停止并如实汇报具体问题、修改记录与建议（换 B/换构图/换光线条件）；不得谎称成功。 |
