# Storyline and report

The storyline is what the evidence adds up to: a short sequence of findings, each resting on verified rows. Write it after verification, and only from rows whose status is Verified (`status` lists the others).

## storyline.json

```json
{
  "storyline": [
    {
      "headline": "Solar loses almost half of its market value by 2045",
      "text": "In a scenario where renewables reach {{E3}} of European electricity consumption, the market value factor of utility-scale PV falls from {{E1}} in 2025 to {{E2}} in 2045, a drop of {{E6}}.\n\nThe reason is that solar plants all produce in the same hours.",
      "evidence": ["E1", "E2", "E3", "E4", "E6"],
      "chart": {"title": "Market value factor of utility-scale PV", "evidence": ["E1", "E2"], "label_by": "period"}
    }
  ],
  "gaps": ["No values for individual countries other than Italy were found."]
}
```

## Rules

- **3 to 7 findings**, ordered so that reading the headlines alone gives the answer to the research question.
- **A headline is a sentence that states the finding**, not a topic. "Battery capacity in Italy tripled in three years", not "Battery capacity trends".
- **`evidence`** lists every row the finding rests on, including text and finding rows. All of them appear in a table under the finding, with source and excerpt.
- **Numbers are placeholders.** `{{E12}}` becomes the row's value and unit ("54%", "1,200 MW"); `{{E12:v}}` the value alone. A placeholder's row must be in `evidence`. Numbers typed by hand are refused, except years. This includes "two thirds", written as digits or computed in your head: if you need a ratio or a difference, make a `derived` row and cite it. Small counts can be written as words ("three studies").
- **Say no more than the rows say.** No causes the sources do not give, no trends from two points, no "studies agree" from one study. When a finding rests on one source, on a scenario, or on an abstract-only paper, say so in the text.
- **Paragraphs** are separated by a blank line (`\n\n`). One to three short paragraphs per finding. Plain language: the reader is not a specialist.
- **Conflicts** between sources are shown automatically in their own section, with your conflict notes. If a conflict changes a finding, say it in that finding too.
- **`gaps`**: what was looked for and not found, sub-questions left thin, sources that could not be opened. One sentence each.

## Charts

A chart compares a few numbers that share a unit. One chart per finding at most.

```json
"chart": {"title": "Installed battery power by year, Italy", "evidence": ["E4", "E5", "E6"], "label_by": "period"}
```

- `evidence`: two or more verified value rows with the same unit.
- `label_by`: what distinguishes the bars: `geography`, `period`, `source` or `item`.
- Bars are sorted by value, except with `label_by: "period"`, where the order you give is kept: list the rows in time order. Add `"sort": false` to keep your order in other cases.
- Do not chart rows that are not comparable (different definitions, years or scopes) just because the unit is the same.

## What the HTML contains

Built by `build`, nothing to write by hand: title, question and scope; counts of sources and rows; how the evidence was checked; each finding with its text, chart and evidence table (excerpts open on click); where sources disagree; what could not be found; the main sources, meaning those cited in the findings. Every other source and every row, including failed ones, is in the Excel workbook the page links to.
