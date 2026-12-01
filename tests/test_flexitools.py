import os
import stat
import sys
from pathlib import Path

from flexitools_core import directory, home, launcher, util, xmlpatch

XML = '<?xml version="1.0"?>\n<TEI><text>\n<tok id="w-1" conf="0.9">one</tok> <tok id="w-2">two</tok>\n<!-- <tok id="w-9"> --></text></TEI>\n'


def test_xmlpatch_sets_and_removes_attributes_and_leaves_the_rest_alone():
    tags = xmlpatch.scan(XML)
    t1 = next(t for t in tags if t.name == "tok")
    edit = xmlpatch.attrs_edit(XML, t1, {"conf": None, "r_check": "diff"})
    new = xmlpatch.apply(XML, [edit])
    assert '<tok id="w-1" r_check="diff">one</tok>' in new and new.endswith("</TEI>\n")
    assert new.replace(' r_check="diff"', ' conf="0.9"') == XML                     # nothing else moved
    assert "w-9" in new                                                            # the comment is not a token


def test_xmlpatch_many_edits_in_one_pass_and_insertion():
    tags = [t for t in xmlpatch.scan(XML) if t.name == "tok"]
    edits = [xmlpatch.attrs_edit(XML, t, {"n": str(i)}) for i, t in enumerate(tags)]
    new = xmlpatch.apply(XML, edits)
    assert 'n="0"' in new and 'n="1"' in new and new.count("<tok") == 3                 # the one in the comment is left alone
    text = next(t for t in xmlpatch.scan(XML) if t.name == "text")
    ins = xmlpatch.insert_edit(XML, text, "<tok id=\"w-3\">three</tok>")
    assert xmlpatch.apply(XML, [ins]).count("<tok") == 4


def test_launcher_script_and_install(tmp_path):
    s = launcher.script("flexocr", Path("/opt/venv"))
    assert 'FLEXOCR_VENV:-${FLEXITOOLS_VENV:-/opt/venv}' in s and "-m flexocr" in s and launcher.mark("flexocr") in s
    out = []
    rc = launcher.install("pytest", str(tmp_path / "bin"), None, False, out.append)           # pytest is importable in this venv
    target = tmp_path / "bin" / "pytest"
    assert rc == 0 and target.is_file() and target.stat().st_mode & stat.S_IXUSR
    assert launcher.install("pytest", str(tmp_path / "bin"), None, False, out.append) == 0        # ours: replaced without --force
    (tmp_path / "bin" / "other").write_text("#!/bin/sh\n")
    assert launcher.install("other", str(tmp_path / "bin"), None, False, out.append) == 1          # not installed in the venv: refused


def test_home_dir_config_and_override(tmp_path, monkeypatch):
    monkeypatch.setenv("FLEXOCR_HOME", str(tmp_path / "h"))
    h = home.Home("flexocr")
    assert h.dir() == tmp_path / "h" and h.config() == {}
    h.set("prefer", {"lat:manuscript": "m"})
    assert h.get("prefer") == {"lat:manuscript": "m"} and h.config_file().is_file()


def test_directory_knows_the_family_and_finds_installed_ones():
    names = {k["name"] for k in directory.known()}
    assert {"flexipipe", "flexocr", "flexasr", "flexalign"} <= names
    assert all(t.name for t in directory.tools())
    assert util.human(1536) == "2 KB" and util.human(285 * 1024 ** 2) == "285 MB" and util.human(1.3 * 1024 ** 3) == "1.3 GB"


def test_home_default_is_under_flexitools_and_keeps_an_existing_old_folder(tmp_path, monkeypatch):
    monkeypatch.delenv("TTOOL_HOME", raising=False)
    monkeypatch.setattr(home.Path, "home", lambda: tmp_path)
    assert home.Home("ttool").dir() == tmp_path / ".flexitools" / "ttool"
    (tmp_path / ".ttool").mkdir()
    assert home.Home("ttool").dir() == tmp_path / ".ttool"            # made by an earlier version: kept
    (tmp_path / ".flexitools" / "ttool").mkdir(parents=True)
    assert home.Home("ttool").dir() == tmp_path / ".flexitools" / "ttool"   # the new one wins once it exists


def test_wrapper_refuses_an_environment_without_the_tool(tmp_path, capsys):
    msgs = []
    assert launcher.install("nosuchtool_xyz", path=str(tmp_path), out=msgs.append) == 1
    assert "not installed" in msgs[-1] and not (tmp_path / "nosuchtool_xyz").exists()


def test_environment_is_recorded_when_a_tool_touches_its_home_and_found_by_the_wrapper(tmp_path, monkeypatch):
    from flexitools_core import environments
    monkeypatch.setenv("FLEXITOOLS_HOME", str(tmp_path))
    home.Home("notatool")
    assert environments.load() == {}                                  # only the tools of the family are recorded
    monkeypatch.setattr(environments.metadata, "version", lambda n: "9.9")
    home.Home("flexocr")
    assert environments.venv_of("flexocr") is not None
    assert environments.venv_of("flexocr") == __import__("pathlib").Path(__import__("sys").prefix)


def test_a_tool_not_installed_here_is_not_recorded_as_running_here(tmp_path, monkeypatch):
    from flexitools_core import environments
    monkeypatch.setenv("FLEXITOOLS_HOME", str(tmp_path))
    monkeypatch.setattr(environments.metadata, "version", lambda n: (_ for _ in ()).throw(environments.metadata.PackageNotFoundError(n)))
    home.Home("flexocr")
    assert environments.load() == {}


def test_smoke_finds_a_command_that_does_not_start(tmp_path):
    bad = tmp_path / "bad"
    bad.write_text("#!/bin/sh\necho 'ModuleNotFoundError: No module named requests' >&2\nexit 1\n"); bad.chmod(0o755)
    good = tmp_path / "good"
    good.write_text("#!/bin/sh\necho usage\n"); good.chmod(0o755)
    assert "No module named requests" in directory.smoke(str(bad))
    assert directory.smoke(str(good)) is None
    assert "cannot run" in directory.smoke(str(tmp_path / "missing"))
