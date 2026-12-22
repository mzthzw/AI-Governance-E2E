"""New York State Legislature, Legislative Retrieval System (public.leginfo.state.ny.us):
the consolidated laws of New York, current text.

The public LRS front end serves the laws over plain HTTP through a form POST to
lawssrch.cgi (QLAWDATA "@SL<LAW>0A<article>" lists an article; "$$<LAW><sec>$$@TX<LAW>0<sec>"
returns one section). nysenate.gov and its OpenLegislation API need an API key and are not used.

Manifest keys:
  law    the LRS law code, e.g. GBS (General Business Law)
  items  list of {article: "44-B"} or {section: "349-a"}

Tree: article containers ("Article 44-B", with the publisher's effective date in the text)
holding sections ("GBL § 1420"); a section's numbered subdivisions ("1.") are paragraphs,
deeper levels stay inline; the publisher's "* NB ..." notes become a last paragraph "Note".
"""
from __future__ import annotations

import html
import re
import urllib.parse
import urllib.request

from law_import import UA, clean, node, slug
from law_sources.us_states_util import NO_COPYRIGHT, split_subsections

URL = "http://public.leginfo.state.ny.us/lawssrch.cgi?NVLWO:"
CITE = {"GBS": "GBL"}


def _post(q: str) -> bytes:
    body = urllib.parse.urlencode({"QLAWDATA": q, "hwebpage": "LAWS", "LIST": "LAW", "FRMT": "",
                                   "FRMDLINKS": ""}).encode()
    req = urllib.request.Request(URL, data=body, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def _index(law: str, art: str):
    s = _post(f"@SL{law}0A{art.upper()}").decode("latin-1")
    rows = re.findall(r'<td id="(\$\$[^"]+)"[^>]*>\s*([^<]*?)\s*</td><td[^>]*>\s*([^<]*?)\s*</td>'
                      r'(?:</tr>\s*<tr><td colspan="3"><strong[^>]*>Effective Date: ([0-9/]+))?', s)
    asof = re.search(r"current\s+through\s+(\d{4})\s+Chapters\s+([\d-]+)", re.sub(r"<[^>]+>", " ", s))
    return rows, (f"{asof.group(1)} chapters {asof.group(2)}" if asof else ""), s.encode("latin-1")


def _section(law: str, sec: str, heading: str, used: set):
    q = f"$${law}{sec.upper()}$$@TX{law}0{sec.upper()}"
    raw = _post(q)
    s = raw.decode("latin-1")
    pre = re.search(r"<PRE[^>]*>(.*?)</pre>", s, re.S | re.I).group(1)
    pre = html.unescape(pre)
    paras: list[str] = []
    notes: list[str] = []
    for l in pre.splitlines():
        if not l.strip():
            continue
        st = l.strip()
        if st.startswith("* NB") or st.startswith("*NB"):
            notes.append(st.lstrip("* ").strip())
            continue
        if l.startswith("    ") or not paras:
            paras.append(st)
        else:
            paras[-1] = paras[-1] + " " + st
    paras = [re.sub(r"\s+", " ", p) for p in paras]
    first = re.sub(r"^\*\s*", "", paras[0])
    m = re.match(r"^§\s*" + re.escape(sec) + r"\.\s*", first, re.I)
    assert m, first[:80]
    first = first[m.end():]
    h = re.sub(r"\s+", " ", heading).strip()
    assert first.startswith(h), (first[:80], h)
    paras[0] = first[len(h):].strip()
    sid = f"s-{slug(sec)}"
    n = node(sid, "section", num=f"{CITE.get(law, law)} § {sec}", heading=h.rstrip("."))
    n["text"], n["children"] = split_subsections(paras, "dot-digit", sid, used=used)
    if notes:
        n["children"].append(node(f"{sid}.note", "paragraph", num="Note", text=clean("\n".join(notes))))
    return n, raw


def fetch_parse(m: dict):
    law = m["law"]
    doc = node("root", "act", heading=m["title"])
    used: set[str] = set()
    raws: list[bytes] = []
    asof = ""
    for it in m["items"]:
        if "article" in it:
            rows, asof, raw = _index(law, it["article"])
            raws.append(raw)
            art = None
            for rid, num, head, eff in rows:
                head = html.unescape(head)
                if num.lower().startswith("article"):
                    a = num.split(None, 1)[1]
                    art = node(f"art-{slug(a)}", "division", num=f"Article {a}", heading=head.title(),
                               text=f"Effective date (publisher): {eff}." if eff else "")
                    doc["children"].append(art)
                    continue
                sec = num.strip()
                n, raw = _section(law, sec, head, used)
                raws.append(raw)
                art["children"].append(n)
        else:
            sec = it["section"]
            n, raw = _section(law, sec, it["heading"], used)
            raws.append(raw)
            doc["children"].append(n)
    src = {
        "url": "http://public.leginfo.state.ny.us/lawssrch.cgi?NVLWO:",
        "fetched_from": URL + " (form POST per section; " + ", ".join(
            f"article {i['article']}" if "article" in i else f"section {i['section']}" for i in m["items"]) + f", {law})",
        "version": f"Consolidated Laws of New York, {law}, current text as published by the NY Legislative Retrieval System" + (f" (database current through {asof})" if asof else ""),
        "licence": "New York State Legislature, Legislative Bill Drafting Commission (LRS); no reuse licence is stated. " + NO_COPYRIGHT,
    }
    return doc, src, b"\n".join(raws), []
