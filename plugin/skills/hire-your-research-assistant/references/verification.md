# Verification

Two passes. The first is a script and cannot be argued with. The second is an agent that has not seen your research. You, the researcher, do neither.

## Pass 1: the script

```
python hyra.py verify research.json
```

For every row the script opens the source again (downloads the page or PDF, re-reads the file, re-queries the abstract) and records:

| Test | Results |
|---|---|
| source | `ok`, `unreachable` (could not be opened now), `missing` (404, file deleted) |
| excerpt | `match`, `near_match` (same passage, small differences in spacing or characters), `not_found` |
| value | `ok`, `not_in_excerpt`; for derived rows `ok` or `mismatch` |
| doi | `ok`, `mismatch` (the DOI is registered to a different title, or does not exist), `unknown` |

`unreachable` is often temporary. Run `verify --failed` once more after a few minutes before concluding anything.

## Pass 2: the independent verifier

```
python hyra.py packet research.json --out packet.json
```

The packet holds, for each row: the sub-question, the row as you wrote it, the source's citation, the excerpt, the script's results, and the passage around the excerpt as the script found it in the source during pass 1. It holds nothing else: not your notes, not the storyline, not this conversation.

Start the verifier as a **separate agent**:

- With the plugin installed, use the agent `evidence-verifier` (subagent type `hire-your-research-assistant:evidence-verifier`).
- Otherwise start a general-purpose subagent and give it the full text of `references/verifier-brief.md` as its instructions.

The message you send it contains only this, with absolute paths:

```
Verify the evidence packet at <path>/packet.json and write your verdicts to <path>/verdicts.json.
```

Do not add context, do not say which rows you are unsure about, do not explain the topic. Anything you add can bias the check.

More than about 40 rows: split them (`packet --only E1 E2 ... --out packet-1.json`) and run one verifier per file, in parallel if you can. Apply each verdict file in turn.

```
python hyra.py apply-verdicts research.json --file verdicts.json
```

`apply-verdicts` rejects a verdict file that is malformed or gives a negative answer without a note. In that case send the verifier back to fix its file; do not edit verdicts yourself.

## Status of a row

| Status | Meaning |
|---|---|
| Verified | source opened, excerpt found, number in the excerpt, and the verifier answered: value read correctly, excerpt supports the row, relevant (fully or partly) |
| Failed | any test or answer was negative. The reasons are listed by `status` and in the Excel column "Why" |
| Not verified | a test could not be run: source unreachable, or no verdict yet |

Only verified rows can be cited in the storyline and appear in the HTML.

## One repair round

For each failed row, read the reason and the verifier's note, then go back to the source text:

- **Excerpt not found**: the page changed, or the quote was not exact. Find the passage again with `find`; if it is gone, drop the row.
- **Value misread** (wrong unit, year, place, or the number belongs to something else): correct the fields with `update-evidence`, or drop the row.
- **Excerpt does not support the statement**: choose the passage that does, or rewrite the statement to say only what the passage says.
- **Not relevant**: drop the row, or move it to the sub-question it answers.
- **DOI mismatch**: correct the source's DOI or title with `set-source`.

Then run pass 1 and pass 2 again for those rows only:

```
python hyra.py verify research.json --failed
python hyra.py packet research.json --failed --out packet-2.json
```

and start a **new** verifier agent for `packet-2.json`. Do not reuse the first one.

A row that fails a second time stays failed. Do not try a third wording. Leave it in the workbook: it shows the user what was looked at and rejected.

## If no separate agent can be started

Do not verify the rows yourself and do not write a verdict file. Run `build --draft`: both outputs are marked DRAFT, show each row's status and are written to `work/`. Tell the user that the script check ran and the independent check did not.
