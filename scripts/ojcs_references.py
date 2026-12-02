"""Write the OJ-CS reference lists in order of first citation.

The entries come from the ``thebibliography`` of the IEEE version, whose
details were checked against their sources (``paper/references_check.md``),
plus the entries that only the OJ-CS version cites, listed in ``NEW`` below and
checked on Crossref and IEEE Xplore on 2 and 3 December 2026. The Computer Society
asks for every author, so ``FULL_AUTHORS`` replaces each "et al.".

Output: ``paper/ojcs/references_ojcs.tex`` and
``paper/ojcs/references_supplement.tex``, each ``\\input`` by its manuscript.

Usage::

    uv run python scripts/ojcs_references.py
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "paper" / "collusiongraph_paper.tex"
OJCS = REPO / "paper" / "ojcs"
TARGETS = {
    "collusiongraph_ojcs.tex": "references_ojcs.tex",
    "collusiongraph_ojcs_supplement.tex": "references_supplement.tex",
}

FULL_AUTHORS = {  # Crossref author lists
    "liu2022bond": (
        "K. Liu, Y. Dou, Y. Zhao, X. Ding, X. Hu, R. Zhang, K. Ding, C. Chen, H. Peng, K. Shu, "
        "L. Sun, J. Li, G. H. Chen, Z. Jia, and P. S. Yu"
    ),
    "lin2026": "Z. Lin, Q. Luo, D. Wu, J. Shen, L. Li, X. Nong, and Z. Qin",
    "liu2025gfm": (
        "J. Liu, C. Yang, Z. Lu, J. Chen, Y. Li, M. Zhang, T. Bai, Y. Fang, L. Sun, P. S. Yu, "
        "and C. Shi"
    ),
    "qiu2020gcc": "J. Qiu, Q. Chen, Y. Dong, J. Zhang, H. Yang, M. Ding, K. Wang, and J. Tang",
    "ji2023": (
        "Z. Ji, N. Lee, R. Frieske, T. Yu, D. Su, Y. Xu, E. Ishii, Y. J. Bang, A. Madotto, and "
        "P. Fung"
    ),
    "mitchell2019": (
        "M. Mitchell, S. Wu, A. Zaldivar, P. Barnes, L. Vasserman, B. Hutchinson, E. Spitzer, "
        "I. D. Raji, and T. Gebru"
    ),
}

NEW = {
    "wu2023web3": (
        r"J. Wu, K. Lin, D. Lin, Z. Zheng, H. Huang, and Z. Zheng, ``Financial crimes in "
        r"Web3-empowered metaverse: Taxonomy, countermeasures, and opportunities,'' \emph{IEEE "
        r"Open J. Comput. Soc.}, vol.~4, pp.~37--49, 2023, doi:10.1109/OJCS.2023.3245801."
    ),
    "cao2025": (
        r"J. Cao, W. Zheng, Y. Ge, and J. Wang, ``DriftShield: Autonomous fraud detection via "
        r"actor-critic reinforcement learning with dynamic feature reweighting,'' \emph{IEEE Open "
        r"J. Comput. Soc.}, vol.~6, pp.~1166--1177, 2025, doi:10.1109/OJCS.2025.3587001."
    ),
    "almaraz2025": (
        r"J. G. Almaraz-Rivera, J. A. Cantoral-Ceballos, J. F. Botero, F. J. Mu\~{n}oz, and B. D. "
        r"Martinez, ``Hyphatia: A card-not-present fraud detection system based on self-supervised "
        r"tabular learning,'' \emph{IEEE Open J. Comput. Soc.}, vol.~6, pp.~812--821, 2025, "
        r"doi:10.1109/OJCS.2025.3570600."
    ),
    "amber2026": (
        r"S. T. Amber, H. Ghafoor, P. D. Thanh, and C.-H. Hsia, ``Reinforcing CBDC integrity: A "
        r"novel anti money laundering solution by integrating blockchain, machine learning, and "
        r"taint analysis,'' \emph{IEEE Open J. Comput. Soc.}, vol.~7, pp.~514--527, 2026, "
        r"doi:10.1109/OJCS.2026.3666199."
    ),
    "deprez2026": (
        r"B. Deprez, T. Vanderschueren, B. Baesens, T. Verdonck, and W. Verbeke, ``Network "
        r"analytics for anti-money laundering---A systematic literature review and experimental "
        r"evaluation,'' \emph{INFORMS J. Data Sci.}, vol.~5, no.~2, pp.~119--154, Apr. 2026, "
        r"doi:10.1287/ijds.2024.0042."
    ),
    "cheng2023": (
        r"D. Cheng, Y. Ye, S. Xiang, Z. Ma, Y. Zhang, and C. Jiang, ``Anti-money laundering by "
        r"group-aware deep graph learning,'' \emph{IEEE Trans. Knowl. Data Eng.}, vol.~35, "
        r"no.~12, pp.~12444--12457, Dec. 2023, doi:10.1109/TKDE.2023.3272396."
    ),
    "cui2025": (
        r"Y. Cui, X. Han, J. Chen, X. Zhang, J. Yang, and X. Zhang, ``FraudGNN-RL: A graph neural "
        r"network with reinforcement learning for adaptive financial fraud detection,'' "
        r"\emph{IEEE Open J. Comput. Soc.}, vol.~6, pp.~426--437, 2025, "
        r"doi:10.1109/OJCS.2025.3543450."
    ),
    "okon2026": (
        r"O. D. Okon, B. U.-A. Stephen, P. Asuquo, O. Ekpo, and M. Asante Ofosu, ``Hybrid graph "
        r"neural networks with temporal attention for cost-effective fraud detection in financial "
        r"transaction networks,'' \emph{IEEE Open J. Comput. Soc.}, vol.~7, pp.~901--913, 2026, "
        r"doi:10.1109/OJCS.2026.3689312."
    ),
    "faruq2026": (
        r"M. O. Faruq, M. R. A. A. Khan, F. Shakil, M. N. Suhaimee, S. Debnath, M. F. Mridha, and "
        r"M. J. Hossen, ``Temporal and relational graph neural networks for fraud detection in "
        r"transaction networks,'' \emph{IEEE Open J. Comput. Soc.}, vol.~7, pp.~1439--1449, 2026, "
        r"doi:10.1109/OJCS.2026.3734644."
    ),
    "hadges2025": (
        r"A. Hadges and S. Bellur, ``Statistical validity of neural-net benchmarks,'' \emph{IEEE "
        r"Open J. Comput. Soc.}, vol.~6, pp.~211--222, 2025, doi:10.1109/OJCS.2024.3523183."
    ),
    "abbassy2026": (
        r"M. M. Abbassy, H. A. Ghalwash, A. M. Aboalndr, S. Kamal El-Din Gad, M. Saad, and "
        r"A. Saleh, ``Matched validation benchmarking for cryptocurrency money laundering "
        r"detection: Separating encoder gains from graph features and PPO alert control,'' "
        r"\emph{IEEE Access}, vol.~14, pp.~167291--167305, 2026, doi:10.1109/ACCESS.2026.3744975."
    ),
    "xu2026": (
        r"Z. Xu, Y. Xu, P. Huang, D. Li, Y. Jiang, Q. Shen, Y. Cheng, and H. Tao, "
        r"``Missingness-aware graph learning for collusion detection in public procurement,'' "
        r"\emph{IEEE Access}, vol.~14, pp.~91803--91816, 2026, doi:10.1109/ACCESS.2026.3703911."
    ),
    "paul2026": (
        r"S. Paul, ``Who the screen flags: Auditing and mitigating structure-conditioned "
        r"false-positive burden in anti-money-laundering screening,'' \emph{IEEE Access}, vol.~14, "
        r"pp.~129409--129423, 2026, doi:10.1109/ACCESS.2026.3724786."
    ),
}

CITE = re.compile(r"\\cite(?:\[[^\]]*\])?\{([^}]*)\}")
ET_AL = re.compile(r"^[^`]*?\\emph\{et al\.\},")


def source_entries() -> dict[str, str]:
    tex = SOURCE.read_text(encoding="utf-8").replace("\r\n", "\n")
    bib = tex[tex.index(r"\begin{thebibliography}") : tex.index(r"\end{thebibliography}")]
    entries = {}
    for m in re.finditer(r"\\bibitem\{([^}]+)\}\s*(.*?)(?=\n\\bibitem|\Z)", bib, flags=re.S):
        entries[m.group(1)] = " ".join(m.group(2).split())
    for key, names in FULL_AUTHORS.items():
        m = ET_AL.match(entries[key])
        if m is None:
            raise ValueError(f"{key}: no 'et al.' to replace")
        entries[key] = names + "," + entries[key][m.end() :]
    return entries | NEW


def citation_order(tex: str) -> list[str]:
    body = re.sub(r"(?<!\\)%.*$", "", tex, flags=re.M)
    order: list[str] = []
    for m in CITE.finditer(body):
        for key in (k.strip() for k in m.group(1).split(",")):
            if key not in order:
                order.append(key)
    return order


def build(tex: str, entries: dict[str, str]) -> tuple[str, int]:
    order = citation_order(tex)
    missing = [k for k in order if k not in entries]
    if missing:
        raise KeyError(f"cited but not in any reference list: {missing}")
    lines = ["% GENERATED by scripts/ojcs_references.py; do not edit by hand."]
    lines.append(r"\begin{thebibliography}{00}")
    for key in order:
        if r"\emph{et al.}" in entries[key]:
            raise ValueError(f"{key}: the Computer Society asks for every author")
        lines.append(rf"\bibitem{{{key}}} {entries[key]}")
    lines.append(r"\end{thebibliography}")
    return "\n".join(lines) + "\n", len(order)


def main() -> None:
    entries = source_entries()
    for tex_name, out_name in TARGETS.items():
        path = OJCS / tex_name
        if not path.exists():
            print(f"  skipped {tex_name} (not written yet)")
            continue
        text, n = build(path.read_text(encoding="utf-8"), entries)
        (OJCS / out_name).write_text(text, encoding="utf-8", newline="\n")
        print(f"  wrote {out_name}: {n} references")


if __name__ == "__main__":
    main()
