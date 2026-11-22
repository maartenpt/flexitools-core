"""Try it on every model: the part that is the same for every tool, the error counting and the report.

``<tool> try INPUT [--gold GOLD]`` runs one small input through every applicable model (the tool's own job: which models, how to run each) and gives each an error rate against a
gold standard, or, without one, a distance from the others. What is shared is here: the text metrics (character and word error rates with the edit operations, so that *what* a model
gets wrong, its confusions, is known), cutting a gold text along the units a reading was cut in (``project``), marking the differences (``diff_html``), and the report: a folder with
``result.json`` (format ``flexitools-modeltest``, the same shape for every tool: dev/MODEL-COMPARISON.md) and a static ``report.html`` (the table, the confusions, the items one by one).
"""

from __future__ import annotations

import difflib
import html
import json
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

FORMAT = "flexitools-modeltest"


def norm_text(t: str) -> str:
    """NFC and white space collapsed: what is compared."""
    return " ".join(unicodedata.normalize("NFC", t).split())


def edit_ops(ref: str, hyp: str) -> list[tuple]:
    """Edit operations (tag, i1, i2, j1, j2) turning ref into hyp: Levenshtein when rapidfuzz is installed (minimal), else difflib's (a little more)."""
    try:
        from rapidfuzz.distance import Levenshtein
        return [(o.tag, o.src_start, o.src_end, o.dest_start, o.dest_end) for o in Levenshtein.opcodes(ref, hyp) if o.tag != "equal"]
    except ImportError:
        return [(t, i1, i2, j1, j2) for t, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ref, hyp, autojunk=False).get_opcodes() if t != "equal"]


def word_distance(r: list, h: list) -> int:
    try:
        from rapidfuzz.distance import Levenshtein
        return Levenshtein.distance(r, h)
    except ImportError:
        prev = list(range(len(h) + 1))
        for i, a in enumerate(r, 1):
            cur = [i]
            for j, b in enumerate(h, 1):
                cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a != b)))
            prev = cur
        return prev[-1]


@dataclass
class Score:
    cer: float
    wer: float
    chars: int
    sub: int
    ins: int
    dele: int
    confusions: list = field(default_factory=list)          # [[gold, read, count]] most frequent first, "" for nothing


def score(ref: str, hyp: str, top: int = 12) -> Score:
    """Character and word error rates of hyp against ref, the substitutions, insertions and deletions, and the most frequent confusions."""
    ref, hyp = norm_text(ref), norm_text(hyp)
    sub = ins = dele = 0
    conf: Counter = Counter()
    for tag, i1, i2, j1, j2 in edit_ops(ref, hyp):
        a, b = ref[i1:i2], hyp[j1:j2]
        if tag == "replace":
            n = min(len(a), len(b))
            sub += n
            dele += len(a) - n
            ins += len(b) - n
            if len(a) == len(b):
                for x, y in zip(a, b):
                    conf[(x, y)] += 1
            else:
                conf[(a, b)] += 1
        elif tag == "delete":
            dele += len(a)
            conf[(a, "")] += 1
        elif tag == "insert":
            ins += len(b)
            conf[("", b)] += 1
    rw, hw = ref.split(), hyp.split()
    return Score(cer=(sub + ins + dele) / max(1, len(ref)), wer=word_distance(rw, hw) / max(1, len(rw)), chars=len(ref), sub=sub, ins=ins, dele=dele,
                 confusions=[[a, b, n] for (a, b), n in conf.most_common(top)])


def project(bounds: list[int], ref: str, hyp: str) -> list[int]:
    """Offsets in `hyp` (the ends of the units of a reading) -> the matching offsets in `ref` (the gold): the gold cut where the reading's units are, to show it unit by unit."""
    blocks = difflib.SequenceMatcher(None, hyp, ref, autojunk=False).get_matching_blocks()
    out = []
    for b in bounds:
        pos = None
        if b >= len(hyp):                                      # the end of the reading is the end of the gold
            out.append(len(ref))
            continue
        for a, c, n in blocks:
            if a <= b <= a + n:
                pos = c + (b - a)
                break
            if a > b:
                pos = c
                break
        out.append(len(ref) if pos is None else pos)
    return out


def diff_html(ref: str, hyp: str) -> str:
    """hyp with what differs from ref marked: substitutions and insertions red, what ref has and hyp lacks as a struck-out grey mark."""
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ref, hyp, autojunk=False).get_opcodes():
        if tag == "equal":
            out.append(html.escape(hyp[j1:j2]))
        else:
            if j2 > j1:
                out.append(f"<b class=x>{html.escape(hyp[j1:j2])}</b>")
            if i2 > i1 and tag != "insert":
                out.append(f"<s class=m>{html.escape(ref[i1:i2])}</s>")
    return "".join(out)


def model_entry(name: str, *, model: Optional[str] = None, file: str = "", seconds: float = 0.0, error: str = "", units: int = 0, chars: int = 0,
                own_units: bool = False, text: str = "", score_: Optional[Score] = None, folded: Optional[Score] = None, distance: Optional[float] = None) -> dict:
    """One model's row of result.json."""
    d = {"name": name, "model": model, "file": file, "seconds": round(seconds, 1), "error": error, "units": units, "chars": chars, "own_units": own_units}
    if score_:
        d.update({"cer": round(score_.cer, 4), "wer": round(score_.wer, 4), "sub": score_.sub, "ins": score_.ins, "del": score_.dele, "confusions": score_.confusions})
    if folded:
        d.update({"cer_folded": round(folded.cer, 4), "wer_folded": round(folded.wer, 4)})
    if distance is not None:
        d["distance_from_others"] = round(distance, 4)
    d["text"] = text
    return d


def distances(texts: dict[str, str]) -> dict[str, float]:
    """Without a gold standard: each text's mean character error rate against the others (the one in the middle is the consensus; it says who is in the middle, not who is right)."""
    out = {}
    for k, t in texts.items():
        others = [score(o, t).cer for kk, o in texts.items() if kk != k]
        if others:
            out[k] = sum(others) / len(others)
    return out


def best(models: list[dict], has_gold: bool) -> Optional[str]:
    """The model with the lowest character error rate against the gold standard; without one there is no best."""
    ok = [m for m in models if not m["error"] and m.get("text") and "cer" in m]
    return min(ok, key=lambda m: m["cer"])["name"] if has_gold and ok else None


def make_result(tool: str, task: str, input_: str, models: list[dict], *, language: Optional[str] = None, kind: str = "", gold_chars: int = 0, skipped: Optional[list[str]] = None,
                items: Optional[list[dict]] = None, unit_name: str = "lines") -> dict:
    """result.json: format, the models with their metrics, what was not tried and why, and the items (units of the input with each model's reading: n, image, gold, readings)."""
    has_gold = bool(gold_chars)
    return {"format": FORMAT, "version": 1, "tool": tool, "task": task, "input": str(input_), "language": language, "kind": kind, "gold": has_gold, "gold_chars": gold_chars,
            "best": best(models, has_gold), "unit_name": unit_name, "models": models, "skipped": skipped or [], "items": items or []}


CSS = ("body{font-family:system-ui,sans-serif;margin:20px;max-width:1300px}table{border-collapse:collapse}td,th{padding:3px 10px;border-bottom:1px solid #ddd;text-align:left}"
       ".best{background:#e3f5e3}.x{color:#c00;background:#fde8e8;font-weight:normal}s.m{color:#999;text-decoration:line-through;font-size:80%}.item{margin:14px 0;border-top:1px solid #ccc;padding-top:6px}"
       ".item img{max-width:100%;display:block}.r{font-family:'Junicode','Andron Scriptor',serif;font-size:19px;margin:2px 0}.r span{font:12px system-ui;color:#777;display:inline-block;width:140px}"
       ".small{color:#777;font-size:13px}.err{color:#a00}")


def render_html(res: dict) -> str:
    e = html.escape
    has_gold = res["gold"]
    unit = res.get("unit_name", "lines")
    names = [m["name"] for m in res["models"] if not m["error"] and m.get("text")]
    o = [f"<!doctype html><meta charset=utf-8><title>models on {e(Path(res['input']).name)}</title><style>{CSS}</style>",
         f"<h1>{e(Path(res['input']).name)}</h1><p class=small>{e(res.get('language') or '')} {e(res['kind'])} · {e(res['tool'])} · "
         + (f"gold standard: {res['gold_chars']} characters" if has_gold else "no gold standard: the models are compared with each other") + "</p>"]
    head = f"<tr><th>model</th><th>time</th><th>{e(unit)}</th>" + ("<th>CER</th><th>WER</th>" if has_gold else "<th>distance from the others</th>")
    if any("cer_folded" in m for m in res["models"]):
        head += "<th>CER folded</th><th>WER folded</th>"
    o.append("<h2>Models</h2><table>" + head + "</tr>")
    for m in sorted(res["models"], key=lambda m: (bool(m["error"]), m.get("cer", m.get("distance_from_others", 9)))):
        cls = " class=best" if m["name"] == res["best"] else ""
        if m["error"]:
            o.append(f"<tr><td>{e(m['name'])}</td><td colspan=6 class=err>{e(m['error'])}</td></tr>")
            continue
        cells = f"<td>{m['seconds']} s</td><td>{m['units']}{' (own segmentation)' if m.get('own_units') else ''}</td>"
        cells += (f"<td>{100 * m['cer']:.1f}%</td><td>{100 * m['wer']:.1f}%</td>" if has_gold else f"<td>{100 * m.get('distance_from_others', 0):.1f}%</td>")
        if "cer_folded" in m:
            cells += f"<td>{100 * m['cer_folded']:.1f}%</td><td>{100 * m['wer_folded']:.1f}%</td>"
        o.append(f"<tr{cls}><td>{e(m['name'])}</td>{cells}</tr>")
    o.append("</table>")
    if res["skipped"]:
        o.append("<p class=small>Not tried: " + e("; ".join(res["skipped"])) + "</p>")
    if has_gold:
        o.append("<h2>What each model gets wrong</h2><table><tr><th>model</th><th>substitutions</th><th>insertions</th><th>deletions</th><th>most frequent (gold → read)</th></tr>")
        vis = lambda x: x.replace(" ", "␣") or "∅"                       # a space is a character too: ␣
        for m in res["models"]:
            if m.get("confusions") is None:
                continue
            c = ", ".join(f"{e(vis(a))}→{e(vis(b))} ×{n}" for a, b, n in m["confusions"][:10])
            o.append(f"<tr><td>{e(m['name'])}</td><td>{m['sub']}</td><td>{m['ins']}</td><td>{m['del']}</td><td>{c}</td></tr>")
        o.append("</table>")
    if res["items"]:
        o.append(f"<h2>{e(unit.capitalize())} one by one</h2><p class=small>" + ("Red: what differs from the gold; struck-out grey: what the gold has and the reading lacks. The gold is cut into units by aligning it with the best reading, so a unit where the order differs from the gold's shows little or none of it." if has_gold
                 else "The units the models disagree on come first; red marks what differs from the first model.") + "</p>")
        items = res["items"]
        if not has_gold:
            items = sorted(items, key=lambda L: -len({t for t in L["readings"].values()}))
        for L in items:
            o.append(f"<div class=item><b>{L['n']}</b>" + (f"<img src='{e(L['image'])}'>" if L.get("image") else ""))
            if has_gold:
                o.append(f"<div class=r><span>gold</span>{e(L['gold'])}</div>")
            ref = L["gold"] if has_gold else next(iter(L["readings"].values()), "")
            for n in names:
                if n in L["readings"]:
                    o.append(f"<div class=r><span>{e(n)}</span>{diff_html(ref, L['readings'][n])}</div>")
            o.append("</div>")
    return "\n".join(o)


def write_report(out_dir: str, res: dict) -> dict:
    """The report folder: result.json and report.html (the tool's own files, such as the crops the items point to, are written by the tool before)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "report.html").write_text(render_html(res), encoding="utf-8")
    return res
