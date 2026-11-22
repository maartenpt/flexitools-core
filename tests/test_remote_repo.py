import json
import os
import time

from flexitools_core import catalog, modelsrepo, pipeline, remote
from flexitools_core.home import Home


def test_fetch_json_cache_refresh_and_stale(tmp_path, monkeypatch):
    monkeypatch.setenv("TTOOL_HOME", str(tmp_path))
    h, calls = Home("ttool"), []
    monkeypatch.setattr(remote, "_read_url", lambda u, t, a: calls.append(u) or {"n": len(calls)})
    url = "https://example.invalid/x/index.json"
    assert remote.fetch_json(h, url) == {"n": 1} and remote.fetch_json(h, url) == {"n": 1}
    assert remote.fetch_json(h, url, refresh_now=True) == {"n": 2}
    p = remote.cache_path(h, url)
    assert p.parent == tmp_path / "cache"
    old = time.time() - 2 * remote.MAX_AGE
    os.utime(p, (old, old))

    def offline(u, t, a):
        raise OSError("offline")
    monkeypatch.setattr(remote, "_read_url", offline)
    assert remote.fetch_json(h, url) == {"n": 2}                       # stale, but usable
    assert remote.fetch_json(h, "https://example.invalid/never") is None


def test_models_repo_from_a_local_checkout(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / "registries" / "asr").mkdir(parents=True)
    (root / "resources").mkdir()
    (root / "registries" / "asr" / "index.json").write_text(json.dumps({"files": ["p.json"]}))
    (root / "registries" / "asr" / "p.json").write_text(json.dumps({"sources": {"official": [{"model": "m1", "task": "transcribe", "provider": "p",
                                                                                             "language_iso": "fr, nl", "description": "d"}]}}))
    (root / "resources" / "languages.json").write_text(json.dumps({"languages": [{"iso_639_3": "nld"}]}))
    monkeypatch.setenv("TTOOL_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("TTOOL_MODELS_REPO", root.as_uri())
    r = modelsrepo.ModelsRepo(Home("ttool"), "asr")
    assert r.entries() == [{"id": "m1", "task": "transcribe", "provider": "p", "note": "d", "languages": ["fr", "nl"]}]
    assert r.languages() == [{"iso_639_3": "nld"}]
    assert modelsrepo.to_entry(modelsrepo.from_entry(r.entries()[0])) == r.entries()[0]
    monkeypatch.setenv("TTOOL_MODELS_REPO", (tmp_path / "none").as_uri())
    assert r.entries() is None


def test_load_with_shared_layer_and_prepare(tmp_path):
    b = tmp_path / "b.json"
    b.write_text(json.dumps({"models": [{"id": "a", "task": "t", "provider": "p", "priority": 1}]}))
    got = catalog.load(catalog.Entry, b, shared=[[{"id": "a", "task": "t", "provider": "p", "priority": 5, "languages": ["NL"]}]],
                       prepare=lambda e: {**e, "languages": [x.lower() for x in e.get("languages", ["*"])]})
    assert got["a"].priority == 5 and got["a"].languages == ["nl"]


def test_choose_late_check_and_skipped_note():
    from flexitools_core.backends import Provider, ProviderSpec, Registered

    class P(Provider):
        spec = ProviderSpec("ok", ("t",))
    provs = {"ok": Registered(P.spec, lambda: P, "t")}
    e = {"g": catalog.Entry("g", "t", "ok", priority=9), "x": catalog.Entry("x", "t", "ok", priority=1)}
    ch = catalog.choose("t", "nld", e, provs, late_check=lambda en: "no access" if en.id == "g" else "", say_skipped=True)
    assert ch.entry.id == "x" and "better entries skipped: g (no access)" in ch.notes[-1]


def test_run_stages_keep_name(tmp_path):
    class D:
        done = []

        def to_json(self):
            return "{}"
    s = pipeline.Settings(keep_dir=tmp_path)
    pipeline.run_stages(D(), s, ("a",), {"a": lambda d, s, r: None}, None, keep_name="rec")
    assert (tmp_path / "rec.a.json").is_file()
