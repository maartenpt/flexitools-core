import pytest

from flexitools_core import catalog, prefs
from flexitools_core.backends import Provider, ProviderSpec, Registered
from flexitools_core.home import Home
from flexitools_core import install as ins


def reg(name, **kw):
    class P(Provider):
        spec = ProviderSpec(name, ("recognize",), **kw)
    return Registered(P.spec, lambda c=P: c, "test")


def test_parse_routes():
    assert prefs.parse_routes(["recognize=kraken:/m/a.mlmodel", "Layout=pero"]) == {"recognize": ("kraken", "/m/a.mlmodel"), "layout": ("pero", None)}
    for bad in ("recognize", "=kraken", "recognize="):
        with pytest.raises(ValueError):
            prefs.parse_routes([bad])


def test_lookup_most_specific_first():
    p = {"recognize": "a", "recognize:lat": "b", "recognize:lat:manuscript": "c", "recognize:*:manuscript": "d"}
    assert prefs.lookup(p, "recognize", "lat", "manuscript") == ("recognize:lat:manuscript", "c")
    assert prefs.lookup(p, "recognize", "lat", "print") == ("recognize:lat", "b")
    assert prefs.lookup(p, "recognize", "nld", "manuscript") == ("recognize:*:manuscript", "d")
    assert prefs.lookup(p, "recognize", "nld", "print") == ("recognize", "a")
    assert prefs.lookup(p, "layout", "lat") is None and prefs.lookup({}, "x") is None


def test_resolve():
    entries = {"kraken-layout": 1, "trocr-printed": 1}
    assert prefs.resolve("kraken-layout", entries) == (None, "kraken-layout", None)
    assert prefs.resolve("trocr:trocr-printed", entries) == ("trocr", "trocr-printed", None)
    assert prefs.resolve("kraken:/m/a.mlmodel", entries) == ("kraken", None, "/m/a.mlmodel")
    assert prefs.resolve("pero", entries) == ("pero", None, None)


def test_set_and_remove(tmp_path, monkeypatch):
    monkeypatch.setenv("TTOOL_HOME", str(tmp_path))
    h = Home("ttool")
    prefs.set_pref(h, "recognize:lat:manuscript", "kraken:x")
    assert prefs.get_all(h) == {"recognize:lat:manuscript": "kraken:x"}
    prefs.set_pref(h, "recognize:lat:manuscript", None)
    assert prefs.get_all(h) == {}
    with pytest.raises(ValueError):
        prefs.set_pref(h, "a:b:c:d", "x")


def entries():
    return {"a": catalog.Entry("a", "recognize", "ok", priority=9), "b": catalog.Entry("b", "recognize", "ok", priority=1),
            "c": catalog.Entry("c", "recognize", "gone", priority=5), "d": catalog.Entry("d", "recognize", "ok", priority=0, preferred=["lat"])}


def test_choose_honours_a_usable_preference_and_falls_back():
    provs = {"ok": reg("ok"), "gone": reg("gone", programs=("no-such-program-xyz",))}
    assert catalog.choose("recognize", "nld", entries(), provs).entry.id == "a"
    ch = catalog.choose("recognize", "nld", entries(), provs, prefer_model="b")
    assert ch.entry.id == "b" and ch.notes[0].startswith("your preference")
    ch = catalog.choose("recognize", "nld", entries(), provs, prefer_model="c")
    assert ch.entry.id == "a" and "cannot be used here" in ch.notes[0]
    ch = catalog.choose("recognize", "nld", entries(), provs, prefer_model="zzz")
    assert ch.entry.id == "a" and "not in the catalog" in ch.notes[0]
    # the command line wins over a preference
    assert catalog.choose("recognize", "nld", entries(), provs, model="b", prefer_model="a").entry.id == "b"


def test_preferred_flag_ranks_first_for_its_language():
    provs = {"ok": reg("ok"), "gone": reg("gone", programs=("no-such-program-xyz",))}
    assert catalog.choose("recognize", "lat", entries(), provs).entry.id == "d"
    assert catalog.choose("recognize", "nld", entries(), provs).entry.id == "a"


def test_languages():
    e = {"x": catalog.Entry("x", "recognize", "p", languages=["lat", "fra"]), "y": catalog.Entry("y", "recognize", "p"),
         "z": catalog.Entry("z", "layout", "p", languages=["lat"]), "w": catalog.Entry("w", "recognize", "p", explicit=True)}
    assert catalog.languages(e, "recognize") == {"lat": ["x"], "fra": ["x"], "*": ["y"]}
    assert catalog.languages(e)["lat"] == ["x", "z"]


def test_install_model():
    calls = []
    spec = ProviderSpec("k", ("recognize",), fetch_model=lambda m, dry_run=False: (calls.append((m, dry_run)) or True, f"got {m}"))
    assert ins.install_model(spec, "McCATMuS", dry_run=True) == (True, "got McCATMuS") and calls == [("McCATMuS", True)]
    ok, msg = ins.install_model(ProviderSpec("t", ("recognize",), model_instructions="apt install tesseract-ocr-LANG"), "lat")
    assert not ok and "apt install" in msg
    assert ins.split_model_ref("trocr/microsoft/trocr-base") == ("trocr", "microsoft/trocr-base")
    assert ins.split_model_ref("kraken:10.5281/zenodo.1") == ("kraken", "10.5281/zenodo.1")
    with pytest.raises(ValueError):
        ins.split_model_ref("kraken")


def test_models_rows_mark_preferences_and_ratings():
    from flexitools_core import models
    provs = {"ok": reg("ok")}
    e = {"a": catalog.Entry("a", "recognize", "ok", speed=4, accuracy=2, preferred=["lat"]), "b": catalog.Entry("b", "recognize", "ok")}
    cands = [(x, provs["ok"], []) for x in e.values()]
    rows = models.info_rows(cands, lang="lat", chosen={"recognize": "a"}, user_choice={"recognize": "b"})
    a, b = rows
    assert a["preferred"] and a["speed"] == 4 and not a["user_preferred"] and b["user_preferred"]
    t = models.format_table(rows, "lat")
    assert "b +" in t and "a *" in t and "4/2" in t and "your own preference" in t
    rows[1]["state"] = "not downloaded"
    assert [r["id"] for r in models.installed_only(rows)] == ["a"]
