"""The token review marks: one set of attributes for every tool that writes text a person has to check and every editor that helps
them check it (convention: ~/flexitools/dev/TOKEN-REVIEW-MARKS.md). Names and allowed values live here, so the writers (flexocr,
later flexasr and flexalign) and the readers agree by construction.

All on the signal token; none is required. Lists use "|" (r_alt) or a space (r_check).
"""

from __future__ import annotations

from typing import Iterable, Optional

CONF = "conf"                  # how sure the recognizer is of the token's text, 0-1
REVIEWED = "reviewed"          # "1": a person has looked and left it as it is
R_ALT = "r_alt"                # other readings of the same signal, best first, "a|b"
R_CMP = "r_cmp"                # what the comparison text has here; present but empty: no counterpart
R_SIM = "r_sim"                # similarity with r_cmp, 0-1
R_GAP = "r_gap"                # comparison words without a counterpart just before this token
R_BCONF = "r_bconf"            # how well the page supports the token's text at its box, 0-1
R_XCMP = "r_xcmp"              # cost of forcing the comparison word at this token's frames, nats per frame
R_VERDICT = "r_verdict"        # the kind of difference from r_cmp (VERDICTS)
R_WIT = "r_wit"                # with verdict "known": how many other witnesses read it
R_CHECK = "r_check"            # why a person should look (CHECKS), space separated
R_USE = "r_use"                # on a <pb>: "text" or "skip" (the page is / is not the witness's text)
R_DEC = "r_dec"                # a person's decision on a difference

COMPARE = (R_CMP, R_CHECK, R_SIM, R_GAP)      # what `compare` writes (and replaces on a rerun)

CHECKS = ("diff", "extra", "gap", "box", "filled", "foreign")
VERDICTS = ("same", "orth", "known", "error", "variant", "doubt", "open")

LOWCONF = 0.7                  # editors' default threshold for a low conf
BOX_CHECK = 0.15               # r_bconf below this adds r_check "box"


def checks(value: Optional[str]) -> list:
    return (value or "").split()


def has_check(value: Optional[str], kind: str) -> bool:
    return kind in checks(value)


def add_check(value: Optional[str], kind: str) -> str:
    """r_check with `kind` added (once, in order)."""
    if kind not in CHECKS:
        raise ValueError(f"unknown r_check value {kind!r}; the list is {CHECKS} (extend marks.py and TOKEN-REVIEW-MARKS.md first)")
    cur = checks(value)
    return " ".join(cur if kind in cur else cur + [kind])


def remove_check(value: Optional[str], kind: str) -> str:
    return " ".join(c for c in checks(value) if c != kind)


def alts(value: Optional[str]) -> list:
    return [a for a in (value or "").split("|") if a]


def join_alts(readings: Iterable[str]) -> str:
    return "|".join(r for r in readings if r)


def is_doubtful(attrs: dict, lowconf: float = LOWCONF) -> bool:
    """What an editor's "next uncertain" walks through: (conf low or r_check set) and not reviewed."""
    if attrs.get(REVIEWED) == "1":
        return False
    if checks(attrs.get(R_CHECK)):
        return True
    try:
        return float(attrs[CONF]) < lowconf
    except (KeyError, ValueError):
        return False


def box_check(value: Optional[str], bconf: Optional[float], threshold: float = BOX_CHECK) -> str:
    """r_check with "box" added when bconf is below threshold."""
    return add_check(value, "box") if bconf is not None and bconf < threshold else (value or "")
