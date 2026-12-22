"""Colorado General Assembly (leg.colorado.gov): enacted bills as PDF ("Final Act" / "Signed Act").

Manifest keys:
  bill        e.g. SB26-189 (the bill page is https://leg.colorado.gov/bills/<bill>)
  file_id     the bill_files id of the act PDF (https://leg.colorado.gov/bill_files/<id>/download)
  signed      date the Governor signed (from the bill page history), for the version string
  session_law Session Laws chapter, e.g. "2026 Colo. Sess. Laws ch. 131"

The tree shows each bill SECTION. A section that enacts or amends the Colorado Revised
Statutes is a division holding the C.R.S. sections it sets out (type "section",
num "C.R.S. 6-1-1701"); the bill's own uncodified sections (appropriation, effective date,
safety clause) are sections numbered "<bill> § n". In the act, capital letters mark new
material; part 17 was repealed and reenacted, so all of its text is in capitals.
"""
from __future__ import annotations

import re

from law_import import clean, fetch, node, slug
from law_sources.us_states_util import NO_COPYRIGHT, pdftotext, split_subsections

CRS_HEAD = re.compile(r"^(\d+-\d+-\d+(?:\.\d+)?)\.\s+(.*)$")
BILL_SEC = re.compile(r"^SECTION (\d+)\.\s+(.*)$")


def _paragraphs(text: str) -> list[str]:
    lines = text.splitlines()
    cut = next((i for i, l in enumerate(lines) if re.match(r"^\s*_{10,}\s+_{10,}", l)), len(lines))
    lines = lines[:cut]
    out: list[list[str]] = []
    skip_note = False
    for l in lines:
        l = l.replace("\f", "")
        if re.match(r"^\s*PAGE \d+-(SENATE|HOUSE) BILL", l):
            continue
        if re.match(r"^\s*_{5,}\s*$", l):          # start of the "Capital letters ..." legend
            skip_note = True
            continue
        if skip_note:
            if re.search(r"the act\.\s*$", l):
                skip_note = False
            continue
        if not l.strip():
            continue
        indent = len(l) - len(l.lstrip(" "))
        if indent >= 4 or not out:
            out.append([l.strip()])
        else:
            out[-1].append(l.strip())
    paras = []
    for p in out:
        s = ""
        for x in p:
            s = (s + " " + x) if s else x
        paras.append(re.sub(r"\s+", " ", s).replace("( ", "(").replace(" )", ")"))
    return paras


def fetch_parse(m: dict):
    url = f"https://leg.colorado.gov/bill_files/{m['file_id']}/download"
    raw = fetch(url)
    paras = _paragraphs(pdftotext(raw))
    start = next(i for i, p in enumerate(paras) if p.startswith("Be it enacted"))
    paras = paras[start + 1:]
    label = m["bill"].replace("SB", "SB ").replace("HB", "HB ")
    doc = node("root", "act", heading=m["title"])
    used: set[str] = set()
    cur_bill = None      # current bill-section node
    cur_cont = None      # container to put C.R.S. sections in
    cur_unit = None      # current section node
    body: list[str] = []

    def flush():
        nonlocal body
        if cur_unit is not None:
            intro, kids = split_subsections(body, "paren-digit", cur_unit["id"], used=used)
            cur_unit["text"] = clean((cur_unit["text"] + "\n" + intro).strip())
            cur_unit["children"] = kids
        body = []

    i = 0
    while i < len(paras):
        p = paras[i]
        mb = BILL_SEC.match(p)
        if mb:
            flush()
            n, rest = mb.group(1), mb.group(2)
            codifies = rest.startswith("In Colorado Revised Statutes")
            if codifies:
                cur_bill = node(f"bill-s{n}", "division", num=f"Section {n}", text=rest)
                doc["children"].append(cur_bill)
                cur_cont, cur_unit = cur_bill, None
            else:
                hm = re.match(r"^([A-Z][^.]*(?: - [^.]*)?)\.\s+(.*)$", rest)
                head, txt = (hm.group(1), hm.group(2)) if hm else ("", rest)
                cur_unit = node(f"bill-s{n}", "section", num=f"{label} § {n}", heading=head)
                doc["children"].append(cur_unit)
                cur_bill = cur_cont = None
                body = [txt]
            i += 1
            continue
        mp = re.fullmatch(r"PART (\d+)", p)
        if mp and cur_bill is not None:
            flush()
            heads = []
            while i + 1 < len(paras) and paras[i + 1].isupper() and not CRS_HEAD.match(paras[i + 1]):
                heads.append(paras[i + 1])
                i += 1
            cur_cont = node(f"part-{mp.group(1)}", "part", num=f"Part {mp.group(1)}", heading=" ".join(heads).title())
            cur_bill["children"].append(cur_cont)
            cur_unit = None
            i += 1
            continue
        mc = CRS_HEAD.match(p)
        if mc and cur_cont is not None:
            flush()
            sec, head = mc.group(1), mc.group(2)
            cur_unit = node(f"s-{sec}", "section", num=f"C.R.S. {sec}", heading=head.rstrip("."))
            cur_cont["children"].append(cur_unit)
            i += 1
            continue
        body.append(p)
        i += 1
    flush()
    src = {
        "url": f"https://leg.colorado.gov/bills/{m['bill'].lower()}",
        "fetched_from": url,
        "version": f"enrolled act ({m['bill']}, Final Act PDF), signed by the Governor {m['signed']}; {m['session_law']}",
        "licence": "Colorado General Assembly (leg.colorado.gov); no reuse licence is stated by the publisher. " + NO_COPYRIGHT,
    }
    return doc, src, raw, []
