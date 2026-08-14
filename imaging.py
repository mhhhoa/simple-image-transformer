"""Core image processing: center-crop to a target aspect ratio and resize exactly."""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator

from PIL import Image, ImageOps

DEFAULT_TARGET_SIZE = (2000, 2666)
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
JPEG_QUALITY = 95


def compute_cover_crop_box(src_size: tuple[int, int], target_size: tuple[int, int]) -> tuple[int, int, int, int]:
    """Largest centered box in src_size matching target_size's aspect ratio."""
    src_w, src_h = src_size
    target_w, target_h = target_size
    src_ratio = src_w / src_h
    target_ratio = target_w / target_h

    if src_ratio > target_ratio:
        crop_h = src_h
        crop_w = round(src_h * target_ratio)
    else:
        crop_w = src_w
        crop_h = round(src_w / target_ratio)

    left = (src_w - crop_w) // 2
    top = (src_h - crop_h) // 2
    return left, top, left + crop_w, top + crop_h


def cover_crop_resize(image: Image.Image, target_size: tuple[int, int]) -> Image.Image:
    """Center-crop to the target aspect ratio, then resize to the exact target size."""
    box = compute_cover_crop_box(image.size, target_size)
    return image.crop(box).resize(target_size, Image.LANCZOS)


def resize_exact(image: Image.Image, target_size: tuple[int, int]) -> Image.Image:
    return image.resize(target_size, Image.LANCZOS)


def load_image(path: str | Path) -> Image.Image:
    """Open an image and normalize EXIF rotation so pixel data matches visual orientation."""
    image = Image.open(path)
    image.load()
    return ImageOps.exif_transpose(image)


def encode_image(image: Image.Image, suffix: str) -> bytes:
    """Encode an image to bytes for the format implied by a filename suffix (e.g. '.jpg')."""
    suffix = suffix.lower()
    if suffix in (".jpg", ".jpeg") and image.mode in ("RGBA", "P", "LA"):
        image = image.convert("RGB")
    save_kwargs = {"quality": JPEG_QUALITY, "optimize": True} if suffix in (".jpg", ".jpeg") else {}
    buffer = io.BytesIO()
    image.save(buffer, format=Image.registered_extensions()[suffix], **save_kwargs)
    return buffer.getvalue()


def save_image(image: Image.Image, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encode_image(image, path.suffix))


def iter_image_files(folder: str | Path) -> Iterator[Path]:
    folder = Path(folder)
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            yield path


@dataclass
class BatchResult:
    filename: str
    ok: bool
    message: str = ""


def process_folder(
    input_dir: str | Path,
    output_dir: str | Path,
    target_size: tuple[int, int] = DEFAULT_TARGET_SIZE,
    on_progress: Callable[[int, int, BatchResult], None] | None = None,
) -> list[BatchResult]:
    files = list(iter_image_files(input_dir))
    output_dir = Path(output_dir)
    results: list[BatchResult] = []

    for index, src_path in enumerate(files, start=1):
        try:
            image = load_image(src_path)
            processed = cover_crop_resize(image, target_size)
            save_image(processed, output_dir / src_path.name)
            result = BatchResult(src_path.name, ok=True)
        except Exception as exc:  # noqa: BLE001 - surfaced per-file in the UI/report
            result = BatchResult(src_path.name, ok=False, message=str(exc))
        results.append(result)
        if on_progress:
            on_progress(index, len(files), result)

    return results
