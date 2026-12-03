"""Leakage tests (§9.1 — the tests that protect the paper).

This suite replaces the Week-1 wiring placeholder. It proves, on constructed
fixtures, that (a) the strict-inductive temporal splitter cannot expose
test-period adjacency at training time, (b) LOCO folds share no entities,
(c) deliberately leaky inputs are REJECTED (negative tests — a check that
cannot fail protects nothing), and (d) the AMLworld post-window fence drops
the poisoned tail, so that neither the tail nor later laundering changes a run.
"""

from pathlib import Path

import polars as pl
import pytest
from collusiongraph.adapters.financial import amlworld_to_ir
from collusiongraph.schema import GraphStore
from collusiongraph.splits import (
    LeakageError,
    check_group_disjoint,
    check_train_edges_within_train_nodes,
    loco_folds,
    strict_temporal_split,
)

pytestmark = pytest.mark.leakage


def temporal_fixture() -> tuple[pl.DataFrame, pl.DataFrame]:
    """Six nodes over times 1–4 with edges inside and across the 2|3 boundary."""
    nodes = pl.DataFrame(
        {
            "node_id": ["a", "b", "c", "d", "e", "f"],
            "time_first_seen": [1, 1, 2, 3, 4, None],
        }
    )
    edges = pl.DataFrame(
        {
            "src": ["a", "b", "c", "d", "a"],
            "dst": ["b", "c", "d", "e", "e"],
            # a->b, b->c inside train; c->d and d->e in test period; a->e crosses
            "timestamp": [1, 2, 3, 4, 4],
        }
    )
    return nodes, edges


class TestStrictTemporal:
    def test_no_test_period_adjacency_at_train_time(self) -> None:
        nodes, edges = temporal_fixture()
        split = strict_temporal_split(nodes, edges, train_end=2)
        train_pairs = set(split.train_edges.select("src", "dst").rows())
        assert train_pairs == {("a", "b"), ("b", "c")}
        assert set(split.train_nodes["node_id"]) == {"a", "b", "c"}
        assert set(split.test_nodes["node_id"]) == {"d", "e"}

    def test_inference_graph_keeps_full_adjacency(self) -> None:
        nodes, edges = temporal_fixture()
        split = strict_temporal_split(nodes, edges, train_end=2)
        assert split.inference_edges.height == 5

    def test_unplaced_nodes_belong_to_neither_side(self) -> None:
        nodes, edges = temporal_fixture()
        split = strict_temporal_split(nodes, edges, train_end=2)
        assert split.report["n_unplaced_nodes"] == 1
        for frame in (split.train_nodes, split.test_nodes):
            assert "f" not in frame["node_id"].to_list()

    def test_gap_between_train_and_test_is_supported(self) -> None:
        nodes, edges = temporal_fixture()
        split = strict_temporal_split(nodes, edges, train_end=2, test_start=4)
        assert set(split.test_nodes["node_id"]) == {"e"}
        assert split.report["n_gap_nodes"] == 1  # d (t=3) sits in the embargo gap

    def test_leaky_edge_set_is_rejected(self) -> None:
        """Negative control: an edge set reaching a test-period node must raise."""
        nodes, edges = temporal_fixture()
        split = strict_temporal_split(nodes, edges, train_end=2)
        leaky = pl.concat(
            [split.train_edges, pl.DataFrame({"src": ["a"], "dst": ["e"], "timestamp": [1]})]
        )
        with pytest.raises(LeakageError, match="outside the training node set"):
            check_train_edges_within_train_nodes(leaky, split.train_nodes["node_id"])

    def test_future_timestamp_on_train_edge_is_rejected(self) -> None:
        """Negative control: an edge between train nodes but timestamped in the
        test period (future interaction between old nodes) must not survive."""
        nodes, edges = temporal_fixture()
        edges = pl.concat([edges, pl.DataFrame({"src": ["a"], "dst": ["b"], "timestamp": [4]})])
        split = strict_temporal_split(nodes, edges, train_end=2)
        assert (split.train_edges["timestamp"] > 2).sum() == 0

    def test_invalid_boundaries_rejected(self) -> None:
        nodes, edges = temporal_fixture()
        with pytest.raises(ValueError, match="must be after"):
            strict_temporal_split(nodes, edges, train_end=3, test_start=2)


class TestAMLworldFence:
    def test_post_window_tail_is_dropped(self) -> None:
        """EDA notebook 05: rows after the primary window are 59.1% laundering —
        the fence must remove them before any temporal split is taken."""
        nodes = pl.DataFrame({"node_id": ["a", "b", "late"], "time_first_seen": [10, 20, 99]})
        edges = pl.DataFrame({"src": ["a", "b"], "dst": ["b", "late"], "timestamp": [15, 99]})
        split = strict_temporal_split(nodes, edges, train_end=12, fence_after=30)
        assert split.report["n_fenced_nodes"] == 1
        assert split.report["n_fenced_edges"] == 1
        all_ids = pl.concat([split.train_nodes, split.test_nodes])["node_id"].to_list()
        assert "late" not in all_ids
        assert split.inference_edges.height == 1


def aml_store(root: Path, *, later_flag: int = 0, early_flag: int = 0, tail: bool = False):
    """24 accounts that start on day 1 (training), 12 that start on day 4 (test). On day 5
    the training accounts 0 and 1 pay each other again. ``later_flag`` and ``early_flag``
    set whether the payments of day 5 and one more of day 1 launder money."""
    rows: list[str] = []

    def pay(day: int, src: str, dst: str, amount: float, flag: int) -> None:
        when = f"2022/09/{day:02d} 00:{len(rows) % 60:02d}"
        money = f"{amount},US Dollar"
        rows.append(f"{when},1,{src},1,{dst},{money},{money},Wire,{flag}")

    for i in range(24):
        flag = int(i % 4 == 2)
        pay(1, f"A{i:02d}", f"A{(i + 1) % 24:02d}", 900.0 * flag + 10.0 + i, flag)
    pay(1, "A04", "A05", 40.0, early_flag)
    for i in range(12):
        flag = int(i % 4 == 2)
        pay(4, f"B{i:02d}", f"B{(i + 1) % 12:02d}", 900.0 * flag + 10.0 + i, flag)
    pay(5, "A00", "A01", 20.0, later_flag)
    pay(5, "A01", "A00", 20.0, later_flag)
    if tail:  # after the window of September 1 to 10
        pay(12, "B00", "B04", 5000.0, 1)
        pay(12, "C00", "B08", 5000.0, 1)
    root.mkdir()
    header = (
        "Timestamp,From Bank,Account,To Bank,Account,Amount Received,Receiving Currency,"
        "Amount Paid,Payment Currency,Payment Format,Is Laundering"
    )
    (root / "HI-Small_Trans.csv").write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    store = GraphStore(root / "interim")
    stats = amlworld_to_ir(root, store, dataset="aml")
    return store, stats["primary_window_end"]


def end_of_day(store: GraphStore, day: int) -> int:
    """The last minute of ``day`` September 2022 in the time unit of the store."""
    return store.read_meta("aml")["primary_window_end"] - (10 - day) * 24 * 60


class TestAMLworldTreeRun:
    """The labels of AMLworld roll up the whole record of an account, and its tail is mostly
    laundering. Neither may reach a run that splits on time and fences the tail."""

    def run(self, store: GraphStore, fence: int | None, out: Path) -> tuple[dict, list]:
        from collusiongraph.training import run_baselines

        split = {"train_end": end_of_day(store, 2), "test_start": end_of_day(store, 2) + 1}
        board = run_baselines(
            {
                "dataset": "aml",
                "domain": "financial",
                "node_type": "acct",
                "store_root": str(store.root),
                "output_dir": str(out),
                "split": split | ({"fence_after": fence} if fence else {}),
                "train_label_policy": "history_as_of",
                "baselines": ["b2_xgb", "b3_xgb_graph"],
                "budgets": [4],
                "xgb": {"n_estimators": 5},
            }
        )
        scores = [
            pl.read_parquet(out / "scores" / f"{name}.parquet").sort("node_id")
            for name in ("b2_xgb", "b3_xgb_graph")
        ]
        return board, scores

    def test_later_laundering_and_the_tail_change_nothing(self, tmp_path) -> None:
        base, fence = aml_store(tmp_path / "base")
        board, scores = self.run(base, fence, tmp_path / "out")
        assert board["n_train_labeled"] == 24 and board["n_train_illicit"] == 12
        for name, options in (("later", {"later_flag": 1}), ("tail", {"tail": True})):
            store, _ = aml_store(tmp_path / name, **options)
            other_board, other_scores = self.run(store, fence, tmp_path / f"out_{name}")
            assert all(a.equals(b) for a, b in zip(scores, other_scores, strict=True)), name
            assert other_board["baselines"] == board["baselines"], name
        assert other_board["split"]["n_fenced_edges"] == 2
        assert other_board["split"]["n_fenced_nodes"] == 1

    def test_the_comparison_can_fail(self, tmp_path) -> None:
        """Controls: laundering before the split does change the training, and the tail
        does change a run without the fence."""
        base, fence = aml_store(tmp_path / "base")
        board, scores = self.run(base, fence, tmp_path / "out")
        early, _ = aml_store(tmp_path / "early", early_flag=1)
        early_board, early_scores = self.run(early, fence, tmp_path / "out_early")
        assert early_board["n_train_illicit"] == 14
        assert not early_scores[0].equals(scores[0])
        tail, _ = aml_store(tmp_path / "tail", tail=True)
        tail_board, _ = self.run(tail, None, tmp_path / "out_tail")
        assert tail_board["n_test_scored"] == board["n_test_scored"] + 1
        assert tail_board["baselines"] != board["baselines"]

    def test_rolled_up_labels_are_refused_for_training(self, tmp_path) -> None:
        from collusiongraph.training import run_baselines, train_gnn

        store, fence = aml_store(tmp_path / "base")
        split = {"loss_end": 0, "train_end": end_of_day(store, 2)}
        common = {"dataset": "aml", "store_root": str(store.root), "budgets": [4]}
        with pytest.raises(ValueError, match="history_as_of"):
            run_baselines(
                {**common, "domain": "financial", "split": split, "baselines": ["b2_xgb"]}
                | {"output_dir": str(tmp_path / "trees")}
            )
        with pytest.raises(ValueError, match="fence"):
            train_gnn(
                {**common, "train_label_policy": "history_as_of", "features": "structural"}
                | {"split": split | {"fence_after": fence}, "output_dir": str(tmp_path / "gnn")}
            )


def loco_fixture() -> tuple[pl.DataFrame, pl.DataFrame]:
    nodes = pl.DataFrame(
        {
            "node_id": [
                "firm:c1:F1",
                "tender:c1:T1",
                "firm:c2:F2",
                "tender:c2:T2",
                "firm:c3:F3",
            ],
            "time_first_seen": [2010, 2010, 2011, 2011, 2012],
        }
    )
    edges = pl.DataFrame(
        {
            "src": ["tender:c1:T1", "tender:c2:T2", "firm:c1:F1"],
            "dst": ["firm:c1:F1", "firm:c2:F2", "tender:c2:T2"],
            "timestamp": [2010, 2011, 2011],
        }
    )  # third edge crosses c1->c2 deliberately
    return nodes, edges


class TestLoco:
    def test_folds_are_entity_disjoint_and_complete(self) -> None:
        nodes, edges = loco_fixture()
        folds = list(loco_folds(nodes, edges))
        assert [f.test_group for f in folds] == ["c1", "c2", "c3"]
        for fold in folds:
            train_ids = set(fold.train_nodes["node_id"])
            test_ids = set(fold.test_nodes["node_id"])
            assert not train_ids & test_ids
            assert train_ids | test_ids == set(nodes["node_id"])

    def test_cross_group_edges_never_bridge_folds(self) -> None:
        nodes, edges = loco_fixture()
        for fold in loco_folds(nodes, edges):
            assert fold.report["n_cross_group_edges_excluded"] == 1
            for frame in (fold.train_edges, fold.test_edges):
                joined = frame.join(
                    nodes.select(pl.col("node_id").alias("src"), pl.lit(1).alias("_")), on="src"
                )
                assert joined.height == frame.height  # sanity: endpoints resolve

    def test_overlapping_folds_are_rejected(self) -> None:
        """Negative control: shared entities across folds must raise."""
        with pytest.raises(LeakageError, match="both train and test"):
            check_group_disjoint(pl.Series(["firm:c1:F1", "firm:c2:F2"]), pl.Series(["firm:c1:F1"]))

    def test_single_group_is_rejected(self) -> None:
        nodes, edges = loco_fixture()
        only_c1 = nodes.filter(pl.col("node_id").str.contains(":c1:"))
        with pytest.raises(ValueError, match=">= 2 groups"):
            list(loco_folds(only_c1, edges))
