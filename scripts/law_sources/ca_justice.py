"""Canada, federal: Justice Laws Website consolidated Acts and regulations (XML).

Manifest keys:
  code   the consolidated number, e.g. "P-8.6" (Acts: /eng/XML/<code>.xml)

The XML is the official consolidation published by the Department of Justice under the
Legislation Revision and Consolidation Act. Structure produced:

  Heading level 1 with a "PART n" label  -> part      (part-1)
  other Heading                          -> heading   (part-1.h-remedies, ...)
  Section                                -> section   (s-7.3, num "s. 7.3")
  Subsection                             -> paragraph (s-7.3.ss-1, num "(1)"; "ss-" keeps s. 7(1) apart from s. 7.1)
  Paragraph / Subparagraph / Clause / Definition -> lines of the enclosing node's text
  Schedule                               -> schedule  (sch-1)
  Schedule 1 GroupHeading "4.x ..."      -> paragraph (sch-1.para-4.1, a unit)
  Schedule 1 clause "4.x.y"              -> paragraph (sch-1.para-4.1.1)

Editorial footnotes and amendment history notes (HistoricalNote) are left out. Amendments
the publisher lists as not yet in force (RelatedOrNotInForce) are returned as effects.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from law_import import clean, fetch, node, slug

LICENCE = ("Reproduced from the Justice Laws Website (laws-lois.justice.gc.ca), Department of Justice Canada. "
           "Reproduction is permitted without charge or request for permission under the Reproduction of Federal Law "
           "Order (SI/97-5), provided due diligence is exercised to ensure accuracy and the reproduction is not "
           "represented as an official version. The consolidated XML published on the Justice Laws Website is an official "
           "version under s. 31 of the Legislation Revision and Consolidation Act; this copy is not.")

SKIP = {"HistoricalNote", "Footnote", "FootnoteRef", "MarginalNote", "Label", "DefinedTermFr_skip"}
ITEMS = {"Paragraph", "Subparagraph", "Clause", "Subclause", "Definition", "Provision"}


def inline(e) -> str:
    out: list[str] = []

    def rec(x, top=False):
        if not top and x.tag in ("HistoricalNote", "Footnote", "FootnoteRef"):
            out.append(x.tail or "")
            return
        if x.tag == "BilingualItemFr":
            out.append(" / ")
        out.append(x.text or "")
        for c in x:
            rec(c)
        if not top:
            out.append(x.tail or "")
    rec(e, True)
    return clean("".join(out))


def lines(e, out: list[str], indent: str = "") -> None:
    """Render the content of e (not its Label/MarginalNote) into lines."""
    for c in e:
        t = c.tag
        if t in ("HistoricalNote", "Footnote", "FootnoteRef", "MarginalNote", "Label", "Subsection"):
            continue
        if t in ("Text", "ContinuedSectionSubsection", "ContinuedParagraph", "ContinuedSubparagraph",
                 "ContinuedClause", "ContinuedDefinition", "Repealed"):
            s = inline(c) if t in ("Text", "Repealed") else ""
            if t.startswith("Continued"):
                sub: list[str] = []
                lines(c, sub, indent)
                out.extend(sub)
                continue
            if s:
                out.append(indent + s)
        elif t in ITEMS:
            lab = c.find("Label")
            label = inline(lab) if lab is not None else ""
            sub = []
            lines(c, sub, "")
            sub = [x for x in sub if x.strip()]
            if sub:
                out.append(f"{indent}{label} {sub[0]}".rstrip() if label else indent + sub[0])
                out.extend(f"{indent}    {x}" for x in sub[1:])
            elif label:
                out.append(indent + label)
        elif t in ("TableGroup", "table"):
            for row in c.iter("row"):
                cells = [inline(en) for en in row.iter("entry")]
                if any(cells):
                    out.append(indent + " | ".join(cells))
        elif t == "Note":
            s = inline(c)
            if s:
                out.append(indent + s)
        else:
            lines(c, out, indent)


def label_of(e) -> str:
    lab = e.find("Label")
    return inline(lab) if lab is not None else ""


def section_node(sec, used: set[str]) -> dict:
    lab = label_of(sec)
    mn = sec.find("MarginalNote")
    head = inline(mn) if mn is not None else ""
    base = "s-" + slug(lab).replace("-to-", "-to-")
    if re.fullmatch(r"[\d.]+[A-Z]?", lab):
        base = "s-" + lab.lower()
    nid, n = base, 2
    while nid in used:
        nid, n = f"{base}-{n}", n + 1
    used.add(nid)
    nd = node(nid, "section", num=f"s. {lab}" if lab else "", heading=head)
    intro: list[str] = []
    tail: list[str] = []
    has_sub = sec.find("Subsection") is not None
    for c in sec:
        if has_sub and c.tag == "ContinuedSectionSubsection":
            lines(_wrap(c), tail)
        elif c.tag not in ("Subsection",):
            lines(_wrap(c), intro)
    nd["text"] = clean("\n".join(intro))
    for sub in sec.findall("Subsection"):
        sl = label_of(sub).strip("()")
        smn = sub.find("MarginalNote")
        pid = f"{nid}.ss-{sl if re.fullmatch(r'[\d.]+[a-z]?', sl) else slug(sl)}"
        while pid in used:
            pid += "-x"
        used.add(pid)
        ls: list[str] = []
        lines(sub, ls)
        nd["children"].append(node(pid, "paragraph", num=f"({sl})", heading=inline(smn) if smn is not None else "",
                                   text=clean("\n".join(ls))))
    if tail and nd["children"]:
        nd["children"][-1]["text"] = clean(nd["children"][-1]["text"] + "\n" + "\n".join(tail))
    return nd


def parse_body(body, doc: dict, used: set[str]) -> None:
    part = None
    l2 = None
    l3 = None
    for e in body:
        if e.tag == "Heading":
            lvl = int(e.get("level") or 1)
            lab = label_of(e)
            tt = e.find("TitleText")
            title = inline(tt) if tt is not None else ""
            if lvl == 1:
                m = re.match(r"PART\s+(\S+)", lab, re.I)
                if m:
                    part = node(f"part-{m.group(1).lower()}", "part", num=lab.title().replace("Part", "Part"), heading=title)
                    used.add(part["id"])
                else:
                    part = node(f"h-{slug(title)[:40]}", "heading", heading=title)
                    used.add(part["id"])
                doc["children"].append(part)
                l2 = l3 = None
            elif lvl == 2:
                parent = part or doc
                hid = f"{parent['id']}.h-{slug(lab + ' ' + title if lab else title)[:40]}" if parent is not doc else f"h-{slug(title)[:40]}"
                while hid in used:
                    hid += "-2"
                used.add(hid)
                l2 = node(hid, "heading", num=lab.title() if lab else "", heading=title)
                parent["children"].append(l2)
                l3 = None
            else:
                parent = l2 or part or doc
                hid = f"{parent['id']}.h-{slug(title)[:40]}"
                while hid in used:
                    hid += "-2"
                used.add(hid)
                l3 = node(hid, "heading", num=lab, heading=title)
                parent["children"].append(l3)
        elif e.tag == "Section":
            (l3 or l2 or part or doc)["children"].append(section_node(e, used))


def parse_schedule(sch, doc: dict, used: set[str]) -> None:
    fh = sch.find("ScheduleFormHeading")
    lab = label_of(fh) if fh is not None else "SCHEDULE"
    tt = fh.find("TitleText") if fh is not None else None
    orig = fh.find("OriginatingRef") if fh is not None else None
    m = re.search(r"(\d+)", lab)
    sid = f"sch-{m.group(1)}" if m else "sch"
    used.add(sid)
    if tt is None:
        tt = sch.find("TableGroup/table/title")
    snd = node(sid, "schedule", num=lab.title(), heading=inline(tt) if tt is not None else "",
               text=inline(orig) if orig is not None else "")
    doc["children"].append(snd)
    di = sch.find("DocumentInternal")
    if di is not None and di.find("GroupHeading") is not None:
        cur = None
        clause = None
        for c in di:
            if c.tag == "GroupHeading":
                t = inline(c.find("TitleText")) if c.find("TitleText") is not None else inline(c)
                mm = re.match(r"^(\d+(?:\.\d+)*)\s+(.*)$", t)
                num, head = (mm.group(1), mm.group(2)) if mm else ("", t)
                pid = f"{sid}.para-{num or slug(t)[:30]}"
                cur = node(pid, "paragraph", num=num, heading=head)
                used.add(pid)
                snd["children"].append(cur)
                clause = None
                continue
            target = cur if cur is not None else snd
            first = c.find("Text")
            bold = first.find("Emphasis") if first is not None else None
            ft = inline(first) if first is not None else ""
            if c.tag == "Provision" and bold is not None and re.fullmatch(r"\d+(?:\.\d+)+", ft or ""):
                ls: list[str] = []
                for x in c:
                    if x is first:
                        continue
                    if x.tag == "Provision":
                        sub: list[str] = []
                        _prov(x, sub, "")
                        ls.extend(sub)
                pid = f"{sid}.para-{ft}"
                clause = node(pid, "paragraph", num=ft, text=clean("\n".join(ls)))
                used.add(pid)
                target["children"].append(clause)
            else:
                ls = []
                _prov(c, ls, "")
                t = clean("\n".join(ls))
                if not t:
                    continue
                if clause is not None:
                    clause["text"] = clean(clause["text"] + "\n" + t)
                elif target is not None:
                    target["text"] = clean((target["text"] + "\n" + t) if target["text"] else t)
    else:
        ls = []
        for c in sch:
            if c.tag in ("ScheduleFormHeading", "HistoricalNote"):
                continue
            lines(c if c.tag != "TableGroup" else _wrap(c), ls)
        snd["text"] = clean("\n".join(x for x in [snd["text"]] + ls if x))


def _wrap(e):
    w = ET.Element("w")
    w.append(e)
    return w


def _prov(p, out: list[str], indent: str) -> None:
    lab = p.find("Label")
    label = inline(lab) if lab is not None else ""
    txt = p.find("Text")
    t = inline(txt) if txt is not None else ""
    if t or label:
        out.append(f"{indent}{label} {t}".strip() if label else indent + t)
    for c in p:
        if c.tag == "Provision":
            _prov(c, out, indent + ("    " if label else ""))
        elif c.tag == "Note":
            out.append(indent + inline(c))
        elif c.tag in ("TableGroup",):
            lines(_wrap(c), out, indent)


def fetch_parse(m: dict):
    code = m["code"]
    url = f"https://laws-lois.justice.gc.ca/eng/XML/{code}.xml"
    raw = fetch(url)
    root = ET.fromstring(raw)
    doc = node("root", "act", heading=m["title"])
    used: set[str] = {"root"}
    intro = root.find("Introduction")
    if intro is not None:
        ls: list[str] = []
        lines(intro, ls)
        doc["text"] = clean("\n".join(ls))
    parse_body(root.find("Body"), doc, used)
    for sch in root.findall("Schedule"):
        if sch.find(".//RelatedOrNotInForce") is not None:
            continue  # "Amendments not in force": returned as effects below, not part of the law in force
        parse_schedule(sch, doc, used)
    effects = []
    for r in root.iter("RelatedOrNotInForce"):
        heading = r.find("Heading")
        effects.append({"Type": "amendment not in force",
                        "AffectingProvisions": inline(heading.find("TitleText")) if heading is not None and heading.find("TitleText") is not None else "",
                        "Comments": clean(" ".join(r.itertext()))[:4000]})
    pit = root.get("{http://justice.gc.ca/lims}pit-date")
    cur = root.get("{http://justice.gc.ca/lims}current-date")
    last = root.get("{http://justice.gc.ca/lims}lastAmendedDate")
    src = {"url": f"https://laws-lois.justice.gc.ca/eng/acts/{code}/", "fetched_from": url, "licence": LICENCE,
           "version": f"consolidated, current to {cur}" + (f", point-in-time {pit}" if pit else "") + (f", last amended {last}" if last else ""),
           "not_in_force_amendments": len(effects)}
    return doc, src, raw, effects
