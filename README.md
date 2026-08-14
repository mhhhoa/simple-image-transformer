# simple-image-transformer

Простое веб-приложение для обрезки и приведения фото к точному размеру (по умолчанию 1800×2400 → 2000×2666, но размер можно менять).

Если пропорции исходного фото не совпадают с целевыми — лишнее по краям обрезается по центру, затем фото масштабируется до точного размера.

## Установка и запуск

### Windows 11

1. Установи Python (если ещё не установлен): [python.org/downloads](https://www.python.org/downloads/) → при установке обязательно поставь галочку **Add python.exe to PATH**.
2. Скачай код: на странице репозитория `Code → Download ZIP` и распакуй, либо `git clone`, если есть Git.
3. Открой PowerShell в папке проекта (в проводнике: правая кнопка на папке → «Открыть в терминале»).
4. Выполни по очереди:
   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   streamlit run app.py
   ```
5. Если PowerShell откажется активировать окружение с ошибкой про "execution policy" — выполни один раз:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   ```
   и повтори шаг 4.

Браузер откроется сам на `http://localhost:8501`. В следующий раз для запуска достаточно шагов 3 и `.venv\Scripts\Activate.ps1` + `streamlit run app.py` (venv и зависимости уже будут установлены).

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Приложение откроется в браузере по адресу `http://localhost:8501`.

## Возможности

- **Пакетная обработка** — указать папку с фото на диске (или загрузить несколько файлов) и получить готовые фото в новой папке одним нажатием.
- **Индивидуальная обработка** — загрузить одно фото, вручную подвинуть рамку кропа (пропорция уже зафиксирована под целевой размер) и скачать результат.

Поддерживаемые форматы: JPG, PNG, BMP, TIFF, WEBP.

## Тесты

```bash
pip install pytest
pytest
```
