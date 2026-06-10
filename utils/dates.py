"""Date-range helpers for report presets.

دوال مساعدة لنطاقات التواريخ المستخدمة في شاشة التقارير.
Returned strings are SQLite-friendly 'YYYY-MM-DD HH:MM:SS' boundaries.
"""

from __future__ import annotations

from datetime import datetime, timedelta


def _start_of_day(d: datetime) -> str:
    return d.strftime("%Y-%m-%d 00:00:00")


def _end_of_day(d: datetime) -> str:
    return d.strftime("%Y-%m-%d 23:59:59")


def preset_range(preset: str) -> tuple[str, str]:
    """Return (start, end) datetime strings for a named preset."""
    now = datetime.now()
    preset = preset.lower()
    if preset == "today":
        return _start_of_day(now), _end_of_day(now)
    if preset == "week":
        start = now - timedelta(days=now.weekday())
        return _start_of_day(start), _end_of_day(now)
    if preset == "month":
        start = now.replace(day=1)
        return _start_of_day(start), _end_of_day(now)
    if preset == "year":
        start = now.replace(month=1, day=1)
        return _start_of_day(start), _end_of_day(now)
    # default: today
    return _start_of_day(now), _end_of_day(now)


def custom_range(start_date: str, end_date: str) -> tuple[str, str]:
    """Validate and normalise a custom YYYY-MM-DD range to full-day bounds."""
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    if end < start:
        raise ValueError("End date must not be before start date")
    return _start_of_day(start), _end_of_day(end)
