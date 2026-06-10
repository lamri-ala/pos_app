"""Tests for date ranges and barcode number generation."""

import pytest

from utils.barcode_utils import _ean13_check_digit, generate_ean13_number
from utils.dates import custom_range, preset_range


def test_preset_ranges_ordered():
    for preset in ("today", "week", "month", "year"):
        start, end = preset_range(preset)
        assert start <= end


def test_custom_range_valid():
    start, end = custom_range("2024-01-01", "2024-01-31")
    assert start == "2024-01-01 00:00:00"
    assert end == "2024-01-31 23:59:59"


def test_custom_range_inverted_rejected():
    with pytest.raises(ValueError):
        custom_range("2024-02-01", "2024-01-01")


def test_generate_ean13_number_valid_check_digit():
    code = generate_ean13_number()
    assert len(code) == 13
    assert code.isdigit()
    digits = [int(c) for c in code[:12]]
    assert int(code[12]) == _ean13_check_digit(digits)
