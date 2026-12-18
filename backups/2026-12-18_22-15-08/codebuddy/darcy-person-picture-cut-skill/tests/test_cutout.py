from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

import cutout


@pytest.mark.parametrize("name", ["a.png", "b.JPG", "c.Jpeg", "d.WEBP"])
def test_is_supported_accepts_case_insensitive_formats(name):
    assert cutout.is_supported(Path(name)) is True


@pytest.mark.parametrize("name", ["a.gif", "b.txt", "c", "d.svg"])
def test_is_supported_rejects_other_formats(name):
    assert cutout.is_supported(Path(name)) is False


def test_output_path_for_uses_sibling_output_dir_and_png_suffix():
    result = cutout.output_path_for(Path("/photos/P1056508.JPG"))
    assert result == Path("/photos/output/P1056508.png")


def test_sha256_detects_content_change(tmp_path):
    target = tmp_path / "sample.txt"
    target.write_text("hello")
    first = cutout.sha256(target)
    target.write_text("hello!")
    assert cutout.sha256(target) != first


def test_remove_background_saves_rgba_png_and_creates_output_dir(tmp_path):
    src = tmp_path / "input.jpg"
    Image.new("RGB", (2, 2), "red").save(src)
    dst = tmp_path / "output" / "out.png"
    fake_result = Image.new("RGBA", (2, 2), (255, 0, 0, 128))
    session = object()

    with patch.object(cutout, "remove", return_value=fake_result) as mock_remove:
        result = cutout.remove_background(src, dst, session)

    assert result == dst
    assert dst.is_file()
    with Image.open(dst) as saved:
        assert saved.format == "PNG"
        assert saved.mode == "RGBA"
    assert dst.parent.is_dir()
    mock_remove.assert_called_once()
    assert mock_remove.call_args.args[0].size == (2, 2)
    assert mock_remove.call_args.kwargs["session"] is session


def test_cutout_loads_human_model_and_preserves_original(tmp_path):
    src = tmp_path / "portrait.webp"
    Image.new("RGB", (2, 2), "blue").save(src, format="WEBP")
    before = cutout.sha256(src)
    expected = tmp_path / "output" / "portrait.png"
    # 带不透明主体（占比 100%），代表合格人像图；全透明会被新逻辑判为风景图
    fake_result = Image.new("RGBA", (2, 2), (0, 0, 255, 255))

    with patch.object(cutout, "load_session", return_value="SESSION") as mock_load, \
         patch.object(cutout, "remove", return_value=fake_result):
        result = cutout.cutout(src)

    assert result == expected
    assert cutout.sha256(src) == before
    mock_load.assert_called_once_with("u2net_human_seg")


def test_cutout_rejects_missing_file_without_loading_model(tmp_path):
    with patch.object(cutout, "load_session") as mock_load:
        with pytest.raises(FileNotFoundError):
            cutout.cutout(tmp_path / "missing.png")
    mock_load.assert_not_called()


def test_cutout_rejects_unsupported_format_without_loading_model(tmp_path):
    src = tmp_path / "a.gif"
    src.write_bytes(b"GIF89a")
    with patch.object(cutout, "load_session") as mock_load:
        with pytest.raises(ValueError, match="不支持"):
            cutout.cutout(src)
    mock_load.assert_not_called()


def test_main_returns_zero_and_prints_path_on_success(tmp_path, capsys):
    src = tmp_path / "p.jpg"
    Image.new("RGB", (2, 2)).save(src)
    with patch.object(cutout, "cutout", return_value=tmp_path / "output" / "p.png") as mock_cut:
        code = cutout.main([str(src)])
    assert code == 0
    assert "p.png" in capsys.readouterr().out
    mock_cut.assert_called_once_with(src, "u2net_human_seg", 0.05, True, 240, 10, 10)


def test_main_returns_two_on_unsupported_format(tmp_path, capsys):
    src = tmp_path / "a.gif"
    src.write_bytes(b"GIF89a")
    assert cutout.main([str(src)]) == 2
    assert "错误" in capsys.readouterr().err


def test_subject_ratio_counts_opaque_pixels():
    # 2x2 图片：1 个不透明 + 1 个半透明(alpha=127 不计) + 2 个透明 -> 占比 0.25
    img = Image.new("RGBA", (2, 2), (0, 0, 0, 0))
    img.putpixel((0, 0), (255, 0, 0, 255))
    img.putpixel((1, 0), (255, 0, 0, 127))
    assert cutout.subject_ratio(img) == 0.25


def test_cutout_skips_when_subject_ratio_below_threshold(tmp_path):
    src = tmp_path / "scenery.jpg"
    Image.new("RGB", (20, 20), "blue").save(src)
    # 主体占比 1%（1 个不透明 / 100 像素），低于默认 5%
    fake = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    fake.putpixel((0, 0), (0, 0, 255, 255))
    with patch.object(cutout, "load_session", return_value="SESSION"), \
         patch.object(cutout, "remove", return_value=fake):
        with pytest.raises(cutout.NoPortraitError, match="未检测到人像主体"):
            cutout.cutout(src)
    assert not (tmp_path / "output" / "scenery.png").exists()


def test_cutout_accepts_custom_threshold(tmp_path):
    src = tmp_path / "small.jpg"
    Image.new("RGB", (10, 10), "blue").save(src)
    # 主体占比 1%；阈值为 0.005（0.5%）时应正常处理而非跳过
    fake = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    fake.putpixel((0, 0), (0, 0, 255, 255))
    with patch.object(cutout, "load_session", return_value="SESSION"), \
         patch.object(cutout, "remove", return_value=fake):
        result = cutout.cutout(src, min_subject_ratio=0.005)
    assert result == tmp_path / "output" / "small.png"


def test_main_returns_three_on_no_portrait(tmp_path, capsys):
    src = tmp_path / "scenery.jpg"
    Image.new("RGB", (2, 2), "blue").save(src)
    with patch.object(cutout, "cutout", side_effect=cutout.NoPortraitError("未检测到人像主体")):
        code = cutout.main([str(src)])
    assert code == 3
    assert "未检测到人像主体" in capsys.readouterr().out


def test_cutout_enables_alpha_matting_with_defaults(tmp_path):
    src = tmp_path / "p.jpg"
    Image.new("RGB", (2, 2), "red").save(src)
    result = Image.new("RGBA", (2, 2), (255, 0, 0, 255))
    with patch.object(cutout, "load_session", return_value="SESSION"), \
         patch.object(cutout, "remove", return_value=result) as mock_remove:
        cutout.cutout(src)
    kwargs = mock_remove.call_args.kwargs
    assert kwargs["alpha_matting"] is True
    assert kwargs["alpha_matting_foreground_threshold"] == 240
    assert kwargs["alpha_matting_background_threshold"] == 10
    assert kwargs["alpha_matting_erode_size"] == 10


def test_cutout_can_disable_alpha_matting(tmp_path):
    src = tmp_path / "p.jpg"
    Image.new("RGB", (2, 2), "red").save(src)
    result = Image.new("RGBA", (2, 2), (255, 0, 0, 255))
    with patch.object(cutout, "load_session", return_value="SESSION"), \
         patch.object(cutout, "remove", return_value=result) as mock_remove:
        cutout.cutout(src, alpha_matting=False)
    assert mock_remove.call_args.kwargs["alpha_matting"] is False


def test_cutout_passes_custom_matting_thresholds(tmp_path):
    src = tmp_path / "p.jpg"
    Image.new("RGB", (2, 2), "red").save(src)
    result = Image.new("RGBA", (2, 2), (255, 0, 0, 255))
    with patch.object(cutout, "load_session", return_value="SESSION"), \
         patch.object(cutout, "remove", return_value=result) as mock_remove:
        cutout.cutout(src, fg_threshold=250, bg_threshold=20, erode_size=5)
    kwargs = mock_remove.call_args.kwargs
    assert kwargs["alpha_matting_foreground_threshold"] == 250
    assert kwargs["alpha_matting_background_threshold"] == 20
    assert kwargs["alpha_matting_erode_size"] == 5


def test_main_passes_no_alpha_matting_flag(tmp_path):
    src = tmp_path / "p.jpg"
    Image.new("RGB", (2, 2), "red").save(src)
    with patch.object(cutout, "cutout", return_value=tmp_path / "out" / "p.png") as mock_cut:
        code = cutout.main([str(src), "--no-alpha-matting"])
    assert code == 0
    assert mock_cut.call_args.args[3] is False  # alpha_matting 位置参数
