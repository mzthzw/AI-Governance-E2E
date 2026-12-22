"""California Legislative Counsel bulk download ("pubinfo", downloads.leginfo.legislature.ca.gov).

leginfo.legislature.ca.gov itself answers automated clients with a bot challenge, so this
module reads the Legislative Counsel's official bulk files instead. The session archives
(pubinfo_<year>.zip, about 1.2 GB) are not downloaded: the module reads the zip's central
directory with HTTP range requests and then fetches only the members it needs (the table
file that indexes them and one small XML "lob" file per section or bill version).

Manifest keys:
  zip        archive name, e.g. pubinfo_2025.zip (the 2025-26 session archive also carries the
             current text of every code section, LAW_SECTION_TBL)
  mode       bill | code
  bill_id    (bill) BILL_VERSION_TBL id of the chaptered version, e.g. 20250SB5390CHP
  select     (code) list of selectors {code: BPC, division: "8.", chapter: "25."} or
             {code: HSC, sections: ["1339.75"]}; every active section matching all given keys
  label      citation prefix for the bill's own sections, e.g. "SB 53"

bill mode: the chaptered bill. Each bill section that adds or amends code sections is a
division holding them (num "Bus. & Prof. Code § 22757.10"), with the law headings it adds;
uncodified bill sections (findings, severability, effective dates) are sections "SB 53 § 1".
code mode: the code sections as currently in force, under their division / part / title /
chapter / article headings, each with the publisher's history note as its last paragraph.
"""
from __future__ import annotations

import re
import struct
import urllib.request
import xml.etree.ElementTree as ET
import zlib

from law_import import UA, clean, node, slug
from law_sources.us_states_util import NO_COPYRIGHT, split_subsections

BASE = "https://downloads.leginfo.legislature.ca.gov/"
C = "{http://lc.ca.gov/legalservices/schemas/caml.1#}"
CODE_NAMES = {"BPC": "Bus. & Prof. Code", "CIV": "Civ. Code", "HSC": "Health & Saf. Code", "GOV": "Gov. Code",
              "LAB": "Lab. Code", "PEN": "Pen. Code", "INS": "Ins. Code", "EDC": "Educ. Code"}
CODE_LONG = {"Business and Professions Code": "BPC", "Civil Code": "CIV", "Health and Safety Code": "HSC",
             "Government Code": "GOV", "Labor Code": "LAB", "Penal Code": "PEN"}
LICENCE = ("Official California Legislative Information published by the Legislative Counsel Bureau "
           "(pubinfo bulk download; the XML is marked 'Copyright © Legislative Counsel Bureau, State of California'). "
           "No separate reuse licence is stated. " + NO_COPYRIGHT)

_cache: dict = {}


# --------------------------------------------------------------------------- remote zip

def _range(url: str, a: int, b: int) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": f"bytes={a}-{b}"})
    with urllib.request.urlopen(req, timeout=300) as r:
        if r.status != 206:
            raise RuntimeError(f"{url}: server ignored the Range header (HTTP {r.status}); refusing to download the whole archive")
        return r.read()


def _zip(name: str) -> tuple[str, dict, str]:
    if name in _cache:
        return _cache[name]
    url = BASE + name
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        size = int(r.headers["Content-Length"])
        modified = r.headers.get("Last-Modified", "")
    tail_start = max(0, size - 70000)
    tail = _range(url, tail_start, size - 1)
    i = tail.rfind(b"PK\x05\x06")
    cnt, cdsize, cdoff = struct.unpack("<HII", tail[i + 10:i + 20])
    j = tail.rfind(b"PK\x06\x07")
    if j != -1:   # zip64
        z64 = struct.unpack("<Q", tail[j + 8:j + 16])[0]
        rec = tail[z64 - tail_start:z64 - tail_start + 56] if z64 >= tail_start else _range(url, z64, z64 + 55)
        cdsize, cdoff = struct.unpack("<QQ", rec[40:56])
    data = _range(url, cdoff, cdoff + cdsize - 1)
    ents, p = {}, 0
    while data[p:p + 4] == b"PK\x01\x02":
        meth = struct.unpack("<H", data[p + 10:p + 12])[0]
        cs, us = struct.unpack("<II", data[p + 20:p + 28])
        nl, el, cl = struct.unpack("<HHH", data[p + 28:p + 34])
        lo = struct.unpack("<I", data[p + 42:p + 46])[0]
        name_ = data[p + 46:p + 46 + nl].decode("utf-8", "replace")
        extra = data[p + 46 + nl:p + 46 + nl + el]
        q = 0
        while q + 4 <= len(extra):
            hid, hs = struct.unpack("<HH", extra[q:q + 4])
            body, k = extra[q + 4:q + 4 + hs], 0
            if hid == 1:
                if us == 0xFFFFFFFF:
                    us = struct.unpack("<Q", body[k:k + 8])[0]; k += 8
                if cs == 0xFFFFFFFF:
                    cs = struct.unpack("<Q", body[k:k + 8])[0]; k += 8
                if lo == 0xFFFFFFFF:
                    lo = struct.unpack("<Q", body[k:k + 8])[0]; k += 8
            q += 4 + hs
        ents[name_] = (meth, cs, lo)
        p += 46 + nl + el + cl
    _cache[name] = (url, ents, modified)
    return _cache[name]


def _member(zipname: str, member: str) -> bytes:
    key = (zipname, member)
    if key in _cache:
        return _cache[key]
    url, ents, _ = _zip(zipname)
    meth, cs, lo = ents[member]
    h = _range(url, lo, lo + 29)
    nl, el = struct.unpack("<HH", h[26:30])
    raw = _range(url, lo + 30 + nl + el, lo + 30 + nl + el + cs - 1) if cs else b""
    out = zlib.decompress(raw, -15) if meth == 8 else raw
    _cache[key] = out
    return out


def _table(zipname: str, member: str) -> list[list]:
    rows = []
    for line in _member(zipname, member).decode("utf-8", "replace").split("\n"):
        if not line.strip():
            continue
        rows.append([None if x == "NULL" else x.strip("`") for x in line.rstrip("\r").split("\t")])
    return rows


# --------------------------------------------------------------------------- text helpers

def _ptext(p) -> str:
    out = []

    def rec(e):
        tag = e.tag.split("}")[-1]
        if tag == "span" and "EnSpace" in (e.get("class") or ""):
            out.append(" ")
        elif tag == "br":
            out.append("\n")
        out.append(e.text or "")
        for ch in e:
            rec(ch)
            out.append(ch.tail or "")
    rec(p)
    return clean(re.sub(r"[ \t\r\n]+", " ", "".join(out)))


def _blocks(el) -> list[str]:
    out = []
    for e in el.iter():
        tag = e.tag.split("}")[-1]
        if tag == "p":
            t = _ptext(e)
            if t:
                out.append(t)
        elif tag == "tr":
            cells = [clean(" ".join(x.itertext())) for x in e if x.tag.split("}")[-1] in ("td", "th")]
            if any(cells):
                out.append(" | ".join(cells))
    return out


def _secnum_key(s: str):
    return tuple(int(x) if x.isdigit() else 0 for x in s.rstrip(".").split("."))


def _section(code: str, num: str, blocks: list[str], used: set, history: str | None = None, id_prefix: bool = True) -> dict:
    num = num.rstrip(".")
    nid = f"s-{code.lower()}-{num}" if id_prefix else f"s-{num}"
    heading = ""
    if blocks and len(blocks[0]) < 120 and not blocks[0].startswith("(") and not blocks[0].endswith((".", ":", ";")):
        heading, blocks = blocks[0], blocks[1:]   # Proposition 24 section captions (e.g. CCPA)
    u = node(nid, "section", num=f"{CODE_NAMES.get(code, code)} § {num}", heading=heading)
    intro, kids = split_subsections(blocks, "paren-lower", nid, used=used)
    u["text"], u["children"] = intro, kids
    if history:
        u["children"].append(node(f"{nid}.history", "paragraph", num="History", text=history))
    return u


# --------------------------------------------------------------------------- bill mode

def _bill(m: dict):
    rows = _table(m["zip"], "BILL_VERSION_TBL.dat")
    row = next(r for r in rows if r[0] == m["bill_id"])
    lob = row[14]
    raw = _member(m["zip"], lob)
    root = ET.fromstring(raw)
    info = root.find(f".//{C}LegislativeInfo")
    chap = f"Stats. {info.findtext(C + 'ChapterYear')}, Ch. {info.findtext(C + 'ChapterNum')}"
    approved = next((a.findtext(C + "ActionDate") for a in root.iter(C + "Action") if a.findtext(C + "ActionText") == "APPROVED"), "")
    label = m["label"]
    doc = node("root", "act", heading=m["title"])
    used: set[str] = set()
    for bs in root.find(f".//{C}Bill").iter(C + "BillSection"):
        n = re.sub(r"\D", "", bs.findtext(C + "Num") or "")
        al = bs.find(C + "ActionLine")
        frag = bs.find(C + "Fragment")
        if al is None or frag is None:
            content = bs.find(C + "Content")
            u = node(f"bill-s{n}", "section", num=f"{label} § {n}")
            intro, kids = split_subsections(_blocks(content) if content is not None else [], "paren-lower", u["id"], used=used)
            u["text"], u["children"] = intro, kids
            doc["children"].append(u)
            continue
        action = clean(re.sub(r"\s+", " ", "".join(al.itertext()))).replace(" ,", ",")
        mcode = re.search(r"(\w+(?: and \w+)? Code)", action)
        code = CODE_LONG.get(mcode.group(1), "") if mcode else ""
        div = node(f"bill-s{n}", "division", num=f"Section {n}", text=action)
        doc["children"].append(div)

        def walk(el, parent):
            for ch in el:
                tag = ch.tag.split("}")[-1]
                if tag == "LawHeading":
                    kind = (ch.get("type") or "heading").lower()
                    hn = (ch.findtext(C + "Num") or "").rstrip(".")
                    hte = ch.find(f".//{C}LawHeadingText")
                    ht = clean(" ".join(hte.itertext())) if hte is not None else ""
                    t = {"division": "division", "part": "part", "title": "title", "chapter": "chapter", "article": "heading"}.get(kind, "heading")
                    hid = f"{code.lower()}-{kind[:4]}-{slug(hn)}"
                    hd = node(hid, t, num=f"{kind.title()} {hn}", heading=ht)
                    parent["children"].append(hd)
                    walk(ch, hd)
                elif tag == "LawSection":
                    num = (ch.findtext(C + "Num") or "").rstrip(".")
                    content = ch.find(f".//{C}Content")
                    parent["children"].append(_section(code, num, _blocks(content) if content is not None else [], used))
                elif tag in ("LawHeadingVersion", "LawSectionVersion", "Fragment"):
                    walk(ch, parent)
        walk(frag, div)
    src = {
        "url": f"https://leginfo.legislature.ca.gov/faces/billNavClient.xhtml?bill_id={row[1]}",
        "fetched_from": f"{BASE}{m['zip']} (member {lob}, via BILL_VERSION_TBL id {m['bill_id']})",
        "version": f"chaptered bill, {chap}, approved by the Governor {approved}",
        "licence": LICENCE,
    }
    return doc, src, raw


# --------------------------------------------------------------------------- code mode

LEVELS = [("division", 8, "division"), ("title", 9, "title"), ("part", 10, "part"), ("chapter", 11, "chapter"), ("article", 12, "heading")]


def _code(m: dict):
    rows = _table(m["zip"], "LAW_SECTION_TBL.dat")
    toc = _table(m["zip"], "LAW_TOC_TBL.dat")
    _url, _ents, modified = _zip(m["zip"])
    picked = []
    for sel in m["select"]:
        for r in rows:
            if r[1] != sel["code"] or (r[15] or "Y") != "Y":
                continue
            if "sections" in sel and r[2].rstrip(".") not in sel["sections"]:
                continue
            if any(k in sel and r[col] != sel[k] for k, col, _t in LEVELS):
                continue
            picked.append((sel, r))
    picked.sort(key=lambda x: (x[1][1], _secnum_key(x[1][2])))
    doc = node("root", "act", heading=m["title"])
    used: set[str] = set()
    raws = []
    containers: dict = {}
    for sel, r in picked:
        code = r[1]
        parent = doc
        if "sections" not in sel:
            # the heading the section sits under (its division/title/part/chapter as in the TOC),
            # then its article, if any
            vals = [r[c] for _k, c, _t in LEVELS]
            for depth in ("container", "article"):
                key = tuple(vals[:4]) + ((None,) if depth == "container" else (vals[4],))
                if depth == "article" and not vals[4]:
                    break
                if (code, key) not in containers:
                    head = next((x[6] for x in toc if x[0] == code and tuple(x[1:6]) == key), "") or ""
                    mh = re.match(r"^([A-Z]+) ([\d.]+[A-Z]?)\.?\s+(.*?)\s*(\[[^\]]*\])?\s*$", head)
                    kind, hnum, heading = (mh.group(1).lower(), mh.group(2).rstrip("."), mh.group(3)) if mh else ("heading", "", head)
                    t = {"division": "division", "title": "title", "part": "part", "chapter": "chapter"}.get(kind, "heading")
                    cid = f"{code.lower()}-{kind[:4]}-{slug(hnum)}"
                    containers[(code, key)] = node(cid, t, num=f"{kind.title()} {hnum}".strip(), heading=heading)
                    parent["children"].append(containers[(code, key)])
                parent = containers[(code, key)]
        raw = _member(m["zip"], r[14])
        raws.append(raw)
        el = ET.fromstring(raw)
        hist = re.sub(r"\s+", " ", r[13] or "").strip()
        parent["children"].append(_section(code, r[2], _blocks(el), used, hist, id_prefix=len({x["code"] for x in m["select"]}) > 1))
    src = {
        "url": "https://leginfo.legislature.ca.gov/faces/codes.xhtml",
        "fetched_from": f"{BASE}{m['zip']} (LAW_SECTION_TBL and one XML member per section)",
        "version": f"code sections as currently in force per the Legislative Counsel's pubinfo archive (archive last modified {modified}); each section ends with its history note",
        "licence": LICENCE,
    }
    return doc, src, b"".join(raws)


def fetch_parse(m: dict):
    doc, src, raw = _bill(m) if m["mode"] == "bill" else _code(m)
    return doc, src, raw, []
