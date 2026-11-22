import sys
import textwrap

import pytest

from flexitools_core import backends

MODS = {
    "good": '''
        from flexitools_core.backends import Provider, ProviderSpec
        class Good(Provider):
            spec = ProviderSpec("good", ("recognize",), description="works")
        PROVIDER = Good
    ''',
    "needs_module": '''
        from flexitools_core.backends import Provider, ProviderSpec
        class N(Provider):
            spec = ProviderSpec("needs_module", ("recognize",), requires=("no_such_module_xyz",), install_instructions="pip install flexfoo-heavy")
        PROVIDER = N
    ''',
    "needs_program": '''
        from flexitools_core.backends import Provider, ProviderSpec
        class P(Provider):
            spec = ProviderSpec("needs_program", ("recognize",), programs=("no-such-program-xyz",))
        PROVIDER = P
    ''',
    "probed": '''
        from flexitools_core.backends import Provider, ProviderSpec
        class Q(Provider):
            spec = ProviderSpec("probed", ("recognize",), probe=lambda: "its environment is missing")
        PROVIDER = Q
    ''',
    "broken": "import a_module_that_does_not_exist_xyz\n",
    "_private": "raise RuntimeError('never imported')\n",
    "base": "raise RuntimeError('skipped')\n",
}


@pytest.fixture
def pkg(tmp_path, monkeypatch):
    d = tmp_path / "toolpkg" / "providers"
    d.mkdir(parents=True)
    (tmp_path / "toolpkg" / "__init__.py").write_text("")
    (d / "__init__.py").write_text("")
    for name, src in MODS.items():
        (d / f"{name}.py").write_text(textwrap.dedent(src))
    monkeypatch.syspath_prepend(str(tmp_path))
    yield "toolpkg.providers"
    for m in [m for m in sys.modules if m.startswith("toolpkg")]:
        del sys.modules[m]


def test_registry_finds_modules_skips_private_and_base_and_reports_broken_ones(pkg):
    reg = backends.Registry("toolx", pkg)
    found = reg.all()
    assert set(found) == {"good", "needs_module", "needs_program", "probed", "broken"}
    assert found["broken"].error.startswith("import failed") and found["good"].origin == f"{pkg}.good"
    assert reg.group == "toolx.providers"


def test_status_says_why_a_backend_cannot_run(pkg):
    st = {r.spec.name: av for r, av in backends.Registry("toolx", pkg).status()}
    assert st["good"].usable
    assert "no_such_module_xyz" in st["needs_module"].reason and "pip install flexfoo-heavy" in st["needs_module"].reason
    assert "no-such-program-xyz" in st["needs_program"].reason
    assert st["probed"].reason == "its environment is missing" and not st["probed"].usable
    assert not st["broken"].usable and "import failed" in st["broken"].reason


def test_get_and_runtime_registration(pkg):
    reg = backends.Registry("toolx", pkg)
    assert reg.get("good").load() is not None
    with pytest.raises(KeyError):
        reg.get("nope")
    with pytest.raises(RuntimeError):
        reg.get("broken")

    class Late(backends.Provider):
        spec = backends.ProviderSpec("late", ("layout",))
    reg.register(Late)
    assert reg.get("late").load() is Late and reg.get("late").origin == "runtime"
    assert "late" not in backends.Registry("toolx", pkg).all()          # per registry, not global


def test_context_and_provider_base():
    ctx = backends.Context(options={"model": "m"}, language="lat")
    p = backends.Provider(ctx)
    assert p.ctx.options["model"] == "m" and p.version() is None
