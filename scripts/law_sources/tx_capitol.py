"""Texas Legislature Online (capitol.texas.gov): enrolled bill text as HTML.

Manifest keys:
  session   e.g. 89R
  bill      e.g. HB149  (file tlodocs/<session>/billtext/html/<HB00149>F.htm, F = enrolled)
  signed    date the Governor signed (from the bill history page)

The enrolled text marks added language with underlining and deleted language with
[brackets and strike-through]. Deleted language is not law and is dropped; added language
is kept as plain text. Each bill SECTION that amends or adds code sections becomes a division
holding those code sections (subtitle / chapter / subchapter containers kept); the bill's
own sections (short title, transition, effective date) are sections "<bill> § n".
"""
from __future__ import annotations

import html
import re

from law_import import clean, fetch, node, slug
from law_sources.us_states_util import NO_COPYRIGHT, split_subsections

CODES = {"Business & Commerce Code": ("", "Bus. & Com. Code"), "Government Code": ("gov-", "Gov't Code")}
SEC = re.compile(r"^Sec\. (\d+\.\d+)\.\s+([A-Z0-9][A-Z0-9 ,;:'()&/-]*?)\.\s*(.*)$")
GROUP = re.compile(r"^(SUBTITLE|CHAPTER|SUBCHAPTER) ([A-Z0-9]+)\.\s+(.*)$")


def _lines(raw: bytes) -> list[str]:
    s = raw.decode("utf-8", "replace")
    out = []
    for r in re.findall(r"<tr>(.*?)</tr>", s, re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
        if not tds:
            continue
        t = re.sub(r"\[\s*<s>.*?</s>\s*\]", "", tds[-1], flags=re.S)   # deleted language
        t = re.sub(r"<s>.*?</s>", "", t, flags=re.S)
        t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
        out.append(t.rstrip())
    return out


def _paragraphs(lines: list[str]) -> list[str]:
    paras: list[str] = []
    for l in lines:
        if not l.strip():
            continue
        indent = len(l) - len(l.lstrip(" "))
        st = l.strip()
        if indent >= 2 or GROUP.match(st) or not paras or st.startswith("___") or st in ("AN ACT",):
            paras.append(st)
        else:
            paras[-1] = paras[-1] + " " + st
    return [re.sub(r"\s+", " ", p).replace(" .", ".").replace(" ,", ",").replace(" :", ":").replace(" ;", ";") for p in paras]


def fetch_parse(m: dict):
    num = re.match(r"([A-Z]+)(\d+)", m["bill"])
    fname = f"{num.group(1)}{int(num.group(2)):05d}F.htm"
    url = f"https://capitol.texas.gov/tlodocs/{m['session']}/billtext/html/{fname}"
    raw = fetch(url)
    paras = _paragraphs(_lines(raw))
    start = next(i for i, p in enumerate(paras) if p.startswith("BE IT ENACTED"))
    end = next(i for i, p in enumerate(paras) if p.startswith("____"))
    paras = paras[start + 1:end]
    label = f"{num.group(1)[0]}.{num.group(1)[1]}. {num.group(2)}"
    doc = node("root", "act", heading=m["title"])
    used: set[str] = set()
    st = {"bill": None, "stack": [], "unit": None, "body": [], "prefix": "", "cite": ""}

    def flush():
        u = st["unit"]
        if u is not None:
            intro, kids = split_subsections(st["body"], "paren-lower", u["id"], used=used)
            u["text"] = clean((u["text"] + "\n" + intro).strip())
            u["children"] = kids
        st["unit"], st["body"] = None, []

    def container():
        return st["stack"][-1] if st["stack"] else st["bill"]

    def new_unit(secnum: str, heading: str):
        nid = f"s-{st['prefix']}{secnum}"
        u = node(nid, "section", num=f"{st['cite']} § {secnum}", heading=heading)
        container()["children"].append(u)
        st["unit"] = u
        return u

    for p in paras:
        mb = re.match(r"^SECTION (\d+)\.\s+(.*)$", p)
        if mb:
            flush()
            n, rest = mb.group(1), mb.group(2)
            mc = re.match(r"^(?:Section|Title|Chapter|Subtitle) ([\d.]+)(\(([a-z0-9-]+)\))?, ([A-Za-z &]+ Code), is (?:amended|added)", rest)
            if mc and mc.group(4) in CODES:
                st["prefix"], st["cite"] = CODES[mc.group(4)][0], CODES[mc.group(4)][1]
                st["bill"] = node(f"bill-s{n}", "division", num=f"Section {n}", text=rest)
                doc["children"].append(st["bill"])
                st["stack"] = []
                if rest.startswith("Section"):
                    # the amended section is set out without its "Sec." line when only subsections change
                    st["pending"] = mc.group(1)
                else:
                    st["pending"] = None
                continue
            st["bill"], st["stack"], st["pending"] = None, [], None
            u = node(f"bill-s{n}", "section", num=f"{label} § {n}")
            doc["children"].append(u)
            st["unit"], st["body"] = u, [rest]
            continue
        mg = GROUP.match(p)
        if mg and st["bill"] is not None:
            flush()
            kind = {"SUBTITLE": "title", "CHAPTER": "chapter", "SUBCHAPTER": "subchapter"}[mg.group(1)]
            order = ["title", "chapter", "subchapter"]
            while st["stack"] and order.index(st["stack"][-1]["type"]) >= order.index(kind):
                st["stack"].pop()
            parent = container()
            pid = "" if parent["type"] == "division" else parent["id"] + "."
            nid = f"{pid}{ {'title': 'subtitle', 'chapter': 'chap', 'subchapter': 'subch'}[kind]}-{slug(mg.group(2))}"
            g = node(nid, kind, num=f"{mg.group(1).title()} {mg.group(2)}", heading=mg.group(3).title())
            parent["children"].append(g)
            st["stack"].append(g)
            continue
        ms = SEC.match(p)
        if ms and st["bill"] is not None:
            flush()
            st["pending"] = None
            new_unit(ms.group(1), ms.group(2).capitalize())
            st["body"] = [ms.group(3)] if ms.group(3) else []
            continue
        if st["bill"] is not None and st["unit"] is None and st.get("pending"):
            new_unit(st["pending"], "")
            st["pending"] = None
        st["body"].append(p)
    flush()
    src = {
        "url": f"https://capitol.texas.gov/BillLookup/History.aspx?LegSess={m['session']}&Bill={m['bill']}",
        "fetched_from": url,
        "version": f"enrolled bill ({m['session']} {label}), signed by the Governor {m['signed']}",
        "licence": "Texas Legislature Online (Texas Legislative Council); no reuse licence is stated by the publisher. " + NO_COPYRIGHT,
    }
    return doc, src, raw, []
