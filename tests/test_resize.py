import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from resize_core import (  # noqa: E402
    TARGET_SIZE,
    ResizeMode,
    find_images,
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


def test_output_path_for_default_uses_resized_subfolder(tmp_path):
    source = tmp_path / "photo.jpg"
    result = output_path_for(source)
    assert result == tmp_path / "resized" / "photo.jpg"


def test_output_path_for_explicit_output_dir(tmp_path):
    source = tmp_path / "photo.jpg"
    out_dir = tmp_path / "custom"
    result = output_path_for(source, output_dir=out_dir)
    assert result == out_dir / "photo.jpg"
