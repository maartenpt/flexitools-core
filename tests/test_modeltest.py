import json

from flexitools_core import modeltest as mt


def test_score_counts_errors_and_confusions():
    s = mt.score("the quick brown fox", "the quikc brwn fox")
    assert 0 < s.cer < 0.3 and s.wer == 0.5 and s.chars == 19 and s.sub + s.ins + s.dele >= 3
    assert mt.score("abc", "abc").cer == 0 and mt.score("abc", "abc").confusions == []
    c = mt.score("e e e", "o o o")
    assert c.confusions[0] == ["e", "o", 3] and c.cer == 0.6 and c.sub == 3
    sp = mt.score("ab cd", "abcd")                                    # a lost space is a deletion of " "
    assert sp.dele == 1 and sp.confusions[0] == [" ", "", 1]
    assert mt.score("", "abc").cer == 3.0 and mt.score("abc", "").cer == 1.0


def test_norm_text():
    assert mt.norm_text("é") == "é" and mt.norm_text("a  \n b") == "a b"


def test_project_cuts_the_gold_where_the_reading_was_cut():
    assert mt.project([0, 10, 22], "first line second line", "first line second line") == [0, 10, 22]
    cuts = mt.project([0, 10, 22], "first lines second lines", "first line second line")
    assert cuts[0] == 0 and cuts[2] == len("first lines second lines") and 10 <= cuts[1] <= 12


def test_diff_html_marks_what_differs():
    h = mt.diff_html("abcd", "abxd")
    assert "<b class=x>x</b>" in h and "<s class=m>c</s>" in h
    assert mt.diff_html("a<b", "a<b") == "a&lt;b"


def test_distances_without_a_gold_standard():
    d = mt.distances({"a": "hello world", "b": "hello world", "c": "hxllo wxrld"})
    assert d["a"] == d["b"] < d["c"] and mt.distances({"only": "x"}) == {}


def test_result_best_and_report(tmp_path):
    a = mt.model_entry("good", seconds=1.234, units=2, chars=11, text="hello world", score_=mt.score("hello world", "hello world"), distance=None)
    b = mt.model_entry("poor", seconds=2.0, units=2, chars=11, text="hxllo wxrld", score_=mt.score("hello world", "hxllo wxrld"), folded=mt.score("hello world", "hello world"))
    c = mt.model_entry("broken", error="no model file")
    items = [{"n": 1, "image": "lines/001.jpg", "gold": "hello world", "readings": {"good": "hello world", "poor": "hxllo wxrld"}}]
    res = mt.make_result("tooly", "recognize", "page1.jpg", [a, b, c], language="lat", kind="manuscript", gold_chars=11, skipped=["x: not downloaded (~95 MB)"], items=items)
    assert res["format"] == "flexitools-modeltest" and res["version"] == 1 and res["best"] == "good" and res["gold"] and a["seconds"] == 1.2
    out = tmp_path / "rep"
    mt.write_report(str(out), res)
    assert json.loads((out / "result.json").read_text(encoding="utf-8"))["best"] == "good"
    h = (out / "report.html").read_text(encoding="utf-8")
    assert "class=best" in h and "no model file" in h and "Not tried: x: not downloaded" in h and "<b class=x>x</b>" in h and "lines/001.jpg" in h and "CER folded" in h
    nogold = mt.make_result("tooly", "recognize", "p.jpg", [mt.model_entry("m1", text="aa", distance=0.1), mt.model_entry("m2", text="ab", distance=0.2)], gold_chars=0)
    assert nogold["best"] is None and not nogold["gold"]
    assert "distance from the others" in mt.render_html(nogold)
