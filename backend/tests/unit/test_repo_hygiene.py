"""Repository-hygiene tests: the rules that protect the research (§9.1, R15, R18).

Raw data and secrets must never be committable. These tests read the actual
.gitignore so a careless edit that unprotects them fails CI.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


def _gitignore_lines() -> list[str]:
    text = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    return [line.strip() for line in text.splitlines() if line.strip()]


def test_gitignore_exists() -> None:
    assert (REPO_ROOT / ".gitignore").is_file()


def test_raw_data_is_gitignored() -> None:
    lines = _gitignore_lines()
    for pattern in ("data/raw/", "data/interim/", "data/processed/", "eval_outputs/"):
        assert (
            pattern in lines
        ), f"{pattern} missing from .gitignore — raw data must not be committed"


def test_env_files_are_gitignored() -> None:
    lines = _gitignore_lines()
    assert ".env" in lines, ".env missing from .gitignore (R18)"
    assert "!.env.example" in lines, ".env.example should stay committed as the template"


def test_env_example_contains_no_values() -> None:
    """Every assignment in .env.example must be empty or a safe default."""
    allowed_values = {"", "offline"}
    for line in (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        _, _, value = line.partition("=")
        assert value.strip() in allowed_values, f"unexpected value in .env.example: {line!r}"


def test_repro_map_matches_configs() -> None:
    """§7 step 33: docs/reproducibility.md and configs/experiment/ must agree
    in BOTH directions — every committed experiment config appears in the
    reproducibility map, and the map references no phantom config. 'One YAML =
    one reproducible experiment', made mechanical."""
    import re

    doc = (REPO_ROOT / "docs" / "reproducibility.md").read_text(encoding="utf-8")
    referenced = set(re.findall(r"`([\w./]+\.yaml)`(?:\s|/|\|)", doc))
    referenced = {name.removeprefix("configs/experiment/") for name in referenced}
    on_disk = {p.name for p in (REPO_ROOT / "configs" / "experiment").glob("*.yaml")}
    missing_from_doc = on_disk - referenced
    phantom_in_doc = {r for r in referenced if r not in on_disk and "/" not in r}
    assert not missing_from_doc, (
        f"configs missing from docs/reproducibility.md: {sorted(missing_from_doc)} — "
        "every experiment config gets a row in the repro map"
    )
    assert (
        not phantom_in_doc
    ), f"repro map references configs that do not exist: {sorted(phantom_in_doc)}"


def test_rolled_up_labels_never_train_by_default() -> None:
    """The stored label of a firm, a wallet or an account counts its whole history.
    A config that trains on a period must therefore name the rule that dates the
    labels. Five configs did not until 2026-12-03 (AMLworld and the transfer probes)."""
    import yaml

    rolled_up = {"mendeley_eu", "elliptic_pp_actor", "amlworld_hi_small"}

    def time_splits(block: object) -> list[dict]:
        if isinstance(block, list):
            return [found for item in block for found in time_splits(item)]
        if not isinstance(block, dict):
            return []
        own = [block] if "train_end" in (block.get("split") or {}) else []
        return own + [found for item in block.values() for found in time_splits(item)]

    undated = [
        path.name
        for path in sorted((REPO_ROOT / "configs" / "experiment").glob("*.yaml"))
        for block in time_splits(yaml.safe_load(path.read_text(encoding="utf-8")))
        if block.get("dataset") in rolled_up
        and block.get("train_label_policy", "static") == "static"
    ]
    assert not undated, f"these configs train on labels from after the split: {undated}"


def test_supplement_names_only_existing_configs() -> None:
    """The article's number-to-config map (Section S1 of the supplement) may only
    name configs that exist, so the printed map cannot rot. Config names may be
    split across \texttt{} pieces to fit the column; a trailing ``*`` matches a
    family (e.g. ``label_efficiency_*``). Every table of the section is read."""
    import re

    path = REPO_ROOT / "paper" / "ojcs" / "collusiongraph_ojcs_supplement.tex"
    tex = path.read_text(encoding="utf-8")
    start = tex.index("section{Number-to-Config Map}")
    end = tex.index(r"\section", start)
    assert re.search(r"\\end\{table\*?\}", tex[start:end]), "configuration table not closed"
    on_disk = {p.stem for p in (REPO_ROOT / "configs" / "experiment").glob("*.yaml")}
    named: list[str] = []
    for line in tex[start:end].splitlines():
        cell = line.split("&")[0]
        if "&" not in line or "texttt" not in cell:
            continue
        name = "".join(re.findall(r"\\texttt\{([^}]*)\}", cell)).replace("\\_", "_")
        if "/" in name:  # the header row names the folder, not a config
            continue
        named.append(name.replace(" ", ""))
    assert named, "configuration table not found or empty"
    phantom = [
        n
        for n in named
        if not (n in on_disk or (n.endswith("*") and any(c.startswith(n[:-1]) for c in on_disk)))
    ]
    assert not phantom, f"the supplement names configs that do not exist: {phantom}"


def test_reference_lists_are_generated_from_the_source() -> None:
    """The two reference lists are written by scripts/ojcs_references.py. A new
    citation without a rerun, a hand edit to a list, or a citation without an
    entry fails here, and so does an entry that nothing cites."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "ojcs_references", REPO_ROOT / "scripts" / "ojcs_references.py"
    )
    assert spec is not None and spec.loader is not None
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    entries = tool.source_entries(tool.SOURCE.read_text(encoding="utf-8"))
    cited: set[str] = set()
    for manuscript, output in tool.TARGETS.items():
        order = tool.citation_order((tool.OJCS / manuscript).read_text(encoding="utf-8"))
        cited.update(order)
        committed = (tool.OJCS / output).read_text(encoding="utf-8")
        assert tool.build(order, entries) == committed, (
            f"paper/ojcs/{output} is out of date: run " "`uv run python scripts/ojcs_references.py`"
        )
    assert set(entries) == cited, f"never cited: {sorted(set(entries) - cited)}"
    checked = (tool.OJCS / "references_check.md").read_text(encoding="utf-8")
    unchecked = [key for key in sorted(entries) if f"| `{key}` |" not in checked]
    assert not unchecked, f"no row in references_check.md: {unchecked}"


def test_demo_queues_come_from_committed_configs() -> None:
    """Journal revision regression pin: the demo script once kept its own
    queue settings, which drifted to other models and overwrote the published
    queue folders. Every served queue must now load a committed config."""
    import importlib.util

    import yaml

    spec = importlib.util.spec_from_file_location(
        "build_demo_artifacts", REPO_ROOT / "scripts" / "build_demo_artifacts.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for entry in module.DEMOS:
        assert set(entry) == {"config", "metrics"}, f"demo entry overrides settings: {entry}"
        cfg = yaml.safe_load((REPO_ROOT / entry["config"]).read_text(encoding="utf-8"))
        assert {"dataset", "scores_dir", "output_dir", "model_run_id"} <= set(cfg)


def test_m8_governance_docs_present_and_caveated() -> None:
    """§7 step 33 deliverables (model card, datasheets, ethics statement) exist
    and the two governance docs carry the exact screening caveat (R11)."""
    from collusiongraph import SCREENING_CAVEAT

    datasheets = REPO_ROOT / "docs" / "datasheets"
    for name in (
        "elliptic_pp",
        "amlworld_hi_small",
        "mendeley_eu",
        "garcia_rodriguez",
        "ocds_georgia",
    ):
        assert (datasheets / f"{name}.md").is_file(), f"datasheet missing: {name}"
    for doc in ("model_card.md", "ethics_and_scope.md"):
        text = (REPO_ROOT / "docs" / doc).read_text(encoding="utf-8")
        assert (
            SCREENING_CAVEAT.split(" — ")[0].lower() in text.lower()
        ), f"{doc} must carry the screening caveat (R11)"


def test_red_team_review_covers_the_checklist() -> None:
    """§9.3: the pre-submission red-team pass exists and addresses every
    checklist dimension by name; findings carry RT- ids so the writing phase
    can cite them."""
    text = (REPO_ROOT / "docs" / "red_team_review.md").read_text(encoding="utf-8")
    for dimension in (
        "Leakage",
        "Imbalance reporting",
        "Baseline fairness",
        "transfer reporting",
        "Reproduction-from-scratch",
    ):
        assert dimension in text, f"red-team review must address: {dimension}"
    assert "RT-1" in text, "findings must carry RT- ids"


def test_significance_quotes_stay_seed_labeled() -> None:
    """RT-1 regression pin: wherever the model card quotes the paired-bootstrap
    deltas it must label them seed-0 — they are not differences of multi-seed
    means and presenting them beside means without the label misleads."""
    text = (REPO_ROOT / "docs" / "model_card.md").read_text(encoding="utf-8")
    assert "seed-0 paired bootstrap" in text, (
        "model card must label the paired-bootstrap deltas as seed-0 "
        "comparisons (docs/red_team_review.md RT-1)"
    )
