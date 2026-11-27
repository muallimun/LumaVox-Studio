# -*- coding: utf-8 -*-
"""
LumaVox Studio (v2.0) — Global JSON i18n, OS Locale Detector & RTL Layout Manager
"""

import json
import locale
import re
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
    "PREPARING": "STATUS_PREPARING",
    "NOT_GENERATED": "STATUS_NOT_GENERATED",
}

# Unicode yön yalıtım karakterleri (LRI ... PDI). RTL arayüzde sayıların, sürüm
# numaralarının, "24kHz" gibi birimlerin ve "1." gibi adım indekslerinin ters
# dönmesini (".1", "zHk42") önler.
LRI = "\u2066"
PDI = "\u2069"
_RTL_CHAR_RE = re.compile(r"[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFF]")
_MARKUP_SPLIT_RE = re.compile(r"(<[^>]*>|&#?\w+;|\u2066[^\u2069]*\u2069)")
_LTR_RUN_RE = re.compile(
    r"[.%#+\-]?[A-Za-z\u00C0-\u024F0-9][A-Za-z\u00C0-\u024F0-9_.,:/\\%+\-#&@'×]*"
    r"(?:[ \u00A0][.%#+\-]?[A-Za-z\u00C0-\u024F0-9][A-Za-z\u00C0-\u024F0-9_.,:/\\%+\-#&@'×]*)*"
)
_NUMERIC_STEP_RE = re.compile(r"^\d+(?:\.\d+)*\.$")


def ltr_isolate(metin: Any) -> str:
    """Metni koşulsuz olarak soldan-sağa yalıtım (LRI…PDI) içine alır."""
    s = str(metin if metin is not None else "")
    if not s or (s.startswith(LRI) and s.endswith(PDI)):
        return s
    return f"{LRI}{s}{PDI}"


def _ltr_run_wrap(m: "re.Match[str]") -> str:
    run = m.group(0)
    if _NUMERIC_STEP_RE.match(run):
        return ltr_isolate(run)
    govde = run.rstrip(".,:;")
    kuyruk = run[len(govde):]
    if not govde:
        return run
    return ltr_isolate(govde) + kuyruk


def bidi_protect(metin: str) -> str:
    """RTL bir cümle içindeki LTR parçaları (sayı, sürüm, birim, Latin kelime) yalıtır.

    HTML etiketleri, varlıklar (&amp; vb.) ve zaten yalıtılmış (LRI…PDI) parçalar korunur.
    """
    s = str(metin or "")
    if not s:
        return s
    parcalar = _MARKUP_SPLIT_RE.split(s)
    for i, parca in enumerate(parcalar):
        if not parca or (i % 2 == 1):
            continue
        parcalar[i] = _LTR_RUN_RE.sub(_ltr_run_wrap, parca)
    return "".join(parcalar)


def is_simple_ltr_token(metin: Any) -> bool:
    """Tek bir LTR akışı olarak otomatik yalıtılabilen basit değer mi (sayı, sürüm, 24kHz...)?"""
    return bool(_LTR_RUN_RE.fullmatch(str(metin or "")))


def contains_rtl_script(metin: Any) -> bool:
    return bool(_RTL_CHAR_RE.search(str(metin or "")))


class I18nManager:
    RTL_LANGS = {"ar", "fa", "ur", "he"}
    SUPPORTED_CODES = {code for code, _ in SUPPORTED_LANGUAGES}

    def __init__(self, locales_dir: Path, default_lang: str = "en") -> None:
        self.locales_dir = locales_dir
        self.current_lang = default_lang
        self._strings: Dict[str, Any] = {}
        self._fallback: Dict[str, Any] = {}
        self._listeners: List[Callable[[str], None]] = []
        self._rendered_lookup: Dict[str, Any] = {}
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

    def has_key(self, key: str) -> bool:
        return key in self._strings or key in self._fallback

    def t(self, key: str, default: str = "", _raw: bool = False, **kwargs: Any) -> str:
        """Çeviri döndürür.

        RTL dillerde (AR/FA) sonuç metnindeki LTR parçalar otomatik yalıtılır.
        Dosya filtresi gibi makine tarafından ayrıştırılan metinler için `_raw=True`
        verin veya anahtarı `.filter` ile bitirin.
        """
        val = self._strings.get(key, self._fallback.get(key, default or key))
        sonuc = str(val)
        if kwargs and isinstance(val, str):
            try:
                sonuc = val.format(**kwargs)
            except Exception:
                sonuc = val
        if not _raw and self.is_rtl() and not key.endswith(".filter"):
            sonuc = bidi_protect(sonuc)
        try:
            temiz_k = sonuc.replace('\u2066', '').replace('\u2069', '').replace('\u200e', '').replace('\u200f', '').strip()
            if temiz_k and len(temiz_k) <= 400:
                if len(self._rendered_lookup) > 6000:
                    self._rendered_lookup.clear()
                safe_kw = {k: v for k, v in kwargs.items() if isinstance(v, (str, int, float, bool))}
                self._rendered_lookup[temiz_k] = (key, safe_kw)
        except Exception:
            pass
        return sonuc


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


def tr_raw(key: str, default: str = "", **kwargs: Any) -> str:
    """Bidi yalıtımı uygulanmadan çeviri (dosya filtreleri, makine ayrıştırması)."""
    return i18n.t(key, default=default, _raw=True, **kwargs)
