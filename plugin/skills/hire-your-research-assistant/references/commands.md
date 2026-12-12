# Commands

All commands: `python <skill dir>/scripts/hyra.py <command> <research.json> ...`. Exit code 0 means done; 1 means refused or problems found, with a message that says what to fix. Write JSON input files into the research folder (for example `work/rows-S3.json`) and pass them with `--file`.

| Command | What it does |
|---|---|
| `init <dir> --title T --question Q --mode data\|review\|both` | Creates `<dir>/research.json` and `<dir>/work/`. |
| `set <r> --file plan.json` | Sets any of: `title`, `question`, `mode`, `scope`, `source_modes`, `folder`, `sub_questions`, `storyline`, `gaps`. Lists are replaced whole. |
| `set <r> --conflict-note KEY "reason"` | Explains a conflict reported by `check`. |
| `search <r> "query" [--from-year Y] [--to-year Y] [--limit N] [--oa-only] [--sort cited] [--engine crossref]` | Scholarly search (OpenAlex; Crossref if OpenAlex fails). Prints id, title, authors, year, venue, citations, open-access state and the start of the abstract. Logged automatically. |
| `log-search <r> --engine "web search" --query "..." --results N [--note "..."]` | Logs a search made with another tool. |
| `add-source <r> --url U \| --file F \| --work DOI_or_OpenAlex_id [--tier T] [--meta m.json]` | Adds one source, saves its text to `work/S<n>.txt`, prints what is still to set. |
| `ingest <r> <folder>` | Adds every readable document in a folder (and subfolders). |
| `set-source <r> S3 [--tier T] [--meta m.json]` | Sets `title`, `authors`, `year`, `publisher`, `tier`, `doi`, `url`, `original`, `original_note`, `note`. |
| `sources <r>` | Lists sources with tier, access and number of rows. |
| `find <r> S3 "term" [--limit N]` | Shows each place a word or phrase appears in a source, with page numbers. |
| `add-evidence <r> --file rows.json` | Adds rows (one object or a list). Valid rows are added; refused rows are listed with the reason. |
| `update-evidence <r> --file rows.json` | Changes rows; each object needs `id` and the fields to change (`null` removes a field). Clears the row's verification. |
| `drop-evidence <r> E4 E9` | Removes rows. |
| `check <r> [--final]` | Tests the file against the rules. `--final` also requires verification, conflict notes and a storyline. |
| `verify <r> [--only E3 E7] [--failed]` | Opens every source again and re-tests excerpts and values. |
| `packet <r> --out packet.json [--only ...] [--failed]` | Writes the packet for the independent verifier. |
| `apply-verdicts <r> --file verdicts.json` | Stores the verifier's verdicts and prints the status. |
| `status <r>` | Counts, and the reason for every row that is not verified. |
| `build <r> [--draft]` | Writes `<title>.xlsx` and `<title>.html` next to `research.json`. With `--draft`, while checks still fail, writes `<title>-DRAFT.xlsx` and `<title>-DRAFT.html` to `work/` instead, so that only final outputs sit next to `research.json`. |

## plan.json

```json
{
  "scope": {"geography": "Italy", "period": "2015-2025", "notes": "grid-connected stationary batteries only"},
  "source_modes": ["web", "folder"],
  "sub_questions": [
    {"id": "Q1", "text": "How much battery storage capacity is installed in Italy, by year?"},
    {"id": "Q2", "text": "How is it split between residential, commercial and utility-scale systems?"}
  ]
}
```

`source_modes`: `web`, `folder` or both. Sub-question ids are `Q1`, `Q2`, ... and must be unique.

## Source metadata (m.json)

```json
{"title": "Rapporto statistico 2024", "authors": ["GSE"], "year": 2025, "publisher": "Gestore dei Servizi Energetici",
 "tier": "primary_data"}
```

`authors` is a list of names. When the author is an organisation, give its name as the only author and make sure the same name appears in `publisher`: the citation then keeps the whole name ("Terna (2026)"). Tiers: `primary_data`, `peer_reviewed`, `official_report`, `grey_literature`, `news`, `secondary`. A `news` or `secondary` source needs `original` (the id of the original source, added separately) or `original_note` (why the original could not be found).

## What the scripts keep for you

- `work/S<n>.txt`: the text of each source, with `[[page N]]` markers for PDFs. This is the only text you may quote from.
- Ids: sources `S1...`, evidence `E1...` are assigned by the scripts. Never renumber them.
- `page`: filled in from where the excerpt was found. Add `location` yourself for a section, table or figure ("Table 3", "Section 4.2").
