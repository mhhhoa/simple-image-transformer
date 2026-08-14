"""Core resize logic — no GUI dependencies, so it can be unit-tested headlessly."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from PIL import Image, ImageOps

TARGET_SIZE = (2000, 2666)  # width, height
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}
JPEG_QUALITY = 95


class ResizeMode(str, Enum):
    STRETCH = "stretch"
    CROP = "crop"


class ResizeError(Exception):
    pass


@dataclass
class ResizeResult:
    source: Path
    output: Path


def find_images(folder: Path) -> list[Path]:
    return sorted(
        p for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def _fit_by_crop(img: Image.Image, target_size: tuple[int, int]) -> Image.Image:
    target_w, target_h = target_size
    target_ratio = target_w / target_h
    src_w, src_h = img.size
    src_ratio = src_w / src_h

    if src_ratio > target_ratio:
        # source is relatively wider -> crop left/right
        new_w = round(src_h * target_ratio)
        left = (src_w - new_w) // 2
        box = (left, 0, left + new_w, src_h)
    else:
        # source is relatively taller -> crop top/bottom
        new_h = round(src_w / target_ratio)
        top = (src_h - new_h) // 2
        box = (0, top, src_w, top + new_h)

    cropped = img.crop(box)
    return cropped.resize(target_size, Image.LANCZOS)


def resize_image(
    source: Path,
    output: Path,
    mode: ResizeMode = ResizeMode.STRETCH,
    target_size: tuple[int, int] = TARGET_SIZE,
    quality: int = JPEG_QUALITY,
) -> ResizeResult:
    try:
        with Image.open(source) as img:
            img = ImageOps.exif_transpose(img)  # respect camera rotation
            if img.mode in ("RGBA", "P") and source.suffix.lower() in (".jpg", ".jpeg"):
                img = img.convert("RGB")

            if mode == ResizeMode.STRETCH:
                result_img = img.resize(target_size, Image.LANCZOS)
            else:
                result_img = _fit_by_crop(img, target_size)

            output.parent.mkdir(parents=True, exist_ok=True)
            save_kwargs = {}
            if output.suffix.lower() in (".jpg", ".jpeg"):
                save_kwargs = {"quality": quality, "optimize": True}
            result_img.save(output, **save_kwargs)
    except Exception as exc:  # noqa: BLE001 - surface any failure to the caller
        raise ResizeError(f"{source.name}: {exc}") from exc

    return ResizeResult(source=source, output=output)


def output_path_for(source: Path, output_dir: Path | None = None) -> Path:
    """Where to save the resized copy of `source`.

    If output_dir is given, save there with the original filename.
    Otherwise save next to the source inside a `resized/` subfolder.
    """
    if output_dir is not None:
        return output_dir / source.name
    return source.parent / "resized" / source.name
