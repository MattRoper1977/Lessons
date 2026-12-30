#!/usr/bin/env python3
"""Clean build artefacts out of exported lesson files, in place.

The lesson exports (PDF, Word, PowerPoint, web page) were baked by an outside
authoring tool that is not in this repository, so this tool rewrites the
exported files directly. Rules live in rules.py. What it does:

  A  [SYS] / [AWARD] / [QUAL] anonymisation tokens -> plain wording
  B  spreadsheet row/cell locators, git revisions and authoring paths -> gone
  C  the blank "Version ______" footer stamp -> removed on pupil pages,
     replaced by the marking-code key on staff pages
  E  marking codes on pupil text -> plain wording (staff guidance keeps them)

Usage:
  python3 tools/export_clean/clean_exports.py FILE_OR_DIR ... [--dry-run]

Each changed file is listed with its old and new SHA-256. A folder's
SHA256SUMS.txt is updated for any file it lists. Needs pymupdf (PDF only).
"""
import argparse
import hashlib
import io
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules  # noqa: E402

EXTS = (".pdf", ".docx", ".pptx", ".html")


def sha(b):
    return hashlib.sha256(b).hexdigest()


# ---------------------------------------------------------------- XML (docx/pptx)
T_RE = {
    "w": re.compile(r"(<w:t(?:\s[^>]*)?>)([^<]*)(</w:t>)"),
    "a": re.compile(r"(<a:t(?:\s[^>]*)?>)([^<]*)(</a:t>)"),
}
P_RE = {
    "w": re.compile(r"<w:p[ >].*?</w:p>", re.S),
    "a": re.compile(r"<a:p>.*?</a:p>|<a:p [^>]*>.*?</a:p>", re.S),
}


def _unesc(s):
    return s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'").replace("&amp;", "&")


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def clean_paragraph_xml(pxml, ns, kind):
    """Apply rules across the runs of one paragraph, keeping run formatting."""
    parts = list(T_RE[ns].finditer(pxml))
    if not parts:
        return pxml
    texts = [_unesc(m.group(2)) for m in parts]
    changed = False
    for _ in range(60):
        full = "".join(texts)
        hit = rules.rule_matches(full, kind)
        if not hit:
            break
        s, e, repl = hit
        changed = True
        off = 0
        placed = False
        for i, t in enumerate(texts):
            a, b = off, off + len(t)
            if not placed and (a <= s < b or (s == b and i == len(texts) - 1) or (s == a == b)):
                keep_tail = t[e - a:] if e <= b else ""
                texts[i] = t[:s - a] + repl + keep_tail
                placed = True
            elif placed and a < e:
                texts[i] = t[min(len(t), e - a):] if e < b else ""
            off = b
    if not changed:
        return pxml
    out, last = [], 0
    for m, t in zip(parts, texts):
        open_tag = m.group(1)
        if ns == "w" and "xml:space" not in open_tag:
            open_tag = '<w:t xml:space="preserve">'
        out.append(pxml[last:m.start()] + open_tag + _esc(t) + m.group(3))
        last = m.end()
    out.append(pxml[last:])
    return "".join(out)


def key_runs_docx(key, half_points):
    runs = []
    rpr = ('<w:rPr><w:rFonts w:ascii="Liberation Sans" w:hAnsi="Liberation Sans"/>{b}'
           '<w:color w:val="{c}"/><w:sz w:val="{s}"/></w:rPr>')
    head = key[0][0]
    runs.append('<w:r>' + rpr.format(b="<w:b/>", c="000000", s=half_points)
                + '<w:t xml:space="preserve">' + _esc(head) + ' </w:t></w:r>')
    for i, (code, label) in enumerate(key[1:]):
        sep = "" if i == len(key) - 2 else " · "
        runs.append('<w:r>' + rpr.format(b="<w:b/>", c="000000", s=half_points)
                    + '<w:t xml:space="preserve">' + _esc(code) + '</w:t></w:r>')
        runs.append('<w:r>' + rpr.format(b="", c="475569", s=half_points)
                    + '<w:t xml:space="preserve"> ' + _esc(label) + sep + '</w:t></w:r>')
    return ('<w:p><w:pPr><w:spacing w:before="40" w:after="0"/></w:pPr>'
            + "".join(runs) + '</w:p>')


def clean_ooxml(data, path):
    zin = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    changed = False
    is_docx = path.endswith(".docx")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            raw = zin.read(info.filename)
            n = info.filename
            new = raw
            if is_docx and re.match(r"word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml$", n):
                ns, kind = "w", rules.kind_for(path)
            elif not is_docx and re.match(r"ppt/slides/slide\d+\.xml$", n):
                ns, kind = "a", rules.kind_for(path)
            elif not is_docx and re.match(r"ppt/notesSlides/notesSlide\d+\.xml$", n):
                ns, kind = "a", "staff"
            else:
                ns = None
            if ns:
                x = raw.decode("utf-8")
                y = x
                if ns == "w":
                    y = _docx_version(y, path, kind)
                y = P_RE[ns].sub(lambda m: clean_paragraph_xml(m.group(0), ns, kind), y)
                if y != x:
                    new = y.encode("utf-8")
                    changed = True
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zout.writestr(zi, new)
    return out.getvalue() if changed else data


def _docx_version(x, path, kind):
    """C: the footer reads 'Made from the web lesson CODE<br/>Version ______'."""
    pat = re.compile(r"<w:br/><w:t(?:\s[^>]*)?>Version\s*_{3,}</w:t></w:r></w:p>")
    if kind == "pupil":
        return pat.sub("</w:r></w:p>", x)
    key = rules.key_for(path)
    hp = 15 if key is rules.KEY_COVER else 16
    return pat.sub(lambda m: "</w:r></w:p>" + key_runs_docx(key, hp), x)


# ---------------------------------------------------------------- HTML
SKIP_BLOCK = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>)", re.S | re.I)
STAFF_HINT = re.compile(r"self-edit|feedback codes|read-back \(\?\)|Record actual|Use (?:actual|genuine)")


def clean_html(data, path):
    t = data.decode("utf-8")
    pieces = SKIP_BLOCK.split(t)
    for i in range(0, len(pieces), 2):
        def fix(m):
            txt = m.group(1)
            if STAFF_HINT.search(_unesc(txt)):
                kind = "staff"
            else:
                kind = "pupil"
            new = rules.clean_text(_unesc(txt), kind)
            return ">" + (_esc(new) if new != _unesc(txt) else txt) + "<"
        pieces[i] = re.sub(r">([^<>]+)<", fix, pieces[i])
    out = "".join(pieces)
    # a label left with nothing after it once its locators are gone
    out = re.sub(r"(?:\s*\u00b7\s*)?<(b|strong)>(?:Trace|SoW):</\1>\s*(?=</)", "", out)
    return out.encode("utf-8") if out != t else data


# ---------------------------------------------------------------- PDF
# The PDFs are tagged, and every paragraph carries an /ActualText copy of its
# words, so text extraction cannot be trusted to show where lines are. This
# part works on the page content streams directly. Each paragraph is one
# BT ... ET block of "(line) Tj T*" lines in a single font; a changed
# paragraph is re-wrapped with the font's own /Widths so it keeps its look,
# and never takes more lines than it had (it is squeezed horizontally with Tz
# instead, down to 85%).

LIT = rb"\((?:\\.|[^\\)])*\)"
SIMPLE_BT = re.compile(
    rb"(?P<head>\s*1 0 0 1 (?P<x>-?[\d.]+) (?P<y>-?[\d.]+) Tm\s*"
    rb"(?:(?:-?[\d.]+ Tw|[\d.]+ TL|(?:[\d.]+ ){3}rg|[\d.]+ g)\s*)*"
    rb"/(?P<font>\S+) (?P<size>[\d.]+) Tf\s*(?:(?P<lead>[\d.]+) TL\s*)?)"
    rb"(?P<lines>(?:(?:-?[\d.]+ Tw\s*)?(?:" + LIT + rb"\s*Tj\s*)+T\*\s*)+)$", re.S)
# one output line: optional word spacing, then one or more literals (the
# generator splits a line at apostrophes), then T*
LINE_LIT = re.compile(rb"(?:(-?[\d.]+) Tw\s*)?((?:" + LIT + rb"\s*Tj\s*)+)T\*")
LIT_RE = re.compile(LIT)
BT_RE = re.compile(rb"\bBT\b(.*?)\bET\b", re.S)
AT_RE = re.compile(rb"/ActualText\s*<([0-9A-Fa-f\s]+)>")
PAGE_W = 595.276
ASCII_FALLBACK = {"’": "'", "‘": "'", "“": '"', "”": '"',
                  "—": "-", "–": "-", " ": " ", "…": "..."}


def _lit_decode(lit):
    s, out, i = lit[1:-1], bytearray(), 0
    while i < len(s):
        ch = s[i]
        if ch == 0x5C:  # backslash
            i += 1
            e = s[i:i + 1]
            if e and e in b"01234567":
                j = i
                while j < len(s) and j < i + 3 and s[j:j + 1] in b"01234567":
                    j += 1
                out.append(int(s[i:j], 8) & 255)
                i = j
                continue
            out += {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}.get(e, e)
            i += 1
            continue
        out.append(ch)
        i += 1
    return bytes(out)


def _lit_encode(codes):
    out = bytearray(b"(")
    for c in codes:
        if c in (0x28, 0x29, 0x5C):
            out += b"\\" + bytes([c])
        elif c < 32 or c > 126:
            out += b"\\%03o" % c
        else:
            out.append(c)
    return bytes(out + b")")


class FontMap:
    """code <-> unicode and widths for one simple font on a page."""

    def __init__(self, doc, fxref):
        obj = doc.xref_object(fxref, compressed=False)
        self.ok = False
        self.to_u, self.from_u, self.widths = {}, {}, {}
        fc = re.search(r"/FirstChar (\d+)", obj)
        ws = re.search(r"/Widths \[([^\]]*)\]", obj)
        tu = re.search(r"/ToUnicode (\d+) 0 R", obj)
        if fc and ws:
            first = int(fc.group(1))
            for i, w in enumerate(ws.group(1).split()):
                self.widths[first + i] = float(w)
        if tu:
            cmap = doc.xref_stream(int(tu.group(1))).decode("latin-1")
            for blk in re.findall(r"beginbfchar(.*?)endbfchar", cmap, re.S):
                for a, u in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
                    self._add(int(a, 16), self._hexu(u))
            for blk in re.findall(r"beginbfrange(.*?)endbfrange", cmap, re.S):
                for a, b, u in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
                    base = int(u, 16)
                    for k in range(int(a, 16), int(b, 16) + 1):
                        self._add(k, chr(base + k - int(a, 16)))
        elif "/WinAnsiEncoding" in obj or "/Helvetica" in obj:
            for k in range(32, 256):
                try:
                    self._add(k, bytes([k]).decode("cp1252"))
                except UnicodeDecodeError:
                    pass
            if not self.widths:
                import pymupdf
                f = pymupdf.Font("helv")
                for k, u in self.to_u.items():
                    self.widths[k] = f.text_length(u, fontsize=1000)
        self.ok = bool(self.to_u and self.widths)

    @staticmethod
    def _hexu(h):
        try:
            if len(h) % 4:
                h = h.rjust((len(h) + 3) // 4 * 4, "0")
            return bytes.fromhex(h).decode("utf-16-be", errors="replace")
        except ValueError:
            return "\ufffd"

    def _add(self, code, u):
        self.to_u[code] = u
        self.from_u.setdefault(u, code)

    def decode(self, raw):
        return "".join(self.to_u.get(c, "�") for c in raw)

    def encode(self, text):
        out = []
        for ch in text:
            c = self.from_u.get(ch)
            if c is None:
                ch2 = ASCII_FALLBACK.get(ch)
                c = self.from_u.get(ch2) if ch2 else None
            if c is None or (self.widths.get(c, 0) == 0 and ch != " "):
                return None
            out.append(c)
        return out

    def width(self, text, size):
        codes = self.encode(text)
        if codes is None:
            return None
        return sum(self.widths.get(c, 0) for c in codes) * size / 1000.0


def _wrap(words, fm, size, limit):
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w) if cur else w
        if not cur or fm.width(trial, size) <= limit:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


class PdfReport:
    def __init__(self):
        self.notes = []


def _rewrite_block(body, fonts, kind, notes):
    """Return a new BT body, or None if unchanged."""
    m = SIMPLE_BT.match(body)
    if not m:
        return _rewrite_literals(body, fonts, kind, notes)
    fm = fonts.get(m.group("font").decode())
    if not fm or not fm.ok:
        return None
    size = float(m.group("size"))
    lines = ["".join(fm.decode(_lit_decode(x.group(0))) for x in LIT_RE.finditer(l.group(2)))
             for l in LINE_LIT.finditer(m.group("lines"))]
    text = re.sub(r"\s+", " ", " ".join(l.strip() for l in lines)).strip()
    if rules.VERSION_RE.fullmatch(text):
        return m.group("head") + b"() Tj T* "
    new = rules.clean_text(text, kind).strip()
    if new == text:
        return None
    if not new:
        return m.group("head") + b"() Tj T* "
    if fm.encode(new) is None:
        notes.append("unencodable: " + new[:80])
        return None
    widths = [fm.width(l.strip(), size) or 0 for l in lines]
    lo = max(widths)
    uppers = []
    for i in range(len(lines) - 1):
        nxt = lines[i + 1].strip().split(" ")[0]
        w = fm.width(lines[i].strip() + " " + nxt, size)
        if w:
            uppers.append(w)
    x = float(m.group("x"))
    if uppers:
        limit = max(lo, min(uppers) - 0.25)
    else:
        limit = max(lo, PAGE_W - 80 - max(x, 0))
    tz = 100
    # The widest original line is a width we know fits the box; only reach
    # towards the upper bound when the text would otherwise need more lines.
    out_lines = _wrap(new.split(" "), fm, size, lo)
    if len(out_lines) > len(lines):
        out_lines = _wrap(new.split(" "), fm, size, limit)
    else:
        limit = lo
    while len(out_lines) > len(lines) and tz > 85:
        tz -= 1
        out_lines = _wrap(new.split(" "), fm, size, limit * 100.0 / tz)
    if len(out_lines) > len(lines):
        notes.append("grew %d->%d lines: %s" % (len(lines), len(out_lines), new[:60]))
    head = m.group("head")
    head = re.sub(rb"-?[\d.]+ Tw\s*", b"", head)
    parts = [head, b"0 Tw "]
    if tz != 100:
        parts.append(b"%d Tz " % tz)
    for ln in out_lines:
        parts.append(_lit_encode(fm.encode(ln)) + b" Tj T* ")
    if tz != 100:
        parts.append(b"100 Tz ")
    return b"".join(parts)


def _rewrite_literals(body, fonts, kind, notes):
    """Blocks we cannot re-wrap: fix each literal on its own (shrink only)."""
    fm = None
    out, last, changed = [], 0, False
    for t in re.finditer(rb"/(\S+) [\d.]+ Tf|(" + LIT + rb")\s*Tj", body):
        if t.group(1):
            fm = fonts.get(t.group(1).decode())
            continue
        if not fm or not fm.ok:
            continue
        old = fm.decode(_lit_decode(t.group(2)))
        new = rules.clean_text(old, kind)
        if rules.VERSION_RE.fullmatch(new.strip()):
            new = ""
        if new == old:
            continue
        codes = fm.encode(new)
        if codes is None:
            notes.append("unencodable literal: " + new[:60])
            continue
        ow, nw = fm.width(old, 10), fm.width(new, 10)
        if ow and nw and nw > ow + 0.05:
            # would run past its line; leave it for the paragraph fallback
            continue
        out.append(body[last:t.start(2)] + _lit_encode(codes))
        last = t.end(2)
        changed = True
    if not changed:
        return None
    out.append(body[last:])
    return b"".join(out)


def _fix_actualtext(stream, kind):
    def fix(m):
        h = re.sub(rb"\s", b"", m.group(1))
        try:
            s = bytes.fromhex(h.decode()).decode("utf-16")
        except Exception:
            return m.group(0)
        s = s.lstrip("﻿")
        n = rules.clean_text(s, kind)
        if rules.VERSION_RE.fullmatch(n.strip()):
            n = ""
        if n == s:
            return m.group(0)
        return b"/ActualText <" + ("﻿" + n).encode("utf-16-be").hex().upper().encode() + b">"
    return AT_RE.sub(fix, stream)


LAST_NOTES = []


def _line_fallback(page, kind, notes):
    """PDFs from the other generators (CID fonts, no ActualText): fix line by
    line with a redaction and re-set the line in the matching base-14 font.
    Only used for lines the stream pass could not reach."""
    import pymupdf
    fixes = []
    reflows = []
    d = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_PRESERVE_LIGATURES)
    for b in d["blocks"]:
        if b.get("type") != 0:
            continue
        rows = []
        for l in b["lines"]:
            spans = [s for s in l["spans"] if s["text"]]
            if not spans:
                continue
            text = "".join(s["text"] for s in spans)
            new = rules.clean_text(text, kind)
            if rules.VERSION_RE.fullmatch(new.strip()):
                new = ""
            rows.append((l, spans, text, new))
        if not rows:
            continue
        # A sentence the rules match only when the lines are joined (the
        # generator wrapped it), or a line that would no longer fit: re-set
        # the whole paragraph instead of line by line.
        joined = ""
        for _l, _s, t, _n in rows:
            joined += t if joined.endswith("-") and not joined.endswith(" -") or not joined else " " + t
        whole = rules.clean_text(joined, kind)
        per_line = " ".join(n for _l, _s, _t, n in rows if n)
        changed_rows = [r for r in rows if r[2] != r[3]]
        if len(rows) > 1 and (whole != joined) and (
                _norm(whole) != _norm(per_line) or _overflows(changed_rows)):
            reflows.append((b, rows, whole))
            continue
        fixes.extend(changed_rows)
    if not fixes and not reflows:
        return False
    for l, spans, text, new in fixes:
        r = pymupdf.Rect(l["bbox"])
        r.y0 += 0.8
        r.y1 -= 0.8
        page.add_redact_annot(r, fill=False)
    for b, rows, whole in reflows:
        for l, _s, _t, _n in rows:
            r = pymupdf.Rect(l["bbox"])
            r.y0 += 0.8
            r.y1 -= 0.8
            page.add_redact_annot(r, fill=False)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                          graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                          text=pymupdf.PDF_REDACT_TEXT_REMOVE)
    for l, spans, text, new in fixes:
        if not new.strip():
            continue
        s0 = spans[0]
        size = s0["size"]
        bold = "Bold" in s0["font"] or bool(s0["flags"] & 16)
        serif = "Times" in s0["font"]
        fname = ("tibo" if bold else "tiro") if serif else ("hebo" if bold else "helv")
        font = pymupdf.Font(fname)
        width = l["bbox"][2] - l["bbox"][0]
        while font.text_length(new, fontsize=size) > width + 0.5 and size > s0["size"] * 0.85:
            size -= 0.1
        if font.text_length(new, fontsize=size) > width + 0.5:
            notes.append("fallback line longer than original: " + new[:60])
        tw = pymupdf.TextWriter(page.rect, color=_color(s0))
        tw.append(s0["origin"], new, font=font, fontsize=size)
        tw.write_text(page)
    for b, rows, whole in reflows:
        _reflow(page, rows, whole, notes)
    notes.append("fallback lines: %d; paragraphs re-set: %d" % (len(fixes), len(reflows)))
    return True


def _norm(s):
    return re.sub(r"\s+", " ", s).strip()


def _fb_font(span):
    import pymupdf
    bold = "Bold" in span["font"] or bool(span["flags"] & 16)
    serif = "Times" in span["font"]
    return pymupdf.Font(("tibo" if bold else "tiro") if serif else ("hebo" if bold else "helv"))


def _overflows(rows):
    for l, spans, _t, new in rows:
        s0 = spans[0]
        width = l["bbox"][2] - l["bbox"][0]
        if _fb_font(s0).text_length(new, fontsize=s0["size"] * 0.85) > width + 0.5:
            return True
    return False


def _reflow(page, rows, text, notes):
    """Re-set a wrapped paragraph from its first line's origin, keeping the
    original line pitch and line count where the text allows."""
    import pymupdf
    s0 = rows[0][1][0]
    font = _fb_font(s0)
    x0 = min(l["bbox"][0] for l, *_ in rows)
    x1 = max(l["bbox"][2] for l, *_ in rows)
    width = (x1 - x0) * 0.97  # base-14 stand-in can run a touch wider
    ys = [l["spans"][0]["origin"][1] for l, *_ in rows]
    pitch = (ys[-1] - ys[0]) / (len(ys) - 1) if len(ys) > 1 else s0["size"] * 1.2
    size = s0["size"]
    words = text.split()
    while True:
        lines = _wrap_plain(words, font, size, width)
        if len(lines) <= len(rows) or size <= s0["size"] * 0.85:
            break
        size -= 0.1
    if len(lines) > len(rows):
        notes.append("re-set paragraph needs %d lines, had %d: %s" % (len(lines), len(rows), text[:50]))
    tw = pymupdf.TextWriter(page.rect, color=_color(s0))
    for i, ln in enumerate(lines):
        tw.append((x0, ys[0] + i * pitch), ln, font=font, fontsize=size)
    tw.write_text(page)


def _wrap_plain(words, font, size, limit):
    lines, cur = [], ""
    for w in words:
        t = w if not cur else cur + " " + w
        if cur and font.text_length(t, fontsize=size) > limit:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def _color(span):
    c = span["color"]
    return ((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255


def clean_pdf(data, path):
    import pymupdf
    doc = pymupdf.open(stream=data, filetype="pdf")
    kind = rules.kind_for(path)
    changed = False
    notes = []
    for page in doc:
        fonts = {}
        for fx, _ext, _typ, _base, name, _enc in page.get_fonts():
            fonts[name] = FontMap(doc, fx)
        key_spots = []
        if kind != "pupil" and "Key:" not in page.get_text():
            key_spots = [r for r in page.search_for("Version ______")
                         if "Version" in page.get_textbox(r + (-1, -1, 1, 1))]
        for xref in page.get_contents():
            s = doc.xref_stream(xref)

            def fix_bt(m):
                nb = _rewrite_block(m.group(1), fonts, kind, notes)
                return m.group(0) if nb is None else b"BT" + nb + b"ET"
            ns = BT_RE.sub(fix_bt, s)
            ns = _fix_actualtext(ns, kind)
            if ns != s:
                doc.update_stream(xref, ns)
                changed = True
        if _line_fallback(page, kind, notes):
            changed = True
        for ln in page.get_links():
            uri = ln.get("uri")
            target = rules.clean_uri(uri) if uri else uri
            if target != uri:
                ln["uri"] = target
                page.update_link(ln)
                changed = True
        for r in key_spots:
            _write_key(page, rules.key_for(path), (r.x0, r.y0, r.x1, r.y1),
                       {"origin": (r.x0, r.y1 - 3)})
    # struct-tree objects can carry /ActualText or /Alt too
    for xref in range(1, doc.xref_length()):
        try:
            if doc.xref_is_stream(xref):
                continue
            obj = doc.xref_object(xref, compressed=False)
        except Exception:
            continue
        if "/ActualText" in obj:
            new = _fix_actualtext(obj.encode("latin-1"), kind).decode("latin-1")
            if new != obj:
                doc.update_object(xref, new)
                changed = True
    # document title: drop the internal file code, e.g. "Title (CODE_P2_TA_Brief)"
    meta = dict(doc.metadata or {})
    title = meta.get("title") or ""
    tm = re.search(r"\s*\(([A-Z0-9_]+_[A-Za-z0-9_]+)\)\s*$", title)
    stem = os.path.basename(path)[:-4]
    clean_title = title[:tm.start()] if tm else title
    # only touch the title on a file we are changing anyway, or where the
    # code in it names a different file (e.g. P2 inside an L2 file)
    if tm and (changed or tm.group(1) != stem):
        meta["title"] = clean_title
        doc.set_metadata(meta)
        changed = True
    LAST_NOTES[:] = notes
    if not changed:
        return data
    return doc.tobytes(garbage=1, deflate=True)


def _write_key(page, key, bbox, span0):
    import pymupdf
    bold, reg = pymupdf.Font("hebo"), pymupdf.Font("helv")
    size = 7.5 if key is rules.KEY_COVER else 8.0
    x0 = bbox[0]
    maxx = page.rect.width - 60  # keep clear of the page number
    y = span0["origin"][1] - 2
    tokens = [(key[0][0] + " ", bold, (0, 0, 0))]
    for i, (code, label) in enumerate(key[1:]):
        sep = "" if i == len(key) - 2 else " · "
        tokens.append((code, bold, (0, 0, 0)))
        tokens.append((" " + label + sep, reg, (0x47 / 255, 0x55 / 255, 0x69 / 255)))
    # wrap at token pairs so a code never ends a line apart from its label
    x = x0
    i = 0
    while i < len(tokens):
        group = tokens[i:i + 2] if i else tokens[i:i + 1]
        gw = sum(f.text_length(t, fontsize=size) for t, f, _ in group)
        if x + gw > maxx and x > x0:
            x = x0
            y += size * 1.2
        for t, f, c in group:
            tw = pymupdf.TextWriter(page.rect, color=c)
            tw.append((x, y), t, font=f, fontsize=size)
            tw.write_text(page)
            x += f.text_length(t, fontsize=size)
        i += len(group)


# ---------------------------------------------------------------- driver
def clean_file(path, data):
    if path.endswith(".pdf"):
        return clean_pdf(data, path)
    if path.endswith((".docx", ".pptx")):
        return clean_ooxml(data, path)
    if path.endswith(".html"):
        return clean_html(data, path)
    return data


def update_sums(folder, changes):
    sums = os.path.join(folder, "SHA256SUMS.txt")
    if not os.path.exists(sums):
        return False
    with open(sums, encoding="utf-8", newline="") as handle:
        txt = handle.read()
    new = txt
    for name, old, newh in changes:
        line = re.compile(r"^" + old + r"(?=[ \t]+\*?(?:\./)?" + re.escape(name) + r"\r?$)", re.M)
        new = line.sub(newh, new)
    if new != txt:
        with open(sums, "w", encoding="utf-8", newline="") as handle:
            handle.write(new)
        return True
    return False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--list", help="file with one path per line (adds to paths)")
    ap.add_argument("--legacy-science-folder", help="reviewed old directory name, without slashes")
    a = ap.parse_args(argv)
    rules.set_science_folder(a.legacy_science_folder)
    files = []
    for p in a.paths:
        if os.path.isdir(p):
            for dp, _, fn in os.walk(p):
                files += [os.path.join(dp, f) for f in sorted(fn) if f.endswith(EXTS)]
        elif p.endswith(EXTS):
            files.append(p)
    by_folder = {}
    n = 0
    for f in sorted(files):
        data = open(f, "rb").read()
        new = clean_file(f, data)
        if new == data:
            continue
        n += 1
        print(f"{f}\t{sha(data)}\t{sha(new)}\t{len(data)}\t{len(new)}")
        if f.endswith(".pdf") and LAST_NOTES:
            for note in LAST_NOTES:
                print(f"  NOTE {note}", file=sys.stderr)
        if not a.dry_run:
            open(f, "wb").write(new)
            by_folder.setdefault(os.path.dirname(f), []).append((os.path.basename(f), sha(data), sha(new)))
    for folder, ch in by_folder.items():
        update_sums(folder, ch)
    print(f"changed {n} of {len(files)} files", file=sys.stderr)


if __name__ == "__main__":
    main()
