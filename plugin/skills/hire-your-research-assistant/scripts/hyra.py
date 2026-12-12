"""hire-your-research-assistant: command line for the research file.

    python hyra.py <command> ... --help

Every command that changes research.json validates the change first and refuses it with a message
that says what to fix. Exit code 0 = done, 1 = refused or problems found.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hyra_lib import ops, outputs, sources  # noqa: E402
from hyra_lib.store import HyraError, by_id, load, new_research, now, save  # noqa: E402

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def read_json(path):
    if not os.path.isfile(path):
        raise HyraError(f"file not found: {path}")
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise HyraError(f"{path} is not valid JSON: {e}")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "research"


def cmd_init(a):
    os.makedirs(a.dir, exist_ok=True)
    path = os.path.join(a.dir, "research.json")
    if os.path.exists(path):
        raise HyraError(f"{path} already exists")
    save(path, new_research(a.title, a.question, a.mode))
    os.makedirs(os.path.join(a.dir, "work"), exist_ok=True)
    print(f"created {path}")


def cmd_set(a):
    d = load(a.research)
    if a.file:
        patch = read_json(a.file)
        allowed = {"title", "question", "mode", "scope", "source_modes", "folder", "sub_questions", "storyline", "gaps"}
        bad = set(patch) - allowed
        if bad:
            raise HyraError(f"cannot set {', '.join(sorted(bad))}; allowed: {', '.join(sorted(allowed))}")
        for k, v in patch.items():
            if k in ("sub_questions", "storyline", "gaps"):
                d[k] = v
            else:
                d["meta"][k] = v
        if "sub_questions" in patch:
            ids = [q.get("id") for q in d["sub_questions"]]
            if len(set(ids)) != len(ids) or not all(re.fullmatch(r"Q\d+", i or "") for i in ids):
                raise HyraError("sub-question ids must be unique and look like Q1, Q2, ...")
            orphan = sorted({e["sq"] for e in d["evidence"]} - set(ids))
            if orphan:
                raise HyraError(f"evidence rows still point to removed sub-question(s) {', '.join(orphan)}")
    if a.conflict_note:
        key, note = a.conflict_note
        if key not in {c["key"] for c in ops.conflicts(d)}:
            raise HyraError(f"no conflict with key {key!r}")
        d["conflict_notes"][key] = note
    save(a.research, d)
    print("saved")


def cmd_search(a):
    d = load(a.research)
    engine = a.engine
    try:
        if engine == "openalex":
            res = sources.search_openalex(a.query, a.from_year, a.to_year, a.limit, a.oa_only, a.sort)
        else:
            res = sources.search_crossref(a.query, a.from_year, a.to_year, a.limit)
    except Exception as e:
        if engine != "openalex":
            raise HyraError(f"search failed: {e}")
        print(f"OpenAlex failed ({e}); using Crossref instead", file=sys.stderr)
        engine, res = "crossref", sources.search_crossref(a.query, a.from_year, a.to_year, a.limit)
    flt = ", ".join(f"{k}={v}" for k, v in (("from", a.from_year), ("to", a.to_year), ("oa_only", a.oa_only or None),
                                           ("sort", a.sort)) if v)
    d["search_log"].append({"at": now(), "engine": engine, "query": a.query, "filters": flt, "results": len(res), "note": a.note or ""})
    save(a.research, d)
    for r in res:
        oa = "OA full text" if (r["oa_pdf"] or r["oa_page"]) and r["is_oa"] else ("closed" if r["is_oa"] is False else "?")
        ident = r["openalex"] or r["doi"]
        print(f"\n[{ident}] {r['title']}\n  {', '.join(r['authors'][:4])}{' et al.' if len(r['authors']) > 4 else ''} · "
              f"{r['year']} · {r['venue']} · {r['type']} · cited {r['cited_by']} · {oa}"
              + (f"\n  doi:{r['doi']}" if r["doi"] else "")
              + (f"\n  {r['abstract'][:a.abstract]}{'…' if len(r['abstract']) > a.abstract else ''}" if r["abstract"] and a.abstract else ""))
    print(f"\n{len(res)} result(s) from {engine}; search logged. Add a paper with: add-source --work <id or doi>")


def cmd_log_search(a):
    d = load(a.research)
    d["search_log"].append({"at": now(), "engine": a.engine, "query": a.query, "filters": a.filters or "",
                            "results": a.results, "note": a.note or ""})
    save(a.research, d)
    print("logged")


def _show_source(src, notes=()):
    print(f"{src['id']}: {src.get('title') or '(no title)'}\n  access: {src['access']} · {src['chars']:,} characters"
          + (f" · {src['pages']} pages" if src.get("pages") else "") + f"\n  text: {src['text_file']}")
    for n in notes:
        print(f"  NOTE: {n}")
    missing = [k for k in ("tier", "year", "authors", "publisher") if not src.get(k)]
    if missing:
        print(f"  still to set (set-source): {', '.join(missing)}")


def cmd_add_source(a):
    d = load(a.research)
    meta = read_json(a.meta) if a.meta else {}
    if a.tier:
        meta["tier"] = a.tier
    src, notes = ops.add_source(a.research, d, url=a.url, file=a.file, work=a.work, meta=meta)
    save(a.research, d)
    _show_source(src, notes)


def cmd_ingest(a):
    d = load(a.research)
    added, skipped = ops.ingest(a.research, d, a.folder)
    d["meta"]["folder"] = os.path.abspath(a.folder)
    save(a.research, d)
    for s in added:
        _show_source(s)
    for f, why in skipped:
        print(f"SKIPPED {f}: {why}")
    print(f"{len(added)} file(s) added, {len(skipped)} skipped")
    return 1 if skipped else 0


def cmd_set_source(a):
    d = load(a.research)
    meta = read_json(a.meta) if a.meta else {}
    if a.tier:
        meta["tier"] = a.tier
    if not meta:
        raise HyraError("nothing to set: give --meta file.json and/or --tier")
    ops.set_source(d, a.id, meta)
    save(a.research, d)
    print(f"{a.id} updated")


def cmd_sources(a):
    d = load(a.research)
    for s in d["sources"]:
        n = sum(1 for e in d["evidence"] if e.get("source") == s["id"])
        print(f"{s['id']} [{s.get('tier') or 'NO TIER'}] {s['access']} · {n} row(s) · {outputs.cite(s)} · "
              f"{(s.get('title') or '')[:80]} · {s['text_file']}")


def cmd_find(a):
    d = load(a.research)
    hits = ops.find_in_source(a.research, d, a.id, a.term, a.limit)
    for h in hits:
        print(f"--- {a.id}" + (f" p. {h['page']}" if h["page"] else "") + f"\n{h['snippet']}\n")
    print(f"{len(hits)} hit(s)")


def _evidence(a, fn, verb):
    d = load(a.research)
    rows = read_json(a.file)
    rows = rows if isinstance(rows, list) else [rows]
    done, errors = fn(a.research, d, rows)
    save(a.research, d)
    if done:
        print(f"{verb}: {', '.join(done)}")
    for i, msg in errors:
        print(f"REFUSED row {i + 1} ({rows[i].get('id') or rows[i].get('item', '?')}): {msg}")
    return 1 if errors else 0


def cmd_add_evidence(a):
    return _evidence(a, ops.add_evidence, "added")


def cmd_update_evidence(a):
    return _evidence(a, ops.update_evidence, "updated (verification cleared)")


def cmd_drop_evidence(a):
    d = load(a.research)
    ops.drop_evidence(d, a.ids)
    save(a.research, d)
    print(f"removed {', '.join(a.ids)}")


def cmd_check(a):
    d = load(a.research)
    err, warn = ops.check(a.research, d, final=a.final)
    for w in warn:
        print(f"warning: {w}")
    for e in err:
        print(f"ERROR: {e}")
    print(f"{len(err)} error(s), {len(warn)} warning(s)")
    return 1 if err else 0


def _only(d, a):
    if getattr(a, "failed", False):
        return [e["id"] for e in d["evidence"] if ops.status(d, e)[0] != "verified"]
    return a.only or None


def cmd_verify(a):
    d = load(a.research)
    print("opening every source again…")
    rows = ops.verify(a.research, d, _only(d, a))
    save(a.research, d)
    bad = 0
    for e in rows:
        v = e["verify"]
        flag = v["exists"] in ("missing", "unreachable") or v["excerpt"] == "not_found" or v["value"] in ("not_in_excerpt", "mismatch") or v.get("doi") == "mismatch"
        bad += flag
        if flag or v["excerpt"] == "near_match":
            print(f"  {e['id']}: source {v['exists']}, excerpt {v['excerpt']}, value {v['value']}, doi {v.get('doi', 'n/a')}")
    print(f"script check done: {len(rows)} row(s), {bad} with problems. Next: packet, then the independent verifier.")
    return 1 if bad else 0


def cmd_packet(a):
    d = load(a.research)
    p = ops.packet(d, _only(d, a))
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=1)
    print(f"{len(p['rows'])} row(s) written to {a.out}")


def cmd_apply_verdicts(a):
    d = load(a.research)
    left = ops.apply_verdicts(d, read_json(a.file), a.verifier)
    save(a.research, d)
    print("verdicts stored" + (f"; still without a verdict: {', '.join(left)}" if left else ""))
    cmd_status(a)
    return 1 if left else 0


def cmd_status(a):
    d = load(a.research)
    sm = outputs.summary(d)
    print(f"{sm['rows']} rows: {sm['verified']} verified, {sm['failed']} failed, {sm['unverified']} not verified · "
          f"{sm['sources']} sources · {sm['conflicts']} conflict(s)")
    for e in d["evidence"]:
        st, why = ops.status(d, e)
        if st != "verified":
            note = (e.get("verdict") or {}).get("note", "")
            print(f"  {e['id']} {st}: {'; '.join(why)}" + (f" | verifier: {note}" if note else "")
                  + (f" | repairs used: {e['repairs']}" if e.get("repairs") else ""))


def cmd_build(a):
    d = load(a.research)
    err, warn = ops.check(a.research, d, final=True)
    if err and not a.draft:
        for e in err:
            print(f"ERROR: {e}")
        raise HyraError("not ready to build. Fix the errors above, or use --draft for a clearly marked draft")
    folder = os.path.dirname(os.path.abspath(a.research))
    is_draft = bool(a.draft and err)
    if is_draft:
        # only the final, verified outputs live next to research.json; drafts go to work/
        folder = os.path.join(folder, "work")
        os.makedirs(folder, exist_ok=True)
    name = slug(d["meta"]["title"]) + ("-DRAFT" if is_draft else "")
    xlsx, page = os.path.join(folder, name + ".xlsx"), os.path.join(folder, name + ".html")
    sm = outputs.build_xlsx(d, xlsx)
    omitted = outputs.build_html(d, page, os.path.basename(xlsx), draft=is_draft)
    for w in warn:
        print(f"warning: {w}")
    for h in omitted:
        print(f"warning: storyline item left out of the HTML (cites unverified rows): {h}")
    print(f"{xlsx}\n{page}\n{sm['verified']} of {sm['rows']} rows verified, {sm['failed']} failed, {sm['unverified']} not verified")


def main(argv=None):
    p = argparse.ArgumentParser(prog="hyra.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, research=True):
        s = sub.add_parser(name, help=help_)
        s.set_defaults(fn=fn)
        if research:
            s.add_argument("research", help="path to research.json")
        return s

    s = add("init", cmd_init, "create a research folder with an empty research.json", research=False)
    s.add_argument("dir"); s.add_argument("--title", required=True); s.add_argument("--question", required=True)
    s.add_argument("--mode", required=True, choices=["data", "review", "both"])

    s = add("set", cmd_set, "set plan, scope, storyline, gaps (from a JSON file) or a conflict note")
    s.add_argument("--file"); s.add_argument("--conflict-note", nargs=2, metavar=("KEY", "NOTE"))

    s = add("search", cmd_search, "search scholarly literature (OpenAlex, Crossref fallback); logged automatically")
    s.add_argument("query"); s.add_argument("--from-year", type=int); s.add_argument("--to-year", type=int)
    s.add_argument("--limit", type=int, default=15); s.add_argument("--oa-only", action="store_true")
    s.add_argument("--sort", choices=["cited"]); s.add_argument("--engine", default="openalex", choices=["openalex", "crossref"])
    s.add_argument("--abstract", type=int, default=300, help="characters of abstract to print (0 = none)")
    s.add_argument("--note")

    s = add("log-search", cmd_log_search, "log a search made with another tool (web search, a database site)")
    s.add_argument("--engine", required=True); s.add_argument("--query", required=True)
    s.add_argument("--results", type=int, required=True); s.add_argument("--filters"); s.add_argument("--note")

    s = add("add-source", cmd_add_source, "add a web page / PDF url, a local file, or a paper by DOI / OpenAlex id")
    s.add_argument("--url"); s.add_argument("--file"); s.add_argument("--work", help="DOI or OpenAlex id (W...)")
    s.add_argument("--meta", help="JSON file with title, authors, year, publisher, tier, doi, original, original_note, note")
    s.add_argument("--tier", choices=ops.TIERS)

    s = add("ingest", cmd_ingest, "add every readable document in a folder as a source")
    s.add_argument("folder")

    s = add("set-source", cmd_set_source, "set the metadata of a source")
    s.add_argument("id"); s.add_argument("--meta"); s.add_argument("--tier", choices=ops.TIERS)

    add("sources", cmd_sources, "list sources")

    s = add("find", cmd_find, "show where a word or phrase appears in a source, with page numbers")
    s.add_argument("id"); s.add_argument("term"); s.add_argument("--limit", type=int, default=12)

    s = add("add-evidence", cmd_add_evidence, "add evidence rows from a JSON file (object or list)")
    s.add_argument("--file", required=True)
    s = add("update-evidence", cmd_update_evidence, "change existing rows (each object needs 'id'); clears their verification")
    s.add_argument("--file", required=True)
    s = add("drop-evidence", cmd_drop_evidence, "remove rows")
    s.add_argument("ids", nargs="+")

    s = add("check", cmd_check, "check the research file against the rules")
    s.add_argument("--final", action="store_true", help="also require verification, conflict notes and a storyline")

    s = add("verify", cmd_verify, "open every source again and re-test excerpts and values")
    s.add_argument("--only", nargs="+"); s.add_argument("--failed", action="store_true", help="only rows not yet verified")
    s = add("packet", cmd_packet, "write the packet for the independent verifier")
    s.add_argument("--out", required=True); s.add_argument("--only", nargs="+"); s.add_argument("--failed", action="store_true")
    s = add("apply-verdicts", cmd_apply_verdicts, "store the verifier's verdicts")
    s.add_argument("--file", required=True); s.add_argument("--verifier", default="evidence-verifier")
    add("status", cmd_status, "counts and the reason for every row that is not verified")

    s = add("build", cmd_build, "write the Excel workbook and the HTML report")
    s.add_argument("--draft", action="store_true", help="build even if checks fail; outputs are marked DRAFT and written to work/")

    a = p.parse_args(argv)
    try:
        return a.fn(a) or 0
    except HyraError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
