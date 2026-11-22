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
