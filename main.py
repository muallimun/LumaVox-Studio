#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LUMAVOX STUDIO (v2.0) — MULTILINGUAL NEURAL TTS & DIALOGUE STUDIO LAUNCHER (main.py)
Developed by Muallimun EdTech (https://www.muallimun.com)
"""
from core.i18n import tr

import os
import sys
import warnings
import importlib.util
import importlib.machinery
from pathlib import Path

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

APP_VERSION = "2.0.0"
GITHUB_REPO_DEFAULT = "muallimun/LumaVox-Studio"

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["TRANSFORMERS_NO_TORCHVISION"] = "1"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

sys.modules["torchvision"] = None
_orig_find_spec = importlib.util.find_spec


def _guvenli_find_spec(name, package=None):
    if name == "torchvision" or name.startswith("torchvision."):
        return None
    if name == "torchaudio" or name.startswith("torchaudio."):
        mod = sys.modules.get(name)
        if mod is not None and getattr(mod, "__spec__", None) is not None:
            return mod.__spec__
        try:
            return _orig_find_spec(name, package)
        except Exception:
            return importlib.machinery.ModuleSpec(name, loader=None)
    return _orig_find_spec(name, package)


importlib.util.find_spec = _guvenli_find_spec
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(sys.executable).resolve().parent
else:
    PROJECT_ROOT = Path(__file__).resolve().parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Yerel tools/ffmpeg.exe ve proje kök dizinini PATH'e ekle
_ek_yollar = [str(PROJECT_ROOT / "tools"), str(PROJECT_ROOT)]
_mevcut_path = os.environ.get("PATH", "")
for _p in reversed(_ek_yollar):
    if os.path.isdir(_p) and _p not in _mevcut_path:
        os.environ["PATH"] = _p + os.pathsep + os.environ.get("PATH", "")


def _windows_uyari_penceresi_goster(baslik: str, mesaj: str) -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, mesaj, baslik, 0x10)
        except Exception:
            pass


def temel_ortam_kontrolu() -> bool:
    eksikler = []
    for mod_adi, pip_adi in [
        ("PySide6", "PySide6"),
        ("numpy", "numpy"),
        ("soundfile", "soundfile"),
        ("scipy", "scipy"),
    ]:
        try:
            __import__(mod_adi)
        except ImportError:
            eksikler.append(pip_adi)

    if eksikler:
        paket_str = " ".join(eksikler)
        mesaj = (
            f"Missing core libraries / Eksik temel kütüphaneler: {', '.join(eksikler)}\n\n"
            f"Install command / Kurulum komutu:\n"
            f"{sys.executable} -m pip install {paket_str}"
        )
        _windows_uyari_penceresi_goster("LumaVox Studio — Missing Dependencies", mesaj)
        return False
    return True


def main() -> int:
    if not temel_ortam_kontrolu():
        return 1

    import tempfile
    from PySide6.QtCore import Qt, QLockFile
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication, QMessageBox

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("LumaVox Studio")
    app.setOrganizationName("Muallimun EdTech")
    app.setApplicationVersion(APP_VERSION)
    app.setFont(QFont("Segoe UI", 9))

    ikon_adaylari = [
        PROJECT_ROOT / "assets" / "app_icon.ico",
        PROJECT_ROOT / "app_icon.ico",
    ]
    for ikon_yol in ikon_adaylari:
        if ikon_yol.is_file():
            app.setWindowIcon(QIcon(str(ikon_yol)))
            break

    # Bağımsız Tekil Çalıştırma Kilidi (Eski MuallimunStudyoPro ile çakışmaz)
    kilit_yolu = os.path.join(tempfile.gettempdir(), "lumavox_studio_v2.lock")
    tekil_kilit = QLockFile(kilit_yolu)
    tekil_kilit.setStaleLockTime(30000)
    kilit_alindi = tekil_kilit.tryLock(100)
    if not kilit_alindi and tekil_kilit.removeStaleLockFile():
        kilit_alindi = tekil_kilit.tryLock(100)
    if not kilit_alindi:
        QMessageBox.warning(
            None,
            "LumaVox Studio",
            tr('auto.main_bc6b71a355'),
        )
        return 0

    if sys.platform == "win32":
        try:
            import ctypes
            app._win_mutex = ctypes.windll.kernel32.CreateMutexW(
                None, False, "LumaVoxStudio_Running_Mutex"
            )
        except Exception:
            pass

    from core.config_manager import ConfigManager
    from ui.main_window import LumaVoxMainWindow

    config_manager = ConfigManager()
    pencere = LumaVoxMainWindow(config_manager=config_manager)
    pencere.show()

    sonuc = app.exec()
    tekil_kilit.unlock()
    return sonuc


if __name__ == "__main__":
    sys.exit(main())
