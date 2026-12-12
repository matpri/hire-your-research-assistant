---
name: hire-your-research-assistant
description: Research one topic and return an Excel workbook where every number and every finding has its source and the exact passage it was taken from, plus an HTML report with the storyline. Use when the user asks to collect data or figures on a topic, gather evidence or sources, build a dataset from reports or papers, prepare the material for a literature review, extract values from a folder of PDFs, or "find the numbers with sources" for an article. Works from the web (scholarly databases and primary sources), from a folder of documents, or both. Every row is checked a second time by a script and by an independent verifier before it can be used.
---

# Hire your research assistant

You research one topic and deliver two files:

- `<title>.xlsx`: one row per value or finding, each with its source, the passage it was copied from, the page, and a verification status. Further sheets: Sources, Conflicts, Search log, To obtain.
- `<title>.html`: the storyline, the verified evidence behind each finding, simple charts and the main sources.

Reliability is the whole point. A row the user cannot trust is worse than a missing row. The scripts enforce the rules below, so work with them, never around them.

**Everything you write is in English**: questions to the user, the plan, row text, the storyline, both files. If a source is in another language, quote the excerpt in the original language (it must match the source) and write `item` and `statement` in English.

## The rules the scripts enforce

1. **No row without a passage.** Every value or finding carries an `excerpt` copied character for character from the source text. The script refuses a row whose excerpt is not in the source.
2. **The number must be in the excerpt.** Record a value exactly as the source writes it (same magnitude, same unit). Conversions and sums go in a `derived` row with a `calc`, never in your head.
3. **Quote only from the extracted text.** Excerpts come from the `work/S*.txt` files the scripts write. Text returned by a web-fetch or search tool is a summary: never quote from it, never reconstruct a sentence from memory.
4. **Every row is verified twice**: the script opens each source again and repeats the tests; then an independent verifier, which has not seen your work, judges each row. You never verify your own rows.
5. **Only verified rows reach the report.** Failed rows stay in the Excel, marked, with the reason.
6. **No typed numbers in the storyline.** Figures enter the text as `{{E12}}` placeholders and are filled in from the rows. Years are the only numbers you may type.
7. **Secondary sources are traced.** A number found in news or in a paper citing someone else is traced to the original, and the original is what you cite.
8. **Disagreement is shown.** When sources give different values for the same quantity, keep them all and explain the difference.

If a rule blocks you, the answer is to find better evidence or to report a gap. A gap honestly reported is a good result.

## Setup

The scripts are in `scripts/` next to this file. Call them as `python <skill dir>/scripts/hyra.py <command>`; every command has `--help`. They need `openpyxl` and `pymupdf`: if a command reports one missing, run `pip install openpyxl pymupdf` and retry.

All state lives in one file, `research.json`, in a folder you create for the research. Change it only through the commands. Read `references/commands.md` once before the first command: it lists every command and the JSON each one takes.

## Step 1. Understand the brief

Ask before you search. Ask as multiple choice, in one round, using a question tool with selectable options if you have one; otherwise as numbered options. Skip a question the brief already answers. Mark your recommended option.

1. **Purpose**: collect data (numbers with units, years, places) · review the literature (what studies found, how, with what limits) · both.
2. **Where to look**: the web · a folder of documents I give you · both. If a folder is involved and no path was given, ask for it.
3. **Scope**: geography and period. Offer concrete options that fit the topic.
4. **Depth**: quick (about 10 sources) · standard (about 25) · deep (50 or more).
5. Only if it changes the search: which source types to prefer, or a definition that could be read two ways ("installed capacity": power in MW or energy in MWh?).

## Step 2. Plan, then wait for approval

Write a short plan and show it to the user:

- the research question in one sentence;
- 3 to 7 sub-questions (Q1, Q2, ...) that together answer it, without overlapping;
- for data: the quantities you will look for, each with unit and definition;
- for a review: what counts as a relevant study (inclusion and exclusion criteria);
- where you will search and the source types you will prefer;
- what will be out of scope.

**Do not search until the user approves the plan.** Then create the research folder inside the user's working folder, named after the topic, and store the plan:

```
python hyra.py init "<folder>" --title "..." --question "..." --mode data|review|both
python hyra.py set "<folder>/research.json" --file plan.json
```

## Step 3. Find and add sources

Read `references/searching.md` for search tactics, the source tiers and how to handle paywalls.

- **Folder**: `ingest <research.json> <folder>` adds every PDF, Word, text, HTML, CSV and Excel file. Then set tier, authors, year and publisher of each with `set-source`.
- **Papers**: `search <research.json> "<query>" --from-year ...` queries OpenAlex and logs the search. Add a paper with `add-source --work <DOI or OpenAlex id>`: the script takes the open-access full text if there is one, otherwise the abstract, and then tells you it is *abstract only*.
- **Data and reports**: use your web search tool to locate the primary source (statistical office, agency, regulator, the report itself), then `add-source --url <direct link to the page or PDF>`. Log every web search with `log-search`.

Prefer the highest tier that carries the number: primary data, then peer-reviewed papers, then official reports. Give every source a tier when you add it.

**A review needs full papers.** A paper available only as an abstract can support a row about what the abstract says and nothing more. It is listed in the "To obtain" sheet so the user can add the PDF to the folder and you can ingest it. Tell the user how many papers are in that state. Never look for copies on sites that share papers without the publisher's permission.

If the script cannot open a page (blocked, or it needs JavaScript), look for the same document as a PDF or on the publisher's own site. If that fails, record it in `gaps` and, if it matters, ask the user to save the page or PDF into the folder. Do not enter its content by hand.

## Step 4. Extract evidence

For each source, read its text file (`work/S3.txt`; long documents: use `find <research.json> S3 "<term>"` to jump to the passages, then read around them). Write the rows to a JSON file and add them with `add-evidence`. Field by field rules, with examples for every kind of row, are in `references/evidence.md`: read it before the first row.

In short:

- `value` rows: one number each, with `unit`, `period`, `geography`, and `scope` for anything that defines the number (scenario, sector, gross or net, nominal or real). Give rows that measure the same quantity the same `quantity_key`, so disagreements are detected.
- `text` rows: a fact, definition or date that is not a number.
- `finding` rows (reviews): what a study found, in your words in `statement`, with `method`, `sample` and `limitations` as the paper states them.
- `derived` rows: `calc` over other rows (`E3 / E1 * 100`), for conversions, totals, shares and growth.

When the script refuses a row, read the message, go back to the source text and fix the row. Do not weaken the excerpt until it passes, and do not move a number you could not find into a `text` row.

Run `check <research.json>` as you go. Resolve each conflict it reports: look at why the values differ (year, scope, definition, unit, an error) and record the reason with `set --conflict-note <key> "<reason>"`. List what you looked for and could not find in `gaps`.

Stop collecting when every sub-question has evidence from more than one independent source where such sources exist, or when further searches return nothing new. Then say what is thin.

## Step 5. Verify

Read `references/verification.md` and follow it exactly. The sequence is:

1. `verify <research.json>`: the script opens every source again and re-tests each row.
2. `packet <research.json> --out packet.json`: the file for the verifier.
3. Start the **independent verifier** as a separate agent (`evidence-verifier`, shipped with this plugin). It receives the packet and nothing else from you, and writes `verdicts.json`.
4. `apply-verdicts <research.json> --file verdicts.json`, then `status`.
5. One repair round for rows that failed: correct them from the source with `update-evidence` or drop them, then repeat 1 to 4 for those rows only (`--failed`). A row that fails twice stays failed.

If you cannot start a separate agent in this environment, do not judge the rows yourself. Build with `--draft`, and tell the user the independent check was not run.

## Step 6. Storyline and build

Write the storyline only now, from verified rows only. Read `references/storyline.md` first.

- 3 to 7 findings. Each has a `headline` that states the finding as a full sentence, a `text` of one to three short paragraphs, and the `evidence` ids it rests on.
- Numbers come from rows: `{{E12}}` inserts value and unit, `{{E12:v}}` the value alone.
- Add a `chart` where a few numbers are compared (same unit).
- Say what the evidence does not show. Do not go beyond the rows.

```
python hyra.py set <research.json> --file storyline.json
python hyra.py build <research.json>
```

`build` refuses to run while anything is unverified, a conflict is unexplained or the storyline breaks a rule. Fix what it reports. Do not use `--draft` to get around it, except in the case named in Step 5.

## Step 7. Hand over

Give the user the two file paths and, in a few lines:

- how many rows are verified, failed and not verified, and how many sources were used;
- the findings in one sentence each;
- conflicts between sources worth knowing;
- gaps, and the papers that could only be read as abstracts (the "To obtain" sheet), with how to add them;
- anything about the run that limits trust in the result. Say it plainly.

## Reference files

| File | Read it |
|---|---|
| `references/commands.md` | before the first command |
| `references/searching.md` | before Step 3 |
| `references/evidence.md` | before the first evidence row |
| `references/verification.md` | before Step 5 |
| `references/storyline.md` | before Step 6 |
| `examples/` | the JSON input files of a small run: plan, rows, verdicts, storyline |
