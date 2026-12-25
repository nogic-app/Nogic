# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

backend_dir = Path(SPECPATH)
data_dir = backend_dir / "data"
fonts_dir = data_dir / "fonts"
# The international build ships without law sources. The backup folder is a
# developer archive and must not bloat (or seed) the packaged app.
bundled_data = [
    (str(item), "data")
    for item in data_dir.iterdir()
    if item.name not in {"laws_backup", "fonts", "books", "image_cache"}
]
template_data = (
    str(backend_dir.parent / "Nogic" / "src" / "data" / "templates"),
    "data/templates",
)
# Tier-2 chart template PNGs live beside the backend modules.
asset_data = (str(backend_dir / "assets"), "assets")
font_data = [(str(item), "data/fonts") for item in fonts_dir.iterdir()]
app_icon = backend_dir.parent / "Nogic" / "public" / "app-icon.png"

hidden_imports = [
    # pdfplumber loads its PDFium renderer lazily when OCR needs page images.
    "pypdfium2",
    "pdfplumber",
    "pypdf",
    "reportlab",
    "docx",
    "duckduckgo_search",
    "ollama",
    "openpyxl",
    "pptx",
    "matplotlib",
    "seaborn",
    "session_logger",
    # The Scribe worker downloads and runs faster-whisper models locally.
    "faster_whisper",
    "ctranslate2",
    "huggingface_hub",
    "tokenizers",
    "onnxruntime",
    "av",
]
hidden_imports.extend(collect_submodules("duckduckgo_search"))
hidden_imports.extend(collect_submodules("faster_whisper"))
a = Analysis(
    [str(backend_dir / "main.py")],
    pathex=[str(backend_dir)],
    datas=[
        *bundled_data,
        template_data,
        asset_data,
        *font_data,
        (str(app_icon), "data"),
    ],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="nogic-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
)
