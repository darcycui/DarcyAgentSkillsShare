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
