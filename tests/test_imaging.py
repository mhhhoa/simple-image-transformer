import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image

from imaging import compute_cover_crop_box, cover_crop_resize, DEFAULT_TARGET_SIZE

TARGET = DEFAULT_TARGET_SIZE  # (2000, 2666)


def crop_aspect_ratio(src_size):
    left, top, right, bottom = compute_cover_crop_box(src_size, TARGET)
    return (right - left) / (bottom - top)


def test_matching_ratio_crops_almost_nothing():
    left, top, right, bottom = compute_cover_crop_box((1800, 2400), TARGET)
    assert (right - left) == 1800
    assert (bottom - top) >= 2398  # loses at most a couple of px to rounding


def test_square_source_crops_width():
    left, top, right, bottom = compute_cover_crop_box((1000, 1000), TARGET)
    assert (right - left, bottom - top) == (750, 1000)
    assert left == 125 and right == 875
    assert top == 0 and bottom == 1000


def test_wide_source_crops_width_centered():
    left, top, right, bottom = compute_cover_crop_box((4000, 1000), TARGET)
    assert (bottom - top) == 1000
    assert (right - left) == 750
    assert left == 1625


def test_tall_source_crops_height_centered():
    left, top, right, bottom = compute_cover_crop_box((500, 2000), TARGET)
    assert (right - left) == 500
    assert top == bottom - (bottom - top)
    ratio = crop_aspect_ratio((500, 2000))
    assert abs(ratio - TARGET[0] / TARGET[1]) < 0.001


def test_box_is_within_bounds():
    for src_size in [(1800, 2400), (1000, 1000), (4000, 1000), (500, 2000), (3, 4000)]:
        left, top, right, bottom = compute_cover_crop_box(src_size, TARGET)
        assert 0 <= left < right <= src_size[0]
        assert 0 <= top < bottom <= src_size[1]


def test_cover_crop_resize_produces_exact_target_size():
    for src_size in [(1800, 2400), (1000, 1000), (4000, 1000), (500, 2000)]:
        img = Image.new("RGB", src_size, color="red")
        result = cover_crop_resize(img, TARGET)
        assert result.size == TARGET
