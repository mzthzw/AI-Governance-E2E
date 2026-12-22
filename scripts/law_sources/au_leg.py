"""Federal Register of Legislation (Australia), https://www.legislation.gov.au.

Manifest keys:
  title_id   Register title id, e.g. C2004A03712 (Privacy Act 1988)
  as_made    true to import the Act as made (e.g. an amending Act) instead of the latest
             registered compilation
  schedule   optional schedule number: import only that schedule (e.g. "2" for the
             Australian Consumer Law, Schedule 2 to the Competition and Consumer Act 2010)

The latest registered compilation is found through the Register's public API
(https://api.prod.legislation.gov.au/v1/Versions, isLatest) and its Word (OOXML) files are
downloaded from the Register (all volumes). The text is parsed from the Office of
Parliamentary Counsel drafting styles (ActHead1-9, subsection, paragraph, ItemHead...).
Later versions that the Register lists but has not compiled yet (commenced or future
amendments not shown in the text) are returned as `effects`.

Licence: CC BY 4.0. Attribution wording required by the Register's terms of use for
changed content ("Based on content from ...").
"""
from __future__ import annotations

import io
import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile

from law_import import clean, fetch, node, slug

API = "https://api.prod.legislation.gov.au/v1"
SITE = "https://www.legislation.gov.au"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
LICENCE = ("Based on content from the Federal Register of Legislation at {date}. For the latest information on "
           "Australian Government law please go to https://www.legislation.gov.au. Licensed under Creative Commons "
           "Attribution 4.0 International (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/). Changes: "
           "reformatted into a tree; tables flattened to text; the cover page, table of contents and endnotes of the compilation omitted. "
           "Only the authorised version on the Register is authoritative.")

RANK = {"schedule": 0, "chapter": 1, "part": 2, "division": 3, "subdivision": 4, "heading": 5}
PREFIX = {"schedule": "sch", "chapter": "chap", "part": "part", "division": "div", "subdivision": "sdiv"}
SKIP_STYLES = re.compile(r"^(TOC\d|SpecialTOC\d|Header|Footer|ShortT|LongT|CompiledActNo|CompiledMadeUnder|Page1|AssentDt|ActNoP1|"
                         r"ENote.*|notemargin)$")
TEXT_INDENT = {"paragraph": "", "paragraphsub": "    ", "paragraphsub-sub": "        ", "notepara": "    ", "Tablea": "    ",
               "Tablei": "        "}


def _api(path: str) -> dict:
    return json.loads(fetch(API + "/" + path, accept="application/json", timeout=90).decode("utf-8"))


def _q(s: str) -> str:
    return urllib.parse.quote(s, safe="()=',$?&")


# --------------------------------------------------------------------------- docx

def _ptext(p) -> str:
    out = []
    for e in p.iter():
        t = e.tag
        if t == W + "t":
            out.append(e.text or "")
        elif t == W + "tab":
            out.append("\t")
        elif t == W + "noBreakHyphen":
            out.append("-")
        elif t in (W + "br", W + "cr"):
            out.append("\n")
        elif t == W + "sym":
            out.append(chr(int(e.get(W + "char", "20"), 16)) if e.get(W + "char", "").isalnum() else "")
    return "".join(out)


def _style(p) -> str:
    ps = p.find(f"{W}pPr/{W}pStyle")
    return ps.get(W + "val") if ps is not None else ""


def _blocks(raw: bytes):
    """Yield (style, text) for every paragraph of the main document; tables as ("table", [rows])."""
    z = zipfile.ZipFile(io.BytesIO(raw))
    body = ET.fromstring(z.read("word/document.xml")).find(W + "body")
    for el in body:
        if el.tag == W + "p":
            yield _style(el), _ptext(el)
        elif el.tag == W + "tbl":
            rows = []
            for tr in el.iter(W + "tr"):
                cells = []
                for tc in tr.findall(W + "tc"):
                    cells.append(clean(" ".join(_ptext(p).replace("\t", " ") for p in tc.iter(W + "p"))))
                if any(cells):
                    rows.append(cells)
            yield "table", rows
        elif el.tag == W + "sdt":
            for p in el.iter(W + "p"):
                yield _style(p), _ptext(p)


def _flat(s: str) -> str:
    return clean(s.replace("\t", " "))


HEAD_RE = re.compile(r"^(Schedule|Chapter|Part|Division|Subdivision)\s+([0-9A-Za-z.]+(?:-[0-9A-Za-z]+)*)\s*[—–]\s*(.*)$", re.S)
SEC_RE = re.compile(r"^([0-9]+[A-Z]*(?:-[0-9A-Z]+)?)\s+(.*)$", re.S)
SUB_RE = re.compile(r"^\(([0-9]+[A-Za-z]*)\)\s*(.*)$", re.S)
CL_RE = re.compile(r"^([0-9]+[A-Z]*\.[0-9]+[A-Z]*)\s+(.*)$", re.S)


def parse(volumes: list[bytes], title: str, schedule: str | None = None) -> dict:
    doc = node("root", "act", heading=title)
    used: set[str] = {"root"}

    def uid(base: str) -> str:
        i, n = base, 2
        while i in used:
            i = f"{base}-{n}"
            n += 1
        used.add(i)
        return i

    stack: list[tuple[int, dict]] = []          # open containers (rank, node)
    unit: dict | None = None                    # current section / clause / item
    sub: dict | None = None                     # current subsection paragraph
    item_mode = False                           # inside an item of an amending schedule
    pending_head = ""
    in_sched = False                            # selected schedule active (schedule mode)
    sched_type = None

    def parent() -> dict:
        return stack[-1][1] if stack else doc

    def in_schedule() -> bool:
        return any(n["type"] == "schedule" for _r, n in stack)

    def add_line(line: str) -> None:
        nonlocal pending_head
        if not line.strip():
            return
        if pending_head:
            line, pending_head = pending_head + "\n" + line, ""
        tgt = sub or unit
        if tgt is None:
            tgt = parent()
        tgt["text"] = (tgt["text"] + "\n" + line) if tgt["text"] else line

    def open_container(kind: str, num: str, head: str) -> None:
        nonlocal unit, sub, item_mode, pending_head
        r = RANK[kind]
        while stack and stack[-1][0] >= r:
            stack.pop()
        par = parent()
        own = f"{PREFIX.get(kind, 'h')}-{slug(num) or slug(head)[:40]}"
        flat = par["type"] == "act" or (par["type"] == "chapter" and kind != "heading")
        nid = uid(own if flat else f"{par['id']}.{own}")
        ntype = {"subdivision": "division"}.get(kind, kind)
        label = {"schedule": "Schedule", "chapter": "Chapter", "part": "Part", "division": "Division", "subdivision": "Subdivision"}.get(kind, "")
        nd = node(nid, ntype, num=f"{label} {num}".strip() if num else "", heading=head)
        par["children"].append(nd)
        stack.append((r, nd))
        unit, sub, item_mode, pending_head = None, None, False, ""

    def open_unit(num: str, head: str, item: bool = False) -> None:
        nonlocal unit, sub, item_mode, pending_head
        par = parent()
        sch = in_schedule()
        if item:
            nid, ntype, label = f"item-{slug(num)}", "paragraph", f"item {num}"
        elif sch and not schedule:
            app = re.match(r"Australian Privacy Principle (\d+)", head)
            if app:
                nid, ntype, label = f"app-{app.group(1)}", "paragraph", f"APP {app.group(1)}"
            else:
                nid, ntype, label = (f"cl-{slug(num)}" if num else slug(head.split(" of ")[0])[:24]), "paragraph", (f"cl. {num}" if num else head)
        else:
            nid, ntype, label = (f"s-{slug(num)}" if num else slug(head)[:40]), "section", (f"s. {num}" if num else "")
        if ntype == "paragraph":
            sch_node = next(n for _r, n in reversed(stack) if n["type"] == "schedule")
            nid = f"{sch_node['id']}.{nid}"
        nd = node(uid(nid), ntype, num=label, heading=head)
        par["children"].append(nd)
        unit, sub, item_mode, pending_head = nd, None, item, ""

    def open_sub(num: str, text: str) -> None:
        nonlocal sub, pending_head
        nd = node(uid(f"{unit['id']}.{slug(num)}"), "paragraph", num=num if "." in num else f"({num})",
                  heading=pending_head, text=text)
        pending_head = ""
        unit["children"].append(nd)
        sub = nd

    for raw in volumes:
        started = False
        for style, txt in _blocks(raw):
            if style == "table":
                if started and (not schedule or in_sched):
                    for row in txt:
                        add_line(" | ".join(c for c in row))
                continue
            if style.startswith("ENotesHeading"):
                break
            m_head = re.fullmatch(r"ActHead([1-46-9])", style)
            if not started:
                if m_head or style == "ActHead5":
                    started = True
                else:
                    continue
            if SKIP_STYLES.match(style):
                continue
            t = txt.strip("\t ")
            if not t.strip():
                continue
            if m_head:
                lvl = m_head.group(1)
                hm = HEAD_RE.match(_flat(t))
                if schedule and not in_sched and not (hm and hm.group(1) == "Schedule"):
                    continue
                if item_mode and lvl not in ("6", "7", "9"):
                    add_line(_flat(t))      # structure inserted by an amending item
                    continue
                if lvl == "9" or not hm:      # amending act: name of the Act being amended
                    open_container("heading", "", _flat(t))
                    continue
                kind = hm.group(1).lower()
                if schedule:
                    if kind == "schedule":
                        in_sched = hm.group(2) == schedule
                        if in_sched:
                            doc["heading"] = doc["heading"] or hm.group(3)
                            sched_type = hm.group(3)
                        stack.clear()
                        unit = sub = None
                        continue
                    if not in_sched:
                        continue
                open_container(kind, hm.group(2), clean(hm.group(3)))
                continue
            if schedule and not in_sched:
                continue
            if style in ("ItemHead", "Transitional"):
                mm = re.match(r"^(\d+[A-Z]*)\s+(.*)$", _flat(t))
                if mm and in_schedule():
                    open_unit(mm.group(1), mm.group(2), item=True)
                    continue
            if item_mode:
                ind = TEXT_INDENT.get(style, "")
                add_line(ind + _flat(t))
                continue
            if style == "ActHead5":
                sm = SEC_RE.match(_flat(t))
                if sm:
                    open_unit(sm.group(1), sm.group(2))
                else:
                    open_unit("", _flat(t))
                continue
            if style == "SubsectionHead" and unit is not None:
                pending_head = _flat(t)
                continue
            if style in ("subsection", "SubsectionHead") and unit is not None:
                ft = _flat(t)
                mm = SUB_RE.match(ft) or CL_RE.match(ft)
                if mm and txt.startswith("\t") and not txt.startswith("\t\t"):
                    open_sub(mm.group(1), mm.group(2))
                    continue
                add_line(ft)
                continue
            if style in ("SOHeadItalic", "SOHeadBold", "notetext", "Penalty", "Definition", "subsection2", "SOText",
                         "SOPara", "SOBullet", "Formula", "Item", "Subitem", "Tabletext", "TableHeading") or style in TEXT_INDENT:
                add_line(TEXT_INDENT.get(style, "") + _flat(t))
                continue
            add_line(_flat(t))
    _ = sched_type

    def tidy(n):
        n["text"] = clean(n["text"])
        for c in n["children"]:
            tidy(c)
    tidy(doc)
    return doc


# --------------------------------------------------------------------------- fetch

def fetch_parse(m: dict):
    tid = m["title_id"]
    title = _api(f"titles('{tid}')")
    effects: list[dict] = []
    if m.get("as_made"):
        made = title["makingDate"][:10]
        url = f"{SITE}/{tid}/asmade/{made}/text/original/word"
        vols = [fetch(url)]
        version = f"as made ({title['name']}, No. {title.get('number')}, {title.get('year')}; made {made})"
        src = {"url": f"{SITE}/{tid}/asmade/text", "fetched_from": url, "version": version}
    else:
        vs = _api(_q(f"Versions?$filter=titleId eq '{tid}' and isLatest eq true"))["value"]
        if not vs:
            raise RuntimeError(f"no registered compilation found for {tid}")
        v = vs[0]
        start, retro = v["start"][:10], v["retrospectiveStart"][:10]
        docs = _api(_q(f"Documents?$filter=titleId eq '{tid}' and compilationNumber eq '{v['compilationNumber']}'"))["value"]
        word = sorted({d["volumeNumber"] for d in docs if d["format"] == "Word" and d["type"] == "Primary" and d["start"][:10] == start})
        base = f"{SITE}/{tid}/{start}/{retro}/text/original/word"
        urls = [base] if word in ([], [0]) else [f"{base}/{n}" for n in word]
        vols = [fetch(u) for u in urls]
        version = f"Compilation No. {v['compilationNumber']} ({v['registerId']}), compilation date {start}"
        later = _api(_q(f"Versions?$filter=titleId eq '{tid}' and start gt {start}"))["value"]
        for lv in later:
            for r in lv.get("reasons") or []:
                effects.append({"start": lv["start"][:10], "registered": bool(lv.get("registerId")),
                                "affect": r.get("affect"), "by": re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", r.get("markdown") or "")})
        src = {"url": f"{SITE}/{tid}/latest/text", "fetched_from": " ".join(urls), "version": version,
               "register_id": v["registerId"], "compilation_number": v["compilationNumber"], "compilation_date": start}
        if effects:
            src["uncompiled_versions"] = len(effects)
            src["note"] = ("The Register lists later versions not yet compiled (see unapplied-effects.json); amendments "
                           "that have commenced after the compilation date are not shown in this text.")
    heading = m.get("title") or title["name"]
    tree = parse(vols, heading, m.get("schedule"))
    import datetime as _dt
    src["licence"] = LICENCE.format(date=_dt.date.today().strftime("%-d %B %Y"))
    if m.get("schedule"):
        src["scope"] = f"Schedule {m['schedule']} only"
    raw = b"".join(vols)
    return tree, src, raw, effects
