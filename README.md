# Hire your research assistant

**Brief it on a topic. Get back an Excel workbook where every number and every finding has its source and the exact passage it came from, checked twice.**

A Claude Code plugin for two jobs:

- **Data collection**: find the numbers on a topic (values, units, years, places), with a source for each.
- **Literature review material**: what the studies found, how they did it and with what limits, read from the full papers.

It returns two files:

- `<title>.xlsx`: one row per value or finding, with source, link, page, the quoted passage, source tier and verification status. More sheets: Sources, Conflicts, Search log, To obtain.
- `<title>.html`: the storyline of the findings, the verified evidence behind each one, simple charts and the main sources.

Everything it writes is in English. Excerpts stay in the language of the source, because they must match it word for word.

## Inspired by hire-your-mck

This plugin is inspired by [hire-your-mck](https://github.com/brianlee0113/hire-your-mck/tree/main) by brianlee0113, a Claude Code plugin that builds consulting-style slide decks in which every number is traced to its source in a workbook. hire-your-research-assistant applies the same idea, a receipt for every figure and a check before delivery, to research instead of slides: the output is the evidence itself, ready to verify, cite and reuse. It shares no code with hire-your-mck and is not affiliated with it.

## Install

From a terminal:

```
claude plugin marketplace add matpri/hire-your-research-assistant
claude plugin install hire-your-research-assistant@hire-your-research-assistant
```

Or inside Claude Code:

```
/plugin marketplace add matpri/hire-your-research-assistant
/plugin install hire-your-research-assistant@hire-your-research-assistant
```

Or just ask Claude Code: "Install github.com/matpri/hire-your-research-assistant".

Restart Claude Code afterwards so it picks up the skill and the verifier agent. To update later, run `claude plugin marketplace update hire-your-research-assistant` and then `claude plugin update hire-your-research-assistant@hire-your-research-assistant`.

The scripts need Python 3.9 or later with `openpyxl` and `pymupdf`; the assistant installs them on first use if they are missing (`pip install openpyxl pymupdf`).

Start it with the slash command, or just describe the task: requests such as "collect data on ..." or "prepare the material for a review of ..." load the skill on their own.

```
/hire-your-research-assistant:hire-your-research-assistant <your brief>
```

## The two ways to use it

The first question the assistant asks is where to look. The answer decides how the sources are found; everything after that (evidence rows, checks, outputs) is the same.

| | Option 1: search the web | Option 2: a folder of documents (full papers) |
|---|---|---|
| Best for | Data: statistics, registries, official reports, market figures | Reviews: methods, results and limits of specific papers |
| Who finds the sources | The assistant | You |
| What it reads | Open web pages and PDFs, open-access papers | Every PDF, Word, HTML, text, CSV and Excel file in the folder |
| Paywalled papers | Abstract only, marked as such, listed in "To obtain" | Read in full, because you supplied the PDF |

You can also choose **both**: the assistant reads your folder first and then searches for what is missing.

### Option 1: search the web

Use it when the numbers you need are published openly: statistical offices, grid operators, regulators, agencies, industry reports.

1. Give the topic, and if you can, the geography, the period and the exact quantity ("installed power in MW or stored energy in MWh?").
2. Answer the multiple-choice questions and approve the plan. Nothing is searched before you approve.
3. The assistant searches scholarly databases ([OpenAlex](https://openalex.org), with Crossref as a fallback) and the web, preferring the body that produces the number over an article that repeats it. Every query is logged.

Good to know:

- Pages that build their content with JavaScript (many dashboards) or need a login cannot be read. The assistant looks for the same data as a PDF or a download, and if there is none it reports a gap. You can save the page or file into a folder and point the assistant to it.
- Scientific papers behind a paywall are read only as abstracts. Rows taken from them say only what the abstract says, are marked "from abstract", and the paper goes to the "To obtain" sheet. For a review this is rarely enough: use Option 2.
- Without a key, OpenAlex shares a small daily budget among all users. Set the environment variable `OPENALEX_API_KEY` to use your own.

### Option 2: a folder of documents (full papers)

Use it for a literature review, or whenever the evidence is in documents you already have: papers from your library, reports, theses, project deliverables.

**Why it matters.** A review is about how a study reached its result: the model, the data, the case study, the assumptions, the limits. These live in the methods and results sections, not in the abstract. The assistant will not describe a paper it has not read in full, so the quality of a review depends on giving it the full texts.

**How to set it up**

1. Create one folder for the topic, for example `papers/energy-community-models/`. Subfolders are read too.
2. Put the full-text PDFs in it. Name the files so you can recognise them (`2023_Rossi_MILP_energy_community.pdf`); the assistant takes author, year and title from the paper itself.
3. Use PDFs that contain text. A scanned PDF (an image of the page) gives almost no text: the assistant reports it as unreadable instead of guessing. Run OCR on it first, or use the publisher's version.
4. Use papers you are entitled to read: your institution's subscriptions, open-access versions, author copies. The assistant does not fetch papers from sites that share them without permission.
5. Keep the folder where it is until the research is finished. Before delivery every source is opened again to check that each quoted passage is still there.

**How to brief it**

- Give the folder path and say what to extract from each paper, for example: the method, the objective function, the time resolution, the case study, the main result, the limits the authors name.
- Say whether it may add papers from the web (choose "both") or must stay inside the folder.
- If it finds papers you do not have, they are listed in "To obtain". Download them into the same folder and ask the assistant to read the new files: it adds them and takes the rows from the full text.

**What you get for each paper.** Review evidence is recorded as *finding* rows: the result in plain words, with `method`, `sample` and `limitations` as the paper states them, and the passage they come from. The numbers inside a finding (a cost reduction, a share of self-consumption) get their own value rows, so they are checked as numbers. When the papers disagree, the rows sit side by side in the Conflicts sheet.

## Examples

### Data collection: battery storage in Italy (web)

```
/hire-your-research-assistant:hire-your-research-assistant Collect the installed battery storage capacity in Italy year by year, both power (MW) and energy (MWh), cumulative and added each year. Search the web, primary sources first.
```

This was the plugin's first real run. The assistant asked whether "capacity" meant power or energy (both), which systems to include (grid-connected electrochemical storage, no pumped hydro), the period and the depth. It then worked from the grid operator's monthly reports and from industry reports based on the national plant registry, and delivered:

- a workbook with 158 rows from 10 sources, 155 of them verified;
- charts of the year-end stock and of the capacity added each year, in MW and MWh;
- the totals by size class (home, commercial, utility scale);
- 13 conflicts explained: the registry is revised after publication, so the figure for a given year differs between editions.

The independent verifier also failed three rows. In one source, the yearly values did not add up to the total printed by the same source; those rows stay in the workbook, marked as failed, and are not used in the report.

Other data briefs:

```
Collect the levelised cost of hydrogen from electrolysis in the EU, 2020-2025, with the assumptions behind each value. Search the web.
```

```
Extract every value of heat pump sales per country from the reports in ./reports/heat-pumps. Do not search the web.
```

### Literature review: algorithms used to model energy communities (folder of full papers)

```
/hire-your-research-assistant:hire-your-research-assistant Prepare the material for a review of the algorithms used to model renewable energy communities: optimisation (MILP, LP, MPC), game theory, agent-based models and heuristics. For each paper record the method, the objective, the time resolution and horizon, the case study, how costs or benefits are shared among members, the main result and the limitations. Use the papers in ./papers/energy-communities and then search for important papers that are missing.
```

What to expect:

1. **Questions**: review or data (review), where to look (both: folder first), period of publication, depth.
2. **Plan to approve**, for example:
   - Q1: which families of algorithms are used, and for what decisions (sizing, operation, sharing)?
   - Q2: what objectives and constraints do the models include?
   - Q3: at what time resolution and over what horizon do they run?
   - Q4: how is the benefit shared among members?
   - Q5: what limits do the authors report?

   It also states the inclusion criteria: which papers count and which do not.
3. **Reading**: the assistant reads every PDF in the folder in full and searches OpenAlex for the most cited and the most recent papers not in it. Papers it can only read as abstracts are listed in "To obtain".
4. **Rows**: one *finding* row per result, for example "A mixed-integer linear model that minimises the community's annual cost", with method, sample (the case study) and limitations taken from the paper, plus *value* rows for the numbers that matter (a cost reduction in %, a share of self-consumption).
5. **Checks**: every passage is checked against the PDF, and the independent verifier reads every row.
6. **Report**: the storyline groups the studies by family of algorithm and says what each family is used for, what it can and cannot represent, and where results diverge. The workbook can be filtered by method, which gives you the comparison table for the review.

Add the papers from "To obtain" to the folder and ask the assistant to continue: the rows that rested on abstracts are replaced by rows from the full text.

Other review briefs:

```
Material for a review of vehicle-to-grid and power system costs. Use the papers in ./papers/v2g and search for more.
```

```
From the papers in ./papers/flexibility, extract how each study models demand-side flexibility in buildings and what value it finds. Stay inside the folder.
```

## What happens in every run

1. It asks a few multiple-choice questions: data or review, web or folder, geography and period, depth.
2. It shows a plan (sub-questions, quantities and definitions, inclusion criteria, where it will search) and waits for your approval.
3. It finds and reads the sources and records the evidence.
4. A script opens every source again; an independent verifier agent judges every row; failed rows get one repair attempt.
5. It writes the storyline from verified rows only and builds the two files.
6. It tells you what is verified, what failed, where sources disagree, what it could not find, and which papers it could read only as abstracts.

The research lives in its own folder:

```
<topic>/
  <title>.xlsx         final workbook
  <title>.html         final report
  research.json        the research file both outputs are built from
  work/                extracted source texts, plans, verifier packets and verdicts, drafts
```

## Why it is reliable

Language models are good at finding sources and bad at being trusted with numbers. So the rules are enforced by scripts, not by instructions:

| Rule | How it is enforced |
|---|---|
| No row without a passage | A row is refused unless its excerpt is found, character for character, in the text of the source. |
| The number must be in the passage | A value is refused unless that number is written in the excerpt. Unit conversions, totals and shares are separate calculated rows, computed by the script. |
| Sources are opened twice | Before delivery a script opens every page, PDF and file again and repeats both tests. A changed digit fails. DOIs are checked against the registered title. |
| An independent verifier reads every row | A separate agent that has not seen the research receives only the row and the passage around it, and answers: is the value read correctly (unit, year, place, scope), does the passage support the row, is it relevant, is the source tier right? |
| Only verified rows are used | The HTML report can cite only rows that passed both checks. Failed rows stay in the Excel, marked, with the reason. |
| No typed numbers in the report | Figures enter the storyline as references to rows and are filled in by the build. A number typed by hand stops the build. |
| Secondary sources are traced | Each source has a tier (primary data, peer-reviewed, official report, grey literature, news, secondary). News and secondary sources must point to the original. |
| Disagreement is shown | Different values for the same quantity are detected and listed side by side with the likely reason. |
| Paywalls are not papered over | Without the full text, only the abstract is used, the rows say so, and the paper is listed in "To obtain". |
| Searches can be repeated | Every query is logged with where and when. |

What it cannot do: judge whether a source is right, read numbers off a chart that has no data labels, read scanned PDFs without OCR, or open pages that need a login or JavaScript. It tells you when it hits one of these.

## The workbook

| Sheet | Content |
|---|---|
| Read me | Question, scope, counts, how to read the statuses, gaps |
| Evidence | One row per value or finding: status and reason, sub-question, item, value, unit, period, geography, scope, statement, source, tier, link, page, **excerpt**, method / sample / limitations for studies, the verifier's answers and note |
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

MIT. See [LICENSE](LICENSE). The documents you research keep their own licences: do not commit papers you are not allowed to share to a public repository.
