"""Check every result number in the paper against the artifact that holds it.

Reads ``paper/numbers_manifest.yaml``. Each entry names the printed value, the
artifact file (JSON, under the repository root), a key path into it and the
format used to print it. The checker recomputes the printed string from the
artifact and confirms that the string appears in the manuscript. It then lists
every decimal number in the manuscript body that no entry and no allowlist
item explains.

Key paths are dot-separated. ``*`` matches every key of a mapping or every
item of a list, and ``reduce`` (min, max, mean, sum, count) folds the matches
to one value. ``op`` combines the value with a second source ``b`` (sub, div,
add). ``scale`` multiplies the result (for example 100 for a percentage).

A manifest may name the files it covers (``tex``, read as one text) and another
manifest that it builds on (``extends``). An inherited entry is checked only when
its value is printed, because a later version may leave results out. The
allowlist is never inherited.

Usage::

    uv run python scripts/audit/verify_numbers.py            # report, exit 1 on any failure
    uv run python scripts/audit/verify_numbers.py --strict   # also fail on unlisted numbers

The artifacts are gitignored, so this runs on a machine that holds
``eval_outputs/``; it is not part of CI.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
# a leading minus counts unless it is the second dash of a range ("11.3--81.8")
NUMBER = re.compile(r"(?<![\w.])(?:(?<!-)-)?\d+\.\d+(?![\d])")


def resolve(obj: Any, path: str) -> list[Any]:
    """All values at a dot path; ``*`` fans out over mappings and lists."""
    current = [obj]
    for part in path.split("."):
        nxt: list[Any] = []
        for node in current:
            if part == "*":
                nxt.extend(node.values() if isinstance(node, dict) else node)
            elif isinstance(node, list):
                nxt.append(node[int(part)])
            else:
                nxt.append(node[part])
        current = nxt
    return current


REDUCERS = {
    "min": min,
    "max": max,
    "mean": statistics.mean,
    "stdev": statistics.stdev,
    "sum": sum,
    "count": len,
}


def value_of(source: dict[str, Any], cache: dict[str, Any]) -> float:
    path = source["file"]
    if path not in cache:
        cache[path] = json.loads((REPO / path).read_text(encoding="utf-8"))
    values = resolve(cache[path], str(source["key"]))
    if "reduce" in source:
        return float(REDUCERS[source["reduce"]](values))
    if len(values) != 1:
        raise ValueError(f"{source['key']} matched {len(values)} values; add a reduce")
    return float(values[0])


def compute(entry: dict[str, Any], cache: dict[str, Any]) -> float:
    value = value_of(entry, cache)
    if "op" in entry:
        other = value_of(entry["b"], cache)
        value = {"sub": value - other, "div": value / other, "add": value + other}[entry["op"]]
    return value * float(entry.get("scale", 1))


LENGTH = re.compile(
    r"\d*\.?\d+(?:pt|em|ex|mm|cm|in|bp)\b|\d*\.?\d+\\(?:textwidth|columnwidth|linewidth)"
)


URL = re.compile(r"\\url\{[^}]*\}")
BIBLIOGRAPHY = (r"\begin{thebibliography}", r"\bibliography{", r"\input{references")


def manuscript_body(tex: str) -> str:
    """The text between \\begin{document} and the bibliography (an inline
    thebibliography or a BibTeX \\bibliography{}), with comments, URLs and
    LaTeX lengths (2.5pt, 0.94\\textwidth) removed."""
    start = tex.index(r"\begin{document}")
    end = min(tex.index(marker, start) for marker in BIBLIOGRAPHY if marker in tex[start:])
    kept = []
    for line in tex[start:end].splitlines():
        cut = re.split(r"(?<!\\)%", line, maxsplit=1)[0]
        kept.append(LENGTH.sub(" ", URL.sub(" ", cut)))
    return "\n".join(kept)


def expand(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Groups share ``file`` (and optionally fmt, reduce, scale) across
    ``items``; each item carries its own id, printed value and key."""
    out: list[dict[str, Any]] = []
    for entry in entries:
        if "items" not in entry:
            out.append(entry)
            continue
        shared = {k: v for k, v in entry.items() if k not in ("items", "id")}
        for item in entry["items"]:
            out.append({**shared, **item, "id": f"{entry['id']}.{item['id']}"})
    return out


def load_entries(manifest_path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The manifest and its entries; inherited entries carry ``inherited``."""
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    entries = expand(manifest["numbers"])
    if "extends" in manifest:
        _, base = load_entries(manifest_path.parent / manifest["extends"])
        entries += [{**entry, "inherited": True} for entry in base]
    return manifest, entries


def check(manifest_path: Path, tex_paths: Path | list[Path]) -> tuple[list[str], list[str]]:
    manifest, entries = load_entries(manifest_path)
    paths = [tex_paths] if isinstance(tex_paths, Path) else tex_paths
    body = "\n".join(manuscript_body(p.read_text(encoding="utf-8")) for p in paths)
    present = NUMBER.findall(body)
    cache: dict[str, Any] = {}
    failures: list[str] = []
    explained: set[str] = set()
    for entry in entries:
        printed = str(entry["v"])
        if entry.get("inherited") and printed not in present:
            continue
        try:
            got = str(entry.get("fmt", "{:.4f}")).format(compute(entry, cache))
            if got.startswith("-") and float(got) == 0:
                got = got[1:]  # a rounded negative zero prints as 0
        except (KeyError, IndexError, ValueError, FileNotFoundError) as exc:
            failures.append(f"{entry['id']}: cannot read artifact ({exc})")
            continue
        if got != printed:
            failures.append(f"{entry['id']}: artifact gives {got}, manifest prints {printed}")
        if printed not in present:
            failures.append(f"{entry['id']}: {printed} not found in the manuscript")
        explained.add(printed)
    for item in manifest.get("allow", []):
        explained.update(str(v) for v in item["values"])
    unlisted = sorted({n for n in present if n not in explained}, key=lambda s: float(s))
    return failures, unlisted


MANUSCRIPTS = ("collusiongraph_paper.tex", "collusiongraph_paper_springer.tex")
OJCS_MANIFEST = REPO / "paper" / "ojcs" / "numbers_manifest.yaml"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", default=str(REPO / "paper" / "numbers_manifest.yaml"))
    parser.add_argument(
        "--tex",
        action="append",
        help="manuscript to check (repeatable); default: the IEEE, Springer and OJ-CS versions",
    )
    parser.add_argument("--strict", action="store_true", help="fail on unlisted numbers too")
    args = parser.parse_args()
    jobs: list[tuple[Path, list[Path]]] = [
        (Path(args.manifest), [Path(tex)])
        for tex in args.tex
        or [REPO / "paper" / n for n in MANUSCRIPTS if (REPO / "paper" / n).is_file()]
    ]
    if not args.tex and OJCS_MANIFEST.is_file():  # the article and its supplement
        names = yaml.safe_load(OJCS_MANIFEST.read_text(encoding="utf-8"))["tex"]
        jobs.append((OJCS_MANIFEST, [OJCS_MANIFEST.parent / n for n in names]))
    bad = False
    for manifest, texs in jobs:
        failures, unlisted = check(manifest, texs)
        print(f"== {' + '.join(p.name for p in texs)}")
        for line in failures:
            print(f"FAIL  {line}")
        if unlisted:
            print(f"UNLISTED ({len(unlisted)}): {' '.join(unlisted)}")
        print(f"{len(failures)} failure(s), {len(unlisted)} unlisted number(s)")
        bad = bad or bool(failures) or (args.strict and bool(unlisted))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
