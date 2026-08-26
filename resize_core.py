"""Core resize logic — no GUI dependencies, so it can be unit-tested headlessly."""

from __future__ import annotations

import io
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from PIL import Image, ImageOps

TARGET_SIZE = (2000, 2666)  # width, height
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}
JPEG_QUALITY = 95
LAMODA_FOLDER_NAME = "Адаптация для Ламоды"

MAX_FILE_BYTES = 5 * 1024 * 1024  # Lamoda rejects uploads above 5 MB
# Tried highest-first; the first quality that fits the limit wins. 95 is
# visually indistinguishable from the original, and a 2000x2666 photo
# normally lands at 1-2 MB, so the lower steps rarely come into play.
# 60 is the floor: below that compression artifacts become visible, and a
# real photo that still exceeds the limit at 60 is better surfaced as an
# error than silently written out in a state the marketplace will reject.
QUALITY_LADDER = (95, 92, 88, 84, 80, 75, 70, 65, 60)
JPEG_EXTENSIONS = {".jpg", ".jpeg"}
LOSSY_EXTENSIONS = JPEG_EXTENSIONS | {".webp"}


class ResizeMode(str, Enum):
    STRETCH = "stretch"
    CROP = "crop"


class ResizeError(Exception):
    pass


@dataclass
class ResizeResult:
    source: Path
    output: Path
    size_bytes: int
    quality: int | None  # None for formats saved without a quality setting

    @property
    def was_compressed(self) -> bool:
        return self.quality is not None and self.quality < JPEG_QUALITY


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


def _encode(img: Image.Image, image_format: str, quality: int | None) -> bytes:
    buffer = io.BytesIO()
    save_kwargs: dict = {"optimize": True}
    if quality is not None:
        save_kwargs["quality"] = quality
    img.save(buffer, format=image_format, **save_kwargs)
    return buffer.getvalue()


def _encode_within_limit(
    img: Image.Image, suffix: str, max_bytes: int
) -> tuple[bytes, str, int | None]:
    """Encode `img` so the result fits `max_bytes`.

    Returns (data, suffix, quality). Lossy formats walk the quality ladder
    highest-first and keep the best one that fits. PNG has no quality dial,
    so an oversized PNG is re-encoded as JPEG — a 2000x2666 photo saved as
    PNG is several times over the limit and cannot be brought down otherwise.
    """
    suffix = suffix.lower()

    if suffix in LOSSY_EXTENSIONS:
        image_format = "WEBP" if suffix == ".webp" else "JPEG"
        smallest = 0
        for quality in QUALITY_LADDER:
            data = _encode(img, image_format, quality)
            if len(data) <= max_bytes:
                return data, suffix, quality
            smallest = len(data)
        raise ValueError(
            f"не удалось ужать до {max_bytes // (1024 * 1024)} МБ "
            f"(минимум {smallest / 1024 / 1024:.1f} МБ при качестве "
            f"{QUALITY_LADDER[-1]})"
        )

    data = _encode(img, "PNG", None)
    if len(data) <= max_bytes:
        return data, suffix, None

    jpeg_source = img.convert("RGB") if img.mode in ("RGBA", "P", "LA") else img
    return _encode_within_limit(jpeg_source, ".jpg", max_bytes)


def resize_image(
    source: Path,
    output: Path,
    mode: ResizeMode = ResizeMode.STRETCH,
    target_size: tuple[int, int] = TARGET_SIZE,
    max_bytes: int = MAX_FILE_BYTES,
) -> ResizeResult:
    try:
        with Image.open(source) as img:
            img = ImageOps.exif_transpose(img)  # respect camera rotation
            if img.mode in ("RGBA", "P") and output.suffix.lower() in JPEG_EXTENSIONS:
                img = img.convert("RGB")

            if mode == ResizeMode.STRETCH:
                result_img = img.resize(target_size, Image.LANCZOS)
            else:
                result_img = _fit_by_crop(img, target_size)

            data, suffix, quality = _encode_within_limit(
                result_img, output.suffix, max_bytes
            )
            output = output.with_suffix(suffix)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(data)
    except Exception as exc:  # noqa: BLE001 - surface any failure to the caller
        raise ResizeError(f"{source.name}: {exc}") from exc

    return ResizeResult(
        source=source, output=output, size_bytes=len(data), quality=quality
    )


def _win_downloads_dir() -> Path:
    import ctypes

    class GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", ctypes.c_ulong),
            ("Data2", ctypes.c_ushort),
            ("Data3", ctypes.c_ushort),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    folderid_downloads = GUID(
        0x374DE290,
        0x123F,
        0x4565,
        (ctypes.c_ubyte * 8)(0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B),
    )
    path_ptr = ctypes.c_wchar_p()
    ctypes.windll.shell32.SHGetKnownFolderPath(  # type: ignore[attr-defined]
        ctypes.byref(folderid_downloads), 0, 0, ctypes.byref(path_ptr)
    )
    return Path(path_ptr.value)


def downloads_dir() -> Path:
    """The user's Downloads folder, resolved correctly even if relocated."""
    if sys.platform == "win32":
        try:
            return _win_downloads_dir()
        except OSError:
            pass
    return Path.home() / "Downloads"


def lamoda_base_dir() -> Path:
    return downloads_dir() / LAMODA_FOLDER_NAME


def output_dir_for_selection(selection: Path) -> Path:
    """Where resized copies of files under `selection` should be saved.

    A selected folder gets its own subfolder (named after it) inside the
    Lamoda base dir, so results from different batches don't mix. A single
    selected file is saved directly in the Lamoda base dir.
    """
    base = lamoda_base_dir()
    if selection.is_dir():
        return base / selection.name
    return base


def output_path_for(source: Path, output_dir: Path) -> Path:
    return output_dir / f"{source.stem}_resized{source.suffix}"
