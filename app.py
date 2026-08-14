"""Streamlit app: crop photos to an exact target size, in batch or one by one."""
from __future__ import annotations

import io
import mimetypes
import tempfile
import zipfile
from fractions import Fraction
from pathlib import Path

import streamlit as st
from streamlit_cropper import st_cropper

from imaging import (
    DEFAULT_TARGET_SIZE,
    SUPPORTED_EXTENSIONS,
    encode_image,
    iter_image_files,
    load_image,
    process_folder,
    resize_exact,
)

FILE_TYPES = [ext.lstrip(".") for ext in sorted(SUPPORTED_EXTENSIONS)]

st.set_page_config(page_title="Фото под нужный формат", page_icon="🖼️", layout="centered")
st.title("🖼️ Обрезка фото под нужный формат")
st.caption("Обрезает лишнее по краям (по центру) и приводит фото к точному размеру в пикселях.")

col1, col2 = st.columns(2)
target_w = col1.number_input("Целевая ширина, px", min_value=1, max_value=10000, value=DEFAULT_TARGET_SIZE[0])
target_h = col2.number_input("Целевая высота, px", min_value=1, max_value=10000, value=DEFAULT_TARGET_SIZE[1])
target_size = (int(target_w), int(target_h))

batch_tab, manual_tab = st.tabs(["📁 Пакетная обработка", "✂️ Индивидуальная обработка"])


def run_batch(src_dir: Path, out_dir: Path) -> list:
    files = list(iter_image_files(src_dir))
    if not files:
        st.warning("В указанной папке нет поддерживаемых изображений.")
        return []

    progress = st.progress(0.0)
    status = st.empty()

    def on_progress(done, total, result):
        progress.progress(done / total)
        status.write(f"{done}/{total}: {result.filename}")

    results = process_folder(src_dir, out_dir, target_size, on_progress=on_progress)
    progress.empty()
    status.empty()
    return results


with batch_tab:
    st.write("Обработайте сразу несколько фото — результат сохранится в новую папку.")
    source_mode = st.radio("Источник фото", ["Папка на диске", "Загрузить файлы"], horizontal=True)

    input_dir_text = ""
    uploaded_files = None
    if source_mode == "Папка на диске":
        input_dir_text = st.text_input("Путь к папке с фото", placeholder="/home/user/photos")
    else:
        uploaded_files = st.file_uploader(
            "Перетащите файлы сюда или выберите вручную",
            type=FILE_TYPES,
            accept_multiple_files=True,
        )

    if input_dir_text:
        src = Path(input_dir_text)
        default_output = str(src.parent / f"{src.name}_{target_size[0]}x{target_size[1]}")
    else:
        default_output = str(Path.cwd() / f"output_{target_size[0]}x{target_size[1]}")
    # Re-key on the source so the suggested path refreshes when it changes, while
    # still letting the user freely overwrite it for a given source.
    output_dir_text = st.text_input(
        "Папка для результата",
        value=default_output,
        key=f"output_dir::{source_mode}::{input_dir_text}",
    )

    if st.button("Обработать", type="primary"):
        output_dir = Path(output_dir_text)
        if source_mode == "Папка на диске":
            if not input_dir_text or not Path(input_dir_text).is_dir():
                st.error("Укажите существующую папку с фото.")
            else:
                st.session_state["batch_results"] = run_batch(Path(input_dir_text), output_dir)
                st.session_state["batch_output_dir"] = str(output_dir)
        else:
            if not uploaded_files:
                st.error("Загрузите хотя бы один файл.")
            else:
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_path = Path(tmp)
                    for uf in uploaded_files:
                        (tmp_path / uf.name).write_bytes(uf.getvalue())
                    st.session_state["batch_results"] = run_batch(tmp_path, output_dir)
                st.session_state["batch_output_dir"] = str(output_dir)

    if "batch_results" in st.session_state:
        results = st.session_state["batch_results"]
        output_dir_done = st.session_state["batch_output_dir"]
        ok = [r for r in results if r.ok]
        failed = [r for r in results if not r.ok]

        if ok:
            st.success(f"Готово: {len(ok)} из {len(results)} сохранено в `{output_dir_done}`")
        if failed:
            st.error("Не удалось обработать:\n" + "\n".join(f"- {r.filename}: {r.message}" for r in failed))

        if ok:
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for r in ok:
                    zf.write(Path(output_dir_done) / r.filename, arcname=r.filename)
            st.download_button(
                "Скачать всё архивом (ZIP)",
                data=zip_buffer.getvalue(),
                file_name=f"{Path(output_dir_done).name}.zip",
                mime="application/zip",
            )

with manual_tab:
    st.write("Загрузите фото, подвиньте рамку (пропорция уже зафиксирована) и скачайте результат.")
    uploaded = st.file_uploader("Фото для ручной обработки", type=FILE_TYPES, accept_multiple_files=False)

    if uploaded:
        image = load_image(io.BytesIO(uploaded.getvalue()))
        ratio = Fraction(target_size[0], target_size[1]).limit_denominator(64)

        cropped = st_cropper(
            image,
            aspect_ratio=(ratio.numerator, ratio.denominator),
            box_color="#FF4B4B",
            realtime_update=True,
        )
        result = resize_exact(cropped, target_size)

        st.write(f"Результат: {result.size[0]}×{result.size[1]} px")
        st.image(result, use_container_width=True)

        suffix = Path(uploaded.name).suffix or ".jpg"
        out_name = f"{Path(uploaded.name).stem}_{target_size[0]}x{target_size[1]}{suffix}"
        st.download_button(
            "Скачать результат",
            data=encode_image(result, suffix),
            file_name=out_name,
            mime=mimetypes.guess_type(out_name)[0] or "application/octet-stream",
        )
    else:
        st.info("Загрузите фото, чтобы начать.")
