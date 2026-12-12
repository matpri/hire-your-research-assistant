# Hire your research assistant

**Brief it on a topic. Get back an Excel workbook where every number and every finding has its source and the exact passage it came from, checked twice.**

A Claude Code plugin for two jobs:

- **Data collection**: find the numbers on a topic (values, units, years, places) with a source for each.
- **Literature review material**: what the studies found, how, and with what limits, read from the full papers.

It searches the web (scholarly databases and primary sources), reads a folder of reports and papers you give it, or both. It returns:

- `<title>.xlsx`: one row per value or finding, with source, link, page, the quoted passage, source tier and verification status. More sheets: Sources, Conflicts, Search log, To obtain.
- `<title>.html`: the storyline of the findings, the verified evidence behind each one, simple charts and the main sources.

Everything it writes is in English.

> Inspired by [hire-your-mck](https://github.com/brianlee0113/hire-your-mck/tree/main) by Brian Lee, which builds consulting-style decks with a source for every number. This plugin takes the same idea, a receipt for every figure and a check before delivery, and applies it to research: no slides, just evidence you can verify. It shares no code with hire-your-mck and is not affiliated with it.

## Why it is reliable

Language models are good at finding sources and bad at being trusted with numbers. So the rules are enforced by scripts, not by instructions:

| Rule | How it is enforced |
|---|---|
| No row without a passage | A row is refused unless its excerpt is found, character for character, in the text of the source. |
| The number must be in the passage | A value is refused unless that number is written in the excerpt. Unit conversions and totals are separate calculated rows, computed by the script. |
| Sources are opened twice | Before delivery a script downloads every page and PDF again and repeats both tests. A changed digit fails. DOIs are checked against the registered title. |
| An independent verifier reads every row | A separate agent that has not seen the research receives only the row, the excerpt and the passage around it, and answers: is the value read correctly (unit, year, place, scope), does the passage support the row, is it relevant? |
| Only verified rows are used | The HTML report can cite only rows that passed both checks. Failed rows stay in the Excel, marked, with the reason. |
| No typed numbers in the report | Figures enter the storyline as references to rows and are filled in by the build. A number typed by hand stops the build. |
| Secondary sources are traced | Each source has a tier (primary data, peer-reviewed, official report, grey literature, news, secondary). News and secondary sources must point to the original. |
| Disagreement is shown | Different values for the same quantity are detected and listed side by side with the likely reason. |
| Paywalls are not papered over | If no open-access copy of a paper exists, only its abstract is used, rows are marked "from abstract", and the paper is listed in "To obtain" so you can add the PDF. |
| Searches can be repeated | Every query is logged with where and when. |

What it cannot do: judge whether a source is right, read numbers off charts, or open pages that need a login or JavaScript. It tells you when it hits one of these.

## Install

In Claude Code:

```
/plugin marketplace add matpri/hire-your-research-assistant
/plugin install hire-your-research-assistant@hire-your-research-assistant
```

Restart Claude Code. The scripts need Python 3.9+ with `openpyxl` and `pymupdf`; the skill installs them on first use if they are missing.

## Use

```
/hire-your-research-assistant Collect data on installed battery storage capacity in Italy, 2015-2025, by segment. Search the web.
```

```
/hire-your-research-assistant Material for a review on vehicle-to-grid and power system costs. Use the papers in ./papers and search for more.
```

What happens:

1. It asks a few multiple-choice questions: data or review, web or folder, geography and period, depth.
2. It shows a plan (sub-questions, quantities and definitions, where it will search) and waits for your approval.
3. It finds and reads the sources, and records the evidence.
4. A script re-opens every source; an independent verifier agent judges every row; failed rows get one repair attempt.
5. It writes the storyline from verified rows and builds the two files.
6. It tells you what is verified, what failed, where sources disagree, what it could not find, and which papers it could only read as abstracts.

To use papers behind a paywall, put the PDFs in a folder and point the assistant to it.

Scholarly search uses [OpenAlex](https://openalex.org). Without a key it shares a small daily budget; set `OPENALEX_API_KEY` for your own. If OpenAlex is unavailable the search falls back to Crossref.

## The workbook

| Sheet | Content |
|---|---|
| Read me | Question, scope, counts, how to read the statuses, gaps |
| Evidence | One row per value or finding: status and reason, sub-question, item, value, unit, period, geography, scope, statement, source, tier, link, page, **excerpt**, method / sample / limitations for studies, verifier's answers and note |
| Sources | Every source with tier, access (full text or abstract only), link, number of rows |
| Conflicts | Values that differ for the same quantity, with the likely reason |
| Search log | Every query |
| To obtain | Papers available only as an abstract |

## How it is built

```
plugin/
  skills/hire-your-research-assistant/
    SKILL.md              the workflow
    references/           commands, searching, evidence rules, verification, storyline, verifier brief
    scripts/hyra.py       command line; every change to the research file is validated
    scripts/hyra_lib/     text matching, source reading, rules, Excel and HTML builders
    examples/             input files of a small run
  agents/evidence-verifier.md   the independent verifier
tests/test_rules.py       offline tests of the reliability rules
```

All state is one file, `research.json`. The scripts are the only thing that writes it, and they can be used without Claude:

```
python plugin/skills/hire-your-research-assistant/scripts/hyra.py --help
python -m unittest discover tests
```

## Licence

MIT. See [LICENSE](LICENSE).
