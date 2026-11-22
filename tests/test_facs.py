import pytest

from flexitools_core import facs


def test_num_and_formats():
    assert facs.num(12.50) == "12.5" and facs.num(3.0) == "3" and facs.num(-0.001) == "0"
    assert facs.format_abs([1.9, 2, 30.2, 40]) == "1 2 30 40"
    assert facs.format_pct([10, 20, 60, 70], 200, 100) == "pct:5,20,25,50"
    assert facs.format_pct([10, 20, 60, 70], 200, 100, rot=-1.234) == "pct:5,20,25,50,-1.23"
    assert facs.format_bbox([10, 20, 60, 70], mode="pct") == "10 20 60 70"          # no size: absolute
    assert facs.format_bbox([10, 20, 60, 70], 200, 100, "pct", 3).endswith(",3")
    assert facs.format_bbox([10, 20, 60, 70], 200, 100, "abs", 3) == "10 20 60 70"  # absolute never carries a rotation


def test_parse_roundtrip_and_rejects():
    b = facs.parse("pct:5,20,25,50", 200, 100)
    assert b.rect == [10, 20, 60, 70] and b.rot == 0
    r = facs.parse("pct:5,20,25,50,2", 200, 100)                  # five values are accepted
    assert r.rot == 2 and r.rect == b.rect and r.envelope != r.rect
    assert facs.parse("10 20 60 70").rect == [10, 20, 60, 70]
    for bad in ("", None, "pct:1,2,3", "pct:1,2,3,4,5,6", "1 2 3", "a b c d", "pct:1,2,3,4"):
        assert facs.parse(bad) is None                            # the last: relative without a size


def test_envelope_of_a_turned_box_holds_the_upright_one_at_zero():
    assert facs.Box(0, 0, 10, 4).envelope == pytest.approx([0, 0, 10, 4])
    e = facs.Box(0, 0, 10, 4, 90).envelope
    assert e == pytest.approx([3, -3, 7, 7])


def test_page_size():
    assert facs.pb_size("100 200") == (100, 200)
    assert facs.pb_size(None, "0 0 100 200") == (100, 200)
    assert facs.pb_size(None, "10 0 100 200") is None             # a region, not a size
    assert facs.pb_size("x y", None) is None
    assert facs.imgsize_of("0 0 640 480") == "640 480" and facs.imgsize_of("pct:1,2,3,4") == ""
