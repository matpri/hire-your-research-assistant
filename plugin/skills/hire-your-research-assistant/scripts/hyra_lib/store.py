"""Research file (research.json) access, text normalisation and number matching.

Everything the skill produces is derived from one JSON file. The functions here are the only
code that reads or writes it, so every write is validated the same way.
"""
import datetime
import json
import os
import re
import unicodedata

SCHEMA_VERSION = 1
MODES = ("data", "review", "both")
KINDS = ("value", "text", "finding", "derived")
TIERS = ("primary_data", "peer_reviewed", "official_report", "grey_literature", "news", "secondary")
# Tiers that report someone else's number: the original must be looked for.
INDIRECT_TIERS = ("news", "secondary")
EXCERPT_MIN, EXCERPT_MAX = 20, 700


class HyraError(Exception):
    """A rule of the research file was broken. The message says how to fix it."""


def now():
    return datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()


def today():
    return datetime.date.today().isoformat()


# ------------------------------------------------------------------ file access

def load(path):
    if not os.path.exists(path):
        raise HyraError(f"research file not found: {path}")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("schema_version") != SCHEMA_VERSION:
        raise HyraError(f"unsupported schema_version {data.get('schema_version')!r} in {path}")
    return data


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def new_research(title, question, mode):
    if mode not in MODES:
        raise HyraError(f"mode must be one of {MODES}")
    return {
        "schema_version": SCHEMA_VERSION,
        "meta": {"title": title, "question": question, "mode": mode, "language": "en",
                 "created": today(), "scope": {}, "source_modes": []},
        "sub_questions": [], "sources": [], "evidence": [], "conflict_notes": {},
        "search_log": [], "storyline": [], "gaps": [], "verification": {},
    }


def work_dir(path):
    d = os.path.join(os.path.dirname(os.path.abspath(path)), "work")
    os.makedirs(d, exist_ok=True)
    return d


def next_id(items, prefix):
    n = 0
    for it in items:
        m = re.fullmatch(prefix + r"(\d+)", it.get("id", ""))
        if m:
            n = max(n, int(m.group(1)))
    return f"{prefix}{n + 1}"


def by_id(items, id_, what):
    for it in items:
        if it.get("id") == id_:
            return it
    raise HyraError(f"unknown {what} id {id_!r}")


def source_text(path, source):
    """Extracted text of a source, as saved when it was added."""
    tf = source.get("text_file")
    if not tf:
        raise HyraError(f"source {source['id']} has no extracted text")
    full = os.path.join(os.path.dirname(os.path.abspath(path)), tf)
    if not os.path.exists(full):
        raise HyraError(f"text of {source['id']} is missing ({tf}); add the source again")
    with open(full, encoding="utf-8") as f:
        return f.read()


# ------------------------------------------------------------------ text matching

_QUOTES = {"‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
           "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
           "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-",
           "­": "", "​": "", "﻿": ""}
_QUOTE_RE = re.compile("|".join(map(re.escape, _QUOTES)))


def norm(text):
    """Normalise text so that the same sentence matches across PDF, HTML and copy-paste:
    Unicode forms, quotes and dashes, hyphenation at line ends, and all whitespace."""
    t = unicodedata.normalize("NFKC", text)
    t = _QUOTE_RE.sub(lambda m: _QUOTES[m.group(0)], t)
    t = re.sub(r"(?<=[a-z])-\s*\n\s*(?=[a-z])", "", t)   # hyphen-\nated -> hyphenated
    t = re.sub(r"\s+", " ", t)
    return t.strip()


PAGE_MARK = re.compile(r"\[\[page (\d+)\]\]")


def find_excerpt(text, excerpt, allow_near=False):
    """Look for `excerpt` in `text`. Returns a dict:
    {result: match | near_match | not_found, page, context, ratio}."""
    T, E = norm(text), norm(PAGE_MARK.sub(" ", excerpt))
    tl, el = T.lower(), E.lower()
    pos = tl.find(el)
    result, ratio = ("match", 1.0) if pos >= 0 else ("not_found", 0.0)
    if pos < 0:
        # the excerpt may run across a page break: retry on text without page markers
        flat = norm(PAGE_MARK.sub(" ", text))
        p2 = flat.lower().find(el)
        if p2 >= 0:
            anchor = tl.find(el[:40])
            return {"result": "match", "ratio": 1.0, "page": _page_at(T, max(anchor, 0)),
                    "context": _context(flat, p2, len(el))}
    if pos < 0 and allow_near:
        pos, ratio = _near(tl, el)
        if pos >= 0:
            result = "near_match"
    if pos < 0:
        return {"result": "not_found", "ratio": round(ratio, 3), "page": None, "context": ""}
    return {"result": result, "ratio": round(ratio, 3), "page": _page_at(T, pos),
            "context": _context(T, pos, len(el))}


def _page_at(T, pos):
    page = None
    for m in PAGE_MARK.finditer(T[:pos + 1]):
        page = int(m.group(1))
    return page


def _context(T, pos, length, pad=900):
    a, b = max(0, pos - pad), min(len(T), pos + length + pad)
    return ("…" if a else "") + T[a:b] + ("…" if b < len(T) else "")


def _near(tl, el, threshold=0.92):
    """Fuzzy search: anchor on a chunk of the excerpt, then compare the aligned window."""
    import difflib
    best = (-1, 0.0)
    n = len(el)
    digits = re.sub(r"\D", "", el)
    for off in sorted({0, max(0, n // 2 - 15), max(0, n - 30)}):
        chunk = el[off:off + 30]
        if len(chunk) < 12:
            continue
        start = 0
        for _ in range(20):
            i = tl.find(chunk, start)
            if i < 0:
                break
            a = max(0, i - off)
            r = difflib.SequenceMatcher(None, tl[a:a + n], el, autojunk=False).ratio()
            # a near match may differ in spacing or stray characters, never in a digit
            same_digits = digits in re.sub(r"\D", "", tl[max(0, a - 12):a + n + 12])
            if r > best[1] and same_digits:
                best = (a, r)
            start = i + 1
    return best if best[1] >= threshold else (-1, best[1])


# ------------------------------------------------------------------ numbers

_NUM = re.compile(r"\d{1,3}(?:[   ']\d{3})+(?:[.,]\d+)?|\d[\d.,]*\d|\d")


def numbers_in(text):
    """Every value a number written in `text` could mean (1,234 -> 1234 and 1.234)."""
    out = set()
    toks = []
    for tok in _NUM.findall(norm(text)):
        toks.append(tok)
        parts = re.split(r"[   ']", tok)
        if len(parts) > 1:
            # "837 379 2.759" can be one number with spaces as thousands separators or a
            # row of separate numbers (tables, chart labels): accept both readings
            toks.extend(x for part in parts for x in _NUM.findall(part))
    for tok in toks:
        tok = re.sub(r"[   ']", "", tok).rstrip(".,")
        cands = set()
        has_c, has_d = "," in tok, "." in tok
        if has_c and has_d:
            dec = "," if tok.rfind(",") > tok.rfind(".") else "."
            thou = "." if dec == "," else ","
            cands.add(tok.replace(thou, "").replace(dec, "."))
        elif has_c or has_d:
            sep = "," if has_c else "."
            parts = tok.split(sep)
            if len(parts) == 2:
                cands.add(parts[0] + "." + parts[1])                 # decimal separator
            if all(len(p) == 3 for p in parts[1:]) and 1 <= len(parts[0]) <= 3:
                cands.add("".join(parts))                            # thousands separator
        else:
            cands.add(tok)
        for c in cands:
            try:
                out.add(float(c))
            except ValueError:
                pass
    return out


def value_in_text(value, text):
    v = abs(float(value))
    return any(abs(abs(n) - v) <= 1e-9 * max(1.0, v) for n in numbers_in(text))


def fmt_value(v):
    if isinstance(v, bool) or v is None:
        return ""
    if isinstance(v, (int, float)):
        if float(v).is_integer() and abs(v) < 1e15:
            return f"{int(v):,}"
        return f"{v:,.6g}" if abs(v) >= 1 else f"{v:.6g}"
    return str(v)


# ------------------------------------------------------------------ derived values

def safe_calc(expr, env):
    """+ - * / and parentheses over numbers and evidence ids only."""
    import ast
    import operator
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.Name) and n.id in env:
            return env[n.id]
        raise HyraError(f"calc: unknown term in {expr!r} (evidence ids, numbers and + - * / only)")
    try:
        return ev(ast.parse(expr, mode="eval"))
    except SyntaxError:
        raise HyraError(f"calc: cannot parse {expr!r}")
