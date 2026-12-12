# Example input files

The JSON files a small research run passes to the commands, in order:

| File | Command |
|---|---|
| `plan.json` | `set research.json --file plan.json` |
| `rows.json` | `add-evidence research.json --file rows.json` (after adding the source `S1` and setting its tier) |
| `verdicts.json` | written by the independent verifier, then `apply-verdicts research.json --file verdicts.json` |
| `storyline.json` | `set research.json --file storyline.json`, then `build research.json` |

The rows quote the ENTEC2 report *The future EU energy system* (European Commission, 2026, doi:10.2833/4575171), page 195.
