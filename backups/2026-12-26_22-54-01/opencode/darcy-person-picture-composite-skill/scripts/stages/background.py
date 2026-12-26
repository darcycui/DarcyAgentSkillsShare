"""S1 背景微调：线性光曝光/白平衡，sRGB 编码输入输出。"""

from __future__ import annotations

import numpy as np

from scripts.core import (
    clip_rgb_hue_preserved, lab_to_rgb, linear_to_srgb, rgb_to_lab, srgb_to_linear,
    white_balance_gains,
)
from scripts.params import BackgroundGrade


def apply_background_grade(rgb: np.ndarray, grade: BackgroundGrade) -> np.ndarray:
    arr = np.asarray(rgb, dtype=np.float32)
    if grade == BackgroundGrade():
        return arr.copy()

    lin = srgb_to_linear(arr)
    gains = white_balance_gains(grade.temperature, 0.0)
    lin = lin * np.asarray(gains, dtype=np.float32)
    lin = lin * float(2.0 ** grade.exposure_ev)
    out = linear_to_srgb(lin)

    if grade.contrast != 0.0:
        out = 0.5 + (out - 0.5) * (1.0 + grade.contrast)
        out = clip_rgb_hue_preserved(out)

    if grade.saturation != 0.0:
        lab = rgb_to_lab(out).copy()
        factor = 1.0 + grade.saturation
        lab[..., 1] *= factor
        lab[..., 2] *= factor
        out = lab_to_rgb(lab)
        out = clip_rgb_hue_preserved(out)

    return np.asarray(out, dtype=np.float32)
