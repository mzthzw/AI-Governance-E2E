"""Utah State Legislature (le.utah.gov): Utah Code chapters as published in XML by the Office
of Legislative Research and General Counsel.

Manifest keys:
  chapters  list of chapter numbers, e.g. ["13-72", "13-77"]

For each chapter the current version is read from the chapter page
(https://le.utah.gov/xcode/Title13/Chapter72/13-72.html, variable versionDefault) and its XML
is fetched. Tree: chapter containers ("Chapter 13-72"), parts, sections ("Utah Code
§ 13-72-101"); each section's top-level subsections are paragraphs ("(1)"), deeper
subsections stay inline in their parent's text ("(a) ..."), and the section's history note
is a last paragraph "History". A chapter's effective date and any sunset (repealer section and
date) are recorded in the chapter container's text.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from law_import import clean, fetch, node, slug
from law_sources.us_states_util import NO_COPYRIGHT

BASE = "https://le.utah.gov/xcode"


def _chapter_dir(ch: str) -> tuple[str, str]:
    title, chap = ch.split("-", 1)
    m = re.fullmatch(r"(\d+)([a-z]*)", chap)
    return f"Title{title}", f"Chapter{m.group(1)}{m.group(2).upper()}"


def _text(el, skip=("subsection", "histories", "catchline")) -> str:
    """Text of el without the listed child elements (tails are kept)."""
    out = [el.text or ""]
    for c in el:
        if c.tag not in skip:
            out.append(_text(c, skip))
        if c.tag == "tab":
            out.append(" ")
        out.append(c.tail or "")
    return "".join(out)


def _enum(sub, parent_num: str) -> str:
    n = sub.get("number", "")
    return n[len(parent_num):] if n.startswith(parent_num) else n


def _flat(sub, parent_num: str, depth: int = 0) -> list[str]:
    """One line per nested subsection: '(a) text'."""
    lines = [f"{_enum(sub, parent_num)} {clean(_text(sub))}".strip()]
    for c in sub.findall("subsection"):
        lines += _flat(c, sub.get("number", ""), depth + 1)
    return lines


def _section(sec, used: set) -> dict:
    num = sec.get("number")
    head = clean(_text(sec.find("catchline"), skip=())) if sec.find("catchline") is not None else ""
    n = node(f"s-{num}", "section", num=f"Utah Code § {num}", heading=head.rstrip("."))
    n["text"] = clean(_text(sec))
    for sub in sec.findall("subsection"):
        e = _enum(sub, num)
        nid = f"s-{num}.{slug(e.strip('()')) or 'x'}"
        assert nid not in used, nid
        used.add(nid)
        lines = _flat(sub, num)
        lines[0] = lines[0][len(e):].strip()
        n["children"].append(node(nid, "paragraph", num=e, text=clean("\n".join(lines))))
    hist = sec.find("histories")
    if hist is not None:
        h = "; ".join(clean(_text(x, skip=())) for x in hist.findall("history"))
        n["children"].append(node(f"s-{num}.history", "paragraph", num="History", text=h))
    return n


def fetch_parse(m: dict):
    doc = node("root", "act", heading=m["title"])
    used: set[str] = set()
    raws, versions, urls = [], [], []
    for ch in m["chapters"]:
        tdir, cdir = _chapter_dir(ch)
        page_url = f"{BASE}/{tdir}/{cdir}/{ch}.html"
        page = fetch(page_url).decode("utf-8", "replace")
        ver = re.search(r'versionDefault="([^"]+)"', page).group(1)
        xml_url = f"{BASE}/{tdir}/{cdir}/{ver}.xml"
        raw = fetch(xml_url)
        raws.append(raw)
        urls.append(xml_url)
        root = ET.fromstring(raw)
        eff = root.findtext("effdate") or ""
        sun = root.find("sunset")
        info = [f"Chapter effective {eff}." if eff else ""]
        if sun is not None:
            info.append(f"Repealed on {sun.get('repdate')} by Section {sun.get('repsec')} (sunset).")
        c = node(f"chap-{ch}", "chapter", num=f"Chapter {ch}",
                 heading=clean(root.findtext("catchline") or ""), text=clean(" ".join(i for i in info if i)))
        doc["children"].append(c)
        for part in root.findall("part"):
            pn = part.get("number")
            p = node(f"part-{pn}", "part", num=f"Part {pn.rsplit('-', 1)[1]}",
                     heading=clean(part.findtext("catchline") or ""))
            c["children"].append(p)
            for sec in part.findall("section"):
                p["children"].append(_section(sec, used))
        for sec in root.findall("section"):
            c["children"].append(_section(sec, used))
        versions.append(f"Chapter {ch} version {ver}")
    src = {
        "url": f"{BASE}/{_chapter_dir(m['chapters'][0])[0]}/{_chapter_dir(m['chapters'][0])[1]}/{m['chapters'][0]}.html",
        "fetched_from": " ; ".join(urls),
        "version": "Utah Code, current versions as published by the Utah Legislature: " + "; ".join(versions),
        "licence": "Utah State Legislature website; no reuse licence is stated for the Utah Code text. " + NO_COPYRIGHT,
    }
    return doc, src, b"\n".join(raws), []
