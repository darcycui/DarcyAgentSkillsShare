# 人像合成技能真实素材校准记录（计划 v2 任务 22）

## 1. 基本信息

- **文档文件名对应日期**：2026-12-18（计划指定文件名）；**执行日期**：2026-12-19。
- **开发目录**：`C:\Users\DarcyCH\Documents\OpenCode\人像合成skill`（下称“开发目录”）。
- **关联验证报告**：[2026-12-18-darcy-person-picture-composite-skill-verification.md](2026-12-18-darcy-person-picture-composite-skill-verification.md)（绝对路径 `C:\Users\DarcyCH\Documents\OpenCode\人像合成skill\docs\verification\2026-12-18-darcy-person-picture-composite-skill-verification.md`，任务 23 全局安装与端到端验收；与本校准记录互链）。
- **临时工作目录（全部校准产物只写此处）**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\`（下称“临时目录”）。
- **操作系统与运行时**：Windows（win32）；`.venv` Python 3.14.11；依赖版本：pillow 13.0.0、numpy 2.5.5、scipy 1.18.1、scikit-image 0.26.0、pytest 9.2.0。
- **模型视觉能力说明**：本次执行模型支持图片输入，已通过看图工具（`read`）实际打开查看上游素材 A/B、各场景初稿与迭代预览及裁剪细节图，并据此完成 9 项复核清单与逐轮判定；未出现“看不到图”的阻塞。
- **图像生成工具尝试**：按计划步骤 2，调用当前环境图像生成工具生成缺失类别 B 场景（共 5 次尝试，写入临时目录），工具返回 `Invalid credential`，无法生成；按计划不伪造素材来源，改用现有真实上游素材尽量覆盖，缺失类别在本文件第 3、9 节如实标明。

## 2. 素材清单与只读校验

上游素材目录 `C:\Users\DarcyCH\Documents\OpenCode\抠图skill\` 全程只读。所有校准合成均显式传入 `--output`（指向临时目录），未使用默认输出路径；未在上游目录创建/修改任何文件。

### 2.1 实际使用的素材（只读）

| 用途 | 上游文件（相对 `C:\Users\DarcyCH\Documents\OpenCode\抠图skill\`） | 原始尺寸 / 模式 | SHA-256（校准前后一致） |
|------|---------------------------------------------------------------|------------------|---------------------------|
| A（半身男像） | `tests\fixtures\portrait_抠图.png` | 1200×1800 RGBA | `bf2427a8b9f40a7a2fe09ff248b61836b2f154c974cdafd613fed113f5ceab60` |
| A（白裙全身女孩） | `P1056508_抠图.png` | 4000×6000 RGBA | `3eeac4c436acdaae02f50e30cb746739ac3b5f928e7eddceb7abb12b2961c6ec` |
| B（喷泉广场阴天） | `P1056508.JPG` | 6000×4000 RGB（EXIF 转正显示 4000×6000） | `600bf95918371fd6fc1bee6699275595b515429fc4be049e79ae5701e8b11386` |
| B（黄昏城市高架） | `P1023289.JPG` | 6000×4000 RGB（EXIF 转正显示 4000×6000） | `f33e08cb243f7f557c0c638928c46372b2d6196cf77d41b6c41c387c8692fe2b` |
| B（红墙生日宴室内） | `P1033776.JPG` | 6000×4000 RGB | `28b08019ffabee8df6cf82367057203cc407e08f459d7db14164188b0f55961f` |
| B（会议合影） | `tests\fixtures\group.png` | 1200×800 RGB | `2ac48cde044485a185d004d330bc70b970caca42fb0c1c7fc9ab4f9bd1827d89` |
| B（雪山蓝天） | `tests\fixtures\landscape.png` | 1200×800 RGB | `cd0ff4c6787c49566cb2234fbae43d559030d0618eda283e9286f52f119117c6` |

### 2.2 基线校验结果

- 基线文件：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\materials_sha256.json`（记录 14 个上游图片文件的尺寸、模式、SHA-256，另含 `portrait_不去污.png`、`group_抠图.png`、`portrait.png`、`测试 人像*.png` 等未使用/重复素材）。
- 校准结束后复核：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\materials_check.txt` 记录 **14/14 全部“未修改”**（SHA-256 与基线逐一相同）。
- 上游目录文件时间戳核查：全部文件最后修改时间均不晚于 2026-12-12，未出现本次校准期间新增或改写的输出文件。
- 说明：`C:\Users\DarcyCH\Downloads\壁纸\` 下存在非上游壁纸（高山湖真实壁纸、风格化咖啡厅插画），因非上游真实素材且插画风格不代表真实光照，本次未混入场景表；缺失类别不作伪造填充。

## 3. 场景矩阵总览

| 计划必测类别 | 覆盖情况 | 场景编号 / 说明 |
|--------------|----------|-----------------|
| 1. 户外平光 | 已覆盖（2 例） | S01 阴天喷泉广场（P1056508.JPG + portrait_抠图）；S02 户外晴天山景拼贴（landscape + portrait_抠图，计划示例组合） |
| 2. 逆光/侧逆光 | 已覆盖 | S03 黄昏城市高架侧逆光（P1023289.JPG + P1056508_抠图，开启 relight/rim_light/contact_shadow/cast_shadow） |
| 3. 室内暖光 | 已覆盖 | S04 红墙钨丝灯生日宴（P1033776.JPG + portrait_抠图） |
| 4. 夜景/低光高噪点反光地面（reflection） | **缺失** | 无可用真实夜景/湿地面反光素材；图像生成工具因 `Invalid credential` 不可用。`reflection` 相关默认值本次未经真实素材校准，仅有单元/集成测试覆盖 |
| 5. 强色偏场景 | 已覆盖（非霓虹） | S06 蓝橙黄昏强色偏（P1023289.JPG + portrait_抠图）；未覆盖纯霓虹/强彩光 |
| 6. 合影空位 | 已覆盖 | S05 会议合影前景补人（group.png + portrait_抠图） |
| 7. 附加：浅景深虚化背景 | 部分覆盖 | S05 的 B 为虚化会议室背景（前景主体清晰度显著高于背景），用于验证“前景补人”；无独立浅景深场景 |
| 7. 附加：深肤色/暖光肤色 | 部分覆盖 | S04 覆盖暖光下浅肤色；无深肤色透明底人像 A 素材，深肤色未测 |
| 8. 被拒场景（≥2） | 已覆盖（5 例） | R1~R5，见第 5 节 |

## 4. 各场景校准记录

> 通用说明：每场景初稿 plan 由看图判断 + `inspect_images.py` 建议确定为初始值，随后最多迭代 3 轮，**每轮只改一组参数**，每轮重出预览并看图确认；每轮产物归档在 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\rounds\`（`Sxx_Rn.png`、`Sxx_Rn_report.json`、`Sxx_Rn_plan.json`、`Sxx_Rn_compose.log`），逐轮改动与原因见 `outputs\rounds_log.json`。最终产物保留在 `outputs\` 与 `scenes\`。以下数值均为最终报告 `match_metrics`（`before` 为仅放置后的 A 图层相对 B ROI，`after` 为完成 S2~S11 后相对同一 B ROI）。

### 4.1 S01 户外平光（阴天广场）

- **A / B（只读）**：`C:\Users\DarcyCH\Documents\OpenCode\抠图skill\tests\fixtures\portrait_抠图.png` / `C:\Users\DarcyCH\Documents\OpenCode\抠图skill\P1056508.JPG`
- **scene**：`surface=ground`、`horizon_y=0.55`、`occlusion_clear=true`、`scale_reference=null`（B 为喷泉广场阴天，漫射光；A 为近景自拍式半身像，置于右下前景，底部出画）。
- **最终产物**：
  - plan：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\scenes\S01_plan.json`
  - report：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S01_report.json`
  - 成品预览：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S01_outdoor_overcast.png`（4000×6000）
  - ROI：`0.50,0.35,1.0,1.0`；inspect 统计：`outputs\S01_inspect.json`
- **关键生效参数**：`placement: center_x=0.80, bottom_y=1.0, height_ratio=0.48`；`portrait_adjust: exposure_ev=-0.32, highlights=-0.15, contrast=0.02, shadows=0.05, temperature=-10, saturation=-0.08, vibrance=-0.02, sharpness=0.25`；`ambient: strength=0.16, shadows_strength=0.12`；`edge: decontaminate=0.30, matte_cleanup=0.20`；其余方向光/阴影/雾感默认关闭。
- **指标**：

| 指标 | before | after | 参考阈值 | after 是否告警 |
|------|--------|-------|----------|----------------|
| ΔL* | 26.51 | 18.42 | \|ΔL*\|≤8 | 是（18.42） |
| Δstd | 13.52 | 9.10 | \|Δstd\|≤8 | 是（9.10） |
| Δchroma | -0.46 | -1.32 | \|Δchroma\|≤12 | 否 |
| Δb* | 2.19 | -0.07 | \|Δb*\|≤8 | 否 |
| 锐度比 | 0.65 | 0.55 | 0.5~2.0 | 否 |
| 噪点比 | 0.69 | 0.70 | 0.5~2.0 | 否 |
| halo_index | — | 2.05 | \|·\|≤6 | 否 |
| fringe_chroma_index | — | -0.28 | \|·\|≤10 | 否 |
| skin_shift_delta_e | — | 7.23 | ≤8 | 否 |

- **迭代记录（3 轮）**：
  1. **R1 影调**（`exposure_ev -0.10→-0.32`、`highlights -0.05→-0.15`）：初稿人物比阴天暗背景明显偏亮、白 T 恤高光偏跳；压暗后 ΔL* 26.51→18.83，人物不再“发光”，确认影调方向正确。
  2. **R2 环境色融入**（`ambient.strength 0.10→0.16`、`shadows_strength 0.08→0.12`）：压暗后人物仍略显“净白”，增加阴天环境光与暗部色进入后肤色/衣褶更贴环境；ΔL* 18.42、锐度比 0.44 略低于下限（低分辨率 A 放大到 6000px 画幅后比 B 偏软）。
  3. **R3 质感**（`sharpness 0.0→0.25`）：只提升人像锐度；锐度比 0.44→0.55 恢复参考范围，五官/发丝清晰度接近 B，边缘 halo/fringe 仍保持 2.05/-0.28 正常。
- **9 项复核清单（看图结论）**：
  1. 构图与落地：通过（右下前景半身，胸部自然出画不悬浮，与喷泉背景人物透视合理）。
  2. 遮挡关系：通过（未遮挡背景主体建筑/喷泉关键部位，位置留白合理）。
  3. 边缘：通过（发丝/肩部无白边彩边，halo 2.05、fringe -0.28；右肩贴近画幅黑边属自然暗背景）。
  4. 光影方向：通过（阴天漫射光，人物正面受光均匀，无错误硬方向光）。
  5. 影调：可接受（ΔL* 18.42、Δstd 9.10 告警；深色阴天背景前的白 T 恤人物偏亮属固有反差，观感未过曝、无“发光”）。
  6. 色彩与肤色：通过（肤色自然略淡，Δb* -0.07、Δchroma -1.32，无偏青/偏橙）。
  7. 阴影与接触：通过（半身近景无脚/无承接面，按规范不开接触/投射阴影，无假影子）。
  8. 质感：通过（锐度比 0.55、噪点比 0.70；锐度调整后与 B 细节接近，无贴纸高清感）。
  9. 身份与完整性：通过（五官、眼镜、T 恤图案未变形重绘）。
- **最终判定**：可接受但有局限（亮人物/暗阴天背景的固有 ΔL*/Δstd 告警；源图分辨率较低，靠质感组补齐）。

### 4.2 S02 户外晴天/山景拼贴（计划示例组合）

- **A / B（只读）**：`C:\Users\DarcyCH\Documents\OpenCode\抠图skill\tests\fixtures\portrait_抠图.png` / `C:\Users\DarcyCH\Documents\OpenCode\抠图skill\tests\fixtures\landscape.png`
- **scene**：`surface=none`、`horizon_y=null`、`occlusion_clear=true`、`scale_reference=null`（拼贴式半身像置于右侧山峰前空区，无承托面）。
- **最终产物**：
  - plan：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\scenes\S02_plan.json`
  - report：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S02_report.json`
  - 成品预览：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S02_landscape_collage.png`（1200×800）
  - ROI：`0.55,0.25,1.0,1.0`；inspect 统计：`outputs\S02_inspect.json`
- **关键生效参数**：`placement: center_x=0.78, bottom_y=1.0, height_ratio=0.62`；`portrait_adjust: exposure_ev=-0.38, contrast=0.04, highlights=-0.18, shadows=0.12, temperature=-16, saturation=0.04, vibrance=0.04, clarity=0.05`；`ambient: strength=0.16, shadows_strength=0.14`；`edge: decontaminate=0.35, matte_cleanup=0.20`；其余默认关闭。
- **指标**：

| 指标 | before | after | 参考阈值 | after 是否告警 |
|------|--------|-------|----------|----------------|
| ΔL* | 14.76 | 7.52 | \|ΔL*\|≤8 | 否 |
| Δstd | 8.46 | 3.64 | \|Δstd\|≤8 | 否 |
| Δchroma | -13.53 | -13.48 | \|Δchroma\|≤12 | 是（-13.48） |
| Δb* | 21.87 | 16.72 | \|Δb*\|≤8 | 是（16.72） |
| 锐度比 | 1.64 | 1.24 | 0.5~2.0 | 否 |
| 噪点比 | 1.22 | 1.06 | 0.5~2.0 | 否 |
| halo_index | — | -0.37 | \|·\|≤6 | 否 |
| fringe_chroma_index | — | -10.29 | \|·\|≤10 | 是（-10.29） |
| skin_shift_delta_e | — | 8.46 | ≤8 | 是（8.46） |

- **迭代记录（3 轮）**：
  1. **R1 scene/构图**（`bottom_y 0.94→1.0`、`height_ratio 0.55→0.62`）：初稿躯干底边在画幅下缘被截断且略悬空；调整后躯干自然出画，人物占高与山景比例协调。ΔL*=13.63、Δb*=17.71。
  2. **R2 影调**（`exposure_ev -0.05→-0.38`、`contrast 0.08→0.04`、`highlights -0.05→-0.18`、`shadows 0.0→0.12`）：初稿白 T 恤偏亮；压暗并柔化对比后 ΔL* 13.63→7.59 进入阈值，人物不再跳出画面。
  3. **R3 色彩**（`temperature -12→-16`、`saturation 0.06→0.04`、`vibrance 0.08→0.04`）：初稿人像明显偏暖偏艳、与雪山冷蓝不协调；降温收饱和后白 T 恤更贴山景色调，Δb* 17.44→16.72、Δchroma -13.53→-13.48；肤色偏移 DE 7.81→8.46 略超阈值，脸部仍保持自然暖肤色（相对冷蓝山景略暖属人像固有），停止继续迭代。
- **9 项复核清单（看图结论）**：
  1. 构图与落地：通过（右侧半身像底边出画不悬空，主峰位于左侧视觉留白合理）。
  2. 遮挡关系：通过（`surface=none` 拼贴人像；未与背景实体产生不合理穿插，无应挡未挡）。
  3. 边缘：可接受（halo -0.37、无亮环；fringe -10.29 略超，人物边缘比高饱和山景更暗/低彩，发丝外缘近看略软，但无彩边/白边）。
  4. 光影方向：通过（未开方向重打光，A 正面光与山景日照方向无冲突，无明显逆光错位）。
  5. 影调：通过（ΔL* 7.52、Δstd 3.64 均在阈值内，白 T 恤层次保留）。
  6. 色彩与肤色：可接受（Δchroma -13.48、Δb* 16.72、skin_shift_delta_e 8.46 告警；人像相对冷蓝山景偏暖、比高饱和山景偏低饱和，白 T 恤略偏亮，但脸部与皮肤观感自然，未出现偏青发灰；受 3 轮上限停止）。
  7. 阴影与接触：通过（`surface=none` 不适用，未开阴影）。
  8. 质感：通过（锐度比 1.24、噪点比 1.06，与 B 接近）。
  9. 身份与完整性：通过（人物五官、眼镜、T 恤图案与 A 一致）。
- **最终判定**：可接受但有局限（拼贴感与相对山景的暖/低饱和差异；3 轮未再调肤色组与边缘去污）。

### 4.3 S03 逆光/侧逆光（黄昏城市）

- **A / B（只读）**：`C:\Users\DarcyCH\Documents\OpenCode\抠图skill\P1056508_抠图.png` / `C:\Users\DarcyCH\Documents\OpenCode\抠图skill\P1023289.JPG`
- **scene**：`surface=ground`、`horizon_y=0.88`、`occlusion_clear=true`、`scale_reference=null`（B 为黄昏高架与沥青路面，左侧低角度暖光；A 为白裙全身女孩，置于近侧车道）。
- **最终产物**：
  - plan：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\scenes\S03_plan.json`
  - report：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S03_report.json`
  - 成品预览：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S03_dusk_backlit.png`（4000×6000）
  - ROI：`0.30,0.68,0.72,1.0`；inspect 统计：`outputs\S03_inspect.json`
- **关键生效参数**：`placement: center_x=0.55, bottom_y=0.975, height_ratio=0.24`；`portrait_adjust: exposure_ev=-0.75, contrast=0.03, highlights=-0.25, shadows=0.08, temperature=-12, saturation=-0.12, vibrance=-0.05, grain_strength=0.04, grain_size_px=1.4, sharpness=0.05`；`ambient: strength=0.12, shadows_strength=0.22`；`relight: enabled=true, angle_deg=-90, strength=0.22`（光源来向左侧）；`rim_light: enabled=true, strength=0.24, angle_deg=-90, width_px=10`；`atmosphere: strength=0.05`；`edge: feather_px=0.5, choke_px=0.5, decontaminate=0.25, matte_cleanup=0.10`；`contact_shadow: enabled=true, opacity=0.55, blur_px=10, offset_y_px=3`；`cast_shadow: enabled=true, angle_deg=-90, length_ratio=0.8, opacity=0.45, blur_px=16`（内部按反方向投向右后方）。
- **指标**：

| 指标 | before | after | 参考阈值 | after 是否告警 |
|------|--------|-------|----------|----------------|
| ΔL* | 34.53 | 20.99 | \|ΔL*\|≤8 | 是（20.99） |
| Δstd | 3.39 | -1.88 | \|Δstd\|≤8 | 否 |
| Δchroma | -4.19 | -6.68 | \|Δchroma\|≤12 | 否 |
| Δb* | -3.93 | -5.58 | \|Δb*\|≤8 | 否 |
| 锐度比 | 2.27 | 1.20 | 0.5~2.0 | 否 |
| 噪点比 | 1.90 | 1.42 | 0.5~2.0 | 否 |
| halo_index | — | 16.00 | \|·\|≤6 | 是（16.00） |
| fringe_chroma_index | — | -0.87 | \|·\|≤10 | 否 |
| skin_shift_delta_e | — | 12.24 | ≤8 | 是（12.24） |

- **迭代记录（3 轮）**：
  1. **R1 影调**（`exposure_ev -0.25→-0.75`、`contrast 0.08→0.03`、`highlights 0.05→-0.25`、`shadows 0.05→0.08`）：初稿白裙在黄昏暗路面过亮；压曝光/高光并柔化对比后白裙明显融入暮色，ΔL* 34.53→21.00，确认影调为主因。
  2. **R2 渗边/轮廓光**（`rim_light.strength 0.26→0.24`）：暗背景上左侧轮廓光略抢眼，微降后边缘更克制；halo 15.95→15.86，其余指标基本不变。
  3. **R3 阴影/倒影**（`contact_shadow: opacity 0.42→0.55, blur 14→10, offset_y 2→3`；`cast_shadow: length_ratio 0.65→0.8, opacity 0.30→0.45, blur 18→16`）：脚底接地感偏弱；加强后脚底接触更实，右侧投射影更明显（深色沥青上仍较低调），未见硬黑死影或方向错误。
- **9 项复核清单（看图结论）**：
  1. 构图与落地：通过（全身像高 24%，脚底 0.975 低于地平线 0.88，位于近侧车道；头身/脚部无异常切边）。
  2. 遮挡关系：通过（未与高架、护栏、车辆发生不合理穿插；无前景遮挡物未处理）。
  3. 边缘：可接受（halo 16.00 超阈值，主因白裙/白袜与深色路面的固有高反差，内带亮、外带暗；fringe -0.87 正常；未见彩边/明显锯齿；发丝边缘干净）。
  4. 光影方向：通过（依 B 左侧低角度暖光（方位角 -90°）设置 relight 与 rim_light，左侧暖调轮廓克制；投射影向右，方向与右侧受光面关系合理）。
  5. 影调：可接受（压暗后白裙仍比暗路面亮 ΔL* 20.99；观感是“黄昏暗环境中的浅色裙”，未出现发光白块；Δstd -1.88 正常）。
  6. 色彩与肤色：可接受（肤色偏暗暖，skin_shift_delta_e 12.24 属黄昏暖光下预期肤色变化，设计已注明；Δb* -5.58、Δchroma -6.68 正常，无偏青/偏绿）。
  7. 阴影与接触：通过（脚底接触影可见、不悬浮；投射影方向向右、近实远虚且不黑死；深色路面上存在感偏弱属合理限制）。
  8. 质感：通过（锐度比 1.20、噪点比 1.42，颗粒 0.04 匹配黄昏轻微噪点）。
  9. 身份与完整性：通过（五官、白裙、玩偶与姿势完整未变形）。
- **最终判定**：可接受但有局限（暗背景亮白裙的 halo 与 ΔL* 告警、黄昏暖光肤色偏移；投射影在深色路面可见度低）。

### 4.4 S04 室内暖光（红墙钨丝灯）

- **A / B（只读）**：`C:\Users\DarcyCH\Documents\OpenCode\抠图skill\tests\fixtures\portrait_抠图.png` / `C:\Users\DarcyCH\Documents\OpenCode\抠图skill\P1033776.JPG`
- **scene**：`surface=wall`、`horizon_y=null`、`occlusion_clear=true`、`scale_reference=null`（B 为红墙生日宴，家人位于画面左侧 x≤0.72；A 置于右侧墙面/座椅旁空位，避开家人）。
- **最终产物**：
  - plan：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\scenes\S04_plan.json`
  - report：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S04_report.json`
  - 成品预览：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S04_indoor_warm.png`（6000×4000）
  - ROI：`0.75,0.40,1.0,1.0`；inspect 统计：`outputs\S04_inspect.json`
- **关键生效参数**：`placement: center_x=0.935, bottom_y=1.0, height_ratio=0.44`；`portrait_adjust: exposure_ev=-0.50, contrast=0.04, highlights=-0.32, shadows=0.10, whites=-0.12, temperature=42, tint=4, saturation=-0.04, vibrance=0.02`；`ambient: strength=0.25, shadows_strength=0.18`；`edge: decontaminate=0.30, matte_cleanup=0.20`；其余默认关闭。
- **指标**：

| 指标 | before | after | 参考阈值 | after 是否告警 |
|------|--------|-------|----------|----------------|
| ΔL* | 16.37 | 7.12 | \|ΔL*\|≤8 | 否 |
| Δstd | 6.56 | -0.50 | \|Δstd\|≤8 | 否 |
| Δchroma | -16.54 | -9.71 | \|Δchroma\|≤12 | 否 |
| Δb* | -9.29 | -3.29 | \|Δb*\|≤8 | 否 |
| 锐度比 | 1.41 | 0.79 | 0.5~2.0 | 否 |
| 噪点比 | 1.11 | 0.83 | 0.5~2.0 | 否 |
| halo_index | — | -6.59 | \|·\|≤6 | 是（-6.59） |
| fringe_chroma_index | — | -3.52 | \|·\|≤10 | 否 |
| skin_shift_delta_e | — | 8.29 | ≤8 | 是（8.29） |

- **迭代记录（3 轮）**：
  1. **R1 影调**（`exposure_ev -0.22→-0.50`、`highlights -0.12→-0.32`、`whites 0.0→-0.12`、`shadows 0.08→0.10`）：初稿白 T 恤在暖红墙前偏亮；压曝光/高光/白场后 ΔL* 16.37→6.73 进入阈值，T 恤有层次不刺眼。
  2. **R2 色彩**（`temperature 32→42`、`tint 3→4`、`saturation -0.06→-0.04`）：初稿白平衡仍偏日光中性，与室内钨丝暖黄不合；加暖后肤色与 T 恤明显转向暖调，Δchroma -11.43→-9.76、Δb* -4.70→-3.23，ΔL* 6.89 正常。
  3. **R3 环境色融入**（`ambient.strength 0.20→0.25`、`shadows_strength 0.14→0.18`）：亮部与红墙仍略分离；加环境色后暗部与衣褶吸入更多红墙暖色，ΔL* 7.12、Δb* -3.29，肤色 DE 8.34→8.29（略超阈值但观感暖而自然）。
- **9 项复核清单（看图结论）**：
  1. 构图与落地：通过（右侧半身像高 44%，底部抵画幅下沿自然出画；头部大小与桌边成人接近；未遮挡左侧 4 位家人）。
  2. 遮挡关系：通过（位于家人右侧空座椅/墙面区，仅覆盖右侧椅背与菜盆边缘，无“该挡未挡”的实质冲突）。
  3. 边缘：可接受（halo -6.59 略超负向阈值，肩/臂外轮廓可见轻微暗边；fringe -3.52 正常，无彩边/白边）。
  4. 光影方向：通过（室内柔和暖顶光，A 正面受光与家人一致，未强加方向光）。
  5. 影调：通过（ΔL* 7.12、Δstd -0.50，T 恤与暖墙明暗协调）。
  6. 色彩与肤色：通过（肤色暖润自然，Δb* -3.29、Δchroma -9.71；skin_shift_delta_e 8.29 略超为钨丝灯暖光下正常肤色变化）。
  7. 阴影与接触：通过（墙面半身场景无落地承托面，按规范不开阴影，无假投影）。
  8. 质感：通过（锐度比 0.79、噪点比 0.83，与室内手机照接近）。
  9. 身份与完整性：通过（五官、眼镜与 T 恤图案一致，未变形）。
- **最终判定**：自然/可接受（局部轻微暗边与可控肤色暖偏；无阻断性问题）。

### 4.5 S05 合影空位（会议前景补人）

- **A / B（只读）**：`C:\Users\DarcyCH\Documents\OpenCode\抠图skill\tests\fixtures\portrait_抠图.png` / `C:\Users\DarcyCH\Documents\OpenCode\抠图skill\tests\fixtures\group.png`
- **scene**：`surface=none`、`horizon_y=null`、`occlusion_clear=true`、`scale_reference=null`（B 为三人会议合影，前景左下原有虚化背影；A 放前景中央覆盖笔记本电脑空位，避开三位主要人物）。
- **最终产物**：
  - plan：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\scenes\S05_plan.json`
  - report：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S05_report.json`
  - 成品预览：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S05_group_foreground.png`（1200×800）
  - ROI：`0.0,0.52,0.28,1.0`（前景空位/原虚化背影邻域）；inspect 统计：`outputs\S05_inspect.json`
- **关键生效参数**：`placement: center_x=0.455, bottom_y=1.0, height_ratio=0.42`；`portrait_adjust: exposure_ev=-0.04, contrast=0.02, highlights=-0.05, shadows=0.05, temperature=4, saturation=0.02, vibrance=0.0, sharpness=0.05`；`ambient: strength=0.10, shadows_strength=0.06`；`edge: feather_px=0.6, choke_px=0.4, decontaminate=0.35, matte_cleanup=0.30`；其余默认关闭。
- **指标**：

| 指标 | before | after | 参考阈值 | after 是否告警 |
|------|--------|-------|----------|----------------|
| ΔL* | 1.67 | 2.21 | \|ΔL*\|≤8 | 否 |
| Δstd | -5.05 | -6.30 | \|Δstd\|≤8 | 否 |
| Δchroma | -5.73 | -5.08 | \|Δchroma\|≤12 | 否 |
| Δb* | -4.40 | -3.36 | \|Δb*\|≤8 | 否 |
| 锐度比 | 3.69 | 3.70 | 0.5~2.0 | 是（3.70） |
| 噪点比 | 1.98 | 2.04 | 0.5~2.0 | 是（2.04） |
| halo_index | — | -26.43 | \|·\|≤6 | 是（-26.43） |
| fringe_chroma_index | — | -4.09 | \|·\|≤10 | 否 |
| skin_shift_delta_e | — | 1.60 | ≤8 | 否 |

- **迭代记录（3 轮）**：
  1. **R1 scene/构图**（`center_x 0.11→0.455`、`height_ratio 0.44→0.42`）：初稿置于左下角遮挡虚化前景人物头部造成“双头”；移至前景中央笔记本电脑空位后完全避开既有三人，底部抵画幅下沿自然出画。ΔL*=1.83，其余指标稳定。
  2. **R2 色彩**（`temperature -6→4`、`saturation 0.04→0.02`、`vibrance 0.04→0.0`）：初稿人像色温偏冷、略艳，与暖色会议室不合；回暖收饱和后肤色更自然（DE 1.57，Δb* -3.37）。
  3. **R3 边缘**（`choke_px 0→0.4`、`feather_px 0→0.6`、`decontaminate 0.25→0.35`、`matte_cleanup 0.20→0.30`）：人像轮廓硬边/贴纸感明显；轻收缩羽化去污后轮廓过渡略柔和，但深色发须贴亮背景的暗边（halo -26.43）与清晰度差异仍存在，属于源图/景深固有局限。
- **9 项复核清单（看图结论）**：
  1. 构图与落地：通过（前景中央半身像覆盖笔记本电脑空位，底部出画；头部/躯干尺度与坐姿前景协调）。
  2. 遮挡关系：通过（已避开既有三位主要人物与原虚化背影位置；无“双头”或人物穿插；“坐在前景/镜头前”的补人构图成立）。
  3. 边缘：可接受（halo -26.43 超阈值，深色发须/肩线贴明亮虚化办公室，内暗外亮形成负值；fringe -4.09 正常；无彩边，硬边贴纸感较初稿有改善但仍可见）。
  4. 光影方向：通过（会议室柔和漫射光，A 正面光匹配，未强行加方向光）。
  5. 影调：通过（ΔL* 2.21、Δstd -6.30，曝光与对比均贴近环境）。
  6. 色彩与肤色：通过（肤色自然，skin_shift_delta_e 1.60；Δchroma -5.08、Δb* -3.36 协调）。
  7. 阴影与接触：通过（`surface=none` 不适用，未开阴影）。
  8. 质感：可接受（锐度比 3.70、噪点比 2.04 超参考范围：A 为清晰前景主体而 B 该 ROI 是虚化背景，前景比背景清晰符合景深，但“高清人像贴进低清/虚化合影”的贴纸感风险被指标正确提示；3 轮内无法靠现有参数彻底消除）。
  9. 身份与完整性：通过（五官、眼镜与服饰完整一致）。
- **最终判定**：可接受但有局限（前景/虚化背景清晰度差与源图暗边导致的硬边感；3 轮已用尽）。

### 4.6 S06 强色偏（蓝橙黄昏）

- **A / B（只读）**：`C:\Users\DarcyCH\Documents\OpenCode\抠图skill\tests\fixtures\portrait_抠图.png` / `C:\Users\DarcyCH\Documents\OpenCode\抠图skill\P1023289.JPG`
- **scene**：`surface=ground`、`horizon_y=0.88`、`occlusion_clear=true`、`scale_reference=null`（B 为蓝橙黄昏高架，左侧低角度暖光；A 置于右侧前景，半身出画）。
- **最终产物**：
  - plan：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\scenes\S06_plan.json`（即 R2 参数；R3 参数已回退，见下）
  - report：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S06_report.json`
  - 成品预览：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\S06_dusk_colorcast.png`（4000×6000）
  - ROI：`0.70,0.58,1.0,1.0`；inspect 统计：`outputs\S06_inspect.json`
- **关键生效参数**：`placement: center_x=0.86, bottom_y=1.0, height_ratio=0.42`；`portrait_adjust: exposure_ev=-0.78, contrast=0.04, highlights=-0.38, whites=-0.28, shadows=0.10, temperature=-10, saturation=-0.10, vibrance=-0.02`；`ambient: strength=0.18, shadows_strength=0.40`；`relight: enabled=true, angle_deg=-90, strength=0.18`；`edge: decontaminate=0.30, matte_cleanup=0.20`；`rim_light` 及阴影/倒影默认关闭。
- **指标**：

| 指标 | before | after | 参考阈值 | after 是否告警 |
|------|--------|-------|----------|----------------|
| ΔL* | 51.20 | 30.78 | \|ΔL*\|≤8 | 是（30.78） |
| Δstd | 15.37 | 7.36 | \|Δstd\|≤8 | 否 |
| Δchroma | 0.18 | -1.40 | \|Δchroma\|≤12 | 否 |
| Δb* | 1.49 | -0.93 | \|Δb*\|≤8 | 否 |
| 锐度比 | 0.76 | 0.34 | 0.5~2.0 | 是（0.34） |
| 噪点比 | 0.75 | 0.50 | 0.5~2.0 | 是（0.50） |
| halo_index | — | 6.44 | \|·\|≤6 | 是（6.44） |
| fringe_chroma_index | — | -0.58 | \|·\|≤10 | 否 |
| skin_shift_delta_e | — | 17.21 | ≤8 | 是（17.21） |

- **迭代记录（3 轮，第 3 轮回退）**：
  1. **R1 影调**（`exposure_ev -0.30→-0.78`、`contrast 0.05→0.04`、`highlights -0.05→-0.38`、`whites 0.0→-0.28`、`shadows 0.05→0.10`）：初稿白 T 恤在暗部蓝橙黄昏中如白昼般刺眼；大幅压曝光/高光/白场后 ΔL* 51.20→32.25、washed-out 高光收回，白 T 恤不再是发光块，为最大改善轮。
  2. **R2 环境色融入**（`ambient.strength 0.12→0.18`、`shadows_strength 0.25→0.40`）：压暗后仍偏中性棚拍；增加环境色吸收后暗部与衣褶略微吸收蓝橙环境色，ΔL* 32.25→30.78、halo 6.83→6.44、skin DE 15.69→17.21（相对 B 暗背景配色差仍大），整体更融但仍略偏亮偏中性，故进入第 3 轮尝试边缘。
  3. **R3 边缘**（`decontaminate 0.30→0.40`、`choke_px 0→0.3`、`matte_cleanup 0.20→0.25`）：尝试清理暗背景反衬的轮廓残留边；结果 halo_index 由 6.44 升至 11.48、fringe 由 -0.58 变为 -0.88，看图边缘未变好略硬，判定为**负向改动并回退**至 R2 参数，重出最终文件（见 `outputs\rounds_log.json` 中 S06 R3 的 `outcome` 字段与 `outputs\rounds\S06_final*`）。
- **9 项复核清单（看图结论）**：
  1. 构图与落地：通过（右侧前景半身像高 42%，底边抵画幅下沿自然出画；与高架/道路透视不冲突）。
  2. 遮挡关系：通过（位于右侧前景空区，未遮挡高架列车主体；无人物穿插）。
  3. 边缘：可接受（halo 6.44 略超；R3 调整后变差已回退；发丝/肩线在暗背景上略见浅边但不刺眼，fringe -0.58 正常）。
  4. 光影方向：部分通过（依 B 左侧低角度暖光设置 relight -90° 强 0.18；左侧轮廓有轻微暖感，但面部受光仍偏正面均匀、方向光偏弱，未敢再开 rim_light 以免增加亮边）。
  5. 影调：可接受但有明显局限（ΔL* 30.78 仍超阈值；压 0.78EV 后白 T 恤与脸部仍明显亮于暗调黄昏环境，未到“一眼假”但人物偏突出，为 6 场景中最亮/最不融的一例）。
  6. 色彩与肤色：可接受（Δb* -0.93、Δchroma -1.40 数值与 B 接近，环境色融入后暗部略吸蓝橙；skin_shift_delta_e 17.21 反映面部在强色偏环境中仍较中性、略“棚拍”，但无偏青/偏绿怪异肤色）。
  7. 阴影与接触：通过（半身像底边出画无着地面，不开阴影，无悬空/假影）。
  8. 质感：可接受（锐度比 0.34、噪点比 0.50 告警：B ROI 为暗部低细节区域，A 细节更清晰、噪声更低，比例偏离参考范围；肉眼无明显硬边）。
  9. 身份与完整性：通过（五官、眼镜、T 恤图案完整一致）。
- **最终判定**：可接受但有局限（暗调强色偏场景下人物仍偏亮、方向光不足、强色偏下肤色略中性；3 轮用尽且第 3 轮回退，建议后续可换更大光比/更暗的 A 原片或降低曝光上限并加强方向重打光重新尝试）。

## 5. 被拒场景记录（compose.py 门禁验证）

使用开发目录 `scripts\compose.py` 对 5 个非法方案执行（不带 `--force`，输出/报告路径均预先确认不存在）；所有样例素材为 `tests\fixtures\portrait_抠图.png` + `tests\fixtures\landscape.png`（R1~R4）或 `tests\fixtures\group.png`（R5）。结果文件：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\outputs\rejected_results.json`、`outputs\rejected_results.txt`；方案与日志：`scenes\rejected\rejected_R1.json`~`R5.json` 及 `rejected_R1.log`~`R5.log`。

| 编号 | 被拒情形 | 构造方式 | 退出码 | 输出文件 / 报告 | 中文原因（stdout/stderr 原文） | 素材 SHA 前后 |
|------|----------|----------|--------|------------------|--------------------------------|----------------|
| R1 | `ground` 缺 `horizon_y` | `scene.surface=ground`、`horizon_y=null` | 1 | 均未生成 | `错误: 场景不兼容，已拒绝合成：地面场景缺少 scene.horizon_y（地平线/视平线高度）` | 未变 |
| R2 | `bottom_y` 不高于 `horizon_y+0.03` | `horizon_y=0.55`、`bottom_y=0.50` | 1 | 均未生成 | `错误: 场景不兼容，已拒绝合成：人像脚底 bottom_y=0.500 不低于地平线 horizon_y+0.03=0.580，会显得站在地平线以上/悬空` | 未变 |
| R3 | 参考人物推导尺度偏差 >25% | `horizon_y=0.5`、`scale_reference={head_y:0.55, feet_y:0.85, relative_height:1.0}`、`bottom_y=0.90`、`height_ratio=0.6`（推导期望 1.143，偏差 47.5%） | 1 | 均未生成 | `错误: 场景不兼容，已拒绝合成：人像高度 height_ratio=0.600 与参考人物推导尺度 expected=1.143 偏差超过 25%` | 未变 |
| R4 | 遮挡未确认 | `scene.occlusion_clear=false` | 1 | 均未生成 | `错误: 场景不兼容，已拒绝合成：摆放区存在前景遮挡或未确认无遮挡（scene.occlusion_clear 必须为 true）；本技能不支持遮挡穿插，请换位置或换图` | 未变 |
| R5 | `surface=none` 开启投射阴影 | `scene.surface=none`、`cast_shadow.enabled=true`、`angle_deg=90` | 1 | 均未生成 | `错误: 场景不兼容，已拒绝合成：无承托面场景（surface=none）不能开启接触阴影、投射阴影或倒影` | 未变 |

结论：5/5 被拒场景均退出码 1、无任何输出/报告文件写入、原因中文清晰、A/B SHA-256 前后一致（`rejected_ok=true`）。`wall` 场景开倒影的非阻断警告由既有单元测试与任务 23 端到端验证覆盖（本次 6 个通过场景均未开倒影）。

## 6. 阈值与建议公式复核（任务 22 步骤 4）

### 6.1 `scripts/quality.py` 的 `DEFAULT_THRESHOLDS`

| 阈值键 | 初始值 | 最终值 | 是否修改 | 真实数据依据与决定 |
|--------|--------|--------|----------|--------------------|
| `delta_l_abs_max` | 8.0 | 8.0 | 否（复核后维持不变） | S01 18.42、S03 20.99、S06 30.78 超阈均对应肉眼可见的“亮主体在暗环境偏突出”（以 S06 最明显），其余 3 场景 2.21~7.52 正常；放宽会掩盖真实问题、收紧会频繁误报，维持 8.0 |
| `delta_std_abs_max` | 8.0 | 8.0 | 否 | 仅 S01 9.10 略超（白 T 恤+清晰人像 vs 平整阴天背景），其余 -6.30~7.36 在范围内；告警不影响结论，维持 8.0 |
| `delta_chroma_abs_max` | 12.0 | 12.0 | 否 | 仅 S02 -13.48 略超（人像比高饱和山景低饱和），目视肤色未发灰；其余 -9.71~-0.07，阈值 12.0 基本可分，维持 |
| `delta_b_abs_max` | 8.0 | 8.0 | 否 | 仅 S02 +16.72 超阈，准确提示“暖调人像贴冷蓝山景”的色温差；其余 -5.58~-0.07。若为消警放宽到 17+ 会失去对暖冷冲突的提示，维持 8.0 |
| `sharpness_ratio_min` / `max` | 0.5 / 2.0 | 0.5 / 2.0 | 否 | S01 初始 0.44 经 R3 `sharpness=0.25` 修复至 0.55；S05 3.70（清晰前景贴虚化背景）与 S06 0.34（暗部低细节 B 对比清晰人像）确有“质感不匹配/贴纸感”风险，告警有效，维持 |
| `noise_ratio_min` / `max` | 0.5 / 2.0 | 0.5 / 2.0 | 否 | S05 2.04 略超、S06 0.50 边界告警，肉眼无异常噪点但属于背景虚化/暗部差异；其余 0.57~1.42，维持 |
| `halo_index_abs_max` | 6.0 | 6.0 | 否 | S03 16.00（白裙/暗路）、S05 -26.43（深发须/亮办公室）、S04 -6.59 与 S06 6.44 反映的是“主体-背景固有亮度反差或切图暗边”；该指标对真实亮/暗环伪影敏感（单元测试验证），把人像-背景固有反差误报为光晕属于指标方法学局限而非阈值过紧；放宽到 20+ 会失去对真实光晕的检测，维持 6.0 并保持“以看图复核为准” |
| `fringe_chroma_abs_max` | 10.0 | 10.0 | 否 | 仅 S02 -10.29 略超（山景高饱和背景导致外带彩度高于人物边缘），目视无彩边；其余 -4.09~-0.28，维持 |
| `skin_shift_delta_e_max` | 8.0 | 8.0 | 否 | S04 8.29（钨丝暖光）、S03 12.24（黄昏）、S06 17.21（蓝橙强色偏）超阈；设计已注明暖光/夕阳下正常变化也会超，且 S06 高值对应“面部仍略中性”的真实不足；放宽到 18 会漏报色偏，维持 8.0 |

**结论：`DEFAULT_THRESHOLDS` 全部维持原值（未修改）。** 告警与看图复核结论一致或属于已注明的“仅供参考”情形，无证据支持放宽/收紧。

### 6.2 `scripts/inspect_images.py` 建议公式复核与修改

实测 S4 `temperature` 参数对真实透明底人像前景平均 Lab b* 的响应（`outputs\temp_response.txt`）：A_MAN 每单位 +0.204~+0.208 b*（-20~+40 近线性），A_GIRL 每单位 +0.178~+0.181 b*。

| 场景 | 初稿 A-B 的 Δb*（before） | 原公式 `-0.8·Δb*` 建议 | 修改后 `-3.0·Δb*` 建议（clamp ±60） | 实际校准采用 `temperature` | 实测说明 |
|------|---------------------------|------------------------|----------------------------------------|---------------------------|----------|
| S01 | +2.19 | -1.76 | -6.58 | -10 | 原建议仅能校正约 0.36 b*，不足以匹配约 -0.2 b*/单位×-10 的实测效果 |
| S02 | +21.87 | -17.5 | -60.00（原值 -65.6 被 clamp） | -16 | 原建议同样偏弱；新建议触及 clamp，偏强，必须结合视觉判断不可机械套用（人像肤色本就应比冷蓝山景暖） |
| S03 | -3.93 | +3.14 | +11.80 | -12（视觉选择冷调+环境暖光） | 新建议方向为回补暖色，幅度更接近该参数有效量级；最终仍以看图决策 |
| S04 | -9.29 | +7.43 | +27.86 | +42 | **关键证据**：S4 对 A_MAN 响应约 0.20 b*/单位，原建议 +7.43 仅能校正约 1.5 b*，调后 Δb* 仍约 -7.8~-8.8（临界/告警）；新建议 +27.86 可校正约 5.6 b*，使 Δb* 进入 ±8 阈值内，幅度合理 |
| S05 | -4.40 | +3.52 | +13.21 | +4 | 原建议偏弱；新建议作为初值可一次校正约 55% 色温差，剩余留给视觉判断 |
| S06 | +1.49 | -1.19 | -4.46 | -10 | 原建议几乎无效；新建议更接近实际所需量级 |

- **发现的问题**：`inspect_images.py` 的 `temperature` 建议系数 `-0.8` 过小（过松/欠校正），仅能校正约 15% 的 Δb*（0.8×0.19≈0.15），在 S04 上甚至不足以脱离 `delta_b_abs_max=8.0` 告警，属于真实数据支持的“建议公式过弱”。
- **修改内容与顺序**：
  1. 设计文档先改：`docs\superpowers\specs\2026-12-18-darcy-person-picture-composite-skill-design.md` §10.1 将色温建议公式明确为 `temperature = clip(-3.0·Δb*, ±60)` 并写入实测依据（0.18~0.21 b*/单位，原 -0.8 仅校正约 15%，新系数约校正 55%~60%）。
  2. 测试预期先改：`tests\test_inspect_images.py` 新增 `test_temperature_suggestion_uses_calibrated_coefficient`，断言 `temperature == clip(-3.0 * (A.stats.warmth_b - B目标.stats.warmth_b), -60, 60)`。RED 证据：实现未改前运行该用例失败（`-38.306... == -60.0` 不成立，即旧系数 -0.8），日志 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\task22-red.log.txt`。
  3. 实现常量再改：`scripts\inspect_images.py` 中 `"temperature": _clip(-3.0 * d_b, -60.0, 60.0)`。
  4. 回归：定向 `tests/test_inspect_images.py tests/test_quality.py` 通过（`task22-green-targeted.log.txt`）；**非集成 130 passed（原 129 + 新增 1 条，6 deselected，0.61s）**（`task22-full-nonintegration.log.txt`）；**集成 6 passed（130 deselected，22.94s）**（`task22-integration.log.txt`）。
- 其余建议公式（`exposure_ev=-0.02·ΔL*`、`contrast=-0.015·Δstd`、`saturation=-0.02·Δchroma`、`highlights=0.02·ΔL*`、`shadows=-0.02·ΔL*`、`blacks=0.015·Δstd` 等）复核：实测方向与 S01（-0.53 vs 采用 -0.32）、S03（-0.69 vs -0.75）、S04（-0.33 vs -0.50）、S06（-1.02 vs -0.78）的最终曝光方向一致、量级保守但可用；饱和/对比建议在 S02、S04 等场景多数仅作参考，最终由看图决定；**维持不变**（设计规格未给出逐项系数，本次只回写有实测数据支持且明显欠校正的 `temperature`）。
- 注意：修改色温系数后已用新代码重跑 6 个场景的 `inspect_images.py`，最新建议见 `outputs\inspect_final_summary.txt`；场景最终 plan 与报告仍基于修改前建议+看图/迭代得到，未因新公式自动改写。

## 7. 默认幅度复核（`scripts/params.py` 与相关默认值）

| 参数（默认值） | 最终值 | 是否修改 | 真实数据依据与决定 |
|----------------|--------|----------|--------------------|
| `skin.protect`（0.35） | 0.35 | 否 | 6 场景均用默认值；暖光/黄昏/强色偏下既让肤色随环境变化，又保留自然肤色（S02 skin DE 8.46、S03 12.24、S04 8.29、S06 17.21 均在预期方向），无过保护/失效证据，维持 |
| `contact_shadow.blur_px`（18.0） | 18.0 | 否 | 仅 S03 启用，为 6000px 高画幅中的全身小人像，按尺度覆盖为 10.0；默认 18.0 适合常规半身/大比例人像，无真实数据证明默认值过松/过紧，维持 |
| `cast_shadow.blur_px`（20.0） | 20.0 | 否 | S03 启用并覆盖为 16.0 使近端更实、远端渐淡，效果自然；深色沥青上投影可见度低是背景照度问题而非模糊默认值问题，维持 |
| `reflection.blur_px`（6.0）/`fade`（0.85）/`squash`（0.6） | 原值 | 否（未经真实素材验证） | 缺失夜景/湿地面反光真实素材，未在真实图上触发倒影；单元/集成测试覆盖，无数据支持修改，维持并列为遗留局限 |
| `light_wrap.strength`（0.2） | 0.2 | 否（本次未启用） | 6 场景均未启用 light_wrap（S03/S06 仅用 relight/rim_light）；无真实效果数据，维持 |
| `relight.strength`（默认 0.0，即关闭） | 0.0 | 否 | S03 用 0.22、S06 用 0.18，落在文档建议 0.15~0.35 内，S03 方向光自然、S06 偏弱但主因是场景光比；无需改默认关闭与幅度，维持 |
| `rim_light.strength`（0.3） | 0.3 | 否 | S03 启用时从 0.26 调至 0.24 以避免抢眼，略低于默认 0.3；说明默认 0.3 属可用上限附近、需看图微调，无强证据改动，维持 |
| `atmosphere.strength`（0.0，即关闭） | 0.0 | 否 | S03 启用 0.05 营造黄昏薄雾，未出现灰蒙；默认关闭合理，维持 |

## 8. 发现的问题与处理

1. **S05 初稿遮挡虚化前景造成“双头”**：R1 构图组移至前景中央笔记本电脑空位后消除，确认场景几何/构图组是首选修正手段。
2. **S01 低分辨率 A 放大后偏软（锐度比 0.44 低于 0.5）**：R3 质感组 `sharpness=0.25` 后升至 0.55，告警消除，且边缘指标仍正常。
3. **S06 第 3 轮边缘调整导致 halo 指标变差（6.44→11.48）**：按“3 轮上限、不掩盖负向改动”原则回退到 R2 参数并重出最终文件，`rounds_log.json` 如实记录 `outcome`；最终判定标注局限与建议。
4. **`inspect_images.py` 色温建议公式过弱**：按“设计 → 测试（RED→GREEN）→ 实现 → 全量回归”修复为 `-3.0·Δb*`（见 6.2）；测试文件、代码、设计文档已更新，回归 130 非集成 + 6 集成全绿。
5. **其余阈值/默认值**：复核后全部维持原值，依据见第 6、7 节；无需修改代码或测试预期。

**回归命令与结果（修改后）**：
- `pytest -m "not integration" -q` → **130 passed, 6 deselected**（0.61s；原 129 + 本次新增 1 条色温公式用例）。
- `pytest -m integration -q` → **6 passed, 130 deselected**（22.94s）。
- 日志：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\task22-full-nonintegration.log.txt`、`task22-integration.log.txt`、`task22-red.log.txt`、`task22-green-targeted.log.txt`。

## 9. 遗留局限

1. **缺失类别**：夜景/低光高噪点反光地面（`reflection`）未在真实素材上校准；深肤色人像 A、独立浅景深场景与霓虹强彩光场景缺少真实素材；图像生成工具因 `Invalid credential` 不可用，未伪造 B 场景。
2. **失败/不融场景**：S06 蓝橙黄昏强色偏下，人物虽经 3 轮（第 3 轮回退）仍明显亮于暗部环境（ΔL*=30.78）、方向光偏弱、肤色略中性（DE 17.21），只能判“可接受但有局限”；S05 受源图清晰度与虚化背景差异影响仍有贴纸硬边感；S02 拼贴人像相对山景偏暖低饱和，3 轮内未再调肤色/边缘。
3. **指标误报/方法学局限**：`halo_index` 对 S03（白裙/暗路）、S05（深发/亮办公室）的大幅告警主要来自主体与背景固有亮度反差，而非算法光晕；`sharpness_ratio` 在 S05（前景清晰对虚化背景）、S06（暗部低细节背景）会偏离范围但属于合理景深/细节差。这些指标仅作参考，最终以看图复核判定。
4. **`reflection`、`light_wrap` 真实素材未验证**：默认值未改但未经真实场景校准，后续如有夜景反光/强逆光素材应优先补测。
5. **inspect 色温建议 clamp ±60**：S02 的 Δb*=+21.87 会给出饱和值 -60.0，直接套用可能使肤色过蓝，需按“仅供参考”结合视觉与肤色保护微调。
6. **S01 源图分辨率限制**：1200×1800 A 放大到 6000px 高背景，仅靠 `sharpness=0.25` 改善清晰度，细看仍略逊于 B 细节。

## 10. 阻塞说明

本次校准**无整体阻塞**：模型视觉能力可用，已完成 ≥6 类真实场景（6 场景，其中 S01/S02 同属户外平光双例，另含逆光、室内暖光、强色偏、合影空位）与 5 个被拒场景，阈值/默认幅度复核与色温公式修复及全量回归均完成。唯一受限项是**图像生成工具不可用（Invalid credential）导致夜景/反光地面等缺失类别无法生成**，已按计划如实标记为缺失/部分覆盖，不以伪造素材或虚假结论填充。
