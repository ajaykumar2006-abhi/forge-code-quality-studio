from stringops import chunk, is_palindrome, slugify, title_case, truncate, word_count


def test_slugify_collapses_separators():
    assert slugify("  Hello, World!  ") == "hello-world"


def test_slugify_keeps_words_and_numbers():
    assert slugify("Release 2.0 Notes") == "release-2-0-notes"


def test_word_count_handles_empty_text():
    assert word_count("") == 0
    assert word_count("one two three") == 3


def test_truncate_short_text_is_unchanged():
    assert truncate("short", 10) == "short"


def test_truncate_adds_suffix():
    result = truncate("a much longer sentence", 10)
    assert len(result) == 10
    assert result.endswith("…")


def test_palindrome_ignores_case_and_punctuation():
    assert is_palindrome("A man, a plan, a canal: Panama")
    assert not is_palindrome("FORGE")


def test_chunk_splits_and_keeps_remainder():
    assert chunk([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]


def test_title_case_normalises_words():
    assert title_case("the QUICK brown fox") == "The Quick Brown Fox"
