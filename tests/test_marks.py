import pytest

from flexitools_core import marks


def test_checks_are_a_closed_list():
    assert marks.add_check("diff", "gap") == "diff gap" and marks.add_check("diff gap", "gap") == "diff gap"
    assert marks.add_check(None, "box") == "box"
    with pytest.raises(ValueError):
        marks.add_check("", "typo")
    assert marks.remove_check("diff foreign", "foreign") == "diff" and marks.has_check("a diff", "diff")


def test_alts():
    assert marks.alts("a|b||c") == ["a", "b", "c"] and marks.join_alts(["a", "", "b"]) == "a|b"


def test_doubtful_is_conf_or_check_unless_reviewed():
    assert marks.is_doubtful({"conf": "0.5"}) and not marks.is_doubtful({"conf": "0.9"})
    assert marks.is_doubtful({"r_check": "diff"}) and not marks.is_doubtful({"r_check": "diff", "reviewed": "1"})
    assert not marks.is_doubtful({}) and not marks.is_doubtful({"conf": "x"})
    assert marks.is_doubtful({"conf": "0.8"}, lowconf=0.9)


def test_box_check():
    assert marks.box_check("", 0.1) == "box" and marks.box_check("diff", 0.1) == "diff box"
    assert marks.box_check("diff", 0.5) == "diff" and marks.box_check(None, None) == ""
