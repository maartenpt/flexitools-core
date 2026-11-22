import os
import subprocess

from flexitools_core.backends import ProviderSpec
from flexitools_core import install as ins


def test_plan_pip_own_env_and_manual(tmp_path):
    pip = ProviderSpec("a", ("recognize",), packages=("x[y]", "z"))
    assert ins.plan(pip, tmp_path, python="PY") == [["PY", "-m", "pip", "install", "x[y]", "z"]]
    env = ProviderSpec("k", ("recognize",), own_env="kraken")
    c = ins.plan(env, tmp_path, python="PY")
    assert c[0][:3] == ["PY", "-m", "venv"] and c[1][-2:] == ["install", "kraken"] and "envs/k" in c[1][0]
    (tmp_path / "envs" / "k" / "bin").mkdir(parents=True)
    (tmp_path / "envs" / "k" / "bin" / "python").write_text("")
    assert len(ins.plan(env, tmp_path, python="PY")) == 1          # the environment exists: only pip
    assert ins.plan(ProviderSpec("t", ("recognize",)), tmp_path) == []


def test_install_runs_and_reports(tmp_path):
    seen = []
    spec = ProviderSpec("a", ("recognize",), packages=("x",))
    ok, msg = ins.install(spec, tmp_path, python="PY", out=lambda m: None, run=lambda c, check: seen.append(c))
    assert ok and seen == [["PY", "-m", "pip", "install", "x"]]

    def boom(c, check):
        raise subprocess.CalledProcessError(1, c)
    ok, msg = ins.install(spec, tmp_path, python="PY", out=lambda m: None, run=boom)
    assert not ok and "failed" in msg
    ok, msg = ins.install(ProviderSpec("t", ("recognize",), install_instructions="brew install t"), tmp_path)
    assert not ok and "brew install t" in msg
    seen.clear()
    ok, _ = ins.install(spec, tmp_path, python="PY", out=lambda m: None, run=lambda c, check: seen.append(c), dry_run=True)
    assert ok and not seen


def test_extend_path(tmp_path, monkeypatch):
    (tmp_path / "envs" / "k" / "bin").mkdir(parents=True)
    monkeypatch.setenv("PATH", "/usr/bin")
    ins.extend_path(tmp_path)
    assert os.environ["PATH"].split(os.pathsep)[0] == str(tmp_path / "envs" / "k" / "bin")
