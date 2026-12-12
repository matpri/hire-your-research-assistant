# Finding sources

## Source tiers

Give every source the tier that describes where its content comes from, not how well known the site is.

| Tier | What it is | Examples |
|---|---|---|
| `primary_data` | The body that measures or collects the data publishes it. | Eurostat, national statistical offices, IEA and IRENA statistics, ENTSO-E, grid operators, regulators, a company's own annual report for its own figures |
| `peer_reviewed` | Journal article or peer-reviewed conference paper. | A paper with a DOI in a journal |
| `official_report` | Report by a public body, international agency or a study commissioned by one. | European Commission, EEA, IPCC, JRC, ministry reports |
| `grey_literature` | Reports and working papers without peer review. | Think tanks, consultancies, industry associations, preprints, theses |
| `news` | Journalism and press releases about someone else's work. | Newspapers, trade press |
| `secondary` | Any page that repeats a figure from elsewhere. | Wikipedia, blogs, data aggregators, a paper quoting another paper's number |

A source can be `peer_reviewed` for its own results and still be `secondary` for a figure it cites from someone else. In that case add the original and take the row from there.

## Tracing a number to its origin

When a number comes from a `news` or `secondary` source:

1. Find what it cites (link, footnote, "according to ...").
2. Add that original as its own source and take the excerpt from it.
3. Set `original` on the secondary source to the original's id. If the secondary source adds nothing, do not use it for rows at all.
4. If the original cannot be found or opened, set `original_note` to say so. The row then rests on a weaker source; say this in the handover.

Never cite the original for a number you only saw in the secondary source.

## Searching for papers

`search` queries OpenAlex. Useful habits:

- Run several narrow queries, not one broad one. Vary the terms the field uses ("battery storage", "BESS", "stationary storage", "electrochemical storage").
- Use `--from-year` to match the scope, `--sort cited` to find the standard references, and a second pass without it for recent work.
- For a review, also follow the trail: read the reference list of the best review you find, and search for the studies it leans on.
- `--oa-only` when you need papers you can read in full now.
- OpenAlex without a key shares a small daily budget. If it stops answering, the command falls back to Crossref (no abstracts, no open-access links). The user can set `OPENALEX_API_KEY` for their own budget.

Judge relevance from title and abstract before adding a paper. Add what you will actually read.

## Paywalls and "abstract only"

`add-source --work` looks for a legal open-access copy (publisher open access, repository, preprint server). When there is none it stores the abstract and marks the source `abstract_only`.

- Rows from such a source are marked "from abstract" in both outputs. Use them only for what the abstract itself states.
- The paper is listed in the "To obtain" sheet. Tell the user; when they add the PDF to the folder, `ingest` it and take the rows from the full text.
- Do not use sites that distribute papers without permission, and do not guess a paper's content from its abstract, its title or other papers that cite it.

## Searching for data and reports

Use your web search tool, then log the search with `log-search`.

- Go to the body that produces the number. For an EU energy statistic that is Eurostat or the national office, not an article about it.
- Prefer the document itself (the PDF of the report, the statistical table) over a landing page that describes it.
- Record the edition. Statistics are revised: the year of the data and the year of publication both matter, and belong in `period` and in the source's `year`.
- A dashboard that draws its numbers with JavaScript usually cannot be read by the script. Look for the download (CSV, XLSX) or the methodological report that prints the table.

## When a page cannot be opened

The script reports `HTTP 403`, or "almost no text could be extracted". In order:

1. Look for the same document as a PDF, or at its DOI or on the publisher's site.
2. Look for the same data from the primary source in another format.
3. Ask the user to save the page or file into the folder, then `ingest`.
4. Otherwise write a gap: what the source seems to contain and why it could not be used.

## Logging

Every search is in the Search log sheet: the query, where, when, how many results. `search` logs itself. For anything else:

```
python hyra.py log-search research.json --engine "web search" --query "GSE rapporto statistico sistemi di accumulo 2024" --results 8 --note "found the GSE statistical report (S4)"
```

A reader of the workbook should be able to repeat your search from this sheet.
