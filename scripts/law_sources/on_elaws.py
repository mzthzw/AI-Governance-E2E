"""Ontario e-Laws (www.ontario.ca/laws): consolidated statutes and regulations.

Manifest keys:
  doc   the e-Laws document id: "00e41" (statute S.O. 2000, c. 41), "240476" (O. Reg. 476/24)

e-Laws serves its HTML pages behind a JavaScript bot check; this module does not touch them.
It uses the Word document e-Laws offers for download for every consolidated law
(https://www.ontario.ca/laws/docs/<doc>_e.doc), converts it with LibreOffice
(`soffice --headless --convert-to docx`) and reads the paragraph styles with python-docx. The
styles are e-Laws' own (partnum, heading1, headnote, section, subsection, paragraph, ...).

Structure produced:
  partnum     -> part      (part-iii.1, num "Part III.1")
  heading1    -> heading   (part-xiv.h-pregnancy-leave)
  section     -> section   (s-8.4, num "s. 8.4"), heading = the preceding headnote
  subsection  -> paragraph (s-8.4.ss-2, num "(2)"), heading = the preceding headnote
  definition, paragraph, subpara, clause, ... -> lines of the enclosing node's text

Left out: amendment citations printed under each section ("Section Amendments with date in
force"), and text that e-Laws shows in its not-yet-in-force styles (Ysection, Ysubsection, ...);
that text is returned as effects together with the e-Laws note announcing it. The notes
themselves ("Note: On a day to be named by proclamation ...") stay in the text.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from law_import import clean, fetch, node, slug

LICENCE = ("© King's Printer for Ontario. The King's Printer permits any person to reproduce the text of Ontario statutes and "
           "regulations without seeking permission and without charge, provided the materials are reproduced accurately and "
           "Crown copyright is acknowledged; reproductions that are not official copies under the Legislation Act, 2006 must "
           "state that they are not official versions (ontario.ca/page/copyright-information). This is not an official version.")

SMALL = {"and", "or", "of", "the", "to", "for", "on", "in", "re", "a", "an", "by", "under", "from", "with"}
ROMAN = re.compile(r"^[ivxlcdm]+(?:\.[\d.]+)?$", re.I)


def tcase(s: str) -> str:
    s = clean(s)
    if s.upper() != s and s.lower() != s and not re.search(r"\b[A-Z]{3,}\b", s):
        return s
    words = s.lower().split()
    out = []
    for i, w in enumerate(words):
        if ROMAN.match(w) and len(w) <= 8 and w not in ("mix", "dim", "lid", "mild", "civil", "ill", "mid", "vim"):
            out.append(w.upper())
        elif i and w in SMALL:
            out.append(w)
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out)


def to_docx(raw: bytes) -> list[tuple[str, str]]:
    if not shutil.which("soffice"):
        raise RuntimeError("on-elaws needs LibreOffice (soffice) to read the e-Laws Word download")
    import docx  # python-docx
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "law.doc"
        p.write_bytes(raw)
        subprocess.run(["soffice", "--headless", "--convert-to", "docx", "--outdir", td, str(p)],
                       check=True, capture_output=True, timeout=600)
        d = docx.Document(str(Path(td) / "law.docx"))
        out = []
        for para in d.paragraphs:
            style = re.sub(r"-e$", "", para.style.name or "")
            out.append((style, para.text.replace("\xa0", " ")))
        return out


def line_text(s: str) -> str:
    s = s.replace("\t", " ")
    return clean(s)


SEC = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(?:\((\d+(?:\.\d+)*)\)\s*)?(.*)$", re.S)
SUB = re.compile(r"^\((\d+(?:\.\d+)*)\)(?:\s*-\s*\((\d+(?:\.\d+)*)\))?\s*(.*)$", re.S)
INDENT = {"subpara": "    ", "subclause": "    ", "defsubclause": "    ", "subsubpara": "        ", "Yparagraph": ""}


def parse(paras: list[tuple[str, str]], title: str) -> tuple[dict, list[dict], dict]:
    doc = node("root", "act", heading=title)
    used: set[str] = {"root"}
    meta: dict = {}
    part = None
    head = None
    sec = None
    cur = None          # node receiving text lines (section or its last subsection)
    pending = ""        # headnote waiting for the next section / subsection
    effects: list[dict] = []
    ybuf: list[str] = []
    ynote = ""

    def uid(base: str) -> str:
        nid, n = base, 2
        while nid in used:
            nid, n = f"{base}-{n}", n + 1
        used.add(nid)
        return nid

    def add_line(t: str) -> None:
        tgt = cur or sec or head or part or doc
        tgt["text"] = clean((tgt["text"] + "\n" + t) if tgt["text"] else t)

    def flush_y() -> None:
        nonlocal ybuf, ynote
        if ybuf:
            effects.append({"Type": "not yet in force", "Comments": ynote, "Text": "\n".join(ybuf)})
        ybuf, ynote = [], ""

    started = False
    prev_headnote = False
    for style, raw in paras:
        t = line_text(raw)
        if style not in ("headnote", "headnoteitalic") and t:
            prev_headnote = False
        if style in ("ConsolidationPeriod", "comment", "chapter", "shorttitle", "regnumber", "regtitle", "version",
                     "ActTitle", "made/app/filed"):
            meta[style] = t
            continue
        if style in ("partnum", "headnote", "section", "Psection") and not started:
            started = True
        if not started or style in ("Normal", "toc", "line", "footnoteLeft", "footnote", "TOCid", "table"):
            continue
        if style.startswith("Y"):
            ybuf.append(t)
            continue
        if ybuf:
            flush_y()
        if style == "Pnote":
            add_line(t)
            ynote = t
            continue
        if style in ("partnum", "Pheadingx"):
            if style == "Pheadingx":
                m = re.match(r"^Part\s+(\S+?):\s*(.*)$", t, re.I)
                num, ttl = (m.group(1), m.group(2)) if m else ("", t)
            else:
                bits = [b for b in raw.replace("\xa0", " ").split("\n") if b.strip()]
                first = clean(bits[0]) if bits else t
                m = re.match(r"^part\s+(\S+)\s*(.*)$", first, re.I)
                num = m.group(1) if m else ""
                ttl = " ".join([m.group(2)] if m and m.group(2) else []) + " " + " ".join(clean(b) for b in bits[1:])
            num = num.upper()
            part = node(uid(f"part-{num.lower()}" if num else f"part-{slug(ttl)[:30]}"), "part",
                        num=f"Part {num}" if num else "", heading=ttl.strip() if style == "Pheadingx" else tcase(ttl.strip()))
            if style == "Pheadingx":
                part["text"] = t
            doc["children"].append(part)
            head = sec = cur = None
            pending = ""
            continue
        if style == "heading1":
            parent = part or doc
            head = node(uid(f"{parent['id']}.h-{slug(t)[:40]}" if part else f"h-{slug(t)[:40]}"), "heading", heading=tcase(t))
            parent["children"].append(head)
            sec = cur = None
            pending = ""
            continue
        if style in ("headnote", "headnoteitalic"):
            # Two headnotes in a row: the first heads the section, the second its subsection (1).
            pending = f"{pending}\x00{t}" if pending and prev_headnote else t
            prev_headnote = True
            continue
        if style in ("section", "Psection"):
            if not t:
                continue
            m = SEC.match(t)
            if not m:
                add_line(t)
                continue
            num, ss, rest = m.group(1), m.group(2), m.group(3).strip()
            shead, _, sub1 = pending.partition("\x00")
            sec = node(uid(f"s-{num}"), "section", num=f"s. {num}", heading=shead)
            (head or part or doc)["children"].append(sec)
            pending = ""
            cur = None
            if ss:
                cur = node(uid(f"{sec['id']}.ss-{ss}"), "paragraph", num=f"({ss})", heading=sub1, text=rest)
                sec["children"].append(cur)
            else:
                sec["text"] = rest
            continue
        if style in ("subsection", "Psubsection"):
            m = SUB.match(t)
            if sec is not None and m:
                a, b, rest = m.group(1), m.group(2), m.group(3).strip()
                num = f"({a})" + (f"-({b})" if b else "")
                cur = node(uid(f"{sec['id']}.ss-{a}" + (f"-{b}" if b else "")), "paragraph", num=num, heading=pending.replace("\x00", " — "), text=rest)
                sec["children"].append(cur)
                pending = ""
            elif t:
                add_line(t)
            continue
        if not t:
            continue
        add_line(INDENT.get(style, "") + t)
    flush_y()
    return doc, effects, meta


def fetch_parse(m: dict):
    d = str(m["doc"])
    url = f"https://www.ontario.ca/laws/docs/{d}_e.doc"
    raw = fetch(url)
    if not raw.startswith(b"\xd0\xcf\x11\xe0"):
        raise RuntimeError(f"{url} did not return a Word document")
    paras = to_docx(raw)
    doc, effects, meta = parse(paras, m["title"])
    kind = "statute" if re.fullmatch(r"\d\d[a-z]\d+", d) else "regulation"
    period = meta.get("ConsolidationPeriod", "").replace("Consolidation Period:", "").strip()
    src = {"url": f"https://www.ontario.ca/laws/{kind}/{d}", "fetched_from": url, "licence": LICENCE,
           "version": "consolidated" + (f", consolidation period {period.rstrip('.')}" if period else "")
                      + (f"; {meta['comment'].rstrip('.')}" if meta.get("comment") else ""),
           "format": "e-Laws Word download converted with LibreOffice; e-Laws paragraph styles mapped to the tree",
           "not_in_force_text": len(effects)}
    return doc, src, raw, effects
