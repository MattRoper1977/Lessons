#!/usr/bin/env python3
"""Hidden names gate for new and changed download files (r1255, 19 Dec 2026).

Office and PDF files carry text nobody sees on screen: the author and
"last modified by" fields, the company and manager fields, the PDF Author,
Creator and Producer, and XMP copies of them. Spreadsheets, documents and
slide decks also carry their whole text inside zipped XML. Any of these can
hold a person's, school's or place's name long after the visible page has
been cleaned.

For every file this change ADDS or MODIFIES (deletions are never checked):

  .docx .xlsx .pptx  person fields, every docProps value, the file name and
                     the file's text (document, sheets, shared strings,
                     slides, notes, comments, headers, footers)
  .pdf               person fields, every Info/XMP value, the file name
  .txt               the file name and the file's text (checksum lists
                     named SHA256SUMS*.txt only echo other files' names,
                     and each of those names is checked when its own file
                     is added, so their text is not read twice)

Two rules:

  P  person fields (dc:creator, cp:lastModifiedBy, Company, Manager, PDF
     /Author, XMP dc:creator) must be blank or one of the generator
     strings in tools/download_metadata/generators.txt. A person's name is
     refused without anyone having to list it. A "paired:" line in that
     file allows its string only as the exact whole value of an author or
     last-modified field, and only when the file's Application (Office) or
     Producer/Creator (PDF) is that same exact string.
  N  no run of one to three words in any checked value, file name or text
     may match a name in the hashed list that the public words mapper uses
     (assets/catalogue/public-words.js). The names themselves are never
     written down here: only their keys are compared.

Three house rules, shared with the publish hygiene gate so the two never
disagree (the patterns are imported from tools/export_clean/pack_leak_scan.py,
never copied), added 21 Dec 2026 on the ruling of that day:

  C  STAFF_COVER_NAME: a staff member's name. Two sources, either one
     is enough: (a) the hygiene gate's "<Name>_Cover" folder pattern on any
     path segment; (b) a word in the hashed staff key list
     MBM_STAFF_NAME_KEYS, an Actions secret held by the owner (the same
     FNV-1a two-base 16-hex key as the public words list; neither the
     names nor their keys are in the repository since 22 Dec 2026, because
     an unsalted key of a single first name can be reversed by trying
     names). The gate fails closed when the secret is missing. (b) is checked on every folder and file name of ANY added or
     changed file (any case, so "START_HERE_<name>_..." and "<name>-hub"
     are caught), on every metadata value (Office docProps, PDF Info and
     XMP) and on the file text including PDF text, where the word must
     start with a capital ("<Name>'s cover pack").
  T  STAFF_TIMETABLE_SLOT and STAFF_PERIOD_SLOT: a weekday or period with an
     exact clock slot ("Wednesday 10:00-10:40", "P3 11:00-11:40") in the
     text of a checked file, or anywhere in the path of any added or
     changed file.
  L  build leftovers in the text of a checked file: BRACKET_PLACEHOLDER,
     CELL_LOCATOR_LEAK, BUILD_PATH_LEAK, BLANK_VERSION_HEADER,
     BLANK_TEMPLATE_SLOT, GIT_COMMIT_SHA, DRAFT_QA_STATUS.

PDF text is read with pypdf (pinned in the workflow). If a PDF needs reading
and pypdf is missing, the gate cannot run and says so (exit 2): it never
passes a PDF it could not read.

Standard library otherwise. Usage:

  python3 tools/check_download_metadata.py --base origin/main --head HEAD
  python3 tools/check_download_metadata.py --files a.docx b.pdf
  python3 tools/check_download_metadata.py --self-test

Exit 0 = clean, 1 = a finding, 2 = the gate itself could not run.
"""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEAK_SCAN = ROOT / 'tools' / 'export_clean' / 'pack_leak_scan.py'
WORDS_JS = ROOT / 'assets' / 'catalogue' / 'public-words.js'
GENERATORS = ROOT / 'tools' / 'download_metadata' / 'generators.txt'
# The staff key list lives in an Actions secret, never in the tree (ruling 22 Dec 2026).
STAFF_KEYS_ENV = 'MBM_STAFF_NAME_KEYS'
START, END = '/*MBM-PUBLIC-WORDS-RULES*/', '/*END-MBM-PUBLIC-WORDS-RULES*/'
OFFICE = ('.docx', '.xlsx', '.pptx')
CHECKED = OFFICE + ('.pdf', '.txt')
WORD_RE = re.compile(r'[A-Za-z][A-Za-z0-9]*')
MAX_RUN = 3
PERSON_OFFICE = ('dc:creator', 'cp:lastModifiedBy', 'Company', 'Manager')
PERSON_PDF = ('Author',)
TEXT_PARTS = re.compile(
    r'^(word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml'
    r'|xl/(sharedStrings|comments\d*)\.xml|xl/worksheets/sheet\d+\.xml'
    r'|ppt/(slides/slide|notesSlides/notesSlide|comments/comment)\d+\.xml'
    r'|docProps/(core|app|custom)\.xml)$')


# ---------------------------------------------------------------- name keys
def fnv(text, basis):
    h = basis
    for ch in text:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return '%08x' % h


def key(words):
    s = ' '.join(words).lower()
    return fnv(s, 2166136261) + fnv(s, 3735928559)


def load_keys(js_path=WORDS_JS):
    text = Path(js_path).read_text(encoding='utf-8')
    a, b = text.find(START), text.find(END)
    if a < 0 or b < a:
        raise RuntimeError('public words markers missing in ' + str(js_path))
    names = json.loads(text[a + len(START):b]).get('names', {})
    bad = [k for k in names if not re.fullmatch(r'[0-9a-f]{16}', k)]
    if bad or not names:
        raise RuntimeError('public words name keys missing or malformed')
    return set(names)


def load_staff_keys(env=None):
    """The staff keys from the MBM_STAFF_NAME_KEYS secret: 16-hex keys separated by
    spaces, commas or new lines ('#' starts a comment). Fails closed: no secret, an
    empty one or a malformed key stops the gate rather than letting it see nothing."""
    raw = (os.environ if env is None else env).get(STAFF_KEYS_ENV, '')
    keys = set()
    for line in raw.splitlines():
        for word in re.split(r'[\s,]+', line.split('#', 1)[0]):
            if not word:
                continue
            if not re.fullmatch(r'[0-9a-f]{16}', word):
                raise RuntimeError('staff name key malformed')
            keys.add(word)
    if not keys:
        raise RuntimeError('staff name keys missing: the ' + STAFF_KEYS_ENV + ' secret is not set')
    return keys


def staff_hits(text, staff, capital=False):
    """Runs of 1..3 words whose key is a staff key; with capital=True the
    first word must start with a capital letter (text), else any case (paths
    and metadata values)."""
    words = WORD_RE.findall(text)
    n_hits = 0
    for i in range(len(words)):
        if capital and not words[i][0].isupper():
            continue
        for n in range(1, MAX_RUN + 1):
            if i + n <= len(words) and key(words[i:i + n]) in staff:
                n_hits += 1
                break
    return n_hits


def load_house_rules(path=LEAK_SCAN):
    """The C, T and L patterns, imported from the publish hygiene gate."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('mbm_pack_leak_scan', str(path))
    mod = sys.modules.get('mbm_pack_leak_scan')
    if mod is None:
        mod = importlib.util.module_from_spec(spec)
        sys.modules['mbm_pack_leak_scan'] = mod   # its dataclasses look themselves up here
        spec.loader.exec_module(mod)
    return {
        'cover': (mod.STAFF_COVER_SEGMENT_RE, set(mod.GENERIC_COVER_WORDS)),
        'slots': [('STAFF_TIMETABLE_SLOT', mod.TIMETABLE_SLOT_RE), ('STAFF_PERIOD_SLOT', mod.PERIOD_SLOT_RE)],
        'leftovers': [('BRACKET_PLACEHOLDER', mod.BRACKET_PLACEHOLDER_RE), ('CELL_LOCATOR_LEAK', mod.CELL_LOCATOR_RE),
                      ('BUILD_PATH_LEAK', mod.BUILD_PATH_RE), ('BLANK_VERSION_HEADER', mod.BLANK_VERSION_RE),
                      ('BLANK_TEMPLATE_SLOT', mod.BLANK_SLOT_RE), ('GIT_COMMIT_SHA', mod.GIT_SHA_RE),
                      ('DRAFT_QA_STATUS', mod.UNCONFIRMED_RE)],
        'skip_dirs': {d.lower() for d in mod.SKIP_DIRS},
        'staff': load_staff_keys(),
    }


def path_findings(path, house, ref):
    """C and T on the folders and file name of any added or changed path."""
    parts = path.split('/')
    if any(part.lower() in house['skip_dirs'] or part.startswith('.') for part in parts[:-1]):
        return []
    out = []
    regex, generic = house['cover']
    for part in parts:
        m = regex.match(part)
        if (m and m.group(1).lower() not in generic) or staff_hits(part, house['staff']):
            out.append('%s: C STAFF_COVER_NAME in a folder or file name' % ref)
            break
    for code, regex in house['slots']:
        if regex.search(path.replace('_', ' ')):
            out.append('%s: T %s in a folder or file name' % (ref, code))
    return out


def text_findings(text, house, ref):
    out = []
    for family, rules in (('T', house['slots']), ('L', house['leftovers'])):
        for code, regex in rules:
            n = sum(1 for _ in regex.finditer(text))
            if n:
                out.append('%s: %s %s in the file text (%d)' % (ref, family, code, n))
    return out


def pdf_text(data):
    try:
        import pypdf
    except ImportError:
        raise RuntimeError('pypdf is needed to read PDF text')
    reader = pypdf.PdfReader(io.BytesIO(data))
    return '\n'.join((page.extract_text() or '') for page in reader.pages)


PAIRED_FIELDS = ('dc:creator', 'cp:lastModifiedBy', 'dc:creator (second)', 'cp:lastModifiedBy (second)',
                 '/Author', 'xmp dc:creator')


def load_generators(path=GENERATORS):
    plain, paired = set(), set()
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('paired:'):
            paired.add(line[len('paired:'):].strip())
        else:
            plain.add(line.lower())
    return {'plain': plain, 'paired': paired}


def person_ok(field, value, apps, generators):
    if not value or value.lower() in generators['plain']:
        return True
    return field in PAIRED_FIELDS and value in generators['paired'] and value in apps


def name_hits(text, keys):
    """Each listed name found as a run of 1..3 words. Words are joined
    whatever separates them (space, underscore, dot, line break), so
    Some_Name and Some  Name are caught as well as Some Name."""
    words = WORD_RE.findall(text)
    hits = []
    for i in range(len(words)):
        for n in range(1, MAX_RUN + 1):
            if i + n > len(words):
                break
            if key(words[i:i + n]) in keys:
                hits.append((i, n))
    return hits


# ------------------------------------------------------------------ readers
def xml_text(raw):
    s = raw.decode('utf-8', 'replace')
    s = re.sub(r'<(w:tab|w:br|a:br|w:p|a:p|row|c)\b[^>]*/?>', ' ', s)
    s = re.sub(r'<[^>]+>', '', s)
    for a, b in (('&lt;', '<'), ('&gt;', '>'), ('&quot;', '"'), ('&apos;', "'"), ('&amp;', '&')):
        s = s.replace(a, b)
    return s


def office_read(data):
    """(fields, values, text): person fields, every docProps value, all text."""
    z = zipfile.ZipFile(io.BytesIO(data))
    fields, values, texts = {}, [], []
    for name in z.namelist():
        if not TEXT_PARTS.match(name):
            continue
        raw = z.read(name)
        if name.startswith('docProps/'):
            s = raw.decode('utf-8', 'replace')
            # Match by local name: writers use dc:, cp:, ap:, ns0: or the
            # default namespace with no prefix at all (lastModifiedBy).
            for tag in PERSON_OFFICE + ('Application',):
                local = tag.split(':')[-1]
                for m in re.finditer(r'<(?:[A-Za-z_][\w.-]*:)?%s(?:\s[^>]*)?>([^<]*)</(?:[A-Za-z_][\w.-]*:)?%s>'
                                     % (local, local), s):
                    v = xml_text(m.group(1).encode()).strip()
                    if v and not fields.get(tag):
                        fields[tag] = v
                    elif v and fields.get(tag) != v:
                        fields[tag + ' (second)'] = v
            for v in re.findall(r'>([^<>]+)<', s):
                if v.strip():
                    values.append(xml_text(v.encode()).strip())
        else:
            texts.append(xml_text(raw))
    return fields, values, '\n'.join(texts)


def pdf_string(tok):
    """Decode one PDF literal (...) or hex <...> string."""
    if tok.startswith('<'):
        h = re.sub(r'[^0-9A-Fa-f]', '', tok[1:-1])
        if len(h) % 2:
            h += '0'
        b = bytes.fromhex(h)
    else:
        body, out, i = tok[1:-1], bytearray(), 0
        esc = {'n': 10, 'r': 13, 't': 9, 'b': 8, 'f': 12, '(': 40, ')': 41, '\\': 92}
        while i < len(body):
            c = body[i]
            if c == '\\' and i + 1 < len(body):
                d = body[i + 1]
                if d in esc:
                    out.append(esc[d]); i += 2; continue
                m = re.match(r'[0-7]{1,3}', body[i + 1:])
                if m:
                    out.append(int(m.group(0), 8) & 0xFF); i += 1 + len(m.group(0)); continue
                if d in '\r\n':
                    i += 2; continue
                i += 1; continue
            out.append(ord(c) & 0xFF); i += 1
        b = bytes(out)
    if b.startswith(b'\xfe\xff'):
        return b[2:].decode('utf-16-be', 'replace')
    if b.startswith(b'\xff\xfe'):
        return b[2:].decode('utf-16-le', 'replace')
    return b.decode('latin-1')


PDF_KEY = re.compile(rb'/(Author|Creator|Producer|Title|Subject|Keywords|Company|Manager)\s*'
                     rb'(\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]*>)', re.S)


def pdf_chunks(data):
    """The raw file plus every stream that inflates (object streams hold
    the Info dictionary in newer files; XMP may be compressed too)."""
    yield data
    for m in re.finditer(rb'stream\r?\n', data):
        start = m.end()
        stop = data.find(b'endstream', start)
        if stop < 0:
            continue
        try:
            yield zlib.decompressobj().decompress(data[start:stop])
        except zlib.error:
            continue


def pdf_read(data):
    fields, values = {}, []
    for chunk in pdf_chunks(data):
        for m in PDF_KEY.finditer(chunk):
            k = m.group(1).decode()
            v = pdf_string(m.group(2).decode('latin-1')).strip()
            values.append(v)
            if (k in PERSON_PDF or k in ('Producer', 'Creator')) and v:
                fields.setdefault('/' + k, v)
        if b'<x:xmpmeta' in chunk or b'<rdf:RDF' in chunk:
            s = chunk.decode('utf-8', 'replace')
            for v in re.findall(r'<rdf:li[^>]*>([^<]*)</rdf:li>', s):
                if v.strip():
                    values.append(v.strip())
            m = re.search(r'<dc:creator>(.*?)</dc:creator>', s, re.S)
            if m:
                who = ' '.join(x.strip() for x in re.findall(r'<rdf:li[^>]*>([^<]*)<', m.group(1)) if x.strip())
                if who:
                    fields.setdefault('xmp dc:creator', who)
            for v in re.findall(r'(?:pdf|xmp|dc|xmpMM|photoshop):[A-Za-z]+="([^"]+)"', s):
                values.append(v)
    return fields, values


# -------------------------------------------------------------------- check
def check_bytes(path, data, keys, generators, house=None):
    """List of findings for one file (path is the repo path, data its bytes)."""
    house = house or load_house_rules()
    ext = os.path.splitext(path)[1].lower()
    out = []
    base = os.path.basename(path)
    # A name can itself be the finding. Only emit an opaque reference, even
    # for corrupt documents and paths containing control characters.
    ref = "file-" + hashlib.sha256(os.fsencode(path)).hexdigest()[:16]
    if name_hits(os.path.splitext(base)[0], keys):
        out.append('%s: N file name holds a listed name' % ref)
    out += path_findings(path, house, ref)
    if not ext in CHECKED:
        return out
    try:
        if ext in OFFICE:
            fields, values, text = office_read(data)
        elif ext == '.pdf':
            (fields, values), text = pdf_read(data), None
        elif ext == '.txt':
            sums = base.upper().startswith('SHA256SUMS')
            fields, values, text = {}, [], '' if sums else data.decode('utf-8', 'replace')
        else:
            return out
    except (zipfile.BadZipFile, KeyError, ValueError) as e:
        return out + ['%s: could not be read (%s); a download must open cleanly' % (ref, type(e).__name__)]
    names_in_text = text is not None   # PDF body text gets T and L; names in it stay the hygiene gate's
    apps = {fields.pop(k) for k in ('Application', '/Producer', '/Creator') if k in fields}
    for field, value in sorted(fields.items()):
        if not person_ok(field, value, apps, generators):
            # The value is not printed: it may be the very name being kept out.
            out.append('%s: P %s is set (%d characters); blank it or use a generator string' % (ref, field, len(value)))
    for value in values:
        if name_hits(value, keys):
            out.append('%s: N a metadata value holds a listed name' % ref)
            break
    if any(staff_hits(value, house['staff']) for value in list(values) + list(fields.values())):
        out.append('%s: C STAFF_COVER_NAME in a metadata value' % ref)
    if text and names_in_text and name_hits(text, keys):
        out.append('%s: N the file text holds %d listed name(s)' % (ref, len(name_hits(text, keys))))
    if text is None:
        try:
            text = pdf_text(data)
        except RuntimeError:
            raise
        except Exception as e:
            return out + ['%s: could not be read (%s); a download must open cleanly' % (ref, type(e).__name__)]
    if text:
        n = staff_hits(text, house['staff'], capital=True)
        if n:
            out.append('%s: C STAFF_COVER_NAME in the file text (%d)' % (ref, n))
        out += text_findings(text, house, ref)
    return out


def git(*args, check=True):
    return subprocess.run(['git', '-C', str(ROOT)] + list(args), capture_output=True, check=check).stdout


def changed_files(base, head):
    raw = git('diff', '--no-renames', '--name-only', '-z', '--diff-filter=AM', base + '...' + head)
    return [p for p in raw.decode('utf-8').split('\0') if p]


def run_diff(base, head, keys, generators):
    paths = changed_files(base, head)
    house = load_house_rules()
    findings = []
    for p in paths:
        # Every added or changed path gets the path rules; only download
        # types are opened, so other files cost no blob fetch.
        data = git('show', head + ':' + p) if p.lower().endswith(CHECKED) else b''
        findings += check_bytes(p, data, keys, generators, house)
    return paths, findings


def run_files(files, keys, generators):
    house = load_house_rules()
    findings = []
    for f in files:
        findings += check_bytes(f, Path(f).read_bytes(), keys, generators, house)
    return findings


# ---------------------------------------------------------------- self-test
def _docx(core_creator='', last='', company='', body='A calm lesson about soil.', app=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<Types/>')
        z.writestr('docProps/core.xml',
                   '<cp:coreProperties xmlns:cp="c" xmlns:dc="d"><dc:creator>%s</dc:creator>'
                   '<cp:lastModifiedBy>%s</cp:lastModifiedBy><dc:title>Soil</dc:title></cp:coreProperties>'
                   % (core_creator, last))
        z.writestr('docProps/app.xml', '<Properties>%s<Company>%s</Company></Properties>'
                   % ('' if app is None else '<Application>%s</Application>' % app, company))
        z.writestr('word/document.xml', '<w:document><w:body><w:p><w:r><w:t>%s</w:t></w:r></w:p>'
                   '</w:body></w:document>' % body)
    return buf.getvalue()


def _raw_core(core_inner, app_inner=''):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('docProps/core.xml', '<coreProperties xmlns="c" xmlns:dc="d">%s</coreProperties>' % core_inner)
        z.writestr('docProps/app.xml', '<ap:Properties xmlns:ap="a">%s</ap:Properties>' % app_inner)
    return buf.getvalue()


def _xlsx(shared):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('docProps/core.xml', '<cp:coreProperties xmlns:cp="c" xmlns:dc="d">'
                   '<dc:creator>openpyxl</dc:creator></cp:coreProperties>')
        z.writestr('xl/sharedStrings.xml', '<sst><si><t>%s</t></si></sst>' % shared)
    return buf.getvalue()


def _pdf(info, compress, text='A calm lesson about soil.'):
    """A small but valid one-page PDF with real page text and an xref table.
    With compress=True the info dictionary also sits inside a deflated
    stream object, as newer writers store it."""
    info_obj = ('<< %s >>' % info).encode('latin-1')
    esc = text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
    content = ('BT /F1 12 Tf 72 720 Td (%s) Tj ET' % esc).encode('latin-1')
    objs = [b'<< /Type /Catalog /Pages 2 0 R >>',
            b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
            b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>',
            b'<< /Length ' + str(len(content)).encode() + b' >>\nstream\n' + content + b'\nendstream',
            b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
            b'<< >>' if compress else info_obj]
    if compress:
        body = zlib.compress(info_obj)
        objs.append(b'<< /Filter /FlateDecode /Length ' + str(len(body)).encode() + b' >>\nstream\n' + body + b'\nendstream')
    out = bytearray(b'%PDF-1.7\n')
    offsets = []
    for n, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += b'%d 0 obj\n' % n + obj + b'\nendobj\n'
    xref = len(out)
    out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1)
    for off in offsets:
        out += b'%010d 00000 n \n' % off
    out += b'trailer << /Size %d /Root 1 0 R /Info 6 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, xref)
    return bytes(out)


def _utf16hex(s):
    return '<FEFF' + s.encode('utf-16-be').hex().upper() + '>'


def self_test():
    # A made-up name is added to the key set at run time only, so this file
    # never names anyone real. Every planted case must go red; the clean ones
    # must stay green; and the real list must load.
    planted = 'Quillon Vexby'
    keys = load_keys() | {key(planted.split())}
    real = load_keys()
    generators = load_generators()
    tool = 'Quillon Deck Exporter'      # a made-up paired tool string
    generators['paired'].add(tool)
    staff = 'Brannoc'                   # a made-up staff first name, keyed at run time only
    house = load_house_rules()
    real_staff = set(house['staff'])
    house['staff'] = real_staff | {key([staff])}
    cases = [
        ('paired tool string without a matching Application', 'a.pptx', _docx(core_creator=tool), 'P dc:creator'),
        ('paired tool string, Application names another tool', 'a.pptx', _docx(core_creator=tool, app='Other Tool'), 'P dc:creator'),
        ('paired tool string, case changed', 'a.pptx', _docx(core_creator=tool.upper(), app=tool), 'P dc:creator'),
        ('paired tool string inside a longer value', 'a.pptx', _docx(core_creator=tool + ' for Someone', app=tool), 'P dc:creator'),
        ('paired tool string in Company', 'a.pptx', _docx(company=tool, app=tool), 'P Company'),
        ('person in lastModifiedBy beside a valid paired creator', 'a.pptx',
         _docx(core_creator=tool, last='Someone Real', app=tool), 'P cp:lastModifiedBy'),
        ('PDF Author paired tool, Producer another tool', 'a.pdf', _pdf('/Author (%s) /Producer (Other)' % tool, False), 'P /Author'),
        ('person in lastModifiedBy', 'a.docx', _docx(last='Someone Real'), 'P cp:lastModifiedBy'),
        ('person in dc:creator', 'a.docx', _docx(core_creator='Someone Real'), 'P dc:creator'),
        ('person in Company', 'a.docx', _docx(company='Some Place Ltd'), 'P Company'),
        ('person in unprefixed lastModifiedBy', 'a.pptx', _raw_core('<lastModifiedBy>Someone Real</lastModifiedBy>'), 'P cp:lastModifiedBy'),
        ('person in ns0:creator', 'a.pptx', _raw_core('<ns0:creator>Someone Real</ns0:creator>'), 'P dc:creator'),
        ('person in ap:Company', 'a.pptx', _raw_core('', '<ap:Company>Some Place Ltd</ap:Company>'), 'P Company'),
        ('second creator element holds a person', 'a.pptx',
         _raw_core('<dc:creator>Made by Matt</dc:creator><dc:creator>Someone Real</dc:creator>'), 'P dc:creator (second)'),
        ('listed name in text', 'a.docx', _docx(body='Visit %s today.' % planted), 'N the file text'),
        ('listed name split by underscore', 'a.txt', ('notes %s' % planted.replace(' ', '_')).encode(), 'N the file text'),
        ('listed name in xlsx cell', 'a.xlsx', _xlsx('Week 1 at %s' % planted), 'N the file text'),
        ('listed name in file name', 'Plan_%s_Week1.pdf' % planted.replace(' ', '_'), _pdf('/Title (Plan)', False), 'N file name'),
        ('PDF Author plain', 'a.pdf', _pdf('/Author (Someone Real)', False), 'P /Author'),
        ('PDF Author in compressed object stream', 'a.pdf', _pdf('/Author %s' % _utf16hex('Someone Real'), True), 'P /Author'),
        ('listed name in PDF Title', 'a.pdf', _pdf('/Title (A day in %s)' % planted, True), 'N a metadata value'),
        ('checksum list still has its own name checked', 'SHA256SUMS_%s.txt' % planted.replace(' ', '_'), b'', 'N file name'),
        # C, T and L (21 Dec 2026). The made-up first name stands for a person.
        ('C cover name in a folder (any file type)', 'Humanities/Quillon_Cover_Autumn1_W3-W7/Start.html', b'', 'C STAFF_COVER_NAME'),
        ('C cover name with a title in a file name', 'Humanities/Packs/Mr_Quillon_Cover_Week3.pdf', _pdf('', False), 'C STAFF_COVER_NAME'),
        ('T weekday clock slot in a folder name', 'Science/Wednesday 10:00-10:40/Sheet.pdf', _pdf('', False), 'T STAFF_TIMETABLE_SLOT in a folder'),
        ('T weekday clock slot in docx text', 'a.docx', _docx(body='Wednesday 10:00-10:40 · Room 2'), 'T STAFF_TIMETABLE_SLOT in the file text'),
        ('T weekday slot split across runs', 'a.docx', _docx(body='Thu</w:t></w:r><w:r><w:t>rsday 13:20–14:00'), 'T STAFF_TIMETABLE_SLOT'),
        ('T period clock slot in an xlsx cell', 'a.xlsx', _xlsx('P3 11:00-11:40'), 'T STAFF_PERIOD_SLOT'),
        ('T weekday clock slot in PDF page text', 'a.pdf', _pdf('', True, text='Tuesday 09:00-09:40 Science'), 'T STAFF_TIMETABLE_SLOT in the file text'),
        ('L authoring folder path in docx text', 'a.docx', _docx(body='Made in _authoring/science'), 'L BUILD_PATH_LEAK'),
        ('L spreadsheet locator in txt', 'a.txt', b'Source: Weekly line C44', 'L CELL_LOCATOR_LEAK'),
        ('L blank version header in PDF text', 'a.pdf', _pdf('', False, text='Version ______'), 'L BLANK_VERSION_HEADER'),
        ('L bracket placeholder in docx', 'a.docx', _docx(body='Awarded by [AWARD]'), 'L BRACKET_PLACEHOLDER'),
        ('L raw commit hash in txt', 'a.txt', ('built from ' + 'a1b2c3d4e5' * 4).encode(), 'L GIT_COMMIT_SHA'),
        ('L draft status in xlsx', 'a.xlsx', _xlsx('Unit 3 (unit unconfirmed)'), 'L DRAFT_QA_STATUS'),
        ('L blank template slot in txt', 'a.txt', 'record E for \u2014 against'.encode('utf-8'), 'L BLANK_TEMPLATE_SLOT'),
        # C widened (21 Dec 2026): the hashed staff key list, in the three forms the ruling names and more.
        ('C <Name>_Cover folder from the key list', 'Humanities/%s_Cover_Spring1/index.html' % staff, b'', 'C STAFF_COVER_NAME in a folder or file name'),
        ('C START_HERE_<name>_ file name', 'Humanities/Pack/downloads/START_HERE_%s_Humanities_RE.pdf' % staff, _pdf('', False), 'C STAFF_COVER_NAME in a folder or file name'),
        ('C lower-case name in an id-like folder', 'Humanities/%s-cover-hub/index.html' % staff.lower(), b'', 'C STAFF_COVER_NAME in a folder or file name'),
        ("C <name>'s cover pack in PDF page text", 'a.pdf', _pdf('', True, text="TRACK | SCIENCE %s's cover pack | 1" % staff), 'C STAFF_COVER_NAME in the file text'),
        ("C <name>'s cover pack in docx text", 'a.docx', _docx(body='%s’s cover pack' % staff), 'C STAFF_COVER_NAME in the file text'),
        ('C name in a PDF Info value', 'a.pdf', _pdf('/Subject (Cover for %s)' % staff, True), 'C STAFF_COVER_NAME in a metadata value'),
        ('broken office file', 'a.pptx', b'not a zip', 'could not be read'),
    ]
    clean = [
        ('clean docx, generator author', 'a.docx', _docx(core_creator='Made by Matt', last='')),
        ('paired tool string with the same Application', 'a.pptx', _docx(core_creator=tool, last=tool, app=tool)),
        ('paired tool string, unprefixed field, ap:Application', 'a.pptx',
         _raw_core('<dc:creator>Lesson resource</dc:creator><lastModifiedBy>%s</lastModifiedBy>' % tool,
                   '<ap:Application>%s</ap:Application>' % tool)),
        ('PDF Author paired tool with the same Producer', 'a.pdf', _pdf('/Author (%s) /Producer (%s)' % (tool, tool), True)),
        ('clean pdf, generator producer', 'a.pdf', _pdf('/Producer (Made by Matt) /Title (Soil)', True)),
        ('clean txt', 'a.txt', b'Plain words only.'),
        ('generic cover pack folder', 'Humanities/Teacher_Cover_Pack/Start.html', b''),
        ('cover name inside tools is out of scope', 'tools/fixtures/Quillon_Cover/x.py', b''),
        ('weekday without a clock slot, version with a number', 'a.docx', _docx(body='Monday warm-up. Version 2. Lesson 10:00 minutes')),
        ('clean pdf page text', 'a.pdf', _pdf('/Producer (Made by Matt)', False, text='Compare three soils and record the water.')),
        ('checksum list echoes file names only', 'SHA256SUMS.txt', ('0' * 64 + '  %s.pdf' % planted).encode()),
        ('the staff word in lower case inside text is not a name', 'a.docx', _docx(body='The %s rule is a lower-case word here.' % staff.lower())),
    ]
    bad = 0
    for label, path, data, expect in cases:
        got = check_bytes(path, data, keys, generators, house)
        ok = any(expect in g for g in got)
        bad += not ok
        print(('ok   ' if ok else 'FAIL ') + 'red: ' + label)
    for label, path, data in clean:
        got = check_bytes(path, data, keys, generators, house)
        bad += bool(got)
        print(('ok   ' if not got else 'FAIL ') + 'green: ' + label + ('' if not got else ' ' + repr(got)))
    leak = [g for g in check_bytes('a.docx', _docx(last='Someone Real'), keys, generators) if 'Someone' in g]
    bad += bool(leak)
    print(('ok   ' if not leak else 'FAIL ') + 'findings never print the refused value')
    private_path = "private-folder/Plan_" + planted.replace(" ", "_") + ".docx"
    reports = check_bytes(private_path, _docx(last="Someone Real"), keys, generators)
    ok = len(reports) >= 2 and all(re.match(r"^file-[0-9a-f]{16}: ", r) and
                                   "private-folder" not in r and "Quillon" not in r for r in reports)
    bad += not ok
    print(("ok   " if ok else "FAIL ") + "findings never print a folder or file name")
    ok = len(real_staff) >= 1 and key([staff]) not in real_staff
    bad += not ok
    print(('ok   ' if ok else 'FAIL ') + 'staff key list loads (%d keys)' % len(real_staff))
    # Fail closed (ruling 22 Dec 2026): no secret, an empty one or a malformed key refuses.
    for label, env in (('a missing', {}), ('an empty', {STAFF_KEYS_ENV: ' \n# only a comment\n'}),
                       ('a malformed', {STAFF_KEYS_ENV: '0123456789abcd'})):
        try:
            load_staff_keys(env)
            ok = False
        except RuntimeError:
            ok = True
        bad += not ok
        print(('ok   ' if ok else 'FAIL ') + '%s staff key secret stops the gate' % label)
    ok = load_staff_keys({STAFF_KEYS_ENV: '0123456789abcdef, fedcba9876543210\n# note'}) == {'0123456789abcdef', 'fedcba9876543210'}
    bad += not ok
    print(('ok   ' if ok else 'FAIL ') + 'the secret reads keys split by commas, spaces and lines')
    ok = not (ROOT / 'tools' / 'download_metadata' / 'staff_name_keys.txt').exists()
    bad += not ok
    print(('ok   ' if ok else 'FAIL ') + 'no staff key file is kept in the tree')
    ok = len(real) >= 10
    bad += not ok
    print(('ok   ' if ok else 'FAIL ') + 'hashed list loads (%d keys)' % len(real))
    shipped = load_generators()
    ok = bool(shipped['plain']) and all(v and v == v.strip() for v in shipped['paired'])
    bad += not ok
    print(('ok   ' if ok else 'FAIL ') + 'generator list loads (%d plain, %d paired)' % (len(shipped['plain']), len(shipped['paired'])))
    print('self-test: %s' % ('PASS' if not bad else 'FAIL (%d)' % bad))
    return 0 if not bad else 1


class GateArguments(argparse.ArgumentParser):
    def error(self, message):
        # argparse otherwise repeats unrecognised paths verbatim.
        super().error("use --base, --files or --self-test")


def main(argv=None):
    ap = GateArguments(prog="check_download_metadata.py", description=__doc__.split('\n')[0])
    ap.add_argument('--base')
    ap.add_argument('--head', default='HEAD')
    ap.add_argument('--files', nargs='*')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args(argv)
    try:
        if a.self_test:
            return self_test()
        keys, generators = load_keys(), load_generators()
        if a.files is not None:
            paths, findings = a.files, run_files(a.files, keys, generators)
        elif a.base:
            paths, findings = run_diff(a.base, a.head, keys, generators)
        else:
            ap.error("missing mode")
    except subprocess.CalledProcessError as exc:
        print('gate could not read git (exit %d)' % exc.returncode)
        return 2
    except Exception as exc:
        # Fail closed at the CLI boundary. Exception messages, tracebacks
        # and captured Git diagnostics may include the original path.
        print('gate could not complete (%s)' % type(exc).__name__)
        return 2
    print('checked %d new or changed file path(s), %d of them downloads read in full'
          % (len(paths), sum(1 for p in paths if p.lower().endswith(CHECKED))))
    for f in findings:
        print('  ' + f)
    print('hidden names gate: %s' % ('PASS' if not findings else 'FAIL (%d finding(s))' % len(findings)))
    return 1 if findings else 0


if __name__ == '__main__':
    sys.exit(main())
