"""Awkward inputs for xmlpatch, written for this test (CRLF, BOM, CDATA, DOCTYPE, comments, multi-line tags, quotes, entities, namespaces ...)."""

SYNTH = {
    "crlf": '<?xml version="1.0"?>\r\n<TEI>\r\n<text>\r\n<tok id="w-1" conf="0.9">one</tok>\r\n<tok id="w-2"\r\n     form="x">two</tok>\r\n</text>\r\n</TEI>\r\n',
    "bom": '\ufeff<?xml version="1.0"?>\n<TEI><text><tok id="a">x</tok></text></TEI>\n',
    "cdata": '<TEI><text><note><![CDATA[ <tok id="fake"> & <b> ]]></note><tok id="w-1">a</tok></text></TEI>',
    "doctype": '<?xml version="1.0"?>\n<!DOCTYPE TEI [\n<!ENTITY nbsp "&#160;">\n<!ELEMENT tok (#PCDATA)>\n<!-- <tok id="in-doctype"> -->\n]>\n<TEI><text><tok id="w-1">a&nbsp;b</tok></text></TEI>\n',
    "comments": '<TEI><!-- <tok id="c1" a="b"> --><text><tok id="w-1">a</tok><!-- <tok id="c2"/> and <x y="z"> --></text></TEI>',
    "pi": '<?xml-stylesheet href="a.css"?><TEI><?tt keep="this"?><text><tok id="w-1">a</tok></text></TEI>',
    "multiline": '<TEI>\n<text>\n<tok\n   id="w-1"\n   conf="0.5"\n   >a</tok>\n<tok id="w-2"\n    />\n</text></TEI>\n',
    "quotes": "<TEI><text><tok id='w-1' form='it\"s' lemma=\"it's\" r_c='&apos;x&apos;'>a</tok><tok id=\"w-2\" t=\"a &gt; b &amp; c\">b</tok></text></TEI>",
    "entities": '<TEI><text><tok id="w-1" form="a &amp; b &#38; c &#x26; d">&lt;a&gt;</tok><tok id="w-2" f="&#xE9;">&#233;</tok></text></TEI>',
    "namespaces": '<TEI xmlns="http://www.tei-c.org/ns/1.0" xmlns:xi="http://www.w3.org/2001/XInclude"><text xml:lang="la"><tok xml:id="w-1" xi:x="y">a</tok><x:tok xmlns:x="urn:x" x:id="w-2"/></text></TEI>',
    "attr-names": '<TEI><text><tok id="w-1" conf="1" conf2="2" xconf="3" a-b="4" a.b="5" _u="6">a</tok><tok id="id" idd="idd" tid="t">b</tok></text></TEI>',
    "empty-and-nested": '<TEI><text><p><tok id="w-1"/><tok id="w-2"></tok><tok id="w-3"><gtok id="g-1">a</gtok><lb id="l"/><gtok id="g-2">b</gtok></tok></p></text></TEI>',
    "tabs-and-spaces": '<TEI><text><tok\tid="w-1"\t\tconf = "0.5"  form=  "x" >a</tok><tok   id="w-2"   /></text></TEI>',
    "last-attr-only-attr": '<TEI><text><a x="1"/><b x="1" y="2"/><c y="2" x="1"/><d x="1" y="2" z="3"/></text></TEI>',
    "greater-in-attr": '<TEI><text><tok id="w-1" t="a > b" u="a < b">x</tok><tok id="w-2" t=\'a "> b\'>y</tok></text></TEI>',
}
