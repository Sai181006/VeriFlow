# FiveThirtyEight index.csv: an observed field drop

The publisher's [5 January 2023 commit](https://github.com/fivethirtyeight/data/commit/5b8f3fe844b9559e398ae7178d20b58c4dc53fc7)
removes the `live` column from `index.csv`. This folder contains the exact
publisher files from that commit and its immediate parent, with their Git blob
hashes and SHA-256 values pinned in [`verify_history.py`](verify_history.py).
The publisher repository's [license](https://github.com/fivethirtyeight/data/blob/5b8f3fe844b9559e398ae7178d20b58c4dc53fc7/LICENSE)
is CC BY 4.0; the source is credited here and in the paper.

The files each contain 203 rows with unique `(dataset_url, article_url)` pairs.
The after file equals the before file with only `live` removed, row for row.
Sixteen old `live` cells are `TRUE` and 187 are empty. Thus the field removal
discards distinguishable text values, even though it is not a numeric
conversion. These are two actual versions of one publisher file, not
synthetic rewrites. The two `.vfl` pipelines are experimental definitions
authored for VeriFlow; they are not claimed to be publisher workflows.

| Pipeline | Observation | Expected strategy behavior |
| --- | --- | --- |
| `preserved.vfl` | Selects the two retained URL fields. | Sparse and guard-only admit all 203 rows without retaining old cells. |
| `recovered.vfl` | Also selects the dropped `live` field. | Sparse retains one old cell per row; guard-only rejects all rows; full-row retains all three old cells per row. |

The [integrated study](../../migration_study.py) runs each pipeline and
strategy three times, checks every accepted new row against the actual after
snapshot, and verifies source-free replay of the old pipeline's typed
observation. [`tests/test_fivethirtyeight_history.py`](../../../tests/test_fivethirtyeight_history.py)
also tests the pinned publisher files, all six pipeline/strategy combinations,
and rejection of a modified sidecar. The experiment cannot establish how
FiveThirtyEight used the `live` flag, and it does not add an observed
decimal-to-integer conversion case.

Verify the included publisher files offline:

```powershell
python -m evaluation.real_history.fivethirtyeight_index.verify_history
```

Regenerate them from the two pinned Git commits when network access is
available:

```powershell
python -m evaluation.real_history.fivethirtyeight_index.verify_history --fetch
```
