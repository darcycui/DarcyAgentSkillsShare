# 人像合成技能 实施计划（计划 v2，对应设计 v1.3）

> **给自动化执行者：** 必须使用子技能 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans，按任务逐步执行本计划；用复选框（`- [ ]`）跟踪步骤。
> 本计划按《计划调整清单》（`docs/superpowers/plans/2026-12-18-darcy-person-picture-composite-skill-adjustments.md`）对 v1（20 任务版）全面修订：补齐场景几何门禁、物理化光影/阴影、线性光与色彩管理、肤色蒙版、指标方法学、角度统一、阶段顺序、性能基准与真实素材校准。

**目标：** 构建一个全局 OpenCode 人像合成技能：把透明底人像 A 自然合成到场景图 B 中，具备专业 P 图参数体系、可验证的场景几何门禁、分阶段流水线（S1~S12 + S0/S13/S14）与参考性质的质检指标，原图 A/B 字节级不变。

**架构：** 纯本地 Python 图像处理，不依赖生成式模型。`scripts/core.py`：I/O、ICC→sRGB、线性光/限幅工具、颜色换算、肤色蒙版、包围盒、ColorContext、命名；`scripts/params.py`：参数与 `SceneGuide` dataclass、方案 JSON 解析/校验/限幅/序列化；`scripts/scene.py`：S0 场景几何门禁；`scripts/quality.py`：S14 只读质检（`compute_stats` 唯一实现）；`scripts/inspect_images.py`：统计分析与调参建议 CLI；`scripts/stages/`：12 个阶段模块（一阶段一纯函数一独立测试文件，只读写本阶段参数，默认参数不改输入，S2 除外）；`scripts/compose.py`：固定顺序编排、线性光合成、CLI 与 `--report`；`SKILL.md`：视觉门禁 → scene 填写 → 分析 → 预览微调 → 一轮一组调参/最多 3 轮复核 → 定稿汇报；`setup.bat` 创建技能目录内独立 `.venv`。

**技术栈：** Python 3.14.11、Pillow 13.0.0（含 `PIL.ImageCms`）、numpy 2.5.5、scipy 1.18.1、scikit-image 0.26.0、pytest 9.2.0、Windows Batch。

**设计文档：** `docs/superpowers/specs/2026-12-18-darcy-person-picture-composite-skill-design.md`（v1.3，实施前先通读）

**调整清单：** `docs/superpowers/plans/2026-12-18-darcy-person-picture-composite-skill-adjustments.md`

**说明：** 本项目目录不是 git 仓库，本计划不含 commit 步骤；所有代码任务严格执行 TDD（先写失败测试并实际运行确认红 → 再写最小实现 → 再跑绿 → 全量回归）；每个任务以“目标测试全绿 + 完整单元测试套件全绿”为完成标志。开发目录：`C:\Users\DarcyCH\Documents\OpenCode\人像合成skill`；下文相对路径均相对该目录。

## 全局约束

- Windows 10；系统 Python 3.14.11；无独立显卡，纯 CPU；运行环境装在技能目录内 `.venv`，不污染系统 Python。
- 运行依赖固定：`pillow==13.0.0`、`numpy==2.5.5`、`scipy==1.18.1`、`scikit-image==0.26.0`；开发依赖追加 `pytest==9.2.0`。
- 全本地离线，不访问网络、不上传图片；不引入 OpenCV、不引入生成式 AI 模型。
- 绝不修改、移动、删除、覆盖原图 A/B；合成前后 A/B 的 SHA-256 必须一致；输出永远是新文件。
- A 必须是含有效透明通道的 PNG（存在 alpha < 255 且不是全透明）；B 支持 `.png/.jpg/.jpeg/.webp`（不区分大小写），用 Pillow 实际解码校验；带 ICC 的图片统一用 `ImageCms` 转 sRGB（无 ICC 按 sRGB），16 位/调色板/灰度等统一转为 8 位 sRGB 浮点。
- 输出为 RGB PNG，尺寸与 B 一致（EXIF 方向已纠正）；默认输出 `<B同目录>\<B原名>_合成.png`，重名追加 `_2`、`_3`；`--force` 仅在用户明确同意时使用；输出路径绝不等于 A 或 B。
- 所有内部图像用 `numpy.float32`，RGB/RGBA 取值范围 `[0,1]`，**不就地修改入参**；面向用户的所有提示、错误、警告一律中文；stdout/stderr 使用 UTF-8。
- **色彩约定**：阶段入参/出参是 sRGB 编码 float32 `[0,1]`（与 PNG 读写一致）；曝光、白平衡增益、重打光、渗边、雾感、阴影衰减与图层叠加等乘性/加性光运算，内部用 `core.srgb_to_linear` 转线性光计算后 `core.linear_to_srgb` 回编码；输出限幅用 `core.clip_rgb_hue_preserved`（避免逐通道硬裁剪造成色相漂移）。
- **角度约定（全局统一）**：`relight.angle_deg`、`rim_light.angle_deg`、`cast_shadow.angle_deg` 一律是**光源方位角（主光来向）**：0°=正上方、90°=右侧、-90°=左侧、180°=正下方；`cast_shadow` 内部把影向取反（影向 = `(-sin a, cos a)`）。
- **分阶段流水线强制**：S1~S12 每个阶段一个模块文件、一个纯函数、一个独立测试文件；只读写本阶段参数；除 S2 几何放置外，阶段在默认参数（全 0 或关闭）下必须原样返回输入（误差 ≤ 1e-6）；禁止跨阶段共享可变状态；`compose.py` 按设计文档 10.2 固定顺序调用。
- **固定顺序（计划 v2）**：S1 `background` → 计算 `color_context`（基于 S1 后的 B1 与 ROI 掩码）→ S2 `placement` → S3 `tone` → S4 `color` → S5 `skin` → S6 `ambient` → S7 `relight` → S8 `atmosphere` → S9 `edges` → S10 `texture` → S11 `lighting_edges` → S12 `shadows` → S13 合成 → S14 `quality`。**边缘清理 S9 必须在质感 S10（锐化/颗粒）之前**。
- `clarity`、`dof_*`、`grain_*`、`sharpness` 字段位于 JSON 的 `portrait_adjust` 中，但由 S10 质感阶段执行；边缘组 `edge.*` 默认值全为 0（无操作）。
- **严格 TDD + 测试预期复核**：未亲眼看到测试按预期失败不得进入实现；禁止先写实现后补测试；每个任务保留“红 → 绿”运行输出证据。所有测试期望值必须先手算核对；测试失败先复核预期是否算错/搭错，确属测试错误时记录理由后修正测试（保持行为语义），**禁止在生产代码写特判凑测试**。
- 单元测试命令：`& ".venv\Scripts\python.exe" -m pytest -m "not integration" -v`；集成/性能测试：`-m integration -v`；全量：`-v`。

## 重点复查

1. **场景几何门禁**：`scene` 必填；`ground` 必须有 `horizon_y` 且 `bottom_y > horizon_y + 0.03`；`occlusion_clear` 必须 true；`scale_reference` 推导的 `height_ratio` 偏差 >25% 拒绝；`surface=none` 禁开阴影/倒影；缺失/不通过必须中文报错且无输出（任务 2、3、18、19）。
2. **预乘 alpha 放置**：透明区垃圾色绝不渗入缩放/旋转后的边缘（任务 7 测试）。
3. **线性光与色彩管理**：`srgb_to_linear`/`linear_to_srgb` 往返、带 sRGB ICC 的图不漂移、灰色 +EV 期望值、白平衡增益方向（任务 1、6、8、9、12、13、16 测试）。
4. **肤色蒙版与肤色保护**：常规/暖光/深肤色均检出，非肤色区严格为 0；`skin.protect` 默认 0.35 分档保护（白平衡不被屏蔽）（任务 1、9、10 测试）。
5. **物理化光影**：重打光保留形体的低强度线性 dodge/burn；渗边在双色 B 上左右呈现不同颜色且中心不变；轮廓光只在朝光侧加光；雾感渐变；接触阴影由 footprint 生成、投射阴影方向与光源来向相反且远端更淡、合成用乘法衰减保 B 纹理、倒影压缩+渐进模糊+`surface_rect`（任务 12、13、16、17、18 测试）。
6. **质检指标方法学**：调前=仅放置后的 A 图层，调后=S11 后 A 图层；B 用 ROI/局部邻域；0 分母返回 None/1.0；`halo_index` 对亮环为正、暗环为负；`fringe_chroma_index` 对彩环为正；`skin_shift_delta_e` 命名一致（任务 4、18 测试）。
7. **原图保护与输出安全**：A/B SHA-256 不变；输出永不等于输入；重名自动 `_2`；`--force` 才覆盖；失败不留 `.tmp`；中文/空格路径可用（任务 1、19 测试）。
8. **性能前置**：4000×3000 ≤ 25 秒、2000×1500 ≤ 10 秒（含 PNG 写出）、12MP `inspect_images` ≤ 5 秒，在任务 20 实测；不达标先优化并回归。

## 文件结构（职责划分）

```text
人像合成skill/
├── SKILL.md                       # 任务 21
├── requirements.txt               # 任务 1
├── requirements-dev.txt           # 任务 1
├── pytest.ini                     # 任务 1
├── setup.bat                      # 任务 21
├── scripts/
│   ├── __init__.py                # 任务 1
│   ├── core.py                    # 任务 1：I/O、ICC→sRGB、线性光、限幅、颜色、肤色蒙版、包围盒、Layer/ColorContext、命名
│   ├── params.py                  # 任务 2：参数 dataclass、SceneGuide、plan 解析/校验/限幅/序列化
│   ├── scene.py                   # 任务 3：S0 场景几何门禁
│   ├── quality.py                 # 任务 4：S14 只读质检指标（compute_stats 唯一来源）
│   ├── inspect_images.py          # 任务 5：统计分析与调参建议 CLI（复用 quality.compute_stats）
│   ├── compose.py                 # 任务 18/19：分阶段编排、线性光合成、CLI、报告
│   └── stages/                    # 任务 6~17：12 个阶段模块
│       ├── __init__.py
│       ├── background.py  placement.py  tone.py  color.py  skin.py  ambient.py
│       ├── relight.py  atmosphere.py  edges.py  texture.py  lighting_edges.py  shadows.py
├── tests/
│   ├── __init__.py  helpers.py  test_core.py  test_params.py  test_scene.py
│   ├── test_quality.py  test_inspect_images.py  test_compose.py  test_compose_cli.py
│   ├── test_performance.py  test_integration.py  test_skill_docs.py
│   └── stages/            # 12 个阶段测试文件（与阶段模块一一对应；任务 6 新建 __init__.py）
└── docs/
    ├── superpowers/specs/…design.md（v1.3）
    ├── superpowers/plans/…（本文档）与 …-adjustments.md（调整清单）
    └── verification/2026-12-18-…-calibration.md（任务 22）、…-verification.md（任务 23）
```

---

### 任务 1：项目骨架、依赖环境与共享核心 `scripts/core.py`

**文件：**
- 新建：`requirements.txt`、`requirements-dev.txt`、`pytest.ini`、`scripts/__init__.py`、`scripts/stages/__init__.py`、`tests/__init__.py`、`tests/helpers.py`
- 新建：`scripts/core.py`
- 新建：`tests/test_core.py`

**接口（供后续所有任务使用）：**
- 常量：`SUPPORTED_BG_EXTS = frozenset({".png", ".jpg", ".jpeg", ".webp"})`
- 异常：`class UserError(Exception)`（面向用户的中文错误基类）
- `sha256_file(path: Path) -> str`
- `load_rgba(path: Path) -> np.ndarray`：任意可解码图片 → RGBA float32（0~1），EXIF 转正，ICC 转 sRGB
- `load_rgb(path: Path) -> np.ndarray`：任意可解码图片 → RGB float32（0~1），EXIF 转正，ICC 转 sRGB
- `validate_portrait_file(path: Path) -> np.ndarray`：扩展名须 `.png`；可解码；alpha 既非全 1 也非全 0；否则抛 `UserError`（消息含“透明背景”或“全透明”或“无法读取”）
- `validate_background_file(path: Path) -> np.ndarray`：校验扩展名/存在/可解码，返回 RGB float32
- `save_png_atomic(rgb: np.ndarray, output_path: Path) -> None`：float32→uint8（四舍五入）PNG，先写同目录 `*.tmp` 再 `os.replace`，失败清理临时文件
- `build_output_path(background_path: Path, output: Path | None, force: bool) -> Path`：未给 `output` 时默认同目录 `<stem>_合成.png`，重名 `_2`、`_3`；`force=True` 覆盖已存在输出
- `parse_hex_color(value: str) -> tuple[float, float, float]`（仅 `#RRGGBB`，非法抛 `UserError`，消息含“颜色”）；`rgb_to_hex(rgb) -> str`
- `srgb_to_linear(x: np.ndarray) -> np.ndarray`、`linear_to_srgb(x: np.ndarray) -> np.ndarray`：sRGB 传递函数（分段公式），float32，保留形状
- `white_balance_gains(temperature: float, tint: float) -> tuple[float, float, float]`：线性光 R/G/B 增益，`gr = 2**(temperature/150)`、`gb = 2**(-temperature/150)`、`gg = 2**(-tint/200)`
- `clip_rgb_hue_preserved(rgb: np.ndarray) -> np.ndarray`：负值截 0；若最大通道 >1，则三通道同除最大值（保色相）
- `rgb_to_lab(rgb: np.ndarray) -> np.ndarray`、`lab_to_rgb(lab: np.ndarray) -> np.ndarray`：float32 0~1 ↔ CIELAB（`skimage.color`，输入先 `np.clip`）
- `skin_mask(rgb: np.ndarray) -> np.ndarray`：返回 (H,W) float32 0~1 肤色软蒙版。`rgb2ycbcr` 后 `Cb∈[0.28,0.56]`、`Cr∈[0.50,0.74]` 且 `Cr > Cb + 0.02`（不设 Y 下限）得二值 `hard`；`binary_opening` 3×3 去噪；连通域剔除面积 < 最大块 5% 的小块；`soft = gaussian_filter(hard.astype(float32), sigma=1.0)`；返回 `soft * hard`（非肤色区严格为 0）
- `bbox_from_alpha(alpha: np.ndarray) -> tuple[int, int, int, int] | None`：`alpha ≥ 128/255`，剔除面积 < 最大连通块 1% 的离群块，返回 `(x0, y0, x1, y1)`（右下开区间），无前景返回 `None`
- 数据类：`@dataclass(frozen=True) class ColorContext: highlight_color: tuple[float,float,float]; shadow_color: tuple[float,float,float]; dominant_color: tuple[float,float,float]`
- `color_context(rgb: np.ndarray, mask: np.ndarray | None = None) -> ColorContext`：参与像素 = `mask` 为真（bool，须与 rgb 同形）或全图；按亮度（`0.2126R+0.7152G+0.0722B`）排序，亮部平均色取最高 25%（至少 1 像素）、暗部平均色取最低 25%、主色调取参与像素均值；无参与像素返回全 0
- 数据类：`@dataclass(frozen=True) class Layer: rgba: np.ndarray; x: int; y: int`（画布偏移，可为负）；`@dataclass(frozen=True) class ShadowField: atten: np.ndarray; x: int; y: int`（`atten` 为 float32 `(h,w)`，值 0~1，线性光乘法衰减场，画布偏移可为负）；`@dataclass(frozen=True) class ShadowLayers: attenuation: ShadowField | None; reflection: Layer | None`

- [ ] **步骤 1：建立开发环境（非 TDD 前置步骤）**

在开发目录 `C:\Users\DarcyCH\Documents\OpenCode\人像合成skill` 下：

```powershell
python -m venv .venv
& ".venv\Scripts\python.exe" -m pip install --upgrade pip
& ".venv\Scripts\python.exe" -m pip install -r requirements.txt -r requirements-dev.txt
```

先创建文件：

`requirements.txt`：

```text
pillow==13.0.0
numpy==2.5.5
scipy==1.18.1
scikit-image==0.26.0
```

`requirements-dev.txt`：

```text
-r requirements.txt
pytest==9.2.0
```

`pytest.ini`：

```ini
[pytest]
testpaths = tests
pythonpath = .
markers =
    integration: 集成、性能与端到端验收测试（真实依赖、计时或素材）
```

`scripts/__init__.py`、`scripts/stages/__init__.py`、`tests/__init__.py` 为空文件。`tests/helpers.py`：

```python
import numpy as np


def solid_rgb(width: int, height: int, rgb: tuple[float, float, float]) -> np.ndarray:
    arr = np.empty((height, width, 3), dtype=np.float32)
    arr[:] = rgb
    return arr


def solid_rgba(width: int, height: int, rgb: tuple[float, float, float], alpha: float = 1.0) -> np.ndarray:
    arr = np.empty((height, width, 4), dtype=np.float32)
    arr[..., :3] = rgb
    arr[..., 3] = alpha
    return arr


def person_rgba(width: int = 32, height: int = 64, rgb: tuple[float, float, float] = (0.8, 0.55, 0.45), margin: int = 4) -> np.ndarray:
    """透明底中间站一个矩形人形色块（RGBA float32）。"""
    arr = np.zeros((height + 2 * margin, width + 2 * margin, 4), dtype=np.float32)
    arr[margin:margin + height, margin:margin + width, :3] = rgb
    arr[margin:margin + height, margin:margin + width, 3] = 1.0
    return arr
```

- [ ] **步骤 2：写失败测试 `tests/test_core.py`**

```python
import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageCms

from scripts.core import (
    ColorContext, Layer, UserError, bbox_from_alpha, build_output_path, clip_rgb_hue_preserved,
    color_context, lab_to_rgb, linear_to_srgb, load_rgb, parse_hex_color, rgb_to_lab, rgb_to_hex,
    save_png_atomic, sha256_file, skin_mask, srgb_to_linear, validate_background_file,
    validate_portrait_file, white_balance_gains,
)
from tests.helpers import person_rgba, solid_rgb, solid_rgba


def _save_rgb_with_srgb_icc(arr: np.ndarray, path: Path) -> None:
    img = Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGB")
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    img.save(path, icc_profile=icc)


def test_validate_portrait_rejects_opaque_png(tmp_path: Path) -> None:
    path = tmp_path / "不透明.png"
    Image.new("RGB", (16, 16), "white").save(path)
    with pytest.raises(UserError, match="透明背景"):
        validate_portrait_file(path)


def test_validate_portrait_rejects_fully_transparent_png(tmp_path: Path) -> None:
    path = tmp_path / "全透明.png"
    Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(path)
    with pytest.raises(UserError, match="全透明"):
        validate_portrait_file(path)


def test_validate_portrait_accepts_transparent_png(tmp_path: Path) -> None:
    path = tmp_path / "人像 图.png"
    rgba = person_rgba()
    Image.fromarray(np.clip(rgba * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(path)
    arr = validate_portrait_file(path)
    assert arr.dtype == np.float32 and arr.shape == rgba.shape
    assert arr[..., 3].min() == 0.0 and arr[..., 3].max() == 1.0


def test_validate_background_rejects_corrupt_file(tmp_path: Path) -> None:
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"not an image")
    with pytest.raises(UserError, match="无法读取"):
        validate_background_file(path)


def test_load_rgb_with_srgb_icc_keeps_values(tmp_path: Path) -> None:
    arr = np.linspace(0.05, 0.95, 12, dtype=np.float32).reshape(2, 2, 3)
    path = tmp_path / "icc.png"
    _save_rgb_with_srgb_icc(arr, path)
    out = load_rgb(path)
    assert out.shape == (2, 2, 3) and out.dtype == np.float32
    assert np.allclose(out, arr, atol=1.0 / 255 + 1e-3)


def test_srgb_linear_roundtrip_and_known_values() -> None:
    x = np.array([0.0, 0.05, 0.2, 0.5, 0.8, 1.0], dtype=np.float32)
    assert np.allclose(linear_to_srgb(srgb_to_linear(x)), x, atol=1e-4)
    assert srgb_to_linear(np.array([0.0, 1.0], dtype=np.float32)) == pytest.approx([0.0, 1.0], abs=1e-6)
    assert srgb_to_linear(np.array([0.5], dtype=np.float32))[0] == pytest.approx(0.2140, abs=0.001)
    assert linear_to_srgb(np.array([0.2140], dtype=np.float32))[0] == pytest.approx(0.5, abs=0.001)


def test_white_balance_gains_direction() -> None:
    warm = white_balance_gains(60.0, 0.0)
    cool = white_balance_gains(-60.0, 0.0)
    magenta = white_balance_gains(0.0, 60.0)
    assert warm[0] > 1.0 > warm[2]
    assert cool[0] < 1.0 < cool[2]
    assert magenta[1] < 1.0


def test_clip_rgb_hue_preserved_scales_channels_together() -> None:
    out = clip_rgb_hue_preserved(np.array([[[1.5, 0.75, 0.3], [-0.2, 0.5, 0.5]]], dtype=np.float32))
    assert np.allclose(out[0, 0], (1.0, 0.5, 0.2), atol=1e-6)
    assert np.allclose(out[0, 1], (0.0, 0.5, 0.5), atol=1e-6)


def test_parse_hex_color_and_reject_bad_value() -> None:
    assert parse_hex_color("#FF8000") == pytest.approx((1.0, 128 / 255, 0.0))
    assert rgb_to_hex((1.0, 0.5, 0.0)) == "#FF8000"
    with pytest.raises(UserError, match="颜色"):
        parse_hex_color("FF8000")


def test_lab_roundtrip_is_stable() -> None:
    rgb = np.array([[[0.2, 0.5, 0.8], [0.8, 0.6, 0.5]]], dtype=np.float32)
    assert np.allclose(lab_to_rgb(rgb_to_lab(rgb)), rgb, atol=1e-3)


def test_skin_mask_detects_regular_warm_and_deep_skin_and_rejects_blue_grey() -> None:
    colors = [(0.80, 0.58, 0.47), (0.9, 0.55, 0.3), (0.2, 0.12, 0.08), (0.1, 0.2, 0.8), (0.5, 0.5, 0.5)]
    img = np.zeros((16, 16 * len(colors), 3), dtype=np.float32)
    for i, c in enumerate(colors):
        img[:, i * 16:(i + 1) * 16] = c
    mask = skin_mask(img)
    for i in range(3):
        assert mask[:, i * 16 + 4:i * 16 + 12].mean() > 0.6, colors[i]
    assert float(mask[:, 48:].max()) == 0.0


def test_skin_mask_does_not_bleed_into_adjacent_blue() -> None:
    img = np.zeros((8, 16, 3), dtype=np.float32)
    img[:, :8] = (0.80, 0.58, 0.47)
    img[:, 8:] = (0.10, 0.20, 0.80)
    mask = skin_mask(img)
    assert mask[:, :8].mean() > 0.6
    assert float(mask[:, 8:].max()) == 0.0


def test_bbox_ignores_faint_residue_and_tiny_islands() -> None:
    alpha = np.zeros((100, 120), dtype=np.float32)
    alpha[30:70, 40:80] = 1.0
    alpha[90, 110] = 0.02
    alpha[5:7, 5:7] = 1.0
    assert bbox_from_alpha(alpha) == (40, 30, 80, 70)
    assert bbox_from_alpha(np.zeros((10, 10), dtype=np.float32)) is None


def test_color_context_distinguishes_highlight_and_shadow_and_honors_mask() -> None:
    img = np.zeros((10, 10, 3), dtype=np.float32)
    img[:5] = (0.9, 0.8, 0.7)
    img[5:] = (0.1, 0.15, 0.3)
    ctx = color_context(img)
    assert isinstance(ctx, ColorContext)
    assert ctx.highlight_color[0] > ctx.highlight_color[2] + 0.1
    assert ctx.shadow_color[2] > ctx.shadow_color[0] + 0.1
    mask = np.zeros((10, 10), dtype=bool)
    mask[:, :5] = True
    img2 = img.copy()
    img2[:, :5] = (0.9, 0.8, 0.7)
    img2[:, 5:] = (0.1, 0.15, 0.3)
    ctx2 = color_context(img2, mask=mask)
    assert ctx2.dominant_color == pytest.approx((0.9, 0.8, 0.7), abs=1e-5)


def test_build_output_path_appends_sequence(tmp_path: Path) -> None:
    bg = tmp_path / "风景 图.jpg"
    Image.new("RGB", (8, 8), "white").save(bg)
    first = build_output_path(bg, None, False)
    assert first == tmp_path / "风景 图_合成.png"
    first.write_bytes(b"x")
    assert build_output_path(bg, None, False) == tmp_path / "风景 图_合成_2.png"
    assert build_output_path(bg, None, True) == first


def test_save_png_atomic_and_sha256(tmp_path: Path) -> None:
    out = tmp_path / "子目录" / "结果.png"
    save_png_atomic(solid_rgb(4, 4, (0.2, 0.4, 0.6)), out)
    assert out.exists() and not out.with_name(out.name + ".tmp").exists()
    loaded = load_rgb(out)
    assert loaded.shape == (4, 4, 3) and np.allclose(loaded, (0.2, 0.4, 0.6), atol=1 / 255 + 1e-3)
    digest = sha256_file(out)
    assert len(digest) == 64 and digest == sha256_file(out)
```

- [ ] **步骤 3：运行确认失败（红）**

运行：`& ".venv\Scripts\python.exe" -m pytest tests/test_core.py -v`
预期：collection error / `ModuleNotFoundError: No module named 'scripts.core'`。

- [ ] **步骤 4：实现 `scripts/core.py`（最小实现）**

要点：
- 解码：`Image.open` → `ImageOps.exif_transpose`。带 `icc_profile` 时用 `ImageCms.profileToProfile(..., ImageCms.createProfile("sRGB"), outputMode=...)` 转 sRGB；RGBA 图先拆出 alpha，仅对 RGB 部分做 ICC 转换再合并；无 ICC 视为 sRGB；ICC 转换失败抛 `UserError("无法读取图片: ICC 色彩配置转换失败")`。16 位（`I;16*`/`I`）先按 65535 归一化再转 8 位；`P`/`LA`/`CMYK` 等用 `convert` 转 `RGB`/`RGBA`；解码异常统一 `UserError("无法读取图片: ...")`。
- 保存：`np.clip(rgb * 255 + 0.5, 0, 255).astype(np.uint8)` → `Image.fromarray(..., "RGB").save(tmp, format="PNG")` → `os.replace`；`except` 时 `unlink(missing_ok=True)`；写出前 `output_path.parent.mkdir(parents=True, exist_ok=True)`（测试会写到尚不存在的子目录）。
- `srgb_to_linear`/`linear_to_srgb` 按 sRGB 分段公式（`<=0.04045` 线性段，否则 `((x+0.055)/1.055)**2.4`；逆向 `<=0.0031308` 乘 12.92，否则 `1.055*x**(1/2.4)-0.055`），输入先 clip 0~1，返回 float32。
- `skin_mask` 用 `skimage.color.rgb2ycbcr` 与 `scipy.ndimage`（`binary_opening`、`label`、`gaussian_filter`）；`hard` 保持 bool，最终 `soft * hard` 保证非肤色严格为 0。
- `bbox_from_alpha` 用 `scipy.ndimage.label`（4 邻域即可）统计连通块，保留 `size >= 0.01 * max_size`（且 alpha ≥ 128/255）的块；无像素返回 `None`。
- `color_context` 用 `np.argsort` 取参与像素的前/后 25%（数量 `max(1, n // 4)`）；`mask` 为 None 时全部参与。
- `build_output_path` 与上游 `remove_bg.py` 同模式循环直到不存在或 `force`。

- [ ] **步骤 5：运行确认通过（绿）并全量回归**

运行：`& ".venv\Scripts\python.exe" -m pytest tests/test_core.py -v` 全 PASS；再跑 `& ".venv\Scripts\python.exe" -m pytest -m "not integration" -v` 全绿。记录通过数量（本任务后共 16 个测试通过）。

---

---

### 任务 2：`scripts/params.py` 参数模型、方案 JSON 解析/限幅/序列化、`scene` 数据模型

**文件：**
- 新建：`scripts/params.py`
- 新建：`tests/test_params.py`

**接口：**
- `PlanError(UserError)`。
- 冻结 dataclass（字段顺序与默认值必须与设计 10.3/11.2 完全一致）：
  - `ScaleReference(head_y: float, feet_y: float, relative_height: float = 1.0)`
  - `SceneGuide(surface: str, horizon_y: float | None = None, occlusion_clear: bool = False, scale_reference: ScaleReference | None = None)`（`surface ∈ {"ground","wall","none"}`）
  - `Placement(center_x=0.5, bottom_y=0.92, height_ratio=0.6, flip_horizontal=False, rotate_deg=0.0)`
  - `PortraitAdjust(exposure_ev=0.0, contrast=0.0, highlights=0.0, shadows=0.0, whites=0.0, blacks=0.0, gamma=1.0, clarity=0.0, temperature=0.0, tint=0.0, saturation=0.0, vibrance=0.0, hue_shift=0.0, sharpness=0.0, grain_strength=0.0, grain_size_px=1.5, dof_blur_px=0.0, dof_focus_y=0.25, dof_range=0.5)`
  - `SkinAdjust(protect=0.35, temperature=0.0, hue_shift=0.0, saturation=0.0, luminance=0.0)`
  - `AmbientAdjust(strength=0.0, color=None, shadows_strength=0.0, shadows_color=None)`（color 为 `tuple[float,float,float] | None`）
  - `RelightAdjust(enabled=False, angle_deg=0.0, strength=0.0)`
  - `LightWrapAdjust(enabled=False, strength=0.2, width_px=16.0)`
  - `AtmosphereAdjust(strength=0.0, color=None, gradient=0.0)`
  - `EdgeAdjust(feather_px=0.0, choke_px=0.0, decontaminate=0.0, matte_cleanup=0.0)`
  - `ContactShadowAdjust(enabled=False, opacity=0.45, blur_px=18.0, offset_y_px=4.0)`（**无** `width_ratio`）
  - `CastShadowAdjust(enabled=False, angle_deg=0.0, length_ratio=0.8, opacity=0.35, blur_px=20.0)`（**无** `color`）
  - `ReflectionAdjust(enabled=False, opacity=0.25, length_ratio=0.35, blur_px=6.0, fade=0.85, squash=0.6, surface_rect=None)`（`surface_rect` 为 `tuple[float,float,float,float] | None`）
  - `RimLightAdjust(enabled=False, strength=0.3, angle_deg=0.0, width_px=12.0, color=None)`
  - `BackgroundGrade(exposure_ev=0.0, contrast=0.0, saturation=0.0, temperature=0.0)`
  - `ComposePlan(placement=..., portrait_adjust=..., skin=..., ambient=..., relight=..., light_wrap=..., atmosphere=..., edge=..., contact_shadow=..., cast_shadow=..., reflection=..., rim_light=..., background_grade=..., scene: SceneGuide | None = None, notes: str = "")`
  - `DEFAULT_PLAN = ComposePlan()`（`DEFAULT_PLAN.scene is None`）
- `parse_plan(data: object) -> tuple[ComposePlan, list[str]]`：返回 `(plan, warnings)`；`warnings` 为中文限幅提示。缺省字段取默认值；**缺 `scene` 合法解析为 `scene=None`**（由 `scene.check_scene` 拒绝）；空字典 `{}` 得到 `DEFAULT_PLAN`。
- `plan_to_dict(plan: ComposePlan) -> dict`：完整序列化（含 `"version": 1`、`scene`），颜色字段转 `"#RRGGBB"` 或 `None`，`surface_rect` 转列表。
- `load_plan(path: Path) -> tuple[ComposePlan, list[str]]`：UTF-8 读取并 `json.loads`；非法 JSON/非对象抛 `PlanError`，消息含“JSON”。

**解析/校验规则（实现要点）：**
- 严格类型：数值必须是 `int/float` 且**不是 `bool`**；布尔必须是 `bool`；根/各段必须是 `dict`；未知字段（顶层或任意子段）抛 `PlanError("未知字段: ...")`；`version` 仅允许 `1`（缺省按 1）。
- `<path> 类型错误: 必须是数字/布尔/字符串/对象` 统一中文消息；错误消息必须含字段路径。
- 数值越界：自动 `clip` 到范围并追加中文 warning（含字段路径与最终值）。范围表：
  - `placement`: center_x 0~1、bottom_y 0~1、height_ratio 0.05~1.5、rotate_deg -10~10。
  - `portrait_adjust`: exposure_ev -2~2、contrast/highlights/shadows/whites/blacks/clarity/saturation/vibrance/sharpness -1~1、gamma 0.5~2.0、temperature/tint -100~100、hue_shift -30~30、grain_strength 0~1、grain_size_px 1~4、dof_blur_px 0~40、dof_focus_y 0~1、dof_range 0~1。
  - `skin`: protect 0~1、temperature -50~50、hue_shift -15~15、saturation -0.5~0.5、luminance -0.3~0.3。
  - `ambient`: strength/shadows_strength 0~1。
  - `relight`: angle_deg -180~180、strength 0~1。
  - `light_wrap`: strength 0~1、width_px 1~60。
  - `atmosphere`: strength 0~1、gradient -1~1。
  - `edge`: feather_px 0~30、choke_px 0~20、decontaminate 0~1、matte_cleanup 0~1。
  - `contact_shadow`: opacity 0~1、blur_px 0~100、offset_y_px -50~50。
  - `cast_shadow`: angle_deg -180~180、length_ratio 0~2、opacity 0~1、blur_px 0~100。
  - `reflection`: opacity 0~1、length_ratio 0~1、blur_px 0~50、fade 0~1、squash 0.2~1.0。
  - `rim_light`: strength 0~1、angle_deg -180~180、width_px 1~60。
  - `background_grade`: exposure_ev -0.3~0.3、contrast/saturation -0.3~0.3、temperature -30~30。
  - `scene.horizon_y` 非 null 时 0~1；`scene.scale_reference.head_y/feet_y` 0~1（必填）；`relative_height` 0.5~1.5（默认 1.0）；`feet_y <= head_y` 抛 `PlanError("scene.scale_reference 需满足 feet_y > head_y")`。
- `scene`：必须是对象或缺失/null（null 解析为 `None`）；`surface` 缺失或不是 `ground/wall/none` 抛 `PlanError`（消息含 `scene.surface`）；`horizon_y` 可为 null/缺省（`ground` 缺地平线允许解析，由门禁拒绝）；`occlusion_clear` 缺省为 `False`，非布尔抛错。
- 颜色字段（`ambient.color/shadows_color`、`atmosphere.color`、`rim_light.color`）：`None` 或 `#RRGGBB` 字符串，用 `core.parse_hex_color`，非法抛 `PlanError` 且消息含“颜色”。
- `reflection.surface_rect`：`None` 或长度 4 的数字序列，且 `0<=x0<x1<=1`、`0<=y0<y1<=1`；否则 `PlanError`（消息含 `surface_rect`）。
- `notes` 必须字符串；`background_grade` 为独立段，大小写/键名与设计一致。

- [ ] **步骤 1：写失败测试 `tests/test_params.py`**

```python
from pathlib import Path

import pytest

from scripts.params import (
    ComposePlan, DEFAULT_PLAN, PlanError, load_plan, parse_plan, plan_to_dict,
)


def test_default_plan_values_match_design() -> None:
    plan = DEFAULT_PLAN
    assert plan.scene is None
    assert plan.skin.protect == pytest.approx(0.35)
    assert plan.reflection.squash == pytest.approx(0.6)
    assert plan.portrait_adjust.dof_focus_y == pytest.approx(0.25)
    assert plan.portrait_adjust.dof_range == pytest.approx(0.5)
    assert plan.light_wrap.strength == pytest.approx(0.2)
    assert plan.rim_light.strength == pytest.approx(0.3)
    assert plan.relight.enabled is False and plan.relight.strength == 0.0
    assert plan.contact_shadow.enabled is False
    assert not hasattr(plan.contact_shadow, "width_ratio")
    assert not hasattr(plan.cast_shadow, "color")
    assert not hasattr(plan.light_wrap, "color")


def test_parse_empty_plan_is_defaults_without_scene() -> None:
    plan, warnings = parse_plan({})
    assert plan == DEFAULT_PLAN and plan.scene is None and warnings == []


def test_parse_full_scene_and_roundtrip() -> None:
    data = {
        "version": 1,
        "scene": {
            "surface": "ground", "horizon_y": 0.45, "occlusion_clear": True,
            "scale_reference": {"head_y": 0.2, "feet_y": 0.8, "relative_height": 1.1},
        },
        "placement": {"center_x": 0.3, "bottom_y": 0.9, "height_ratio": 0.55, "rotate_deg": -2.0},
        "skin": {"protect": 0.5, "temperature": 10.0},
        "ambient": {"strength": 0.2, "color": "#112233", "shadows_strength": 0.1},
        "reflection": {"enabled": True, "squash": 0.5, "surface_rect": [0.1, 0.6, 0.9, 1.0]},
        "atmosphere": {"strength": 0.3, "gradient": -0.4},
        "contact_shadow": {"enabled": True, "opacity": 0.4},
        "notes": "台阶前",
    }
    plan, warnings = parse_plan(data)
    assert warnings == []
    scene = plan.scene
    assert scene is not None and scene.surface == "ground" and scene.horizon_y == pytest.approx(0.45)
    assert scene.occlusion_clear is True and scene.scale_reference is not None
    assert scene.scale_reference.relative_height == pytest.approx(1.1)
    assert plan.placement.rotate_deg == pytest.approx(-2.0)
    assert plan.skin.protect == pytest.approx(0.5)
    assert plan.ambient.color == pytest.approx((0x11 / 255, 0x22 / 255, 0x33 / 255))
    assert plan.reflection.surface_rect == pytest.approx((0.1, 0.6, 0.9, 1.0))
    assert plan.atmosphere.gradient == pytest.approx(-0.4)
    dump = plan_to_dict(plan)
    assert dump["version"] == 1 and dump["scene"]["surface"] == "ground"
    assert dump["ambient"]["color"] == "#112233"
    assert dump["reflection"]["surface_rect"] == pytest.approx([0.1, 0.6, 0.9, 1.0])
    assert dump["skin"]["protect"] == pytest.approx(0.5)
    plan2, warnings2 = parse_plan(dump)
    assert warnings2 == [] and plan2 == plan


def test_parse_clamps_out_of_range_with_chinese_warnings() -> None:
    data = {
        "placement": {"rotate_deg": 45},
        "portrait_adjust": {"exposure_ev": 9, "gamma": 0.1, "hue_shift": 100},
        "skin": {"protect": 2},
        "reflection": {"squash": 5},
        "atmosphere": {"gradient": -9},
    }
    plan, warnings = parse_plan(data)
    assert plan.placement.rotate_deg == pytest.approx(10.0)
    assert plan.portrait_adjust.exposure_ev == pytest.approx(2.0)
    assert plan.portrait_adjust.gamma == pytest.approx(0.5)
    assert plan.portrait_adjust.hue_shift == pytest.approx(30.0)
    assert plan.skin.protect == pytest.approx(1.0)
    assert plan.reflection.squash == pytest.approx(1.0)
    assert plan.atmosphere.gradient == pytest.approx(-1.0)
    assert len(warnings) >= 6
    assert all("限制" in w for w in warnings)


@pytest.mark.parametrize("data, keyword", [
    ({"foo": 1}, "未知"),
    ({"portrait_adjust": {"bar": 1}}, "未知"),
    ({"portrait_adjust": {"exposure_ev": True}}, "类型"),
    ({"contact_shadow": {"enabled": 1}}, "类型"),
    ({"scene": {"surface": "ceiling", "occlusion_clear": True}}, "scene.surface"),
    ({"scene": {"surface": "wall", "occlusion_clear": "yes"}}, "类型"),
    ({"ambient": {"color": "#GG0000"}}, "颜色"),
    ({"reflection": {"surface_rect": [0.5, 0.0, 0.4, 1.0]}}, "surface_rect"),
    ({"reflection": {"surface_rect": [0.1, 0.2, 0.3]}}, "surface_rect"),
    ({"reflection": {"surface_rect": [0.1, 0.2, 0.3, "x"]}}, "surface_rect"),
    ({"scene": {"surface": "ground", "scale_reference": {"head_y": 0.8, "feet_y": 0.2}}}, "scale_reference"),
    ({"version": 2}, "版本"),
])
def test_parse_rejects_invalid_values(data: object, keyword: str) -> None:
    with pytest.raises(PlanError, match=keyword):
        parse_plan(data)


def test_parse_ground_without_horizon_and_missing_occlusion_are_kept_for_gate() -> None:
    plan, warnings = parse_plan({"scene": {"surface": "ground"}})
    assert warnings == []
    assert plan.scene is not None
    assert plan.scene.horizon_y is None
    assert plan.scene.occlusion_clear is False


def test_parse_horizon_and_scene_numeric_clamp() -> None:
    plan, warnings = parse_plan({"scene": {"surface": "ground", "horizon_y": 3, "occlusion_clear": True}})
    assert plan.scene is not None and plan.scene.horizon_y == pytest.approx(1.0)
    assert any("horizon_y" in w for w in warnings)


def test_load_plan_bad_json_raises_plan_error(tmp_path: Path) -> None:
    bad = tmp_path / "坏方案.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(PlanError, match="JSON"):
        load_plan(bad)
    arr = tmp_path / "数组.json"
    arr.write_text("[]", encoding="utf-8")
    with pytest.raises(PlanError, match="JSON"):
        load_plan(arr)
```

- [ ] **步骤 2：运行确认失败（红）**

运行：`& ".venv\Scripts\python.exe" -m pytest tests/test_params.py -v`；预期 collection error（`No module named 'scripts.params'`）。

- [ ] **步骤 3：实现 `scripts/params.py`（最小实现）**

按上述接口与规则实现：用模块级 `_FIELDS` 表驱动各段解析（段名 → `(dataclass, {字段: (kind, lo, hi)})`，kind ∈ `num/bool/color/rect/str`），不要逐字段复制粘贴；`_as_num` 显式 `not isinstance(v, bool)`；越界 warning 形如 `f"参数 {path} 超出范围 [{lo}, {hi}]，已限制为 {val}"`。`plan_to_dict` 用 `dataclasses.asdict` 思路但把颜色转 hex、`surface_rect` 转 list、`scene` 保持 dict。顶栏 `PlanError` 继承 `core.UserError`。`load_plan` 用 `json.loads(path.read_text(encoding="utf-8-sig"))`，捕获 `(json.JSONDecodeError, UnicodeDecodeError)` → `PlanError(f"方案 JSON 解析失败: {exc}")`。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**

`tests/test_params.py` 全 PASS（19 个用例）；`& ".venv\Scripts\python.exe" -m pytest -m "not integration" -v` 全绿（累计 35 个用例）。

---

---

### 任务 3：`scripts/scene.py` 场景几何门禁（S0）

**文件：**
- 新建：`scripts/scene.py`
- 新建：`tests/test_scene.py`

**接口：**
- `suggest_height_ratio(scene: SceneGuide, bottom_y: float) -> float | None`：`scene.horizon_y is None` 或 `scene.scale_reference is None` 返回 `None`；否则 `relative_height * (bottom_y - horizon_y) / (feet_y - horizon_y)`（`feet_y <= horizon_y` 返回 `None`）。
- `check_scene(plan: ComposePlan) -> list[str]`：返回中文错误列表（空列表=通过），不抛异常、不写文件。
- `scene_warnings(plan: ComposePlan) -> list[str]`：非阻断提示；`surface == "wall"` 且开倒影时返回含“墙面/倒影”的警告。
- 门禁规则（按顺序检查并全部收集，每条消息可独立读懂）：
  1. `plan.scene is None` → `"缺少 scene 场景几何信息（surface/horizon_y/occlusion_clear），无法确认透视关系"`；
  2. `surface ∉ {"ground","wall","none"}` → `"scene.surface 非法: ..."`；
  3. `horizon_y is not None` 且不在 `[0,1]` → 报错；`surface == "ground"` 且 `horizon_y is None` → `"地面场景缺少 scene.horizon_y（地平线/视平线高度）"`；
  4. `horizon_y is not None` 且 `placement.bottom_y <= horizon_y + 0.03` → `"人像脚底 bottom_y=... 不低于地平线 horizon_y+0.03=...，会显得站在地平线以上/悬空"`；
  5. `scene.occlusion_clear is not True` → `"摆放区存在前景遮挡或未确认无遮挡（scene.occlusion_clear 必须为 true）；本技能不支持遮挡穿插，请换位置或换图"`；
  6. `scale_reference` 存在：`head_y/feet_y` 在 `[0,1]`、`feet_y > head_y`、`relative_height` 在 `[0.5,1.5]`，否则报错；且有 `horizon_y` 时 `expected = suggest_height_ratio(scene, bottom_y)`，若 `expected <= 0` 或 `abs(placement.height_ratio - expected) / expected > 0.25` → `"人像高度 height_ratio=... 与参考人物推导尺度 expected=... 偏差超过 25%"`；
  7. `surface == "none"` 且 `contact_shadow.enabled or cast_shadow.enabled or reflection.enabled` → `"无承托面场景（surface=none）不能开启接触阴影、投射阴影或倒影"`。

- [ ] **步骤 1：写失败测试 `tests/test_scene.py`**

```python
import pytest

from scripts.params import (
    ComposePlan, ContactShadowAdjust, Placement, ReflectionAdjust, SceneGuide,
    ScaleReference, parse_plan,
)
from scripts.scene import check_scene, scene_warnings, suggest_height_ratio


def _scene(**kw):
    base = {"surface": "ground", "horizon_y": 0.4, "occlusion_clear": True}
    base.update(kw)
    return SceneGuide(**base)


def _plan(scene=None, placement=None, **sections):
    return ComposePlan(
        scene=scene, placement=placement or Placement(),
        **sections,
    )


def test_suggest_height_ratio_formula_and_missing_inputs() -> None:
    scene = _scene(scale_reference=ScaleReference(head_y=0.2, feet_y=0.8, relative_height=1.0))
    assert suggest_height_ratio(scene, 0.9) == pytest.approx((0.9 - 0.4) / (0.8 - 0.4))
    scene2 = _scene(scale_reference=ScaleReference(head_y=0.2, feet_y=0.8, relative_height=0.8))
    assert suggest_height_ratio(scene2, 0.9) == pytest.approx(1.0)
    assert suggest_height_ratio(_scene(), 0.9) is None
    assert suggest_height_ratio(SceneGuide(surface="wall", horizon_y=None, occlusion_clear=True), 0.9) is None


def test_valid_ground_scene_with_reference_passes() -> None:
    scene = _scene(scale_reference=ScaleReference(head_y=0.2, feet_y=0.9, relative_height=1.0))
    plan = _plan(scene, Placement(bottom_y=0.92, height_ratio=1.0))
    assert check_scene(plan) == []
    plan_ok, _ = parse_plan({
        "scene": {"surface": "ground", "horizon_y": 0.4, "occlusion_clear": True},
        "placement": {"bottom_y": 0.9, "height_ratio": 0.7},
    })
    assert check_scene(plan_ok) == []


def test_missing_scene_and_ground_missing_horizon_are_rejected() -> None:
    errs = check_scene(ComposePlan())
    assert any("scene" in e for e in errs)
    errs = check_scene(_plan(_scene(horizon_y=None)))
    assert any("horizon_y" in e or "地平线" in e for e in errs)


def test_bottom_above_horizon_is_rejected() -> None:
    plan = _plan(_scene(horizon_y=0.8, occlusion_clear=True), Placement(bottom_y=0.82))
    errs = check_scene(plan)
    assert any("bottom_y" in e and "horizon_y" in e for e in errs)
    below = _plan(_scene(horizon_y=0.4), Placement(bottom_y=0.5))
    assert check_scene(below) == []


def test_occlusion_must_be_explicitly_true() -> None:
    for flag in (False, None):
        plan = _plan(_scene(occlusion_clear=flag))
        errs = check_scene(plan)
        assert any("遮挡" in e and "occlusion_clear" in e for e in errs)
    plan2, _ = parse_plan({"scene": {"surface": "ground", "horizon_y": 0.4}})
    assert any("遮挡" in e for e in check_scene(plan2))


def test_scale_reference_deviation_over_25_percent_is_rejected() -> None:
    ref = ScaleReference(head_y=0.2, feet_y=0.9, relative_height=1.0)
    ok = _plan(_scene(scale_reference=ref), Placement(bottom_y=0.9, height_ratio=1.2))
    assert check_scene(ok) == []
    bad = _plan(_scene(scale_reference=ref), Placement(bottom_y=0.9, height_ratio=1.3))
    errs = check_scene(bad)
    assert any("height_ratio" in e and "25%" in e for e in errs)


def test_bad_scale_reference_values_are_rejected() -> None:
    bad = _plan(_scene(scale_reference=ScaleReference(head_y=0.8, feet_y=0.2, relative_height=1.0)))
    assert any("scale_reference" in e for e in check_scene(bad))
    bad_rel = _plan(_scene(scale_reference=ScaleReference(head_y=0.2, feet_y=0.9, relative_height=3.0)))
    assert any("relative_height" in e for e in check_scene(bad_rel))


def test_none_surface_forbids_shadows_and_reflection() -> None:
    none_scene = _scene(surface="none", horizon_y=None)
    assert check_scene(_plan(none_scene)) == []
    for section in (
        {"contact_shadow": ContactShadowAdjust(enabled=True)},
        {"reflection": ReflectionAdjust(enabled=True)},
    ):
        errs = check_scene(_plan(none_scene, **section))
        assert any("surface=none" in e for e in errs)
    wall_scene = _scene(surface="wall", horizon_y=None)
    wall_plan = _plan(wall_scene, reflection=ReflectionAdjust(enabled=True))
    assert check_scene(wall_plan) == []
    assert any("倒影" in w and "墙面" in w for w in scene_warnings(wall_plan))


def test_unknown_surface_and_out_of_range_horizon_are_rejected() -> None:
    assert any("surface" in e for e in check_scene(_plan(SceneGuide(surface="ceiling", occlusion_clear=True))))
    assert any("horizon_y" in e for e in check_scene(_plan(_scene(horizon_y=1.5))))
```

- [ ] **步骤 2：运行确认失败（红）**

运行：`& ".venv\Scripts\python.exe" -m pytest tests/test_scene.py -v`；预期 `No module named 'scripts.scene'`。

- [ ] **步骤 3：实现 `scripts/scene.py`（最小实现）**

要点：三个纯函数，全部中文消息；`suggest_height_ratio` 防御 `feet_y <= horizon_y`；`check_scene` 用 `errors: list[str]` 顺序收集（即使缺 scene 也不提前 return，后续规则用 `if scene is None: return errors` 保护）；`occlusion_clear is not True`（不接受 1/"true"）；`scene_warnings` 仅检查 wall+reflection。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**

`tests/test_scene.py` 9 个用例全 PASS；全量非集成 44 个用例全绿。

---

---

### 任务 4：`scripts/quality.py` S14 只读质检指标（`compute_stats` 唯一实现）

**文件：**
- 新建：`scripts/quality.py`
- 新建：`tests/test_quality.py`

**接口：**
- `DEFAULT_THRESHOLDS: dict[str, float]`（参考阈值，仅警告）：
  `{"delta_l_abs_max": 8.0, "delta_std_abs_max": 8.0, "delta_chroma_abs_max": 12.0, "delta_b_abs_max": 8.0, "sharpness_ratio_min": 0.5, "sharpness_ratio_max": 2.0, "noise_ratio_min": 0.5, "noise_ratio_max": 2.0, "halo_index_abs_max": 6.0, "fringe_chroma_abs_max": 10.0, "skin_shift_delta_e_max": 8.0}`。
- `compute_stats(rgb: np.ndarray, mask: np.ndarray | None = None) -> dict`：**全项目唯一定义**。`mask` 为与 `rgb[:2]` 同形的布尔/数值掩码（`>0.5` 取真），None=全图；返回纯 Python 标量/列表、可 `json.dumps` 的字典，键固定：
  - `luminance_l`（选中像素 Lab L* 均值）、`contrast_l`（L* 总体标准差）、`saturation_chroma`（平均 `sqrt(a²+b²)`）、`warmth_b`（平均 b*）；
  - `sharpness`：灰度 `0.2126R+0.7152G+0.0722B` 的梯度能量 `mean(gx²+gy²)`（`np.gradient`）在选中像素上的均值；
  - `noise`：`gray - gaussian_filter(gray, sigma=1.0)` 在选中像素上的标准差；
  - `mean_rgb`（选中像素平均 RGB 的 3 元列表）；
  - `skin_ratio`（选中像素中 `skin_mask(rgb) > 0.3` 的比例）；`skin_lab`（这些肤色像素的 Lab 均值 3 元列表或 None）；`skin_rgb`（同上 RGB 或 None）。
  - 无选中像素时返回全 0、`skin_lab/skin_rgb=None`，不得抛异常；不修改输入。
- `compare_ratio(a: float, b: float) -> float | None`：`b < 1e-6` 时若 `a < 1e-6` 返回 `1.0`，否则返回 `None`；否则 `a / b`。
- `compare_metrics(before: dict, after: dict) -> dict`：对 before/after 统计字典计算差值（after − before）与比值；返回键 `delta_l`、`delta_std`、`delta_chroma`、`delta_b`（after−before 的差值）及 `sharpness_ratio`、`noise_ratio`（分别 `compare_ratio(after[k], before[k])`）。比值分母规则统一走 `compare_ratio`，**绝不使用 9.99 等哨兵**。
- `evaluate_match(placed_before: Layer, placed_after: Layer, background: np.ndarray, composite_rgb: np.ndarray, roi: tuple[float,float,float,float] | None = None) -> dict`：
  1. 调前统计：`compute_stats(placed_before.rgba[..., :3], placed_before.rgba[..., 3] >= 0.5)`；调后同理用 `placed_after`；两者几何必须一致（形状/x/y 不同抛 `UserError("质检图层几何不一致")`）。
  2. B 局部统计：`roi` 给出时按归一化矩形裁剪 `background`（像素索引四舍五入并裁剪到画布）；否则取 `placed_after` 的 alpha≥128/255 包围盒（可用 `bbox_from_alpha`）映射到画布坐标后四边各外扩 25% 的局部邻域；裁剪为空回退整张 B，再 `compute_stats(crop)`。
  3. 生成 `before` / `after` 指标块：`delta_l`、`delta_std`、`delta_chroma`、`delta_b`（对应统计量 − B 局部统计量）、`sharpness_ratio`、`noise_ratio`（A 局部统计量 / B 局部统计量，用 `compare_ratio`）。
  4. `halo_index`：把 `placed_after.rgba[..., 3]` 贴到与 B 同尺寸的零画布（按 x/y 裁剪越界）得 `canvas_alpha`；`inside = canvas_alpha >= 0.5`；内带 `inside & (distance_transform_edt(inside) <= 3.0)`，外带 `(~inside) & (distance_transform_edt(~inside) <= 3.0)`；对 `composite_rgb` 转 Lab：`halo_index = mean(L*[内带]) - mean(L*[外带])`（正=内侧亮边/白边，负=内侧暗边；任一为空取 0.0）。
  5. `fringe_chroma_index = mean(chroma[内带]) - mean(chroma[外带])`，`chroma=sqrt(a²+b²)`（正=内侧彩边）；空带取 0.0。
  6. `skin_shift_delta_e`：取 `placed_before` 中 `alpha >= 0.5` 且 `skin_mask(before_rgb) > 0.3` 的像素，计算同位置 before RGB 与 after RGB 的 Lab 色差欧氏距离均值（无像素取 0.0）。
  7. 对 `after` 各指标及 `halo_index`/`fringe_chroma_index`/`skin_shift_delta_e` 按阈值生成警告（仅提示）：`abs(delta_l)>8`、`abs(delta_std)>8`、`abs(delta_chroma)>12`、`abs(delta_b)>8`、比值非 None 且 `<0.5` 或 `>2.0`、`abs(halo_index)>6`、`abs(fringe_chroma_index)>10`、`abs(skin_shift_delta_e)>8`；消息为中文并包含指标英文键名（例如 `"halo_index=... 超过参考阈值 6.0（亮边/白边嫌疑，仅供参考）"`）。
  8. 返回 `{"before": {...}, "after": {...}, "halo_index": float, "fringe_chroma_index": float, "skin_shift_delta_e": float, "thresholds": dict(DEFAULT_THRESHOLDS), "warnings": list[str]}`；**比值/指标为 None 时不参与阈值告警**。全部指标只读，不改任何输入数组。

- [ ] **步骤 1：写失败测试 `tests/test_quality.py`**

```python
import json

import numpy as np
import pytest

from scripts.core import Layer, UserError
from scripts.quality import (
    DEFAULT_THRESHOLDS, compare_metrics, compare_ratio, compute_stats, evaluate_match,
)
from tests.helpers import solid_rgb, solid_rgba


def _ring_layer(ring_rgb, interior=(0.5, 0.5, 0.5), size: int = 16, ring: int = 3) -> Layer:
    rgba = solid_rgba(size, size, interior, 1.0)
    rgba[:ring, :, :3] = ring_rgb
    rgba[-ring:, :, :3] = ring_rgb
    rgba[:, :ring, :3] = ring_rgb
    rgba[:, -ring:, :3] = ring_rgb
    return Layer(rgba=rgba, x=7, y=7)


def _composite_with_layer(bg: np.ndarray, layer: Layer) -> np.ndarray:
    out = bg.copy()
    h, w = layer.rgba.shape[:2]
    out[layer.y:layer.y + h, layer.x:layer.x + w] = layer.rgba[..., :3]
    return out


def test_compute_stats_uniform_gray_is_json_serializable_and_empty_mask_safe() -> None:
    img = solid_rgb(8, 8, (0.5, 0.5, 0.5))
    stats = compute_stats(img)
    assert stats["luminance_l"] == pytest.approx(53.39, abs=0.6)
    assert stats["contrast_l"] == pytest.approx(0.0, abs=1e-4)
    assert stats["saturation_chroma"] == pytest.approx(0.0, abs=1e-3)
    assert stats["warmth_b"] == pytest.approx(0.0, abs=1e-3)
    assert stats["sharpness"] == pytest.approx(0.0, abs=1e-5)
    assert stats["noise"] == pytest.approx(0.0, abs=1e-4)
    assert stats["mean_rgb"] == pytest.approx([0.5, 0.5, 0.5], abs=1e-6)
    assert stats["skin_ratio"] == 0.0 and stats["skin_lab"] is None and stats["skin_rgb"] is None
    json.dumps(stats)
    empty = compute_stats(img, mask=np.zeros((8, 8), dtype=bool))
    assert empty["luminance_l"] == 0.0 and empty["skin_lab"] is None


def test_compute_stats_texture_sharpness_noise_and_skin_mask_selection() -> None:
    yy, xx = np.indices((16, 16))
    checker = ((xx + yy) % 2).astype(np.float32)[..., None] * 0.85 + 0.05
    flat = solid_rgb(16, 16, (0.5, 0.5, 0.5))
    cs, fs = compute_stats(checker), compute_stats(flat)
    assert cs["sharpness"] > fs["sharpness"] + 0.05
    assert cs["noise"] > fs["noise"] + 0.05
    skin = solid_rgb(10, 10, (0.80, 0.58, 0.47))
    masked = compute_stats(skin, mask=np.ones((10, 10), dtype=bool))
    assert masked["skin_ratio"] > 0.8
    assert masked["skin_lab"] is not None and masked["skin_rgb"] == pytest.approx([0.8, 0.58, 0.47], abs=1e-4)


def test_compare_ratio_and_metrics_zero_denominator_rules() -> None:
    assert compare_ratio(0.0, 0.0) == 1.0
    assert compare_ratio(0.0, 1e-9) == 1.0
    assert compare_ratio(1.0, 1e-9) is None
    assert compare_ratio(2.0, 4.0) == pytest.approx(0.5)
    cm = compare_metrics({"sharpness": 0.0, "noise": 0.0}, {"sharpness": 0.0, "noise": 2.0})
    assert cm["sharpness_ratio"] == 1.0 and cm["noise_ratio"] is None


def test_evaluate_match_identical_layers_and_skin_shift_delta_e() -> None:
    bg = solid_rgb(30, 30, (0.5, 0.5, 0.5))
    before = Layer(solid_rgba(16, 16, (0.80, 0.58, 0.47), 1.0), x=7, y=7)
    comp = _composite_with_layer(bg, before)
    res = evaluate_match(before, before, bg, comp)
    assert set(["before", "after", "halo_index", "fringe_chroma_index", "skin_shift_delta_e", "thresholds", "warnings"]) <= set(res)
    assert res["skin_shift_delta_e"] == pytest.approx(0.0, abs=1e-6)
    layer_stats = compute_stats(before.rgba[..., :3], before.rgba[..., 3] >= 0.5)
    bg_stats = compute_stats(bg)
    assert res["after"]["delta_l"] == pytest.approx(
        layer_stats["luminance_l"] - bg_stats["luminance_l"], abs=1e-6
    )
    assert res["thresholds"] == DEFAULT_THRESHOLDS
    after = Layer(solid_rgba(16, 16, (0.55, 0.42, 0.36), 1.0), x=7, y=7)
    res2 = evaluate_match(before, after, bg, _composite_with_layer(bg, after))
    assert res2["skin_shift_delta_e"] > DEFAULT_THRESHOLDS["skin_shift_delta_e_max"]
    assert any("skin_shift_delta_e" in w for w in res2["warnings"])


def test_evaluate_match_bright_inner_ring_gives_positive_halo_and_warning() -> None:
    bg = solid_rgb(30, 30, (0.5, 0.5, 0.5))
    layer = _ring_layer((1.0, 1.0, 1.0))
    res = evaluate_match(layer, layer, bg, _composite_with_layer(bg, layer))
    assert res["halo_index"] > DEFAULT_THRESHOLDS["halo_index_abs_max"]
    assert any("halo_index" in w for w in res["warnings"])


def test_evaluate_match_dark_inner_ring_gives_negative_halo() -> None:
    bg = solid_rgb(30, 30, (0.5, 0.5, 0.5))
    layer = _ring_layer((0.02, 0.02, 0.02))
    res = evaluate_match(layer, layer, bg, _composite_with_layer(bg, layer))
    assert res["halo_index"] < -DEFAULT_THRESHOLDS["halo_index_abs_max"]


def test_evaluate_match_colored_inner_ring_gives_positive_fringe_and_warning() -> None:
    bg = solid_rgb(30, 30, (0.5, 0.5, 0.5))
    layer = _ring_layer((1.0, 0.35, 0.0))
    res = evaluate_match(layer, layer, bg, _composite_with_layer(bg, layer))
    assert res["fringe_chroma_index"] > DEFAULT_THRESHOLDS["fringe_chroma_abs_max"]
    assert any("fringe_chroma_index" in w for w in res["warnings"])


def test_evaluate_match_background_stats_use_roi_or_local_neighborhood() -> None:
    bg = solid_rgb(20, 20, (0.9, 0.9, 0.9))
    bg[:, 10:] = (0.05, 0.05, 0.05)
    layer = Layer(solid_rgba(4, 4, (0.5, 0.5, 0.5), 1.0), x=14, y=8)
    comp = _composite_with_layer(bg, layer)
    local = evaluate_match(layer, layer, bg, comp)
    roi = evaluate_match(layer, layer, bg, comp, roi=(0.0, 0.0, 0.5, 1.0))
    assert local["after"]["delta_l"] > 0.0
    assert roi["after"]["delta_l"] < -10.0


def test_evaluate_match_rejects_mismatched_geometry_and_no_skin_no_shift() -> None:
    bg = solid_rgb(20, 20, (0.5, 0.5, 0.5))
    a = Layer(solid_rgba(10, 10, (0.8, 0.58, 0.47), 1.0), x=2, y=2)
    b = Layer(solid_rgba(10, 10, (0.8, 0.58, 0.47), 1.0), x=3, y=2)
    with pytest.raises(UserError, match="几何"):
        evaluate_match(a, b, bg, _composite_with_layer(bg, b))
    gray = Layer(solid_rgba(10, 10, (0.5, 0.5, 0.5), 1.0), x=2, y=2)
    res = evaluate_match(gray, gray, bg, _composite_with_layer(bg, gray))
    assert res["skin_shift_delta_e"] == 0.0
```

- [ ] **步骤 2：运行确认失败（红）**

运行：`& ".venv\Scripts\python.exe" -m pytest tests/test_quality.py -v`；预期 `No module named 'scripts.quality'`。

- [ ] **步骤 3：实现 `scripts/quality.py`（最小实现）**

要点：`compute_stats` 中 `lab = rgb_to_lab(rgb)`（`core.rgb_to_lab` 已处理裁剪与 float32→float64 往返）；`skin_full = core.skin_mask(rgb)`；选中像素用一维布尔索引；`np.gradient` 前把 gray 转 float64；`gaussian_filter` 默认反射边界。`evaluate_match` 中 B 局部裁剪注意 `roi` 是归一化 `(x0,y0,x1,y1)`，像素区间 `x0p=int(round(x0*W))` 等并 `clip`；局部邻域用 `bbox_from_alpha(placed_after.rgba[...,3])` 得到图层内 bbox，映射 `x0=layer.x+bx0` 后外扩 `0.25*width/height`，`int(floor/ceil)` 并裁剪。halo/fringe 在 Lab 上计算；把图层 alpha 贴到画布时对负偏移/越界做正确裁剪。警告消息统一 `f"{name}=... 超过参考阈值 ...（仅供参考）"`，不抛异常、不写文件。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**

`tests/test_quality.py` 9 个用例全 PASS；全量非集成 53 个用例全绿。

---

---

### 任务 5：`scripts/inspect_images.py` 图片分析与调参建议 CLI（复用 `quality.compute_stats`）

**文件：**
- 新建：`scripts/inspect_images.py`
- 新建：`tests/test_inspect_images.py`

**接口：**
- 顶部直接运行引导：`if __package__ in (None, ""): sys.path.insert(0, str(Path(__file__).resolve().parent.parent))`，之后一律 `from scripts.core import ...`、`from scripts import quality`、`from scripts.quality import compute_stats`（**不得**在文件内重新定义 `compute_stats` 或复制其公式）。
- `parse_roi_text(text: str) -> tuple[float,float,float,float]`：解析 `"x0,y0,x1,y1"` 四个浮点；格式/数量/范围非法（要求 `0<=x0<x1<=1`、`0<=y0<y1<=1`）抛 `UserError("ROI 参数非法: ...")`。
- `analyze(portrait_path: Path, background_path: Path, roi: tuple[float,float,float,float] | None = None) -> dict`：
  - 用 `validate_portrait_file` / `validate_background_file` 读取校验（不写任何文件）。
  - `portrait`：`width`、`height`、`bbox`（`bbox_from_alpha` 结果转 list，无前景为 None）、`foreground_ratio`（`alpha >= 0.5` 像素占比）、`stats = compute_stats(rgb, alpha >= 0.5)`、`color_context = {"highlight_color"/"shadow_color"/"dominant_color": "#RRGGBB"}`（对 A 前景掩码求 `core.color_context`）。
  - `background`：`width`、`height`、`stats = compute_stats(rgb)`；若给了 `roi`：按四舍五入像素边界裁剪得 `roi_stats = compute_stats(rgb_crop)`，`color_context` 用 ROI 布尔掩码求 `color_context(bg_rgb, mask=roi_mask)`；否则 `roi_stats=None`、`color_context = color_context(bg_rgb)`。键：`width/height/stats/roi_stats/roi/color_context`（`roi` 为四元列表或 None）。
  - `suggestions`（初值，取 B 目标统计 = `roi_stats or stats`；设 `dL = A.L* - B.L*` 等）：
    - `exposure_ev = clip(-0.02*dL, -1.5, 1.5)`；`contrast = clip(-0.015*(A.contrast-B.contrast), -0.5, 0.5)`；`saturation = clip(-0.02*(A.chroma-B.chroma), -0.5, 0.5)`；`temperature = clip(-0.8*(A.b-B.b), -60, 60)`；
    - `highlights = clip(0.02*dL, -0.3, 0.3)`；`shadows = clip(-0.02*dL, -0.3, 0.3)`；`blacks = clip(0.015*((A.contrast-B.contrast)), -0.3, 0.3)`；
    - `sharpness = clip(0.5*(B.sharpness-A.sharpness)/(B.sharpness+A.sharpness+1e-6), -0.5, 0.5)`；
    - `grain_strength = clip(2.0*(B.noise-A.noise), 0.0, 1.0)`；
    - 颜色键（`#RRGGBB`）：`ambient_color = B.context.highlight`、`ambient_shadows_color = B.context.shadow`、`light_wrap_color = B.context.highlight`（注明仅供参考，实际由 S11 采样 B 局部）、`atmosphere_color = B.context.dominant`；
    - 若 A 有肤色像素：`skin_luminance = clip((B.L - A.skin.L)/100*0.6, -0.3, 0.3)`，`skin_saturation = clip((B.chroma - A.skin.chroma)/100, -0.5, 0.5)`；否则均为 0.0。
    - **绝不输出**任何 `angle_deg`/光向/几何/阴影建议键（必须由 AI 看图决定）。
  - 所有数值转 Python float/int，结果可 `json.dumps(..., ensure_ascii=False)`。
- `format_summary(result: dict) -> str`：中文多行摘要，含“人像”“背景”“调参建议”“仅供参考”等字样。
- `main(argv: list[str] | None = None) -> int`：`argparse` 支持位置参数 `<A> <B>` 与 `[--roi "..."] [--json]`；成功返回 0；`--json` 输出合法 JSON（`ensure_ascii=False`）；否则输出中文摘要；捕获 `UserError` → 打印 `错误: {exc}` 返回 1；文件错误等不得留半成品；脚本入口 `raise SystemExit(main())`。

- [ ] **步骤 1：写失败测试 `tests/test_inspect_images.py`**

```python
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

import scripts.quality as quality_module
from scripts.inspect_images import analyze, format_summary, main, parse_roi_text
from scripts.core import UserError
from tests.helpers import person_rgba, solid_rgb


def _save_rgba(arr: np.ndarray, path: Path) -> None:
    data = np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(data, "RGBA").save(path)


def _save_rgb(arr: np.ndarray, path: Path) -> None:
    data = np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(data, "RGB").save(path)


@pytest.fixture()
def sample_paths(tmp_path: Path):
    portrait = tmp_path / "人像 A.png"
    background = tmp_path / "场景 图.png"
    _save_rgba(person_rgba(32, 64, rgb=(0.80, 0.55, 0.42), margin=4), portrait)
    _save_rgb(solid_rgb(60, 60, (0.08, 0.10, 0.22)), background)
    return portrait, background


def test_analyze_structure_directions_and_no_angle_keys(sample_paths) -> None:
    portrait, background = sample_paths
    result = analyze(portrait, background)
    assert set(result) == {"portrait", "background", "suggestions"}
    assert result["portrait"]["bbox"] == [4, 4, 36, 68]
    assert result["portrait"]["foreground_ratio"] == pytest.approx((32 * 64) / (40 * 72), rel=1e-3)
    assert set(result["portrait"]["color_context"]) == {"highlight_color", "shadow_color", "dominant_color"}
    assert result["background"]["roi_stats"] is None and result["background"]["roi"] is None
    sug = result["suggestions"]
    assert sug["exposure_ev"] < 0.0
    assert sug["temperature"] < 0.0
    assert -1.5 <= sug["exposure_ev"] <= 1.5 and -60.0 <= sug["temperature"] <= 60.0
    assert all("angle" not in key and "shadow_enabled" not in key for key in sug)
    for key in ("ambient_color", "ambient_shadows_color", "light_wrap_color", "atmosphere_color"):
        assert isinstance(sug[key], str) and sug[key].startswith("#") and len(sug[key]) == 7
    json.dumps(result, ensure_ascii=False)


def test_analyze_roi_uses_roi_stats_and_does_not_modify_files(tmp_path: Path) -> None:
    portrait = tmp_path / "a.png"
    bg_path = tmp_path / "b.png"
    _save_rgba(person_rgba(20, 40, rgb=(0.8, 0.55, 0.42), margin=2), portrait)
    bg = solid_rgb(40, 40, (0.9, 0.9, 0.9))
    bg[:, 20:] = (0.05, 0.05, 0.05)
    _save_rgb(bg, bg_path)
    before = (portrait.read_bytes(), bg_path.read_bytes())
    full = analyze(portrait, bg_path)
    roi = analyze(portrait, bg_path, roi=(0.0, 0.0, 0.5, 1.0))
    assert roi["background"]["roi"] == [0.0, 0.0, 0.5, 1.0]
    assert roi["background"]["roi_stats"]["luminance_l"] > full["background"]["stats"]["luminance_l"]
    assert full["background"]["roi_stats"] is None
    assert (portrait.read_bytes(), bg_path.read_bytes()) == before


def test_analyze_reuses_quality_compute_stats(monkeypatch, sample_paths) -> None:
    calls = []
    original = quality_module.compute_stats

    def wrapped(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(quality_module, "compute_stats", wrapped)
    portrait, background = sample_paths
    analyze(portrait, background, roi=(0.0, 0.0, 1.0, 1.0))
    assert len(calls) >= 3


def test_main_json_and_text_outputs(sample_paths, capsys) -> None:
    portrait, background = sample_paths
    rc = main([str(portrait), str(background), "--json"])
    assert rc == 0
    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert set(parsed) == {"portrait", "background", "suggestions"}
    rc2 = main([str(portrait), str(background)])
    assert rc2 == 0
    text = capsys.readouterr().out
    assert "人像" in text and "背景" in text and "调参建议" in text and "仅供参考" in text
    assert format_summary(parsed) == format_summary(parsed)


def test_main_rejects_bad_portrait_and_missing_file(sample_paths, tmp_path: Path, capsys) -> None:
    _, background = sample_paths
    opaque = tmp_path / "不透明.png"
    Image.new("RGB", (10, 10), "white").save(opaque)
    rc = main([str(opaque), str(background)])
    assert rc == 1
    out = capsys.readouterr().out
    assert "错误:" in out and "透明背景" in out
    rc2 = main([str(tmp_path / "不存在.png"), str(background)])
    assert rc2 == 1
    out2 = capsys.readouterr().out
    assert "错误:" in out2 and "无法读取" in out2


def test_parse_roi_text_and_invalid_roi(sample_paths, capsys) -> None:
    assert parse_roi_text("0, 0.25, 0.5, 1") == pytest.approx((0.0, 0.25, 0.5, 1.0))
    with pytest.raises(UserError, match="ROI"):
        parse_roi_text("0.5,0,0.4,1")
    with pytest.raises(UserError, match="ROI"):
        parse_roi_text("1,2,3")
    with pytest.raises(UserError, match="ROI"):
        parse_roi_text("a,b,c,d")
    portrait, background = sample_paths
    assert main([str(portrait), str(background), "--roi", "0.6,0,0.4,1"]) == 1
    out = capsys.readouterr().out
    assert "错误:" in out and "ROI" in out


def test_analyze_raises_user_error_for_missing_background(sample_paths, tmp_path: Path) -> None:
    portrait, _ = sample_paths
    with pytest.raises(UserError, match="无法读取"):
        analyze(portrait, tmp_path / "missing.jpg")
```

> 说明：错误统一打印到 **stdout**（`print(f"错误: {exc}")`）；测试中每次命令只调用一次 `capsys.readouterr()`，断言 `"错误:" in out`。

- [ ] **步骤 2：运行确认失败（红）**

运行：`& ".venv\Scripts\python.exe" -m pytest tests/test_inspect_images.py -v`；预期 `No module named 'scripts.inspect_images'`。

- [ ] **步骤 3：实现 `scripts/inspect_images.py`（最小实现）**

要点：
- 导入用 `from scripts import quality` 并调用 `quality.compute_stats`（不要 `from scripts.quality import compute_stats` 绑定旧函数，否则 monkeypatch 测不到复用）；`analyze` 调 `quality.compute_stats` 至少 3 次（A 前景、B 全图、给了 roi 时 B ROI）。
- `foreground_ratio = float((alpha >= 0.5).mean())`。
- B 颜色上下文：给 roi 时构造 `np.zeros((H,W), bool); mask[y0p:y1p, x0p:x1p] = True`，再 `color_context(rgb, mask=mask)`；ROI 裁剪与 10.1/任务 4 一致（四舍五入 + 裁剪，至少 1 像素；若 ROI 过小导致空切片，抛出 `UserError("ROI 参数非法: 裁剪区域为空")`）。
- 所有 `np.float32` 结果转 `float()`；B 的 context 转 hex 用 `rgb_to_hex`。
- `main` 业务错误 `except UserError as exc: print(f"错误: {exc}"); return 1`；`--json` 用 `json.dumps(result, ensure_ascii=False, indent=2)`；argparse 解析错误由 argparse 自身返回 2。不要用 `sys.exit` 代替返回码（入口处 `raise SystemExit(main())`）。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**

按测试内“说明”先修正测试只读取一次 `capsys.readouterr()`；`tests/test_inspect_images.py` 7 个用例全 PASS；全量非集成 60 个用例全绿。

---

---

### 任务 6：S1 背景微调 `scripts/stages/background.py`

**文件：**
- 新建：`tests/stages/__init__.py`（空文件）
- 新建：`scripts/stages/background.py`
- 新建：`tests/stages/test_background.py`

**接口：** `apply_background_grade(rgb: np.ndarray, grade: BackgroundGrade) -> np.ndarray`。纯函数：不修改入参，返回新数组；全默认（曝光/对比度/饱和度/色温均为 0）时原样返回（数值误差 ≤1e-6，仍返回独立副本）。实现顺序：`srgb_to_linear` → 白平衡 `white_balance_gains(grade.temperature, 0.0)` → 曝光 `×2**exposure_ev` → `linear_to_srgb` → 对比度 `0.5+(x-0.5)*(1+contrast)` → Lab 内 `a,b *= (1+saturation)` → `clip_rgb_hue_preserved`，输出 float32。

- [ ] **步骤 1：写失败测试 `tests/stages/test_background.py`**

```python
import numpy as np
import pytest

from scripts.core import linear_to_srgb, rgb_to_lab, srgb_to_linear
from scripts.params import BackgroundGrade
from scripts.stages.background import apply_background_grade


def test_default_is_identity_copy_and_no_mutation() -> None:
    rgb = np.linspace(0.05, 0.95, 3 * 4 * 5, dtype=np.float32).reshape(4, 5, 3)
    before = rgb.copy()
    out = apply_background_grade(rgb, BackgroundGrade())
    assert out is not rgb and np.array_equal(rgb, before)
    assert out.shape == rgb.shape and out.dtype == np.float32
    assert np.allclose(out, rgb, atol=1e-6)


def test_exposure_operates_in_linear_light() -> None:
    rgb = np.full((4, 4, 3), 0.5, dtype=np.float32)
    out = apply_background_grade(rgb, BackgroundGrade(exposure_ev=0.3))
    expected = float(linear_to_srgb(np.array([srgb_to_linear(np.float32(0.5)) * 2 ** 0.3], dtype=np.float32))[0])
    assert out[0, 0, 0] == pytest.approx(expected, abs=1e-4)
    dark = apply_background_grade(rgb, BackgroundGrade(exposure_ev=-0.3))
    assert dark[0, 0, 0] < 0.5 < out[0, 0, 0]


def test_temperature_warms_or_cools_in_linear_light() -> None:
    rgb = np.full((4, 4, 3), 0.5, dtype=np.float32)
    warm = apply_background_grade(rgb, BackgroundGrade(temperature=30.0))
    cool = apply_background_grade(rgb, BackgroundGrade(temperature=-30.0))
    assert warm[0, 0, 0] > warm[0, 0, 2] + 0.02
    assert cool[0, 0, 2] > cool[0, 0, 0] + 0.02
    assert warm[0, 0, 0] > rgb[0, 0, 0] and warm[0, 0, 2] < rgb[0, 0, 2]


def test_contrast_and_saturation_directions() -> None:
    ramp = np.repeat(np.linspace(0.25, 0.75, 8, dtype=np.float32)[None, :, None], 3, axis=2)
    ramp = np.repeat(ramp, 4, axis=0)
    more = apply_background_grade(ramp, BackgroundGrade(contrast=0.3))
    less = apply_background_grade(ramp, BackgroundGrade(contrast=-0.3))
    l0 = rgb_to_lab(ramp)[..., 0]
    lm = rgb_to_lab(more)[..., 0]
    ll = rgb_to_lab(less)[..., 0]
    assert np.std(lm) > np.std(l0) > np.std(ll)
    color = np.full((4, 4, 3), (0.7, 0.4, 0.25), dtype=np.float32)
    sat_more = apply_background_grade(color, BackgroundGrade(saturation=0.3))
    sat_less = apply_background_grade(color, BackgroundGrade(saturation=-0.3))
    def chroma(a):
        lab = rgb_to_lab(a)
        return np.hypot(lab[..., 1], lab[..., 2]).mean()
    assert chroma(sat_more) > chroma(color) > chroma(sat_less)
```

- [ ] **步骤 2：运行确认失败（红）** → `& ".venv\Scripts\python.exe" -m pytest tests/stages/test_background.py -v`，预期 `No module named 'scripts.stages.background'`。

- [ ] **步骤 3：实现 `scripts/stages/background.py`**：按接口顺序实现；`if grade == BackgroundGrade(): return rgb.copy()`；对比度、Lab 饱和度均用 `clip_rgb_hue_preserved` 兜底限幅；docstring 注明“线性光曝光/白平衡，sRGB 编码输入输出”。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 4 个用例全 PASS；全量非集成 64 个用例全绿。

---

---

### 任务 7：S2 人像几何放置 `scripts/stages/placement.py`（预乘 alpha 重采样）

**文件：**
- 新建：`scripts/stages/placement.py`
- 新建：`tests/stages/test_placement.py`

**接口：** `place_portrait(portrait_rgba: np.ndarray, canvas_size: tuple[int, int], placement: Placement) -> Layer`。
- 步骤：`bbox_from_alpha(portrait_rgba[...,3])` 取主体裁剪 RGBA（无前景抛 `UserError("人像图没有有效前景，无法合成")`）→ 计算 `target_h = max(1, round(height_ratio * canvas_H))`、`scale = target_h / crop_h`、`target_w = max(1, round(crop_w * scale))` → **预乘** `premul_rgb = rgb * alpha[...,None]` → 对 `premul_rgb` 三个通道与 `alpha` 分别用 Pillow `"F"` 模式 `LANCZOS` 缩放到 `(target_w, target_h)`（各通道独立 `Image.fromarray(..., mode="F").resize(..., Resampling.LANCZOS)`，用 `float32` 取回）→ 若 `rotate_deg != 0` 在预乘域同样用 `"F"` + `BICUBIC` `rotate(angle, resample=BICUBIC, expand=True)`（每通道；旋转后再裁到非零范围可不做）→ `alpha = clip(alpha, 0, 1)`；**反预乘** `rgb = premul / max(alpha, 1e-6)`，其中 `alpha <= 1e-6` 的位置 rgb 置 0 → `clip_rgb_hue_preserved` → `flip_horizontal` 对最终 rgb 与 alpha 同步左右翻转 → 定位：
  `final_h, final_w = sprite.shape[:2]`；`x = int(round(center_x * canvas_W - final_w / 2))`；`y = int(round(bottom_y * canvas_H - final_h))`（**注意**：未旋转时 `final_h=target_h`、`final_w=target_w`；旋转时以旋转后的 sprite 尺寸定位并保持底边在 `bottom_y*canvas_H`）。
- 返回 `Layer(rgba=float32 sprite, x, y)`；允许负 x/y（越界由合成端裁剪）。`rotate_deg=0` 时**不得**调用 rotate。

- [ ] **步骤 1：写失败测试 `tests/stages/test_placement.py`**

```python
import numpy as np
import pytest

from scripts.core import Layer, UserError
from scripts.params import Placement
from scripts.stages.placement import place_portrait
from tests.helpers import person_rgba


def _solid_person(width=16, height=16):
    rgba = np.zeros((height, width, 4), dtype=np.float32)
    rgba[..., :3] = (0.5, 0.5, 0.5)
    rgba[..., 3] = 1.0
    return rgba


def test_default_placement_geometry_matches_manual_calculation() -> None:
    portrait = person_rgba()  # 40x72, 前景 32x64，bbox=(4,4,36,68)
    layer = place_portrait(portrait, (120, 120), Placement())
    assert isinstance(layer, Layer)
    assert layer.rgba.shape == (72, 36, 4) and layer.rgba.dtype == np.float32
    assert (layer.x, layer.y) == (42, 38)
    alpha = layer.rgba[..., 3]
    assert alpha.min() >= 0.0 and alpha.max() <= 1.0
    ys, xs = np.where(alpha >= 128 / 255)
    # 画布坐标：x 42..78，y 38..110（底边 = round(0.92*120)=110）
    assert 42 <= xs.min() + layer.x <= 43 and 76 <= xs.max() + layer.x <= 77
    assert 38 <= ys.min() + layer.y <= 39 and 108 <= ys.max() + layer.y <= 109


def test_premultiplied_alpha_prevents_garbage_color_bleeding() -> None:
    garbage = np.zeros((40, 20, 4), dtype=np.float32)
    garbage[..., :3] = (0.0, 1.0, 0.0)  # 透明区垃圾绿
    garbage[8:32, 4:16, :3] = (0.8, 0.4, 0.3)
    garbage[8:32, 4:16, 3] = 1.0
    original = garbage.copy()
    layer = place_portrait(garbage, (60, 60), Placement(height_ratio=0.6))
    assert np.array_equal(garbage, original)
    alpha = layer.rgba[..., 3]
    rgb = layer.rgba[..., :3]
    assert layer.rgba.shape == (36, 18, 4)
    assert np.any((alpha > 0.05) & (alpha < 0.95))
    visible = alpha > 0.02
    assert np.all(rgb[visible, 1] < rgb[visible, 0] + 0.02)
    assert np.all(np.isfinite(rgb)) and rgb.min() >= 0.0 and rgb.max() <= 1.0
    assert np.all(rgb[alpha <= 1e-6] == 0.0)


def test_horizontal_flip_swaps_left_and_right() -> None:
    src = _solid_person()
    src[:, :8, :3] = (0.8, 0.2, 0.2)
    src[:, 8:, :3] = (0.2, 0.2, 0.8)
    normal = place_portrait(src, (40, 40), Placement(height_ratio=0.5))
    flipped = place_portrait(src, (40, 40), Placement(height_ratio=0.5, flip_horizontal=True))
    assert normal.rgba.shape == (20, 20, 4) and flipped.rgba.shape == (20, 20, 4)
    rgb = normal.rgba[..., :3]
    assert rgb[:, :8, 0].mean() > rgb[:, :8, 2].mean()
    assert rgb[:, 12:, 2].mean() > rgb[:, 12:, 0].mean()
    frgb = flipped.rgba[..., :3]
    assert frgb[:, :8, 2].mean() > frgb[:, :8, 0].mean()
    assert frgb[:, 12:, 0].mean() > frgb[:, 12:, 2].mean()
    assert np.allclose(normal.rgba, flipped.rgba[:, ::-1])


def test_out_of_bounds_rotation_and_no_foreground() -> None:
    src = _solid_person()
    left = place_portrait(src, (40, 40), Placement(center_x=0.0, bottom_y=0.5, height_ratio=0.5))
    assert left.x == -10 and left.y == 0
    rotated = place_portrait(src, (60, 60), Placement(height_ratio=0.5, rotate_deg=8.0))
    assert rotated.rgba.shape[2] == 4
    assert rotated.rgba[..., 3].max() > 0.8
    assert rotated.rgba[..., 3].min() >= 0.0 and rotated.rgba[..., 3].max() <= 1.0
    assert rotated.rgba[..., :3].min() >= 0.0 and rotated.rgba[..., :3].max() <= 1.0
    with pytest.raises(UserError, match="前景"):
        place_portrait(np.zeros((10, 10, 4), dtype=np.float32), (40, 40), Placement())
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.placement'`。

- [ ] **步骤 3：实现 `scripts/stages/placement.py`**：写 `_resize_f(arr, (w, h), resample)` 与 `_rotate_f(arr, angle)` 辅助函数；注意旋转角度用 Pillow 约定（正值逆时针）；反预乘分母 `np.maximum(alpha, 1e-6)`，alpha≤1e-6 处置 0；确保 `_resize_f` 输出尺寸严格为 `(h, w)`（用 `np.asarray(..., dtype=np.float32).reshape(...)` 校验）。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 4 个用例全 PASS；全量非集成 68 个用例全绿。

---

---

### 任务 8：S3 影调 `scripts/stages/tone.py`

**文件：**
- 新建：`scripts/stages/tone.py`
- 新建：`tests/stages/test_tone.py`

**接口：** `apply_tone(layer: Layer, adjust: PortraitAdjust) -> Layer`。只读取 `exposure_ev, contrast, highlights, shadows, whites, blacks, gamma`；其余字段忽略。全默认（曝光/对比度/高光/阴影/白场/黑场=0，gamma=1）返回独立副本恒等。实现：`lin = srgb_to_linear(rgb) * 2**exposure_ev` → `x = linear_to_srgb(lin)`；`L = clip(0.2126R+0.7152G+0.0722B, 0, 1)`（基于曝光后的编码值）；依次：
- `x = 0.5 + (x - 0.5) * (1 + contrast)`；
- `x += 0.3 * shadows * (1-L)**2`（正=提亮暗部，负=压暗）；
- `x += 0.3 * highlights * L**2`（正=提亮高光，负=压高光）；
- `x += 0.2 * whites * L**3`；
- `x += 0.2 * blacks * (1-L)**3`（正=提亮黑位/加雾感，负=压黑）；
- `x = clip(x, 0, 1) ** (1 / gamma)`（gamma>1 提亮中间调）；
- `clip_rgb_hue_preserved`，输出 float32，alpha 原样复制，输入不可变。

- [ ] **步骤 1：写失败测试 `tests/stages/test_tone.py`**

```python
import numpy as np
import pytest

from scripts.core import Layer, linear_to_srgb, srgb_to_linear
from scripts.params import PortraitAdjust
from scripts.stages.tone import apply_tone


def _layer(left, right=None, size=16):
    left = np.asarray(left, dtype=np.float32)
    rgba = np.zeros((size, size * 2, 4), dtype=np.float32)
    rgba[..., 3] = 1.0
    rgba[:, :size, :3] = left
    if right is None:
        rgba[:, size:, :3] = left
    else:
        rgba[:, size:, :3] = np.asarray(right, dtype=np.float32)
    return Layer(rgba=rgba, x=0, y=0)


def test_default_is_identity_copy_without_mutation() -> None:
    layer = _layer(0.4, 0.7)
    before = layer.rgba.copy()
    out = apply_tone(layer, PortraitAdjust())
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(layer.rgba, before)
    assert np.array_equal(out.rgba, layer.rgba)
    assert out.rgba.dtype == np.float32 and (out.x, out.y) == (0, 0)


def test_exposure_linear_expected_and_alpha_unchanged() -> None:
    layer = _layer(0.5, size=8)
    layer.rgba[0, 0, 3] = 0.25
    out = apply_tone(layer, PortraitAdjust(exposure_ev=1.0))
    expected = float(linear_to_srgb(np.array([srgb_to_linear(np.float32(0.5)) * 2.0], dtype=np.float32))[0])
    interior = out.rgba[4, 4, :3]
    assert np.allclose(interior, expected, atol=2e-4)
    dark = apply_tone(layer, PortraitAdjust(exposure_ev=-1.0))
    assert dark.rgba[4, 4, 0] < 0.5
    assert out.rgba[0, 0, 3] == pytest.approx(0.25)
    assert out.rgba[0, 0, 3] == layer.rgba[0, 0, 3]


def test_contrast_pushes_midtones_apart_or_together() -> None:
    layer = _layer(0.3, 0.7)
    more = apply_tone(layer, PortraitAdjust(contrast=0.3))
    less = apply_tone(layer, PortraitAdjust(contrast=-0.3))
    assert more.rgba[8, 2, 0] < 0.3 and more.rgba[8, 20, 0] > 0.7
    assert less.rgba[8, 2, 0] > 0.3 and less.rgba[8, 20, 0] < 0.7
    assert more.rgba[8, 2, 1] == pytest.approx(more.rgba[8, 2, 0], abs=1e-6)


def test_shadows_highlights_whites_blacks_affect_correct_regions() -> None:
    layer = _layer(0.2, 0.8)
    dark = (8, 2)
    bright = (8, 20)

    def vals(adjust, key):
        out = apply_tone(layer, adjust)
        return out.rgba[dark][:3].mean(), out.rgba[bright][:3].mean()

    d, b = vals(PortraitAdjust(shadows=0.6), "shadows")
    assert 0.0 < b - 0.8 < d - 0.2
    d, b = vals(PortraitAdjust(highlights=0.6), "highlights")
    assert 0.0 < d - 0.2 < b - 0.8
    d, b = vals(PortraitAdjust(whites=0.6), "whites")
    assert 0.0 < d - 0.2 < b - 0.8
    d, b = vals(PortraitAdjust(blacks=0.6), "blacks")
    assert 0.0 < b - 0.8 < d - 0.2
    d2, b2 = vals(PortraitAdjust(blacks=-0.6), "blacks_neg")
    assert 0.0 < 0.8 - b2 < 0.2 - d2


def test_gamma_brightens_or_darkens_midtones() -> None:
    layer = _layer(0.5, size=8)
    bright = apply_tone(layer, PortraitAdjust(gamma=1.5))
    dark = apply_tone(layer, PortraitAdjust(gamma=0.7))
    assert bright.rgba[4, 4, 0] == pytest.approx(0.5 ** (1 / 1.5), abs=3e-4)
    assert dark.rgba[4, 4, 0] == pytest.approx(0.5 ** (1 / 0.7), abs=3e-4)
    assert dark.rgba[4, 4, 0] < 0.5 < bright.rgba[4, 4, 0]
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.tone'`。

- [ ] **步骤 3：实现 `scripts/stages/tone.py`**：按接口实现；恒等判断用 `adjust.exposure_ev == 0 and ... and adjust.gamma == 1.0`；最后 `np.clip` 后 `clip_rgb_hue_preserved`，alpha 列直接复制；确保返回 `Layer(rgba=..., x=layer.x, y=layer.y)`。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 5 个用例全 PASS；全量非集成 73 个用例全绿。

---

---

### 任务 9：S4 色彩基础与肤色分档保护 `scripts/stages/color.py`

**文件：**
- 新建：`scripts/stages/color.py`
- 新建：`tests/stages/test_color.py`

**接口：** `apply_color(layer: Layer, adjust: PortraitAdjust, skin_protect: float = 0.35) -> Layer`（compose 传入 `plan.skin.protect`）。只读取 `temperature, tint, saturation, vibrance, hue_shift`；全默认返回独立副本恒等。实现：
1. `mask = skin_mask(rgb)`（非肤色严格 0）。
2. 白平衡（当 `temperature != 0 or tint != 0`）：`gains = white_balance_gains(temperature, tint)`；`wb = linear_to_srgb(srgb_to_linear(rgb) * gains)`；逐像素混合权重 `w1 = 1 - 0.3 * skin_protect * mask`；`rgb = rgb + (wb - rgb) * w1[...,None]`（**肤色永不屏蔽白平衡**）。
3. 饱和/自然饱和/色相（任一非 0）：转 Lab `(L,a,b)`；`chroma = hypot(a,b)`；`factor = 1 + saturation + vibrance * clip(1 - chroma / 100, 0, 1)`；`θ = radians(hue_shift)`；`a2 = factor*(a*cosθ - b*sinθ)`；`b2 = factor*(a*sinθ + b*cosθ)`；转回 RGB（L 不变）；混合权重 `w2 = 1 - 0.7 * skin_protect * mask`；`rgb = rgb + (adj - rgb) * w2[...,None]`。
4. `clip_rgb_hue_preserved`，float32 输出，alpha 原样复制，不修改输入。`skin_protect` 由调用方按设计默认 0.35；本函数不读取 `adjust` 的其它字段。

- [ ] **步骤 1：写失败测试 `tests/stages/test_color.py`**

```python
import math

import numpy as np
import pytest

from scripts.core import Layer, rgb_to_lab, skin_mask
from scripts.params import PortraitAdjust
from scripts.stages.color import apply_color


def _two_tone(left, right, size=12):
    rgba = np.zeros((size, size * 2, 4), dtype=np.float32)
    rgba[..., 3] = 1.0
    rgba[:, :size, :3] = left
    rgba[:, size:, :3] = right
    return Layer(rgba=rgba, x=0, y=0)


def _chroma(rgb):
    lab = rgb_to_lab(np.asarray([[rgb]], dtype=np.float32))
    return float(np.hypot(lab[0, 0, 1], lab[0, 0, 2]))


def _dist(a, b):
    return float(np.abs(a - b).sum())


SKIN = (0.80, 0.58, 0.47)
GRAY = (0.5, 0.5, 0.5)
BLUE = (0.2, 0.3, 0.7)


def test_default_and_other_fields_are_ignored() -> None:
    layer = _two_tone(SKIN, GRAY)
    before = layer.rgba.copy()
    out = apply_color(layer, PortraitAdjust())
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(layer.rgba, before) and np.array_equal(out.rgba, layer.rgba)
    out2 = apply_color(layer, PortraitAdjust(exposure_ev=1.0, contrast=0.5, sharpness=0.4))
    assert np.array_equal(out2.rgba, layer.rgba)


def test_skin_mask_is_zero_on_gray_and_blue() -> None:
    img = np.zeros((8, 24, 3), dtype=np.float32)
    img[:, :8] = SKIN
    img[:, 8:16] = GRAY
    img[:, 16:] = BLUE
    mask = skin_mask(img)
    assert mask[:, :8].mean() > 0.8
    assert float(mask[:, 8:].max()) == 0.0


def test_white_balance_warming_is_attenuated_but_not_blocked_on_skin() -> None:
    layer = _two_tone(SKIN, GRAY)
    orig = layer.rgba[6, 3, :3].copy()
    orig_gray = layer.rgba[6, 20, :3].copy()
    adjust = PortraitAdjust(temperature=60.0)
    free = apply_color(layer, adjust, skin_protect=0.0)
    prot = apply_color(layer, adjust, skin_protect=0.35)
    skin_free = free.rgba[6, 3, :3]
    skin_prot = prot.rgba[6, 3, :3]
    assert skin_free[0] > orig[0] and skin_free[2] < orig[2]
    assert skin_prot[0] > orig[0] and skin_prot[2] < orig[2]
    assert _dist(skin_prot, orig) < _dist(skin_free, orig)
    assert not np.allclose(skin_prot, orig, atol=0.01)
    assert np.allclose(prot.rgba[6, 20, :3], free.rgba[6, 20, :3], atol=1e-5)
    assert _dist(prot.rgba[6, 20, :3], orig_gray) > 0.05


def test_saturation_protection_strength_is_two_tier_and_non_skin_unchanged() -> None:
    layer = _two_tone(SKIN, GRAY)
    orig_skin = layer.rgba[6, 3, :3]
    orig_gray = layer.rgba[6, 20, :3]
    adjust = PortraitAdjust(saturation=1.0)
    free = apply_color(layer, adjust, skin_protect=0.0)
    full = apply_color(layer, adjust, skin_protect=1.0)
    assert _chroma(free.rgba[6, 3, :3]) > _chroma(full.rgba[6, 3, :3]) > _chroma(orig_skin)
    assert _dist(full.rgba[6, 3, :3], orig_skin) < _dist(free.rgba[6, 3, :3], orig_skin)
    assert _dist(full.rgba[6, 3, :3], orig_skin) > 0.02
    assert np.allclose(full.rgba[6, 20, :3], free.rgba[6, 20, :3], atol=1e-5)
    assert _chroma(full.rgba[6, 20, :3]) > _chroma(orig_gray)
    assert np.allclose(layer.rgba[6, 3, :3], orig_skin)


def test_vibrance_prefers_low_chroma_colors() -> None:
    low = (0.45, 0.50, 0.60)
    high = (0.10, 0.25, 0.90)
    layer = _two_tone(low, high)
    out = apply_color(layer, PortraitAdjust(vibrance=0.8), skin_protect=0.0)
    gain_low = _chroma(out.rgba[6, 3, :3]) / _chroma(low)
    gain_high = _chroma(out.rgba[6, 18, :3]) / _chroma(high)
    assert gain_low > gain_high > 1.0
    assert np.allclose(out.rgba[6, 3, 3], 1.0)


def test_hue_shift_rotates_lab_hue_and_preserves_chroma() -> None:
    blue = (0.25, 0.45, 0.75)
    layer = _two_tone(blue, GRAY)
    out = apply_color(layer, PortraitAdjust(hue_shift=30.0), skin_protect=1.0)
    lab0 = rgb_to_lab(np.asarray([[blue]], dtype=np.float32))[0, 0]
    lab1 = rgb_to_lab(out.rgba[6, 3, :3].reshape(1, 1, 3))[0, 0]
    h0 = math.atan2(lab0[2], lab0[1])
    h1 = math.atan2(lab1[2], lab1[1])
    dh = (h1 - h0 + math.pi) % (2 * math.pi) - math.pi
    assert dh == pytest.approx(math.radians(30.0), abs=math.radians(3.0))
    assert float(np.hypot(lab1[1], lab1[2])) == pytest.approx(float(np.hypot(lab0[1], lab0[2])), rel=0.05)
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.color'`。

- [ ] **步骤 3：实现 `scripts/stages/color.py`**：按接口实现；`rgb_to_lab` / `lab_to_rgb` 用 `core` 工具，Lab 转换前先 `clip_rgb_hue_preserved`；`wb` 计算后先限幅再混合；角度用弧度；恒等判断只看 `temperature/tint/saturation/vibrance/hue_shift`。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 6 个用例全 PASS；全量非集成 79 个用例全绿。

---

---

### 任务 10：S5 选择性肤色调整 `scripts/stages/skin.py`

**文件：**
- 新建：`scripts/stages/skin.py`
- 新建：`tests/stages/test_skin.py`

**接口：** `apply_skin(layer: Layer, skin: SkinAdjust) -> Layer`。只读取 `temperature, hue_shift, saturation, luminance` 与肤色蒙版；`protect` 不参与本阶段。全默认或 `skin_mask(rgb).max() <= 0` 返回独立副本恒等。实现（先算候选、最后按蒙版精确混合，保证非肤色区逐像素不变）：
1. `mask = skin_mask(origin_rgb)`；`cand = origin_rgb`。
2. 若 `temperature != 0`：`cand = clip_rgb_hue_preserved(linear_to_srgb(srgb_to_linear(cand) * white_balance_gains(temperature, 0.0)))`。
3. 若 `hue_shift/saturation/luminance` 任一非 0：`lab = rgb_to_lab(cand)`；`L2 = L + 100*luminance`；`f = 1 + saturation`；`θ = radians(hue_shift)`；`a2 = f*(a*cosθ - b*sinθ)`；`b2 = f*(a*sinθ + b*cosθ)`；`cand = clip_rgb_hue_preserved(lab_to_rgb(stack(L2,a2,b2)))`。
4. `out_rgb = origin_rgb + (cand - origin_rgb) * mask[..., None]`（mask 为 0 的像素严格等于原值；蒙版为 soft 过渡，内部≈1 时应用完整调整）；alpha 原样复制。输出 float32。

- [ ] **步骤 1：写失败测试 `tests/stages/test_skin.py`**

```python
import math

import numpy as np
import pytest

from scripts.core import Layer, rgb_to_lab
from scripts.params import SkinAdjust
from scripts.stages.skin import apply_skin


SKIN = (0.80, 0.58, 0.47)
BLUE = (0.20, 0.30, 0.70)


def _skin_layer(size=16):
    rgba = np.zeros((size, size, 4), dtype=np.float32)
    rgba[..., :3] = SKIN
    rgba[..., 3] = 1.0
    rgba[0, 0, 3] = 0.5
    return Layer(rgba=rgba, x=3, y=4)


def _two_tone(size=16):
    rgba = np.zeros((size, size * 2, 4), dtype=np.float32)
    rgba[..., 3] = 1.0
    rgba[:, :size, :3] = SKIN
    rgba[:, size:, :3] = BLUE
    return Layer(rgba=rgba, x=0, y=0)


def _lab(rgb):
    return rgb_to_lab(np.asarray([[rgb]], dtype=np.float32))[0, 0]


def test_default_identity_and_no_mutation() -> None:
    layer = _skin_layer()
    before = layer.rgba.copy()
    out = apply_skin(layer, SkinAdjust())
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(layer.rgba, before) and np.array_equal(out.rgba, layer.rgba)


def test_temperature_warms_skin_and_preserves_alpha() -> None:
    layer = _skin_layer()
    out = apply_skin(layer, SkinAdjust(temperature=30.0))
    before = layer.rgba[8, 8, :3]
    after = out.rgba[8, 8, :3]
    assert (after[0] - after[2]) > (before[0] - before[2]) + 0.02
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])
    assert (out.x, out.y) == (layer.x, layer.y)
    assert np.array_equal(layer.rgba, _skin_layer().rgba)


def test_luminance_saturation_and_hue_shift_on_full_skin() -> None:
    layer = _skin_layer().rgba
    base = (layer[..., :3].copy(), layer[..., 3].copy())
    L0 = _lab(SKIN)[0]
    lum = apply_skin(Layer(layer.copy(), 0, 0), SkinAdjust(luminance=0.2))
    L1 = _lab(lum.rgba[8, 8, :3])[0]
    assert L1 - L0 == pytest.approx(20.0, abs=1.5)
    sat = apply_skin(Layer(layer.copy(), 0, 0), SkinAdjust(saturation=0.3))
    lab0, lab1 = _lab(SKIN), _lab(sat.rgba[8, 8, :3])
    assert np.hypot(lab1[1], lab1[2]) > np.hypot(lab0[1], lab0[2]) + 1.0
    hue = apply_skin(Layer(layer.copy(), 0, 0), SkinAdjust(hue_shift=10.0))
    lab2 = _lab(hue.rgba[8, 8, :3])
    dh = (math.atan2(lab2[2], lab2[1]) - math.atan2(lab0[2], lab0[1]) + math.pi) % (2 * math.pi) - math.pi
    assert dh == pytest.approx(math.radians(10.0), abs=math.radians(2.0))
    assert np.array_equal(layer[..., :3], base[0]) and np.array_equal(layer[..., 3], base[1])


def test_non_skin_neighbor_is_exactly_untouched() -> None:
    layer = _two_tone()
    adjust = SkinAdjust(temperature=30.0, hue_shift=10.0, saturation=0.3, luminance=0.2)
    out = apply_skin(layer, adjust)
    assert np.array_equal(out.rgba[:, 16:, :3], layer.rgba[:, 16:, :3])
    assert np.array_equal(out.rgba[:, 16:, 3], layer.rgba[:, 16:, 3])
    assert not np.allclose(out.rgba[8, 6, :3], layer.rgba[8, 6, :3], atol=0.02)
    assert np.array_equal(out.rgba[:, :16, 3], layer.rgba[:, :16, 3])
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.skin'`。

- [ ] **步骤 3：实现 `scripts/stages/skin.py`**：按接口实现；`cand` 全图计算、最后乘蒙版；肤色遮罩为 0 时提前恒等；`np.clip` 与 `clip_rgb_hue_preserved` 兜底。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 4 个用例全 PASS；全量非集成 83 个用例全绿。

---

---

### 任务 11：S6 环境色融入 `scripts/stages/ambient.py`

**文件：**
- 新建：`scripts/stages/ambient.py`
- 新建：`tests/stages/test_ambient.py`

**接口：** `apply_ambient(layer: Layer, ambient: AmbientAdjust, context: ColorContext) -> Layer`。只读取 `strength, color, shadows_strength, shadows_color`；两者强度都 ≤0 返回独立副本恒等。实现：
- `hl = ambient.color or context.highlight_color`；`sh = ambient.shadows_color or context.shadow_color`；
- `L = clip(0.2126R+0.7152G+0.0722B, 0, 1)`（编码域亮度权重）；`wh = L**1.5`、`ws = (1-L)**1.5`；`ah = clip(strength*wh, 0, 1)`；`as = clip(shadows_strength*ws, 0, 1)`；
- `lin = srgb_to_linear(rgb)`；若 `strength>0`：`lin = lin*(1-ah[...,None]) + srgb_to_linear(hl)*ah[...,None]`；若 `shadows_strength>0`：`lin = lin*(1-as[...,None]) + srgb_to_linear(sh)*as[...,None]`；
- `clip_rgb_hue_preserved(linear_to_srgb(lin))`，float32，alpha 副本，输入不可变。

- [ ] **步骤 1：写失败测试 `tests/stages/test_ambient.py`**

```python
import numpy as np
import pytest

from scripts.core import ColorContext, Layer
from scripts.params import AmbientAdjust
from scripts.stages.ambient import apply_ambient


CTX = ColorContext(
    highlight_color=(0.10, 0.90, 0.10),
    shadow_color=(0.90, 0.10, 0.10),
    dominant_color=(0.20, 0.20, 0.80),
)


def _two_tone(size=16):
    rgba = np.zeros((size, size * 2, 4), dtype=np.float32)
    rgba[..., 3] = 1.0
    rgba[:, :size, :3] = 0.15
    rgba[:, size:, :3] = 0.85
    rgba[1, 1, 3] = 0.5
    return Layer(rgba=rgba, x=2, y=3)


def test_default_identity_copy() -> None:
    layer = _two_tone()
    before = layer.rgba.copy()
    out = apply_ambient(layer, AmbientAdjust(), CTX)
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(layer.rgba, before) and np.array_equal(out.rgba, layer.rgba)


def test_highlights_tint_bright_pixels_more_than_dark() -> None:
    layer = _two_tone()
    out = apply_ambient(layer, AmbientAdjust(strength=0.5, color=(0.9, 0.2, 0.2)), CTX)
    dark0 = layer.rgba[8, 4, :3]
    dark1 = out.rgba[8, 4, :3]
    bright0 = layer.rgba[8, 20, :3]
    bright1 = out.rgba[8, 20, :3]
    gain_dark = (dark1[0] - dark1[2]) - (dark0[0] - dark0[2])
    gain_bright = (bright1[0] - bright1[2]) - (bright0[0] - bright0[2])
    assert gain_bright > gain_dark + 0.05
    assert gain_dark >= 0.0
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])


def test_shadows_tint_dark_pixels_more_than_bright() -> None:
    layer = _two_tone()
    out = apply_ambient(layer, AmbientAdjust(shadows_strength=0.6, shadows_color=(0.1, 0.2, 0.9)), CTX)
    dark0 = layer.rgba[8, 4, :3]
    dark1 = out.rgba[8, 4, :3]
    bright0 = layer.rgba[8, 20, :3]
    bright1 = out.rgba[8, 20, :3]
    gain_dark = (dark1[2] - dark1[0]) - (dark0[2] - dark0[0])
    gain_bright = (bright1[2] - bright1[0]) - (bright0[2] - bright0[0])
    assert gain_dark > gain_bright + 0.05
    assert gain_bright >= 0.0
    assert dark1[2] > dark0[2]


def test_null_colors_fall_back_to_context_and_are_linear() -> None:
    layer = _two_tone()
    fallback = apply_ambient(layer, AmbientAdjust(strength=0.4, shadows_strength=0.4), CTX)
    explicit = apply_ambient(
        layer,
        AmbientAdjust(
            strength=0.4, color=CTX.highlight_color,
            shadows_strength=0.4, shadows_color=CTX.shadow_color,
        ),
        CTX,
    )
    assert np.allclose(fallback.rgba, explicit.rgba, atol=1e-6)
    assert fallback.rgba.dtype == np.float32
    assert fallback.rgba[..., :3].min() >= 0.0 and fallback.rgba[..., :3].max() <= 1.0
    assert (fallback.x, fallback.y) == (layer.x, layer.y)
    assert not np.allclose(fallback.rgba[8, 20, :3], layer.rgba[8, 20, :3])
    assert not np.allclose(fallback.rgba[8, 4, :3], layer.rgba[8, 4, :3])
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.ambient'`。

- [ ] **步骤 3：实现 `scripts/stages/ambient.py`**：按接口实现；颜色可为 tuple（来自 params 或测试直接构造）；`clip_rgb_hue_preserved` 输出限幅；alpha 复制。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 4 个用例全 PASS；全量非集成 87 个用例全绿。

---

---

### 任务 12：S7 方向性重打光 `scripts/stages/relight.py`（线性光 dodge/burn 保留形体）

**文件：**
- 新建：`scripts/stages/relight.py`
- 新建：`tests/stages/test_relight.py`

**接口：** `apply_relight(layer: Layer, relight: RelightAdjust) -> Layer`。`not enabled or strength <= 0` 返回独立副本恒等。实现（线性光、保形体的低强度 dodge/burn）：
- `h,w = alpha.shape`；坐标 `X = linspace(-1,1,w)`（行向量）、`Y = linspace(-1,1,h)`（列向量）；**光源方位角（来向）** `a=radians(angle_deg)`；朝光向量 `(dx,dy)=(sin a, -cos a)`（0°=正上、90°=右、-90°=左、180°=下）；`g = X*dx + Y*dy`（-1~1）。
- 形体系数 `form`：编码域亮度 `lum = 0.2126R+0.7152G+0.0722B`；`base = gaussian_filter(lum, sigma=max(2.0, 0.08*max(h,w)))`；`mean = mean(base[alpha >= 0.5])`（空则全图均值，最小 1e-4）；`form = clip(base / max(mean, 1e-4), 0.6, 1.4)`。
- `ev = clip(0.5 * strength * g * form, -0.5, 0.5)`；`lin = srgb_to_linear(rgb) * (2.0 ** ev)[...,None]`；`clip_rgb_hue_preserved(linear_to_srgb(lin))`；alpha 复制；输出 float32。
- 注：仅用 `enabled/angle_deg/strength`；不允许对包围盒做“单侧线性渐变滤镜”（必须经过 `form` 并在线性光完成）。

- [ ] **步骤 1：写失败测试 `tests/stages/test_relight.py`**

```python
import numpy as np
import pytest

from scripts.core import Layer
from scripts.params import RelightAdjust
from scripts.stages.relight import apply_relight


def _gray_layer(h=40, w=48, value=0.5):
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., :3] = value
    rgba[..., 3] = 1.0
    return Layer(rgba=rgba, x=0, y=0)


def _disabled(layer, angle=90.0, strength=0.8):
    return apply_relight(layer, RelightAdjust(enabled=False, angle_deg=angle, strength=strength))


def test_disabled_or_zero_strength_is_identity() -> None:
    layer = _gray_layer()
    before = layer.rgba.copy()
    for adjust in (
        RelightAdjust(),
        RelightAdjust(enabled=True, angle_deg=90.0, strength=0.0),
        RelightAdjust(enabled=False, angle_deg=-45.0, strength=1.0),
    ):
        out = apply_relight(layer, adjust)
        assert out is not layer and out.rgba is not layer.rgba
        assert np.array_equal(out.rgba, layer.rgba)
    assert np.array_equal(layer.rgba, before)
    assert out.rgba.dtype == np.float32


def test_light_source_direction_angle_semantics() -> None:
    layer = _gray_layer(40, 48, 0.5)
    right = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=90.0, strength=0.8)).rgba[..., 0]
    left = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=-90.0, strength=0.8)).rgba[..., 0]
    assert right[:, 40:].mean() > right[:, :8].mean() + 0.03
    assert left[:, :8].mean() > left[:, 40:].mean() + 0.03
    top = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=0.0, strength=0.8)).rgba[..., 0]
    bottom = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=180.0, strength=0.8)).rgba[..., 0]
    assert top[:8, :].mean() > top[32:, :].mean() + 0.03
    assert bottom[32:, :].mean() > bottom[:8, :].mean() + 0.03
    # 中间列/行接近不变（g≈0）
    assert right[20, 24] == pytest.approx(0.5, abs=0.01)


def test_form_preserves_shading_and_modulates_exposure() -> None:
    rgba = np.zeros((60, 40, 4), dtype=np.float32)
    rgba[:30, :, :3] = 0.15
    rgba[30:, :, :3] = 0.70
    rgba[..., 3] = 1.0
    layer = Layer(rgba=rgba, x=0, y=0)
    out = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=90.0, strength=0.8))
    top_gain = out.rgba[10, 36, 0] - 0.15
    bottom_gain = out.rgba[50, 36, 0] - 0.70
    assert bottom_gain > top_gain + 0.02
    assert out.rgba[50, 36, 0] > out.rgba[10, 36, 0] + 0.3
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])
    assert np.array_equal(rgba, layer.rgba)


def test_strength_is_monotonic_and_bounded() -> None:
    layer = _gray_layer(40, 48, 0.5)
    weak = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=90.0, strength=0.2))
    strong = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=90.0, strength=0.8))
    assert strong.rgba[20, 44, 0] > weak.rgba[20, 44, 0] > 0.5
    assert strong.rgba[20, 3, 0] < weak.rgba[20, 3, 0] < 0.5
    for out in (weak, strong):
        rgb = out.rgba[..., :3]
        assert rgb.min() >= 0.0 and rgb.max() <= 1.0
        assert out.rgba.dtype == np.float32
        assert (out.x, out.y) == (layer.x, layer.y)
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.relight'`。

- [ ] **步骤 3：实现 `scripts/stages/relight.py`**：按接口实现；`g`、`form` 用 float32 即可但 `gaussian_filter` 前转 float64（返回后转回）；`ev` 用 `np.clip(..., -0.5, 0.5)`；坐标轴用 `np.linspace(-1.0, 1.0, w, dtype=np.float32)` 与列向量；0° 对应 `dy=-1`。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 4 个用例全 PASS；全量非集成 91 个用例全绿。

---

---

### 任务 13：S8 大气雾感 `scripts/stages/atmosphere.py`（线性光 veiling glare + 纵向渐变）

**文件：**
- 新建：`scripts/stages/atmosphere.py`
- 新建：`tests/stages/test_atmosphere.py`

**接口：** `apply_atmosphere(layer: Layer, atmosphere: AtmosphereAdjust, context: ColorContext) -> Layer`。`strength <= 0` 返回独立副本恒等。实现：
- `color = atmosphere.color or context.dominant_color`；`h,w = alpha.shape`；`Y = (np.arange(h, dtype=np.float32) + 0.5) / h`（0~1 行中心）；`ygrad = clip(1 + gradient * (2*Y - 1), 0, 1)`（渐变 0 → 全 1；正 → 下方更浓；负 → 上方更浓）。
- `k = (strength * ygrad * 0.8)[:, None, None]`；`lin = srgb_to_linear(rgb)`；`fog = srgb_to_linear(np.asarray(color, dtype=np.float32))`；`lin = lin*(1-k) + fog*k`；`clip_rgb_hue_preserved(linear_to_srgb(lin))`；alpha 副本；输入不可变。仅用 `strength/color/gradient`。

- [ ] **步骤 1：写失败测试 `tests/stages/test_atmosphere.py`**

```python
import numpy as np
import pytest

from scripts.core import ColorContext, Layer, rgb_to_lab
from scripts.params import AtmosphereAdjust
from scripts.stages.atmosphere import apply_atmosphere


CTX = ColorContext(
    highlight_color=(0.95, 0.85, 0.6),
    shadow_color=(0.15, 0.2, 0.35),
    dominant_color=(0.35, 0.5, 0.75),
)


def _checker(h=24, w=32):
    yy, xx = np.indices((h, w))
    pattern = (((xx // 4) + (yy // 4)) % 2).astype(np.float32)
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., :3] = pattern[..., None] * 0.6 + 0.2
    rgba[..., 3] = 1.0
    rgba[2, 2, 3] = 0.4
    return Layer(rgba=rgba, x=1, y=1)


def test_zero_strength_is_identity_copy() -> None:
    layer = _checker()
    before = layer.rgba.copy()
    out = apply_atmosphere(layer, AtmosphereAdjust(), CTX)
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(out.rgba, layer.rgba) and np.array_equal(layer.rgba, before)
    out2 = apply_atmosphere(layer, AtmosphereAdjust(strength=0.0, color=(1.0, 0.0, 0.0), gradient=1.0), CTX)
    assert np.array_equal(out2.rgba, layer.rgba)


def test_fog_reduces_contrast_and_lifts_dark_areas_in_linear_light() -> None:
    layer = _checker()
    out = apply_atmosphere(layer, AtmosphereAdjust(strength=0.8, color=(0.8, 0.8, 0.8)), CTX)
    L0 = rgb_to_lab(layer.rgba[..., :3])[..., 0]
    L1 = rgb_to_lab(out.rgba[..., :3])[..., 0]
    assert L1.std() < L0.std() * 0.8
    dark = L0 < np.median(L0)
    assert L1[dark].mean() > L0[dark].mean() + 3.0
    assert np.allclose(out.rgba[..., 3], layer.rgba[..., 3])
    assert out.rgba[..., :3].min() >= 0.0 and out.rgba[..., :3].max() <= 1.0
    assert np.array_equal(layer.rgba, _checker().rgba)


def test_gradient_controls_vertical_fog_distribution() -> None:
    rgba = np.zeros((40, 16, 4), dtype=np.float32)
    rgba[..., :3] = 0.2
    rgba[..., 3] = 1.0
    layer = Layer(rgba, 0, 0)
    white = (1.0, 1.0, 1.0)
    down = apply_atmosphere(layer, AtmosphereAdjust(strength=0.6, color=white, gradient=1.0), CTX)
    assert down.rgba[-4:, :, :3].mean() > down.rgba[:4, :, :3].mean() + 0.25
    up = apply_atmosphere(layer, AtmosphereAdjust(strength=0.6, color=white, gradient=-1.0), CTX)
    assert up.rgba[:4, :, :3].mean() > up.rgba[-4:, :, :3].mean() + 0.25
    flat = apply_atmosphere(layer, AtmosphereAdjust(strength=0.6, color=white, gradient=0.0), CTX)
    assert flat.rgba[0, 8, 0] == pytest.approx(flat.rgba[-1, 8, 0], abs=1e-5)
    assert down.rgba[0, 8, 0] < flat.rgba[0, 8, 0]
    assert down.rgba[-1, 8, 0] == pytest.approx(flat.rgba[-1, 8, 0], abs=1e-4)


def test_null_color_uses_context_dominant_color() -> None:
    layer = _checker()
    auto = apply_atmosphere(layer, AtmosphereAdjust(strength=0.4), CTX)
    explicit = apply_atmosphere(
        layer, AtmosphereAdjust(strength=0.4, color=CTX.dominant_color), CTX
    )
    assert np.allclose(auto.rgba, explicit.rgba, atol=1e-6)
    assert not np.allclose(auto.rgba[..., :3], layer.rgba[..., :3], atol=0.01)
    assert auto.rgba.dtype == np.float32
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.atmosphere'`。

- [ ] **步骤 3：实现 `scripts/stages/atmosphere.py`**：按接口实现；`ygrad` 用 float32 后用 `np.clip`；颜色转 `np.asarray(color, dtype=np.float32)`；`fog` 先 clip 0~1；`k` 预广播为 `(h,1,1)`。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 4 个用例全 PASS；全量非集成 95 个用例全绿。

---

---

### 任务 14：S9 蒙版与边缘处理 `scripts/stages/edges.py`

**文件：**
- 新建：`scripts/stages/edges.py`
- 新建：`tests/stages/test_edges.py`

**接口：** `apply_edges(layer: Layer, edge: EdgeAdjust) -> Layer`。全默认返回独立副本恒等。固定顺序：`matte_cleanup → choke_px → feather_px → decontaminate`；alpha 与 RGB 处理如下：
1. **matte_cleanup**（`edge.matte_cleanup > 0`）：`low = 0.02 + 0.2 * matte_cleanup`；`alpha[alpha < low] = 0`；`labels, n = label(alpha > 0)`（4 邻域即可），统计各连通块面积，保留 `area >= max_area * 0.05 * matte_cleanup` 的块，其余 `alpha = 0`。
2. **choke_px**（`choke_px > 0`）：`solid = alpha > 0.5`；`dist = distance_transform_edt(solid)`；`alpha = alpha * clip(dist - choke_px, 0, 1)`。
3. **feather_px**（`feather_px > 0`）：`alpha = clip(gaussian_filter(alpha, sigma=feather_px / 2.0), 0, 1)`。
4. **decontaminate**（`decontaminate > 0`）：`solid = alpha > 0.5`；`dist_in = distance_transform_edt(solid)`；`band_w = 2.0 + 4.0 * decontaminate`；`band = solid & (dist_in <= band_w)`；`core = solid & (dist_in > band_w)`；`s = band_w / 2.0`；`wsum = gaussian_filter(core.astype(float32), sigma=s)`；`ref = gaussian_filter(rgb * core[...,None], sigma=(s, s, 0)) / max(wsum, 1e-4)[...,None]`；`weight = decontaminate * band * clip((band_w - dist_in + 1) / band_w, 0, 1)`；`rgb = rgb*(1-weight[...,None]) + ref*weight[...,None]`（核心内部不变，边缘带用内侧前景色替换，去旧背景色/白边）。alpha 不变。
- 每步都产生新数组或就地处理内部副本，绝不修改 `layer.rgba`；输出 float32；未知字段/默认字段无操作。

- [ ] **步骤 1：写失败测试 `tests/stages/test_edges.py`**

```python
import numpy as np
import pytest
from scipy.ndimage import distance_transform_edt, gaussian_filter

from scripts.core import Layer
from scripts.params import EdgeAdjust
from scripts.stages.edges import apply_edges


def _square(size=30, lo=5, hi=25):
    rgba = np.zeros((size, size, 4), dtype=np.float32)
    rgba[lo:hi, lo:hi, :3] = 0.5
    rgba[lo:hi, lo:hi, 3] = 1.0
    return Layer(rgba=rgba, x=2, y=3)


def test_default_is_identity_copy_and_no_mutation() -> None:
    layer = _square()
    before = layer.rgba.copy()
    out = apply_edges(layer, EdgeAdjust())
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(out.rgba, layer.rgba) and np.array_equal(layer.rgba, before)
    out2 = apply_edges(layer, EdgeAdjust(choke_px=0, feather_px=0, decontaminate=0, matte_cleanup=0))
    assert np.array_equal(out2.rgba, layer.rgba)


def test_choke_uses_distance_field_from_alpha_half() -> None:
    layer = _square()
    alpha_in = layer.rgba[..., 3]
    out = apply_edges(layer, EdgeAdjust(choke_px=2.0))
    expected = np.clip(distance_transform_edt(alpha_in > 0.5) - 2.0, 0.0, 1.0) * alpha_in
    assert np.allclose(out.rgba[..., 3], expected, atol=1e-6)
    out_alpha = out.rgba[..., 3]
    ys, xs = np.where(out_alpha > 0.5)
    assert (ys.min(), ys.max(), xs.min(), xs.max()) == (7, 22, 7, 22)
    assert out_alpha[5, 5] == 0.0 and out_alpha[15, 15] == 1.0
    assert np.array_equal(out.rgba[..., :3], layer.rgba[..., :3])


def test_feather_widens_transition_with_strength() -> None:
    layer = _square(size=40, lo=10, hi=30)
    original = layer.rgba[..., 3]
    assert not np.any((original > 0.05) & (original < 0.95))
    out4 = apply_edges(layer, EdgeAdjust(feather_px=4.0))
    out10 = apply_edges(layer, EdgeAdjust(feather_px=10.0))
    semi4 = np.sum((out4.rgba[..., 3] > 0.05) & (out4.rgba[..., 3] < 0.95))
    semi10 = np.sum((out10.rgba[..., 3] > 0.05) & (out10.rgba[..., 3] < 0.95))
    assert semi10 > semi4 > 0
    assert out4.rgba[..., 3].min() >= 0.0 and out4.rgba[..., 3].max() <= 1.0
    assert np.allclose(out4.rgba[..., 3], gaussian_filter(original, sigma=2.0), atol=1e-5)


def test_decontaminate_pulls_inner_foreground_color_into_edge_band() -> None:
    rgba = np.zeros((40, 40, 4), dtype=np.float32)
    rgba[8:32, 8:32, :3] = (1.0, 1.0, 1.0)  # 模拟旧白背景污染
    rgba[8:32, 8:32, 3] = 1.0
    rgba[11:29, 11:29, :3] = (0.80, 0.55, 0.40)  # 内侧真实前景色
    layer = Layer(rgba, 0, 0)
    before = layer.rgba.copy()
    out = apply_edges(layer, EdgeAdjust(decontaminate=1.0))
    assert np.array_equal(layer.rgba, before)
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])
    skin = np.array((0.80, 0.55, 0.40), dtype=np.float32)
    edge_before = layer.rgba[8, 20, :3]
    edge_after = out.rgba[8, 20, :3]
    assert np.abs(edge_after - skin).sum() < np.abs(edge_before - skin).sum() * 0.3
    assert edge_after[1] < 0.65
    assert np.allclose(out.rgba[20, 20, :3], skin, atol=1e-4)
    edge2 = out.rgba[20, 31, :3]
    assert np.abs(edge2 - skin).sum() < np.abs(layer.rgba[20, 31, :3] - skin).sum() * 0.3


def test_matte_cleanup_removes_faint_residue_and_tiny_islands() -> None:
    rgba = np.zeros((40, 40, 4), dtype=np.float32)
    rgba[10:30, 10:30, :3] = 0.5
    rgba[10:30, 10:30, 3] = 1.0
    rgba[2, 2, 3] = 0.02
    rgba[35:37, 33:35, :3] = 0.5
    rgba[35:37, 33:35, 3] = 1.0
    layer = Layer(rgba, 0, 0)
    out = apply_edges(layer, EdgeAdjust(matte_cleanup=0.5))
    alpha = out.rgba[..., 3]
    assert alpha[2, 2] == 0.0
    assert np.all(alpha[35:37, 33:35] == 0.0)
    assert np.all(alpha[10:30, 10:30] == 1.0)
    assert np.all(alpha[9, :] == 0.0) and np.all(alpha[:, 9] == 0.0)
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.edges'`。

- [ ] **步骤 3：实现 `scripts/stages/edges.py`**：按接口顺序实现；`scipy.ndimage.label` 用默认 4 邻域（`structure=np.ones((3,3))` 也可，但面积过滤逻辑一致）；每步必须对 alpha/rgb 的本地副本操作并转 float32；`decontaminate` 内 `lambda w: np.maximum(w, 1e-4)` 防止除零；注意 gaussian_filter 对 `(H,W,3)` 的 sigma 用 `(s, s, 0)`。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 5 个用例全 PASS；全量非集成 100 个用例全绿。

---

---

### 任务 15：S10 质感 `scripts/stages/texture.py`（clarity/锐化/景深/亮度相关颗粒）

**文件：**
- 新建：`scripts/stages/texture.py`
- 新建：`tests/stages/test_texture.py`

**接口：** `apply_texture(layer: Layer, adjust: PortraitAdjust, seed: int = 0) -> Layer`（**S10 在 S9 清边之后执行**）。只读取 `clarity, sharpness, dof_blur_px, dof_focus_y, dof_range, grain_strength, grain_size_px`；全默认返回独立副本恒等。顺序与公式：
1. **clarity/sharpness**（任一非 0）：`lab = rgb_to_lab(rgb)`；取 `L`（0~100）。clarity：`sigma = max(2.0, 0.02*max(h,w))`；`L += clarity * (L - gaussian_filter(L, sigma=sigma)) * 2.0`。sharpness：`L += sharpness * (L - gaussian_filter(L, sigma=1.0)) * 2.0`（先 clarity 后 sharpness）；`L = clip(L,0,100)`；转回 RGB 并 `clip_rgb_hue_preserved`。
2. **景深**（`dof_blur_px > 0`）：`sigma = dof_blur_px / 2.0`；`blurred = gaussian_filter(rgb, sigma=(sigma, sigma, 0))`；行坐标 `y = (arange(h)+0.5)/h`；`focus = dof_focus_y`；`half = dof_range / 2.0`；`excess = max(0, |y - focus| - half)`；`denom = max(1e-6, 0.5 - half)`；`t = clip(excess / denom, 0, 1)`；`w = t*t*(3 - 2*t)`（`(h,1,1)`）；`rgb = rgb*(1-w) + blurred*w`（焦内 `w=0` 保持原像素；越远越模糊并在 t≥1 达到最大模糊）。
3. **颗粒**（`grain_strength > 0`）：`rng = np.random.default_rng(seed)`；`sigma_g = max(0.0, (grain_size_px - 1.0) * 0.75)`；生成 `raw_mono = rng.standard_normal((h,w))`、`raw_chroma = rng.standard_normal((h,w,3))`；若 `sigma_g > 0` 各自 `gaussian_filter(..., sigma=(sigma_g, sigma_g))`（chroma 对每通道同样平滑）；`mono` 除以其标准差（最小 1e-6），`chroma = chroma - chroma.mean(axis=2, keepdims=True)` 并除以其标准差；编码亮度 `lum = clip(0.2126R+0.7152G+0.0722B,0,1)`；`factor = 0.4 + 1.2*(1 - lum)`（暗部更明显）；`amp = 0.06 * grain_strength`（**使用独立 RNG 流，不消耗外部随机状态**）；`rgb = rgb + amp*(factor[...,None]*mono[...,None] + 0.2*chroma)`；`clip_rgb_hue_preserved`。
- 输出 float32，alpha 原样复制；不修改输入；同输入+同 seed 结果逐位一致。

- [ ] **步骤 1：写失败测试 `tests/stages/test_texture.py`**

```python
import numpy as np
import pytest
from scipy.ndimage import gaussian_filter

from scripts.core import Layer
from scripts.params import PortraitAdjust
from scripts.quality import compute_stats
from scripts.stages.texture import apply_texture


def _checker(h=60, w=40):
    yy, xx = np.indices((h, w))
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., 0] = ((xx + yy) % 2) * 0.8 + 0.1
    rgba[..., 1] = rgba[..., 0]
    rgba[..., 2] = rgba[..., 0]
    rgba[..., 3] = 1.0
    rgba[0, 0, 3] = 0.5
    return Layer(rgba=rgba, x=1, y=2)


def _split(a=0.3, b=0.7, h=40, w=40):
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[:, :w // 2, :3] = a
    rgba[:, w // 2:, :3] = b
    rgba[..., 3] = 1.0
    return Layer(rgba, 0, 0)


def _mad(noise):
    return float(np.mean(np.abs(noise)))


def test_default_and_non_texture_fields_are_identity() -> None:
    layer = _checker()
    before = layer.rgba.copy()
    out = apply_texture(layer, PortraitAdjust(), seed=1)
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(out.rgba, layer.rgba) and np.array_equal(layer.rgba, before)
    out2 = apply_texture(layer, PortraitAdjust(exposure_ev=1.0, temperature=50.0), seed=3)
    assert np.array_equal(out2.rgba, layer.rgba)


def test_clarity_creates_local_overshoot_and_sharpness_changes_gradient_energy() -> None:
    layer = _split()
    out = apply_texture(layer, PortraitAdjust(clarity=0.8))
    assert out.rgba[..., :3].max() > layer.rgba[..., :3].max() + 0.02
    assert out.rgba[..., :3].min() < layer.rgba[..., :3].min() - 0.02
    assert out.rgba[20, 5, 0] == pytest.approx(0.3, abs=0.02)
    checker = _checker()
    flat_px = compute_stats(checker.rgba[..., :3])["sharpness"]
    more = apply_texture(checker, PortraitAdjust(sharpness=0.8))
    less = apply_texture(checker, PortraitAdjust(sharpness=-0.8))
    assert compute_stats(more.rgba[..., :3])["sharpness"] > flat_px * 1.1
    assert compute_stats(less.rgba[..., :3])["sharpness"] < flat_px * 0.9
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])


def test_dof_keeps_focus_region_and_blurs_far_rows() -> None:
    layer = _checker(60, 40)
    out = apply_texture(
        layer,
        PortraitAdjust(dof_blur_px=20.0, dof_focus_y=0.25, dof_range=0.5),
    )
    x_in = layer.rgba[..., 0]
    x_out = out.rgba[..., 0]
    # 焦点 0.25、范围 0.5 → 行 0..30 在内；第 0..19 行完全在焦内
    assert np.allclose(x_out[:20], x_in[:20], atol=1e-6)
    assert np.allclose(out.rgba[:20, :, :3], layer.rgba[:20, :, :3], atol=1e-6)
    def hf(arr):
        return float(np.mean(np.diff(arr, axis=1) ** 2))
    assert hf(x_out[50:60]) < hf(x_in[50:60]) * 0.05
    assert hf(x_out[:10]) == pytest.approx(hf(x_in[:10]), rel=1e-5)
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])


def test_grain_is_luminance_dependent_seeded_and_size_correlated() -> None:
    rgba = np.zeros((64, 64, 4), dtype=np.float32)
    rgba[:, :32, :3] = 0.15
    rgba[:, 32:, :3] = 0.85
    rgba[..., 3] = 1.0
    rgba[0, 0, 3] = 0.6
    layer = Layer(rgba, 0, 0)
    adjust = PortraitAdjust(grain_strength=0.5, grain_size_px=1.0)
    out1 = apply_texture(layer, adjust, seed=42)
    out2 = apply_texture(layer, adjust, seed=42)
    out3 = apply_texture(layer, adjust, seed=43)
    assert np.array_equal(out1.rgba, out2.rgba)
    assert not np.array_equal(out1.rgba, out3.rgba)
    noise = out1.rgba[..., 0] - layer.rgba[..., 0]
    dark_mad = _mad(noise[6:58, 6:26])
    bright_mad = _mad(noise[6:58, 38:58])
    assert dark_mad > bright_mad * 1.5
    assert dark_mad > 0.005
    assert np.array_equal(out1.rgba[..., 3], layer.rgba[..., 3])
    assert np.array_equal(layer.rgba, rgba)

    uniform = Layer(np.full((64, 64, 4), 0.5, dtype=np.float32), 0, 0)
    fine = apply_texture(uniform, PortraitAdjust(grain_strength=0.5, grain_size_px=1.0), seed=7)
    coarse = apply_texture(uniform, PortraitAdjust(grain_strength=0.5, grain_size_px=4.0), seed=7)
    n_fine = fine.rgba[..., 0] - 0.5
    n_coarse = coarse.rgba[..., 0] - 0.5
    def corr(n):
        return float(np.corrcoef(n[:, :-1].ravel(), n[:, 1:].ravel())[0, 1])
    assert corr(n_coarse) > corr(n_fine) + 0.2
    assert np.all(np.isfinite(fine.rgba)) and np.all(np.isfinite(coarse.rgba))
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.texture'`。

- [ ] **步骤 3：实现 `scripts/stages/texture.py`**：按接口实现；注意 `gaussian_filter` 对 G 通道 sigma 用 `(sigma_g, sigma_g)`（无第三维）；`rgb_to_lab`/`lab_to_rgb` 后裁剪；颗粒必须用局部 `np.random.default_rng(seed)`（禁止 `np.random.seed` 全局状态）；clarity/sharpness 与 dof/grain 均不得改 alpha；保持 `Layer(..., x=layer.x, y=layer.y)`。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 4 个用例全 PASS；全量非集成 104 个用例全绿。

---

---

### 任务 16：S11 环境光渗边与轮廓光 `scripts/stages/lighting_edges.py`（采样 B1 局部 + 线性光 screen）

**文件：**
- 新建：`scripts/stages/lighting_edges.py`
- 新建：`tests/stages/test_lighting_edges.py`

**接口：** `apply_lighting_edges(layer: Layer, light_wrap: LightWrapAdjust, rim_light: RimLightAdjust, background_rgb: np.ndarray, context: ColorContext) -> Layer`。两组均未启用或强度 ≤0 时返回独立副本恒等；只修改 `layer.rgba` 的 RGB，**alpha 不变**，不修改入参与 `background_rgb`。实现：
- `lin = srgb_to_linear(rgb)`；`h,w = alpha.shape`；`inside = alpha >= 0.5`；`dist_in = distance_transform_edt(inside)`（空前景时全 0）。
- **light_wrap**（`enabled and strength>0`）：对 `background_rgb` 做高斯模糊 `sigma = max(width_px/2, 0.5)`（按 `(h,w,3)` 语义，实际 `gaussian_filter(bg, sigma=(sigma, sigma, 0))`）；按图层画布坐标 `(layer.y + i, layer.x + j)` 采样模糊后的 B（越界像素 `valid=False`，采样索引先 clip 防越界）；`band = clip((width_px - dist_in + 1) / width_px, 0, 1) * alpha * valid`；`w_eff = clip(strength * band, 0, 1)`；`bg_lin = srgb_to_linear(sample)`；`screen = 1 - (1-lin)*(1-bg_lin)`；`lin = lin*(1-w_eff) + screen*w_eff`。**禁止**读取 `context.highlight_color` 作为渗边色；左右背景不同则左右边缘颜色不同；`dist_in > width_px` 的中心不受影响。
- **rim_light**（`enabled and strength>0`）：颜色 `c = rim_light.color or context.highlight_color`（`np.asarray(c,float32)`，clip 0~1）；`a=radians(angle_deg)`；朝光向量 `(dx,dy)=(sin a, -cos a)`；`X=linspace(-1,1,w)`、`Y=linspace(-1,1,h)`；`pos = clip(X[None,:]*dx + Y[:,None]*dy, 0, 1)`（只有朝光侧正权重）；`band = clip((width_px - dist_in + 1)/width_px, 0, 1) * alpha`；`w_eff = clip(strength * band * pos, 0, 1)`；`c_lin = srgb_to_linear(c)`；`screen = 1 - (1-lin)*(1-c_lin)`；`lin = lin*(1-w_eff) + screen*w_eff`（在 light_wrap 结果上叠加）。
- 输出 `clip_rgb_hue_preserved(linear_to_srgb(lin))`，float32，`Layer(..., layer.x, layer.y)`。

- [ ] **步骤 1：写失败测试 `tests/stages/test_lighting_edges.py`**

```python
import numpy as np
import pytest

from scripts.core import ColorContext, Layer
from scripts.params import LightWrapAdjust, RimLightAdjust
from scripts.stages.lighting_edges import apply_lighting_edges


CTX = ColorContext(
    highlight_color=(0.10, 0.90, 0.10),
    shadow_color=(0.30, 0.20, 0.10),
    dominant_color=(0.50, 0.50, 0.50),
)


def _block_layer(x=0, y=0):
    # 带 10px 透明边距的 60x60 图层，中间 40x40 不透明中性灰（alpha 全 1 的输入是错的）
    rgba = np.zeros((60, 60, 4), dtype=np.float32)
    rgba[10:50, 10:50, :3] = 0.5
    rgba[10:50, 10:50, 3] = 1.0
    rgba[0, 0, 3] = 0.3
    return Layer(rgba=rgba, x=x, y=y)


def _dual_bg(h=60, w=80):
    bg = np.empty((h, w, 3), dtype=np.float32)
    bg[:, :w // 2] = (0.85, 0.10, 0.10)
    bg[:, w // 2:] = (0.10, 0.20, 0.90)
    return bg


def test_disabled_is_identity_copy() -> None:
    layer = _block_layer()
    bg = _dual_bg()
    before = layer.rgba.copy()
    out = apply_lighting_edges(layer, LightWrapAdjust(), RimLightAdjust(), bg, CTX)
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(out.rgba, layer.rgba) and np.array_equal(layer.rgba, before)
    out2 = apply_lighting_edges(
        layer,
        LightWrapAdjust(enabled=False, strength=0.8, width_px=12),
        RimLightAdjust(enabled=False, strength=0.8, width_px=8),
        bg, CTX,
    )
    assert np.array_equal(out2.rgba, layer.rgba)


def test_light_wrap_samples_blurred_per_side_background_colors() -> None:
    layer = _block_layer(x=10, y=0)  # 前景块画布 x=20..60，跨越 B 的 x=40 分界
    bg = _dual_bg()
    bg_before = bg.copy()
    out = apply_lighting_edges(
        layer, LightWrapAdjust(enabled=True, strength=0.8, width_px=12),
        RimLightAdjust(), bg, CTX,
    )
    assert np.array_equal(bg, bg_before)
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])
    left_edge = out.rgba[30, 10, :3]
    right_edge = out.rgba[30, 49, :3]
    center = out.rgba[30, 30, :3]
    assert left_edge[0] > left_edge[2] + 0.1
    assert right_edge[2] > right_edge[0] + 0.1
    assert np.allclose(center, layer.rgba[30, 30, :3], atol=1e-4)
    assert not np.allclose(out.rgba[15, 15, :3], layer.rgba[15, 15, :3], atol=0.02)
    # 部分出画的图层也不崩溃，越界不能采样到垃圾
    off = _block_layer(x=-5, y=-5)
    out_off = apply_lighting_edges(off, LightWrapAdjust(enabled=True, strength=0.5, width_px=10), RimLightAdjust(), bg, CTX)
    assert np.all(np.isfinite(out_off.rgba)) and np.array_equal(out_off.rgba[..., 3], off.rgba[..., 3])


def test_rim_light_only_brightens_light_facing_side() -> None:
    layer = _block_layer()
    bg = np.full((60, 60, 3), 0.5, dtype=np.float32)
    right = apply_lighting_edges(
        layer, LightWrapAdjust(),
        RimLightAdjust(enabled=True, strength=0.9, angle_deg=90.0, width_px=8, color=(1.0, 1.0, 1.0)),
        bg, CTX,
    )
    assert right.rgba[30, 49, 0] > layer.rgba[30, 49, 0] + 0.15
    assert np.allclose(right.rgba[30, 10, :3], layer.rgba[30, 10, :3], atol=1e-4)
    assert np.allclose(right.rgba[30, 30, :3], layer.rgba[30, 30, :3], atol=1e-4)
    top = apply_lighting_edges(
        layer, LightWrapAdjust(),
        RimLightAdjust(enabled=True, strength=0.9, angle_deg=0.0, width_px=8, color=(1.0, 1.0, 1.0)),
        bg, CTX,
    )
    assert top.rgba[10, 30, 0] > layer.rgba[10, 30, 0] + 0.15
    assert np.allclose(top.rgba[49, 30, :3], layer.rgba[49, 30, :3], atol=1e-4)


def test_rim_null_color_uses_context_highlight_and_alpha_unchanged() -> None:
    layer = _block_layer()
    before = layer.rgba.copy()
    bg = np.full((60, 60, 3), 0.5, dtype=np.float32)
    adjust = RimLightAdjust(enabled=True, strength=0.9, angle_deg=90.0, width_px=8, color=None)
    auto = apply_lighting_edges(layer, LightWrapAdjust(), adjust, bg, CTX)
    explicit = apply_lighting_edges(
        layer, LightWrapAdjust(), RimLightAdjust(enabled=True, strength=0.9, angle_deg=90.0, width_px=8, color=CTX.highlight_color), bg, CTX
    )
    assert np.allclose(auto.rgba, explicit.rgba, atol=1e-6)
    assert auto.rgba[30, 49, 1] > auto.rgba[30, 49, 0] + 0.1
    assert np.array_equal(layer.rgba, before)
    assert np.array_equal(auto.rgba[..., 3], layer.rgba[..., 3])
    assert auto.rgba[..., :3].min() >= 0.0 and auto.rgba[..., :3].max() <= 1.0
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.lighting_edges'`。

- [ ] **步骤 3：实现 `scripts/stages/lighting_edges.py`**：按接口实现；`dist_in` 在 alpha 全 0 时保持 0；`sample` 用 `blurred[np.ix_(np.clip(ys, 0, bg_h-1), np.clip(xs, 0, bg_w-1))]` 并对越界 `valid` 置 0；`band` 需同时乘 `alpha` 与 `valid`；禁止新增 `color` 参数到 light_wrap；所有颜色运算在线性光完成后再 `linear_to_srgb` + `clip_rgb_hue_preserved`。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 4 个用例全 PASS；全量非集成 108 个用例全绿。

---

---

### 任务 17：S12 阴影与倒影 `scripts/stages/shadows.py`（乘法衰减场 + 倒影图层）

**文件：**
- 新建：`scripts/stages/shadows.py`
- 新建：`tests/stages/test_shadows.py`

**接口：** `build_shadow_layers(layer: Layer, background_size: tuple[int, int], contact: ContactShadowAdjust, cast: CastShadowAdjust, reflection: ReflectionAdjust, context: ColorContext) -> ShadowLayers`。纯生成函数：不修改 `layer`；`context` 保留签名（当前不用）。`background_size=(W,H)`。三种效果全部关闭时返回 `ShadowLayers(None, None)`。

**实现规格（必须按此物理结构）：**
- 设 `rgba=layer.rgba`（h,w），`alpha=rgba[...,3]`，`solid=alpha>=0.5`。
- **接触阴影**（`contact.enabled`）：对每一列 j，若该列有 solid，取最低 foreground 行 `r_bottom(j)=max{r: solid[r,j]}`；在字段局部坐标 `(pad + j, pad + r_bottom(j) + round(offset_y_px))` 置 1 得到 footprint 源图 `src`（**由真实轮廓底部逐列生成，不是固定椭圆/矩形**）；`sigma = max(contact.blur_px/2, 0.5)`，`g = gaussian_filter(src, sigma=sigma)`，若 `g.max()>0` 则 `att_contact = g / g.max() * contact.opacity`，否则全 0。
- **投射阴影**（`cast.enabled`）：长度 `L = cast.length_ratio * h`；**光源方位角（来向）** `a=radians(cast.angle_deg)`，影向 `(sx,sy)=(-sin a, cos a)`（光从右来 90° → 影向左 `sx=-1`；光从正上 0° → 影向下 `sy=+1`）。对每个 solid 像素 `(row,col)`：`hgt = (bottom_local - row) / max(1.0, h - 1)`（`bottom_local=max row of solid`；脚底 hgt=0，头顶接近 1）；`travel = hgt * L`；投影点 `(pad + row + sy*travel, pad + col + sx*travel)` 四舍五入并 clip 到字段范围；累加权重 `1 - 0.7*hgt`（远端源强更弱）。得到 `cast_src`。沿影向距离 `dist_along = (rr - (pad+bottom_local))*sy + (cc - (pad+mean_col_bottom))*sx`，`t = clip(dist_along/max(L,1e-6), 0, 1)` 生成 2D 网格。三级模糊：`s0=max(cast.blur_px/2,0.5)`，对 `cast_src` 分别 `gaussian_filter(..., sigma=0.5*s0 / 1.0*s0 / 2.0*s0)` 得 `b0,b1,b2`；`blurred=(1-t)^2*b0 + 2t(1-t)*b1 + t^2*b2`；`fade=1-0.75*t`；`raw=blurred*fade`；若 `raw.max()>0` 则 `att_cast=raw/raw.max()*cast.opacity`，否则全 0。**远端更虚（更大 sigma）且更淡（更小权重与 fade）**。
- 字段区域：`pad = ceil(max((contact.blur_px*3 + abs(contact.offset_y_px) + 2) if contact.enabled else 0, (L + cast.blur_px*3 + 2) if cast.enabled else 0, 2)) + 2`；`x0=layer.x-pad, y0=layer.y-pad, w_r=w+2*pad, h_r=h+2*pad`。`att = 1 - (1-att_contact)*(1-att_cast)`（未启用的项为 0），`clip(att,0,1)` float32；若接触或投射任一启用则 `attenuation=ShadowField(atten=att, x=x0, y=y0)`，否则 None（solid 为空时也返回全 0 字段，不崩溃）。
- **倒影**（`reflection.enabled`）：
  1. 垂直翻转 `rgba[::-1]`（顶部=原脚部）；纵向压缩到 `h_squash=max(1, round(h*reflection.squash))`：按行双线性重采样（`src_y=(dst_y+0.5)*h/h_squash - 0.5` clip 到 `[0,h-1]`）得到 `h_squash × w` RGBA；
  2. 可见高度 `h_vis=max(1, round(h*reflection.length_ratio))`，取压缩结果**顶部** `take=min(h_squash,h_vis)` 行（不足 `h_vis` 不补齐，最终高度为 `take`）；
  3. **预乘** `premul_rgb=rgb*alpha`，对 `[premul_rgb, alpha]` 做渐进模糊：`t_row=linspace(0,1,take)`（单行取 0），三个级别 `sn=max(0.3,0.25*blur_px)`、`sm=max(0.5,0.6*blur_px)`、`sf=max(0.8,1.2*blur_px)`，各自 `gaussian_filter(..., sigma=(s,s,0))`；按行权重 `(1-t)^2 / 2t(1-t) / t^2` 混合；再反预乘 `rgb = premul_blur / max(alpha_blur,1e-6)`（alpha≈0 处 rgb=0）；`clip` rgb 0~1、alpha 0~1；
  4. 渐隐与不透明度：`fade_row = 1 - reflection.fade * t_row`；`alpha_final = clip(alpha_blur * reflection.opacity * fade_row[:,None], 0, 1)`；位置 `x=layer.x, y=layer.y + h`（**紧贴人像底边正下方**）；
  5. `reflection.surface_rect` 非 null 时：归一化 `(x0,y0,x1,y1)` → 像素边界 `rx0=round(x0*W), ry0=round(y0*H), rx1=round(x1*W), ry1=round(y1*H)`；倒影图层像素画布坐标满足 `rx0<=X<rx1` 且 `ry0<=Y<ry1` 才保留，否则该像素 `alpha_final=0`、rgb=0；若最终 `alpha_final.max() <= 1e-6` 返回 None，否则 `reflection=Layer(rgba=float32, x=layer.x, y=layer.y+h)`。
- 返回 `ShadowLayers(attenuation=..., reflection=...)`。

- [ ] **步骤 1：写失败测试 `tests/stages/test_shadows.py`**

```python
import numpy as np
import pytest

from scripts.core import ColorContext, Layer, ShadowField, ShadowLayers
from scripts.params import CastShadowAdjust, ContactShadowAdjust, ReflectionAdjust
from scripts.stages.shadows import build_shadow_layers


CTX = ColorContext(
    highlight_color=(0.8, 0.8, 0.8), shadow_color=(0.1, 0.1, 0.2),
    dominant_color=(0.4, 0.4, 0.5),
)


def _block(w=40, h=60, x=20, y=10):
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., :3] = 0.5
    rgba[..., 3] = 1.0
    return Layer(rgba=rgba, x=x, y=y)


def _val(field: ShadowField, cx: int, cy: int) -> float:
    r, c = cy - field.y, cx - field.x
    if r < 0 or c < 0 or r >= field.atten.shape[0] or c >= field.atten.shape[1]:
        return 0.0
    return float(field.atten[r, c])


def _centroid(field: ShadowField):
    r, c = np.indices(field.atten.shape)
    w = field.atten.astype(np.float64)
    s = w.sum()
    return float((w * c).sum() / s) + field.x, float((w * r).sum() / s) + field.y


def _window_row_std(field: ShadowField, cx0: int, cx1: int, cy0: int, cy1: int) -> float:
    c0, c1 = max(0, cx0 - field.x), min(field.atten.shape[1], cx1 - field.x)
    r0, r1 = max(0, cy0 - field.y), min(field.atten.shape[0], cy1 - field.y)
    patch = field.atten[r0:r1, c0:c1].astype(np.float64)
    rows = np.arange(r0, r1)[:, None] + field.y
    total = patch.sum()
    if total <= 0:
        return 0.0
    mean = (rows * patch).sum() / total
    var = (((rows - mean) ** 2) * patch).sum() / total
    return float(np.sqrt(max(var, 0.0)))


def test_all_disabled_returns_empty_shadow_layers() -> None:
    layer = _block()
    before = layer.rgba.copy()
    out = build_shadow_layers(layer, (200, 200), ContactShadowAdjust(), CastShadowAdjust(), ReflectionAdjust(), CTX)
    assert isinstance(out, ShadowLayers)
    assert out.attenuation is None and out.reflection is None
    assert np.array_equal(layer.rgba, before)


def test_contact_shadow_uses_real_bottom_footprint_and_fades_away() -> None:
    layer = _block(w=40, h=60, x=20, y=10)
    contact = ContactShadowAdjust(enabled=True, opacity=0.5, blur_px=10.0, offset_y_px=4.0)
    out = build_shadow_layers(layer, (160, 160), contact, CastShadowAdjust(), ReflectionAdjust(), CTX)
    field = out.attenuation
    assert field is not None and out.reflection is None
    assert field.atten.dtype == np.float32
    assert field.atten.min() >= 0.0 and field.atten.max() <= 1.0
    near = _val(field, 40, 73)  # 底边 y=10+59=69，再 offset +4
    far = _val(field, 40, 104)
    side = _val(field, 100, 73)
    assert near > 0.3 and near <= 0.5 + 1e-4
    assert far < near * 0.1
    assert side < near * 0.5
    # 轮廓每列都生成 footprint：底部左右两列脚下也应有明显衰减
    assert _val(field, 21, 73) > 0.15 and _val(field, 58, 73) > 0.15
    assert np.array_equal(layer.rgba, _block().rgba)


def test_cast_shadow_direction_falloff_and_progressive_blur() -> None:
    layer = _block(w=30, h=50, x=80, y=40)
    base = CastShadowAdjust(enabled=True, angle_deg=90.0, length_ratio=1.0, opacity=0.5, blur_px=6.0)
    right_to_left = build_shadow_layers(layer, (220, 220), ContactShadowAdjust(), base, ReflectionAdjust(), CTX).attenuation
    assert right_to_left is not None
    cx, cy = _centroid(right_to_left)
    assert cx < 85.0 and abs(cy - 89.0) < 5.0
    left_to_right = build_shadow_layers(
        layer, (220, 220), ContactShadowAdjust(),
        CastShadowAdjust(enabled=True, angle_deg=-90.0, length_ratio=1.0, opacity=0.5, blur_px=6.0),
        ReflectionAdjust(), CTX,
    ).attenuation
    assert left_to_right is not None
    cx2, _ = _centroid(left_to_right)
    assert cx2 > 105.0
    top_light = build_shadow_layers(
        layer, (220, 220), ContactShadowAdjust(),
        CastShadowAdjust(enabled=True, angle_deg=0.0, length_ratio=1.0, opacity=0.5, blur_px=6.0),
        ReflectionAdjust(), CTX,
    ).attenuation
    assert top_light is not None
    cx3, cy3 = _centroid(top_light)
    assert cy3 > 95.0 and abs(cx3 - 94.5) < 6.0
    near_peak = float(right_to_left.atten[:, (80 - right_to_left.x):(96 - right_to_left.x)].max())
    far_slice = right_to_left.atten[:, (38 - right_to_left.x):(58 - right_to_left.x)]
    assert far_slice.max() < near_peak * 0.8
    near_std = _window_row_std(right_to_left, 86, 96, 70, 115)
    far_std = _window_row_std(right_to_left, 42, 52, 70, 115)
    assert far_std > near_std * 1.05


def test_reflection_flipped_squashed_faded_below_bottom() -> None:
    rgba = np.zeros((60, 40, 4), dtype=np.float32)
    rgba[..., 3] = 1.0
    rgba[:45, :, :3] = (0.8, 0.2, 0.2)
    rgba[45:, :, :3] = (0.2, 0.2, 0.8)
    layer = Layer(rgba, x=20, y=20)
    ref = ReflectionAdjust(enabled=True, opacity=0.5, length_ratio=0.5, blur_px=8.0, fade=0.8, squash=0.8)
    out = build_shadow_layers(layer, (150, 200), ContactShadowAdjust(), CastShadowAdjust(), ref, CTX)
    assert out.attenuation is None and out.reflection is not None
    r = out.reflection
    assert (r.x, r.y) == (20, 80) and r.rgba.shape == (30, 40, 4)
    assert r.rgba[..., 3].min() >= 0.0 and r.rgba[..., 3].max() <= 0.5 + 1e-3
    near_alpha = float(r.rgba[3, 20, 3])
    far_alpha = float(r.rgba[25, 20, 3])
    assert near_alpha > far_alpha * 1.8 > 0.0
    assert r.rgba[3, 20, 2] > r.rgba[3, 20, 0]  # 近端为翻转后的原底部蓝色
    assert r.rgba[27, 20, 0] > r.rgba[27, 20, 2]  # 远端露出翻转后的原上部红色
    assert np.array_equal(layer.rgba, rgba)


def test_reflection_surface_rect_and_opacity_zero_returns_none() -> None:
    layer = _block(w=40, h=60, x=20, y=20)
    ref = ReflectionAdjust(enabled=True, opacity=0.5, length_ratio=0.5, blur_px=6.0, fade=0.85, squash=0.8, surface_rect=(0.0, 0.5, 0.5, 1.0))
    out = build_shadow_layers(layer, (100, 100), ContactShadowAdjust(), CastShadowAdjust(), ref, CTX)
    r = out.reflection
    assert r is not None
    assert float(r.rgba[:, 35, 3].max()) == 0.0
    assert float(r.rgba[25:, :, 3].max()) == 0.0  # 画布 y>=100 超出 surface_rect
    assert r.rgba[5, 5, 3] > 0.0
    empty = build_shadow_layers(
        layer, (100, 100), ContactShadowAdjust(), CastShadowAdjust(),
        ReflectionAdjust(enabled=True, opacity=0.0, surface_rect=None), CTX,
    )
    assert empty.reflection is None
```

- [ ] **步骤 2：运行确认失败（红）** → 预期 `No module named 'scripts.stages.shadows'`。

- [ ] **步骤 3：实现 `scripts/stages/shadows.py`**：按接口规格实现；建议拆 `_contact_attenuation`、`_cast_attenuation`、`_build_reflection` 私有函数；`np.add.at` 累加投影前必须 `np.rint(...).astype(int)` 后 `clip` 到字段索引范围；字段 `atten` 必须 `astype(np.float32)`；倒影双线性重采样写 `_resample_rows(rgba, out_h)` 辅助；模糊前预乘、模糊后反预乘；`surface_rect` 位置掩码用 `np.arange` 广播，不要漏掉越界裁切；检查 `opacity=0` 返回 None。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 5 个用例全 PASS（若倒影/投射阴影数值预期与实现不符，先手算复核测试预期；确属测试预期错误时记录理由修正测试，**不得为测试硬编特判**）；全量非集成 113 个用例全绿。

---

---

### 任务 18：S13 合成编排 `scripts/compose.py`（线性光合成 + `compose_pixels` 固定顺序）

**文件：**
- 新建：`scripts/compose.py`（本任务先实现 `compose_layers`、`compose_pixels`；任务 19 再在同一文件追加 `compose_images` 与 `main`）
- 新建：`tests/test_compose.py`

**接口：**
- `compose_layers(background_rgb: np.ndarray, layer: Layer, shadows: ShadowLayers) -> np.ndarray`（S13 像素合成，纯函数）：
  1. `bg_lin = srgb_to_linear(background_rgb.astype(np.float32))`（H×W×3）。
  2. 若有 `shadows.attenuation`：把 `atten` 按画布偏移 `(x,y)` 贴到全零画布（越界裁剪，x/y 可为负）得 `att_canvas`；`bg_lin *= (1.0 - att_canvas)[..., None]`（**线性光乘法衰减**，B 纹理保留）。
  3. 若有 `shadows.reflection`：`a = ref_alpha * layer_valid`（直接按 `(x,y)` 贴到画布并裁剪越界）；`bg_lin = bg_lin * (1-a[...,None]) + srgb_to_linear(ref_rgb) * a[...,None]`（**倒影在人像之下**）。
  4. 人像 `layer`：alpha-over `bg_lin = bg_lin*(1-a) + srgb_to_linear(layer_rgb)*a`（同样裁剪越界）。
  5. 返回 `clip_rgb_hue_preserved(linear_to_srgb(bg_lin))`，float32；不修改任何入参。
  - 共享辅助：`_paste_alpha(alpha, x, y, canvas_hw)`、`_paste_rgb(rgb, x, y, canvas_hw)`（越界裁剪写入临时画布，索引用 `np.clip` 计算目标/源区间，勿用负索引切片）。
- `compose_pixels(portrait: np.ndarray, background: np.ndarray, plan: ComposePlan, seed: int = 0, roi: tuple[float,float,float,float] | None = None) -> dict`（S1~S14 固定顺序编排）：
  1. `b1 = apply_background_grade(background, plan.background_grade)`（S1）；
  2. `mask = _roi_mask(b1.shape[:2], roi)`（给了 roi 时布尔掩码，否则 `None`）；`context = color_context(b1, mask=mask)`（**必须在 S1 之后**，基于 B1 与 ROI）；
  3. `placed_before = place_portrait(portrait, (b1.shape[1], b1.shape[0]), plan.placement)`（S2）；
  4. 依次（顺序不可调换）：
     `layer = apply_tone(placed_before, plan.portrait_adjust)`（S3）→
     `layer = apply_color(layer, plan.portrait_adjust, skin_protect=plan.skin.protect)`（S4）→
     `layer = apply_skin(layer, plan.skin)`（S5）→
     `layer = apply_ambient(layer, plan.ambient, context)`（S6）→
     `layer = apply_relight(layer, plan.relight)`（S7）→
     `layer = apply_atmosphere(layer, plan.atmosphere, context)`（S8）→
     `layer = apply_edges(layer, plan.edge)`（S9）→
     `layer = apply_texture(layer, plan.portrait_adjust, seed=seed)`（S10）→
     `layer = apply_lighting_edges(layer, plan.light_wrap, plan.rim_light, b1, context)`（S11）→
     `shadows = build_shadow_layers(layer, (b1.shape[1], b1.shape[0]), plan.contact_shadow, plan.cast_shadow, plan.reflection, context)`（S12）；
  5. `rgb = compose_layers(b1, layer, shadows)`（S13）；
  6. `metrics = evaluate_match(placed_before, layer, b1, rgb, roi=roi)`（S14；**调前=仅放置后的 A，调后=S11 后的 A**）；
  7. 返回 `{"rgb": rgb, "match_metrics": metrics, "background": b1, "placed_before": placed_before, "layer": layer, "shadows": shadows, "warnings": scene_warnings(plan)}`。
  - 模块导入约定（供 monkeypatch 测试）：`from scripts import quality` 不必要；`evaluate_match` 直接 `from scripts.quality import evaluate_match`；各阶段函数均 `from scripts.stages.<模块> import <函数>` 绑定到 `scripts.compose` 模块命名空间；`color_context` 绑定为 `from scripts.core import color_context`。调用时一律通过本模块全局名（便于测试替换）。
  - 全套参数业务错误（如 `check_scene`）不在此函数内检查（S0 门禁在 `compose_images` 最先执行；`check_scene` 也在本文件导入供任务 19 使用）。

- [ ] **步骤 1：写失败测试 `tests/test_compose.py`**

```python
import numpy as np
import pytest

from scripts import compose as compose_module
from scripts.core import (
    Layer, ShadowField, ShadowLayers, clip_rgb_hue_preserved, linear_to_srgb, srgb_to_linear,
)
from scripts.params import ComposePlan, SceneGuide, SkinAdjust
from scripts.stages.ambient import apply_ambient
from scripts.stages.background import apply_background_grade
from scripts.stages.color import apply_color
from scripts.stages.edges import apply_edges
from scripts.stages.lighting_edges import apply_lighting_edges
from scripts.stages.placement import place_portrait
from scripts.stages.relight import apply_relight
from scripts.stages.shadows import build_shadow_layers
from scripts.stages.skin import apply_skin
from scripts.stages.atmosphere import apply_atmosphere
from scripts.stages.texture import apply_texture
from scripts.stages.tone import apply_tone
from scripts.compose import compose_layers, compose_pixels
from tests.helpers import person_rgba


def _plan(**overrides) -> ComposePlan:
    base = dict(scene=SceneGuide(surface="ground", horizon_y=0.2, occlusion_clear=True))
    base.update(overrides)
    return ComposePlan(**base)


def _sample():
    portrait = person_rgba(16, 24, rgb=(0.8, 0.55, 0.45), margin=4)
    bg = np.zeros((80, 80, 3), dtype=np.float32)
    bg[:] = (0.10, 0.30, 0.50)
    return portrait, bg


def _wrap(name, fn, events, calls=None):
    def wrapper(*args, **kwargs):
        events.append(name)
        if calls is not None:
            calls[name] = (args, kwargs)
        return fn(*args, **kwargs)
    return wrapper


def test_compose_layers_attenuation_reflection_portrait_in_linear_light() -> None:
    bg = np.full((10, 12, 3), 0.5, dtype=np.float32)
    atten = np.full((6, 8), 0.5, dtype=np.float32)
    field = ShadowField(atten=atten, x=-1, y=-1)
    ref_rgba = np.zeros((4, 6, 4), dtype=np.float32)
    ref_rgba[..., :3] = (0.9, 0.2, 0.1)
    ref_rgba[..., 3] = 0.5
    ref = Layer(rgba=ref_rgba, x=0, y=0)
    port_rgba = np.zeros((6, 4, 4), dtype=np.float32)
    port_rgba[..., :3] = (0.2, 0.6, 0.3)
    port_rgba[..., 3] = 1.0
    port = Layer(rgba=port_rgba, x=3, y=2)
    bg_before, ref_before, port_before = bg.copy(), ref_rgba.copy(), port_rgba.copy()

    out = compose_layers(bg, port, ShadowLayers(attenuation=field, reflection=ref))

    expected = srgb_to_linear(bg)
    expected[:5, :7] *= 0.5  # field 画布范围 x=-1..6、y=-1..4，可见部分 y 0..4、x 0..6
    ref_lin = srgb_to_linear(ref_rgba[..., :3])
    expected[:4, :6] = expected[:4, :6] * 0.5 + ref_lin * 0.5
    expected[2:8, 3:7] = srgb_to_linear(port_rgba[..., :3])  # alpha=1 的人像盖在倒影与阴影之上
    expected = clip_rgb_hue_preserved(linear_to_srgb(expected))

    assert out.dtype == np.float32 and out.shape == bg.shape
    assert np.allclose(out, expected, atol=1e-5)
    # 人像覆盖处等于人像颜色（倒影/阴影不覆盖人像）
    assert np.allclose(out[2:8, 3:7], port_rgba[..., :3], atol=2e-3)
    # 倒影区域 (0..4, 0..6) 内、人像之外是 B 衰减后与倒影的混合
    r, c = 0, 0
    assert out[r, c, 0] > out[r, c, 1] > out[r, c, 2]
    assert np.array_equal(bg, bg_before) and np.array_equal(ref_rgba, ref_before)
    assert np.array_equal(port_rgba, port_before)


def test_attenuation_multiplies_linear_background_and_preserves_texture() -> None:
    bg = np.zeros((8, 8, 3), dtype=np.float32)
    bg[0::2] = (0.2, 0.2, 0.2)
    bg[1::2] = (0.8, 0.8, 0.8)
    field = ShadowField(atten=np.full((8, 8), 0.5, dtype=np.float32), x=0, y=0)
    layer = Layer(rgba=np.zeros((1, 1, 4), dtype=np.float32), x=0, y=0)
    out = compose_layers(bg, layer, ShadowLayers(attenuation=field, reflection=None))
    expected = linear_to_srgb(srgb_to_linear(bg) * 0.5)
    assert np.allclose(out, expected, atol=1e-5)
    assert out[1::2].mean() > out[0::2].mean() + 0.2
    ratio_lin = srgb_to_linear(out[1::2].mean()) / srgb_to_linear(out[0::2].mean())
    assert ratio_lin == pytest.approx(float(srgb_to_linear(np.float32(0.8)) / srgb_to_linear(np.float32(0.2))), rel=0.02)


def test_compose_pixels_runs_stages_in_fixed_order(monkeypatch) -> None:
    events: list[str] = []
    calls = {}
    patched = {
        "apply_background_grade": apply_background_grade,
        "color_context": compose_module.color_context,
        "place_portrait": place_portrait,
        "apply_tone": apply_tone,
        "apply_color": apply_color,
        "apply_skin": apply_skin,
        "apply_ambient": apply_ambient,
        "apply_relight": apply_relight,
        "apply_atmosphere": apply_atmosphere,
        "apply_edges": apply_edges,
        "apply_texture": apply_texture,
        "apply_lighting_edges": apply_lighting_edges,
        "build_shadow_layers": build_shadow_layers,
        "compose_layers": compose_layers,
        "evaluate_match": compose_module.evaluate_match,
    }
    for name, fn in patched.items():
        monkeypatch.setattr(compose_module, name, _wrap(name, fn, events, calls))
    portrait, bg = _sample()
    result = compose_pixels(portrait, bg, _plan(), seed=5)
    assert events == [
        "apply_background_grade", "color_context", "place_portrait", "apply_tone",
        "apply_color", "apply_skin", "apply_ambient", "apply_relight", "apply_atmosphere",
        "apply_edges", "apply_texture", "apply_lighting_edges", "build_shadow_layers",
        "compose_layers", "evaluate_match",
    ]
    assert set(result) == {
        "rgb", "match_metrics", "background", "placed_before", "layer", "shadows", "warnings",
    }
    # evaluate_match 收到的是：调前=仅放置后图层、调后=S11 后图层、B1、成品
    args, kwargs = calls["evaluate_match"]
    assert args[0] is result["placed_before"] and args[1] is result["layer"]
    assert args[2] is result["background"] and args[3] is result["rgb"]
    assert kwargs.get("roi") is None
    # 传给 S11/S12 的背景是 S1 之后的 B1
    assert calls["apply_lighting_edges"][0][3] is result["background"]
    assert calls["build_shadow_layers"][0][1] == (80, 80)


def test_compose_pixels_default_plan_places_portrait_on_background() -> None:
    portrait, bg = _sample()
    result = compose_pixels(portrait, bg, _plan())
    rgb = result["rgb"]
    assert rgb.shape == (80, 80, 3) and rgb.dtype == np.float32
    assert rgb.min() >= 0.0 and rgb.max() <= 1.0
    assert result["placed_before"].x == 24 and result["placed_before"].y == 26
    assert result["placed_before"].rgba.shape == (48, 32, 4)
    assert np.array_equal(result["background"], bg)
    # 人像之外保持 B 原样
    assert np.allclose(rgb[:20, :20], bg[:20, :20], atol=2e-3)
    assert np.allclose(rgb[78:, 78:], bg[78:, 78:], atol=2e-3)
    # 人像中心为人物颜色（默认参数无调整）
    assert np.allclose(rgb[50, 40], (0.8, 0.55, 0.45), atol=3e-3)
    metrics = result["match_metrics"]
    assert set(metrics) >= {"before", "after", "halo_index", "fringe_chroma_index", "skin_shift_delta_e", "warnings"}
    assert result["warnings"] == []


def test_compose_pixels_roi_context_skin_protect_and_seed(monkeypatch) -> None:
    captured = {}
    real_context = compose_module.color_context
    real_color = apply_color
    real_texture = apply_texture

    def fake_context(rgb, mask=None):
        captured["mask"] = None if mask is None else mask.copy()
        return real_context(rgb, mask=mask)

    def spy_color(layer, adjust, skin_protect=0.35):
        captured["protect"] = skin_protect
        return real_color(layer, adjust, skin_protect=skin_protect)

    def spy_texture(layer, adjust, seed=0):
        captured["seed"] = seed
        return real_texture(layer, adjust, seed=seed)

    monkeypatch.setattr(compose_module, "color_context", fake_context)
    monkeypatch.setattr(compose_module, "apply_color", spy_color)
    monkeypatch.setattr(compose_module, "apply_texture", spy_texture)
    portrait, bg = _sample()
    plan = _plan(skin=SkinAdjust(protect=0.8))
    compose_pixels(portrait, bg, plan, seed=17, roi=(0.25, 0.25, 0.75, 0.75))
    mask = captured["mask"]
    assert mask is not None and mask.dtype == bool and mask.shape == (80, 80)
    assert int(mask.sum()) == 40 * 40
    assert bool(mask[20, 20]) and bool(mask[59, 59])
    assert not bool(mask[0, 0]) and not bool(mask[60, 60]) and not bool(mask[20, 19])
    assert captured["protect"] == pytest.approx(0.8)
    assert captured["seed"] == 17
    # 无 ROI 时上下文用整图（mask=None）
    compose_pixels(portrait, bg, plan, seed=1)
    assert captured["mask"] is None
```

- [ ] **步骤 2：运行确认失败（红）** → `& ".venv\Scripts\python.exe" -m pytest tests/test_compose.py -v`，预期 `No module named 'scripts.compose'`（或 `ImportError`）。

- [ ] **步骤 3：实现 `scripts/compose.py`（本任务部分）**：按接口实现 `_roi_mask`、`_paste_alpha`、`_paste_rgb`、`compose_layers`、`compose_pixels`；`_paste_alpha`/`_paste_rgb` 越界按 `dx0 = max(0, -x)` 等计算源与目标切片并裁剪；`atten` 画布先 `np.zeros((H,W), float32)` 再贴；`layer` alpha 先 `clip(alpha,0,1)`；`compose_layers` 最终 `np.clip` 后再 `clip_rgb_hue_preserved`；`compose_pixels` 调 `evaluate_match(placed_before, layer, b1, rgb, roi=roi)`。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：本文件 5 个用例全 PASS；全量非集成 118 个用例全绿。

---

---

### 任务 19：`compose_images`、CLI、`--report` 与集成测试（`scripts/compose.py` 补全）

**文件：**
- 修改：`scripts/compose.py`（追加 `compose_images`、`main`、导入 `argparse/json/os/sys` 与 `core` 的 I/O/命名函数、`params.load_plan/plan_to_dict`、`inspect_images.parse_roi_text`）
- 新建：`tests/test_compose_cli.py`
- 新建：`tests/test_integration.py`（`@pytest.mark.integration`）

**接口：**
- 文件头部（在导入 `scripts.*` 之前，必须放在最顶部、任何 `from scripts` 导入之前）：

```python
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
```
- `compose_images(portrait_path: Path, background_path: Path, plan: ComposePlan, output_path: Path | None = None, force: bool = False, report_path: Path | None = None, roi: tuple[float,float,float,float] | None = None, seed: int = 0) -> dict`：
  1. **第一步场景门禁**：`errors = check_scene(plan)`；非空则 `raise UserError("场景不兼容，已拒绝合成：" + "；".join(errors))`（此前不写任何文件、不创建目录）。
  2. 校验输入：`portrait_rgba = validate_portrait_file(portrait_path)`；`background_rgb = validate_background_file(background_path)`；记录处理前 `sha_before = {"portrait": sha256_file(portrait_path), "background": sha256_file(background_path)}`。
  3. 输出路径：若 `output_path is not None and output_path.exists() and not force` → `raise UserError(f"输出文件已存在: {output_path}（如需覆盖请使用 --force）")`；然后 `out_path = build_output_path(background_path, output_path, force)`（注意顺序：先做显式输出已存在检查再调 `build_output_path`，消息必须含“已存在”）；再判 `os.path.normcase(str(out_path.resolve()))` 等于 A 或 B 的 `resolve()` → `raise UserError("输出路径不能与输入人像或背景图相同，请更换输出路径")`。
  4. `result = compose_pixels(portrait_rgba, background_rgb, plan, seed=seed, roi=roi)`；`save_png_atomic(result["rgb"], out_path)`。
  5. 写后复核：重新计算 A、B 的 `sha256_file`，与 `sha_before` 不一致 → `raise UserError("原图在合成过程中发生变化，已中止，请检查磁盘或权限")`。
  6. `warnings = list(result["warnings"]) + list(result["match_metrics"]["warnings"])`；
     `report = {"output": str(out_path.resolve()), "applied": plan_to_dict(plan), "match_metrics": result["match_metrics"], "input_sha256": sha_before, "warnings": warnings}`；
     若 `report_path is not None`：先写 `report_path` 同目录 `*.tmp`（`json.dumps(report, ensure_ascii=False, indent=2)`，UTF-8，自动 `mkdir(parents=True, exist_ok=True)`）再 `os.replace`，失败清理 `.tmp`。
  7. 返回 `{"output": str(out_path.resolve()), "match_metrics": result["match_metrics"], "warnings": warnings, "size": (int(rgb.shape[1]), int(rgb.shape[0]))}`。
- `main(argv: list[str] | None = None) -> int`：
  - `argparse.ArgumentParser` 选项：`--portrait`（required）、`--background`（required）、`--plan`（**不要 `required=True`**，缺省 None）、`--output`、`--report`、`--roi`、`--force`（`action="store_true"`）、`--seed`（`type=int, default=0`）。
  - `args = parser.parse_args(argv)` 之后：若 `not args.plan` → `print("错误: 缺少 --plan 参数：必须提供包含 scene 场景信息的方案 JSON 文件")` 并 `return 1`（不要 `parser.error`，不要 `SystemExit(2)`）。
  - `try:`：
    - `plan, plan_warnings = load_plan(Path(args.plan))`
    - `roi = parse_roi_text(args.roi) if args.roi is not None else None`
    - `output_arg = Path(args.output) if args.output else None`；`report_arg = Path(args.report) if args.report else None`
    - `result = compose_images(Path(args.portrait), Path(args.background), plan, output_arg, force=args.force, report_path=report_arg, roi=roi, seed=args.seed)`
    - 依次 `for w in plan_warnings: print(f"警告: {w}")`、`for w in result["warnings"]: print(f"警告: {w}")`
    - `print(f"已保存: {result['output']}")`（绝对路径）
    - `w, h = result["size"]; print(f"尺寸: {w}×{h}")`
    - `after = result["match_metrics"]["after"]`；`print(f"质检摘要（仅供参考）: 调后亮度差 ΔL*={after['delta_l']:.2f}，对比度差 Δstd={after['delta_std']:.2f}，饱和度差 Δchroma={after['delta_chroma']:.2f}，色温差 Δb*={after['delta_b']:.2f}")`
    - `return 0`
  - `except UserError as exc: print(f"错误: {exc}"); return 1`；`except OSError as exc: print(f"错误: 无法读写文件: {exc}"); return 1`
  - 文件末尾 `if __name__ == "__main__": raise SystemExit(main())`。
  - 说明：`from scripts.inspect_images import parse_roi_text` 可复用；注意 `scripts/inspect_images.py` 有直接运行引导，被导入时无副作用。

- [ ] **步骤 1：写失败测试 `tests/test_compose_cli.py`**

```python
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scripts.compose import compose_images, main
from scripts.core import UserError, sha256_file
from scripts.params import parse_plan
from tests.helpers import person_rgba, solid_rgb


SCENE = {"surface": "ground", "horizon_y": 0.3, "occlusion_clear": True}
PERSON = (0.80, 0.55, 0.45)


def _save_rgba(arr: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(path)


def _save_rgb(arr: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(path)


def _inputs(base: Path):
    base.mkdir(parents=True, exist_ok=True)
    portrait = base / "人像 A.png"
    bg = base / "场景 图.png"
    _save_rgba(person_rgba(16, 24, rgb=PERSON, margin=4), portrait)
    _save_rgb(solid_rgb(60, 60, (0.20, 0.35, 0.50)), bg)
    return portrait, bg


def _plan(**sections):
    data = {"scene": dict(SCENE)}
    data.update(sections)
    plan, warnings = parse_plan(data)
    assert warnings == []
    return plan


def test_compose_images_success_report_and_output_file(tmp_path: Path) -> None:
    portrait, bg = _inputs(tmp_path / "输入 目录")
    report_path = tmp_path / "报告 输出" / "报告.json"
    sha_a, sha_b = sha256_file(portrait), sha256_file(bg)

    result = compose_images(portrait, bg, _plan(), report_path=report_path)

    expected = (bg.parent / "场景 图_合成.png").resolve()
    assert result["output"] == str(expected)
    assert expected.exists() and result["size"] == (60, 60)
    assert sha256_file(portrait) == sha_a and sha256_file(bg) == sha_b
    with Image.open(expected) as im:
        assert im.mode == "RGB" and im.size == (60, 60)
    assert report_path.exists()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert set(report) == {"output", "applied", "match_metrics", "input_sha256", "warnings"}
    assert report["output"] == str(expected)
    assert report["applied"]["version"] == 1
    scene = report["applied"]["scene"]
    assert scene["surface"] == "ground"
    assert scene["horizon_y"] == pytest.approx(0.3) and scene["occlusion_clear"] is True
    assert report["applied"]["skin"]["protect"] == 0.35
    assert report["input_sha256"] == {"portrait": sha_a, "background": sha_b}
    metrics = report["match_metrics"]
    assert set(metrics) >= {
        "before", "after", "halo_index", "fringe_chroma_index", "skin_shift_delta_e", "thresholds", "warnings",
    }
    assert set(metrics["after"]) >= {"delta_l", "delta_std", "delta_chroma", "delta_b", "sharpness_ratio", "noise_ratio"}
    assert isinstance(report["warnings"], list) and isinstance(result["warnings"], list)


def test_compose_images_sequence_force_and_input_protection(tmp_path: Path) -> None:
    portrait, bg = _inputs(tmp_path / "重复 命名")
    first = compose_images(portrait, bg, _plan())
    second = compose_images(portrait, bg, _plan())
    assert Path(first["output"]).name == "场景 图_合成.png"
    assert Path(second["output"]).name == "场景 图_合成_2.png"
    assert Path(first["output"]).exists() and Path(second["output"]).exists()

    target = tmp_path / "指定 输出.png"
    target.write_bytes(b"old-content")
    with pytest.raises(UserError, match="已存在"):
        compose_images(portrait, bg, _plan(), output_path=target)
    assert target.read_bytes() == b"old-content"

    forced = compose_images(portrait, bg, _plan(), output_path=target, force=True)
    assert forced["output"] == str(target.resolve())
    assert target.read_bytes() != b"old-content"

    portrait_bytes, bg_bytes = portrait.read_bytes(), bg.read_bytes()
    with pytest.raises(UserError, match="输入"):
        compose_images(portrait, bg, _plan(), output_path=portrait, force=True)
    with pytest.raises(UserError, match="输入"):
        compose_images(portrait, bg, _plan(), output_path=bg, force=True)
    assert portrait.read_bytes() == portrait_bytes and bg.read_bytes() == bg_bytes


def test_compose_images_scene_gate_rejects_before_any_output(tmp_path: Path) -> None:
    case = tmp_path / "门禁 场景"
    portrait, bg = _inputs(case)
    out_dir = tmp_path / "不应创建"
    report = out_dir / "报告.json"
    original = {p.name for p in case.iterdir()}

    no_scene, _ = parse_plan({"placement": {"center_x": 0.5}})
    with pytest.raises(UserError, match="场景不兼容，已拒绝合成") as exc1:
        compose_images(portrait, bg, no_scene, output_path=out_dir / "输出.png", report_path=report)
    assert "scene" in str(exc1.value)

    no_horizon, _ = parse_plan({"scene": {"surface": "ground", "occlusion_clear": True}})
    with pytest.raises(UserError, match="场景不兼容，已拒绝合成") as exc2:
        compose_images(portrait, bg, no_horizon, output_path=out_dir / "输出.png", report_path=report)
    assert "horizon_y" in str(exc2.value)

    with pytest.raises(UserError, match="场景不兼容，已拒绝合成"):
        compose_images(portrait, bg, no_scene)
    assert not out_dir.exists()
    assert {p.name for p in case.iterdir()} == original


def test_compose_images_invalid_inputs_raise_user_error_no_output(tmp_path: Path) -> None:
    case = tmp_path / "输入 校验"
    portrait, bg = _inputs(case)
    plan = _plan()

    with pytest.raises(UserError, match="无法读取"):
        compose_images(portrait, case / "不存在.jpg", plan)
    opaque = case / "不透明.png"
    Image.new("RGB", (16, 16), "white").save(opaque)
    with pytest.raises(UserError, match="透明背景"):
        compose_images(opaque, bg, plan)
    broken = case / "坏图.png"
    broken.write_bytes(b"not an image")
    with pytest.raises(UserError, match="无法读取"):
        compose_images(portrait, broken, plan)
    assert {p.name for p in case.iterdir()} == {"人像 A.png", "场景 图.png", "不透明.png", "坏图.png"}


def test_main_success_report_and_warnings(tmp_path: Path, capsys) -> None:
    portrait, bg = _inputs(tmp_path / "命令 行")
    plan_path = tmp_path / "方案.json"
    plan_path.write_text(
        json.dumps({"scene": SCENE, "portrait_adjust": {"exposure_ev": 9.0}}, ensure_ascii=False),
        encoding="utf-8",
    )
    report_path = tmp_path / "报告.json"
    rc = main([
        "--portrait", str(portrait), "--background", str(bg), "--plan", str(plan_path),
        "--report", str(report_path),
    ])
    out = capsys.readouterr().out
    assert rc == 0
    expected = (bg.parent / "场景 图_合成.png").resolve()
    assert f"已保存: {expected}" in out
    assert "尺寸: 60×60" in out
    assert "警告:" in out and "exposure_ev" in out
    assert report_path.exists()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["output"] == str(expected)
    assert report["applied"]["portrait_adjust"]["exposure_ev"] == 2.0
    assert isinstance(report["warnings"], list)
    warning_lines = [line for line in out.splitlines() if line.startswith("警告:")]
    assert any("exposure_ev" in line for line in warning_lines)
    assert any(line.startswith("已保存: ") for line in out.splitlines())


def test_main_missing_plan_and_business_errors_return_one(tmp_path: Path, capsys) -> None:
    portrait, bg = _inputs(tmp_path / "错误 场景")

    rc = main(["--portrait", str(portrait), "--background", str(bg)])
    out = capsys.readouterr().out
    assert rc == 1 and "错误:" in out and "--plan" in out

    rc = main(["--portrait", str(portrait), "--background", str(bg), "--plan", str(tmp_path / "无 方案.json")])
    out = capsys.readouterr().out
    assert rc == 1 and "错误:" in out

    bad_roi = tmp_path / "坏ROI.json"
    bad_roi.write_text(json.dumps({"scene": SCENE}), encoding="utf-8")
    rc = main([
        "--portrait", str(portrait), "--background", str(bg), "--plan", str(bad_roi),
        "--roi", "1,2,3",
    ])
    out = capsys.readouterr().out
    assert rc == 1 and "错误:" in out and "ROI" in out
    assert not (bg.parent / "场景 图_合成.png").exists()

    gate_plan = tmp_path / "门禁.json"
    gate_plan.write_text(json.dumps({"scene": {"surface": "ground", "occlusion_clear": True}}), encoding="utf-8")
    rc = main(["--portrait", str(portrait), "--background", str(bg), "--plan", str(gate_plan)])
    out = capsys.readouterr().out
    assert rc == 1 and "错误:" in out and "场景不兼容" in out
    assert not (bg.parent / "场景 图_合成.png").exists()

    broken_json = tmp_path / "坏.json"
    broken_json.write_text("{not json", encoding="utf-8")
    rc = main(["--portrait", str(portrait), "--background", str(bg), "--plan", str(broken_json)])
    out = capsys.readouterr().out
    assert rc == 1 and "错误:" in out and "JSON" in out
```

---

- [ ] **步骤 2：写失败集成测试 `tests/test_integration.py`**

```python
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from tests.helpers import person_rgba, solid_rgb

ROOT = Path(__file__).resolve().parent.parent
SCENE = {"surface": "ground", "horizon_y": 0.3, "occlusion_clear": True}


def _save(arr: np.ndarray, path: Path, mode: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), mode).save(path)


def _env():
    return {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


def _run(args, cwd: Path):
    return subprocess.run(
        [sys.executable, *args], cwd=str(cwd), capture_output=True, text=True,
        encoding="utf-8", env=_env(),
    )


def _assets(base: Path):
    portrait = base / "素材" / "人像 A.png"
    bg = base / "素材" / "场景 图.png"
    _save(person_rgba(16, 24, margin=4), portrait, "RGBA")
    _save(solid_rgb(60, 60, (0.20, 0.35, 0.50)), bg, "RGB")
    plan = base / "配置 目录" / "方案.json"
    plan.parent.mkdir(parents=True, exist_ok=True)
    plan.write_text(json.dumps({"scene": SCENE}, ensure_ascii=False), encoding="utf-8")
    return portrait, bg, plan


@pytest.mark.integration
def test_compose_cli_subprocess_with_chinese_paths_and_report(tmp_path: Path) -> None:
    portrait, bg, plan = _assets(tmp_path)
    report = tmp_path / "输出 目录" / "质检 报告.json"
    before = (portrait.read_bytes(), bg.read_bytes())
    proc = _run([
        str(ROOT / "scripts" / "compose.py"),
        "--portrait", str(portrait), "--background", str(bg), "--plan", str(plan),
        "--report", str(report),
    ], cwd=tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    out = bg.parent / "场景 图_合成.png"
    assert f"已保存: {out.resolve()}" in proc.stdout
    assert out.exists() and report.exists()
    assert (portrait.read_bytes(), bg.read_bytes()) == before
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert set(payload) == {"output", "applied", "match_metrics", "input_sha256", "warnings"}
    with Image.open(out) as im:
        assert im.mode == "RGB" and im.size == (60, 60)


@pytest.mark.integration
def test_compose_cli_subprocess_missing_plan_and_gate(tmp_path: Path) -> None:
    portrait, bg, plan = _assets(tmp_path)
    out = bg.parent / "场景 图_合成.png"
    proc = _run([
        str(ROOT / "scripts" / "compose.py"),
        "--portrait", str(portrait), "--background", str(bg),
    ], cwd=tmp_path)
    assert proc.returncode == 1
    assert "错误:" in proc.stdout and "--plan" in proc.stdout
    assert not out.exists()

    gate = tmp_path / "门禁.json"
    gate.write_text(json.dumps({"scene": {"surface": "ground", "occlusion_clear": True}}), encoding="utf-8")
    proc2 = _run([
        str(ROOT / "scripts" / "compose.py"),
        "--portrait", str(portrait), "--background", str(bg), "--plan", str(gate),
    ], cwd=tmp_path)
    assert proc2.returncode == 1
    assert "错误:" in proc2.stdout and "场景不兼容" in proc2.stdout
    assert not out.exists()


@pytest.mark.integration
def test_inspect_cli_subprocess_json(tmp_path: Path) -> None:
    portrait, bg, _ = _assets(tmp_path)
    proc = _run([str(ROOT / "scripts" / "inspect_images.py"), str(portrait), str(bg), "--json"], cwd=tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    assert set(payload) == {"portrait", "background", "suggestions"}
    assert payload["portrait"]["bbox"] == [4, 4, 20, 28]
```

- [ ] **步骤 3：运行确认失败（红）** → `& ".venv\Scripts\python.exe" -m pytest tests/test_compose_cli.py -v`（预期 `ImportError: cannot import name 'compose_images'`）；再跑 `& ".venv\Scripts\python.exe" -m pytest -m integration tests/test_integration.py -v`（预期失败，脚本 `compose.py` 无 `__main__` 入口）。

- [ ] **步骤 4：实现 `compose_images` 与 `main`**：按接口实现；注意：
  - `compose_images` 中 `_write_report` 写 JSON 前 `report_path.parent.mkdir(parents=True, exist_ok=True)`，失败清理 `.tmp`；
  - `main` 中捕获 `UserError` 先于 `OSError`（`PlanError` 属于 `UserError`）；`args.output` 可能为 `""`，用 `if args.output` 判断；
  - `load_plan` 缺文件抛 `FileNotFoundError` 由 `except OSError` 转成 `错误: 无法读写文件: ...` 返回 1；
  - `inspect_images.py` 导入 `parse_roi_text` 不产生副作用。

- [ ] **步骤 5：运行确认通过（绿）并全量回归**：`tests/test_compose_cli.py` 6 个用例全 PASS；`tests/test_integration.py` 3 个集成用例全 PASS；全量非集成 124 个用例全绿；全量（含集成）127 个用例全绿。

---

---

### 任务 20：性能基准测试 `tests/test_performance.py`（集成，真实计时）

**文件：**
- 新建：`tests/test_performance.py`

**约定：**
- 全部用例 `pytestmark = pytest.mark.integration`；用 `time.perf_counter()` 真实计时；**不能用 mock 跳过像素处理**；阈值来自设计 NFR-4：4000×3000 单次合成（含读图与 PNG 写出）≤ 25 秒；2000×1500 ≤ 10 秒；12MP `inspect_images.analyze` ≤ 5 秒。
- 场景需启用全部阶段（背景微调、影调、色彩、肤色、环境色、重打光、雾感、边缘、质感、渗边、轮廓光、三种阴影/倒影、质检），才能暴露全流程热点。
- 超时处理：**先定位热点并优化实现**（如避免重复 `rgb_to_lab`、降低中间 float64 拷贝、及时释放大数组、对渗边只在局部窗口采样），然后重跑确认；**不得提高预算或缩小图片尺寸绕过**。

- [ ] **步骤 1：写性能测试 `tests/test_performance.py`**

```python
import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scripts.compose import compose_images
from scripts.inspect_images import analyze
from scripts.params import parse_plan
from tests.helpers import person_rgba

pytestmark = pytest.mark.integration


def _background(width: int, height: int) -> np.ndarray:
    xx = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    yy = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    bg = np.empty((height, width, 3), dtype=np.float32)
    bg[..., 0] = 0.20 + 0.55 * xx
    bg[..., 1] = 0.30 + 0.35 * yy
    bg[..., 2] = 0.55 - 0.25 * xx
    return np.clip(bg, 0.0, 1.0)


def _save_rgb(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(path)


def _save_rgba(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(path)


def _full_plan():
    data = {
        "scene": {"surface": "ground", "horizon_y": 0.35, "occlusion_clear": True},
        "placement": {"center_x": 0.55, "bottom_y": 0.90, "height_ratio": 0.62},
        "background_grade": {"exposure_ev": 0.05, "contrast": 0.05, "saturation": 0.05, "temperature": 5.0},
        "portrait_adjust": {
            "exposure_ev": 0.1, "contrast": 0.1, "highlights": 0.1, "shadows": 0.1,
            "clarity": 0.2, "temperature": 5.0, "saturation": 0.1, "sharpness": 0.2,
            "grain_strength": 0.2, "grain_size_px": 1.5, "dof_blur_px": 4.0,
        },
        "skin": {"temperature": 5.0, "saturation": 0.05},
        "ambient": {"strength": 0.1, "shadows_strength": 0.1},
        "relight": {"enabled": True, "angle_deg": 45.0, "strength": 0.3},
        "light_wrap": {"enabled": True, "strength": 0.2, "width_px": 16.0},
        "atmosphere": {"strength": 0.1, "gradient": 0.2},
        "edge": {"feather_px": 1.0, "choke_px": 0.5, "decontaminate": 0.5, "matte_cleanup": 0.3},
        "contact_shadow": {"enabled": True},
        "cast_shadow": {"enabled": True, "angle_deg": 45.0},
        "reflection": {"enabled": True, "opacity": 0.2, "length_ratio": 0.3},
        "rim_light": {"enabled": True, "angle_deg": 45.0, "strength": 0.2},
    }
    plan, warnings = parse_plan(data)
    assert warnings == []
    return plan


def _compose_case(tmp_path: Path, width: int, height: int, budget: float) -> None:
    case = tmp_path / f"case_{width}x{height}"
    case.mkdir()
    portrait_path = case / "人像 A.png"
    bg_path = case / "场景 B.png"
    _save_rgba(person_rgba(600, 1100, margin=50), portrait_path)
    _save_rgb(_background(width, height), bg_path)
    plan = _full_plan()
    start = time.perf_counter()
    result = compose_images(portrait_path, bg_path, plan)
    elapsed = time.perf_counter() - start
    output = Path(result["output"])
    assert output.exists() and result["size"] == (width, height)
    print(f"[性能] {width}x{height} 完整合成（含读图、全阶段、PNG 写出）: {elapsed:.2f}s / 预算 {budget:.0f}s")
    assert elapsed <= budget, (
        f"{width}x{height} 完整合成耗时 {elapsed:.2f}s 超过预算 {budget:.0f}s；"
        "请先定位热点优化（禁止提高预算或缩小图片）后重跑"
    )


def test_compose_2000x1500_within_10s(tmp_path: Path) -> None:
    _compose_case(tmp_path, 2000, 1500, 10.0)


def test_compose_4000x3000_within_25s(tmp_path: Path) -> None:
    _compose_case(tmp_path, 4000, 3000, 25.0)


def test_inspect_12mp_within_5s(tmp_path: Path) -> None:
    portrait_path = tmp_path / "人像 A.png"
    bg_path = tmp_path / "场景 B.png"
    _save_rgba(person_rgba(600, 1100, margin=50), portrait_path)
    _save_rgb(_background(4000, 3000), bg_path)
    start = time.perf_counter()
    result = analyze(portrait_path, bg_path, roi=(0.3, 0.3, 0.8, 0.9))
    elapsed = time.perf_counter() - start
    assert result["background"]["roi"] == [0.3, 0.3, 0.8, 0.9]
    assert result["background"]["roi_stats"] is not None
    print(f"[性能] 12MP inspect_images.analyze（含读图与 ROI）: {elapsed:.2f}s / 预算 5s")
    assert elapsed <= 5.0, f"12MP inspect 耗时 {elapsed:.2f}s 超过预算 5s；请先优化后重跑"
```

- [ ] **步骤 2：运行性能测试（真实计时）** → `& ".venv\Scripts\python.exe" -m pytest tests/test_performance.py -v -s`；预期 3 个用例 PASS，记录三条 `[性能]` 实测值。
- [ ] **步骤 3：若任一超预算**：用 `cProfile`/分段计时定位热点，优化对应实现后先跑全量单元测试（`-m "not integration"`）确认无回归，再重跑本文件；在计划末尾或验证记录中写明“优化前/后耗时”。**禁止修改预算、标记 skip 或缩小分辨率**。
- [ ] **步骤 4：全量回归** → 非集成 124 个用例全绿；全量（含集成）130 个用例全绿；实测耗时记录到任务 23 验证报告。

---

---

### 任务 21：编写 `SKILL.md`、`setup.bat` 与文档测试 `tests/test_skill_docs.py`

**文件：**
- 新建：`SKILL.md`
- 新建：`setup.bat`
- 新建：`tests/test_skill_docs.py`

**`SKILL.md` 必须包含的内容（全中文；frontmatter 用英文键）：**
- 首行 frontmatter：

```markdown
---
name: darcy-person-picture-composite-skill
description: 当用户要把透明底人像 PNG 自然合成到另一张场景图（换背景、合影空位、P 到场景里、人像融入背景、色调与光影融合）时使用。要求执行模型支持看图；本地离线，不生成式重绘、不改五官；人像 A 必须是真实人类透明底 PNG。
---
```
- 正文建议章节与必须覆盖的要点（每个要点都要写出明确可执行文字，不能只列标题）：
  1. **适用与硬限制**：A=真实人类透明底 PNG（不透明/无 alpha/全透明 → 拒绝并提示先用“人像抠图”技能 `darcy-person-picture-cut-skill`）；B=任意真实场景图（png/jpg/jpeg/webp，可含人像）；**不做遮挡穿插**（A 永远最前层，摆放区被遮挡就换位置或拒绝）；不改五官/不美颜/不重绘；全本地离线；看不到图立即停止并请用户换支持视觉的模型，**禁止盲合**、禁止编造看图结论。
  2. **环境检查**：技能目录 = SKILL.md 所在目录（记 `<技能目录>`）；检查 `<技能目录>\.venv\Scripts\python.exe`，不存在则停止并请用户双击 `setup.bat`，不得改用系统 Python。所有脚本用 `& "<技能目录>\.venv\Scripts\python.exe" "<技能目录>\scripts\<脚本>.py" ...` 调用。
  3. **工作流（严格按顺序）**：
     - ① 确认 A、B 绝对路径（支持中文/空格；附件无路径时索要路径或经同意另存副本）。
     - ② 视觉门禁：用看图工具打开 A、B；A 判断是否真实人类并描述观感；B 必须记录 `scene` 事实：`surface`（`ground` 地面/地板、`wall` 墙面/背景板、`none` 无承托面）、`horizon_y`（0~1 地平线/视平线，脚底/落脚点必须在其下方至少 0.03）、`occlusion_clear`（必须确认 true；摆放区或轮廓周围有前景遮挡/无法判断 → 不猜值，换位置或拒绝）、可选 `scale_reference{head_y, feet_y, relative_height}`（B 中有站立人物可作尺度参照，用 `scene.suggest_height_ratio` 作 `height_ratio` 初值）。**任何情况下不得伪造 `scene` 字段绕过门禁。**
     - ③ 运行分析命令：`inspect_images.py "<A>" "<B>" [--roi "x0,y0,x1,y1"] [--json]`；统计与建议仅作初值参考、不盲信，尤其光向/阴影/肤色仍由看图决定。
     - ④ 填写方案 JSON（`--plan` 必填）：给出完整模板（`version: 1`、`scene`、`placement`、`portrait_adjust`、`skin`、`ambient`、`relight`、`light_wrap`、`atmosphere`、`edge`、`contact_shadow`、`cast_shadow`、`reflection`、`rim_light`、`background_grade`、`notes`；字段全名与默认值按设计 10.3/11.2），并说明空格子段可省略取默认。
     - ⑤ 构图预览：`compose.py --portrait A --background B --plan plan.json [--output 预览.png] [--report 报告.json] [--roi ...]`；预览写临时目录（默认 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\`）不污染用户目录；向用户展示并说明方案（位置、大小占比、落脚点、主光方向与阴影）；若报“场景不兼容，已拒绝合成”如实转述原因，换位置或换 B；用户自然语言微调按映射表改参数重出预览。
     - ⑥ 复核与自动迭代（必须）：用看图工具打开预览/成品，对照 9.7 复核清单逐项检查（写出完整 9 条：构图与落地 / 遮挡关系 / 边缘 / 光影方向 / 影调 / 色彩与肤色 / 阴影与接触 / 质感 / 身份与完整性），同时读取 `--report` 的质检指标（11.4）；**最多 3 轮**自动迭代；**一轮只改一组参数**，重出确认后再改下一组；指标仅供参考，以看图复核为准，不机械追指标；3 轮后仍不达标必须停止并如实说明具体问题与建议，不得把“一眼假”说成成功。
     - ⑦ 定稿与汇报：输出到最终路径（默认 `<B目录>\<B原名>_合成.png`，重名自动 `_2`、`_3`；不覆盖已有文件，除非用户明确同意才传 `--force`）；中文汇报：成品绝对路径、`scene` 依据（承托面/地平线/落脚点/参考尺度/无遮挡确认）、A 调整的参数与直观说明、B 是否做了轻微统一调色（默认 0 不动）、质检摘要（调前/调后偏差、`halo_index`、`fringe_chroma_index`、`skin_shift_delta_e`，注明仅供参考）、原图 A/B 的 SHA-256 校验结果（前后一致）、所有警告、局限（不支持遮挡穿插、未做镜头畸变校正等）。成功输出包含 `已保存: <绝对路径>`；业务错误格式为 `错误: <中文原因>`；参数越界/指标超阈值格式为 `警告: ...`。
  4. **角度语义（必须单列一节，写清示例）**：`relight.angle_deg`、`rim_light.angle_deg`、`cast_shadow.angle_deg` 一律为**光源方位角（来向）**：`0°`=正上方（光从上来，影子向下）、`90°`=右侧（光从右来，影子向左）、`-90°`=左侧（光从左来，影子向右）、`180°`=正下方；光从右上方来填 `45°`；`cast_shadow` 的影向与来向相反（工具内部已取反，不要自己填反）；明暗对照示例。
  5. **参数速查与调参原则（11.2/11.3）**：按 A 放置（`center_x/bottom_y/height_ratio/flip_horizontal/rotate_deg`）、B 影调（`exposure_ev/contrast/highlights/shadows/whites/blacks/gamma/clarity`）、C 色彩（`temperature/tint/saturation/vibrance/hue_shift`）、D 肤色（`skin.protect` 默认 0.35 分档保护、`skin.temperature/hue_shift/saturation/luminance`）、E 环境色（`ambient.strength/color/shadows_strength/shadows_color`）、F 光影（`relight.*`、`light_wrap.*`、`rim_light.*`）、G 雾感（`atmosphere.strength/color/gradient`）、H 边缘（`edge.matte_cleanup/choke_px/feather_px/decontaminate`，固定顺序清理→收缩→羽化→去污）、I 质感（`clarity/sharpness/dof_blur_px/dof_focus_y/dof_range/grain_strength/grain_size_px`）、J 阴影倒影（`contact_shadow.opacity/blur_px/offset_y_px`、`cast_shadow.length_ratio/opacity/blur_px/angle_deg`、`reflection.opacity/length_ratio/blur_px/fade/squash/surface_rect`）、`background_grade`（默认 0 不动 B，仅明显冲突时轻微统一调色并汇报）分组列出**全部参数名**及白话含义/范围/默认值；调参原则：宁轻勿重、一轮只改一组、先构图落地再影调/色彩/肤色/光向/雾感/边缘/质感/渗边/阴影倒影；给出自然语言微调映射表（靠右/小一点/太亮/太暗/太冷/太暖/脸太暗/光从左边来/逆光边缘假/画面有雾/阴影太重/没有影子/想要倒影/边缘白边/有颗粒感/脚部太清楚/背景不搭 → 对应参数与幅度，按设计 11.3 示例）。
  6. **专业质检指标（仅供参考，仅警告不阻断）**：列出 `match_metrics` 各项（ΔL*、Δstd、Δchroma、Δb*、锐度比、噪点比、`halo_index`、`fringe_chroma_index`、`skin_shift_delta_e`）含义与参考阈值（8/8/12/8/0.5~2/0.5~2/6/10/8），说明调前=仅放置后、调后=S11 后、B 参考来自 ROI 或人像局部邻域；超阈值只打印警告。
  7. **常见失败与处理**：未装环境、A 非透明底、非人类/看不到图、`scene` 门禁拒绝原因逐条（缺 scene / `ground` 缺 `horizon_y` / `bottom_y ≤ horizon_y+0.03` / 尺度偏差 >25% / `occlusion_clear` 未 true / `surface=none` 开阴影或倒影）、缺 `--plan`、输出已存在、格式/损坏/非法 JSON 等，统一如实转述中文错误。

**`setup.bat` 要求（UTF-8 无 BOM，Batch 换行 CRLF）：**
```bat
@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "VENV_PY=%~dp0.venv\Scripts\python.exe"

where python >nul 2>nul
if errorlevel 1 (
    echo 未找到 Python，请先安装 Python 3.14 并勾选 "Add python.exe to PATH"。
    goto :fail
)

if not exist "%VENV_PY%" (
    echo [1/3] 创建技能专用虚拟环境 .venv ...
    python -m venv "%~dp0.venv"
    if errorlevel 1 goto :fail
)

echo [2/3] 升级 pip...
"%VENV_PY%" -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 "%VENV_PY%" -m pip install --upgrade pip

echo [3/3] 安装依赖（仅 Python 包，不下载任何模型）...
"%VENV_PY%" -m pip install -r "%~dp0requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 "%VENV_PY%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 goto :fail

"%VENV_PY%" -c "import PIL, numpy, scipy, skimage; print('依赖检查通过')"
if errorlevel 1 goto :fail
echo.
echo 安装完成！现在可以让人像合成技能开始工作了。
pause
exit /b 0

:fail
echo.
echo 安装失败，请把上面的错误信息发给助手。
pause
exit /b 1
```
- 说明：重复运行幂等（`.venv` 已存在时跳过创建、pip 安装可重复）；不下载任何模型；`%~dp0` 全程加引号支持中文/空格路径；不删除已有 `.venv`。

- [ ] **步骤 1：写失败测试 `tests/test_skill_docs.py`**

```python
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "SKILL.md"
SETUP = ROOT / "setup.bat"
SPEC = ROOT / "docs" / "superpowers" / "specs" / "2026-12-18-darcy-person-picture-composite-skill-design.md"
PLAN = ROOT / "docs" / "superpowers" / "plans" / "2026-12-18-darcy-person-picture-composite-skill.md"
ADJUSTMENTS = ROOT / "docs" / "superpowers" / "plans" / "2026-12-18-darcy-person-picture-composite-skill-adjustments.md"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_skill_frontmatter_workflow_and_keywords() -> None:
    text = _text(SKILL)
    assert text.startswith("---\n")
    frontmatter = text.split("---\n", 2)[1]
    assert "name: darcy-person-picture-composite-skill" in frontmatter
    assert "description:" in frontmatter
    for keyword in ("透明底", "合成", "看图"):
        assert keyword in frontmatter
    required = [
        r"<技能目录>\.venv\Scripts\python.exe",
        "setup.bat",
        "看不到图", "禁止盲合",
        "scene", "surface", "horizon_y", "occlusion_clear", "scale_reference",
        "ground", "wall", "none",
        "遮挡穿插", "不得伪造",
        "inspect_images.py", "compose.py", "--plan", "--report", "--roi", "--force",
        "inspect_images.py",
        "光源方位角", "来向",
        "一轮只改一组", "最多 3 轮", "仅供参考",
        "halo_index", "fringe_chroma_index", "skin_shift_delta_e",
        "SHA-256", "已保存: ", "警告: ", "错误: ",
        "人像抠图", r"C:\Users\DarcyCH\AppData\Local\Temp\opencode",
        "预览", "自然语言",
    ]
    for item in required:
        assert item in text, f"SKILL.md 缺少必需内容: {item!r}"


def test_skill_documents_all_parameters_and_angles() -> None:
    text = _text(SKILL)
    params = [
        "center_x", "bottom_y", "height_ratio", "flip_horizontal", "rotate_deg",
        "exposure_ev", "contrast", "highlights", "shadows", "whites", "blacks", "gamma", "clarity",
        "temperature", "tint", "saturation", "vibrance", "hue_shift",
        "protect", "luminance",
        "strength", "shadows_strength", "shadows_color",
        "angle_deg", "light_wrap", "rim_light", "width_px",
        "gradient", "feather_px", "choke_px", "decontaminate", "matte_cleanup",
        "sharpness", "dof_blur_px", "dof_focus_y", "dof_range",
        "grain_strength", "grain_size_px",
        "offset_y_px", "opacity", "blur_px", "length_ratio", "fade", "squash", "surface_rect",
        "background_grade",
    ]
    for param in params:
        assert param in text, f"SKILL.md 参数速查缺少: {param}"
    for marker in ("0°", "90°", "-90°", "180°", "正上方", "右侧", "左侧", "影向"):
        assert marker in text, f"SKILL.md 角度语义缺少: {marker}"


def test_skill_review_checklist_and_principles() -> None:
    text = _text(SKILL)
    checklist = ["构图与落地", "遮挡关系", "边缘", "光影方向", "影调", "色彩与肤色", "阴影与接触", "质感", "身份与完整性"]
    for item in checklist:
        assert item in text, f"SKILL.md 复核清单缺少: {item}"
    assert text.index("最多 3 轮") > text.index("复核")
    assert "一轮只改一组" in text
    assert "宁轻勿重" in text
    assert "默认 0" in text or "默认不动" in text
    assert "width_ratio" not in text


def test_setup_bat_idempotent_no_model_download() -> None:
    raw = SETUP.read_bytes()
    text = raw.decode("utf-8")
    for item in (
        "chcp 65001", '"%~dp0.venv"', "requirements.txt", "if not exist", "python -m venv",
        "exit /b 0", "exit /b 1", "--upgrade pip", "import PIL, numpy, scipy, skimage",
    ):
        assert item in text, f"setup.bat 缺少: {item}"
    for forbidden in ("rembg", "birefnet", "huggingface", "rmdir ", "/s /q", "del "):
        assert forbidden.lower() not in text.lower(), f"setup.bat 不应包含: {forbidden}"
    assert raw.startswith(b"@echo off")


def test_docs_exist_cross_reference_and_consistent() -> None:
    spec, plan, adjustments = _text(SPEC), _text(PLAN), _text(ADJUSTMENTS)
    assert len(spec) > 2000 and len(plan) > 2000 and len(adjustments) > 1000
    for item in ("v1.3", "光源方位角", "scene", "halo_index", "预乘", "squash", "scene_warnings"):
        assert item in spec, f"设计文档缺少: {item}"
    for item in (
        "任务 18", "任务 23", "2026-12-18-darcy-person-picture-composite-skill-adjustments.md",
        "一轮只改一组", r"\.venv\Scripts\python.exe",
    ):
        assert item in plan, f"计划缺少: {item}"
    for item in ("P0", "P1", "P2"):
        assert item in adjustments, f"调整清单缺少: {item}"
    assert "2026-12-18-darcy-person-picture-composite-skill-design.md" in adjustments
```

- [ ] **步骤 2：运行确认失败（红）** → `& ".venv\Scripts\python.exe" -m pytest tests/test_skill_docs.py -v`，预期 `FileNotFoundError`（SKILL.md / setup.bat 尚不存在）。

- [ ] **步骤 3：编写 `SKILL.md` 与 `setup.bat`**：按上述要点与模板写；SKILL.md 为 UTF-8 无 BOM、LF 或 CRLF 均可；`setup.bat` 按模板内容并用 UTF-8 无 BOM + CRLF 写出（可用 Python `write_bytes` 写入 `\r\n` 版本，避免 cmd 解析中文异常）。如测试暴露遗漏关键词，**补全文档内容**，不得删改测试关键词清单来凑通过（除非该关键词与设计 v1.3 矛盾，此时先改设计再同步）。

- [ ] **步骤 4：运行确认通过（绿）并全量回归**：`tests/test_skill_docs.py` 5 个用例全 PASS；全量非集成 129 个用例全绿；集成 6 个用例不受影响。

---

---

### 任务 22：真实素材 ≥6 类场景校准与阈值/默认幅度回写（视觉任务）

**前提（强制）**：本任务要求执行模型**支持图片输入并能实际打开查看图片**。若当前模型/会话看不到图片：
- 立即停止执行，不得猜图、不得编造场景参数或看图结论；
- 创建 `docs/verification/2026-12-18-darcy-person-picture-composite-skill-calibration.md`，如实写明“阻塞：当前模型不具备图片输入能力，校准未执行”、日期、缺少的步骤清单；
- **不勾选本任务的任何步骤**，并在向用户的汇报中说明需要换支持视觉的模型后重跑。

**素材（只读，绝不修改、不在上游目录写任何文件）**：
- 上游参考目录：`C:\Users\DarcyCH\Documents\OpenCode\抠图skill\`
  - `tests\fixtures\portrait_抠图.png`、`tests\fixtures\portrait_抠掉.png`、`tests\fixtures\group_抠图.png`、`tests\fixtures\group.png`、`tests\fixtures\landscape.png`（以实际存在的文件为准，执行前先列目录确认文件名）；
  - 根目录 `P1023289.JPG`、`P1033776.JPG`、`P1056508.JPG` 等真实照片。
- 所有输出（方案 JSON、报告 JSON、预览/成品 PNG）一律写到临时工作目录 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-calibration\`（对 B 必须传 `--output`，**禁止使用默认输出路径**，否则会写进上游素材目录）。每次合成前后用 `Get-FileHash` 或 Python 对比素材 SHA-256，记录“未修改”。
- 素材不足的类别：可用当前环境的图像生成工具生成 B 场景（写到临时目录，避免使用真实隐私照片）；生成工具也不可用时，用现有素材尽量覆盖并在记录中如实标明哪些类别缺失，不得伪造素材来源。

**≥6 类必测场景矩阵**（每类至少 1 组 A+B；有时间和素材时补浅景深、深肤色/暖光肤色）：
1. 户外平光（如 `landscape.png` + `portrait_抠图.png`）
2. 逆光/侧逆光
3. 室内暖光（`P1023289.JPG` 等）
4. 夜景/低光高噪点反光地面（可开启 `reflection` 并确认反光面 `surface_rect`）
5. 强色偏场景
6. 合影空位（`group.png` + `group_抠图.png`，A 叠最前层、避开既有主要人物）
7. 附加（如有素材）：浅景深虚化背景；深肤色或暖光肤色人像（验证肤色蒙版与肤色保护）
8. 被拒场景（至少 2 个）：如 `ground` 缺 `horizon_y`、`bottom_y ≤ horizon_y+0.03`、尺度偏差 >25%、遮挡未确认、`surface=none` 开阴影 —— 用 `compose.py` 验证被门禁拒绝（退出码 1、无输出文件、中文原因），记录实际输出。

**每类场景执行流程**：
1. 用看图工具打开 A、B，按设计 9.3 判断并填写 `scene`（`surface/horizon_y/occlusion_clear/scale_reference`）与初始 plan；不得猜值（判断不了就换图）。
2. 运行 `& "<开发目录>\.venv\Scripts\python.exe" "<开发目录>\scripts\inspect_images.py" "<A>" "<B>" [--roi "..."] --json`，记录统计与建议作为初值参照。
3. 运行 `& "<开发目录>\.venv\Scripts\python.exe" "<开发目录>\scripts\compose.py" --portrait "<A>" --background "<B>" --plan "<计划JSON>" --output "<临时目录>\场景N_预览.png" --report "<临时目录>\场景N_报告.json" [--roi "..."] --force`（初稿可 `--force` 覆盖临时预览；**最终输出不得用 `--force` 覆盖别人已有文件**）。
4. 打开预览图，用看图工具按 9.7 复核清单 9 项逐项检查；读取报告指标（ΔL*、Δstd、Δchroma、Δb*、锐度比、噪点比、`halo_index`、`fringe_chroma_index`、`skin_shift_delta_e`）与警告，定位问题。
5. 最多自动迭代 3 轮；**一轮只改一组参数**，每次改完重出预览并再看图确认；记录每轮改了什么、为什么、看图结果。3 轮后仍明显不自然则如实记录为局限，不谎报。
6. 记录每类场景的表格行：编号/类别、A 与 B 文件名（只读路径）、scene 值、关键生效参数（写临时目录里的最终 plan JSON 文件名）、指标数值与是否出现警告、看图结论（逐项通过/问题）、迭代轮数、最终判定（自然/可接受但有局限/不达标）。

**阈值与默认幅度回写规则（只在真实数据支持时修改）**：
- 复核 `scripts/quality.py` 的 `DEFAULT_THRESHOLDS`、`scripts/params.py` 中相关默认幅度（如 `skin.protect`、`contact_shadow.blur_px`、`cast_shadow.blur_px`、`reflection.blur_px/fade/squash`、`light_wrap.strength`、`relight.strength`、`rim_light.strength`、`atmosphere.strength`）以及 `inspect_images.py` 建议公式在真实场景上是否过松/过紧导致误报或漏报。
- 修改顺序：**先改设计文档**（`docs/superpowers/specs/2026-12-18-darcy-person-picture-composite-skill-design.md` 对应表格/默认值）→ **再改相关测试的期望**（如 `tests/test_quality.py`、`tests/test_params.py`、各阶段测试、`tests/test_skill_docs.py` 中涉及阈值/关键词的常量）→ **再改实现常量** → 全量回归（非集成 129 + 集成 6）。严禁只改实现不改设计/测试；若复核后维持原值，记录“复核后维持不变”及数据依据。
- 若发现需要新增算法/参数/阶段（超出阈值与默认幅度调整）：停下，按流程先更新设计文档与计划（新任务）再实施，不在本任务中临时加特判。

**校准记录文档（必须产出）**：`docs/verification/2026-12-18-darcy-person-picture-composite-skill-calibration.md`（全中文，正式产物保留不删），包含：日期/环境/模型视觉能力说明；素材清单与只读 SHA-256 未变说明；≥6 类场景逐项记录表（含指标与看图结论）；阈值/默认幅度最终取值表与“是否修改/修改前后值/依据”；发现的问题与处理（改了哪些文档/测试/代码及回归结果）；遗留局限（如某些场景 3 轮后仍不自然、缺失类别）；阻塞说明（如适用）。

- [ ] **步骤 1：确认视觉能力与素材**（能看到图才继续；列出上游素材文件并核对 SHA-256 基线）。
- [ ] **步骤 2：准备临时工作目录并生成缺失类别的 B 场景**（只写临时目录）。
- [ ] **步骤 3：逐类执行 ≥6 类场景 + ≥2 个被拒场景，填写校准记录表格**（每类保留最终 plan JSON、报告 JSON、预览/成品 PNG 的绝对路径）。
- [ ] **步骤 4：依据数据复核阈值与默认幅度；如需修改，严格按“设计 → 测试 → 实现 → 全量回归”顺序执行并记录修改前后值**。
- [ ] **步骤 5：完成 `docs/verification/2026-12-18-darcy-person-picture-composite-skill-calibration.md`，复跑非集成 129 + 集成 6 个用例全绿并记录结果**；向用户汇报校准概况、阈值是否调整、遗留局限。

---

### 任务 23：全局安装、端到端场景矩阵验收与验证报告（收尾，视觉任务）

**前提（强制）**：与任务 22 相同——必须能实际看图；看不到图时停止，在验证报告中如实记录阻塞（写明未执行项与原因），**不勾选本任务**，不宣称验收通过。

**全局安装（目标目录唯一）**：`C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill`
1. 复制开发目录产物到安装目录（**不复制** `docs\`、`tests\`、`.venv\`、`.pytest_cache\`、`__pycache__`）：
   - `SKILL.md`、`requirements.txt`、`setup.bat`
   - `scripts\__init__.py`、`core.py`、`params.py`、`scene.py`、`quality.py`、`inspect_images.py`、`compose.py`
   - `scripts\stages\__init__.py` 及 12 个阶段模块（`background.py`、`placement.py`、`tone.py`、`color.py`、`skin.py`、`ambient.py`、`relight.py`、`atmosphere.py`、`edges.py`、`texture.py`、`lighting_edges.py`、`shadows.py`）
   - 安装目录若已存在旧版：只覆盖上述产物文件，不删除 `.venv` 以外用户文件；不得修改上游抠图技能目录。
2. 在安装目录运行 `setup.bat`：`cmd /c "setup.bat < NUL"`（等价于用户双击；`< NUL` 让末尾 `pause` 立即返回），工作目录 = 安装目录，预期退出码 0 且安装目录下生成 `.venv\Scripts\python.exe`；再次运行一次验证**幂等**（退出码仍 0，`.venv` 可用）。若 `cmd` 受到环境限制，改用等价命令创建 `.venv` 并 `pip install -r requirements.txt`，但必须在报告中说明并另行验证 `setup.bat` 文本与命令。
3. 验证安装目录为自包含：删除/忽略开发目录也可运行——从任意工作目录（如 `C:\Users\DarcyCH\AppData\Local\Temp\opencode`）用安装目录的 `.venv` Python 调用 `<安装目录>\scripts\compose.py` 与 `<安装目录>\scripts\inspect_images.py` 成功；确认无 `tests`/`docs` 依赖、无网络访问。
4. 技能发现：核对 `<安装目录>\SKILL.md` frontmatter（`name: darcy-person-picture-composite-skill`、`description`）与 OpenCode 技能发现路径一致；按当前环境可行的方式验证“新会话可发现并加载该技能”（例如列出可用技能/新会话读取 SKILL.md 并复述触发条件）；**未实际验证的不得写“已验证”**，如实记录验证方式。

**端到端验收矩阵（全局安装版脚本 + 真实成品，输出全部写临时目录）**：
- 工作目录：`C:\Users\DarcyCH\AppData\Local\Temp\opencode\composite-verification\`；使用任务 22 的素材与场景（≥6 类：户外平光、逆光/侧逆光、室内暖光、夜景/低光高噪点反光地面、强色偏、合影空位；有素材时加浅景深、深肤色/暖光肤色），全部用**安装目录**的脚本重新生成最终成品与 `--report`（每类保留最终 plan JSON、报告 JSON、成品 PNG 绝对路径；素材保持只读，SHA-256 合成前后一致）。
- 每类逐项对照 9.7 复核清单 9 项（构图与落地、遮挡关系、边缘、光影方向、影调、色彩与肤色、阴影与接触、质感、身份与完整性），给出每项结论与证据（看图观察 + 报告指标 + 警告）；成品中人物五官/服饰/体型与 A 一致（允许用户认可的出画裁切）。
- 被拒场景验证：至少 2 个不兼容场景调用安装版 `compose.py`，确认退出码 1、标准输出含 `错误: 场景不兼容，已拒绝合成`、无成品文件、原图 SHA-256 不变；记录具体场景与输出。
- 预览微调流程（AC-20）：对至少 1 个场景实际输出预览并说明方案，模拟用户自然语言指令（如“靠右一点”“太亮”“光从左边来”）各改一组参数重出预览，记录修改前后参数与预览路径，确认最终定稿。
- 迭代上限（AC-21）：至少 1 个场景记录真实的“发现问题 → 改一组 → 重出确认”轮次；流程上限 3 轮写入报告；若 3 轮后仍不达标，如实记录不谎报。
- 中文/空格路径（AC-24）：至少使用一个含中文与空格的输入/输出路径完成合成（任务 20/22 若已覆盖可引用并复测安装版一次）。
- 性能数据引用任务 20 实测（2000×1500 ≤10s、4000×3000 ≤25s、12MP inspect ≤5s），在报告中抄录真实耗时。
- 离线：安装完成后在不联网状态下运行一次安装版合成成功（或在报告如实写明“未断网实测，仅确认脚本无网络调用”；不得编造）。

**验证报告（必须产出，全中文，保留不删）**：`docs/verification/2026-12-18-darcy-person-picture-composite-skill-verification.md`，内容必须包含：
1. 日期、环境（Windows 10 / Python 版本 / Pillow/numpy/scipy/scikit-image/pytest 版本）、模型视觉能力说明；若阻塞则写明阻塞项。
2. 全量测试证据：命令与结果摘要——非集成 129 个用例全绿、集成 6 个用例全绿（含任务 20 三条性能实测值、超预算则优化前后记录）；保留关键红→绿证据引用（各任务完成记录/测试数递进）。
3. 全局安装清单（文件列表）、`setup.bat` 首次与二次运行退出码、自包含调用证据、技能发现验证方式与结果。
4. 端到端场景矩阵验收表（每类：素材、scene、最终 plan 路径、成品绝对路径、报告指标、警告、9.7 逐项结论、看图结论/局限）。
5. 被拒场景记录、预览微调流程记录、迭代上限记录。
6. 验收标准对照：逐条列出设计文档 §14 的 AC-1 ~ AC-28，标注“通过 / 未通过 / 阻塞 / 不适用”并给出证据（测试文件/命令/文档/成品绝对路径）；存在未通过或阻塞项时不得写“全部通过”。
7. 遗留问题与局限（不支持遮挡穿插、未做镜头畸变校正、本地算法在极端光向下只能逼近等）；校准文档与验证报告的互链。
8. 向用户汇报要点：成品示例路径、拒做案例、局限。

- [ ] **步骤 1：复制安装文件到全局技能目录（不含 docs/tests/.venv）并核对清单**。
- [ ] **步骤 2：运行 `setup.bat` 两次验证安装与幂等；验证自包含调用、任意目录可运行；验证技能发现**。
- [ ] **步骤 3：用安装版脚本执行 ≥6 类场景端到端验收矩阵 + ≥2 个被拒场景 + 中文/空格路径 + 离线检查；每类看图对照 9.7 九项并记录指标与绝对路径**。
- [ ] **步骤 4：完成 AC-20 预览微调流程与 AC-21 迭代上限记录**。
- [ ] **步骤 5：复跑全量测试（非集成 129 + 集成 6）并确认全绿；如视觉不可用则写阻塞记录并停止，不勾选**。
- [ ] **步骤 6：撰写 `docs/verification/2026-12-18-darcy-person-picture-composite-skill-verification.md`（含 AC-1~AC-28 逐条对照与所有证据）；向用户汇报验收结论、遗留局限与阻塞项（如有）**。
