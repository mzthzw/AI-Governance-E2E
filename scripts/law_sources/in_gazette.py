"""Indian Acts and Rules from the official PDFs published by the Ministry of Electronics and
Information Technology (meity.gov.in): Gazette of India prints and MeitY's updated
(consolidated) texts.

Manifest keys:
  pdf_url    the PDF on meity.gov.in
  page_url   optional landing page to cite as `url` (defaults to pdf_url)
  kind       act    sections with marginal headings ("4. (1) ...", heading in the margin)
             rules  rules with inline headings ("4. Heading.— (1) ...")
  start      regex: parsing starts at the first line matching it (e.g. the English text of a
             bilingual Gazette)
  end        regex: parsing stops at the first line matching it after start
  margin     [left, right] x limits (PDF points) of the text column; words outside are
             a marginal note (headings of sections, citations of other Acts)
  footnotes  true to collect footnotes (smaller type at the foot of a page) into src
  version, gazette, note   descriptive strings copied into source.json

The PDF is converted with `pdftotext -bbox` (poppler) and rebuilt from word positions:
running heads, page numbers, Hindi lines, signatures and printer imprints are dropped;
superscript footnote markers are removed; tables in schedules are rebuilt by column.
Sections/rules -> section, sub-sections/sub-rules -> paragraph (clauses stay in the text),
schedules -> schedule with numbered items (or table rows) as paragraphs.
"""
from __future__ import annotations

import collections
import html
import re
import subprocess
import tempfile
from pathlib import Path

from law_import import clean, fetch, node, slug

LICENCE = ("Text of an Indian statute / statutory rules as published by the Government of India (Ministry of "
           "Electronics and Information Technology; Gazette of India). Reproduction or publication of any Act of a "
           "legislature, or of any rule or order made under it, is not an infringement of copyright under section "
           "52(1)(q) of the Copyright Act, 1957, unless the reproduction or publication is prohibited; this is a "
           "statutory exception, not a licence. Reformatted from the PDF; only the Gazette of India text is authoritative.")

DEV = re.compile(r"[ऀ-ॿ]")
ORD = ("THE", "FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH", "NINTH", "TENTH")
SCHED = re.compile(r"^(?:(%s)\s+)?SCHEDULE$" % "|".join(ORD))
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12}


# --------------------------------------------------------------------------- PDF -> lines

def _pages(pdf: bytes):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "in.pdf"
        p.write_bytes(pdf)
        out = subprocess.run(["pdftotext", "-bbox", str(p), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    pages = []
    for pg in re.split(r"<page ", out)[1:]:
        w, h = map(float, re.search(r'width="([\d.]+)" height="([\d.]+)"', pg).groups())
        words = [(float(a), float(b), float(c), float(e), html.unescape(t)) for a, b, c, e, t in
                 re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', pg)]
        pages.append((w, h, words))
    return pages


def _join(words) -> str:
    t, px = "", None
    for w in sorted(words, key=lambda w: w[0]):
        if px is not None and w[0] - px > 0.5:
            t += " "
        t += w[4]
        px = w[2]
    return t


def _lines(words, tol=3.5):
    ls = []
    for w in sorted(words, key=lambda w: (w[1], w[0])):
        for l in ls:
            if abs(l["y"] - w[1]) <= tol or abs(l["yb"] - w[3]) <= 1.0:
                l["w"].append(w)
                break
        else:
            ls.append({"y": w[1], "yb": w[3], "w": [w]})
    out = []
    for l in ls:
        ws = sorted(l["w"], key=lambda w: w[0])
        h = collections.Counter(round(w[3] - w[1]) for w in ws).most_common(1)[0][0]
        out.append({"y": min(w[1] for w in ws), "x0": ws[0][0], "x1": ws[-1][2], "h": h, "t": _join(ws), "w": ws})
    out.sort(key=lambda l: l["y"])
    return out


HEADER = re.compile(r"GAZETTE OF INDIA|^\[?PART II\s*[—–-]\s*SEC|^SEC\. ?\d|^\d{1,3}$|^\[भाग|रािपत्र|^Uploaded by|^UPLOADED BY|Digitally signed|^Date: \d{4}|^MGIPMRND")


def _stream(m: dict, pdf: bytes):
    """Body lines in reading order (with page index), plus marginal note lines and footnotes."""
    pages = _pages(pdf)
    allh = collections.Counter(round(w[3] - w[1]) for _w, _h, ws in pages for w in ws if not DEV.search(w[4]))
    body_h = allh.most_common(1)[0][0]
    ml, mr = (m.get("margin") or [0, 10000])
    start, end = re.compile(m["start"]) if m.get("start") else None, re.compile(m["end"]) if m.get("end") else None
    started, ended = start is None, False
    body, margin, notes = [], [], []
    for pi, (pw, ph, words) in enumerate(pages):
        if ended:
            break
        words = [w for w in words if not (w[4].isdigit() and (w[3] - w[1]) < 0.8 * body_h)]   # superscript markers
        bw = [w for w in words if ml <= w[0] < mr]
        mw = [w for w in words if not (ml <= w[0] < mr)]
        for l in _lines(bw):
            t = clean(l["t"])
            if not t or DEV.search(t) and len(DEV.findall(t)) > len(t) / 4:
                continue
            if l["y"] < 90 and HEADER.search(t) or HEADER.search(t) and not t.startswith(("(", "[")) and len(t) < 90:
                continue
            if m.get("footnotes") and l["h"] < body_h - 1 and l["y"] > ph * 0.45:
                if re.match(r"^(\d+\s+)?(Ins\.|Subs\.|Omitted|Vide|Added|Renumbered|Inserted|Substituted|The words)", t) or not notes:
                    notes.append(re.sub(r"^\d+\s+", "", t))
                else:
                    notes[-1] += " " + t
                continue
            if not started:
                if start.search(t):
                    started = True
                else:
                    continue
            if end and end.search(t):
                ended = True
                break
            l["t"], l["p"] = t, pi
            body.append(l)
        if started:
            for l in _lines(mw):
                t = clean(l["t"])
                if t and not HEADER.search(t) and not DEV.search(t):
                    margin.append({"p": pi, "y": l["y"], "t": t})
    return body, margin, notes


# --------------------------------------------------------------------------- lines -> tree

def _tc(s: str) -> str:
    small = {"of", "and", "the", "to", "in", "be", "by", "for", "on", "or", "a", "an"}
    out = []
    for k, w in enumerate(s.split()):
        lw = w.lower()
        if re.fullmatch(r"[IVXL]+", w):
            out.append(w)
        elif k and lw in small:
            out.append(lw)
        else:
            out.append(w[:1] + w[1:].lower())
    return " ".join(out)


def _num(s: str) -> tuple[int, str]:
    mm = re.match(r"(\d+)([A-Z]*)", s)
    return (int(mm.group(1)), mm.group(2)) if mm else (0, "")


def _append(nd: dict, t: str) -> None:
    if not nd["text"]:
        nd["text"] = t
    elif re.match(r"^(\(([a-z]{1,3}|[ivxl]+|[A-Z])\)|Explanation|Illustration|Provided|Note|\d+\.\s)", t) or nd["text"].endswith((":", ":—", "—", ";", ";—")):
        nd["text"] += "\n" + t
    elif nd["text"].endswith("-") and not nd["text"].endswith("--"):
        nd["text"] += t
    else:
        nd["text"] += " " + t


def _table_rows(lines: list[dict], header: list[dict]) -> tuple[list[str], list[list[str]]]:
    """Header cells and rows of a ruled table: column gutters from the word coverage of the
    block; rows start at a line whose first word is a serial number ("1."). Rows may run
    across pages."""
    def ws(ls):
        return [(w[0], w[1] + l["p"] * 2000, w[2], w[3] + l["p"] * 2000, w[4]) for l in ls for w in l["w"]]
    words = ws(lines) + ws(header)
    if not words:
        return [], []
    lo, hi = int(min(w[0] for w in words)), int(max(w[2] for w in words)) + 1
    cov = [0] * (hi - lo + 2)
    for w in words:
        for x in range(int(w[0]) - lo, int(w[2]) - lo + 1):
            cov[x] = 1
    gutters, run = [], None
    for i, c in enumerate(cov + [1]):
        if not c and run is None:
            run = i
        elif c and run is not None:
            if i - run >= 4:
                gutters.append(lo + (run + i) / 2)
            run = None

    def cells(wlist):
        cols = [[] for _ in range(len(gutters) + 1)]
        for w in wlist:
            cols[sum(1 for g in gutters if w[0] > g)].append(w)
        out = []
        for c in cols:
            ls = _lines(c, tol=2.5)
            out.append(clean(" ".join(x["t"] for x in ls)).replace("- ", "-") if ls else "")
        return [c for c in out if c]

    rows, cur = [], None
    for l in lines:
        first = l["w"][0][4]
        if re.fullmatch(r"\d+\.", first) and l["x0"] - lo < 30:
            cur = []
            rows.append(cur)
        if cur is not None:
            cur.append(l)
    return cells(ws(header)), [cells(ws(r)) for r in rows]


def parse(m: dict, body: list[dict], margin: list[dict], title: str) -> dict:
    kind = m.get("kind", "rules")
    doc = node("root", "act", heading=title)
    used = {"root"}

    def uid(b):
        i, n = b, 2
        while i in used:
            i = f"{b}-{n}"
            n += 1
        used.add(i)
        return i

    container = doc          # chapter / part
    cur_part = None
    sched = None             # schedule node
    spart = None             # part inside a schedule
    unit = sub = None
    last_unit = (0, "")
    last_sub = 0
    starts = []              # (page, y, unit) for marginal headings
    intro = doc
    table: list[dict] | None = None
    thead: list[dict] = []
    i = 0
    unit_re = re.compile(r"^(\d+[A-Z]*)\.\s+(.*)$")
    rule_re = re.compile(r"^\[?(\d+[A-Z]*)\.\s*([A-Z\[].{1,200}?)\s*[.:]?\s*[—–]+\s*(.*)$")
    sub_re = re.compile(r"^(\[?)\((\d+[A-Z]?)\)\s*(.*)$")

    def flush_table():
        nonlocal table, thead
        if table:
            tgt = spart or sched
            head, rows = _table_rows(table, thead)
            if head:
                _append(tgt, " | ".join(head))
            for r in rows:
                n0 = r[0].rstrip(".") if re.fullmatch(r"\d+\.", r[0]) else str(len(tgt["children"]) + 1)
                tgt["children"].append(node(uid(f"{tgt['id']}.para-{slug(n0)}"), "paragraph", num=n0, text=" | ".join(r[1:])))
        table, thead = None, []

    while i < len(body):
        l = body[i]
        t = l["t"]
        nxt = body[i + 1]["t"] if i + 1 < len(body) else ""
        # ---------------------------------------------------- schedules
        ms = SCHED.match(t)
        if ms:
            flush_table()
            n = ms.group(1)
            num = "" if n in (None, "THE") else str(ORD.index(n))
            sched = node(uid(f"sch-{num or '1'}" if num else "sch"), "schedule", num=t.title().replace("The ", ""))
            doc["children"].append(sched)
            spart, unit, sub = None, None, None
            if nxt.startswith("[See"):
                sched["heading"] = nxt.strip("[]")
                i += 1
            i += 2 if False else 1
            continue
        if sched is not None:
            mp = re.fullmatch(r"PART ([A-Z]{1,4})", t)
            if mp:
                flush_table()
                head = nxt if nxt and not re.match(r"^\d+\.", nxt) and len(nxt) < 120 else ""
                spart = node(uid(f"{sched['id']}.part-{mp.group(1).lower()}"), "part", num=f"Part {mp.group(1)}", heading=clean(head))
                sched["children"].append(spart)
                unit = None
                i += 2 if head else 1
                if head and i < len(body) and len(body[i]["t"]) < 30 and body[i]["t"][:1].islower():
                    spart["heading"] += " " + body[i]["t"]     # heading wrapped onto a second line
                    i += 1
                continue
            if table is not None:
                if re.match(r"^(Note|\[F\.|————)", t):
                    flush_table()
                else:
                    table.append(l)
                    i += 1
                    continue
            if re.fullmatch(r"\(1\)\s+\(2\)(\s+\(\d+\))*", t):
                table = []
                i += 1
                continue
            if any(re.fullmatch(r"\(1\)\s+\(2\).*", x["t"]) for x in body[i + 1:i + 5]) and not t.startswith(("[See", "PART")) \
                    and not unit_re.match(t) and len(t) < 160:
                thead.append(l)              # table column headings
                i += 1
                continue
            mi = unit_re.match(t)
            tgt = spart or sched
            if mi and l["x0"] < min(x["x0"] for x in body[max(0, i - 5):i + 5]) + 12:
                unit = node(uid(f"{tgt['id']}.para-{slug(mi.group(1))}"), "paragraph", num=mi.group(1), text=mi.group(2))
                tgt["children"].append(unit)
                i += 1
                continue
            _append(unit or tgt, t)
            i += 1
            continue
        # ---------------------------------------------------- appendix (annex)
        if re.fullmatch(r"APPENDIX(?: [IVXL]+)?", t):
            head = nxt if nxt and nxt.upper() == nxt and len(nxt) < 80 else ""
            unit = node(uid(f"appendix{('-' + slug(t.split()[1])) if ' ' in t else ''}"), "annex", num=t.title(), heading=_tc(head))
            doc["children"].append(unit)
            sub, last_sub = None, 0
            last_unit = (10 ** 6, "")
            i += 2 if head else 1
            continue
        # ---------------------------------------------------- chapters / parts
        mc = re.fullmatch(r"(CHAPTER|PART) ?([IVXL]+[A-Z]?)", t)
        if mc:
            heads = []
            j = i + 1
            while j < len(body) and body[j]["t"].upper() == body[j]["t"] and not unit_re.match(body[j]["t"]) and len(heads) < 3:
                heads.append(body[j]["t"])
                j += 1
            k = "chapter" if mc.group(1) == "CHAPTER" else "part"
            host = cur_part if (k == "chapter" and cur_part is not None) else doc
            pre = f"{host['id']}." if host is not doc else ""
            container = node(uid(f"{pre}{'chap' if k == 'chapter' else 'part'}-{mc.group(2).lower()}"), k,
                             num=f"{mc.group(1).title()} {mc.group(2)}", heading=_tc(clean(" ".join(heads))))
            host["children"].append(container)
            if k == "part":
                cur_part = container
            unit = sub = None
            i = j
            continue
        # ---------------------------------------------------- sections / rules
        extra = 0
        if kind == "rules" and re.match(r"^\[?\d+[A-Z]*\.\s*[A-Z\[]", t) and not re.search(r"[—–]", t):
            while extra < 2 and i + extra + 1 < len(body) and not re.search(r"[—–]", t):
                extra += 1
                t = t + " " + body[i + extra]["t"]
        mu = (rule_re if kind == "rules" else unit_re).match(t)
        alt = re.match(r"^\[?(\d+[A-Z]*)\.\s*\(1\)\s*([A-Z][^:—–]{3,100}):\s*(.*)$", t) if kind == "rules" else None
        if alt:
            t, extra = l["t"], 0
            mu = re.match(r"^(.*)$", "")  # placeholder replaced below
            mu = alt
        if not mu:
            t, extra = l["t"], 0
        if mu:
            n = _num(mu.group(1))
            ok = (n[0] == last_unit[0] + 1 and not n[1]) or (n[0] == last_unit[0] and n[1] > last_unit[1]) or (n[0] == last_unit[0] + 1 and n[1]) or (last_unit == (0, "") and n[0] == 1)
            if kind == "act" and l["x0"] < (m.get("margin") or [0])[0] + 12:
                ok = False
            if ok:
                last_unit = n
                head = mu.group(2).rstrip(" .") if kind == "rules" else ""
                rest = mu.group(3) if kind == "rules" else mu.group(2)
                unit = node(uid(f"{'s' if kind == 'act' else 'r'}-{slug(mu.group(1))}"), "section",
                            num=f"{'s.' if kind == 'act' else 'r.'} {mu.group(1)}", heading=head)
                container["children"].append(unit)
                starts.append((l["p"], l["y"], unit))
                sub, last_sub = None, 0
                ms2 = sub_re.match(rest)
                if alt:
                    sub = node(uid(f"{unit['id']}.1"), "paragraph", num="(1)", text=rest)
                    unit["children"].append(sub)
                    last_sub = 1
                elif ms2 and ms2.group(2) == "1":
                    sub = node(uid(f"{unit['id']}.1"), "paragraph", num="(1)", text=ms2.group(1) + ms2.group(3))
                    unit["children"].append(sub)
                    last_sub = 1
                elif rest:
                    unit["text"] = rest
                i += 1 + extra
                continue
            t, extra = l["t"], 0
        if unit is not None:
            mss = sub_re.match(t)
            prev_end = (sub or unit)["text"].rstrip()[-1:] if (sub or unit)["text"].strip() else "."
            if mss:
                sn, body_t = _num(mss.group(2)), mss.group(3)
            if mss and body_t[:1] and (body_t[0].isupper() or body_t[0] in "“‘\"[" or prev_end in ".;:") and \
                    (sn[0] == last_sub + 1 or (sn[0] == last_sub and sn[1])):
                last_sub = sn[0]
                sub = node(uid(f"{unit['id']}.{slug(mss.group(2))}"), "paragraph", num=f"({mss.group(2)})", text=mss.group(1) + body_t)
                unit["children"].append(sub)
                i += 1
                continue
            _append(sub or unit, t)
        else:
            _append(intro if container is doc else container, t)
        i += 1
    flush_table()

    # marginal headings: a block of margin lines starting level with a section's first line
    if kind == "act":
        blocks, cur = [], None
        for ml in margin:
            if cur and ml["p"] == cur["p"] and ml["y"] - cur["ylast"] < 14:
                cur["t"] += " " + ml["t"]
                cur["ylast"] = ml["y"]
            else:
                cur = {"p": ml["p"], "y": ml["y"], "ylast": ml["y"], "t": ml["t"]}
                blocks.append(cur)
        for p, y, u in starts:
            b = next((b for b in blocks if b["p"] == p and abs(b["y"] - y) < 7), None)
            if b:
                hd = re.sub(r"\b(\d+ )?of \d{4}\.", "", b["t"])
                u["heading"] = clean(hd).rstrip(".").replace("- ", "-")

    # schedules with text but no items: one paragraph holding the text, so the schedule is reviewable
    def fix(n):
        for c in n["children"]:
            fix(c)
        if n["type"] in ("schedule", "part") and n["text"] and not n["children"] and (n["type"] == "schedule" or sched is not None):
            n["children"].append(node(uid(f"{n['id']}.text"), "paragraph", num=n["num"] or "text", text=n["text"]))
            n["text"] = ""
        n["text"] = clean(n["text"])
    fix(doc)
    return doc


def fetch_parse(m: dict):
    raw = fetch(m["pdf_url"], timeout=180)
    body, margin, notes = _stream(m, raw)
    tree = parse(m, body, margin, m.get("title", ""))
    src = {"url": m.get("page_url") or m["pdf_url"], "fetched_from": m["pdf_url"], "version": m.get("version", "as published"),
           "licence": LICENCE, "format": "PDF converted with pdftotext -bbox; structure rebuilt from layout"}
    for k in ("gazette", "note"):
        if m.get(k):
            src[k] = m[k]
    if notes:
        src["footnotes"] = notes
    if m.get("margin"):
        src["marginal_citations"] = "Marginal citations of other Acts (e.g. '24 of 1997.') are omitted; marginal headings are used as section headings."
    return tree, src, raw, []
