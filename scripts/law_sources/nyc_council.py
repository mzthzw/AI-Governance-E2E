"""New York City Council (legistar.council.nyc.gov): enacted local law text, as the certified
copy PDF attached to the legislation record in Legistar.

Manifest keys:
  file_id, guid   the Legistar attachment (View.ashx?M=F&ID=<file_id>&GUID=<guid>)
  matter          the Council matter, e.g. "Int. No. 1894-A of 2020"
  local_law       e.g. "Local Law No. 144 of 2021"

Tree: bill sections ("Section 1", "§ 2") at the top; the Administrative Code subchapter added
by Section 1 is a container holding the code sections ("NYC Admin. Code § 20-870"), whose
lettered subdivisions ("a.") are paragraphs; numbered paragraphs stay inline. The City Clerk's
and Corporation Counsel's certifications are a last top-level paragraph.
"""
from __future__ import annotations

import re

from law_import import clean, fetch, node, slug
from law_sources.us_states_util import NO_COPYRIGHT, pdftotext, split_subsections


def fetch_parse(m: dict):
    url = f"https://legistar.council.nyc.gov/View.ashx?M=F&ID={m['file_id']}&GUID={m['guid']}"
    raw = fetch(url)
    lines = pdftotext(raw).splitlines()
    paras: list[str] = []
    for l in lines:
        st = l.strip()
        if not st or re.fullmatch(r"\d{1,3}", st):
            continue
        if re.match(r"^ {3,}\S", l) or not paras or re.match(r"^(THE CITY OF NEW YORK, OFFICE|CERTIFICATION OF)", st):
            paras.append(st)
        else:
            paras[-1] += " " + st
    paras = [re.sub(r"\s+", " ", p) for p in paras]
    start = next(i for i, p in enumerate(paras) if p.startswith("Section 1."))
    doc = node("root", "act", heading=m["title"])
    preamble = " ".join(paras[:start])
    doc["text"] = clean(preamble)
    used: set[str] = set()
    cur_bill = None
    container = None
    sec = None
    blocks: list[str] = []
    cert: list[str] = []

    def flush():
        nonlocal blocks
        if sec is not None:
            sec["text"], sec["children"] = split_subsections(blocks, "dot-lower", sec["id"], used=used)
        blocks = []

    for p in paras[start:]:
        if cert or p.startswith("THE CITY OF NEW YORK, OFFICE OF THE CITY CLERK"):
            cert.append(p)
            continue
        mb = re.match(r"^(?:Section|§) (\d+)\.\s*(.*)$", p)
        if mb:
            flush()
            sec = None
            n = mb.group(1)
            cur_bill = node(f"bill-s{n}", "division" if n == "1" else "section",
                            num=("Section " if n == "1" else "§ ") + n, text=mb.group(2))
            doc["children"].append(cur_bill)
            continue
        mc = re.fullmatch(r"Subchapter (\d+)", p)
        if mc and cur_bill is not None:
            container = node(f"subch-{mc.group(1)}", "subchapter", num=f"Subchapter {mc.group(1)}")
            cur_bill["children"].append(container)
            continue
        if container is not None and not container["heading"] and not p.startswith("§"):
            container["heading"] = p
            continue
        ms = re.match(r"^§ (\d+-\d+) ([^.]+)\.\s*(.*)$", p)
        if ms and container is not None:
            flush()
            sec = node(f"s-{ms.group(1)}", "section", num=f"NYC Admin. Code § {ms.group(1)}", heading=ms.group(2))
            container["children"].append(sec)
            if ms.group(3):
                blocks.append(ms.group(3))
            continue
        if sec is not None:
            blocks.append(p)
        elif cur_bill is not None:
            cur_bill["text"] = clean(cur_bill["text"] + "\n" + p)
    flush()
    if cert:
        doc["children"].append(node("certification", "paragraph", num="Certification", text=clean("\n".join(cert))))
    src = {
        "url": f"https://legistar.council.nyc.gov/LegislationDetail.aspx?ID={m['matter_id']}&GUID={m['matter_guid']}",
        "fetched_from": url,
        "version": f"{m['local_law']} ({m['matter']}), certified copy as filed (City Clerk certification attached)",
        "licence": "New York City Council, Legistar legislative record; no reuse licence is stated. " + NO_COPYRIGHT,
    }
    return doc, src, raw, []
