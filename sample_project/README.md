# Sample project — string utilities

A deliberately tiny library used to exercise FORGE end-to-end.

- `stringops.py` — slugify, word count, truncation, palindrome detection, chunking
- `calculator.py` — arithmetic with documented error behaviour
- `tests/` — 13 tests

**One test fails on purpose:** `test_divide_by_zero_raises_value_error` expects
`ValueError`, while `calculator.divide` currently raises `ZeroDivisionError`.
FORGE reports that failure with its real traceback; fix the function and re-run to
see the suite go green.
