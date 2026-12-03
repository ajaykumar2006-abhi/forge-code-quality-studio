import pytest

from calculator import add, divide, percentage, subtract


def test_addition():
    assert add(2, 3) == 5


def test_subtraction():
    assert subtract(10, 4) == 6


def test_division():
    assert divide(9, 3) == 3


def test_divide_by_zero_raises_value_error():
    # Documented contract: division by zero raises ValueError.
    with pytest.raises(ValueError):
        divide(1, 0)


def test_percentage_rejects_zero_whole():
    with pytest.raises(ValueError):
        percentage(5, 0)
