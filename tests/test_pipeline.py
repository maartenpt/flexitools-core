import dataclasses
import json

import pytest

from flexitools_core import pipeline as pl


@dataclasses.dataclass
class Doc:
    done: list = dataclasses.field(default_factory=list)
    log: list = dataclasses.field(default_factory=list)

    def to_json(self):
        return json.dumps({"done": self.done, "log": self.log})


def reg():
    return {"a": lambda d, s, r: d.log.append("a"), "b": lambda d, s, r: (d.log.append("b"), r.progress("b ran"))}


def test_stages_run_in_the_given_order_and_are_recorded():
    seen = []
    d = pl.run_stages(Doc(), pl.Settings(), ("b", "a"), reg(), pl.Run(progress=seen.append))
    assert d.log == ["b", "a"] and d.done == ["b", "a"] and seen == ["b ran"]


def test_unknown_stage_fails_before_anything_runs():
    d = Doc()
    with pytest.raises(ValueError, match="unknown stage.*zz.*stages: a, b"):
        pl.run_stages(d, pl.Settings(), ("a", "zz"), reg(), pl.Run())
    assert d.log == []


def test_keep_dir_saves_the_document_after_each_stage(tmp_path):
    pl.run_stages(Doc(), pl.Settings(keep_dir=tmp_path / "k"), ("a", "b"), reg(), pl.Run(progress=lambda m: None))
    assert json.loads((tmp_path / "k" / "doc.a.json").read_text())["done"] == ["a"]
    assert json.loads((tmp_path / "k" / "doc.b.json").read_text())["done"] == ["a", "b"]


def test_a_failing_stage_leaves_the_earlier_ones_saved(tmp_path):
    def boom(d, s, r):
        raise RuntimeError("x")
    with pytest.raises(RuntimeError):
        pl.run_stages(Doc(), pl.Settings(keep_dir=tmp_path), ("a", "b"), {**reg(), "b": boom}, pl.Run())
    assert (tmp_path / "doc.a.json").exists() and not (tmp_path / "doc.b.json").exists()


def test_provenance_from_a_backend_and_an_entry():
    class B:
        class spec:
            name = "eng"
        def version(self):
            return "1.2"
    class E:
        id, source, revision, licence, restricted = "m1", "hub", "r1", "MIT", ["nc"]
    p = pl.provenance("recognize", B(), E(), {"x": 1})
    assert (p.stage, p.provider, p.model, p.version, p.restricted, p.settings) == ("recognize", "eng", "m1", "1.2", ["nc"], {"options": {"x": 1}})
    q = pl.provenance("layout", B())
    assert q.model is None and q.settings == {}
    class Bad(B):
        def version(self):
            raise OSError
    assert pl.provenance("s", Bad()).version is None


def test_run_without_a_router_says_so():
    with pytest.raises(NotImplementedError):
        pl.Run().provider("s", None, None)
