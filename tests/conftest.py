import pytest


@pytest.fixture(autouse=True)
def _isolated_flexitools_home(tmp_path_factory, monkeypatch):
    """The registry of environments must not be written into the real ~/.flexitools by tests."""
    monkeypatch.setenv("FLEXITOOLS_HOME", str(tmp_path_factory.mktemp("fthome")))
