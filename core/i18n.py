# -*- coding: utf-8 -*-
"""
LumaVox Studio — Lightweight JSON i18n & RTL Layout Manager
"""

import json
from pathlib import Path
from typing import Any, Dict


class I18nManager:
    RTL_LANGS = {"ar", "fa", "ur", "he"}

    def __init__(self, locales_dir: Path, default_lang: str = "en") -> None:
        self.locales_dir = locales_dir
        self.current_lang = default_lang
        self._strings: Dict[str, Any] = {}
        self._fallback: Dict[str, Any] = {}
        self.load_language(default_lang)

    def load_language(self, lang_code: str) -> None:
        lang_code = str(lang_code or "en").lower().strip()
        en_file = self.locales_dir / "en.json"
        if en_file.exists():
            with open(en_file, "r", encoding="utf-8") as f:
                self._fallback = json.load(f)

        target_file = self.locales_dir / f"{lang_code}.json"
        if target_file.exists():
            with open(target_file, "r", encoding="utf-8") as f:
                self._strings = json.load(f)
            self.current_lang = lang_code
        else:
            self._strings = dict(self._fallback)
            self.current_lang = "en"

    def is_rtl(self) -> bool:
        return self.current_lang in self.RTL_LANGS

    def t(self, key: str, default: str = "", **kwargs: Any) -> str:
        val = self._strings.get(key, self._fallback.get(key, default or key))
        if kwargs and isinstance(val, str):
            try:
                return val.format(**kwargs)
            except KeyError:
                return val
        return str(val)
