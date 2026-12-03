"""Check the references between the OJ-CS article and its supplement.

The two files compile separately, so each names the other's tables, figures and
sections as plain text. This script compares those names with the numbers in
the ``.aux`` files of the last build:

* every ``\\art...`` macro of the supplement against the article's label;
* every ``\\sup...`` macro of the article against the supplement's label;
* every other "Section S...", "Table S..." and "Figure S..." in the article
  against the labels that exist in the supplement.

Usage (after building both files into ``paper/build/ojcs``)::

    uv run python scripts/ojcs_crossrefs.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OJCS = REPO / "paper" / "ojcs"
BUILD = REPO / "paper" / "build" / "ojcs"
ARTICLE, SUPPLEMENT = "collusiongraph_ojcs", "collusiongraph_ojcs_supplement"

MACRO_LABELS = {
    "artTabSettings": "tab:settings",
    "artTabElliptic": "tab:elliptic",
    "artTabMendeley": "tab:mendeley",
    "artTabMarkets": "tab:markets",
    "artTabInjection": "tab:injection",
    "artTabProbe": "tab:probe",
    "artTabAblation": "tab:ablation",
    "artTabExplainers": "tab:explainers",
    "artTabProtocol": "tab:protocol",
    "artFigSteps": "fig:crater",
    "artFigTransfer": "fig:transfer",
    "artFigSelection": "fig:selection",
    "artSecProtocol": "sec:protocol",
    "artSecSelection": "sec:rq3",
    "artSecExplain": "sec:rq4",
}
SUPPLEMENT_LABELS = {
    "supMap": "app:repro",
    "supMethods": "app:methods",
    "supSearch": "app:search",
    "supQueues": "app:queues",
    "supDiagnoses": "app:diagnoses",
    "supMetrics": "app:metrics",
    "supCost": "app:cost",
    "supWallets": "app:wallets",
    "supAssistant": "app:assistant",
    "supLabels": "fig:labeleff",
}
KINDS = {"tab": "Table", "fig": "Figure", "sec": "Section", "app": "Section"}
LABEL = re.compile(r"\\newlabel\{([^}@]+)\}\{\{(.*?)\}\{(\d+)\}")
MACRO = re.compile(r"\\newcommand\{\\((?:art|sup)\w+)\}\{([^}]*)\}")
NAMED = re.compile(r"\b(Section|Table|Figure)s?~(S\d+(?:-[A-Z])?)")


def labels(name: str) -> dict[str, str]:
    aux = (BUILD / f"{name}.aux").read_text(encoding="latin-1")
    return {m.group(1): m.group(2) for m in LABEL.finditer(aux)}


def check() -> list[str]:
    article, supplement = labels(ARTICLE), labels(SUPPLEMENT)
    article_tex = (OJCS / f"{ARTICLE}.tex").read_text(encoding="utf-8")
    supplement_tex = (OJCS / f"{SUPPLEMENT}.tex").read_text(encoding="utf-8")
    problems = []

    for where, tex, wanted, target in (
        ("supplement", supplement_tex, MACRO_LABELS, article),
        ("article", article_tex, SUPPLEMENT_LABELS, supplement),
    ):
        macros = dict(MACRO.findall(tex))
        if set(macros) != set(wanted):
            problems.append(
                f"{where}: macros and labels differ: {sorted(set(macros) ^ set(wanted))}"
            )
        for macro, label in wanted.items():
            expected = f"{KINDS[label.split(':')[0]]}~{target.get(label)}"
            if macros.get(macro) != expected:
                problems.append(
                    f"{where}: \\{macro} prints {macros.get(macro)!r}, the build has {expected!r}"
                )

    body = MACRO.sub("", re.sub(r"(?<!\\)%.*$", "", article_tex, flags=re.M))
    known = set(supplement.values())
    for kind, number in NAMED.findall(body):
        if number not in known:
            problems.append(f"the article names {kind} {number}, which the supplement lacks")
    return problems


def main() -> int:
    problems = check()
    for line in problems:
        print("FAIL ", line)
    print(f"{len(problems)} problem(s) in the references between article and supplement")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
