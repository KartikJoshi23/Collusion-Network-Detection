# The article

*One Stack, Two Ledgers: Budget-Evaluated, Explainable Collusion Screening Across
Illicit-Finance and Procurement Networks*, by Rachit Garg, Kartik Joshi, Prem Kukreja,
Gagandeep Singh, and Samuel Alex.

This folder holds the article and its supplement in the format of the *IEEE Open Journal
of the Computer Society* (OJ-CS). It is the only version. Earlier drafts in other formats
are in the git history up to commit 6484e12.

| File | Purpose |
|---|---|
| `collusiongraph_ojcs.tex` | the article, 12 pages at most |
| `collusiongraph_ojcs_supplement.tex` | the supplement: configuration map, settings, additional results |
| `references_source.tex` | every reference, edited by hand |
| `references_ojcs.tex`, `references_supplement.tex` | the two reference lists in order of citation; generated, do not edit |
| `references_check.md` | the source that each reference was checked against |
| `table_search_elliptic.tex`, `table_search_mendeley.tex` | tables of the hyperparameter searches; generated, do not edit |
| `numbers_manifest.yaml` | the stored file behind each result that is printed with decimals |
| `figures/` | vector figures, named as the Computer Society asks |
| `ieeetj.cls` | IEEE's class for its open journals, unmodified (LPPL) |

## Build

```bash
uv run python scripts/ojcs_figures.py        # only if a result changed
uv run python scripts/ojcs_search_tables.py  # only if a search was run again
uv run python scripts/ojcs_references.py     # after every change to a citation or a reference
cd paper/ojcs
latexmk -pdf -outdir=../build/ojcs collusiongraph_ojcs.tex
latexmk -pdf -outdir=../build/ojcs collusiongraph_ojcs_supplement.tex
```

On Overleaf, upload the folder as it is and compile each `.tex` file on its own.

## Checks

```bash
uv run python scripts/audit/verify_numbers.py --strict   # results with decimals against their stored files
uv run python scripts/ojcs_crossrefs.py                  # references between article and supplement
uv run pytest backend/tests/unit/test_repo_hygiene.py    # named configurations, reference lists
```

The first check needs the result files in `eval_outputs/`, which git does not carry.
`docs/reproducibility.md` names the configuration that produces each of them.

## Before submission

The article is ready to submit. No text in red remains, and the placeholders of IEEE's class
no longer print: the logo text, the line of dates, the DOI, and the volume. IEEE adds them at
publication; the preamble leaves them out, and the class file stays unmodified. The authors
should read the Acknowledgment once: it states their contributions and their use of AI tools.
Each author also needs an ORCID iD. It is entered in the IEEE Author Portal and does not
appear in the manuscript. The biographies and photos are added after acceptance and must fit
into the 12 pages.

Four files go to the journal: the article, the supplement, the cover letter, and
`Report.pdf` from the top folder of this repository. The last one is the course project
report of August 2026. The Computer Society asks for a copy of earlier work by the same
authors that a submission builds on. The article cites the report and says what changed.
