"""California Privacy Protection Agency (cppa.ca.gov): the consolidated CCPA regulations
(Cal. Code Regs., tit. 11, div. 6, ch. 1, §§ 7000 et seq.) as published by the Agency in PDF.

Manifest keys:
  pdf       path under https://cppa.ca.gov, e.g. /regulations/pdf/ccpa_statute_eff_20260101.pdf
  as_of     the effective date printed on the document, e.g. 2026-01-01

Tree: article containers (division, "Article 9") holding sections ("11 CCR § 7120"); each
section's top-level subsections are paragraphs and the "Note: Authority cited ..." line is a
last paragraph "Note".
"""
from __future__ import annotations

import re

from law_import import clean, fetch, node, slug
from law_sources.us_states_util import pdftotext, split_subsections

ENUM = re.compile(r"^\(([a-zA-Z0-9]{1,4})\)\s{2,}")


def fetch_parse(m: dict):
    url = "https://cppa.ca.gov" + m["pdf"]
    raw = fetch(url)
    lines = pdftotext(raw).splitlines()
    # body starts at the second "ARTICLE 1." (the first is in the table of contents)
    starts = [i for i, l in enumerate(lines) if re.match(r"^\s*ARTICLE 1\.\s", l)]
    lines = lines[starts[1]:]
    doc = node("root", "act", heading=m["title"])
    used: set[str] = set()
    art = None
    sec = None
    blocks: list[str] = []
    note = ""
    head_open = False

    def flush():
        nonlocal blocks, note
        if sec is not None:
            intro, kids = split_subsections(blocks, "paren-lower", sec["id"], used=used)
            sec["text"], sec["children"] = intro, kids
            if note:
                sec["children"].append(node(f"{sec['id']}.note", "paragraph", num="Note", text=note))
        blocks, note = [], ""

    for l in lines:
        s = l.replace("\f", "").rstrip()
        st = s.strip()
        if re.fullmatch(r"Page \d+ of \d+", st) or st == "CPPA":
            continue
        if not st:
            continue
        ma = re.match(r"^ARTICLE (\d+)\.\s+(.*)$", st)
        if ma:
            flush()
            sec = None
            art = node(f"art-{ma.group(1)}", "division", num=f"Article {ma.group(1)}", heading=ma.group(2).title())
            doc["children"].append(art)
            continue
        ms = re.match(r"^§ (\d+(?:\.\d+)?)\.\s+(.*)$", st)
        if ms and art is not None:
            flush()
            sec = node(f"s-{ms.group(1)}", "section", num=f"11 CCR § {ms.group(1)}", heading=ms.group(2))
            art["children"].append(sec)
            head_open = not ms.group(2).endswith(".")
            continue
        if sec is None:
            continue
        if head_open:
            sec["heading"] = sec["heading"] + " " + st
            head_open = not st.endswith(".")
            continue
        if st.startswith("Note:"):
            note = st[len("Note:"):].strip()
            blocks.append("\x00NOTE")
            continue
        if blocks and blocks[-1] == "\x00NOTE":
            note = note + " " + st
            continue
        if ENUM.match(st) or (s == st and re.match(r"^\([a-zA-Z0-9]{1,4}\)\s", st)) or not blocks:
            blocks.append(re.sub(r"^(\([a-zA-Z0-9]{1,4}\))\s+", r"\1 ", st))
        else:
            blocks[-1] = blocks[-1] + " " + st
    flush()

    def strip_marker(n):
        n["text"] = clean(n["text"].replace("\x00NOTE", ""))
        for c in n["children"]:
            strip_marker(c)
    strip_marker(doc)
    for n in doc["children"]:
        for s_ in n["children"]:
            s_["heading"] = s_["heading"].rstrip(".")
    src = {
        "url": "https://cppa.ca.gov/regulations/",
        "fetched_from": url,
        "version": f"consolidated CCPA regulations as published by the CPPA, effective {m['as_of']} (Cal. Code Regs., tit. 11, § 7000 et seq.)",
        "licence": "California Privacy Protection Agency publication; no reuse licence is stated on the document (see https://www.ca.gov/legal/conditions-of-use/ for State of California website terms). The official text is the California Code of Regulations.",
    }
    return doc, src, raw, []
