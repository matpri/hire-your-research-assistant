"""Build the two deliverables from the research file: the Excel workbook and the HTML report."""
import html
import os
import re

from . import ops
from .store import fmt_value

STATUS_LABEL = {"verified": "Verified", "failed": "Failed", "unverified": "Not verified"}
TIER_LABEL = {"primary_data": "Primary data", "peer_reviewed": "Peer-reviewed", "official_report": "Official report",
              "grey_literature": "Grey literature", "news": "News", "secondary": "Secondary"}
KIND_LABEL = {"value": "Value", "text": "Text", "finding": "Finding", "derived": "Calculated"}


def cite(src):
    """Short citation: Surname et al. (2024) or Publisher (2024)."""
    a = src.get("authors")
    if isinstance(a, str):
        a = [x.strip() for x in re.split(r";|, (?=[A-Z][a-z])", a) if x.strip()]
    who = ""
    pub = (src.get("publisher") or "").lower()
    if a and len(a) == 1 and pub and (a[0].lower() in pub or pub in a[0].lower()):
        who = a[0]                      # an organisation as author: keep the whole name
    elif a:
        who = _surname(a[0]) + (" et al." if len(a) > 2 else f" and {_surname(a[1])}" if len(a) == 2 else "")
    who = who or src.get("publisher") or (src.get("title") or src["id"])[:40]
    return f"{who} ({src['year']})" if src.get("year") else who


def _surname(name):
    """'Maria Rossi' -> Rossi, 'Rossi, Maria' -> Rossi, 'Di Costanzo B' -> Di Costanzo."""
    name = name.strip()
    if "," in name:
        return name.split(",")[0].strip()
    parts = name.split()
    if len(parts) > 1 and re.fullmatch(r"[A-Z]{1,3}\.?|(?:[A-Z]\.)+", parts[-1]):
        return " ".join(parts[:-1])
    return parts[-1] if parts else name


def link(src):
    if src.get("doi"):
        return "https://doi.org/" + src["doi"]
    return src.get("url") or ""


def where(src):
    return link(src) or (os.path.basename(src["file"]) if src.get("file") else "")


def location(row):
    parts = [f"p. {row['page']}"] if row.get("page") else []
    if row.get("location"):
        parts.append(str(row["location"]))
    return ", ".join(parts)


def _disp(row):
    """Value as shown in the report: a derived value is rounded to 3 significant digits
    (94.7025 -> 94.7); a value taken from a source is shown as the source writes it."""
    v = row.get("value")
    if row.get("kind") == "derived" and isinstance(v, float) and not v.is_integer() and abs(v) < 1000:
        return float(f"{v:.3g}")
    if row.get("kind") == "derived" and isinstance(v, float):
        return float(round(v))
    return v


def vu(value, unit):
    """Value with its unit: 54%, 1,200 MW."""
    unit = unit or ""
    return fmt_value(value) + (unit if unit == "%" else f" {unit}" if unit else "")


def summary(data):
    st = [ops.status(data, e)[0] for e in data["evidence"]]
    used = {e.get("source") for e in data["evidence"] if e.get("source")}
    return {"rows": len(st), "verified": st.count("verified"), "failed": st.count("failed"),
            "unverified": st.count("unverified"), "sources": len(used),
            "abstract_only": sum(1 for s in data["sources"] if s.get("access") == "abstract_only"),
            "conflicts": len(ops.conflicts(data)), "searches": len(data["search_log"])}


# ------------------------------------------------------------------ Excel

def build_xlsx(data, out):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    HEAD = PatternFill("solid", fgColor="1F3A5F")
    FILL = {"verified": "D9F2E3", "failed": "F9D6D5", "unverified": "FFF1C9"}
    wrap = Alignment(wrap_text=True, vertical="top")
    src_by = {s["id"]: s for s in data["sources"]}
    sq = {q["id"]: q["text"] for q in data["sub_questions"]}
    conf_rows = {r["id"]: c["key"] for c in ops.conflicts(data) for r in c["rows"]}
    wb = Workbook()

    def sheet(title, headers, widths, rows, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws.append(headers)
        for c in ws[1]:
            c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), HEAD, Alignment(wrap_text=True, vertical="center")
        for r in rows:
            ws.append(["" if v is None else v for v in r])
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = wrap
        ws.freeze_panes = "A2"
        if rows:
            ws.auto_filter.ref = ws.dimensions
        return ws

    # --- Read me
    m, sm = data["meta"], summary(data)
    ver = data.get("verification", {})
    info = [
        ("Title", m["title"]), ("Research question", m["question"]),
        ("Mode", {"data": "Data collection", "review": "Literature review", "both": "Data collection and review"}[m["mode"]]),
        ("Scope", "; ".join(f"{k}: {v}" for k, v in (m.get("scope") or {}).items() if v)),
        ("Sources searched", ", ".join(m.get("source_modes", []))),
        ("Created", m.get("created", "")), ("", ""),
        ("Evidence rows", sm["rows"]), ("  verified", sm["verified"]), ("  failed", sm["failed"]),
        ("  not verified", sm["unverified"]), ("Sources used", sm["sources"]),
        ("Papers available as abstract only", sm["abstract_only"]), ("Conflicting values", sm["conflicts"]),
        ("Searches logged", sm["searches"]), ("", ""),
        ("Script check", ver.get("script_at", "not run")),
        ("Independent verifier", f"{ver.get('agent', '')} {ver.get('agent_at', 'not run')}".strip()), ("", ""),
        ("How to read this workbook", ""),
        ("Evidence", "One row per value or finding. 'Excerpt' is the passage copied from the source that contains it; "
                     "'Where' is the page or section."),
        ("Status", "Verified: the source was opened again, the excerpt is in it, the number is in the excerpt, and an "
                   "independent verifier confirmed the row says what the source says and is relevant. "
                   "Failed: one of these tests failed (see 'Why'). Not verified: a test could not be run."),
        ("Use", "Only verified rows are used in the HTML report. Failed rows are kept here so you can see what was rejected."),
        ("From abstract", "The full paper could not be opened; the row rests on the abstract alone. See 'To obtain'."),
        ("Conflicts", "Rows that give different values for the same quantity, with the likely reason."),
        ("Source tier", "Primary data > peer-reviewed > official report > grey literature > news / secondary. News and "
                        "secondary sources are traced to the original where it could be found."),
    ]
    for q in data["sub_questions"]:
        info.append((f"Sub-question {q['id']}", q["text"]))
    for g in data.get("gaps", []):
        info.append(("Gap", g))
    # Written by hand, not with sheet(): a label/text list has no header row, so no filter and no
    # frozen pane. (Adding them and removing them afterwards leaves a stale filter range and a
    # selection that points at a pane that no longer exists, which Excel "repairs" on opening.)
    ws = wb.active
    ws.title = "Read me"
    for r in info:
        ws.append(["" if v is None else v for v in r])
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 34, 120
    for row in ws.iter_rows():
        row[0].font = Font(bold=True)
        for c in row:
            c.alignment = wrap

    # --- Evidence
    head = ["ID", "Status", "Why", "Sub-question", "Type", "Item", "Value", "Unit", "Period", "Geography", "Scope",
            "Statement", "Source", "Tier", "Link or file", "Where", "Excerpt", "From abstract", "Method", "Sample",
            "Limitations", "Calculation", "Excerpt check", "Verifier", "Verifier note", "Conflict", "Source ID", "Note"]
    rows = []
    for e in data["evidence"]:
        st, why = ops.status(data, e)
        s = src_by.get(e.get("source"), {})
        v, d = e.get("verify") or {}, e.get("verdict") or {}
        verdict = "; ".join(f"{k.replace('_', ' ')}: {d[k]}" for k in ops.VERDICT_FIELDS if d.get(k)) if d else ""
        rows.append([
            e["id"], STATUS_LABEL[st], "; ".join(why), f"{e['sq']} {sq.get(e['sq'], '')}", KIND_LABEL[e["kind"]], e["item"],
            e.get("value"), e.get("unit"), e.get("period"), e.get("geography"), e.get("scope"), e.get("statement"),
            cite(s) if s else "calculated", TIER_LABEL.get(s.get("tier"), ""), where(s) if s else "", location(e),
            e.get("excerpt"), "yes" if e.get("from_abstract") else "", e.get("method"), e.get("sample"),
            e.get("limitations"), e.get("calc"), v.get("excerpt", ""), verdict, d.get("note", ""),
            conf_rows.get(e["id"], ""), e.get("source", ""), e.get("note"),
        ])
    ws = sheet("Evidence", head, [7, 12, 30, 34, 10, 32, 14, 10, 12, 14, 24, 44, 24, 15, 40, 14, 70, 9, 24, 24, 28,
                                  18, 12, 34, 40, 22, 9, 28], rows)
    for r, e in enumerate(data["evidence"], 2):
        st = ops.status(data, e)[0]
        ws.cell(r, 2).fill = PatternFill("solid", fgColor=FILL[st])
        ws.cell(r, 2).font = Font(bold=True)
        s = src_by.get(e.get("source"), {})
        if s and link(s):
            ws.cell(r, 15).hyperlink = link(s)
            ws.cell(r, 15).font = Font(color="0563C1", underline="single")

    # --- Sources
    rows = []
    for s in data["sources"]:
        mine = [e for e in data["evidence"] if e.get("source") == s["id"]]
        a = s.get("authors")
        rows.append([s["id"], cite(s), s.get("title"), "; ".join(a) if isinstance(a, list) else a, s.get("year"),
                     s.get("publisher"), TIER_LABEL.get(s.get("tier"), ""),
                     "Abstract only" if s.get("access") == "abstract_only" else "Full text", where(s), s.get("pages"),
                     s.get("accessed"), len(mine), sum(1 for e in mine if ops.status(data, e)[0] == "verified"),
                     s.get("original") or s.get("original_note"), s.get("note")])
    ws = sheet("Sources", ["ID", "Citation", "Title", "Authors", "Year", "Publisher / journal", "Tier", "Access",
                           "Link or file", "Pages", "Accessed", "Rows", "Verified rows", "Original source", "Note"],
               [7, 24, 60, 40, 8, 30, 16, 14, 50, 8, 12, 7, 9, 28, 30], rows)
    for r, s in enumerate(data["sources"], 2):
        if link(s):
            ws.cell(r, 9).hyperlink = link(s)
            ws.cell(r, 9).font = Font(color="0563C1", underline="single")

    # --- Conflicts
    rows = []
    for c in ops.conflicts(data):
        for e in c["rows"]:
            rows.append([c["key"], e["id"], e["item"], e["value"], e.get("unit"), e.get("period"), e.get("geography"),
                         e.get("scope"), cite(src_by[e["source"]]) if e.get("source") else "calculated",
                         STATUS_LABEL[ops.status(data, e)[0]], c["note"]])
    sheet("Conflicts", ["Quantity", "Row", "Item", "Value", "Unit", "Period", "Geography", "Scope", "Source", "Status",
                        "Likely reason for the difference"], [30, 7, 32, 14, 10, 12, 14, 26, 24, 12, 70], rows)

    # --- Search log
    rows = [[x.get("at"), x.get("engine"), x.get("query"), x.get("filters"), x.get("results"), x.get("note")]
            for x in data["search_log"]]
    sheet("Search log", ["When", "Where", "Query", "Filters", "Results", "Note"], [22, 16, 60, 30, 9, 60], rows)

    # --- To obtain
    rows = [[s["id"], cite(s), s.get("title"), link(s),
             sum(1 for e in data["evidence"] if e.get("source") == s["id"])]
            for s in data["sources"] if s.get("access") == "abstract_only"]
    sheet("To obtain", ["ID", "Citation", "Title", "Link", "Rows resting on the abstract"], [7, 24, 70, 50, 14], rows)

    wb.save(out)
    return sm


# ------------------------------------------------------------------ HTML

CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#1a2230;--muted:#5b6676;--line:#dfe3ea;--accent:#1f5fa8;--soft:#e8f0fa;
--ok:#1b7f4b;--okbg:#dff3e7;--bad:#b3261e;--badbg:#fbe1df;--wait:#8a6100;--waitbg:#fff0c7}
@media (prefers-color-scheme:dark){:root{--bg:#0f141b;--card:#171e28;--ink:#e6eaf0;--muted:#9aa6b6;--line:#263041;
--accent:#7fb4f2;--soft:#1b2a3d;--ok:#6fd49d;--okbg:#143424;--bad:#ff9d96;--badbg:#3d1a18;--wait:#f0c860;--waitbg:#3a2f10}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:980px;margin:0 auto;padding:40px 20px 64px}a{color:var(--accent)}
h1{font-size:2rem;line-height:1.2;margin:0 0 10px;letter-spacing:-.01em}
.q{font-size:1.1rem;color:var(--muted);margin:0 0 8px;max-width:70ch}.meta{color:var(--muted);font-size:.88rem;margin:0}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:24px 0}
.tile{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.tile b{display:block;font-size:1.6rem;line-height:1.2}.tile span{color:var(--muted);font-size:.85rem}
.note{background:var(--soft);border:1px solid var(--line);border-radius:12px;padding:14px 18px;font-size:.93rem;margin:0 0 8px}
.draft{background:var(--badbg);color:var(--bad);border:1px solid var(--bad);border-radius:12px;padding:12px 18px;font-weight:600;margin:0 0 20px}
section{margin-top:44px}h2{font-size:1.4rem;line-height:1.3;margin:0 0 10px}
.num{color:var(--accent);font-weight:700;font-size:.85rem;letter-spacing:.06em;text-transform:uppercase;margin:0 0 4px}
.story p{max-width:72ch;margin:0 0 14px}.story strong.v{white-space:nowrap}sup a{text-decoration:none;font-weight:600}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:16px 0}
.card h3{margin:0 0 2px;font-size:1rem}.card .sub{color:var(--muted);font-size:.85rem;margin:0 0 10px}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.9rem}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:.8rem;white-space:nowrap}tr:last-child td{border-bottom:0}
td.r{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;font-weight:600}
details{margin-top:4px}summary{cursor:pointer;color:var(--accent);font-size:.85rem}
blockquote{margin:6px 0 0;padding:6px 12px;border-left:3px solid var(--line);color:var(--muted);font-size:.88rem}
.badge{display:inline-block;font-size:.72rem;font-weight:600;border-radius:999px;padding:1px 8px;white-space:nowrap}
.verified{background:var(--okbg);color:var(--ok)}.failed{background:var(--badbg);color:var(--bad)}
.unverified{background:var(--waitbg);color:var(--wait)}.tier{background:var(--soft);color:var(--accent)}
svg{display:block;width:100%;height:auto}.bar{fill:var(--accent)}.lab{fill:var(--ink);font-size:13px}
.val{fill:var(--ink);font-size:13px;font-weight:600}.axis{stroke:var(--line)}
ol.src{padding-left:22px}ol.src li{margin-bottom:10px;font-size:.93rem}ul.plain{padding-left:20px}
footer{margin-top:48px;padding-top:16px;border-top:1px solid var(--line);color:var(--muted);font-size:.85rem}
"""


def esc(s):
    return html.escape("" if s is None else str(s))


def _chart(title, rows, labels, unit):
    W, L, R, bh, gap, T = 720, 230, 110, 22, 12, 8
    mx = max(abs(r["value"]) for r in rows) or 1
    H = T + len(rows) * (bh + gap)
    g = [f'<line class="axis" x1="{L}" x2="{L}" y1="{T - 4}" y2="{H - gap + 4}"/>']
    for i, (r, lab) in enumerate(zip(rows, labels)):
        y = T + i * (bh + gap)
        w = max(2, (W - L - R) * abs(r["value"]) / mx)
        lab = lab if len(lab) <= 30 else lab[:29] + "…"
        g.append(f'<text class="lab" x="{L - 10}" y="{y + bh / 2 + 4}" text-anchor="end">{esc(lab)}</text>'
                 f'<path class="bar" d="M{L} {y}h{w - 4}q4 0 4 4v{bh - 8}q0 4 -4 4h-{w - 4}z"><title>{esc(lab)}: '
                 f'{esc(vu(_disp(r), unit))} ({esc(r["id"])})</title></path>'
                 f'<text class="val" x="{L + w + 8}" y="{y + bh / 2 + 4}">{esc(vu(_disp(r), unit))}</text>')
    return (f'<div class="card"><h3>{esc(title)}</h3><p class="sub">{esc(unit)} · every bar is a verified row in the '
            f'table below</p><svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(title)}">{"".join(g)}</svg></div>')


def build_html(data, out, xlsx_name, draft=False):
    src_by = {s["id"]: s for s in data["sources"]}
    ev = {e["id"]: e for e in data["evidence"]}
    stat = {i: ops.status(data, e)[0] for i, e in ev.items()}
    usable = (lambda i: i in ev) if draft else (lambda i: stat.get(i) == "verified")
    refs, omitted = [], []

    def ref(sid):
        if sid not in refs:
            refs.append(sid)
        n = refs.index(sid) + 1
        return f'<sup><a href="#src{n}">[{n}]</a></sup>'

    def fill(text, ids):
        def sub(m):
            e = ev[m.group(1)]
            val = fmt_value(_disp(e)) if m.group(2) else vu(_disp(e), e.get("unit"))
            r = ref(e["source"]) if e.get("source") else ""
            return f'<strong class="v">{esc(val.strip())}</strong>{r}'
        return ops.PLACEHOLDER.sub(sub, esc(text))

    body = []
    n = 0
    for item in data["storyline"]:
        ids = [i for i in item.get("evidence", []) if usable(i)]
        used_ph = {m.group(1) for m in ops.PLACEHOLDER.finditer(item.get("headline", "") + item.get("text", ""))}
        if not ids or not used_ph <= set(ids):
            omitted.append(item.get("headline", "?"))
            continue
        n += 1
        part = [f'<section class="story"><p class="num">Finding {n}</p><h2>{fill(item["headline"], ids)}</h2>']
        part += [f"<p>{fill(p, ids)}</p>" for p in re.split(r"\n\s*\n", item["text"].strip())]
        ch = item.get("chart")
        if ch and all(usable(i) for i in ch["evidence"]):
            rows = [ev[i] for i in ch["evidence"]]
            key = ch.get("label_by", "geography")
            labels = [cite(src_by[r["source"]]) if key == "source" and r.get("source") else str(r.get(key) or r["item"]) for r in rows]
            if ch.get("sort", True) and key != "period":
                order = sorted(range(len(rows)), key=lambda k: -rows[k]["value"])
                rows, labels = [rows[k] for k in order], [labels[k] for k in order]
            part.append(_chart(ch["title"], rows, labels, rows[0].get("unit", "")))
        trs = []
        for i in ids:
            e = ev[i]
            s = src_by.get(e.get("source"))
            what = esc(e["item"]) + (f'<br><span style="color:var(--muted)">{esc(e["statement"])}</span>' if e.get("statement") else "")
            val = esc(vu(_disp(e), e.get("unit"))) if isinstance(e.get("value"), (int, float)) else ""
            ctx = ", ".join(str(x) for x in (e.get("geography"), e.get("period")) if x)
            if s:
                proof = (f'{esc(cite(s))}{ref(s["id"])} <span class="badge tier">{esc(TIER_LABEL.get(s.get("tier"), ""))}</span>'
                         + (' <span class="badge unverified">abstract only</span>' if e.get("from_abstract") else "")
                         + f'<details><summary>Excerpt{", " + esc(location(e)) if location(e) else ""}</summary>'
                           f'<blockquote>{esc(e["excerpt"])}</blockquote></details>')
            else:
                proof = f'Calculated: <code>{esc(e["calc"])}</code>'
            badge = f' <span class="badge {stat[i]}">{STATUS_LABEL[stat[i]]}</span>' if draft else ""
            trs.append(f'<tr><td>{esc(i)}{badge}</td><td>{what}</td><td class="r">{val}</td><td>{esc(ctx)}</td><td>{proof}</td></tr>')
        part.append('<div class="card tw"><table><thead><tr><th>Row</th><th>What</th><th>Value</th><th>Where, when</th>'
                    f'<th>Source and excerpt</th></tr></thead><tbody>{"".join(trs)}</tbody></table></div></section>')
        body.append("".join(part))

    conf = [c for c in ops.conflicts(data) if draft or sum(stat[r["id"]] == "verified" for r in c["rows"]) > 1]
    if conf:
        trs = []
        for c in conf:
            vals = "<br>".join(f'{esc(vu(_disp(r), r.get("unit")))} · '
                               f'{esc(cite(src_by[r["source"]]) if r.get("source") else "calculated")}'
                               f'{ref(r["source"]) if r.get("source") else ""} ({esc(r["id"])})'
                               for r in c["rows"] if draft or stat[r["id"]] == "verified")
            trs.append(f'<tr><td>{esc(c["rows"][0]["item"])}</td><td>{vals}</td><td>{esc(c["note"])}</td></tr>')
        body.append('<section><h2>Where sources disagree</h2><div class="card tw"><table><thead><tr><th>Quantity</th>'
                    f'<th>Values</th><th>Likely reason</th></tr></thead><tbody>{"".join(trs)}</tbody></table></div></section>')
    if data.get("gaps"):
        body.append('<section><h2>What could not be found</h2><ul class="plain">'
                    + "".join(f"<li>{esc(g)}</li>" for g in data["gaps"]) + "</ul></section>")
    if refs:
        lis = []
        for k, sid in enumerate(refs, 1):
            s = src_by[sid]
            a = s.get("authors")
            a = ", ".join(a[:6]) + (" et al." if len(a) > 6 else "") if isinstance(a, list) else (a or "")
            bits = [esc(x) for x in (a, f'({s["year"]})' if s.get("year") else "", s.get("title"), s.get("publisher")) if x]
            url = link(s)
            tail = f' <a href="{esc(url)}" target="_blank" rel="noopener">{esc(url)}</a>' if url else f' {esc(where(s))}'
            lis.append(f'<li id="src{k}">{". ".join(bits)}.{tail} <span class="badge tier">{esc(TIER_LABEL.get(s.get("tier"), ""))}</span></li>')
        body.append(f'<section><h2>Main sources</h2><p class="meta">The sources behind the findings above. '
                    f'All {len({e.get("source") for e in data["evidence"] if e.get("source")})} sources and every row '
                    f'are in <a href="{esc(xlsx_name)}">{esc(xlsx_name)}</a>.</p><ol class="src">{"".join(lis)}</ol></section>')

    m, sm = data["meta"], summary(data)
    scope = " · ".join(f"{esc(k)}: {esc(v)}" for k, v in (m.get("scope") or {}).items() if v)
    tiles = [(sm["sources"], "sources used"), (sm["verified"], "verified evidence rows"),
             (sm["failed"] + sm["unverified"], "rows rejected or unverified"), (sm["conflicts"], "conflicting values"),
             (sm["searches"], "searches logged")]
    head = (f'<h1>{esc(m["title"])}</h1><p class="q">{esc(m["question"])}</p>'
            f'<p class="meta">{esc(m.get("created", ""))}{" · " + scope if scope else ""}</p>'
            + ('<p class="draft" style="margin-top:16px">DRAFT. Verification is not complete: rows marked "Not verified" '
               'or "Failed" must not be used.</p>' if draft else "")
            + '<div class="tiles">' + "".join(f'<div class="tile"><b>{v}</b><span>{esc(l)}</span></div>' for v, l in tiles) + "</div>"
            + '<p class="note"><strong>How this was checked.</strong> Every figure and finding below is a row in the '
              'workbook with its source and the passage it was taken from. Each source was opened a second time by a '
              'script that looked for the passage and the number in it, and each row was then judged by an independent '
              'verifier that had not seen the research. Only rows that passed both are shown. Figures in the text are '
              'inserted from those rows, not typed.'
            + (f' {sm["abstract_only"]} paper(s) could only be read as an abstract; rows from them are marked.' if sm["abstract_only"] else "")
            + "</p>")
    foot = (f'<footer>Full data: <a href="{esc(xlsx_name)}">{esc(xlsx_name)}</a> (sheets: Evidence, Sources, Conflicts, '
            f'Search log, To obtain). Built with hire-your-research-assistant.</footer>')
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, '
           f'initial-scale=1"><title>{esc(m["title"])}</title><style>{CSS}</style></head><body><main>{head}{"".join(body)}{foot}'
           f'</main></body></html>')
    with open(out, "w", encoding="utf-8") as f:
        f.write(doc)
    return omitted
