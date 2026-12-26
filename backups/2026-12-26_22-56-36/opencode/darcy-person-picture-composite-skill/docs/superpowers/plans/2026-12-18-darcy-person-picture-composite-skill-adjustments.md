# 人像合成技能 计划调整清单（v1 → v2）

> 依据 2026-12-18 对计划 v1（旧版 20 任务）的专业合成视角评估整理。
> 设计依据：`docs/superpowers/specs/2026-12-18-darcy-person-picture-composite-skill-design.md`（v1.3）；实施计划 v2：`docs/superpowers/plans/2026-12-18-darcy-person-picture-composite-skill.md`。
> 执行顺序：**先按本清单把设计文档修订为 v1.3，再把实施计划改写为 v2**；本清单保留在 `docs/superpowers/plans/` 作为修订依据。
> 所有代码修改一律 TDD：先写失败测试并运行确认红，再写最小实现转绿。

## 优先级总览

- **P0**：直接导致“一眼假”或几何/物理错误，必须全部落实。
- **P1**：明确的实现/规格错误（色彩管理、肤色、指标方法学、角度语义、阶段顺序），必须全部落实。
- **P2**：测试卫生、验收前移、性能基准前移、模型视觉能力前提。

---

## P0 结构性缺陷

| 编号 | 问题 | 修改要求 | 落点（计划 v2 任务） |
|------|------|----------|----------------------|
| **A1** 透视/地平线/落脚点缺失 | 只有按包围盒缩放平移，`bottom_y` 是归一化标量；无地平线、无参考尺度、无拒做门槛 | 1) 方案 JSON 新增顶层 `scene`：`surface`（`ground`/`wall`/`none`）、`horizon_y`（0~1，`ground` 必填）、`occlusion_clear`（布尔，必须 true）、`scale_reference`（可选 `{head_y, feet_y, relative_height}`）。<br>2) 新增 `scripts/scene.py`：`suggest_height_ratio` 按 `(bottom_y - horizon_y)/(ref.feet_y - horizon_y) × relative_height` 计算；`check_scene` 硬校验：缺 `scene`、`ground` 缺地平线、`bottom_y ≤ horizon_y + 0.03`、与参考推导值偏差 >25%、`surface=none` 而开启阴影/倒影 → 全部 `errors`。<br>3) `compose_images` 第一步执行门禁，有 errors 抛 `UserError("场景不兼容，已拒绝合成：…")`；CLI 无 `--plan` 直接报中文错误。<br>4) SKILL 视觉门禁必须读出 B 的地平线 y、承托面、尺度参照、摆放区遮挡情况并写入 `scene`。 | 任务 2、3、18、19、21 |
| **A2** 遮挡边界不诚实 | 设计写死 A 永远最前层、不做遮挡，却把技能宣传为任意场景通用 | 1) 范围收窄并写入 SKILL/汇报：**仅支持摆放区无前景遮挡的场景**；B 已有的人物/物体只作背景与尺度参照，A 永在最前层。<br>2) `occlusion_clear` 缺失或 false → 门禁拒绝（“摆放位置存在遮挡或未确认无遮挡，本技能不支持遮挡穿插，请换位置或换图”）。<br>3) `surface=none` 不允许开阴影/倒影；`surface=wall` 开倒影给警告。<br>4) 失败处理列出拒做场景：栏杆/桌沿/草丛/他人身体挡住摆放区、要求“人在桌后/被前景握住”等。 | 任务 2、3、21、23 |
| **A3** 重打光是线性渐变滤镜 | 包围盒上 `g = X·dx + Y·dy` 直接线性提亮/压暗，不保明暗形体、不在线性光、易出“一侧打光贴纸感” | `apply_relight` 改为线性光低强度 dodge/burn：曝光变化 `ev = 0.5 × strength × g × form`，`form` 取大半径模糊后的低频亮度归一（限幅 0.6~1.4，保留原明暗起伏）；在线性光 `lin *= 2**ev` 后回编码；有效增益上限约 ±0.5 EV；`g` 仍按光源来向的归一化方向坐标（0°=上、90°=右、-90°=左、180°=下）；默认/关闭/strength≤0 恒等。SKILL 常用强度 0.15~0.35。 | 任务 2、12、21 |
| **A4** 渗边/轮廓光是纯色平混 | `light_wrap` 用 `context.highlight_color` 纯色平混、不随 B 局部变化；`rim_light` 纯色平混不区分加光 | 1) `apply_lighting_edges(rgba, light_wrap, rim_light, background_rgb, layer_xy, context)` 改为接收调色后的 B；渗边在图层 bbox 外扩区域对 B 做 `gaussian_filter(sigma=width_px/2)`，按画布坐标对齐取样，在线性光做 screen 加光，权重为到轮廓的距离带 × `strength`；删除 `light_wrap.color`。<br>2) `rim_light` 在线性光 screen 加光，角度权重 `cos(θ-角度)` 取正侧，`color=null` 时用 `context.highlight_color`。<br>3) 两者关闭/强度不足恒等，alpha 不变。 | 任务 2、16、21 |
| **A5** 雾感缺纵深逻辑 | 整图向主色线性混，无纵向渐变、非线性光 | `apply_atmosphere` 在线性光做 veiling glare（`lin = lin*(1-k) + color_lin*k`，`k = strength × ygrad × 0.8`）；新增 `atmosphere.gradient`（-1~1，默认 0）：正值雾感向下增强、负值向上增强，`ygrad = clip(1 + gradient×(2Y-1), 0, 1)`；默认/strength≤0 恒等，alpha 不变。 | 任务 2、13 |
| **A6** 阴影不符物理 | 接触阴影是固定椭圆；投射阴影是平移叠影；阴影 RGBA alpha-over 涂抹 B 纹理；`cast_shadow.color` 无意义 | 1) 接触阴影改为由真实轮廓底部逐列最低前景像素（footprint）生成，再高斯扩散为柔和暗区；删除 `contact_shadow.width_ratio`。<br>2) 投射阴影：按新角度语义（见 B6）从轮廓沿地面投影（高度线性映射为沿影向位移，长度=`length_ratio×主体高`），远端更虚（分档增大模糊）更淡（不透明度衰减）；删除 `cast_shadow.color`。<br>3) 输出由 alpha 图层改为**线性光衰减场** `ShadowField(atten, x, y)`（0~1）；合成时 `lin_bg *= (1 - atten)`，保 B 纹理。<br>4) 倒影作为独立 `Layer` 叠加。接口：`build_shadow_layers(...) -> ShadowLayers(attenuation: ShadowField|None, reflection: Layer|None)`。 | 任务 2、17、18、21 |
| **A7** 倒影不合物理 | 只是垂直翻转 + 线性渐隐，无透视压缩、无粗糙度模糊增长、无反光面范围 | `reflection` 新增 `squash`（0.2~1.0，默认 0.6，纵向透视压缩）、`surface_rect`（归一化 `[x0,y0,x1,y1]` 或 null，限制反光面区域）；实现：垂直翻转→纵向压缩→取可见高度 `length_ratio×主体高`→随距离渐进模糊（远端 sigma 更大）→`fade` 渐隐→`opacity`；默认关闭；空结果返回 None。 | 任务 2、17 |
| **A8** 景深/噪声分布缺失 | 只有全局 USM/clarity/高斯颗粒；无焦平面渐变；颗粒不区分亮暗 | 1) `texture` 新增 `dof_blur_px`（0~40，默认 0）、`dof_focus_y`（0~1，默认 0.25）、`dof_range`（0~1，默认 0.5）：按行到焦平面的距离平滑过渡到 `gaussian_filter(sigma=dof_blur_px/2)`，焦内保持清晰。<br>2) 颗粒改为亮度相关（暗部更明显）+ 轻微色噪，仍由 `seed` 决定可复现；`grain_size_px` 控制空间相关。单测覆盖景深方向、亮度相关颗粒、确定性。 | 任务 2、15、21 |
| **A9** RGBA 缩放/旋转未预乘 alpha | 透明区 RGB 通常是 0 或残留色，直接插值会渗入边缘产生暗边/彩边；后续去色边救不回 | `place_portrait`：先按包围盒裁前景 → 预乘 `rgb×alpha` → 缩放/旋转（premultiplied RGB 与 alpha 分离重采样，LANCZOS 后 alpha 裁剪 0~1）→ 反预乘（`rgb = premul/max(alpha, eps)`）→ 裁紧凑层。测试：透明区填绿色垃圾色、缩放后边缘像素无绿色渗入。 | 任务 7 |

---

## P1 明确的实现与规格错误

| 编号 | 问题 | 修改要求 | 落点（任务） |
|------|------|----------|--------------|
| **B1** 无色彩管理、曝光不在线性光、逐阶段硬裁剪 | 未做 ICC→sRGB；曝光/白平衡/打光在 sRGB 编码值上做；逐阶段 `np.clip` 累积剪切 | 1) `core` 新增 `srgb_to_linear`、`linear_to_srgb`、`white_balance_gains(temperature, tint)`、`clip_rgb_hue_preserved`；`load_rgba/load_rgb` 用 `PIL.ImageCms` 把带 ICC 的图转换到 sRGB（无 ICC 按 sRGB；16 位/调色板/灰度等统一转 8 位 sRGB 浮点；保留 EXIF 转正）。<br>2) 统一约定：阶段入参/出参是 sRGB 编码 float32 [0,1]；凡曝光、白平衡增益、打光、渗边、雾感、阴影与图层叠加等乘性/加性光运算，内部转线性光计算后回编码；输出用保色相限幅避免硬裁剪色相漂移。<br>3) 单测：sRGB↔linear 往返、grey+EV 期望值、嵌入 sRGB ICC 图片可读且数值不漂移。 | 任务 1、6、8、9、12、13、16、18 |
| **B2** 肤色保护逻辑错误 | `skin.protect` 默认 1.0 令肤色完全不受色温/饱和影响；肤色阶段无色温 | 1) `skin.protect` 默认改 **0.35**；`apply_color` 两层保护：先做白平衡（温度/色调）并按 `1 - 0.3×protect×mask` 混合，再做饱和/自然饱和/色相并按 `1 - 0.7×protect×mask` 混合——肤色永不屏蔽白平衡，只减弱全局调色冲击。<br>2) `skin` 新增 `temperature`（-50~50，默认 0，线性光白平衡，仅肤色区）。<br>3) 单测：默认保护下肤色仍能正常变暖；protect=1 时肤色饱和冲击明显减小但白平衡仍生效；非肤色区零改动。 | 任务 2、9、10 |
| **B3** 肤色蒙版漏检深肤色/暖光肤色且向外泄漏 | Y>0.2 漏掉深肤色；Cr>0.68 漏掉暖光肤色；高斯平滑向蓝色邻区泄漏 0.25 使非肤色区断言必挂 | 重写 `core.skin_mask`：YCbCr 用 `Cb∈[0.28,0.56]`、`Cr∈[0.50,0.74]` 且 `Cr>Cb+0.02`（不设 Y 下限）；二值开运算去噪 + 连通域剔除小于最大块 5% 的小块；软蒙版 `gaussian_filter(hard, 1.0) × hard`，**非肤色区严格为 0**。单测：常规肤色、暖光肤色 `(0.9,0.55,0.3)`、深肤色 `(0.2,0.12,0.08)` 被检出；蓝色/中性灰为 0；邻接蓝区严格不受影响。 | 任务 1、10 |
| **B4** 上下文取色时机错误、自动推断不可靠 | `color_context` 在 S1 前基于未调色 B 计算；`highlight_color` 取最亮 25% 会把蓝天当主光色 | `color_context(rgb, mask=None)` 支持 ROI/掩码；`compose_images` 流程改为 S1 背景微调 → 用 ROI 掩码（无 ROI 用局部邻域）计算 `color_context` → 后续阶段使用同一份基于调色后 B 的上下文；`light_wrap` 直接采样 B 局部而非 context 色；SKILL 要求 AI 尽量传 `--roi`，并在需要时用显式 `ambient.color` 等覆盖。 | 任务 1、18、21 |
| **B5** 质检指标方法学问题 | before/after 几何不可比；与整图 B 统计不可比；halo 依赖软 alpha 测不到硬边；skin ΔE 命名误导；分母 0 用 9.99 哨兵 | 1) `quality.compute_stats` 为唯一统计实现，`inspect_images` 导入复用。<br>2) `evaluate_match(placed_before, placed_after, background, composite_rgb, roi=None)`：调前=仅放置后的 A 图层，调后=S11 后 A 图层，同几何可比；B 统计优先 `roi`，否则取人像 bbox 外扩 25% 的局部邻域。<br>3) 比值分母 <1e-6 时返回 `None`（不告警），分子分母都 <1e-6 返回 1.0。<br>4) `halo_index` 改用 alpha≥0.5 的内带（距离场内 3px）与外带（距离场外 3px）的 Lab L* 均值差，正值亮边、负值暗边；新增 `fringe_chroma_index`（内带减外带的 Lab chroma 均值）检测彩边；阈值 `halo_index_abs_max=6`、`fringe_chroma_abs_max=10`。<br>5) `skin_delta_e` 更名 `skin_shift_delta_e`（相对原始 A 的肤色漂移）。<br>6) SKILL 与报告注明：指标/阈值仅为**参考提示**，自动迭代以看图复核为准，不机械追指标；阈值在任务 22 校准回写。 | 任务 4、5、18、21、22 |
| **B6** 角度语义不统一 | `relight/rim` 是来向，`cast_shadow` 是去向，AI 极易填反 | 全部 `*.angle_deg` 统一为**光源方位角（主光来向）**：0°=正上方、90°=右侧、-90°=左侧、180°=正下方。`cast_shadow` 内部取反：影向 `(-sin a, cos a)`（光从右来 → 影向左）。测试与 SKILL 参数表、示例统一改写。 | 任务 2、12、16、17、21 |
| **B7** 流水线顺序不合理 | 先锐化/颗粒再清边；`color_context` 早于 S1 | 固定顺序改为：S1 `background` → （计算 context）→ S2 `placement` → S3 `tone` → S4 `color` → S5 `skin` → S6 `ambient` → S7 `relight` → S8 `atmosphere` → **S9 `edges`** → **S10 `texture`** → S11 `lighting_edges` → S12 `shadows` → S13 合成 → S14 质检。compose 顺序测试、SKILL 参数总表同步。 | 任务 14、15、16、18、19、21 |
| **B8** 统计实现重复 | `inspect_images` 与 `quality` 各写一份 `compute_stats` | 任务顺序把 `quality.py` 提到 `inspect_images.py` 之前；`inspect_images` 只导入 `quality.compute_stats`，不得复制实现。 | 任务 4、5 |

---

## P2 测试卫生、验收前移与前提

| 编号 | 问题 | 修改要求 | 落点（任务） |
|------|------|----------|--------------|
| **C1** 测试预期错误/无效测试 | 任务 17 bbox 断言 `ys.min()>=60` 实算顶部约 38px 必挂；choke 公式 `alpha**(1+k)` 对 0/1 alpha 无效；light_wrap 用全不透明块当输入；halo 用无过渡带硬边却断言 >5；存在 `if False else`、`or True`、占位变量；`readouterr` 二次读取 | 逐条修正：bbox 期望按 `120×120, height_ratio=0.6, bottom_y=0.92, margin=4` 实算（主体高 72px，顶部≈38，底部≈110，x≈42~78）；choke 用距离场；light_wrap/rim 用带透明边图层与双色 B；halo 用亮环图层与中性底；删除全部死代码/永真断言/占位；每次只 `readouterr()` 一次；所有数值先手算核对。 | 任务 4、14、16、17、18、19 |
| **C2** “不得改测试语义”会锁死错误预期 | 任何测试失败都可能被当作实现问题，或诱导实现写特判凑数 | 计划全局约束增加“测试预期复核”条款：先核对预期是否算错/搭错；确属测试错误时记录理由后修正测试（保持行为语义），禁止在生产代码写特判凑测试；在任务 22 校准也按此办理。 | 全局约束、任务 22 |
| **C3** 验收与校准太晚、场景太少 | 唯一视觉验收在最后且仅 ≥2 组；缺逆光/夜景/强色偏/合影/浅景深/深肤色场景，阈值无校准 | 新增任务 22「真实素材校准与阈值回写」：用上游 `抠图skill/tests/fixtures` 的 `portrait_抠图.png` 等素材与 `landscape.png`、`group.png` 及已有照片，覆盖 ≥6 类场景（户外平光、逆光/侧逆光、室内暖光、夜景高反光地面、强色偏霓虹/黄昏、合影空位；浅景深与深肤色如素材可得）实际出预览并看图复核；记录每类指标、阈值误报/漏报，必要调整阈值或默认幅度时**先改测试**再回写并跑全量；产出校准记录。最终验收任务 23 场景矩阵 ≥6 组并引用校准结果。 | 任务 22、23 |
| **C4** 性能风险发现太晚 | 12MP、float32 全图多阶段 + 多把大 sigma 模糊 + PNG 编码只在最后测 | 新增任务 20「性能基准与热点护栏」：在 SKILL 与全局安装之前，以集成测试实际计时 4000×3000 合成+写出 ≤25s、2000×1500 ≤10s、12MP `inspect_images` ≤5s；不达标先定位热点（阴影/渗边局部裁剪、降采样后再卷积、Pillow C 级高斯、避免整图多份 float 拷贝）并回归；记录实测耗时。 | 任务 20 |
| **C5** 模型视觉能力前提未验证 | 技能依赖看图填 `scene` 与视觉复核；无视觉模型执行时会卡死或盲合 | SKILL 前置声明“需支持图片输入的模型”；无视觉时停止。校准与验收任务注明：执行模型无视觉能力时如实记录阻塞并停止，不得勾选完成、不得编造看图结论；`test_skill_docs.py` 检查包含“视觉”/“看不到图”提示。 | 任务 21、22、23 |

---

## 计划 v2 配套同步（由本清单直接派生）

- 设计文档升级为 **v1.3**（新增 §0 变更记录、`scene` 规格与门禁、修订后的阶段顺序/参数表/质检指标/AC/验证计划/风险）。
- 实施计划改为 **v2**：23 个任务（原 20 个调整 + 新增 `scene.py`、`quality.py` 前移、性能基准、真实素材校准），模块清单新增 `scripts/scene.py`、`tests/test_scene.py`、`tests/test_performance.py`。
- 阶段模块仍保持“一阶段一模块一纯函数一独立测试文件”；新增的 `scene.py` 为 S0 前置门禁模块（纯函数），`quality.py` 为 S14 只读质检。
