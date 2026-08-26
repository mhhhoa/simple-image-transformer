"""Simple desktop app: resize product photos to a fixed marketplace size."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD

from resize_core import (
    MAX_FILE_BYTES,
    ResizeError,
    ResizeMode,
    find_images,
    lamoda_base_dir,
    output_dir_for_selection,
    output_path_for,
    resize_image,
)

APP_TITLE = "Фото под маркетплейс"
APP_VERSION = "1.1"
CREDITS = f"Разработка – Мария Пугачева @mhhhoa  ·  сборка v{APP_VERSION}"
TARGET_LABEL = "2000 × 2666"
STRETCH_LABEL = "Растянуть"
CROP_LABEL = "Обрезать"
MAX_MB_LABEL = f"{MAX_FILE_BYTES // (1024 * 1024)} МБ"

ctk.set_appearance_mode("system")
ctk.set_default_color_theme("blue")


class App(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self) -> None:
        super().__init__()
        self.TkdndVersion = TkinterDnD._require(self)

        self.title(APP_TITLE)
        self.geometry("480x620")
        self.minsize(440, 580)

        self.selected_paths: list[Path] = []
        self.mode_var = ctk.StringVar(value=STRETCH_LABEL)
        self.result_queue: queue.Queue = queue.Queue()

        self._build_ui()
        self.after(100, self._poll_queue)

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        pad = 20

        ctk.CTkLabel(
            self,
            text="Ресайз фото под маркетплейс",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(pady=(pad, 4))

        ctk.CTkLabel(
            self,
            text=f"Приводит фото 1800×2400 к {TARGET_LABEL}, сжимает до {MAX_MB_LABEL}",
            font=ctk.CTkFont(size=13),
            text_color=("gray40", "gray70"),
        ).pack(pady=(0, pad))

        self.drop_zone = ctk.CTkFrame(
            self,
            height=140,
            corner_radius=12,
            border_width=2,
            border_color=("gray70", "gray30"),
        )
        self.drop_zone.pack(fill="x", padx=pad, pady=(0, 12))
        self.drop_zone.pack_propagate(False)

        self.drop_label = ctk.CTkLabel(
            self.drop_zone,
            text="Перетащите файл или папку сюда",
            font=ctk.CTkFont(size=14),
            justify="center",
        )
        self.drop_label.pack(expand=True)

        self.drop_zone.drop_target_register(DND_FILES)
        self.drop_zone.dnd_bind("<<Drop>>", self._on_drop)

        browse_frame = ctk.CTkFrame(self, fg_color="transparent")
        browse_frame.pack(fill="x", padx=pad, pady=(0, 16))
        browse_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(browse_frame, text="Выбрать файл", command=self._browse_file).grid(
            row=0, column=0, sticky="ew", padx=(0, 6)
        )
        ctk.CTkButton(browse_frame, text="Выбрать папку", command=self._browse_folder).grid(
            row=0, column=1, sticky="ew", padx=(6, 0)
        )

        ctk.CTkLabel(self, text="Режим ресайза", font=ctk.CTkFont(size=13)).pack(
            anchor="w", padx=pad
        )
        ctk.CTkLabel(
            self,
            text="Растянуть — просто под размер (искажение <0.1%). Обрезать — без\nискажений, но по краям кадра.",
            font=ctk.CTkFont(size=11),
            text_color=("gray40", "gray70"),
            justify="left",
        ).pack(anchor="w", padx=pad, pady=(0, 6))

        self.mode_switch = ctk.CTkSegmentedButton(
            self, values=[STRETCH_LABEL, CROP_LABEL], variable=self.mode_var
        )
        self.mode_switch.pack(fill="x", padx=pad, pady=(0, 16))

        self.process_button = ctk.CTkButton(
            self,
            text="Обработать",
            height=40,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._start_processing,
            state="disabled",
        )
        self.process_button.pack(fill="x", padx=pad, pady=(0, 12))

        self.progress = ctk.CTkProgressBar(self)
        self.progress.set(0)
        self.progress.pack(fill="x", padx=pad, pady=(0, 8))

        self.status_label = ctk.CTkLabel(self, text="Ничего не выбрано", font=ctk.CTkFont(size=12))
        self.status_label.pack(padx=pad, pady=(0, 6))

        self.open_folder_button = ctk.CTkButton(
            self,
            text="Открыть папку с результатом",
            fg_color="transparent",
            border_width=1,
            command=self._open_output_folder,
            state="disabled",
        )
        self.open_folder_button.pack(fill="x", padx=pad, pady=(0, 14))

        ctk.CTkLabel(
            self,
            text=CREDITS,
            font=ctk.CTkFont(size=11),
            text_color=("gray55", "gray55"),
        ).pack(side="bottom", pady=(0, 12))

    # ------------------------------------------------------------ selection

    def _on_drop(self, event) -> None:
        paths = [Path(p) for p in self.tk.splitlist(event.data)]
        self._set_selection(paths)

    def _browse_file(self) -> None:
        from tkinter import filedialog

        path = filedialog.askopenfilename(
            title="Выберите фото",
            filetypes=[("Изображения", "*.jpg *.jpeg *.png *.webp *.bmp *.tiff")],
        )
        if path:
            self._set_selection([Path(path)])

    def _browse_folder(self) -> None:
        from tkinter import filedialog

        path = filedialog.askdirectory(title="Выберите папку с фото")
        if path:
            self._set_selection([Path(path)])

    def _set_selection(self, paths: list[Path]) -> None:
        self.selected_paths = paths
        if len(paths) == 1 and paths[0].is_dir():
            count = len(find_images(paths[0]))
            self.drop_label.configure(text=f"Папка: {paths[0].name}\n({count} фото)")
        elif len(paths) == 1:
            self.drop_label.configure(text=f"Файл: {paths[0].name}")
        else:
            self.drop_label.configure(text=f"Выбрано файлов: {len(paths)}")
        self.status_label.configure(text="Готово к обработке")
        self.process_button.configure(state="normal")
        self.open_folder_button.configure(state="disabled")
        self.progress.set(0)

    # ----------------------------------------------------------- processing

    def _start_processing(self) -> None:
        if not self.selected_paths:
            return
        mode = ResizeMode.STRETCH if self.mode_var.get() == STRETCH_LABEL else ResizeMode.CROP

        jobs: list[tuple[Path, Path]] = []
        for path in self.selected_paths:
            output_dir = output_dir_for_selection(path)
            if path.is_dir():
                jobs.extend((img, output_dir) for img in find_images(path))
            else:
                jobs.append((path, output_dir))

        if not jobs:
            self.status_label.configure(text="В выбранной папке нет подходящих фото")
            return

        self.process_button.configure(state="disabled")
        self.open_folder_button.configure(state="disabled")
        self.progress.set(0)

        threading.Thread(target=self._process_jobs, args=(jobs, mode), daemon=True).start()

    def _process_jobs(self, jobs: list[tuple[Path, Path]], mode: ResizeMode) -> None:
        total = len(jobs)
        done = 0
        errors: list[str] = []
        compressed = 0

        for source, output_dir in jobs:
            output = output_path_for(source, output_dir)
            try:
                result = resize_image(source, output, mode=mode)
                if result.was_compressed:
                    compressed += 1
            except ResizeError as exc:
                errors.append(str(exc))
            done += 1
            self.result_queue.put(("progress", done, total))

        self.result_queue.put(("done", done, total, errors, compressed))

    def _poll_queue(self) -> None:
        try:
            while True:
                item = self.result_queue.get_nowait()
                if item[0] == "progress":
                    _, done, total = item
                    self.progress.set(done / total)
                    self.status_label.configure(text=f"Обработано {done} из {total}")
                elif item[0] == "done":
                    _, done, total, errors, compressed = item
                    ok = done - len(errors)
                    if errors:
                        text = f"Готово: {ok} из {total}. Ошибок: {len(errors)}"
                    else:
                        text = f"Готово: {done} фото обработано"
                    if compressed:
                        text += f"\nДожато под {MAX_MB_LABEL}: {compressed}"
                    self.status_label.configure(text=text)
                    self.process_button.configure(state="normal")
                    self.open_folder_button.configure(state="normal")
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _open_output_folder(self) -> None:
        path = str(lamoda_base_dir())
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.run(["open", path], check=False)
        else:
            subprocess.run(["xdg-open", path], check=False)


if __name__ == "__main__":
    App().mainloop()
