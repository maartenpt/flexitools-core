import json
from dataclasses import dataclass, field

import pytest

from flexitools_core import catalog
from flexitools_core.backends import Provider, ProviderSpec, Registered


@dataclass
class KEntry(catalog.Entry):
    kinds: list = field(default_factory=lambda: ["print"])


def reg(name, **kw):
    class P(Provider):
        spec = ProviderSpec(name, ("recognize",), **kw)
    return Registered(P.spec, lambda c=P: c, "test")


PROVIDERS = {"ok": reg("ok"), "gone": reg("gone", requires=("no_such_module_xyz",)), "broken": Registered(ProviderSpec("broken", ()), None, "x", "import failed: boom")}


def write(p, rows):
    p.write_text(json.dumps({"models": rows}))


def test_layers_later_overrides_earlier_and_unknown_fields_are_ignored(tmp_path):
    b = tmp_path / "builtins.json"
    write(b, [{"id": "a", "task": "recognize", "provider": "ok", "priority": 1, "future_field": 1}, {"id": "b", "task": "recognize", "provider": "ok"}])
    user = tmp_path / "user"
    user.mkdir()
    write(user / "mine.json", [{"id": "a", "task": "recognize", "provider": "ok", "priority": 9, "kinds": ["manuscript"]}])
    es = catalog.load(KEntry, b, user, [tmp_path / "does-not-exist"])
    assert es["a"].priority == 9 and es["a"].kinds == ["manuscript"] and es["b"].kinds == ["print"]
    assert catalog.load(KEntry, b)["a"].priority == 1


def entries():
    E = KEntry
    return {e.id: e for e in [
        E("fast", "recognize", "ok", priority=1, languages=["*"]),
        E("lat", "recognize", "ok", priority=0, languages=["lat"]),
        E("gone", "recognize", "gone", priority=9),
        E("broken", "recognize", "broken", priority=8),
        E("unknown-backend", "recognize", "nobody", priority=7),
        E("needs", "recognize", "ok", priority=6, needs=["model"], options={}),
        E("restricted", "recognize", "ok", priority=5, restricted=["nc"]),
        E("explicit", "recognize", "ok", priority=4, explicit=True),
        E("layout-only", "layout", "ok"),
    ]}


def test_candidates_say_why_not_and_rank_the_language_first():
    c = {e.id: (r, why) for r, e, _, why in catalog.candidates("recognize", "lat", False, entries(), PROVIDERS)}
    assert "layout-only" not in c and not c["fast"][1] and not c["lat"][1]
    assert "no_such_module_xyz" in c["gone"][1][0] and c["broken"][1] == ["import failed: boom"] and "not installed" in c["unknown-backend"][1][0]
    assert "needs model" in c["needs"][1][0] and "restricted" in c["restricted"][1][0]
    order = [e.id for _, e, _, why in catalog.candidates("recognize", "lat", False, entries(), PROVIDERS) if not why]
    assert order[0] == "lat"                                                  # language-specific before "*" even with a lower priority
    assert any("does not cover language fra" in w for _, e, _, why in catalog.candidates("recognize", "fra", False, entries(), PROVIDERS) if e.id == "lat" for w in why)


def test_given_options_count_for_needs_and_restricted_can_be_allowed():
    c = {e.id: why for _, e, _, why in catalog.candidates("recognize", None, True, entries(), PROVIDERS, {"model": "m"})}
    assert not c["needs"] and not c["restricted"]


def test_the_tools_rank_and_extra_reasons_are_used():
    rank = lambda e: (1 if "manuscript" in getattr(e, "kinds", []) else 0, e.priority)
    es = entries()
    es["fast"].kinds = ["manuscript"]
    ch = catalog.choose("recognize", None, es, PROVIDERS, rank=rank, extra_why=lambda e: ["no"] if e.id == "lat" else [], notes=lambda e: ["note for " + e.id])
    assert ch.entry.id == "fast" and ch.notes == ["note for fast"] and ch.provider.spec.name == "ok"


def test_choose_by_name_skips_explicit_entries_otherwise_and_explains_a_failure():
    es = entries()
    assert catalog.choose("recognize", "lat", es, PROVIDERS).entry.id == "lat"
    assert catalog.choose("recognize", "lat", es, PROVIDERS, model="explicit").entry.id == "explicit"
    assert catalog.choose("recognize", "lat", es, PROVIDERS, provider="ok", model="fast").entry.id == "fast"
    with pytest.raises(catalog.NoChoice) as e:
        catalog.choose("recognize", "lat", es, PROVIDERS, model="gone")
    assert "no_such_module_xyz" in str(e.value)
    with pytest.raises(catalog.NoChoice) as e:
        catalog.choose("recognize", "lat", es, PROVIDERS, model="nonexistent")
    assert "no catalog entry 'nonexistent'" in str(e.value)
    with pytest.raises(catalog.NoChoice) as e:
        catalog.choose("layout", "lat", {}, PROVIDERS)
    assert "(no entries)" in str(e.value)
