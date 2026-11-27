# -*- coding: utf-8 -*-
"""
LumaVox Studio (v2.0) — Global JSON i18n, OS Locale Detector & RTL Layout Manager
"""

import json
import locale
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

SUPPORTED_LANGUAGES: List[Tuple[str, str]] = [
    ("en", "🌐 EN — English"),
    ("tr", "🌐 TR — Türkçe"),
    ("ar", "🌐 AR — العربية"),
    ("es", "🌐 ES — Español"),
    ("fa", "🌐 FA — فارسی"),
]

# Dil-bağımsız tablo/işçi durum kodları (Faz 2.2 ve Faz 3 için standart sabitler)
STATUS_CODES: Dict[str, str] = {
    "READY": "STATUS_READY",
    "EXISTING": "STATUS_EXISTING",
    "GENERATING": "STATUS_GENERATING",
    "SUCCESS": "STATUS_SUCCESS",
    "ERROR": "STATUS_ERROR",
    "MISSING": "STATUS_MISSING",
    "CORRUPT": "STATUS_CORRUPT",
    "SKIPPED": "STATUS_SKIPPED",
    "STOPPED": "STATUS_STOPPED",
}


class I18nManager:
    RTL_LANGS = {"ar", "fa", "ur", "he"}
    SUPPORTED_CODES = {code for code, _ in SUPPORTED_LANGUAGES}

    def __init__(self, locales_dir: Path, default_lang: str = "en") -> None:
        self.locales_dir = locales_dir
        self.current_lang = default_lang
        self._strings: Dict[str, Any] = {}
        self._fallback: Dict[str, Any] = {}
        self._listeners: List[Callable[[str], None]] = []
        self.load_language(default_lang, notify=False)

    def detect_os_language(self) -> str:
        try:
            from PySide6.QtCore import QLocale
            qt_loc = QLocale.system().name().lower()
            prefix = qt_loc.split("_")[0].split("-")[0]
            if prefix in self.SUPPORTED_CODES:
                return prefix
        except Exception:
            pass
        try:
            sys_loc = (locale.getdefaultlocale()[0] or "").lower()
            prefix = sys_loc.split("_")[0].split("-")[0]
            if prefix in self.SUPPORTED_CODES:
                return prefix
        except Exception:
            pass
        return "en"

    def add_listener(self, callback: Callable[[str], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def load_language(self, lang_code: str, notify: bool = True) -> str:
        code = str(lang_code or "").lower().strip()
        if not code or code == "auto":
            code = self.detect_os_language()
        if code not in self.SUPPORTED_CODES:
            code = "en"

        en_file = self.locales_dir / "en.json"
        if en_file.is_file():
            try:
                self._fallback = json.loads(en_file.read_text(encoding="utf-8"))
            except Exception:
                self._fallback = {}

        target_file = self.locales_dir / f"{code}.json"
        if target_file.is_file():
            try:
                self._strings = json.loads(target_file.read_text(encoding="utf-8"))
                self.current_lang = code
            except Exception:
                self._strings = dict(self._fallback)
                self.current_lang = "en"
        else:
            self._strings = dict(self._fallback)
            self.current_lang = "en"

        if notify:
            for cb in list(self._listeners):
                try:
                    cb(self.current_lang)
                except Exception:
                    pass
        return self.current_lang

    def is_rtl(self) -> bool:
        return self.current_lang in self.RTL_LANGS

    def t(self, key: str, default: str = "", **kwargs: Any) -> str:
        val = self._strings.get(key, self._fallback.get(key, default or key))
        if kwargs and isinstance(val, str):
            try:
                return val.format(**kwargs)
            except Exception:
                return val
        return str(val)


def _resolve_locales_dir() -> Path:
    import sys as _sys
    if getattr(_sys, "frozen", False):
        base = Path(_sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent.parent
    return base / "locales"


i18n = I18nManager(_resolve_locales_dir(), default_lang="en")


def tr(key: str, default: str = "", **kwargs: Any) -> str:
    return i18n.t(key, default=default, **kwargs)
