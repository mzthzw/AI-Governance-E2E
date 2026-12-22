"""Shared helpers for the US state and local source modules (co_leg, tx_capitol, ca_pubinfo,
ca_cppa, ut_le, ny_lrs, nyc_council).

A statute section's body arrives as a list of blocks (one per printed paragraph). The
top-level subsections become "paragraph" children of the section; deeper levels stay inside
their subsection's text (one line each), so every word appears exactly once.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

from law_import import clean, node, slug

NO_COPYRIGHT = ("Enacted legislative text is not subject to copyright "
                "(Georgia v. Public.Resource.Org, Inc., 590 U.S. 255 (2020)).")

ROMAN = re.compile(r"^[ivxl]+$")

# enumerator patterns per style: the regex must capture the bare enumerator in group 1
STYLES = {
    "paren-digit": re.compile(r"^\((\d+(?:\.\d+)?(?:-[a-z0-9]+)?)\)\s*"),
    "paren-lower": re.compile(r"^\(([a-z]{1,2}(?:-\d+)?(?:\.\d+)?|([a-z])\2\2)\)\s*"),
    "dot-digit": re.compile(r"^(\d+(?:-[a-z])?)\.\s+"),
    "dot-lower": re.compile(r"^([a-z](?:-\d+)?)\.\s+"),
}


def _key(e: str, style: str):
    base = re.split(r"[-.]", e, 1)[0] if "digit" in style else re.split(r"[-.]", e, 1)[0]
    rest = e[len(base):]
    if "digit" in style:
        try:
            return (int(base), rest)
        except ValueError:
            return (0, rest)
    # letters: a..z, then aa, ab ... (California) or aa, bb ... (repeated letters)
    if len(base) >= 3:   # aaa, bbb ... (tripled letters after zz)
        return (1000 * len(base) + ord(base[0]) - 96, rest)
    v = ord(base[0]) - 96 if len(base) == 1 else 26 * (ord(base[0]) - 96) + (ord(base[1]) - 96)
    return (v, rest)


def _accept(e: str, prev: str | None, style: str, strict: bool) -> bool:
    if prev is None:
        if "digit" in style:
            return _key(e, style)[0] in (0, 1) or not strict
        return e in ("a", "a-1") or (not strict and not ROMAN.match(e))
    k, kp = _key(e, style), _key(prev, style)
    if k <= kp:
        return False
    if "lower" in style:
        if len(e) == 2 and e[0] == e[1] and len(prev) == 2 and prev[0] == prev[1] and ord(e[0]) == ord(prev[0]) + 1:
            return True   # aa, bb, cc ... (doubled letters after z)
        if len(e) >= 3 and len(set(e)) == 1:
            n = len(e)
            return (e == "a" * n and prev == "z" * (n - 1)) or (
                len(prev) == n and len(set(prev)) == 1 and ord(e[0]) == ord(prev[0]) + 1)
        succ = k[0] == kp[0] + 1 and not k[1]
        insert = k[0] == kp[0] and k[1]
        if succ or insert:
            return True
        if strict or ROMAN.match(e):
            return False
        return True
    # digits
    if k[0] in (kp[0], kp[0] + 1):
        return True
    return not strict


def split_subsections(blocks: list[str], style: str, unit_id: str, strict: bool = False,
                      used: set | None = None) -> tuple[str, list[dict]]:
    """blocks: the section body, one string per printed paragraph. Returns (intro, children)."""
    pat = STYLES[style]
    intro: list[str] = []
    kids: list[dict] = []
    prev = None
    used = used if used is not None else set()
    blocks = [b.strip() for b in blocks if b and b.strip()]
    for bi, b in enumerate(blocks):
        m = pat.match(b)
        nxt = blocks[bi + 1] if bi + 1 < len(blocks) else ""
        roman_next = {"i": "(ii)", "v": "(vi)", "x": "(xi)"}
        if m and m.group(1) in roman_next and "lower" in style and nxt.startswith(roman_next[m.group(1)]):
            m = None   # "(i)" followed by "(ii)" is a roman-numbered sublevel, not a letter
        if m and _accept(m.group(1), prev, style, strict):
            e = m.group(1)
            prev = e
            num = f"({e})" if style.startswith("paren") else e
            nid = f"{unit_id}.{slug(e) or 'x'}"
            base, n = nid, 2
            while nid in used:
                nid = f"{base}-{n}"
                n += 1
            used.add(nid)
            kids.append(node(nid, "paragraph", num=num, text=clean(b[m.end():])))
        elif kids:
            kids[-1]["text"] = clean(kids[-1]["text"] + "\n" + b)
        else:
            intro.append(b)
    return clean("\n".join(intro)), kids


def pdftotext(raw: bytes, layout: bool = True) -> str:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "in.pdf"
        p.write_bytes(raw)
        args = ["pdftotext"] + (["-layout"] if layout else []) + [str(p), "-"]
        return subprocess.run(args, check=True, capture_output=True).stdout.decode("utf-8", "replace")


def join_wrapped(lines: list[str]) -> str:
    """Join hard-wrapped lines into one paragraph, mending hyphenated line breaks."""
    out = ""
    for l in lines:
        l = l.strip()
        if not l:
            continue
        if not out:
            out = l
        elif out.endswith("-") and not out.endswith(" -") and re.match(r"[a-z]", l) and re.search(r"[a-z]-$", out):
            out = out + l  # e.g. "decision-\nmaking" keeps the hyphen: we cannot tell, keep it
        else:
            out = out + " " + l
    return re.sub(r"[ \t]+", " ", out)
