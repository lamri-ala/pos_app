"""Barcode helpers: generate numeric codes and render barcode images.

أدوات الباركود: توليد أرقام باركود وإنشاء صور الباركود (اختياري عبر مكتبة
python-barcode). يتم التعامل مع غياب المكتبة بأمان.
"""

from __future__ import annotations

import os
import random
from typing import Optional

try:  # python-barcode is optional
    import barcode  # type: ignore
    from barcode.writer import ImageWriter  # type: ignore

    _HAS_BARCODE = True
except Exception:  # pragma: no cover - depends on optional dependency
    _HAS_BARCODE = False


def generate_ean13_number() -> str:
    """Generate a random 12-digit base; check digit is added by the encoder.

    Returns a 13-digit EAN-13 string (with computed check digit) so it can be
    used even without the optional library.
    """
    digits = [random.randint(0, 9) for _ in range(12)]
    check = _ean13_check_digit(digits)
    return "".join(str(d) for d in digits) + str(check)


def _ean13_check_digit(digits: list[int]) -> int:
    s = sum(d * (3 if i % 2 else 1) for i, d in enumerate(digits))
    return (10 - (s % 10)) % 10


def is_barcode_available() -> bool:
    return _HAS_BARCODE


def save_barcode_image(code: str, directory: str, filename: Optional[str] = None) -> str:
    """Render ``code`` as an EAN-13 PNG into ``directory`` and return the path.

    Raises ``RuntimeError`` if the optional python-barcode library is missing.
    """
    if not _HAS_BARCODE:
        raise RuntimeError(
            "python-barcode is not installed; cannot render barcode images"
        )
    os.makedirs(directory, exist_ok=True)
    ean = barcode.get("ean13", code[:12], writer=ImageWriter())
    base = os.path.join(directory, filename or code)
    # python-barcode appends the .png extension itself.
    return ean.save(base)
