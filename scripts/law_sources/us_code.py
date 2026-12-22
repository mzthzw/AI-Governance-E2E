"""United States Code from the Office of the Law Revision Counsel (uscode.house.gov).

Manifest keys:
  usc_title   the Code title number, e.g. 15
  sections    a list of [first, last] section numbers; each range is taken in document order
              from section <first> through section <last> inclusive, e.g. [["1681", "1681x"]]

The current release point is read from https://uscode.house.gov/download.html and the
title's USLM XML (xml_usc<NN>@<release>.zip) is downloaded from it. Editorial and statutory
notes, source credits and tables of contents are not part of the imported text.

Also exports the USLM helpers used by other US modules (govinfo_plaw): uslm_lines, uslm_section.
"""
from __future__ import annotations

import io
import re
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile

from law_import import clean, fetch, node, slug

LICENCE = ("Public domain (17 U.S.C. 105): a work of the US Government, published by the Office of the Law "
           "Revision Counsel of the US House of Representatives. Only titles enacted as positive law are legal "
           "evidence of the law; for other titles the Statutes at Large are authoritative.")
BASE = "https://uscode.house.gov/"

LEVELS = {"subsection", "paragraph", "subparagraph", "clause", "subclause", "item", "subitem", "subsubitem", "level", "section"}
SKIP = {"notes", "note", "sourceCredit", "sidenote", "page", "footnote", "toc", "meta", "editorialNote"}
INLINE_BLOCKS = {"p", "quotedContent", "table", "layout", "toc", "proviso"} | LEVELS

_cache: dict[str, bytes] = {}


def local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _skip(e) -> bool:
    return local(e.tag) in SKIP or "footnoteRef" in (e.get("class") or "")


def _inline(e) -> str:
    """Inline text of an element, without skipped children (notes, page markers, sidenotes, footnote markers)."""
    if _skip(e):
        return ""
    out = [e.text or ""]
    for ch in e:
        if not _skip(ch):
            out.append(_inline(ch))
        out.append(ch.tail or "")
    return "".join(out).replace("\u00ad", "")


def _has_block(e) -> bool:
    return any(local(c.tag) in INLINE_BLOCKS for c in e.iter() if c is not e)


def _flow(e, out: list[str], indent: str) -> None:
    """Render a text container (content, chapeau, continuation, p, quotedContent) that may hold blocks."""
    buf = [e.text or ""]

    def flush():
        t = clean("".join(buf)).replace("\n", " ")
        if t:
            out.append(indent + t)
        buf.clear()

    for ch in e:
        t = local(ch.tag)
        if t in SKIP:
            pass
        elif t in LEVELS:
            flush()
            uslm_lines(ch, out, indent + ("    " if local(e.tag) == "quotedContent" else ""))
        elif t in ("p", "quotedContent", "proviso", "content", "chapeau", "continuation") and _has_block(ch) or t in ("p", "proviso"):
            flush()
            _flow(ch, out, indent)
        elif t in ("table", "layout", "toc"):
            flush()
            _table(ch, out, indent)
        else:
            buf.append(_inline(ch))
        buf.append(ch.tail or "")
    flush()


def _table(e, out: list[str], indent: str) -> None:
    for row in e.iter():
        if local(row.tag) in ("tr", "header", "tocItem"):
            cells = [clean(_inline(c)).replace("\n", " ") for c in row if local(c.tag) in ("td", "th", "column")]
            if any(cells):
                out.append(indent + " | ".join(c for c in cells))


def uslm_lines(e, out: list[str], indent: str = "", top: bool = False) -> None:
    """Render a USLM level element (subsection, paragraph, ...) with everything under it as lines.
    top: the element is a unit's own subdivision; its body is not indented under its label."""
    num = heading = ""
    inner = indent if top else indent + "    "
    first: list[str] = []
    rest: list[str] = []
    for ch in e:
        t = local(ch.tag)
        if t in SKIP:
            continue
        if t == "num":
            num = clean(_inline(ch))
        elif t == "heading":
            heading = clean(_inline(ch)).replace("\n", " ")
        elif t in ("chapeau", "content", "continuation", "p", "proviso", "text"):
            _flow(ch, rest, inner)
        elif t in LEVELS:
            uslm_lines(ch, rest, inner)
        elif t in ("table", "layout", "toc"):
            _table(ch, rest, inner)
        else:
            s = clean(_inline(ch))
            if s:
                rest.append(inner + s)
    head = " ".join(x for x in (num, heading) if x)
    # Put the first line of text on the label line unless the label carries a heading without
    # closing punctuation (then the heading stands on its own line).
    if rest and (not heading or heading.endswith(("—", "-", ".", ":"))):
        out.append(f"{indent}{head} {rest[0].strip()}".rstrip() if head else indent + rest[0].strip())
        out.extend(rest[1:])
    else:
        if head:
            out.append(indent + head)
        out.extend(rest)


def _strip_indent(lines: list[str]) -> list[str]:
    if not lines:
        return lines
    n = min(len(l) - len(l.lstrip(" ")) for l in lines if l.strip())
    return [l[n:] for l in lines]


def _ptext(lines: list[str]) -> str:
    # clean() would collapse the indentation; keep it, only trim each line's right side.
    return "\n".join(l.rstrip() for l in _strip_indent([l for l in lines if l.strip()])).strip("\n")


def uslm_section(sec, sid: str, num: str, used: set[str]) -> dict:
    """A section element as a unit node: own text (chapeau / content) plus one paragraph child per
    top-level subdivision (normally subsections), each with everything under it as text."""
    head = ""
    nd = node(sid, "section", num=num)
    intro: list[str] = []
    for ch in sec:
        t = local(ch.tag)
        if t in SKIP or t == "num":
            continue
        if t == "heading":
            head = clean(_inline(ch)).replace("\n", " ").strip().rstrip(".")
        elif t in LEVELS:
            pn = ch.find("{*}num")
            pnum = clean(_inline(pn)) if pn is not None else ""
            key = slug(pnum.strip("“”\"()").rstrip(".")) or "x"
            pid, n = f"{sid}.{key}", 2
            while pid in used:
                pid, n = f"{sid}.{key}-{n}", n + 1
            used.add(pid)
            lines: list[str] = []
            uslm_lines(ch, lines, top=True)
            body = _ptext(lines)
            if pnum and body.startswith(pnum):
                body = body[len(pnum):].lstrip()
            nd["children"].append(node(pid, "paragraph", num=pnum, text=body))
        elif t in ("table", "layout"):
            lines = []
            _table(ch, lines, "")
            (nd["children"][-1].__setitem__("text", nd["children"][-1]["text"] + "\n" + "\n".join(lines))
             if nd["children"] else intro.extend(lines))
        else:
            lines = []
            _flow(ch, lines, "")
            txt = _ptext(lines)
            if not txt:
                continue
            if nd["children"]:  # continuation text after subdivisions belongs to the last one
                nd["children"][-1]["text"] += "\n" + txt
            else:
                intro.append(txt)
    nd["heading"] = head
    nd["text"] = "\n".join(intro).strip()
    if not nd["children"]:
        _split_flat(sec, nd, used)
    return nd


def _split_flat(sec, nd: dict, used: set[str]) -> None:
    """Some sections are published as flat <p> lines without subsection markup. Split them at
    their top-level markers (a), (b), ...: the lines that start with the next expected letter and
    carry the same layout class as the (a) line (so a roman (i) is not mistaken for letter (i))."""
    content = [c for c in sec if local(c.tag) == "content"]
    ps = [p for c in content for p in c if local(p.tag) == "p"]
    if len(ps) < 2 or any(local(p.tag) in LEVELS for c in content for p in c.iter()):
        return
    lines = []
    for p in ps:
        m = re.search(r"indent(\d+)", p.get("class") or "")
        lines.append(("    " * int(m.group(1)) if m else "", clean(_inline(p)).replace("\n", " "), p.get("class") or ""))
    letters = "abcdefghijklmnopqrstuvwxyz"
    top_cls, nxt, intro, paras = None, 0, [], []
    for ind, txt, cls in lines:
        m = re.match(r"^\(([a-z])\)\s*", txt)
        if m and nxt < 26 and m.group(1) == letters[nxt] and (top_cls is None or cls == top_cls):
            top_cls = cls
            paras.append([m.group(1), [txt[m.end():]]])
            nxt += 1
        elif paras:
            paras[-1][1].append(ind + txt)
        else:
            intro.append(ind + txt)
    if len(paras) < 2:
        return
    nd["text"] = _ptext(intro)
    for letter, pl in paras:
        pid = f"{nd['id']}.{letter}"
        used.add(pid)
        nd["children"].append(node(pid, "paragraph", num=f"({letter})", text=pl[0] + ("\n" + _ptext(pl[1:]) if pl[1:] else "")))


# --------------------------------------------------------------------------- US Code

CONTAINERS = {"subtitle": "division", "chapter": "chapter", "subchapter": "subchapter", "part": "part", "subpart": "division", "division": "division"}
PREFIX = {"subtitle": "subt", "chapter": "ch", "subchapter": "subch", "part": "pt", "subpart": "subpt", "division": "div"}


def release_point() -> tuple[str, str]:
    """(release point, human label) of the current OLRC release, e.g. ('119-149', 'Public Law 119-149 (November 23, 2026)')."""
    html = fetch(BASE + "download.html").decode("utf-8", "replace")
    m = re.search(r"xml_usc\d+@([0-9a-z-]+)\.zip", html)
    if not m:
        raise RuntimeError("could not find the current release point on uscode.house.gov/download.html")
    lab = re.search(r"current through (Public Law [0-9-]+ \([^)]*\))", html, re.I)
    return m.group(1), lab.group(1) if lab else f"Public Law {m.group(1)}"


def title_xml(title: str, rp: str) -> tuple[bytes, str]:
    url = f"{BASE}download/releasepoints/us/pl/{rp.replace('-', '/')}/xml_usc{int(title):02d}@{rp}.zip"
    if url not in _cache:
        _cache[url] = fetch(url, timeout=600)
    z = zipfile.ZipFile(io.BytesIO(_cache[url]))
    name = next(n for n in z.namelist() if n.endswith(".xml"))
    return z.read(name), url


def fetch_parse(m: dict):
    title = str(m["usc_title"])
    rp, label = release_point()
    raw, url = title_xml(title, rp)
    root = ET.fromstring(raw)
    pub = next((local(e.tag) and (e.text or "") for e in root.iter() if local(e.tag) == "docPublicationName"), "")
    sec_re = re.compile(rf"^/us/usc/t{re.escape(title)}/s([0-9A-Za-z–-]+)$")

    # Every Code section in document order with its chain of containers below the title.
    found: list[tuple[list, object, str]] = []

    def walk(e, chain):
        for ch in e:
            t = local(ch.tag)
            if t in SKIP or t == "quotedContent":
                continue
            if t == "section":
                mm = sec_re.match(ch.get("identifier") or "")
                if mm:
                    found.append((chain, ch, mm.group(1).replace("–", "-")))
                continue
            walk(ch, chain + [ch] if t in CONTAINERS else chain)

    walk(root.find("{*}main"), [])
    order = [n for _c, _e, n in found]
    selected = []
    for first, last in m["sections"]:
        first, last = str(first), str(last)
        if first not in order or last not in order:
            raise RuntimeError(f"section {first if first not in order else last} not found in title {title}")
        selected += found[order.index(first): order.index(last) + 1]

    doc = node("root", "act", heading=m["title"])
    used: set[str] = set()
    made: dict[int, dict] = {}
    for chain, sec, num in selected:
        parent = doc
        for c in chain:
            t = local(c.tag)
            if t == "title":
                continue
            if id(c) not in made:
                cn = c.find("{*}num")
                ch_head = c.find("{*}heading")
                cnum = clean(_inline(cn)).rstrip("—-– ") if cn is not None else ""
                val = (cn.get("value") if cn is not None else "") or cnum.split()[-1]
                cid = f"{PREFIX[t]}-{slug(val)}"
                cid = cid if parent["type"] == "act" else f"{parent['id']}.{cid}"
                made[id(c)] = node(cid, CONTAINERS[t], num=cnum, heading=clean(_inline(ch_head)) if ch_head is not None else "")
                used.add(cid)
                parent["children"].append(made[id(c)])
            parent = made[id(c)]
        sid = f"s-{slug(num)}"
        used.add(sid)
        parent["children"].append(uslm_section(sec, sid, f"§ {num}", used))

    first_sec = m["sections"][0][0]
    src = {"url": f"{BASE}us/usc/t{title}/s{first_sec}/",
           "fetched_from": url,
           "version": f"US Code release point {rp}: current through {label}",
           "publication": pub,
           "licence": LICENCE,
           "citation": f"{title} U.S.C. " + ", ".join(f"{a}–{b}" if str(a) != str(b) else str(a) for a, b in m["sections"]),
           "format": "USLM XML; editorial and statutory notes, source credits and tables of contents omitted"}
    return doc, src, raw, []
