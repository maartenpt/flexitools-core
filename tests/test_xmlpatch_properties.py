"""What xmlpatch promises, checked on every start tag and every attribute of awkward inputs (no old copy needed):

- set: the value reads back (escaped as the tag\'s own quote asks), the other attributes are untouched, the rest of the text is byte for byte the same;
- remove (None): the attribute is gone, the others are untouched, the tag is still a tag, the rest of the text is the same;
- insert before the end tag: only an insertion, nothing else moves;
- apply() of many edits equals applying them one by one from the end.
"""
import html
import itertools

import pytest

from flexitools_core import xmlpatch as xp
from xmlpatch_fixtures import SYNTH

NAMES = list(SYNTH)


def attrs_of(text, tag):
    return {a.name: html.unescape(text[a.value_start:a.value_end]) for a in tag.attrs}


@pytest.mark.parametrize("name", NAMES)
def test_scan_finds_the_real_tags_only(name):
    text = SYNTH[name]
    tags = xp.scan(text)
    for t in tags:
        assert text[t.start] == "<" and text[t.end - 1] == ">"
        assert t.name and "id=\"fake\"" not in text[t.start:t.end]            # nothing from a CDATA section, a comment or the DOCTYPE
    if name in ("cdata", "comments", "doctype"):
        assert not any(t.name == "tok" and attrs_of(text, t).get("id") in ("fake", "c1", "c2", "in-doctype") for t in tags)


@pytest.mark.parametrize("name", NAMES)
def test_set_and_remove_on_every_attribute(name):
    text = SYNTH[name]
    for tag in xp.scan(text):
        before = attrs_of(text, tag)
        for a in tag.attrs:
            new, start, old_end, piece = xp.set_attrs(text, tag, {a.name: None})
            assert new[:tag.start] == text[:tag.start] and new[tag.start + len(piece):] == text[tag.end:]      # only the tag changed
            again = xp.scan(new)
            same = [t for t in again if t.start == tag.start]
            assert same and a.name not in attrs_of(new, same[0])
            assert attrs_of(new, same[0]) == {k: v for k, v in before.items() if k != a.name}
            assert len(again) == len(xp.scan(text))                                                       # no tag appeared or went
        for value in ("x", "a & b", 'q"q', "q'q", "<a>"):
            if not tag.attrs:
                continue
            a = tag.attrs[0]
            new, _, _, piece = xp.set_attrs(text, tag, {a.name: value})
            same = [t for t in xp.scan(new) if t.start == tag.start][0]
            assert attrs_of(new, same)[a.name] == value                                                   # reads back, whatever the quote of the tag
            assert {k: v for k, v in attrs_of(new, same).items() if k != a.name} == {k: v for k, v in before.items() if k != a.name}
        new, _, _, piece = xp.set_attrs(text, tag, {"r_new": "1"})
        same = [t for t in xp.scan(new) if t.start == tag.start][0]
        assert attrs_of(new, same) == {**before, "r_new": "1"} and new[tag.start + len(piece):] == text[tag.end:]


@pytest.mark.parametrize("name", NAMES)
def test_insert_before_close_only_inserts(name):
    text = SYNTH[name]
    for tag in xp.scan(text):
        if tag.close_start is None:
            continue
        new, start, old_end, piece = xp.insert_before_close(text, tag, "<x/>")
        assert new == text[:start] + piece + text[old_end:] and "<x/>" in piece and old_end - start == 0 and piece.strip() == "<x/>"     # only an insertion, of the markup and its white space
        if "\r\n" in text:
            assert new.count("\n") == new.count("\r\n") == text.count("\r\n") + piece.count("\n")             # CRLF stays CRLF: no bare LF


@pytest.mark.parametrize("name", NAMES)
def test_apply_many_edits_equals_one_by_one(name):
    text = SYNTH[name]
    tags = xp.scan(text)
    edits = [xp.attrs_edit(text, t, {"r_m": str(i)}) for i, t in enumerate(tags)]
    together = xp.apply(text, edits)
    one = text
    for e in sorted(edits, reverse=True):
        one = xp.apply(one, [e])
    assert together == one
    assert len(xp.scan(together)) == len(tags)
