"""Code of Federal Regulations from the eCFR (Office of the Federal Register / GPO), www.ecfr.gov.

Manifest keys:
  cfr_title   CFR title number, e.g. 12
  part        part number, e.g. "1002"
  section     optional: import only this section of the part, e.g. "64.1200"

Uses the versioner API: the latest issue date of the title (/api/versioner/v1/titles.json) and
the full text of the part on that date (/api/versioner/v1/full/{date}/title-{n}.xml?part=...).
The API requires a compressed response (Accept-Encoding: gzip).

Sections become units ("sec-1002.9", num "12 CFR 1002.9"); their top-level lettered paragraphs
(a), (b), ... become paragraph children. Appendices and supplements become annexes, split at
their first-level headings (and, in supplements of official interpretations, at each
"Section ..." heading). Source citations (CITA) and editorial notes are not imported.
"""
from __future__ import annotations

import gzip
import json
import re
import urllib.request
import xml.etree.ElementTree as ET

from law_import import UA, clean, node, slug

API = "https://www.ecfr.gov/api/versioner/v1"
LICENCE = ("Public domain (17 U.S.C. 105): a work of the US Government (Office of the Federal Register and GPO). "
           "The eCFR is an authoritative but unofficial editorial compilation; the official CFR is the annual "
           "edition published by GPO, as amended in the Federal Register.")
SKIP = {"CITA", "EDNOTE", "SECAUTH", "FTREF", "FTNT", "PRTPAGE", "STARS", "XREF"}
BLOCK = {"P", "FP", "NOTE", "EXTRACT", "HD1", "HD2", "HD3", "HD4", "GPOTABLE", "TABLE", "DIV", "PSPACE", "HED", "EFFDNOT", "APPRO"}

LETTERS = "abcdefghijklmnopqrstuvwxyz"


def get(url: str, timeout: int = 300) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
        if r.headers.get("Content-Encoding") == "gzip" or data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
    return data


def _inline(e) -> str:
    out = [e.text or ""]
    for ch in e:
        if ch.tag not in SKIP:
            out.append(_inline(ch))
        out.append(ch.tail or "")
    return "".join(out)


def _lines(e, out: list[str]) -> None:
    """Block-level rendering of an element's children (P, FP, NOTE, EXTRACT, tables...)."""
    for ch in e:
        t = ch.tag
        if t in SKIP or t == "HEAD":
            continue
        if t in ("TABLE", "GPOTABLE"):
            for tr in ch.iter():
                if tr.tag in ("TR", "ROW"):
                    cells = [clean(_inline(c)).replace("\n", " ") for c in tr if c.tag in ("TD", "TH", "ENT")]
                    if any(cells):
                        out.append(" | ".join(cells))
                elif tr.tag in ("TTITLE", "CAPTION") and clean(_inline(tr)):
                    out.append(clean(_inline(tr)))
            continue
        if t in ("NOTE", "EXTRACT", "DIV", "APPRO", "EFFDNOT") or any(c.tag in BLOCK for c in ch):
            _lines(ch, out)
            continue
        s = clean(_inline(ch)).replace("\n", " ")
        if s:
            out.append(s)


def _split_paragraphs(lines: list[str]) -> tuple[list[str], list[tuple[str, list[str]]]]:
    """Split a section's lines at its top-level paragraphs (a), (b), ... Lower-level markers such
    as (i) are told apart from the letter (i) by the expected next letter and, for i / v / x, by
    context: a roman (i) follows a lead-in ending in a colon or dash; a roman (v) or (x) follows
    (iv) or (ix)."""
    intro: list[str] = []
    paras: list[tuple[str, list[str]]] = []
    nxt = 0
    marks = [re.match(r"^\(([a-z]{1,4})\)", l) for l in lines]
    roman_next = {"i": "ii", "v": "vi", "x": "xi"}
    for k, l in enumerate(lines):
        m = marks[k]
        rng = re.match(r"^\(([a-z])\)\s*(?:-|–|—|through)\s*\(([a-z])\)", l)
        if rng and nxt < len(LETTERS) and rng.group(1) == LETTERS[nxt] and rng.group(2) > rng.group(1):
            paras.append((f"{rng.group(1)}-{rng.group(2)}", [l[rng.end():].strip()]))
            nxt = LETTERS.index(rng.group(2)) + 1
            continue
        if m and nxt < len(LETTERS) and m.group(1) == LETTERS[nxt]:
            letter = m.group(1)
            roman = False
            if letter in roman_next and paras:
                prev_mark = next((mm.group(1) for mm in reversed(marks[:k]) if mm), "")
                prev_line = lines[k - 1].rstrip() if k else ""
                if letter == "i":
                    roman = prev_line.endswith((":", "—", "-", "–"))
                else:
                    roman = prev_mark == {"v": "iv", "x": "ix"}[letter]
            if not roman:
                paras.append((letter, [l[m.end():].strip()]))
                nxt += 1
                continue
        (paras[-1][1] if paras else intro).append(l)
    return intro, paras


def _section(div, title: str, used: set[str]) -> dict:
    n = div.get("N") or ""
    head = clean(_inline(div.find("HEAD"))) if div.find("HEAD") is not None else ""
    heading = re.sub(r"^§+\s*[0-9A-Za-z.\-]+\s*", "", head).strip().rstrip(".")
    sid = f"sec-{n}"
    used.add(sid)
    nd = node(sid, "section", num=f"{title} CFR {n}", heading=heading)
    lines: list[str] = []
    _lines(div, lines)
    if heading == "xxx" and not lines:  # eCFR placeholder for a section added by a pending amendment
        x = div.find("XREF")
        nd["heading"] = ""
        nd["text"] = f"[eCFR placeholder: {clean(_inline(x)) if x is not None else 'section added by a pending amendment'} Not yet in effect.]"
        return nd
    intro, paras = _split_paragraphs(lines)
    if len(paras) < 2:  # a lone "(a)" is more likely text than a paragraph structure
        intro, paras = lines, []
    nd["text"] = "\n".join(intro).strip()
    for letter, pl in paras:
        pid = f"{sid}.{letter}"
        k = 2
        while pid in used:
            pid, k = f"{sid}.{letter}-{k}", k + 1
        used.add(pid)
        label = "(" + letter.replace("-", ")-(") + ")"
        nd["children"].append(node(pid, "paragraph", num=label, text="\n".join(pl).strip()))
    return nd


def _appendix(div, used: set[str]) -> dict:
    n = div.get("N") or ""
    head = clean(_inline(div.find("HEAD"))) if div.find("HEAD") is not None else n
    num, _, heading = head.partition("—")
    m = re.match(r"^(Appendix|Supplement)\s+([A-Z0-9]+)", n or num, re.I)
    base = (("app-" if m.group(1).lower() == "appendix" else "supp-") + m.group(2).lower()) if m else f"app-{slug(n)}"
    aid, k = base, 2
    while aid in used:
        aid, k = f"{base}-{k}", k + 1
    used.add(aid)
    nd = node(aid, "annex", num=num.strip() or n, heading=heading.strip())
    cur = None
    intro: list[str] = []
    for ch in div:
        if ch.tag in SKIP or ch.tag == "HEAD":
            continue
        h = clean(_inline(ch)).replace("\n", " ") if ch.tag in ("HD1", "HD2") else ""
        if ch.tag == "HD1" or (ch.tag == "HD2" and re.match(r"^(?:Section|§)\s*\d", h)):
            mm = re.match(r"^(?:Section|§)\s*(\d+\.\d+[a-z]?)", h)
            key = slug(mm.group(1)) if mm else f"h-{len(nd['children']) + 1}"
            pid, k = f"{aid}.{key}", 2
            while pid in used:
                pid, k = f"{aid}.{key}-{k}", k + 1
            used.add(pid)
            cur = node(pid, "paragraph", num=h, text="")
            nd["children"].append(cur)
            continue
        lines: list[str] = []
        _lines(_wrap(ch), lines)
        if lines:
            if cur is not None:
                cur["text"] = (cur["text"] + "\n" + "\n".join(lines)).strip()
            else:
                intro += lines
    nd["text"] = "\n".join(intro).strip()
    return nd


def _wrap(e):
    w = ET.Element("W")
    w.append(e)
    return w


def fetch_parse(m: dict):
    title = str(m["cfr_title"])
    part = str(m["part"])
    titles = json.loads(get(f"{API}/titles.json"))
    t = next(x for x in titles["titles"] if str(x["number"]) == title)
    date = t["latest_issue_date"]
    q = f"part={part}" + (f"&section={m['section']}" if m.get("section") else "")
    url = f"{API}/full/{date}/title-{title}.xml?{q}"
    raw = get(url)
    root = ET.fromstring(raw)
    doc = node("root", "act", heading=m["title"])
    used: set[str] = set()

    def head_of(e):
        h = e.find("HEAD")
        return clean(_inline(h)).replace("\n", " ") if h is not None else ""

    def walk(e, parent):
        for ch in e:
            tp = ch.get("TYPE")
            if ch.tag == "DIV8" or tp == "SECTION":
                parent["children"].append(_section(ch, title, used))
            elif tp == "APPENDIX":
                parent["children"].append(_appendix(ch, used))
            elif tp in ("SUBPART", "SUBJGRP"):
                h = head_of(ch)
                num, _, heading = h.partition("—")
                if tp == "SUBPART":
                    cid = f"subpart-{slug(ch.get('N') or num)}"
                    nd = node(cid, "division", num=num.strip(), heading=heading.strip())
                else:
                    cid = f"{parent['id']}.h-{slug(h)[:40]}" if parent["type"] != "act" else f"h-{slug(h)[:40]}"
                    nd = node(cid, "heading", heading=h)
                k, base = 2, cid
                while nd["id"] in used:
                    nd["id"], k = f"{base}-{k}", k + 1
                used.add(nd["id"])
                parent["children"].append(nd)
                walk(ch, nd)
            elif tp == "PART":
                walk(ch, parent)
            elif ch.tag in ("AUTH", "SOURCE"):
                lines: list[str] = []
                _lines(ch, lines)
                parent["text"] = (parent["text"] + "\n" + " ".join(lines)).strip()

    walk(_wrap(root), doc)
    # Amendments published in the Federal Register but not yet in effect: eCFR links them (XREF)
    # from the affected sections; the text above is the version currently in force.
    effects = []
    for div in root.iter():
        if div.tag.startswith("DIV"):
            for x in div.findall("XREF"):
                effects.append({"Type": "pending amendment", "AffectedProvisions": f"{title} CFR {div.get('N')}",
                                "Comments": clean(_inline(x))})
    path = f"title-{title}/part-{part}" + (f"/section-{m['section']}" if m.get("section") else "")
    src = {"url": f"https://www.ecfr.gov/current/{path}",
           "fetched_from": url,
           "version": f"eCFR as of {date} (latest issue date of title {title}; up to date as of {t.get('up_to_date_as_of', date)})",
           "licence": LICENCE,
           "citation": f"{title} CFR " + (m["section"] if m.get("section") else f"part {part}"),
           "format": "eCFR XML; source citations (CITA) and editorial notes omitted"}
    if effects:
        src["pending_amendments"] = sorted({e["Comments"] for e in effects})
    return doc, src, raw, effects
