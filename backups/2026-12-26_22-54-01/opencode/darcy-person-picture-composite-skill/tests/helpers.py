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
