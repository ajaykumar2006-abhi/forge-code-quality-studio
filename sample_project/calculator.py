"""Tiny arithmetic module with one documented edge-case bug.

``divide`` raises ``ZeroDivisionError`` instead of the documented ``ValueError``;
``tests/test_calculator.py`` asserts the documented contract, so the suite fails
until the bug is fixed. This is intentional: FORGE needs a real failure to show.
"""

from __future__ import annotations


def add(left: float, right: float) -> float:
    return left + right


def subtract(left: float, right: float) -> float:
    return left - right


def divide(numerator: float, denominator: float) -> float:
    """Divide two numbers.

    Raises:
        ValueError: when ``denominator`` is zero.
    """

    return numerator / denominator


def percentage(part: float, whole: float) -> float:
    if whole == 0:
        raise ValueError("whole must not be zero")
    return part / whole * 100.0
