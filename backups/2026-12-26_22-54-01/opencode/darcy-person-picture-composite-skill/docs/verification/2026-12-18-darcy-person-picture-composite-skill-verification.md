# 人像合成技能全局安装与端到端验收报告（计划 v2 任务 23）

## 1. 基本信息与环境

- **文档日期**：2026-12-18（计划指定文件名日期）；**执行日期**：2026-12-19。
- **开发目录**：`C:\Users\DarcyCH\Documents\OpenCode\人像合成skill`（下称“开发目录”）。
- **全局安装目录**：`C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill`（下称“安装目录”）。
- **验证临时工作目录（全部任务 23 产物只写此处）**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\`（下称“验证目录”）。
- **上游只读素材目录**：`C:\Users\DarcyCH\Documents\OpenCode\抠图skill\`（全程只读；合成输出全部显式指定 `--output` 到验证目录）。
- **操作系统**：Windows 10（`Windows-10-10.0.19045-SP0`，`cmd ver` 报告版本 10.0.19045.6466）。
- **安装版 / 开发版虚拟环境 Python**：均为 3.14.11。
- **依赖版本**：Pillow 13.0.0、numpy 2.5.5、scipy 1.18.1、scikit-image 0.26.0、pytest 9.2.0（安装版 `setup.bat` 首次安装后实测 `pip` 已装版本与 `requirements.txt` 完全一致；`pytest` 属于开发测试依赖，安装在开发目录 `.venv`）。
- **模型视觉能力说明**：本次执行模型支持图片输入，已实际用 `read` 工具打开查看 6 张安装版成品预览（`view\preview_S01.jpg`~`preview_S06.jpg`）、4 张预览微调图（`view\tuning_00_initial.jpg`~`tuning_03_final.jpg`）与 1 张中文/空格路径成品预览（`view\preview_chinese_space.jpg`）；所有 9.7 复核清单结论均来自实际看图 + 报告指标 + 命令输出，无“看不到图”阻塞。**但真实夜景/低光反光地面素材缺失**，导致 AC-19 类别覆盖不完整（详见第 4.7 节与第 7 节 AC-19）。
- **关联文档（互链）**：
  - 校准记录：`C:\Users\DarcyCH\Documents\OpenCode\人像合成skill\docs\verification\2026-12-18-darcy-person-picture-composite-skill-calibration.md`
  - 设计文档：`C:\Users\DarcyCH\Documents\OpenCode\人像合成skill\docs\superpowers\specs\2026-12-18-darcy-person-picture-composite-skill-design.md`
  - 实施计划：`C:\Users\DarcyCH\Documents\OpenCode\人像合成skill\docs\superpowers\plans\2026-12-18-darcy-person-picture-composite-skill.md`
  - 执行台账（含逐任务红→绿证据）：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\sdd-composite-v2\progress.md`

## 2. 全量测试证据

### 2.1 最终全量回归（任务 23 步骤 5 实际执行）

| 测试集合 | 命令（工作目录 = 开发目录） | 退出码 | 结果 | 日志绝对路径 |
|----------|-------------------------------|--------|------|--------------|
| 非集成全量 | `& ".venv\Scripts\python.exe" -X utf8 -m pytest -m "not integration" -q` | 0 | **130 passed, 6 deselected in 0.64s** | `C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\task23-nonintegration.log` |
| 集成/性能全量 | `& ".venv\Scripts\python.exe" -X utf8 -m pytest -m integration -q` | 0 | **6 passed, 130 deselected in 22.82s** | `C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\task23-integration.log` |

- 对应结构化摘要：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final_tests.json`；`pytest --collect-only -q` 共收集 **136 tests**（`collected_tests.txt`）。
- **关于用例数“129 → 130”的说明**：计划原文预期非集成 129 个；任务 22 按“先改设计→再改测试期望→再改实现”的要求新增了 `tests/test_inspect_images.py::test_temperature_suggestion_uses_calibrated_coefficient` 1 条用例，因此最终非集成为 129 + 1 = **130 passed**，无跳过、无删除、无弱化既有断言；集成 6 个用例（`test_integration.py` 3 条 + `test_performance.py` 3 条）全绿。
- 测试文件根目录：`C:\Users\DarcyCH\Documents\OpenCode\人像合成skill\tests\`；下文 `tests/...` 均指该绝对目录下的相对路径。

### 2.2 任务 20 性能实测值（引用实测，附优化前后）

来源：执行台账 `progress.md` 任务 20 记录及 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\sdd-composite-v2\task-20-tests.log`（3 passed）；`tests/test_performance.py` 在最终集成回归中再次通过。

| 基准项 | 优化前实测 | 优化后实测 | 预算 | 结论 |
|--------|-----------|-----------|------|------|
| 2000×1500 完整合成（读图+全阶段+PNG 写出） | 6.40s | **3.09s** | ≤10s | 通过 |
| 4000×3000 完整合成（读图+全阶段+PNG 写出） | 26.53s（超预算） | **14.15s** | ≤25s | 通过 |
| 12MP `inspect_images.analyze`（读图+ROI） | 5.88s（超预算） | **4.44s** | ≤5s | 通过 |

优化措施（任务 20 记录）：sRGB 转换改 18-bit LUT、Lab 转换向量化、`clip_rgb_hue_preserved` 就地缩放；`compose_layers` 仅对图层/倒影局部区域线性化混合；`shadows.py` 的接触/投射阴影高斯模糊与投射坐标仅在有源 bbox+半径内计算；`lighting_edges` 光渗边仅模糊局部背景窗口；`quality.py` 的 `compute_stats` 裁剪/降 float32 中间量、`evaluate_match` 仅对边缘带像素计算 Lab 且距离变换限制在图层 bbox+4px 区域。未修改预算、未缩放分辨率、未 mock 计时。

**安装版真实场景附加耗时（仅供参考，非性能基准预算项）**：任务 23 用安装版脚本从任意 cwd 合成 6 场景实测 S01 18.03s（4000×6000）、S02 1.10s（1200×800）、S03 8.71s（4000×6000）、S04 8.90s（6000×4000）、S05 0.85s（1200×800）、S06 15.86s（4000×6000）；`inspect_images.py` 分析 S01~S06 实测 1.31s~9.70s（均成功，JSON 合法）。

### 2.3 红→绿 TDD 证据与测试预期复核

- **逐任务红→绿证据**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\sdd-composite-v2\progress.md` 的 Task 1~Task 22 记录，以及同目录 `task-01-tests.log`~`task-21-red.log`、`task-22-red.log.txt`（校准目录）。所有任务均先写失败测试、记录 RED、最小实现转 GREEN 后再全量回归。
- **代表性证据**：
  - 任务 1：首次 `ModuleNotFoundError: scripts.core`（红）→ 修正 `skin_mask` 用 `skimage.color.rgb2ycbcr` 0~255 量纲归一化后 16 passed（绿）。
  - 任务 20：`2 failed`（4000×3000 26.53s>25s、12MP inspect 5.88s>5s）→ 优化后 `3 passed`（3.09s/14.15s/4.44s）。
  - 任务 21：`test_skill_docs.py` 首次 `FileNotFoundError`（SKILL.md/setup.bat 不存在）→ 补全 SKILL.md 与 setup.bat 后 5 passed、非集成 129 passed。
  - 任务 22：新增色温建议用例在旧实现 `-0.8·Δb*` 下失败（`-38.306... == -60.0` 不成立，红）→ 改为 `-3.0·Δb*` 后定向绿（`task22-green-targeted.log.txt`）→ 非集成 130 + 集成 6 全绿。
- **测试预期复核 Ruling（均已写入台账）**：任务 4 均匀灰 chroma 容差放宽到 0.01（skimage 残差）；任务 7 预乘 alpha 测试夹具增加 1px 透明垃圾色孔洞；任务 17 投射影公式按物理地面投影修正并记录理由；任务 19 `params.load_plan` 的 `OSError` 透传到 CLI 中文“无法读写文件”；任务 21 设计/调整文档补全 `scene_warnings` 与文件名关键词；任务 22 新增色温建议回归用例，以及夜景反光缺失类别不伪造素材的 Ruling。未发现永真断言或跳过测试。

## 3. 全局安装、自包含与技能发现

### 3.1 安装清单（仅复制生产文件，共 23 个）

- 安装目录：`C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill`
- 清单、大小与 SHA-256：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\install_manifest.json` / `install_manifest.txt`。
- 文件列表（23 个，全部与开发目录源文件 SHA-256 一致；`all_match_source=True`）：

```text
SKILL.md
requirements.txt
setup.bat
scripts\__init__.py
scripts\core.py
scripts\params.py
scripts\scene.py
scripts\quality.py
scripts\inspect_images.py
scripts\compose.py
scripts\stages\__init__.py
scripts\stages\background.py
scripts\stages\placement.py
scripts\stages\tone.py
scripts\stages\color.py
scripts\stages\skin.py
scripts\stages\ambient.py
scripts\stages\relight.py
scripts\stages\atmosphere.py
scripts\stages\edges.py
scripts\stages\texture.py
scripts\stages\lighting_edges.py
scripts\stages\shadows.py
```

- 复制前安装目录顶层仅有 `SKILL.md`、`requirements.txt`、`scripts`、`setup.bat`；**未复制** `docs\`、`tests\`、`.venv\`、`.pytest_cache\`、`__pycache__\`（复制前检查 `forbidden_before_setup=[]`、`pycache_before_setup=[]`）。
- 安装完成后运行 `setup.bat` 在安装目录创建了 `.venv`；运行脚本产生的 Python `__pycache__` 属运行时缓存，不在安装复制清单内。复核 23 个生产文件在 `setup.bat` 与全部合成/inspect 运行之后 SHA-256 与复制时完全一致（`changed_after_setup_and_runs=[]`），上游素材目录未被写入。

### 3.2 `setup.bat` 首次与二次运行（幂等性）

执行方式：在工作目录 = 安装目录下运行 `cmd /c "setup.bat < NUL"`（Python `subprocess` 等价执行，stdin 为 NUL，避免末尾 `pause` 阻塞）。脚本内实际执行的是 `cmd /c setup.bat < NUL`，退出码原样记录。

| 运行 | 退出码 | 耗时 | `.venv\Scripts\python.exe` | 日志绝对路径 |
|------|--------|------|----------------------------|--------------|
| 第 1 次（新装） | 0 | 26.49s | 存在（创建） | `C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\setup_run1.log` |
| 第 2 次（幂等） | 0 | 1.78s | 存在（复用） | `C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\setup_run2.log` |

- 第 1 次日志显示仅创建 `.venv`、升级 pip 并安装 `pillow==13.0.0 / numpy==2.5.5 / scipy==1.18.1 / scikit-image==0.26.0`（不下载模型）；第 2 次日志显示 `Requirement already satisfied`，未重建 `.venv`。摘要：`setup_runs.json`。
- 安装版 `.venv\Scripts\python.exe` 实测导入版本：Python 3.14.11、PIL 13.0.0、numpy 2.5.5、scipy 1.18.1、skimage 0.26.0。

### 3.3 自包含调用与无开发目录依赖

- 任意工作目录：`C:\Users\DarcyCH\AppData\Local\Temp\opencode`（既非开发目录也非安装目录）。
- 全部使用安装目录 `.venv\Scripts\python.exe` 与安装目录 `scripts\compose.py` / `scripts\inspect_images.py` 调用：
  - 6 场景端到端合成：全部退出码 0、成品与报告生成成功（见第 4 节）。
  - 6 场景 `inspect_images.py --json`：全部退出码 0、JSON 合法（`VERIFY\inspect_runs.json`，日志 `VERIFY\inspect\S01_inspect.log`~`S06_inspect.log`）。
  - 5 个被拒场景（第 5.1 节）、3 轮预览微调（第 5.2 节）、中文/空格路径测试（第 6.1 节）以及格式冒烟（第 6.2 节）均由安装版脚本完成。
- 安装目录只存在 `.venv`、`SKILL.md`、`requirements.txt`、`scripts`、`setup.bat`；无 `docs`/`tests`/`.pytest_cache`。搜索安装目录 `scripts\*.py` 无 `tests`、`docs`、开发目录路径引用，无 `subprocess`/`os.system` 外部依赖调用；搜索 `https?://|urlopen|requests\.|socket\.` 无命中（0 条）。`setup.bat` 仅在首次安装依赖时访问 pip 源（pypi 镜像及回退），不下载模型。

### 3.4 技能发现与加载验证（实际验证方式）

1. 安装完成并运行 `setup.bat` 后，OpenCode 运行时即时推送新技能可用通知：`darcy-person-picture-composite-skill`，名称与描述为“当用户要把透明底人像 PNG 自然合成到另一张场景图（换背景、合影空位、P 到场景里、人像融入背景、色调与光影融合）时使用。要求执行模型支持看图；本地离线，不生成式重绘、不改五官；人像 A 必须是真实人类透明底 PNG。”
2. 随后本会话实际调用 OpenCode 原生 `skill` 工具，传入 `id: darcy-person-picture-composite-skill`，成功返回 `<skill_content>`：内容首部为安装版 SKILL.md，并明确 `Base directory for this skill: C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill`，同时列出安装目录 `scripts\` 文件。
3. 安装版 `SKILL.md` frontmatter 为 `name: darcy-person-picture-composite-skill` 且 `description` 含“透明底”“合成”“看图”；`tests/test_skill_docs.py` 5 条文档测试通过。

结论：**技能发现与加载已在当前 OpenCode 运行时实际验证通过**（依据：运行时新技能通知 + `skill` 工具成功加载安装版内容）。

## 4. 端到端场景矩阵验收（安装版脚本 + 真实素材 + 实际看图）

- 全部使用任务 22 的真实素材与最终方案（plan 从 `composite-calibration\scenes\S0x_plan.json` 复制到 `VERIFY\scenes\S0x_plan.json`），全部用安装版脚本重新生成成品与报告，输出写入 `VERIFY\final\`。
- 6 组全部退出码 0（无 `--force` 覆盖他人文件：均在验证目录新路径生成）；A/B 合成前后 SHA-256 全部一致；`materials_sha256.json` 内 14 个上游图片文件复核全部“未修改”。证据：`VERIFY\e2e_matrix.json`、`e2e_matrix.txt`、各场景 `VERIFY\logs\S0x_compose.log`。
- 素材简写（上游只读，绝对路径根 `C:\Users\DarcyCH\Documents\OpenCode\抠图skill\`）：
  - `A_MAN` = `tests\fixtures\portrait_抠图.png`（1200×1800 RGBA，SHA-256 `bf2427a8...ceab60`）
  - `A_GIRL` = `P1056508_抠图.png`（4000×6000 RGBA，SHA-256 `3eeac4c4...2961c6ec`）
  - `B_FOUNTAIN` = `P1056508.JPG`；`B_LANDSCAPE` = `tests\fixtures\landscape.png`；`B_DUSK` = `P1023289.JPG`；`B_BIRTHDAY` = `P1033776.JPG`；`B_GROUP` = `tests\fixtures\group.png`。

### 4.1 矩阵总览（指标 = `match_metrics.after`，单位与定义见设计 11.4；指标仅参考）

| 编号 | 类别 | A / B | scene | 耗时 | ΔL* | Δstd | Δchroma | Δb* | 锐度比 | 噪点比 | halo | fringe | skinDE | 警告数 |
|------|------|-------|-------|------|-----|------|----------|-----|--------|--------|------|--------|--------|--------|
| S01 | 户外平光（阴天广场） | A_MAN / B_FOUNTAIN | ground, horizon_y=0.55, occl=true, scale=null | 18.03s | 18.42 | 9.10 | -1.32 | -0.07 | 0.55 | 0.70 | 2.05 | -0.28 | 7.23 | 2 |
| S02 | 户外晴天/山景拼贴（户外平光示例） | A_MAN / B_LANDSCAPE | none, horizon_y=null, occl=true, scale=null | 1.10s | 7.52 | 3.64 | -13.48 | 16.72 | 1.24 | 1.06 | -0.37 | -10.29 | 8.46 | 4 |
| S03 | 逆光/侧逆光（黄昏城市） | A_GIRL / B_DUSK | ground, horizon_y=0.88, occl=true, scale=null | 8.71s | 20.99 | -1.88 | -6.68 | -5.58 | 1.20 | 1.42 | 16.00 | -0.87 | 12.24 | 3 |
| S04 | 室内暖光（红墙钨丝灯） | A_MAN / B_BIRTHDAY | wall, horizon_y=null, occl=true, scale=null | 8.90s | 7.12 | -0.50 | -9.71 | -3.29 | 0.79 | 0.83 | -6.59 | -3.52 | 8.29 | 2 |
| S05 | 合影空位（会议前景补人） | A_MAN / B_GROUP | none, horizon_y=null, occl=true, scale=null | 0.85s | 2.21 | -6.30 | -5.08 | -3.36 | 3.70 | 2.04 | -26.43 | -4.09 | 1.60 | 3 |
| S06 | 强色偏（蓝橙黄昏） | A_MAN / B_DUSK | ground, horizon_y=0.88, occl=true, scale=null | 15.86s | 30.78 | 7.36 | -1.40 | -0.93 | 0.34 | 0.50 | 6.44 | -0.58 | 17.21 | 5 |

> 公共说明：6 场景的 ROI 依次为 S01 `0.50,0.35,1.0,1.0`、S02 `0.55,0.25,1.0,1.0`、S03 `0.30,0.68,0.72,1.0`、S04 `0.75,0.40,1.0,1.0`、S05 `0.0,0.52,0.28,1.0`、S06 `0.70,0.58,1.0,1.0`；完整生效参数见各场景最终 plan JSON 与校准记录第 4 节；指标超参考阈值只警告不阻断，是否自然以看图复核为准。

### 4.2 S01 户外平光（阴天广场）

- **素材**：`A_MAN` / `B_FOUNTAIN`（均只读）。
- **scene**：`surface=ground`、`horizon_y=0.55`、`occlusion_clear=true`、`scale_reference=null`（阴天漫射光广场；半身近景置右下前景，底边出画）。
- **最终 plan**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\scenes\S01_plan.json`（原始校准 plan：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\scenes\S01_plan.json`）
- **成品**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S01_outdoor_overcast.png`（4000×6000 RGB）
- **报告**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S01_outdoor_overcast_report.json`
- **审阅预览**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\view\preview_S01.jpg`（已实际打开查看）
- **指标**：ΔL*=18.42、Δstd=9.10、Δchroma=-1.32、Δb*=-0.07、锐度比=0.55、噪点比=0.70、halo=2.05、fringe=-0.28、skinDE=7.23。
- **警告（2）**：`after.delta_l=18.42 超过参考阈值 8.0（仅供参考）`、`after.delta_std=9.10 超过参考阈值 8.0（仅供参考）`。
- **9.7 复核清单（逐项，基于安装版预览看图）**：
  1. 构图与落地：通过——人物占右侧前景、头肩与背景喷泉/女孩比例合理，底边出画不悬空。
  2. 遮挡关系：通过——不遮挡背景女孩脸部与喷泉主体，位于右侧前景空白区。
  3. 边缘：通过——发丝/肩部无白边彩边，halo 2.05、fringe -0.28；肩部贴近画幅黑边属自然暗背景。
  4. 光影方向：通过——阴天漫射光，正面受光均匀，无错误硬方向光。
  5. 影调：可接受（有告警）——白 T 恤在深色阴天背景前仍偏亮，ΔL*/Δstd 告警；但高光层次保留、不发光不过曝。
  6. 色彩与肤色：通过——肤色略淡而自然，Δb*=-0.07、Δchroma=-1.32、skinDE 7.23。
  7. 阴影与接触：通过（不适用半身出画）——无脚/无承托面，按规范不开接触/投射阴影，无假影。
  8. 质感：通过——锐度比 0.55、噪点比 0.70，面部细节与 B 协调，无明显贴纸感。
  9. 身份与完整性：通过——五官、眼镜、胡须与 T 恤图案与 A 一致，无变形重绘。
- **看图结论/局限**：构图自然、阴天调性匹配，可接受但有局限；亮人物对暗背景的固有 ΔL*/Δstd 告警，低分辨率 A 放大后细节仍略逊背景。

### 4.3 S02 户外晴天/山景拼贴

- **素材**：`A_MAN` / `B_LANDSCAPE`（均只读）。
- **scene**：`surface=none`、`horizon_y=null`、`occlusion_clear=true`、`scale_reference=null`（山景拼贴半身像，无承托面）。
- **最终 plan**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\scenes\S02_plan.json`
- **成品**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S02_landscape_collage.png`（1200×800 RGB）
- **报告**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S02_landscape_collage_report.json`
- **审阅预览**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\view\preview_S02.jpg`（已实际打开查看）
- **指标**：ΔL*=7.52、Δstd=3.64、Δchroma=-13.48、Δb*=16.72、锐度比=1.24、噪点比=1.06、halo=-0.37、fringe=-10.29、skinDE=8.46。
- **警告（4）**：`after.delta_chroma=-13.48 超过参考阈值 12.0`、`after.delta_b=16.72 超过参考阈值 8.0`、`fringe_chroma_index=-10.29 超过参考阈值 10.0（彩边嫌疑）`、`skin_shift_delta_e=8.46 超过参考阈值 8.0（肤色偏移嫌疑）`（均为“仅供参考”警告）。
- **9.7 复核清单**：
  1. 构图与落地：通过——人物在右侧半身出画，主峰位于左侧/中央留白协调，底边出画不悬空。
  2. 遮挡关系：通过——拼贴半身像不遮挡主峰轮廓，与山景无实体穿插。
  3. 边缘：可接受——halo -0.37 无亮边；fringe -10.29 略超，发丝外缘略软，无白边/明显彩边；发丝外缘比高饱和山景略暗。
  4. 光影方向：通过——未开方向重打光，正面光与山景日照不冲突。
  5. 影调：通过——ΔL* 7.52、Δstd 3.64，白 T 恤层次保留、不刺眼。
  6. 色彩与肤色：可接受——相对冷蓝山景偏暖、比高饱和山景低饱和（Δchroma -13.48、Δb* 16.72、skinDE 8.46）；脸部仍自然暖肤色，无偏青发灰。
  7. 阴影与接触：通过（不适用）——`surface=none` 未开阴影，无假影。
  8. 质感：通过——锐度比 1.24、噪点比 1.06，与 B 接近。
  9. 身份与完整性：通过——五官、眼镜、T 恤图案与 A 一致。
- **看图结论/局限**：构图与影调自然，但属于“拼贴合成”而非场景中真实站立；人像与冷蓝山景的暖/饱和差与略软边缘仍在，可接受但有局限（校准 3 轮用尽，未再调肤色/边缘组）。

### 4.4 S03 逆光/侧逆光（黄昏城市）

- **素材**：`A_GIRL` / `B_DUSK`（均只读）。
- **scene**：`surface=ground`、`horizon_y=0.88`、`occlusion_clear=true`、`scale_reference=null`（黄昏高架与沥青路面，左侧低角度暖光；全身女孩置于近侧车道）。
- **最终 plan**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\scenes\S03_plan.json`
- **成品**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S03_dusk_backlit.png`（4000×6000 RGB）
- **报告**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S03_dusk_backlit_report.json`
- **审阅预览**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\view\preview_S03.jpg`（已实际打开查看）
- **指标**：ΔL*=20.99、Δstd=-1.88、Δchroma=-6.68、Δb*=-5.58、锐度比=1.20、噪点比=1.42、halo=16.00、fringe=-0.87、skinDE=12.24。
- **警告（3）**：`after.delta_l=20.99 超过参考阈值 8.0`、`halo_index=16.00 超过参考阈值 6.0（亮边/白边或暗边嫌疑）`、`skin_shift_delta_e=12.24 超过参考阈值 8.0（肤色偏移嫌疑）`。
- **9.7 复核清单**：
  1. 构图与落地：通过——全身像高约 24%，脚底 0.975 低于地平线 0.88，双脚落在近侧车道，未切头切脚，水平线正常。
  2. 遮挡关系：通过——未与高架桥墩、护栏、车辆发生不合理穿插；周围无该挡未挡前景。
  3. 边缘：可接受——halo 16.00 超阈（白裙/白袜与深色路面固有高反差），fringe -0.87 正常；预览未见明显彩边/锯齿。
  4. 光影方向：通过——按 B 左侧来光（-90°）启用 relight/rim_light，左侧略暖轮廓克制；cast_shadow 向右，与受光方向一致。
  5. 影调：可接受——压暗后白裙不再“发光”，但比暗路面仍亮（ΔL* 20.99），观感为黄昏暗环境中的浅色裙，可接受。
  6. 色彩与肤色：可接受——肤色偏暗暖，skinDE 12.24 属黄昏暖光下正常偏移；Δb* -5.58、Δchroma -6.68，无偏青/偏绿。
  7. 阴影与接触：通过——脚底有接触影不悬浮；投射影方向向右、近实远虚，深色沥青上存在感偏弱但无假影/死黑。
  8. 质感：通过——锐度比 1.20、噪点比 1.42，颗粒 0.04 匹配黄昏场景。
  9. 身份与完整性：通过——五官、白裙、玩偶与姿势完整，无变形。
- **看图结论/局限**：黄昏光影氛围成立、落地自然，可接受但有局限：白裙/暗路面 halo 与 ΔL* 告警为固有反差；投射影在深色路面可见度低。

### 4.5 S04 室内暖光（红墙钨丝灯）

- **素材**：`A_MAN` / `B_BIRTHDAY`（均只读）。
- **scene**：`surface=wall`、`horizon_y=null`、`occlusion_clear=true`、`scale_reference=null`（红墙生日宴，家人位于左侧，人物置右侧空位）。
- **最终 plan**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\scenes\S04_plan.json`
- **成品**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S04_indoor_warm.png`（6000×4000 RGB）
- **报告**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S04_indoor_warm_report.json`
- **审阅预览**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\view\preview_S04.jpg`（已实际打开查看）
- **指标**：ΔL*=7.12、Δstd=-0.50、Δchroma=-9.71、Δb*=-3.29、锐度比=0.79、噪点比=0.83、halo=-6.59、fringe=-3.52、skinDE=8.29。
- **警告（2）**：`halo_index=-6.59 超过参考阈值 6.0（亮边/白边或暗边嫌疑）`、`skin_shift_delta_e=8.29 超过参考阈值 8.0（肤色偏移嫌疑）`。
- **9.7 复核清单**：
  1. 构图与落地：通过——右侧半身像高约 44%，头部大小与桌边成人接近，底边出画自然，不悬空。
  2. 遮挡关系：通过——位于右侧空座位/墙面前，未遮挡左侧 4 位家人脸与主体，仅覆盖右侧椅背边缘。
  3. 边缘：可接受——halo -6.59 略超，肩/臂外轮廓有轻微暗边；fringe -3.52 正常，无彩边/白边。
  4. 光影方向：通过——室内柔和暖顶光，A 正面受光与家人一致，未强加方向光。
  5. 影调：通过——ΔL* 7.12、Δstd -0.50，白 T 恤与暖红墙明暗层次协调，不刺眼。
  6. 色彩与肤色：通过——肤色暖润自然，Δb* -3.29、Δchroma -9.71；skinDE 8.29 略超为钨丝暖光预期变化。
  7. 阴影与接触：通过（不适用墙面半身）——按规范不开接触/投射阴影，无假投影。
  8. 质感：通过——锐度比 0.79、噪点比 0.83，与室内手机照质感接近。
  9. 身份与完整性：通过——五官、眼镜、T 恤图案与 A 一致。
- **看图结论/局限**：6 组中融合最自然的一例，暖调与室内氛围统一；轻微暗边与肤色暖偏可控，判“自然/可接受”。

### 4.6 S05 合影空位（会议前景补人）

- **素材**：`A_MAN` / `B_GROUP`（均只读）。
- **scene**：`surface=none`、`horizon_y=null`、`occlusion_clear=true`、`scale_reference=null`（会议室合影，A 置前景中央笔记本电脑空位）。
- **最终 plan**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\scenes\S05_plan.json`
- **成品**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S05_group_foreground.png`（1200×800 RGB）
- **报告**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S05_group_foreground_report.json`
- **审阅预览**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\view\preview_S05.jpg`（已实际打开查看）
- **指标**：ΔL*=2.21、Δstd=-6.30、Δchroma=-5.08、Δb*=-3.36、锐度比=3.70、噪点比=2.04、halo=-26.43、fringe=-4.09、skinDE=1.60。
- **警告（3）**：`after.sharpness_ratio=3.70 超出参考范围 [0.5, 2.0]`、`after.noise_ratio=2.04 超出参考范围 [0.5, 2.0]`、`halo_index=-26.43 超过参考阈值 6.0（亮边/白边或暗边嫌疑）`。
- **9.7 复核清单**：
  1. 构图与落地：通过——前景中央半身像覆盖笔记本电脑屏幕空位，底边出画不悬空；头肩尺度与前景虚化人物协调。
  2. 遮挡关系：通过——与既有三位主要人物及左前虚化背影无“双头”重叠；未遮挡三张主要人脸/身体，补人位置合理。
  3. 边缘：可接受——halo -26.43 深色发/肩贴亮虚化办公室形成负值暗边，预览可见贴纸感与轻微暗轮廓；fringe -4.09 正常，无彩边/白边。
  4. 光影方向：通过——会议室柔和漫射光，A 正面受光匹配，未强制方向光。
  5. 影调：通过——ΔL* 2.21、Δstd -6.30，曝光与对比贴近环境。
  6. 色彩与肤色：通过——肤色自然，skinDE 1.60、Δchroma -5.08、Δb* -3.36 协调。
  7. 阴影与接触：通过（不适用）——`surface=none` 未开阴影，无假影/悬空。
  8. 质感：可接受——锐度比 3.70、噪点比 2.04 超参考范围：A 为清晰前景主体、B 该 ROI 为虚化背景，前景清晰符合景深逻辑，但清晰度差异与暗边仍带来一定“贴纸感”。
  9. 身份与完整性：通过——五官、眼镜、服饰与 A 一致。
- **看图结论/局限**：合影补人构图成立且主要人物未被破坏，3 轮内已缓解硬边；清晰度/噪点与虚化背景差异及源图暗边属固有局限，判“可接受但有局限”。

### 4.7 S06 强色偏（蓝橙黄昏）

- **素材**：`A_MAN` / `B_DUSK`（均只读）。
- **scene**：`surface=ground`、`horizon_y=0.88`、`occlusion_clear=true`、`scale_reference=null`（蓝橙黄昏高架，左侧低角度暖光；人物置右侧前景）。
- **最终 plan**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\scenes\S06_plan.json`（即校准 R2 参数，R3 负向调整已回退）
- **成品**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S06_dusk_colorcast.png`（4000×6000 RGB）
- **报告**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S06_dusk_colorcast_report.json`
- **审阅预览**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\view\preview_S06.jpg`（已实际打开查看）
- **指标**：ΔL*=30.78、Δstd=7.36、Δchroma=-1.40、Δb*=-0.93、锐度比=0.34、噪点比=0.50、halo=6.44、fringe=-0.58、skinDE=17.21。
- **警告（5）**：`after.delta_l=30.78 超过参考阈值 8.0`、`after.sharpness_ratio=0.34 超出参考范围 [0.5, 2.0]`、`after.noise_ratio=0.50 超出参考范围 [0.5, 2.0]`、`halo_index=6.44 超过参考阈值 6.0（亮边/白边或暗边嫌疑）`、`skin_shift_delta_e=17.21 超过参考阈值 8.0（肤色偏移嫌疑）`。
- **9.7 复核清单**：
  1. 构图与落地：通过——右侧前景半身像高约 42%，底边出画不悬空，与高架/建筑透视不冲突。
  2. 遮挡关系：通过——位于右侧前景空区，未遮挡高架列车主体，无人物穿插。
  3. 边缘：可接受——halo 6.44 略超，发丝/肩线在暗背景有轻微浅边，但预览不刺眼；fringe -0.58 正常；R3 边缘调整曾使 halo 升至 11.48 已回退。
  4. 光影方向：部分通过——按左侧来光 -90° 启用 relight（强度 0.18），左侧轮廓略有暖感；面部受光仍偏正面均匀、方向感偏弱。
  5. 影调：可接受但有明显局限——压暗 0.78EV 后白 T 恤与脸部仍明显亮于暗调黄昏环境（ΔL* 30.78，为 6 组中最突出），但不再如初稿刺眼，未到“一眼假”程度。
  6. 色彩与肤色：可接受——Δchroma -1.40、Δb* -0.93 数值接近 B，环境色融入后暗部略吸蓝橙；skinDE 17.21 显示面部仍偏中性棚拍，但无偏青/偏绿怪异肤色。
  7. 阴影与接触：通过（不适用半身出画）——未开着地阴影，无假影/悬空。
  8. 质感：可接受——锐度比 0.34、噪点比 0.50 低于范围下限：B ROI 为暗部低细节区域，A 更清晰/更干净；肉眼未见明显锐化白边。
  9. 身份与完整性：通过——五官、眼镜、T 恤图案与 A 一致。
- **看图结论/局限**：暗调强色偏是 6 组中最难融合的一例，虽经 3 轮（R3 回退）明显改善，仍存在人物偏亮、方向光偏弱、肤色略中性等局限，判“可接受但有明显局限”。

### 4.8 缺失类别说明（真实素材限制，不伪造）

- **夜景/低光高噪点反光地面（含 `reflection` 与 `surface_rect`）**：**缺失**。上游素材目录无真实夜景/湿地面反光素材；任务 22 调用图像生成工具生成该类别 B 时返回 `Invalid credential`，工具不可用；未用下载壁纸/插画冒充真实素材，也未伪造看图结论。`reflection` 相关默认值本次无真实素材校准，只有单元测试覆盖（`tests/stages/test_shadows.py::test_reflection_flipped_squashed_faded_below_bottom`、`test_reflection_surface_rect_and_opacity_zero_returns_none`）。
- **深肤色人像 A**：缺失（上游无深肤色透明底人像；S04 仅覆盖暖光下浅肤色，`skin_mask` 的深肤色分支仅由单元测试 `test_skin_mask_detects_regular_warm_and_deep_skin_and_rejects_blue_grey` 覆盖）。
- **独立浅景深背景/浅景深参数场景**：无独立场景；S05 的 B 为虚化会议室（前景补人），部分代表前景清晰/背景虚化差异；`dof_blur_px/dof_range` 由单元测试 `test_dof_keeps_focus_region_and_blurs_far_rows` 覆盖。
- **浅景深/深肤色或暖光肤色附加项**：S04 覆盖暖光浅肤色；S05 部分覆盖虚化背景；深肤色与独立浅景深未覆盖。
- **对 AC-19 的影响**：AC-19 明确要求覆盖“夜景/低光高噪点反光地面”等类别；尽管已完成 6 组真实场景视觉验收（S01、S02、S03、S04、S05、S06，其中户外平光含两例），但夜景反光类别缺失属于真实素材阻塞，**AC-19 不能判为完整通过**（详见第 7 节，标为“阻塞”）。

## 5. 被拒场景、预览微调与迭代上限

### 5.1 被拒场景验证（安装版 `compose.py`，5 例 ≥2）

- 执行脚本：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\run_rejected_installed.py`；结果 JSON/TXT：`VERIFY\rejected_installed.json`、`rejected_installed.txt`；方案与日志：`VERIFY\rejected\plans\rejected_R1.json`~`R5.json`、`VERIFY\rejected\rejected_R1.log`~`R5.log`。
- 全部由安装版 `.venv` Python 调用安装版 `scripts\compose.py`（cwd = 临时目录），调用前输出/报告不存在，不带 `--force`；每例前后计算 A/B SHA-256。

| 编号 | 被拒情形 | 构造方式（基于 S02/S05 plan） | 退出码 | 成品/报告 | 中文错误（stdout/stderr 原文） | SHA 前后 |
|------|----------|-------------------------------|--------|-----------|--------------------------------|----------|
| R1 | `ground` 缺 `horizon_y` | `surface=ground`、`horizon_y=null` | 1 | 均未生成 | `错误: 场景不兼容，已拒绝合成：地面场景缺少 scene.horizon_y（地平线/视平线高度）` | 未变 |
| R2 | `bottom_y` 不高于 `horizon_y+0.03` | `horizon_y=0.55`、`bottom_y=0.50`（阈值 0.580） | 1 | 均未生成 | `错误: 场景不兼容，已拒绝合成：人像脚底 bottom_y=0.500 不低于地平线 horizon_y+0.03=0.580，会显得站在地平线以上/悬空` | 未变 |
| R3 | 参考人物推导尺度偏差 >25% | `horizon_y=0.5`、`scale_reference={head_y:0.55,feet_y:0.85,relative_height:1.0}`、`bottom_y=0.90`、`height_ratio=0.6`（期望 1.143，偏差 47.5%） | 1 | 均未生成 | `错误: 场景不兼容，已拒绝合成：人像高度 height_ratio=0.600 与参考人物推导尺度 expected=1.143 偏差超过 25%` | 未变 |
| R4 | 遮挡未确认 | `occlusion_clear=false` | 1 | 均未生成 | `错误: 场景不兼容，已拒绝合成：摆放区存在前景遮挡或未确认无遮挡（scene.occlusion_clear 必须为 true）；本技能不支持遮挡穿插，请换位置或换图` | 未变 |
| R5 | `surface=none` 开投射阴影 | `surface=none`、`cast_shadow.enabled=true`、`angle_deg=90` | 1 | 均未生成 | `错误: 场景不兼容，已拒绝合成：无承托面场景（surface=none）不能开启接触阴影、投射阴影或倒影` | 未变 |

结论：5/5 被拒场景退出码均为 1、标准输出/错误含“错误: 场景不兼容，已拒绝合成”、均无成品/报告文件写入、A/B SHA-256 未变（`rejected_ok=true`）。

### 5.2 AC-20 预览微调流程（自然语言指令，安装版实际输出预览）

- 场景：S02 户外晴天/山景拼贴（1200×800，A=`A_MAN`，B=`B_LANDSCAPE`，ROI `0.55,0.25,1.0,1.0`）。
- 方案说明（初始）：以任务 22 S02 最终 plan 为底稿，把 `placement.center_x` 设为 0.62（偏中左、压到山体）、`portrait_adjust.exposure_ev` 设为 0.05（偏亮）、`relight` 关闭（无方向光）；其余参数沿用 S02 最终方案。
- 每轮均由安装版 `compose.py` 输出预览 PNG + 报告 JSON + plan JSON + 日志，并实际打开 `view\tuning_0x.jpg` 看图；脚本逐字段对比 `plan` 前后差异，确认每轮只改一组参数（`all_single_group=True`）。执行脚本：`VERIFY\run_preview_tuning.py`；汇总：`VERIFY\preview_tuning.json`。

| 轮次 | 用户自然语言指令 | 只改的参数（前后） | 预览 / 报告 / plan（均在 `VERIFY\preview_tuning\`） | 警告数 | 查看图后的确认 |
|------|------------------|--------------------|-----------------------------------------------------|--------|----------------|
| 0 初始 | （说明方案并出初始预览） | 初始：`center_x=0.62`、`exposure_ev=0.05`、`relight.enabled=false/angle=0/strength=0` | `tuning_00_initial_preview.png` / `tuning_00_initial_report.json` / `tuning_00_initial_plan.json`；看图 `VIEW\tuning_00_initial.jpg` | 5 | 人物位于画面中央偏左并压住山体，白 T 恤偏亮；halo 8.22、fringe -12.19、ΔL* 14.15。 |
| 1 | “靠右一点” | `placement.center_x`：0.62 → 0.78（仅 `placement.center_x` 变化） | `tuning_01_right_preview.png` / `tuning_01_right_report.json` / `tuning_01_right_plan.json`；看图 `VIEW\tuning_01_right.jpg` | 3 | 人物明显右移到右侧留白区，主峰与左侧山体完整露出；构图更稳；halo 降至 3.77、fringe -9.95；仍偏亮。 |
| 2 | “太亮” | `portrait_adjust.exposure_ev`：0.05 → -0.38（仅该字段变化） | `tuning_02_tone_preview.png` / `tuning_02_tone_report.json` / `tuning_02_tone_plan.json`；看图 `VIEW\tuning_02_tone.jpg` | 4 | 脸部与 T 恤高光压住、不再刺眼，人物影调融入雪山冷调：ΔL* 14.15→7.52、Δstd 5.96→3.64、halo -0.37；但肤色相对山景偏暖、fringe -10.29、skinDE 8.46。 |
| 3 | “光从左边来” | `relight.enabled`：false→true、`relight.angle_deg`：0→-90（左侧来光方位）、`relight.strength`：0→0.18（仅 `relight` 组字段变化） | `tuning_03_final_preview.png` / `tuning_03_final_report.json` / `tuning_03_final_plan.json`；看图 `VIEW\tuning_03_final.jpg` | 4 | 人物左侧受光、右侧略暗的立体感略增，光向与约定一致；构图与压暗成果保持；指标变化小（ΔL* 7.54、skinDE 8.43）。 |

- **最终定稿**：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\preview_tuning\tuning_03_final_plan.json`；成品预览 `...\tuning_03_final_preview.png`；报告 `...\tuning_03_final_report.json`。
- **最终看图结论**：定稿构图合理、影调比初始明显自然；但仍是山景拼贴，且剩余 4 条“仅供参考”警告（Δchroma -13.48、Δb* 16.72、fringe -10.29、skinDE 8.43）与略软发丝边缘未消除，**如实判为可接受但有局限**，未冒充完全自然。
- **AC-20 判定**：通过——能输出临时预览并说明方案；对“靠右一点 / 太亮 / 光从左边来”均能按映射改为参数并重出预览，且每轮只改一组参数（差异字段校验通过）。

### 5.3 AC-21 质量门禁与迭代上限记录

- 技能文档与测试明确“一轮只改一组”“最多 3 轮”“指标仅供参考、以看图为准”：`SKILL.md` §4 步骤⑥、§7、§8；`tests/test_skill_docs.py::test_skill_review_checklist_and_principles`（断言“最多 3 轮”“一轮只改一组”）、`tests/test_skill_docs.py::test_skill_frontmatter_workflow_and_keywords` 通过。
- 任务 23 的 AC-20 流程本身即为一组真实“发现问题 → 改一组 → 重出确认”记录：初始偏左/偏亮/无方向光 → R1 构图 → R2 影调 → R3 重打光，3 轮达到上限后停止并定稿；每轮都实际看图确认，剩余警告与局限如实写入上表（不谎报达标）。
- 任务 22 校准另有 6 场景逐轮真实记录（`outputs\rounds_log.json` 共 18 轮；每场景 ≤3 轮、每轮一组），其中 S06 第 3 轮边缘调整使 halo 6.44→11.48 已回退并在 `rounds_log.json` 的 `outcome` 中如实记录，最终仍判“可接受但有明显局限”。任务 22 校准记录见 `docs\verification\2026-12-18-darcy-person-picture-composite-skill-calibration.md` 第 4 节。
- **AC-21 判定**：通过（流程与记录真实完整；未达标处已如实说明）。

## 6. 其他专项验证

### 6.1 中文/空格路径（AC-24）

- 验证脚本：`VERIFY\run_chinese_space.py`；结果 JSON：`VERIFY\chinese_space_test.json`；目录与文件（均含中文与空格）：
  - 输入 A：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\中文 路径 测试\人像 A 副本.png`（`A_MAN` 副本）
  - 输入 B：`...\中文 路径 测试\场景 B 副本.png`（`B_LANDSCAPE` 副本）
  - 方案：`...\中文 路径 测试\方案 文件.json`（S02 计划）
  - 输出成品：`...\中文 路径 测试\成品 输出.png`
  - 报告：`...\中文 路径 测试\报告 输出.json`
  - 日志：`...\中文 路径 测试\合成日志.txt`、`inspect日志.txt`；看图预览：`VERIFY\view\preview_chinese_space.jpg`（已实际打开查看）
- 结果：安装版 `compose.py` 退出码 0（1.11s），成品与报告生成，stdout 含 `已保存: ...\中文 路径 测试\成品 输出.png`，副本 A/B SHA-256 前后一致；安装版 `inspect_images.py --json` 退出码 0（1.39s），JSON 合法；预览显示与 S02 成品一致，合成正常。**AC-24 路径部分通过**。

### 6.2 格式冒烟验证（补充 AC-2）

- 脚本：`VERIFY\run_formats_smoke.py`；结果：`VERIFY\format_smoke\format_smoke.json`（安装版脚本，cwd=验证目录）。
- 有效格式：`bg.png`、`bg.jpg`、`bg.jpeg`、`bg.webp` 四种 B 全部退出码 0，输出 160×120 RGB PNG 均存在。校验：B 输入格式 png/jpg/jpeg/webp 均可用。
- 错误情形：损坏图 `坏图.png` 退出码 1、`错误: 无法读取图片: ...`、无输出；不存在文件 `不存在.png` 退出码 1、中文错误、无输出；不支持格式 `anim.gif` 退出码 1、`错误: 不支持的背景图片格式: .gif，仅支持 png/jpg/jpeg/webp`、无输出。

### 6.3 离线说明（如实记录）

- **未做物理断网/拔网线实测**，因此不宣称“断网实测通过”。
- 已确认：`setup.bat` 仅在首次安装依赖时使用 pip 网络源；安装完成后的运行脚本 `scripts\*.py` 静态检索无 `https?://`、`urlopen`、`requests.`、`socket.` 等网络调用；全部 6 场景、5 个被拒场景、预览微调、中文路径与格式冒烟均在已有 `.venv` 下仅读写本地文件成功运行。按计划要求如实写为：**“未断网实测，仅确认脚本无网络调用”**。

## 7. 验收标准对照（设计文档 §14 AC-1 ~ AC-28）

> 结论图例：**通过 / 未通过 / 阻塞 / 不适用**。本次共 **28 项：通过 27 项、阻塞 1 项（AC-19）、未通过 0 项、不适用 0 项**。因存在阻塞项，**不能宣称“全部验收通过”**；最终整体结论为“工程交付与流程验证通过，完整 AC 验收存在 1 项素材阻塞（AC-19 夜景/反光地面类别缺失）”。
> 证据路径约定：`tests/...` 根目录为 `C:\Users\DarcyCH\Documents\OpenCode\人像合成skill\`；`VERIFY\...` 根目录为 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\`；`CAL\...` 根目录为 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\`。

| AC | 结论 | 证据（测试/命令/文档/产物绝对或约定根路径） |
|----|------|---------------------------------------------|
| AC-1 A 校验 | 通过 | `tests/test_core.py::test_validate_portrait_rejects_opaque_png`、`test_validate_portrait_rejects_fully_transparent_png`、`test_validate_portrait_accepts_transparent_png`；集成/性能回归 6 + 非集成 130 全绿；`task-01-tests.log` 红→绿记录。 |
| AC-2 B 格式 | 通过 | `tests/test_core.py::test_validate_background_rejects_corrupt_file`、`tests/test_compose_cli.py::test_compose_images_invalid_inputs_raise_user_error_no_output`；安装版格式冒烟 `VERIFY\format_smoke\format_smoke.json`：png/jpg/jpeg/webp 合成成功，损坏/不存在/gif 退出码 1 且无输出。 |
| AC-3 原图保护 | 通过 | `tests/test_compose_cli.py::test_compose_images_sequence_force_and_input_protection`、`tests/test_integration.py::test_compose_cli_subprocess_with_chinese_paths_and_report`；`VERIFY\e2e_matrix.json`（6 组 A/B SHA 前后一致）、`VERIFY\rejected_installed.json`（5 例 SHA 未变）、`VERIFY\chinese_space_test.json`；上游 14 文件 SHA 最终全部未变。 |
| AC-4 输出命名 | 通过 | `tests/test_core.py::test_build_output_path_appends_sequence`、`tests/test_compose_cli.py::test_compose_images_sequence_force_and_input_protection`、`tests/test_integration.py::test_compose_cli_subprocess_with_chinese_paths_and_report`；中文路径默认输出逻辑与显式 `--output` 实测。 |
| AC-5 几何放置与预乘 | 通过 | `tests/stages/test_placement.py` 4 条（默认几何、预乘 alpha 防垃圾色、水平翻转、越界裁切/旋转）；`tests/test_compose.py::test_compose_pixels_default_plan_places_portrait_on_background`。 |
| AC-6 场景门禁 | 通过 | `tests/test_scene.py` 9 条、`tests/test_compose_cli.py::test_compose_images_scene_gate_rejects_before_any_output`、`tests/test_integration.py::test_compose_cli_subprocess_missing_plan_and_gate`；安装版被拒场景 R1~R5（`VERIFY\rejected_installed.json/.txt`）全部退出码 1、无输出、中文原因；合法场景 S01~S06 全部通过。 |
| AC-7 影调参数生效 | 通过 | `tests/stages/test_tone.py` 5 条（曝光线性期望、对比、高光/阴影/白场/黑场区域、gamma、默认恒等）；`test_background.py` 4 条背景调色。 |
| AC-8 色彩与肤色参数生效 | 通过 | `tests/stages/test_color.py` 6 条（白平衡方向、肤色分档保护、非肤色不变、vibrance/hue）；`tests/stages/test_skin.py` 4 条（肤色 temperature/luminance/saturation/hue、非肤色邻居零泄漏）。 |
| AC-9 肤色蒙版 | 通过 | `tests/test_core.py::test_skin_mask_detects_regular_warm_and_deep_skin_and_rejects_blue_grey`、`test_skin_mask_does_not_bleed_into_adjacent_blue`、`tests/stages/test_color.py::test_skin_mask_is_zero_on_gray_and_blue`。 |
| AC-10 边缘处理 | 通过 | `tests/stages/test_edges.py` 5 条（feather 变宽、choke 距离场收缩、decontaminate 白边变内色、matte_cleanup 去低透明/孤点、默认恒等）。 |
| AC-11 质感 | 通过 | `tests/stages/test_texture.py` 4 条（clarity/sharpness 梯度、dof 焦内/焦外、颗粒强度/粗细/暗部/seed、默认恒等）。 |
| AC-12 阴影/倒影 | 通过 | `tests/stages/test_shadows.py` 5 条（全关返回空、接触影 footprint/衰减、投射影反方向/远端更淡更糊、倒影翻转压缩渐隐、surface_rect/opacity=0）；`tests/test_compose.py::test_compose_layers_attenuation_reflection_portrait_in_linear_light`、`test_attenuation_multiplies_linear_background_and_preserves_texture`。 |
| AC-13 环境色与光影效果 | 通过 | `tests/stages/test_ambient.py` 4 条、`test_relight.py` 4 条、`test_atmosphere.py` 4 条、`test_lighting_edges.py` 4 条（light_wrap 左右局部背景色、rim 仅朝光侧、alpha 不变、强度单调）。 |
| AC-14 参数校验 | 通过 | `tests/test_params.py` 19 条（越界限幅警告、非法 JSON/未知字段/错误类型/surface/surface_rect/版本/scale_reference 中文错误）；`tests/test_compose_cli.py::test_main_missing_plan_and_business_errors_return_one`；集成测试 missing/corrupt/gif 实测。 |
| AC-15 原子写出 | 通过 | `tests/test_core.py::test_save_png_atomic_and_sha256`；`tests/test_compose_cli.py::test_compose_images_invalid_inputs_raise_user_error_no_output`、`test_compose_images_scene_gate_rejects_before_any_output`。 |
| AC-16 `inspect_images.py` | 通过 | `tests/test_inspect_images.py` 8 条（含新增色温公式用例；结构/方向、ROI、不重复实现 compute_stats、CLI JSON/文本、错误 ROI/坏图/缺图）；安装版 inspect 6 场景全部退出码 0、JSON 合法（`VERIFY\inspect_runs.json`）。 |
| AC-17 色彩管理 | 通过 | `tests/test_core.py::test_load_rgb_with_srgb_icc_keeps_values`、`test_srgb_linear_roundtrip_and_known_values`、`test_white_balance_gains_direction`、`test_clip_rgb_hue_preserved_scales_channels_together`；`core.py` ICC 分支存在且该用例触达；S03/S04/S06 真实 JPG（EXIF/MPO）读取成功。 |
| AC-18 专业质检指标 | 通过 | `tests/test_quality.py` 9 条（统计、比值 0 分母、halo 正/负、fringe 彩环、skin_shift ΔE、ROI/邻域、几何不符）；E2E 报告均含 `output/applied/match_metrics/input_sha256/warnings`；stdout 与 report 出现“警告: ...”；不提供 `--report` 不额外写文件（`test_compose_cli.py`）。 |
| AC-19 端到端自然度（视觉验收，≥6 类） | **阻塞（部分未覆盖）** | 已完成安装版 6 组真实场景（S01、S02、S03、S04、S05、S06）并实际看图 9 项复核（本报告第 4 节，产物 `VERIFY\final\`）；S01/S04 自然可接受，S02/S03/S05/S06 存在已如实记录的局限（S06 ΔL* 30.78、S05 清晰度差/暗边等）。但 AC-19 要求的**夜景/低光高噪点反光地面（含 reflection/surface_rect）类别因无真实素材且图像生成工具 Invalid credential 不可用而未覆盖**，深肤色/独立浅景深亦仅部分覆盖；故不能判完整通过，列为素材阻塞项（非视觉能力阻塞）。 |
| AC-20 预览微调流程 | 通过 | 第 5.2 节：安装版实际输出初始 + 3 轮预览；用户自然语言“靠右一点/太亮/光从左边来”分别只改 `placement.center_x` / `portrait_adjust.exposure_ev` / `relight.{enabled,angle_deg,strength}`，差异字段校验 `all_single_group=True`；预览/报告/plan 在 `VERIFY\preview_tuning\`，每轮实际看图；`VERIFY\preview_tuning.json`。 |
| AC-21 质量门禁与迭代上限 | 通过 | 第 5.3 节：AC-20 流程 3 轮上限真实记录且第 3 轮后停止；校准记录 18 轮（每场景 ≤3 轮，`CAL\outputs\rounds_log.json`），S06 R3 负向改动回退并记录；S05/S06 等未达标处如实写为“可接受但有局限/明显局限”；`tests/test_skill_docs.py` 校验 SKILL.md 含“最多 3 轮”“一轮只改一组”。 |
| AC-22 无视觉模型 | 通过 | 流程/文档约束：`SKILL.md` §1/§3/§10 与校准记录第 1/10 节、本报告第 1 节明确“看不到图立即停止、不伪造、不勾选任务”；`tests/test_skill_docs.py::test_skill_frontmatter_workflow_and_keywords` 断言包含“看不到图”“禁止盲合”。本会话具备视觉，未以无视觉模型实测触发停止路径。 |
| AC-23 全局安装与离线 | 通过（离线未断网实测） | 第 3 节：23 文件安装与 SHA 一致、`setup.bat` 两次退出码 0（`VERIFY\setup_runs.json`）、任意 cwd 调用成功、无 docs/tests/开发路径依赖、运行时通知 + `skill` 工具成功加载；离线按第 6.3 节：未断网实测，仅确认运行脚本无网络调用。 |
| AC-24 路径与性能 | 通过 | 第 6.1 节中文/空格路径安装版合成 + inspect 实测成功（`VERIFY\chinese_space_test.json`，`preview_chinese_space.jpg`）；第 2.2 节任务 20 实测 3.09s/10s、14.15s/25s、4.44s/5s（`task-20-tests.log`，最终集成回归再次通过 `test_performance.py` 3 条）。 |
| AC-25 测试与 TDD | 通过 | 第 2 节：非集成 130（原 129 + 任务 22 新增 1）passed、集成 6 passed（`task23-nonintegration.log`、`task23-integration.log`、`final_tests.json`）；台账 `progress.md` 逐任务红→绿证据 + `task-01-tests.log`~`task-21-red.log` + `task22-red.log.txt`；所有测试预期复核 Ruling 已记录，无跳过/无永真断言。 |
| AC-26 文档 | 通过 | `SKILL.md`（中文，覆盖工作流/`scene` 模板与门禁/调参原则与角度语义/11.4 指标与“仅供参考”）、设计/计划/调整清单互引；`tests/test_skill_docs.py` 5 条通过（`task-21-tests.log`、最终回归）；校准与验证报告互链。 |
| AC-27 分步流水线 | 通过 | `scripts/stages/` 12 个阶段模块各自独立测试（`tests/stages/test_*.py` 覆盖默认恒等、阶段隔离、方向单调）；`tests/test_compose.py::test_compose_pixels_runs_stages_in_fixed_order` 验证固定顺序含 S9 edges 在 S10 texture 之前；`test_compose_layers_attenuation_reflection_portrait_in_linear_light` 验证线性光合成；每阶段 TDD 证据见台账。 |
| AC-28 校准回写 | 通过 | 校准记录 `docs\verification\2026-12-18-darcy-person-picture-composite-skill-calibration.md`：≥6 组真实校准场景（S01~S06）素材/方案/指标/9 项看图结论/逐轮记录；`DEFAULT_THRESHOLDS` 与 params 默认幅度复核后维持并写数据依据；`inspect_images.py` 色温建议公式由 -0.8 修正为 -3.0 并含设计改动、测试 RED→GREEN、实现与全量回归证据（`CAL\task22-*.log.txt`）；缺失夜景反光类别如实列局限。 |

## 8. 遗留问题与局限

1. **AC-19 阻塞项——夜景/低光高噪点反光地面真实素材缺失**：图像生成工具返回 `Invalid credential` 无法生成，上游无对应真实夜景/湿地面素材；未伪造素材。因此 `reflection`、`surface_rect` 的实际视觉验收与默认参数（`blur_px=6.0/fade=0.85/squash=0.6`）真实图校准未完成，只有单元测试覆盖；深肤色 A 与独立浅景深素材也未覆盖。建议后续补充真实夜景反光场景与深肤色人像 A 后，重跑该类别并按同一 9.7 清单验收。
2. **S06 强色偏场景仍不够自然**：蓝橙黄昏下人物偏亮（ΔL*=30.78）、方向光偏弱、肤色略中性（skinDE=17.21），5 条警告；3 轮已用尽且第 3 轮边缘调整负向回退。仅为“可接受但有明显局限”，非自然融合。
3. **S05 合影补人的贴纸感/暗边**：前景人物比虚化 B 清晰（锐度比 3.70、噪点比 2.04）、深色发须贴亮背景形成负向 halo -26.43；受源图质量与场景景深差限制，3 轮内只能缓解。
4. **S02/S03 的固有色差与光晕告警**：S02 人像相对冷蓝山景偏暖低饱和（Δchroma -13.48、Δb* 16.72、fringe -10.29、skinDE 8.46）；S03 白裙对暗路面 halo 16.00、ΔL* 20.99、黄昏肤色偏移 skinDE 12.24；均为浅色主体/深背景或暖光下的固有问题，指标仅参考，以看图为准。
5. **S01 源图分辨率限制**：1200×1800 A 放大到 6000px 高背景后锐度比初始 0.44，经 `sharpness=0.25` 修至 0.55，但细节仍略逊 B。
6. **指标方法学局限**：`halo_index` 会把主体-背景固有亮度反差计为光晕告警（S03 白裙/暗路、S05 深发/亮背景），`sharpness_ratio` 在“清晰前景+虚化背景”（S05）或暗部低细节背景（S06）会偏离参考范围；`DEFAULT_THRESHOLDS` 复核后维持原值，使用时必须结合看图复核，不机械追指标。
7. **离线未断网实测**：仅完成静态无网络调用确认；首次 `setup.bat` 安装依赖仍需要网络（可访问 pip 源），之后运行脚本不访问网络。
8. **算法边界**：不支持遮挡穿插、不做镜头畸变校正、不生成 A 中原本不可见的身体/衣物；极端光向/强色偏只能逼近，不保证生成式级“完美重打光”；A 分辨率过低放大发糊；`inspect_images.py` 色温建议 ±60 clamp，S02 这类极端 Δb* 会给出饱和建议，需结合视觉判断。

## 9. 向用户汇报要点

- **全局技能已安装并可加载**：`C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill`（23 个生产文件，`setup.bat` 两次退出码 0；OpenCode 运行时可发现且 `skill` 工具实际加载成功）。
- **成品示例（安装版重新生成，真实素材，已逐张看图）**：
  - 户外平光（阴天广场、自然可接受）：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S01_outdoor_overcast.png`
  - 户外晴天/山景拼贴（可接受但有局限）：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S02_landscape_collage.png`
  - 逆光/侧逆光（黄昏城市、可接受但有局限）：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S03_dusk_backlit.png`
  - 室内暖光（红墙生日宴、较自然）：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S04_indoor_warm.png`
  - 合影空位（会议前景补人、可接受但有贴纸感局限）：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S05_group_foreground.png`
  - 强色偏（蓝橙黄昏、可接受但有明显局限）：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\final\S06_dusk_colorcast.png`
- **拒做案例（安装版实测）**：R1 地面缺地平线、R2 脚底不高于地平线+0.03、R3 参考尺度偏差 >25%、R4 遮挡未确认、R5 `surface=none` 开投射阴影——均退出码 1、无成品、中文拒绝原因、原图未改；记录 `VERIFY\rejected_installed.json/.txt`。
- **流程验证**：AC-20 自然语言预览微调（靠右一点/太亮/光从左边来）3 轮每轮只改一组均已实际看图确认；AC-21 最多 3 轮且局限如实记录；中文/空格路径与格式冒烟通过；全量测试非集成 130 + 集成 6 全绿；任务 20 性能 3.09s/14.15s/4.44s 均在预算内（日志与证据路径见报告第 2 节）。
- **验收结论**：AC 共 28 项中 **27 项通过、1 项阻塞（AC-19）**；因缺失真实夜景/低光反光地面素材（及深肤色/独立浅景深未覆盖），不能宣称“全部通过”。其余工程安装、测试、端到端 6 组场景、拒做、微调/迭代流程与文档均已完成并保留证据。
- **校准文档与验证报告互链**：`docs\verification\2026-12-18-darcy-person-picture-composite-skill-calibration.md` ↔ 本报告 `docs\verification\2026-12-18-darcy-person-picture-composite-skill-verification.md`。
