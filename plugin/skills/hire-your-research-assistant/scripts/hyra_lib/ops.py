"""Operations on the research file: add sources and evidence, check, verify, verdicts, status.

The rules that make the output reliable live here, in code, not in the prompt:
  * an evidence row is only accepted if its excerpt is literally in the source text;
  * a numeric value is only accepted if that number is written in the excerpt;
  * verification opens every source again and repeats both tests;
  * only rows that pass the script AND the independent verifier are "verified";
  * the HTML report can only use verified rows, and its numbers come from the rows.
"""
import os
import re

from . import sources as S
from .store import (EXCERPT_MAX, EXCERPT_MIN, INDIRECT_TIERS, KINDS, TIERS, HyraError, by_id, find_excerpt,
                    next_id, norm, now, safe_calc, source_text, today, value_in_text, work_dir)

SOURCE_META = ("title", "authors", "year", "publisher", "tier", "doi", "url", "original", "original_note", "note")


# ------------------------------------------------------------------ sources

def _write_text(path, sid, text):
    rel = os.path.join("work", f"{sid}.txt")
    with open(os.path.join(work_dir(path), f"{sid}.txt"), "w", encoding="utf-8") as f:
        f.write(text)
    return rel.replace("\\", "/")


def _set_meta(src, meta, data):
    for k, v in (meta or {}).items():
        if k not in SOURCE_META:
            raise HyraError(f"unknown source field {k!r}; allowed: {', '.join(SOURCE_META)}")
        src[k] = v
    if src.get("tier") and src["tier"] not in TIERS:
        raise HyraError(f"tier must be one of: {', '.join(TIERS)}")
    if src.get("original"):
        by_id(data["sources"], src["original"], "source")
        if src["original"] == src["id"]:
            raise HyraError("a source cannot be its own original")


def add_source(path, data, url=None, file=None, work=None, meta=None):
    """Add one source and save its text. `work` is a DOI or OpenAlex id: the open-access full text
    is used if there is one, otherwise the abstract only (and the paper is listed to obtain)."""
    if sum(x is not None for x in (url, file, work)) != 1:
        raise HyraError("give exactly one of --url, --file, --work")
    for s in data["sources"]:
        if (url and s.get("url") == url) or (file and s.get("file") and os.path.abspath(s["file"]) == os.path.abspath(file)):
            raise HyraError(f"already added as {s['id']}")
    sid = next_id(data["sources"], "S")
    src = {"id": sid, "accessed": today(), "access": "full"}
    notes = []
    if file:
        got = S.read_file(file)
        src.update(kind="file", file=os.path.abspath(file), title=got["title"] or os.path.basename(file))
    elif url:
        got = S.read_url(url)
        src.update(kind="web", url=url, title=got["title"])
    else:
        w = S.openalex_work(work)
        if w.get("doi"):
            for s in data["sources"]:
                if (s.get("doi") or "").lower() == w["doi"].lower():
                    raise HyraError(f"already added as {s['id']}")
        src.update(kind="web", title=w["title"], authors=w["authors"], year=w["year"], publisher=w["venue"],
                   doi=w["doi"], openalex=w["openalex"])
        got = None
        for cand in filter(None, [w["oa_pdf"], w["oa_page"]]):
            try:
                got = S.read_url(cand)
                src["url"] = cand
                break
            except HyraError as e:
                notes.append(f"open-access copy not readable ({cand}): {e}")
        if got is None:
            if not w["abstract"]:
                raise HyraError("no open-access full text and no abstract available for this work; "
                                "ask the user for the PDF and add it with --file")
            got = {"text": "Abstract. " + w["abstract"], "pages": None, "sha256": None}
            src.update(kind="abstract", access="abstract_only",
                       url="https://doi.org/" + w["doi"] if w["doi"] else "https://openalex.org/" + w["openalex"])
            notes.append("ABSTRACT ONLY: no open-access full text. Rows from this source are marked 'from abstract'. "
                         "Listed in the 'To obtain' sheet; add the PDF with --file to use the full paper.")
    _set_meta(src, meta, data)
    src["pages"], src["sha256"], src["chars"] = got.get("pages"), got.get("sha256"), len(got["text"])
    src["text_file"] = _write_text(path, sid, got["text"])
    data["sources"].append(src)
    return src, notes


def ingest(path, data, folder):
    added, skipped = [], []
    known = {os.path.abspath(s["file"]) for s in data["sources"] if s.get("file")}
    for f in S.list_folder(folder):
        if os.path.abspath(f) in known:
            continue
        try:
            src, _ = add_source(path, data, file=f)
            added.append(src)
        except HyraError as e:
            skipped.append((f, str(e)))
    return added, skipped


def set_source(data, sid, meta):
    src = by_id(data["sources"], sid, "source")
    _set_meta(src, meta, data)
    return src


def find_in_source(path, data, sid, term, limit=12):
    text = norm(source_text(path, by_id(data["sources"], sid, "source")))
    low, t = text.lower(), norm(term).lower()
    hits, start = [], 0
    while len(hits) < limit:
        i = low.find(t, start)
        if i < 0:
            break
        page = None
        for m in re.finditer(r"\[\[page (\d+)\]\]", text[:i]):
            page = int(m.group(1))
        a, b = max(0, i - 220), min(len(text), i + len(t) + 220)
        hits.append({"page": page, "snippet": text[a:b]})
        start = i + len(t)
    return hits


# ------------------------------------------------------------------ evidence

def _require(row, keys):
    missing = [k for k in keys if row.get(k) in (None, "", [])]
    if missing:
        raise HyraError(f"missing field(s): {', '.join(missing)}")


def _check_row(path, data, row, strict_text=True):
    """Validate one evidence row. With strict_text the excerpt is checked against the source text."""
    allowed = {"id", "sq", "kind", "item", "statement", "value", "unit", "period", "geography", "scope", "source",
               "excerpt", "location", "quantity_key", "method", "sample", "limitations", "calc", "note"}
    extra = set(row) - allowed - {"from_abstract", "page", "verify", "verdict", "repairs", "added"}
    if extra:
        raise HyraError(f"unknown field(s): {', '.join(sorted(extra))}")
    _require(row, ["sq", "kind", "item"])
    if row["kind"] not in KINDS:
        raise HyraError(f"kind must be one of: {', '.join(KINDS)}")
    by_id(data["sub_questions"], row["sq"], "sub-question")
    k = row["kind"]
    if k == "derived":
        _require(row, ["calc", "unit"])
        env = {}
        for e in data["evidence"]:
            if isinstance(e.get("value"), (int, float)) and re.search(rf"\b{re.escape(e['id'])}\b", row["calc"]):
                if e["id"] == row.get("id"):
                    raise HyraError("calc cannot use its own row")
                env[e["id"]] = e["value"]
        if not env:
            raise HyraError("calc must use at least one evidence id with a numeric value")
        row["value"] = safe_calc(row["calc"], env)
        for f in ("source", "excerpt"):
            if row.get(f):
                raise HyraError("a derived row has no source or excerpt of its own: its inputs carry them")
        return
    _require(row, ["source", "excerpt"])
    src = by_id(data["sources"], row["source"], "source")
    if not src.get("tier"):
        raise HyraError(f"source {src['id']} has no tier yet; set it first (set-source)")
    if k == "value":
        _require(row, ["unit", "period", "geography"])
        if isinstance(row.get("value"), bool) or not isinstance(row.get("value"), (int, float)):
            raise HyraError("value must be a number, written as in the source (put conversions in a derived row)")
    else:
        _require(row, ["statement"])
        if row.get("value") is not None:
            raise HyraError(f"a {k} row has no value; use kind 'value' for numbers")
    if row.get("quantity_key") and not re.fullmatch(r"[a-z0-9][a-z0-9_.\-]*", row["quantity_key"]):
        raise HyraError("quantity_key: lowercase letters, digits, _ . - only (e.g. battery_capacity.it.2024)")
    ex = row["excerpt"]
    n = len(norm(ex))
    if not EXCERPT_MIN <= n <= EXCERPT_MAX:
        raise HyraError(f"excerpt is {n} characters; it must be {EXCERPT_MIN}-{EXCERPT_MAX} "
                        "(the sentence or table row that contains the value, copied from the source text)")
    if k != "value":
        loose = [x for x in bare_numbers(row["statement"]) if not value_in_text(float(x.replace(",", "")), ex)]
        if loose:
            raise HyraError(f"the statement contains number(s) not written in the excerpt: {', '.join(loose)}. "
                            "Quote the passage that contains them, or take them out of the statement")
    if k == "value" and not value_in_text(row["value"], ex):
        raise HyraError(f"the number {row['value']} is not written in the excerpt. Record the value exactly as the "
                        "source writes it and quote the passage that contains it; convert units in a derived row")
    if strict_text:
        hit = find_excerpt(source_text(path, src), ex)
        if hit["result"] != "match":
            raise HyraError(f"excerpt not found in the text of {src['id']}. Copy it character for character from "
                            f"{src['text_file']} (use the 'find' command); do not paraphrase or reconstruct it")
        row["page"] = hit["page"]
    row["from_abstract"] = src.get("access") == "abstract_only"


def add_evidence(path, data, rows):
    """Add rows one by one. Returns (added ids, [(index, error)]). Valid rows are kept."""
    added, errors = [], []
    for i, row in enumerate(rows):
        try:
            if "id" in row:
                raise HyraError("do not set 'id' when adding; use update-evidence to change a row")
            row = dict(row)
            _check_row(path, data, row)
            # ids of dropped rows are never given out again: a verdict or a storyline that still
            # names an old id must not silently point at a different row
            row["id"] = next_id(data["evidence"] + [{"id": x} for x in data.get("retired_ids", [])], "E")
            row["added"] = now()
            data["evidence"].append(row)
            added.append(row["id"])
        except HyraError as e:
            errors.append((i, str(e)))
    return added, errors


def update_evidence(path, data, rows):
    """Replace fields of existing rows. Any change clears the row's verification."""
    done, errors = [], []
    for i, patch in enumerate(rows):
        try:
            old = by_id(data["evidence"], patch.get("id"), "evidence")
            new = {k: v for k, v in old.items() if k not in ("verify", "verdict", "page", "from_abstract")}
            new.update(patch)
            new = {k: v for k, v in new.items() if v is not None}
            _check_row(path, data, new)
            new["repairs"] = old.get("repairs", 0) + (1 if old.get("verify") or old.get("verdict") else 0)
            data["evidence"][data["evidence"].index(old)] = new
            done.append(new["id"])
        except HyraError as e:
            errors.append((i, str(e)))
    return done, errors


def drop_evidence(data, ids):
    for id_ in ids:
        row = by_id(data["evidence"], id_, "evidence")
        users = [e["id"] for e in data["evidence"] if e.get("kind") == "derived"
                 and re.search(rf"\b{re.escape(id_)}\b", e.get("calc", ""))]
        if users:
            raise HyraError(f"{id_} is used by derived row(s) {', '.join(users)}")
        data["evidence"].remove(row)
        data.setdefault("retired_ids", []).append(id_)


# ------------------------------------------------------------------ status and conflicts

def calc_inputs(data, row):
    return [e for e in data["evidence"] if e["id"] != row["id"]
            and re.search(rf"\b{re.escape(e['id'])}\b", row.get("calc", ""))]


def status(data, row, _seen=None):
    """(status, reasons). status: verified | failed | unverified."""
    v, d = row.get("verify"), row.get("verdict")
    fail, wait = [], []
    if row["kind"] == "derived":
        _seen = (_seen or set()) | {row["id"]}
        for e in calc_inputs(data, row):
            st = "failed" if e["id"] in _seen else status(data, e, _seen)[0]
            if st == "failed":
                fail.append(f"input {e['id']} failed")
            elif st != "verified":
                wait.append(f"input {e['id']} not verified")
        if v and v.get("value") == "mismatch":
            fail.append("calc does not give the stored value")
    else:
        if not v:
            wait.append("source check not run")
        else:
            if v["exists"] == "missing":
                fail.append("source no longer exists")
            elif v["exists"] == "unreachable":
                wait.append("source could not be opened for the check")
            elif v["excerpt"] == "not_found":
                fail.append("excerpt not found in the source")
            if v.get("value") == "not_in_excerpt":
                fail.append("value not written in the excerpt")
            if v.get("doi") == "mismatch":
                fail.append("DOI does not match the cited title")
    if not d:
        wait.append("independent verifier not run")
    else:
        if d.get("value_correct") == "no":
            fail.append("verifier: value, unit, period or geography misread")
        if d.get("supported") == "no":
            fail.append("verifier: excerpt does not support the row")
        elif d.get("supported") == "partly":
            fail.append("verifier: excerpt only partly supports the row")
        if d.get("relevant") == "no":
            fail.append("verifier: not relevant to the sub-question")
    if fail:
        return "failed", fail
    if wait:
        return "unverified", wait
    return "verified", []


def conflicts(data):
    """Groups of value rows with the same quantity_key and different values."""
    groups = {}
    for e in data["evidence"]:
        if e.get("quantity_key") and isinstance(e.get("value"), (int, float)) and status(data, e)[0] != "failed":
            groups.setdefault(e["quantity_key"], []).append(e)
    out = []
    for key, rows in sorted(groups.items()):
        vals = [r["value"] for r in rows]
        lo, hi = min(vals), max(vals)
        if len(rows) > 1 and hi - lo > 0.005 * max(abs(hi), abs(lo), 1e-12):
            out.append({"key": key, "rows": rows, "low": lo, "high": hi,
                        "units": sorted({r.get("unit", "") for r in rows}),
                        "note": data.get("conflict_notes", {}).get(key, "")})
    return out


# ------------------------------------------------------------------ storyline rules

PLACEHOLDER = re.compile(r"\{\{\s*(E\d+)(:v)?\s*\}\}")
_BARE_NUM = re.compile(r"(?<![A-Za-z\d.,])\d[\d.,]*")


def bare_numbers(text):
    """Numbers typed directly into storyline text. Years 1900-2100 are allowed; everything else
    must come from an evidence row through a {{E12}} placeholder."""
    out = []
    for m in _BARE_NUM.finditer(PLACEHOLDER.sub(" ", text)):
        tok = m.group(0).rstrip(".,")
        if not (re.fullmatch(r"\d{4}", tok) and 1900 <= int(tok) <= 2100):
            out.append(tok)
    return out


def check(path, data, final=False):
    """Structural rules. Returns (errors, warnings)."""
    err, warn = [], []
    meta = data["meta"]
    if not data["sub_questions"]:
        err.append("no sub-questions: set the approved plan first")
    for q in data["sub_questions"]:
        if not q.get("id") or not q.get("text"):
            err.append("every sub-question needs id and text")
    used = {e.get("source") for e in data["evidence"]}
    for s in data["sources"]:
        sid = s["id"]
        if not s.get("tier"):
            (err if sid in used else warn).append(f"{sid}: tier not set")
        if not s.get("title"):
            err.append(f"{sid}: title not set")
        if sid in used and not s.get("year"):
            warn.append(f"{sid}: year not set")
        if sid in used and s.get("tier") in INDIRECT_TIERS and not (s.get("original") or s.get("original_note")):
            err.append(f"{sid}: tier '{s['tier']}' reports someone else's work. Find the original and cite it "
                       "(set 'original' to its source id), or set 'original_note' saying why it could not be found")
        if sid not in used:
            warn.append(f"{sid}: no evidence uses this source")
    for e in data["evidence"]:
        try:
            _check_row(path, data, dict(e), strict_text=False)
        except HyraError as ex:
            err.append(f"{e['id']}: {ex}")
    for q in data["sub_questions"]:
        if not any(e.get("sq") == q.get("id") for e in data["evidence"]):
            warn.append(f"{q.get('id')}: no evidence yet (if nothing can be found, say so in 'gaps')")
    ids = {e["id"]: e for e in data["evidence"]}
    for n, item in enumerate(data["storyline"], 1):
        tag = f"storyline {n}"
        if not item.get("headline") or not item.get("text"):
            err.append(f"{tag}: headline and text are required")
        listed = item.get("evidence") or []
        if not listed:
            err.append(f"{tag}: cite at least one evidence id")
        for i in listed:
            if i not in ids:
                err.append(f"{tag}: unknown evidence id {i}")
        body = (item.get("headline") or "") + " " + (item.get("text") or "")
        for m in PLACEHOLDER.finditer(body):
            if m.group(1) not in listed:
                err.append(f"{tag}: {{{{{m.group(1)}}}}} is used in the text but not listed in 'evidence'")
            elif not isinstance(ids.get(m.group(1), {}).get("value"), (int, float)):
                err.append(f"{tag}: {{{{{m.group(1)}}}}} has no numeric value")
        nums = bare_numbers(body)
        if nums:
            err.append(f"{tag}: number(s) typed by hand: {', '.join(nums)}. Write {{{{E..}}}} so the figure comes "
                       "from an evidence row (years are fine)")
        ch = item.get("chart")
        if ch:
            rows = [ids[i] for i in ch.get("evidence", []) if i in ids]
            if len(rows) < 2 or len(rows) != len(ch.get("evidence", [])):
                err.append(f"{tag}: chart needs at least two existing evidence ids")
            elif any(not isinstance(r.get("value"), (int, float)) for r in rows):
                err.append(f"{tag}: chart rows must all have numeric values")
            elif len({r.get("unit") for r in rows}) != 1:
                err.append(f"{tag}: chart rows must share one unit")
            if ch.get("label_by", "geography") not in ("geography", "period", "source", "item"):
                err.append(f"{tag}: chart label_by must be geography, period, source or item")
            if not ch.get("title"):
                err.append(f"{tag}: chart needs a title")
    for c in conflicts(data):
        if not c["note"]:
            (err if final else warn).append(
                f"conflict '{c['key']}': {', '.join(r['id'] for r in c['rows'])} give {c['low']} to {c['high']}. "
                "Explain the difference (year, scope, definition, unit) with set --conflict-note")
    if final:
        if "web" in meta.get("source_modes", []) and not data["search_log"]:
            err.append("search log is empty: every search must be logged")
        if not data["evidence"]:
            err.append("no evidence rows")
        pending = [e["id"] for e in data["evidence"] if status(data, e)[0] == "unverified"]
        if pending:
            err.append(f"not verified yet: {', '.join(pending)} (run verify, then the independent verifier)")
        for n, item in enumerate(data["storyline"], 1):
            bad = [i for i in item.get("evidence", []) if i in ids and status(data, ids[i])[0] != "verified"]
            if bad:
                err.append(f"storyline {n}: cites rows that are not verified ({', '.join(bad)}). "
                           "Repair them or rewrite the item without them")
        if not data["storyline"]:
            err.append("storyline is empty")
    return err, warn


# ------------------------------------------------------------------ verification (script pass)

def _fresh_text(path, src):
    """Open the source again, independently of the text saved when it was added."""
    if src["kind"] == "file":
        if not os.path.isfile(src["file"]):
            return None, "missing"
        return S.read_file(src["file"])["text"], "ok"
    try:
        if src["kind"] == "abstract":
            w = S.openalex_work(src.get("openalex") or src.get("doi"))
            return ("Abstract. " + w["abstract"], "ok") if w["abstract"] else (None, "unreachable")
        return S.read_url(src["url"])["text"], "ok"
    except HyraError as e:
        return None, ("missing" if re.search(r"HTTP (404|410)\b", str(e)) else "unreachable")
    except Exception:
        return None, "unreachable"


def _title_like(a, b):
    import difflib
    na, nb = norm(a).lower(), norm(b).lower()
    return bool(na and nb) and (na in nb or nb in na or difflib.SequenceMatcher(None, na, nb).ratio() >= 0.8)


def verify(path, data, only=None, log=print):
    """Re-open every source and repeat the excerpt and value tests. Writes row['verify']."""
    rows = [e for e in data["evidence"] if not only or e["id"] in only]
    texts, dois = {}, {}
    for sid in sorted({e["source"] for e in rows if e.get("source")}):
        src = by_id(data["sources"], sid, "source")
        texts[sid] = _fresh_text(path, src)
        log(f"  {sid}: {texts[sid][1]}")
        doi = src.get("doi")
        if doi:
            try:
                reg = S.crossref_doi(doi)
                if reg is not None:
                    dois[sid] = "ok" if _title_like(reg["title"], src.get("title", "")) else "mismatch"
                else:
                    dois[sid] = "ok" if S.doi_resolves(doi) else "mismatch"
            except Exception:
                dois[sid] = "unknown"
    for e in rows:
        if e["kind"] == "derived":
            env = {x["id"]: x["value"] for x in calc_inputs(data, e)}
            try:
                got = safe_calc(e["calc"], env)
                ok = abs(got - e["value"]) <= 1e-9 * max(1.0, abs(got))
            except Exception:
                ok = False
            e["verify"] = {"at": now(), "exists": "n/a", "excerpt": "n/a", "value": "ok" if ok else "mismatch"}
            continue
        text, state = texts[e["source"]]
        v = {"at": now(), "exists": state, "excerpt": "n/a", "value": "n/a", "doi": dois.get(e["source"], "n/a")}
        if text is not None:
            hit = find_excerpt(text, e["excerpt"], allow_near=True)
            v["excerpt"], v["ratio"], v["context"] = hit["result"], hit["ratio"], hit["context"]
            if hit["page"]:
                v["page"] = hit["page"]
        if e["kind"] == "value":
            v["value"] = "ok" if value_in_text(e["value"], e["excerpt"]) else "not_in_excerpt"
        e["verify"] = v
    data["verification"]["script_at"] = now()
    return rows


# ------------------------------------------------------------------ verification (independent agent)

VERDICT_FIELDS = {"value_correct": ("yes", "no", "na"), "supported": ("yes", "partly", "no"),
                  "relevant": ("yes", "partly", "no"), "tier_ok": ("yes", "no")}


def packet(data, only=None):
    """What the independent verifier sees: the claim, the excerpt and the passage around it as found
    in the source during the script check. Nothing from the researcher's notes or storyline."""
    sq = {q["id"]: q["text"] for q in data["sub_questions"]}
    rows = []
    for e in data["evidence"]:
        if only and e["id"] not in only:
            continue
        r = {"id": e["id"], "sub_question": sq.get(e["sq"], ""), "kind": e["kind"], "item": e["item"]}
        for k in ("statement", "value", "unit", "period", "geography", "scope", "method", "sample", "limitations", "calc"):
            if e.get(k) not in (None, ""):
                r[k] = e[k]
        if e["kind"] == "derived":
            r["inputs"] = [{k: x.get(k) for k in ("id", "item", "value", "unit", "period", "geography")}
                           for x in calc_inputs(data, e)]
        else:
            s = by_id(data["sources"], e["source"], "source")
            r["source"] = {k: s.get(k) for k in ("id", "title", "authors", "year", "publisher", "tier", "access", "url", "doi", "file")
                           if s.get(k)}
            r["excerpt"] = e["excerpt"]
            v = e.get("verify") or {}
            r["script_check"] = {k: v.get(k) for k in ("exists", "excerpt", "value", "doi", "page") if v.get(k)}
            r["passage_in_source"] = v.get("context") or "(the script could not open the source: open it yourself)"
        rows.append(r)
    return {"research_question": data["meta"]["question"], "scope": data["meta"].get("scope", {}),
            "tiers": list(TIERS), "rows": rows}


def apply_verdicts(data, verdicts, verifier="evidence-verifier"):
    if not isinstance(verdicts, list):
        raise HyraError("verdicts file must be a JSON list")
    errors = []
    for d in verdicts:
        try:
            row = by_id(data["evidence"], d.get("id"), "evidence")
            for f, allowed in VERDICT_FIELDS.items():
                if d.get(f) not in allowed:
                    raise HyraError(f"{f} must be one of {allowed}")
            if row["kind"] == "value" and d["value_correct"] == "na":
                raise HyraError("value_correct cannot be 'na' for a value row")
            clean = all(d[f] in ("yes", "na") for f in VERDICT_FIELDS)
            if not clean and not (d.get("note") or "").strip():
                raise HyraError("a note is required whenever an answer is not 'yes'")
            row["verdict"] = {**{f: d[f] for f in VERDICT_FIELDS}, "note": (d.get("note") or "").strip(),
                              "by": verifier, "at": now()}
        except HyraError as e:
            errors.append(f"{d.get('id')}: {e}")
    if errors:
        raise HyraError("verdicts rejected:\n  " + "\n  ".join(errors))
    data["verification"]["agent_at"] = now()
    data["verification"]["agent"] = verifier
    return [e["id"] for e in data["evidence"] if not e.get("verdict")]
