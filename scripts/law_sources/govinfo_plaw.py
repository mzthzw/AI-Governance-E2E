"""US public laws as enacted, from GPO govinfo (www.govinfo.gov), USLM XML.

Manifest keys:
  congress    e.g. 119
  law         public law number, e.g. 12  (Pub. L. 119-12)

Use for Acts whose provisions are not codified as a contiguous range of the US Code (for
example standalone sections and statutory notes). The text is the law as enacted: later
amendments, if any, are not applied.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from law_import import clean, fetch, node, slug
from law_sources.us_code import _flow, _inline, local, uslm_section

LICENCE = ("Public domain (17 U.S.C. 105): a work of the US Government, published by the US Government "
           "Publishing Office on govinfo. The enrolled public law as published in the Statutes at Large is "
           "legal evidence of the law.")


def fetch_parse(m: dict):
    c, n = int(m["congress"]), int(m["law"])
    pkg = f"PLAW-{c}publ{n}"
    url = f"https://www.govinfo.gov/content/pkg/{pkg}/uslm/{pkg}.xml"
    raw = fetch(url)
    root = ET.fromstring(raw)
    main = root.find("{*}main")
    doc = node("root", "act", heading=m["title"])
    used: set[str] = set()
    intro: list[str] = []
    for ch in main:
        t = local(ch.tag)
        if t == "longTitle":
            for x in ch:
                if local(x.tag) in ("docTitle", "officialTitle"):
                    intro.append(clean(_inline(x)))
        elif t == "enactingFormula":
            intro.append(clean(_inline(ch)))
        elif t == "section":
            num_el = ch.find("{*}num")
            val = (num_el.get("value") if num_el is not None else "") or str(len(doc["children"]) + 1)
            sid = f"s-{slug(val)}"
            used.add(sid)
            nd = uslm_section(ch, sid, f"Sec. {val}", used)
            nd["heading"] = nd["heading"].capitalize() if nd["heading"].isupper() else nd["heading"]
            doc["children"].append(nd)
        elif t in ("title", "division", "subtitle"):
            raise RuntimeError(f"{pkg}: structural <{t}> not supported yet")
    doc["text"] = "\n".join(x for x in intro if x)
    approved = root.find(".//{*}approvedDate")
    stat = [x.text for x in root.iter() if local(x.tag) == "citableAs"]
    src = {"url": f"https://www.govinfo.gov/app/details/{pkg}",
           "fetched_from": url,
           "version": f"as enacted ({', '.join(s for s in stat if s)}; approved {approved.text if approved is not None else 'n/a'}); later amendments not applied",
           "licence": LICENCE,
           "format": "USLM XML (GPO); marginal notes and page markers omitted"}
    return doc, src, raw, []
