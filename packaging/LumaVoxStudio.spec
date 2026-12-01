# -*- mode: python ; coding: utf-8 -*-
# LumaVox Studio (v2.0) - PyInstaller 6.x (--onedir / --noconsole) Build Configuration
# Usage from project root: py -3.12 -m PyInstaller packaging/LumaVoxStudio.spec --noconfirm

import shutil
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules, copy_metadata

PROJECT_DIR = Path(SPECPATH).resolve().parent

datas = []
binaries = []
hiddenimports = [
    "core", "core.i18n", "core.arabic_phonetics", "core.language_phonetics",
    "core.multilingual_datasets", "core.expressive_parser", "core.omnivoice_sidecar",
    "core.config_manager", "core.studyo_motoru", "core.batch_worker",
    "ui", "ui.i18n_bridge", "ui.studio_widgets", "ui.expressive_widgets",
    "ui.main_window", "ui.tab_shared", "ui.dialogue_workers", "ui.tab_batch",
    "ui.tab_dialogue_mixin", "ui.tab_longtext_mixin", "ui.tab_dialogue_text",
    "ui.studyo_sekmeler_b", "ui.setup_wizard", "ui.theme_and_params",
    "ui.arabic_tashkeel", "ui.guide_and_updater", "ui.rehber_ve_guncelleyici",
    "torch", "torchaudio", "transformers", "accelerate", "huggingface_hub",
    "safetensors", "safetensors.torch", "tokenizers", "einops", "einops.layers",
    "einops.layers.torch", "einx", "omegaconf", "soxr", "soundfile", "_soundfile_data",
    "scipy", "scipy.signal", "scipy.fft", "scipy.special", "scipy.ndimage", "scipy.linalg",
    "matplotlib", "matplotlib.pyplot", "librosa", "librosa.filters", "librosa.core", "edge_tts", "aiohttp", "aiosignal",
    "frozenlist", "multidict", "yarl", "certifi", "openpyxl", "openpyxl.styles",
    "openpyxl.worksheet.datavalidation", "openpyxl.utils", "sqlite3", "winsound",
    "unicodedata", "ctypes", "ctypes.wintypes", "xml.etree.ElementTree",
]

for pkg in ("soxr", "soundfile", "_soundfile_data", "einx", "einops", "omegaconf", "edge_tts", "openpyxl"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

for pkg in ("TTS", "trainer", "coqpit", "perth", "chatterbox", "kokoro", "misaki", "spacy_pkuseg", "s3tokenizer", "conformer", "diffusers", "gruut", "gruut_ipa", "gruut_lang_en", "gruut_lang_es", "gruut_lang_fr", "gruut_lang_de"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

for pkg in ("librosa", "transformers", "accelerate", "huggingface_hub"):
    try:
        datas += collect_data_files(pkg)
        hiddenimports += collect_submodules(pkg)
    except Exception:
        pass

for dist_name in [
    "torch", "torchaudio", "transformers", "accelerate", "huggingface_hub",
    "safetensors", "tokenizers", "tqdm", "regex", "requests", "packaging",
    "filelock", "numpy", "scipy", "soundfile", "librosa", "soxr", "einops",
    "einx", "omegaconf", "edge-tts", "openpyxl", "coqui-tts", "TTS",
    "chatterbox-tts", "kokoro",
]:
    try:
        datas += copy_metadata(dist_name)
    except Exception:
        pass

EXCLUDES = [
    "torchvision", "tkinter", "notebook", "ipython",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.Qt3DCore",
    "PySide6.Qt3DRender", "PySide6.Qt3DInput", "PySide6.Qt3DLogic", "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtPdf",
    "PySide6.QtPdfWidgets", "PySide6.QtSql", "PySide6.QtTest",
]

icon_path = PROJECT_DIR / "assets" / "app_icon.ico"
icon_file = str(icon_path) if icon_path.exists() else None

a = Analysis(
    [str(PROJECT_DIR / "main.py")],
    pathex=[str(PROJECT_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=list(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
    module_collection_mode={
        "TTS": "pyz+py",
        "coqpit": "pyz+py",
        "trainer": "pyz+py",
        "gruut": "pyz+py",
        "librosa": "pyz+py",
        "numba": "pyz+py",
        "llvmlite": "pyz+py",
        "typeguard": "pyz+py",
        "inflect": "pyz+py",
        "chatterbox": "pyz+py",
        "perth": "pyz+py",
        "torchaudio": "pyz+py",
    },
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="LumaVoxStudio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=icon_file,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="LumaVoxStudio",
)

DIST_APP_DIR = Path(DISTPATH) / "LumaVoxStudio"
if DIST_APP_DIR.exists():
    print("\n[PACK] Copying LumaVox Studio v2.0 runtime assets...")
    for sub in ("assets/voices", "locales", "config", "core", "tools", "cikti_sesler", "referans_sesler_ozel"):
        (DIST_APP_DIR / sub).mkdir(parents=True, exist_ok=True)
    if icon_path.exists():
        shutil.copy2(icon_path, DIST_APP_DIR / "assets" / "app_icon.ico")
    ffmpeg_src = PROJECT_DIR / "tools" / "ffmpeg.exe"
    if ffmpeg_src.exists():
        shutil.copy2(ffmpeg_src, DIST_APP_DIR / "tools" / "ffmpeg.exe")
    if (PROJECT_DIR / "assets" / "voices").exists():
        for wav_p in (PROJECT_DIR / "assets" / "voices").glob("ref_*.wav"):
            shutil.copy2(wav_p, DIST_APP_DIR / "assets" / "voices" / wav_p.name)
    for loc_p in (PROJECT_DIR / "locales").glob("*.json"):
        shutil.copy2(loc_p, DIST_APP_DIR / "locales" / loc_p.name)
    for kok_f in ("version.json", "README.md", "LICENSE", "SECURITY.md", "CONTRIBUTING.md"):
        if (PROJECT_DIR / kok_f).exists():
            shutil.copy2(PROJECT_DIR / kok_f, DIST_APP_DIR / kok_f)
    for cfg_f in ("factory_presets.json", "voice_pool.json", "tashkeel_sozluk.json", "pronunciation_lexicon.json"):
        if (PROJECT_DIR / "config" / cfg_f).exists():
            shutil.copy2(PROJECT_DIR / "config" / cfg_f, DIST_APP_DIR / "config" / cfg_f)
    shutil.copy2(PROJECT_DIR / "core" / "omnivoice_sidecar.py", DIST_APP_DIR / "core" / "omnivoice_sidecar.py")
    print("[DONE] dist/LumaVoxStudio is ready for Inno Setup!\n")
