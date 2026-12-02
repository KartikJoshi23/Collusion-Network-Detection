# The OJ-CS version

This folder holds the version for the *IEEE Open Journal of the Computer Society*
(OJ-CS): the article (12 pages at most) and its supplement. It is written by hand. The
IEEE conference version and the Springer version in the folder above are older and are
not generated from it.

| File | Purpose |
|---|---|
| `collusiongraph_ojcs.tex` | the article |
| `collusiongraph_ojcs_supplement.tex` | the supplement: configuration map, settings, additional results |
| `references_ojcs.tex`, `references_supplement.tex` | generated reference lists in order of citation; do not edit by hand |
| `table_search_elliptic.tex`, `table_search_mendeley.tex` | generated tables of the hyperparameter searches; do not edit by hand |
| `numbers_manifest.yaml` | the artifact behind each printed number |
| `figures/` | vector figures, named as the Computer Society asks |
| `ieeetj.cls` | IEEE's class for its open journals, unmodified (LPPL) |

## Build

```bash
uv run python scripts/ojcs_figures.py        # only if a result changed
uv run python scripts/ojcs_search_tables.py  # only if a search was run again
uv run python scripts/ojcs_references.py     # after every change to a citation
cd paper/ojcs
latexmk -pdf -outdir=../build/ojcs collusiongraph_ojcs.tex
latexmk -pdf -outdir=../build/ojcs collusiongraph_ojcs_supplement.tex
```

On Overleaf, upload the folder as it is and compile each `.tex` file on its own.

## Checks

```bash
uv run python scripts/audit/verify_numbers.py --strict   # every number against its artifact
uv run python scripts/ojcs_crossrefs.py                  # references between article and supplement
uv run pytest backend/tests/unit/test_repo_hygiene.py    # every named configuration exists
```

## Before submission

Text in red marks what only the authors can supply: the funding statement, the final
wording on the use of AI tools, and any thanks. Each author also needs an ORCID. The
biographies and photos are added after acceptance and must fit into the 12 pages.
