# Contributing to LumaVox Studio

Contributions from educators, audio engineers, translators, and Python/Qt developers are welcome!

## 🌍 Adding or Improving a UI Language
1. Copy `locales/en.json` to `locales/<lang_code>.json`.
2. Set `"dir": "rtl"` in `_meta` if the language is Right-to-Left, or `"ltr"` otherwise.
3. Register the language code and native label in `SUPPORTED_LANGUAGES` inside `core/i18n.py`.

## 🧪 Code Standards
- Keep individual Python modules modular and clean (ideally `< 80 KB`) for maintainability.
- Run `python -m py_compile` across all modified files before opening a Pull Request.
