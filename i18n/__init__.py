"""Lightweight internationalisation (i18n) for the POS app.

نظام تعدد اللغات: الإنجليزية، الفرنسية، والعربية مع دعم الكتابة من اليمين لليسار.

Usage::

    from i18n import t, set_language
    set_language("fr")
    label = t("nav.dashboard")

Translations live in JSON files next to this module (``en.json``, ``fr.json``,
``ar.json``). The selected language is persisted to ``config.json`` in the
application data directory so it survives restarts.
"""

from __future__ import annotations

import json
import os
from typing import Dict

# Supported languages: code -> native display name.
LANGUAGES: Dict[str, str] = {
    "en": "English",
    "fr": "Français",
    "ar": "العربية",
}

# Languages written right-to-left.
RTL_LANGUAGES = {"ar"}

_DIR = os.path.dirname(__file__)
_DEFAULT = "en"
_current = _DEFAULT
_cache: Dict[str, Dict[str, str]] = {}
_listeners: list = []


def _load(lang: str) -> Dict[str, str]:
    """Load (and cache) a language's translation table from disk."""
    if lang in _cache:
        return _cache[lang]
    path = os.path.join(_DIR, f"{lang}.json")
    try:
        with open(path, encoding="utf-8") as fh:
            _cache[lang] = json.load(fh)
    except (OSError, json.JSONDecodeError):
        _cache[lang] = {}
    return _cache[lang]


def _config_path() -> str:
    # Imported lazily to avoid a circular import at module load time.
    from database.db_manager import default_data_dir

    return os.path.join(default_data_dir(), "config.json")


def _read_saved_language() -> str:
    try:
        with open(_config_path(), encoding="utf-8") as fh:
            data = json.load(fh)
        lang = data.get("language", _DEFAULT)
        return lang if lang in LANGUAGES else _DEFAULT
    except (OSError, json.JSONDecodeError):
        return _DEFAULT


def _write_saved_language(lang: str) -> None:
    path = _config_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        data["language"] = lang
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    except (OSError, json.JSONDecodeError):
        pass


def init() -> str:
    """Load the persisted language at startup. Returns the active language."""
    global _current
    _current = _read_saved_language()
    _load(_current)
    _load(_DEFAULT)
    return _current


def set_language(lang: str, *, persist: bool = True) -> None:
    """Switch the active language and notify any registered listeners."""
    global _current
    if lang not in LANGUAGES:
        lang = _DEFAULT
    _current = lang
    _load(lang)
    if persist:
        _write_saved_language(lang)
    for cb in list(_listeners):
        try:
            cb(lang)
        except Exception:  # noqa: BLE001 - listeners must never break switching
            pass


def get_language() -> str:
    return _current


def available_languages() -> list[tuple[str, str]]:
    """Return ``(code, native_name)`` pairs for every supported language."""
    return list(LANGUAGES.items())


def is_rtl(lang: str | None = None) -> bool:
    return (lang or _current) in RTL_LANGUAGES


def on_change(callback) -> None:
    """Register a callback invoked whenever the language changes."""
    if callback not in _listeners:
        _listeners.append(callback)


def t(key: str, **kwargs) -> str:
    """Translate ``key`` for the active language.

    Falls back to English, then to the key itself. Supports ``str.format``
    style placeholders via keyword arguments, e.g. ``t("msg.hello", name=x)``.
    """
    table = _load(_current)
    text = table.get(key)
    if text is None:
        text = _load(_DEFAULT).get(key, key)
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass
    return text
