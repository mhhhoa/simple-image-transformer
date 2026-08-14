import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import resize_core  # noqa: E402
from resize_core import (  # noqa: E402
    TARGET_SIZE,
    ResizeMode,
    find_images,
    lamoda_base_dir,
    output_dir_for_selection,
    output_path_for,
    resize_image,
)


def make_source(tmp_path: Path, size=(1800, 2400), name="photo.jpg") -> Path:
    path = tmp_path / name
    Image.new("RGB", size, color=(120, 160, 200)).save(path, quality=95)
    return path


def test_stretch_produces_exact_target_size(tmp_path):
    source = make_source(tmp_path)
    output = tmp_path / "out.jpg"
    result = resize_image(source, output, mode=ResizeMode.STRETCH)
    with Image.open(result.output) as img:
        assert img.size == TARGET_SIZE


def test_crop_produces_exact_target_size_and_ratio(tmp_path):
    source = make_source(tmp_path)
    output = tmp_path / "out.jpg"
    result = resize_image(source, output, mode=ResizeMode.CROP)
    with Image.open(result.output) as img:
        assert img.size == TARGET_SIZE


def test_crop_handles_wider_than_target_source(tmp_path):
    # square source is relatively wider than the 3:4 target -> crops left/right
    source = make_source(tmp_path, size=(2000, 2000))
    output = tmp_path / "out.jpg"
    resize_image(source, output, mode=ResizeMode.CROP)
    with Image.open(output) as img:
        assert img.size == TARGET_SIZE


def test_png_with_alpha_is_handled(tmp_path):
    path = tmp_path / "photo.png"
    Image.new("RGBA", (1800, 2400), color=(10, 20, 30, 128)).save(path)
    output = tmp_path / "out.png"
    result = resize_image(path, output, mode=ResizeMode.STRETCH)
    with Image.open(result.output) as img:
        assert img.size == TARGET_SIZE


def test_find_images_filters_by_extension(tmp_path):
    make_source(tmp_path, name="a.jpg")
    make_source(tmp_path, name="b.png")
    (tmp_path / "notes.txt").write_text("hello")
    found = find_images(tmp_path)
    names = {p.name for p in found}
    assert names == {"a.jpg", "b.png"}


def test_output_path_for_adds_resized_suffix(tmp_path):
    source = tmp_path / "photo.jpg"
    out_dir = tmp_path / "custom"
    result = output_path_for(source, output_dir=out_dir)
    assert result == out_dir / "photo_resized.jpg"


def test_output_dir_for_folder_selection_uses_folder_name(tmp_path, monkeypatch):
    monkeypatch.setattr(resize_core, "downloads_dir", lambda: tmp_path / "Downloads")
    folder = tmp_path / "Товары 15 августа"
    folder.mkdir()
    result = output_dir_for_selection(folder)
    assert result == tmp_path / "Downloads" / "Адаптация для Ламоды" / "Товары 15 августа"


def test_output_dir_for_single_file_selection_has_no_extra_subfolder(tmp_path, monkeypatch):
    monkeypatch.setattr(resize_core, "downloads_dir", lambda: tmp_path / "Downloads")
    file = tmp_path / "photo.jpg"
    file.touch()
    result = output_dir_for_selection(file)
    assert result == tmp_path / "Downloads" / "Адаптация для Ламоды"


def test_lamoda_base_dir_is_under_downloads(tmp_path, monkeypatch):
    monkeypatch.setattr(resize_core, "downloads_dir", lambda: tmp_path / "Downloads")
    assert lamoda_base_dir() == tmp_path / "Downloads" / "Адаптация для Ламоды"
