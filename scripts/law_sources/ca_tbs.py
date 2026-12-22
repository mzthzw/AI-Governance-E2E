"""Canada, Treasury Board of Canada Secretariat policy suite (tbs-sct.canada.ca).

Manifest keys:
  doc_id   the policy instrument id, e.g. 32592 (Directive on Automated Decision-Making)

Fetches the instrument's XML export (doc-eng.aspx?id=<id>&section=xml). Structure produced:

  chapter "6"            -> chapter    (chap-6, num "6.")
  chapter "6.1"          -> subchapter (chap-6.1, num "6.1")
  section/header/h4      -> heading    (chap-6.2.h-providing-notice-before-decisions)
  top-level clause "6.1.1" -> section  (cl-6.1.1, num "6.1.1"): the unit
  nested clause "6.2.2.1"  -> paragraph (cl-6.2.2.1)
  appendix A, B, C       -> annex      (app-a, num "Appendix A")

A Treasury Board directive is a policy instrument, not legislation: it binds the federal
institutions it applies to (its section 8) as a condition of their management by the
Treasury Board, not private organisations.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from law_import import clean, fetch, node, slug

LICENCE = ("© His Majesty the King in right of Canada, represented by the President of the Treasury Board. "
           "Canada.ca terms and conditions: unless otherwise specified, the materials may be reproduced in whole or in part "
           "for non-commercial purposes, in any format, without charge or further permission, provided due diligence is "
           "exercised to ensure accuracy, the complete title and author are indicated, and the reproduction is indicated to "
           "be a copy of the version available at the source URL; commercial redistribution requires prior written permission.")

BLOCK = {"p", "li", "dt", "dd", "tr", "h4", "h5", "div"}


def inline(e) -> str:
    out: list[str] = []

    def rec(x, top=False):
        if x.tag == "clauses" and not top:
            out.append(x.tail or "")
            return
        if x.tag == "br":
            out.append("\n")
        out.append(x.text or "")
        for c in x:
            rec(c)
        if not top:
            out.append(x.tail or "")
    rec(e, True)
    return clean("".join(out))


def block_lines(e, out: list[str], indent: str = "") -> None:
    """Render lists, definition lists, tables and paragraphs."""
    t = e.tag
    if t in ("clauses", "clause", "chapter", "section", "header", "h4"):
        return
    if t == "table":
        for tr in e.iter("tr"):
            cells = []
            for td in tr:
                if td.tag not in ("td", "th"):
                    continue
                parts: list[str] = []
                own = clean((td.text or ""))
                if own:
                    parts.append(own)
                for c in td:
                    if c.tag in ("ul", "ol"):
                        for li in c.iter("li"):
                            parts.append("- " + inline(li))
                    else:
                        parts.append(inline(c))
                    if c.tail and c.tail.strip():
                        parts.append(clean(c.tail))
                cells.append(clean(" ".join(p for p in parts if p)))
            if any(cells):
                out.append(indent + " | ".join(cells))
        return
    if t in ("ul", "ol"):
        for li in e:
            if li.tag == "li":
                sub = [x for x in (li.text or "",) if x.strip()]
                txt = inline(li)
                out.append(f"{indent}- {txt}")
        return
    if t == "dl":
        term = ""
        for c in e:
            if c.tag == "dt":
                term = inline(c)
            elif c.tag == "dd":
                out.append(f"{indent}{term}: {inline(c)}" if term else indent + inline(c))
                term = ""
        return
    if t in BLOCK:
        s = inline(e)
        if s:
            out.append(indent + s)
        return
    for c in e:
        block_lines(c, out, indent)


def clause_text(cl) -> str:
    """A clause's own text: its leading text and inline/list content, not its nested clauses."""
    parts: list[str] = []
    lead: list[str] = [cl.text or ""]
    for c in cl:
        if c.tag == "clauses":
            break
        if c.tag in ("ul", "ol", "dl", "table", "p"):
            break
        lead.append(ET.tostring(c, encoding="unicode", method="text"))
    parts.append(clean("".join(lead)))
    for c in cl:
        if c.tag in ("ul", "ol", "dl", "table", "p"):
            ls: list[str] = []
            block_lines(c, ls)
            parts.extend(ls)
            if c.tail and c.tail.strip():
                parts.append(clean(c.tail))
    return clean("\n".join(p for p in parts if p))


def add_clauses(clauses_el, parent: dict, unit: dict | None, used: set[str]) -> None:
    for cl in clauses_el:
        if cl.tag != "clause":
            continue
        a = cl.get("anchor") or ""
        nid = f"cl-{a}" if a else f"{parent['id']}.cl-x"
        while nid in used:
            nid += "-2"
        used.add(nid)
        nd = node(nid, "section" if unit is None else "paragraph", num=a, text=clause_text(cl))
        parent["children"].append(nd)
        sub = cl.find("clauses")
        if sub is not None:
            add_clauses(sub, nd, unit or nd, used)


def add_chapter(ch, parent: dict, used: set[str]) -> None:
    a = ch.get("anchor") or ""
    title = ch.get("title") or ""
    depth = a.count(".")
    nid = f"chap-{a}"
    used.add(nid)
    nd = node(nid, "chapter" if depth == 0 else "subchapter", num=f"{a}." if depth == 0 else a, heading=title)
    parent["children"].append(nd)
    intro: list[str] = []
    for c in ch:
        if c.tag == "clauses":
            add_clauses(c, nd, None, used)
        elif c.tag == "chapter":
            add_chapter(c, nd, used)
        elif c.tag == "section":
            hd = c.find("header")
            h4 = hd.find("h4") if hd is not None else None
            htitle = inline(h4) if h4 is not None else ""
            hid = f"{nid}.h-{slug(htitle)[:40] or 'x'}"
            while hid in used:
                hid += "-2"
            used.add(hid)
            hn = node(hid, "heading", heading=htitle)
            nd["children"].append(hn)
            for x in (hd if hd is not None else c):
                if x.tag == "clause":
                    wrapper = ET.Element("clauses")
                    wrapper.append(x)
                    add_clauses(wrapper, hn, None, used)
                elif x.tag == "clauses":
                    add_clauses(x, hn, None, used)
            for x in c:
                if x.tag == "clauses":
                    add_clauses(x, hn, None, used)
        else:
            block_lines(c, intro)
    nd["text"] = clean("\n".join(intro))


def fetch_parse(m: dict):
    did = m["doc_id"]
    url = f"https://www.tbs-sct.canada.ca/pol/doc-eng.aspx?id={did}&section=xml"
    raw = fetch(url)
    root = ET.fromstring(raw)
    doc = node("root", "act", heading=root.get("title") or m["title"])
    used: set[str] = {"root"}
    chs = root.find("chapters")
    for ch in chs if chs is not None else []:
        if ch.tag == "chapter":
            add_chapter(ch, doc, used)
    apps = root.find("appendices")
    for ap in apps if apps is not None else []:
        if ap.tag != "appendix":
            continue
        a = (ap.get("anchor") or "").lower()
        title = ap.get("title") or ""
        head = re.sub(r"^Appendix\s+\w+\s*[-–—]\s*", "", title)
        nd = node(f"app-{a}", "annex", num=f"Appendix {a.upper()}", heading=head)
        ls: list[str] = []
        for c in ap:
            block_lines(c, ls)
        nd["text"] = clean("\n".join(ls))
        doc["children"].append(nd)
    # "Date modified" and version come from the HTML page; the XML carries a versionID.
    version = f"versionID {root.get('versionID')}" if root.get("versionID") else "as published"
    try:
        page = fetch(f"https://www.tbs-sct.canada.ca/pol/doc-eng.aspx?id={did}").decode("utf-8", "replace")
        mm = re.search(r"Date modified:\s*(\d{4}-\d{2}-\d{2})", page)
        if mm:
            version = f"current version, date modified {mm.group(1)} ({version})"
    except Exception:  # noqa: BLE001
        pass
    src = {"url": f"https://www.tbs-sct.canada.ca/pol/doc-eng.aspx?id={did}", "fetched_from": url, "licence": LICENCE,
           "version": version, "form": "Treasury Board policy instrument (directive), not legislation"}
    return doc, src, raw, []
