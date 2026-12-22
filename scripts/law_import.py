#!/usr/bin/env python3
"""Import the full official text of a law into the knowledge base as a tree.

Usage:
  python3 scripts/law_import.py                 # import every instrument in laws/manifest.yaml
  python3 scripts/law_import.py eu-ai-act-text  # import one
  python3 scripts/law_import.py --list          # show the manifest and what is imported

Sources (official, reusable):
  eu-celex     EU Publications Office (consolidated text when one exists). Reuse is
               authorised by Commission Decision 2011/833/EU, with attribution.
  uk-leg       legislation.gov.uk revised text (CLML XML). Open Government Licence v3.0.
  <other>      any other source is a module scripts/law_sources/<source>.py (dashes become
               underscores) with a function  fetch_parse(m) -> (tree, src, raw, effects)
               where m is the manifest entry, tree the root node (type "act"), src a dict
               with at least url, version and licence, raw the downloaded bytes (for the
               sha256) and effects a list (usually empty). Helpers: fetch, clean, node, slug.

The manifest is laws/manifest.yaml plus every laws/manifest.d/*.yaml (same format).

Writes, per instrument, laws/<id>/:
  tree.json    the document tree: part / title / chapter / section / article / paragraph /
               annex / schedule, each node with its own text
  text.md      the same text as Markdown with one anchor per node, for reading and grep
  source.json  where it came from, which version, licence, retrieval time, sha256 of
               the raw download, and (UK) amendments not yet applied by the publisher

Needs network access to the sources. Uses only the standard library and PyYAML.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
LAWS = ROOT / "laws"
UA = "AI-Gov law importer (+https://github.com/mzthzw/AI-Governance-E2E)"

EU_LICENCE = "© European Union, https://eur-lex.europa.eu. Reuse authorised under Commission Decision 2011/833/EU. Only the Official Journal text is authentic."
UK_LICENCE = "Contains public sector information licensed under the Open Government Licence v3.0 (legislation.gov.uk)."


# --------------------------------------------------------------------------- utils

def fetch(url: str, accept: str | None = None, timeout: int = 180) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en", **({"Accept": accept} if accept else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def clean(s: str) -> str:
    s = s.replace(" ", " ").replace(" ", " ").replace(" ", " ")
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def node(nid: str, ntype: str, num: str = "", heading: str = "", text: str = "") -> dict:
    return {"id": nid, "type": ntype, "num": num, "heading": heading, "text": text, "children": []}


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


# --------------------------------------------------------------------------- EU (Publications Office XHTML)

XH = "{http://www.w3.org/1999/xhtml}"
EU_CONTAINER = re.compile(r"^(?:(?:prt|tis|cpt|sct|art|anx)_[A-Za-z0-9]+)(?:\.(?:prt|tis|cpt|sct|art)_[A-Za-z0-9]+)*$")
EU_TYPE = {"prt": "part", "tis": "title", "cpt": "chapter", "sct": "division", "art": "article", "anx": "annex"}
EU_SKIP_CLASSES = {"modref", "arrow", "hd-modifiers", "footnote", "reference", "disclaimer", "separator", "separator-annex",
                   "oj-note", "oj-note-tag", "oj-signatory", "oj-final", "oj-hd-ti", "oj-hd-oj", "oj-hd-lg", "oj-hd-date"}


def consolidations(base: str) -> list[str]:
    """CELEX ids of the consolidated versions of an act, newest first. Fails (no silent
    fallback) when the lookup itself fails."""
    q = ('PREFIX cdm: <http://publications.europa.eu/ontology/cdm#> SELECT DISTINCT ?c WHERE { '
         f'?b cdm:resource_legal_id_celex "{base}"^^<http://www.w3.org/2001/XMLSchema#string> . '
         '?w cdm:act_consolidated_based_on_resource_legal ?b . ?w cdm:resource_legal_id_celex ?c }')
    url = "https://publications.europa.eu/webapi/rdf/sparql?" + urllib.parse.urlencode({"query": q, "format": "text/csv"})
    last = None
    for _ in range(3):
        try:
            rows = [r.strip('"') for r in fetch(url, timeout=60).decode().splitlines()[1:] if r.strip()]
            break
        except Exception as e:  # noqa: BLE001
            last = e
    else:
        raise RuntimeError(f"could not look up consolidated versions of {base}: {last}")
    rows = [r for r in rows if re.fullmatch(r"0\d{4}[A-Z]\d{4}-\d{8}", r)]
    return sorted(rows, key=lambda c: c.rsplit("-", 1)[1], reverse=True)


def _cls(e) -> set[str]:
    return set((e.get("class") or "").split())


def _eu_text(e, out: list[str], stop) -> None:
    """Render element e into lines, skipping child containers (stop(el) is True) and editorial markers."""
    tag = e.tag.replace(XH, "")
    if stop(e) or _cls(e) & EU_SKIP_CLASSES or tag in ("script", "style", "img"):
        return
    c = _cls(e)
    if "grid-list" in c or "grid-container" in c:
        cols = [x for x in e if "grid-list-column-1" in _cls(x)]
        rest = [x for x in e if "grid-list-column-2" in _cls(x)]
        if cols and rest:
            marker = clean("".join(cols[0].itertext()))
            sub: list[str] = []
            for x in rest:
                _eu_text(x, sub, stop)
            sub = [s for s in sub if s.strip()]
            if sub:
                out.append(f"{marker} {sub[0]}")
                out.extend("    " + s for s in sub[1:])
            else:
                out.append(marker)
            return
    if tag == "table":
        for tr in e.iter(XH + "tr"):
            cells = [clean(" ".join(_inline_text(td))) for td in tr if td.tag in (XH + "td", XH + "th")]
            if len(cells) == 2 and len(cells[0]) <= 8 and re.fullmatch(r"[\(\[]?[0-9a-zivxl]+[\)\.\]]?|[—–-]", cells[0] or "-"):
                out.append(f"{cells[0]} {cells[1]}".strip())   # OJ point list: (a) | text
            elif any(cells):
                out.append(" | ".join(cells))
        return
    if tag in ("p", "div", "li", "h1", "h2", "h3", "h4", "td", "th") and not any(ch.tag.replace(XH, "") in ("p", "div", "table", "ul", "ol") for ch in e):
        t = clean("".join(_inline_text(e)))
        if t:
            out.append(t)
        return
    if e.text and e.text.strip():
        out.append(clean(e.text))
    for ch in e:
        _eu_text(ch, out, stop)
        if ch.tail and ch.tail.strip():
            out.append(clean(ch.tail))


def _inline_text(e):
    if _cls(e) & EU_SKIP_CLASSES:
        yield e.tail or ""
        return
    if e.tag.replace(XH, "") == "br":
        yield "\n"
    yield e.text or ""
    for ch in e:
        yield from _inline_text(ch)
    yield e.tail or ""


def parse_eu(raw: bytes, instrument: str) -> dict:
    root = ET.fromstring(raw)
    body = root.find(XH + "body")
    doc = node("root", "act", heading=instrument)

    def is_container(el) -> bool:
        i = el.get("id") or ""
        return bool(EU_CONTAINER.match(i)) and ".tit_" not in i

    def heading_of(el, kind: str) -> tuple[str, str]:
        num, head = "", []
        for p in el.iter():
            if p is not el and is_container(p):
                break
            c = _cls(p)
            t = clean("".join(_inline_text(p)).replace(p.tail or "", "")) if p.tag == XH + "p" else ""
            if not t:
                continue
            if c & {"title-article-norm", "title-division-1", "title-annex-1", "title-gr-seq-level-1", "oj-ti-art", "oj-ti-section-1"} and not num:
                num = t
            elif c & {"oj-doc-ti"} and not num and kind == "annex":
                num = t
            elif c & {"stitle-article-norm", "title-division-2", "title-annex-2", "title-gr-seq-level-2", "oj-sti-art", "oj-ti-section-2"}:
                head.append(t)
        return num, " ".join(head)

    used: set[str] = set()

    def walk(el, parent: dict) -> None:
        for ch in el:
            if is_container(ch):
                raw_id = ch.get("id")
                last = raw_id.split(".")[-1]
                kind = EU_TYPE[last.split("_")[0]]
                nid = (last.replace("_", "-").replace("cpt", "chap").replace("sct", "sec").replace("anx", "annex")
                       .replace("prt", "part").replace("tis", "title")).lower()
                if kind in ("division", "chapter", "title") and parent["type"] != "act":
                    nid = f"{parent['id']}.{nid}"
                n = 2
                base = nid
                while nid in used:
                    nid = f"{base}-{n}"
                    n += 1
                used.add(nid)
                num, head = heading_of(ch, kind)
                nd = node(nid, kind, num=num, heading=head)
                parent["children"].append(nd)
                if kind in ("article", "annex"):
                    fill_leaf(ch, nd)
                else:
                    walk(ch, nd)
            else:
                walk(ch, parent)

    def fill_leaf(el, nd: dict) -> None:
        """Article / annex: paragraphs numbered with span.no-parag become child nodes."""
        intro: list[str] = []
        head_cls = {"title-article-norm", "stitle-article-norm", "title-annex-1", "title-annex-2", "eli-title", "oj-ti-art", "oj-sti-art"}
        for ch in el:
            c = _cls(ch)
            if c & head_cls:
                continue
            para = None
            if "norm" in c and ch.tag == XH + "div":
                sp = [x for x in ch if "no-parag" in _cls(x)]
                if sp:
                    para = clean("".join(sp[0].itertext())).rstrip(".")
            elif ch.tag == XH + "div" and re.fullmatch(r"\d{3}\.\d{3}", ch.get("id") or ""):
                # Original OJ format: <div id="006.001"><p>1.   text</p>...</div>
                lines = []
                _eu_text(ch, lines, lambda _e: False)
                t = clean("\n".join(lines))
                mm = re.match(r"^(\d+[a-z]?)\.\s+", t)
                para = mm.group(1) if mm else str(int(ch.get("id").split(".")[1]))
                t = t[mm.end():] if mm else t
                nd["children"].append(node(f"{nd['id']}.{slug(para)}", "paragraph", num=para, text=t))
                continue
            if para:
                lines: list[str] = []
                for x in ch:
                    if "no-parag" in _cls(x):
                        continue
                    _eu_text(x, lines, lambda _e: False)
                pid = f"{nd['id']}.{slug(para)}"
                nd["children"].append(node(pid, "paragraph", num=para, text=clean("\n".join(lines))))
            else:
                lines = []
                _eu_text(ch, lines, lambda _e: False)
                t = clean("\n".join(lines))
                if t:
                    if nd["children"]:  # unnumbered text after numbered paragraphs belongs to the last one
                        nd["children"][-1]["text"] += "\n" + t
                    else:
                        intro.append(t)
        nd["text"] = clean("\n".join(intro))

    walk(body, doc)
    return doc


def parse_eu_flat(raw: bytes, instrument: str) -> dict:
    """Older acts published only as flat HTML: one <p> per line, no structure markup."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__()
            self.lines, self.buf, self.inp = [], [], False
        def handle_starttag(self, tag, attrs):
            if tag in ("p", "td", "br", "div", "h1", "h2", "h3"):
                self.flush()
        def handle_endtag(self, tag):
            if tag in ("p", "td", "div", "h1", "h2", "h3"):
                self.flush()
        def handle_data(self, d):
            self.buf.append(d)
        def flush(self):
            t = clean("".join(self.buf))
            if t:
                self.lines.append(t)
            self.buf = []

    pp = P()
    pp.feed(raw.decode("utf-8", "replace"))
    pp.flush()
    lines = pp.lines
    start = next((i for i, l in enumerate(lines) if re.fullmatch(r"(CHAPTER|TITLE) [IVXL]+|Article 1", l)), 0)
    end = next((i for i, l in enumerate(lines) if re.match(r"^(Done at|This Directive is addressed to the Member States)", l)), len(lines))
    doc = node("root", "act", heading=instrument)
    cur_group, cur_art, i = doc, None, start
    while i < end:
        l = lines[i]
        nxt = lines[i + 1] if i + 1 < end else ""
        m_ch = re.fullmatch(r"(CHAPTER|TITLE) ([IVXL]+)", l)
        m_art = re.fullmatch(r"Article (\d+[a-z]?)", l)
        m_an = re.fullmatch(r"ANNEX ?([IVXL]*)", l)
        if m_ch:
            cur_group = node(f"{'chap' if m_ch.group(1) == 'CHAPTER' else 'title'}-{m_ch.group(2).lower()}",
                             "chapter" if m_ch.group(1) == "CHAPTER" else "title", num=l, heading=nxt)
            doc["children"].append(cur_group)
            cur_art, i = None, i + 2
            continue
        if m_art or m_an:
            nid = f"art-{m_art.group(1).lower()}" if m_art else f"annex-{(m_an.group(1) or 'i').lower()}"
            heading = nxt if (nxt and not re.match(r"^\d+\.\s", nxt) and len(nxt) < 160) else ""
            cur_art = node(nid, "article" if m_art else "annex", num=l, heading=heading)
            (cur_group if m_art else doc)["children"].append(cur_art)
            i += 2 if heading else 1
            continue
        if cur_art is not None:
            mp = re.match(r"^(\d+[a-z]?)\.\s+(.*)", l)
            if mp and cur_art["type"] == "article":
                cur_art["children"].append(node(f"{cur_art['id']}.{mp.group(1)}", "paragraph", num=mp.group(1), text=mp.group(2)))
            elif cur_art["children"]:
                cur_art["children"][-1]["text"] += "\n" + l
            else:
                cur_art["text"] = (cur_art["text"] + "\n" + l).strip()
        i += 1
    return doc


# --------------------------------------------------------------------------- UK (legislation.gov.uk CLML)

LEG = "{http://www.legislation.gov.uk/namespaces/legislation}"
UK_GROUP = {"Part": "part", "Chapter": "chapter", "EUPart": "part", "EUTitle": "title", "EUChapter": "chapter",
            "EUSection": "division", "EUSubsection": "division", "Schedule": "schedule", "Pblock": "heading", "PsubBlock": "heading"}
UK_SKIP = {"TitleBlock", "Commentary", "Commentaries", "CommentaryRef", "FootnoteRef", "Footnotes", "MarginNote", "MarginNotes", "Metadata", "Contents"}


def _t(e) -> str:
    return e.tag.replace(LEG, "") if isinstance(e.tag, str) else ""


def _uk_inline(e) -> str:
    out = []
    def rec(x):
        if _t(x) in UK_SKIP:
            out.append(x.tail or "")
            return
        out.append(x.text or "")
        for ch in x:
            rec(ch)
        out.append(x.tail or "")
    out.append(e.text or "")
    for ch in e:
        rec(ch)
    return clean("".join(out))


def _uk_lines(e, out: list[str], indent: str = "") -> None:
    t = _t(e)
    if t in UK_SKIP or t in ("Title", "Number", "Reference"):
        return
    if t in ("P2", "P3", "P4", "P5", "P6", "ListItem", "P1"):
        num = ""
        pn = e.find(LEG + "Pnumber")
        if pn is not None:
            num = _uk_inline(pn)
            if t != "P1":
                num = f"({num})"
            else:
                num = num if num.lower().startswith(("article", "section")) else num + "."
        sub: list[str] = []
        for ch in e:
            if _t(ch) != "Pnumber":
                _uk_lines(ch, sub, "")
        sub = [s for s in sub if s.strip()]
        if sub:
            out.append(f"{indent}{num} {sub[0]}".strip())
            out.extend(f"{indent}    {s}" for s in sub[1:])
        elif num:
            out.append(indent + num)
        return
    if t in ("Text", "Para") and not any(_t(c) in ("P2", "P3", "P4", "ListItem", "OrderedList", "UnorderedList", "Tabular", "BlockAmendment") for c in e):
        s = _uk_inline(e)
        if s:
            out.append(indent + s)
        return
    if t == "tr":
        cells = [_uk_inline(c) for c in e if _t(c) in ("td", "th")]
        if any(cells):
            out.append(" | ".join(cells))
        return
    for ch in e:
        _uk_lines(ch, out, indent)


def parse_uk(raw: bytes, instrument: str) -> tuple[dict, list[dict]]:
    root = ET.fromstring(raw)
    doc = node("root", "act", heading=instrument)
    used: set[str] = set()

    def uid(raw_id: str | None, fallback: str) -> str:
        i = (raw_id or fallback).lower()
        i = re.sub(r"^article-", "art-", i)
        i = re.sub(r"^section-", "s-", i)
        i = re.sub(r"^regulation-", "reg-", i)
        i = i.replace("schedule-", "sch-").replace("-paragraph-", ".para-").replace("-part-", ".part-").replace("-chapter-", ".chap-")
        i = re.sub(r"^part-", "part-", i)
        i = re.sub(r"^chapter-", "chap-", i)
        base, n = i, 2
        while i in used:
            i = f"{base}-{n}"
            n += 1
        used.add(i)
        return i

    def group_head(e) -> tuple[str, str]:
        tb = e.find(LEG + "TitleBlock")
        num = e.find(LEG + "Number")
        tit = e.find(LEG + "Title") if e.find(LEG + "Title") is not None else (tb.find(LEG + "Title") if tb is not None else None)
        return (_uk_inline(num) if num is not None else ""), (_uk_inline(tit) if tit is not None else "")

    def walk(e, parent: dict, heading: str = "") -> None:
        for ch in e:
            t = _t(ch)
            if t in UK_SKIP:
                continue
            if t in UK_GROUP:
                num, head = group_head(ch)
                kind = UK_GROUP[t]
                if kind == "heading":
                    fid = f"{parent['id']}.h-{slug(head)[:40] or 'x'}" if parent["type"] != "act" else f"h-{slug(head)[:40] or 'x'}"
                    nd = node(uid(None, fid), "heading", heading=head)
                else:
                    nd = node(uid(ch.get("id"), f"{parent['id']}.{kind}-{slug(num)}"), kind, num=num, heading=head)
                parent["children"].append(nd)
                walk(ch, nd)
            elif t == "P1group":
                tit = ch.find(LEG + "Title")
                walk(ch, parent, _uk_inline(tit) if tit is not None else "")
            elif t == "P1":
                pn = ch.find(LEG + "Pnumber")
                num = _uk_inline(pn) if pn is not None else ""
                is_art = (ch.get("id") or "").startswith("article-")
                kind = "article" if is_art else ("paragraph" if parent["type"] == "schedule" or "paragraph" in (ch.get("id") or "") else "section")
                nd = node(uid(ch.get("id"), f"{parent['id']}.p-{slug(num)}"), kind, num=num if is_art or not num else ("reg. " if (ch.get("id") or "").startswith("regulation-") else "s. " if kind == "section" else "para. ") + num, heading=heading)
                parent["children"].append(nd)
                intro: list[str] = []
                for x in ch:
                    tx = _t(x)
                    if tx == "Pnumber":
                        continue
                    if tx == "P1para":
                        for y in x:
                            if _t(y) == "P2":
                                ppn = y.find(LEG + "Pnumber")
                                pnum = _uk_inline(ppn) if ppn is not None else ""
                                lines: list[str] = []
                                for z in y:
                                    if _t(z) != "Pnumber":
                                        _uk_lines(z, lines)
                                nd["children"].append(node(uid(None, f"{nd['id']}.{slug(pnum) or 'x'}"), "paragraph", num=pnum, text=clean("\n".join(lines))))
                            else:
                                lines = []
                                _uk_lines(y, lines)
                                tt = clean("\n".join(lines))
                                if tt:
                                    if nd["children"]:
                                        nd["children"][-1]["text"] += "\n" + tt
                                    else:
                                        intro.append(tt)
                    else:
                        lines = []
                        _uk_lines(x, lines)
                        if lines:
                            intro.append(clean("\n".join(lines)))
                nd["text"] = clean("\n".join(intro))
            elif t in ("Body", "Schedules", "ScheduleBody", "Primary", "Secondary", "EURetained", "EUBody", "Division", "Appendix", "Attachments"):
                walk(ch, parent, heading)
            elif t in ("P", "Para", "Text", "Tabular", "OrderedList", "UnorderedList", "Group", "Part"):
                lines: list[str] = []
                _uk_lines(ch, lines)
                tt = clean("\n".join(lines))
                if tt and parent["type"] != "act":
                    parent["text"] = clean((parent["text"] + "\n" + tt) if parent["text"] else tt)
                elif tt and parent["type"] == "act":
                    parent["text"] = clean((parent["text"] + "\n" + tt) if parent["text"] else tt)

    for top in root:
        if _t(top) in ("Primary", "Secondary", "EURetained"):
            walk(top, doc)
    effects = []
    for ue in root.iter("{http://www.legislation.gov.uk/namespaces/metadata}UnappliedEffect"):
        effects.append({k: ue.get(k) for k in ("Type", "AffectedProvisions", "AffectingURI", "AffectingProvisions", "Comments") if ue.get(k)})
    return doc, effects


# --------------------------------------------------------------------------- outputs

def count(nd: dict, types=("article", "section", "annex", "schedule", "paragraph")) -> dict:
    from collections import Counter
    c = Counter()
    def rec(n):
        c[n["type"]] += 1
        for ch in n["children"]:
            rec(ch)
    rec(nd)
    return dict(c)


def to_md(doc: dict, title: str, src: dict) -> str:
    out = [f"# {title}", "", f"> Source: {src['url']}  ", f"> Version: {src.get('version') or 'as published'} · retrieved {src['retrieved']}  ",
           f"> {src['licence']}", ""]
    def rec(n, depth):
        if n["type"] != "act":
            label = " ".join(x for x in (n["num"], ("— " + n["heading"]) if n["heading"] and n["num"] else n["heading"]) if x)
            if n["type"] == "paragraph":
                out.append(f'<a id="{n["id"]}"></a>**{n["num"]}** ' + (n["text"].replace("\n", "  \n") if n["text"] else ""))
                out.append("")
                for ch in n["children"]:
                    rec(ch, depth + 1)
                return
            out.append(f'{"#" * min(depth + 1, 6)} <a id="{n["id"]}"></a>{label or n["id"]}')
            out.append("")
        if n["text"]:
            out.append(n["text"].replace("\n", "  \n"))
            out.append("")
        for ch in n["children"]:
            rec(ch, depth + 1)
    rec(doc, 0)
    return "\n".join(out) + "\n"


def load_manifest() -> list[dict]:
    files = [LAWS / "manifest.yaml"] + sorted((LAWS / "manifest.d").glob("*.yaml"))
    out: list[dict] = []
    for f in files:
        out += (yaml.safe_load(f.read_text()) or {}).get("instruments") or []
    ids = [m["id"] for m in out]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise SystemExit(f"duplicate instrument ids in the manifest: {', '.join(sorted(dupes))}")
    return out


def import_one(m: dict) -> dict:
    out = LAWS / m["id"]
    out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    effects: list[dict] = []
    if m["source"] == "eu-celex":
        versions = [] if m.get("original_only") else consolidations(m["celex"])
        skipped, raw, celex = [], None, None
        for c in versions + [m["celex"]]:
            try:
                raw = fetch(f"https://publications.europa.eu/resource/celex/{c}", accept="application/xhtml+xml")
            except urllib.error.HTTPError as e:
                if e.code == 404:  # no English XHTML for this version (often PDF only): try the next
                    skipped.append(c)
                    continue
                raise
            if raw.lstrip().startswith((b"<?xml", b"<!DOCTYPE", b"<html")):
                celex = c
                break
            skipped.append(c)
        flat = False
        if celex is None:
            raw = fetch(f"https://publications.europa.eu/resource/celex/{m['celex']}", accept="text/html")
            celex, flat = m["celex"], True
        doc = parse_eu_flat(raw, m["title"]) if flat else parse_eu(raw, m["title"])
        cons = celex.rsplit("-", 1)[1] if "-" in celex else None
        src = {"url": f"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:{celex}",
               "fetched_from": f"https://publications.europa.eu/resource/celex/{celex}", "celex": celex,
               "version": f"consolidated {cons[:4]}-{cons[4:6]}-{cons[6:]}" if cons else "original act as published in the OJ",
               "licence": EU_LICENCE}
        if flat:
            src["format"] = "flat HTML (no structured text published); structure reconstructed from headings"
        if skipped:
            src["newer_versions_not_available_as_text"] = skipped
            print(f"  WARN newer version(s) not available as English XHTML, used {celex}: {', '.join(skipped)}", file=sys.stderr)
    elif m["source"] == "uk-leg":
        url = f"https://www.legislation.gov.uk/{m['path']}/data.xml"
        raw = fetch(url)
        doc, effects = parse_uk(raw, m["title"])
        modified = re.search(rb"<dc:modified>([^<]+)", raw)
        src = {"url": f"https://www.legislation.gov.uk/{m['path']}", "fetched_from": url, "licence": UK_LICENCE,
               "version": "revised (latest available)" + (f", publisher updated {modified.group(1).decode()}" if modified else ""),
               "unapplied_effects": len(effects)}
    else:
        import importlib
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        try:
            mod = importlib.import_module("law_sources." + m["source"].replace("-", "_"))
        except ModuleNotFoundError as e:
            raise SystemExit(f"unknown source {m['source']!r}: no scripts/law_sources/{m['source'].replace('-', '_')}.py") from e
        doc, src, raw, effects = mod.fetch_parse(m)
    src.update({"id": m["id"], "regime": m["regime"], "title": m["title"], "retrieved": now,
                "sha256": hashlib.sha256(raw).hexdigest(), "counts": count(doc)})
    (out / "tree.json").write_text(json.dumps({"source": src, "tree": doc}, ensure_ascii=False, indent=0), encoding="utf-8")
    (out / "text.md").write_text(to_md(doc, m["title"], src), encoding="utf-8")
    if effects:
        (out / "unapplied-effects.json").write_text(json.dumps(effects, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "source.json").write_text(json.dumps(src, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import kb as kbmod
    kbmod.write_text_js({"id": m["id"], "tree": doc, "rules": {}})
    return src


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    man = load_manifest()
    if a.list:
        for m in man:
            s = LAWS / m["id"] / "source.json"
            v = json.loads(s.read_text()).get("version") if s.exists() else "not imported"
            print(f"  {m['id']:28} {m['regime']:12} {v}")
        return 0
    todo = [m for m in man if not a.ids or m["id"] in a.ids]
    unknown = set(a.ids) - {m["id"] for m in man}
    if unknown:
        sys.exit(f"unknown instrument(s): {', '.join(sorted(unknown))}")
    rc = 0
    for m in todo:
        print(f"importing {m['id']} ...", flush=True)
        try:
            s = import_one(m)
            print(f"  {s['version']} · {s['counts']}")
        except Exception as e:  # noqa: BLE001
            print(f"  FAILED: {e}", file=sys.stderr)
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
