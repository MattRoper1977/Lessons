"""Listed names in record text, found and mapped with the public words rules.

The rules are the block in assets/catalogue/public-words.js (names held only as
16-hex keys). This module ports the name step of the Site's Python mapper
(tools/check_public_words.py, Mapper.names_map) so a record can be rewritten
the way a visitor would read it. Pathway keys (BUILD/GROW/LAUNCH) are data
here and are never mapped. Standard library only; it holds no names.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORDS_JS = ROOT / 'assets' / 'catalogue' / 'public-words.js'
START, END = '/*MBM-PUBLIC-WORDS-RULES*/', '/*END-MBM-PUBLIC-WORDS-RULES*/'
WORD_RE = re.compile(r'[A-Za-z][A-Za-z0-9]*')
MAX_RUN = 3
OPENERS = '.:;!?([|·—–-'


def fnv(text, basis):
    h = basis
    for ch in text:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return '%08x' % h


def key(words):
    s = ' '.join(words).lower()
    return fnv(s, 2166136261) + fnv(s, 3735928559)


def load_names(js_path=WORDS_JS):
    text = Path(js_path).read_text(encoding='utf-8')
    a, b = text.find(START), text.find(END)
    if a < 0 or b < a:
        raise ValueError('public words markers missing')
    names = json.loads(text[a + len(START):b]).get('names', {})
    if not names or any(not re.fullmatch(r'[0-9a-f]{16}', k) for k in names):
        raise ValueError('public words name keys missing or malformed')
    return names


def hits(text, names):
    """(start, end, value, first word) per listed name, longest run first.
    Words are joined whatever separates them (space, underscore, dot,
    hyphen), so a name inside a path or an id is found too."""
    toks = [(m.group(0), m.start(), m.end()) for m in WORD_RE.finditer(text)]
    out, i = [], 0
    while i < len(toks):
        found = None
        for n in range(min(MAX_RUN, len(toks) - i), 0, -1):
            k = key([t[0] for t in toks[i:i + n]])
            if k in names:
                found = (toks[i][1], toks[i + n - 1][2], names[k], toks[i][0], n)
                break
        if found:
            out.append(found[:4])
            i += found[4]
        else:
            i += 1
    return out


def map_text(text, names):
    """Each listed name replaced by its general wording (blank-mapped names
    leave no double space). Capitals follow the replaced word at a sentence
    start, as the Site mapper does."""
    out, pos = '', 0
    for s, e, value, first in hits(text, names):
        out += text[pos:s]
        if value:
            lead = out.rstrip()[-1:]
            if first[0].isupper() and (not lead or lead in OPENERS):
                value = value[0].upper() + value[1:]
        else:
            if e < len(text) and text[e] == ' ':
                e += 1
            elif out.endswith(' '):
                out = out[:-1]
        out += value
        pos = e
    return out + text[pos:]


URL_RE = re.compile(r'https?://[^\s;,)<>"\']+')
URL_STANDIN = 'the published document'


def map_record_text(text, names):
    """map_text, but a web address that carries a listed name is replaced
    whole (a half-mapped address would be broken and still identifying)."""
    text = URL_RE.sub(lambda m: URL_STANDIN if hits(m.group(0), names) else m.group(0), text)
    return map_text(text, names)
