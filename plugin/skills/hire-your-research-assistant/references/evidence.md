# Evidence rows

One row is one value or one finding, from one source, backed by one passage.

## Fields

| Field | Kinds | Meaning |
|---|---|---|
| `sq` | all | Sub-question id (`Q2`). |
| `kind` | all | `value`, `text`, `finding` or `derived`. |
| `item` | all | Short name of what the row is: "Installed battery capacity, power" or "Effect of V2G on system cost". Same wording for the same thing across sources. |
| `value` | value | The number, exactly as the source writes it. |
| `unit` | value, derived | Unit as written in the source: `MW`, `GWh`, `%`, `EUR/kWh`, `million EUR`. |
| `period` | value | Year or period the number refers to (`2024`, `2015-2020`, `Q3 2025`), not the publication year. |
| `geography` | value | Country, region or `global`. |
| `scope` | optional | Whatever else defines the number: scenario, sector, technology, gross or net, nominal or real prices, cumulative or annual. |
| `statement` | text, finding | The fact or finding in your own words, one or two sentences, no stronger than the excerpt. |
| `source` | all but derived | Source id (`S3`). |
| `excerpt` | all but derived | The passage, copied character for character from `work/S3.txt`. 20 to 700 characters. |
| `location` | optional | Section, table or figure: "Table 3", "Section 4.2". The page is filled in by the script. |
| `quantity_key` | value | Shared key for rows that measure the same quantity: `battery_power.it.2024`. Lowercase, digits, `_ . -`. |
| `method`, `sample`, `limitations` | finding | As the paper states them: the model or study design, the data or cases, the limits the authors name. |
| `calc` | derived | Arithmetic over other rows: `E3 / E1 * 100`. |
| `note` | optional | Anything a reader of the workbook should know about this row. |

## Choosing the excerpt

- Take the sentence, or the table row with its header words, that contains the value and enough words to show what it measures. "54%" alone proves nothing; "declines from 94% in 2025 to 54% in 2045 for utility-scale PV" does.
- Copy it from the text file. Use `find` to locate it. Line breaks, double spaces and hyphenation at line ends do not matter; words and digits do.
- Do not join passages from different places. If a fact needs two passages, make two rows.
- Tables: PDF text comes out row by row. Quote the row that holds the number; put the column meaning in `scope` and the table in `location`. If you cannot tell from the text which column a number belongs to, do not use it.
- Figures: a value read off a chart by eye is not evidence. Use it only if the text or a data label states the number.

## Value rows

```json
{"sq": "Q1", "kind": "value", "item": "Market value factor of utility-scale PV",
 "value": 54, "unit": "%", "period": "2045", "geography": "EU", "scope": "scenario O45-Strom",
 "quantity_key": "pv_market_value_factor.eu.2045", "source": "S1",
 "excerpt": "While it declines from 94% in 2025 to 54% in 2045 for utility-scale PV, it remains on a very high level above 90% for wind onshore."}
```

- **As written.** The source says "1.2 billion euro": `value` 1.2, `unit` "billion EUR". The source says "1,200 MW": `value` 1200, `unit` "MW". Never convert in the row.
- **One number per row.** A sentence with two values gives two rows with the same excerpt.
- **Ranges and bounds.** "between 20 and 30%": two rows (`item` "..., lower bound" and "..., upper bound"). "above 90%": `value` 90 and say "lower bound (above)" in `scope`. "about 50": `value` 50, "approximate" in `scope`.
- **Estimates, targets and scenarios are not measurements.** Say which it is in `scope` ("projection", "target", "scenario X", "estimate").
- **Same quantity, same `quantity_key`.** Give two sources' values for Italy's 2024 battery capacity the same key. The key includes what, where and when, so that only truly comparable rows share it.

## Derived rows

```json
{"sq": "Q1", "kind": "derived", "item": "Fall in PV market value factor, 2025 to 2045",
 "calc": "E1 - E2", "unit": "percentage points"}
```

The script computes the value. Use derived rows for unit conversions (`E4 * 1000`, unit "MW"), totals, shares and growth rates. Only combine rows that are comparable in period, geography and scope. A derived row is verified only if all its inputs are.

## Text rows

For facts that are not numbers: a definition, a date, a rule, who did what.

```json
{"sq": "Q2", "kind": "text", "item": "Why PV loses more market value than wind",
 "statement": "PV plants produce at the same time, so their output is concentrated in hours when prices are already low.",
 "source": "S1",
 "excerpt": "experience stronger market value erosion than other renewable technologies due to their highly correlated production profiles and the resulting concentration of generation in hours with already low prices"}
```

## Finding rows (reviews)

```json
{"sq": "Q3", "kind": "finding", "item": "Effect of vehicle-to-grid on system cost",
 "statement": "With 30% of electric cars taking part, vehicle-to-grid lowers the 2050 cost of the Italian power system by 3.3%.",
 "method": "Multi-node capacity expansion model (PyPSA), seven Italian market zones, 2025-2050",
 "sample": "Italy; power and passenger road transport",
 "limitations": "Battery degradation costs not included",
 "source": "S7", "excerpt": "..."}
```

- The `statement` says what the study found, not what you conclude from it. Keep the study's own hedges ("suggests", "in the modelled scenario").
- A number that matters inside a finding also gets its own `value` row, so it is checked as a number.
- `method`, `sample` and `limitations` come from the paper. If the paper names no limitations, leave the field out; do not invent one.
- From an abstract-only source, write only what the abstract says, and leave out `method` details the abstract does not give.

## What not to do

- Do not adjust a row so that it passes a check. The check found a real problem with the evidence.
- Do not quote from memory, from a search result snippet, or from another document that cites the source.
- Do not put a number in a `text` or `finding` statement to avoid the value test, unless the same number also has a `value` row.
- Do not fill `period`, `geography` or `scope` with a guess. If the source does not say, write "not stated" and add a `note`.
