import os
from pathlib import Path

from flexitools_core import models
from flexitools_core.backends import Provider, ProviderSpec, Registered
from flexitools_core.catalog import Entry


def reg(name, **kw):
    class P(Provider):
        spec = ProviderSpec(name, ("recognize",), **kw)
    return Registered(P.spec, lambda c=P: c, "test")


def entry(id_, provider, **kw):
    return Entry(id_, "recognize", provider, **kw)


def test_status_combines_the_backend_and_the_tools_probe(tmp_path):
    f = tmp_path / "w.pt"
    f.write_bytes(b"x" * 2048)
    probes = {"eng": lambda e, o, l: models.Status(downloaded=True, files=[(str(f), 2048)], disk_bytes=2048, where=str(tmp_path)),
              "lazy": lambda e, o, l: models.Status(downloaded=False, download_mb=95.0)}
    ok = models.status(entry("a", "eng"), reg("eng"), "lat", None, probes)
    assert ok.state == "ready" and ok.disk_bytes == 2048 and ok.ready
    lazy = models.status(entry("b", "lazy"), reg("lazy"), None, None, probes)
    assert lazy.state == "not downloaded" and not lazy.ready and lazy.download_mb == 95.0
    gone = models.status(entry("c", "eng"), reg("eng", requires=("no_such_module_xyz",)), None, None, probes)
    assert gone.state == "backend missing" and "no_such_module_xyz" in gone.backend_why
    unknown = models.status(entry("d", "nobody"), None, None, None, probes)
    assert unknown.state == "backend missing" and unknown.backend_why == "engine not installed"
    assert models.status(entry("e", "none-probe"), reg("none-probe"), None, None, probes).downloaded is None      # bundled or given: nothing to fetch


def test_a_probe_that_raises_does_not_break_the_listing():
    boom = {"eng": lambda e, o, l: 1 / 0}
    assert models.status(entry("a", "eng"), reg("eng"), None, None, boom).state == "ready"


def test_the_entrys_options_and_the_runs_reach_the_probe():
    seen = {}
    models.status(entry("a", "eng", options={"model": "m1", "x": 1}), reg("eng"), None, {"model": "m2"}, {"eng": lambda e, o, l: seen.update(o) or models.Status()})
    assert seen == {"model": "m2", "x": 1}


def test_hf_probe_reads_the_cache_folder_and_reports_a_download_estimate(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    st = models.hf_probe("org/name", 1330)
    assert st.downloaded is False and st.download_mb == 1330 and st.state == "not downloaded"
    d = tmp_path / "huggingface" / "hub" / "models--org--name" / "snapshots" / "abc"
    d.mkdir(parents=True)
    (d / "model.bin").write_bytes(b"y" * 5000)
    st = models.hf_probe("org/name", 1330)
    assert st.downloaded is True and st.disk_bytes >= 5000 and st.download_mb is None


def test_rows_sort_total_and_table(tmp_path):
    shared = tmp_path / "det.pt"
    shared.write_bytes(b"d" * 1000)
    probes = {"p": lambda e, o, l: models.Status(downloaded=True, files=[(str(shared), 1000)], disk_bytes=1000),
              "q": lambda e, o, l: models.Status(downloaded=False, download_mb=2.0)}
    cands = [(entry("x-q", "q", languages=["fra"]), reg("q"), []), (entry("x-p1", "p"), reg("p"), []), (entry("x-p2", "p"), reg("p"), []),
             (entry("x-gone", "p"), reg("p", requires=("no_such_module_xyz",)), ["does not cover language lat"])]
    rows = models.info_rows(cands, probes=probes, lang="lat", chosen={"recognize": "x-p1"})
    by = {r["id"]: r for r in rows}
    assert by["x-p1"]["recommended"] and not by["x-p2"]["recommended"] and by["x-q"]["state"] == "not downloaded" and not by["x-q"]["covers_language"]
    assert by["x-gone"]["state"] == "backend missing" and by["x-gone"]["why_not"][0].startswith("missing Python module")
    assert [r["id"] for r in models.sort_rows(rows)][:2] == ["x-p1", "x-p2"] and [r["id"] for r in models.sort_rows(rows)][-1] == "x-gone"
    assert [r["id"] for r in models.sort_rows(rows, "model")][0] == "x-gone"
    assert models.total_disk(rows) == 1000                                   # the file two entries share counts once
    t = models.format_table(rows, "lat", "manuscript")
    assert "x-p1 *" in t and "~2.0 MB to fetch" in t and "(not lat)" in t and "1000 B of models on the disk" in t
