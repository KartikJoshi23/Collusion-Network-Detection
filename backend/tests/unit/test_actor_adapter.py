"""§7 step 26c — Elliptic++ actor (wallet) adapter + history_as_of labels.

Fixture-driven (§9.1 golden-file pattern): a tiny synthetic actor dataset in the
shape of the release. Each row of a wallet repeats the same features, which are
totals over its whole life, and the wallet-to-wallet pairs carry no date but
follow from the two transaction tables. One wallet turns illicit LATE, the case
the as-of policy exists for. The leakage negative control (§9.1b) changes
everything after the cutoff and expects the same training view.
"""

from pathlib import Path

import polars as pl
import pytest
from collusiongraph.adapters.financial import elliptic_pp_actor_to_ir
from collusiongraph.schema import GraphStore
from collusiongraph.training.baseline_run import raw_features_as_of
from collusiongraph.training.labels import history_labels_as_of, resolve_train_labels
from collusiongraph.training.trainer import train_graph_restrict

HEADER = "address,Time step,class,f_a,f_b"
ROWS = [
    # w1: licit at step 10, ILLICIT at step 40 (the late-flip wallet). Its features
    # are the same in both rows and describe its life up to step 40.
    "w1,10,2,9.0,9.0",
    "w1,40,1,9.0,9.0",
    # w2: illicit from its first appearance
    "w2,12,1,3.0,4.0",
    # w3: unknown-only observations
    "w3,11,3,5.0,6.0",
    # w4: appears late (post-train_end), licit
    "w4,41,2,7.0,8.0",
]
# transaction -> (time step, input wallets, output wallets)
TXS: dict[str, tuple[int, list[str], list[str]]] = {
    "t1": (12, ["w1", "w2"], ["w2"]),  # w1 -> w2 and the self-loop w2 -> w2
    "t2": (12, ["w2"], ["w3"]),
    "t3": (41, ["w4"], ["w1"]),
    "t4": (40, ["w1"], ["w3"]),  # two wallets of the training period, after the cutoff
}


def write_fixture(raw: Path, rows: list[str], txs: dict = TXS) -> None:
    def write(name: str, lines: list[str]) -> None:
        (raw / name).write_text("\n".join(lines) + "\n", encoding="utf-8")

    write("wallets_features_classes_combined.csv", [HEADER, *rows])
    write("txs_features.csv", ["txId,Time step", *[f"{t},{v[0]}" for t, v in txs.items()]])
    write(
        "AddrTx_edgelist.csv",
        ["input_address,txId", *[f"{a},{t}" for t, v in txs.items() for a in v[1]]],
    )
    write(
        "TxAddr_edgelist.csv",
        ["txId,output_address", *[f"{t},{b}" for t, v in txs.items() for b in v[2]]],
    )
    write(
        "AddrAddr_edgelist.csv",
        [
            "input_address,output_address",
            *[f"{a},{b}" for v in txs.values() for a in v[1] for b in v[2]],
        ],
    )


@pytest.fixture()
def store(tmp_path) -> GraphStore:
    raw = tmp_path / "raw"
    raw.mkdir()
    write_fixture(raw, ROWS)
    s = GraphStore(tmp_path / "interim")
    elliptic_pp_actor_to_ir(raw, s, dataset="actor_toy")
    return s


class TestActorAdapter:
    def test_nodes_first_seen_and_feature_horizon(self, store) -> None:
        nodes = store.read("actor_toy", "nodes")
        w1 = nodes.filter(pl.col("node_id") == "addr:w1")
        assert w1["time_first_seen"][0] == 10
        assert w1["raw_features"][0].to_list() == [9.0, 9.0]
        assert nodes["node_id"].to_list() == [f"addr:w{i}" for i in (1, 2, 3, 4)]  # fixed order
        assert set(nodes["node_type"].unique()) == {"address"}
        # the features of w1 cover its life up to step 40, not only up to step 10
        horizon = dict(store.read_features("actor_toy", "raw_feature_horizon").iter_rows())
        assert horizon == {"addr:w1": 40, "addr:w2": 12, "addr:w3": 11, "addr:w4": 41}

    def test_edges_carry_the_step_of_their_transaction(self, store) -> None:
        edges = store.read("actor_toy", "edges")
        assert set(edges["edge_type"].unique()) == {"pays"}
        got = sorted(edges.select("src", "dst", "timestamp").iter_rows())
        assert got == [
            ("addr:w1", "addr:w2", 12),
            ("addr:w1", "addr:w3", 40),
            ("addr:w2", "addr:w2", 12),  # the self-loop, kept faithfully
            ("addr:w2", "addr:w3", 12),
            ("addr:w4", "addr:w1", 41),
        ]

    def test_edge_list_that_does_not_match_the_transactions_is_refused(self, tmp_path) -> None:
        raw = tmp_path / "raw"
        raw.mkdir()
        write_fixture(raw, ROWS)
        with (raw / "AddrAddr_edgelist.csv").open("a", encoding="utf-8") as f:
            f.write("w3,w4\n")
        with pytest.raises(ValueError, match="do not belong to one release"):
            elliptic_pp_actor_to_ir(raw, GraphStore(tmp_path / "interim"), dataset="a")

    def test_stored_labels_are_full_knowledge_rollup(self, store) -> None:
        labels = dict(store.read("actor_toy", "labels").select("node_id", "label").iter_rows())
        assert labels["addr:w1"] == "illicit"  # late illicit dominates the rollup
        assert labels["addr:w2"] == "illicit"
        assert labels["addr:w3"] == "unknown"
        assert labels["addr:w4"] == "licit"

    def test_history_pack_holds_known_observations_only(self, store) -> None:
        hist = store.read_features("actor_toy", "label_history")
        assert set(hist.columns) == {"node_id", "step", "label"}
        assert "addr:w3" not in hist["node_id"].to_list()  # unknown rows dropped
        assert hist.filter(pl.col("node_id") == "addr:w1").height == 2


class TestHistoryAsOfPolicy:
    def test_late_illicit_does_not_leak_into_train_labels(self, store) -> None:
        hist = store.read_features("actor_toy", "label_history")
        as_of = dict(history_labels_as_of(hist, 34).select("node_id", "label").iter_rows())
        assert as_of["addr:w1"] == "licit"  # illicit arrives at 40: unknowable at 34
        assert as_of["addr:w2"] == "illicit"
        assert "addr:w3" not in as_of  # never a known observation
        assert "addr:w4" not in as_of  # first knowable after the cut
        full = dict(history_labels_as_of(hist, 49).select("node_id", "label").iter_rows())
        assert full["addr:w1"] == "illicit"

    def test_resolver_requires_the_pack_and_routes(self, store) -> None:
        hist = store.read_features("actor_toy", "label_history")
        stored = store.read("actor_toy", "labels")
        edges = store.read("actor_toy", "edges")
        out = resolve_train_labels("history_as_of", stored, edges, 34, hist)
        assert dict(out.select("node_id", "label").iter_rows())["addr:w1"] == "licit"
        with pytest.raises(ValueError, match="label_history"):
            resolve_train_labels("history_as_of", stored, edges, 34, None)

    def test_load_label_history_guards_the_rolled_up_labels(self, store) -> None:
        from collusiongraph.training.labels import load_label_history

        hist = load_label_history(store, "actor_toy", "history_as_of")
        assert hist is not None and hist.height > 0
        # the stored wallet labels know the whole life of a wallet
        with pytest.raises(ValueError, match="history_as_of"):
            load_label_history(store, "actor_toy", "static")
        assert load_label_history(store, "another_dataset", "static") is None


class TestUndatedTrainGraph:
    """train_graph_restrict: the splitter's undated-edge policy at the trainer
    (dated edges cut at train_end; undated edges gated on BOTH endpoints being
    train members — never a bridge to future nodes)."""

    def test_undated_edges_gated_on_endpoint_membership(self) -> None:
        nodes = pl.DataFrame({"node_id": ["a", "b", "late"], "time_first_seen": [1, 2, 99]})
        edges = pl.DataFrame(
            {
                "src": ["a", "a", "b", "a"],
                "dst": ["b", "late", "late", "b"],
                "timestamp": [None, None, 99, 1],
            }
        )
        t_nodes, t_edges = train_graph_restrict(nodes, edges, train_end=34)
        assert set(t_nodes["node_id"]) == {"a", "b"}
        kept = set(zip(t_edges["src"].to_list(), t_edges["dst"].to_list(), strict=True))
        # undated a->b kept (both members); undated a->late dropped (future
        # endpoint); dated b->late@99 dropped (future); dated a->b@1 kept
        assert kept == {("a", "b")}
        assert t_edges.height == 2  # the dated AND the undated a->b


class TestRawFeaturesAsOf:
    def test_features_that_cover_the_future_are_hidden(self, store) -> None:
        nodes = store.read("actor_toy", "nodes")

        def visible(as_of: int) -> set[str]:
            view = raw_features_as_of(nodes, store, "actor_toy", as_of)
            assert view.columns == nodes.columns and view.height == nodes.height
            return set(view.filter(pl.col("raw_features").is_not_null())["node_id"])

        assert visible(34) == {"addr:w2", "addr:w3"}  # w1 is active until step 40
        assert visible(40) == {"addr:w1", "addr:w2", "addr:w3"}

    def test_datasets_without_the_pack_pass_through(self, store) -> None:
        nodes = store.read("actor_toy", "nodes")
        assert raw_features_as_of(nodes, store, "another_dataset", 1) is nodes


@pytest.mark.leakage
class TestActorLeakage:  # §9.1b negative control
    def test_training_view_does_not_depend_on_what_happens_later(self, tmp_path) -> None:
        # the same history up to step 34, then another future: other totals and
        # labels for w1, other late transactions, and another late wallet
        rows = [r for r in ROWS if not r.startswith(("w1,", "w4,"))]
        rows += ["w1,10,2,5.0,6.0", "w1,44,2,5.0,6.0", "w5,36,1,1.0,1.0"]
        txs = {k: v for k, v in TXS.items() if v[0] <= 34}
        txs["t5"] = (44, ["w3", "w5"], ["w1", "w2"])

        views = []
        for name, r, t in (("one", ROWS, TXS), ("two", rows, txs)):
            raw = tmp_path / name
            raw.mkdir()
            write_fixture(raw, r, t)
            s = GraphStore(tmp_path / f"interim_{name}")
            elliptic_pp_actor_to_ir(raw, s, dataset="a")
            nodes, edges = s.read("a", "nodes"), s.read("a", "edges")
            t_nodes, t_edges = train_graph_restrict(nodes, edges, 34)
            views.append(
                (
                    raw_features_as_of(t_nodes, s, "a", 34).sort("node_id"),
                    t_edges.sort("src", "dst"),
                    history_labels_as_of(s.read_features("a", "label_history"), 34).sort("node_id"),
                )
            )
        for one, two in zip(*views, strict=True):
            assert one.equals(two)
        assert views[0][0]["node_id"].to_list() == ["addr:w1", "addr:w2", "addr:w3"]
        assert views[0][1].height == 3  # the edges of steps 35 and later are gone


@pytest.mark.leakage
class TestRunnersHideLaterTotals:
    """Two stores that differ only in the totals of training wallets that stay
    active after the cutoff. What a runner learns must be the same on both."""

    @pytest.fixture()
    def stores(self, tmp_path) -> list[GraphStore]:
        out = []
        for name, late_total in (("one", 2.1), ("two", 0.1)):
            rows, txs = [], {}
            for i in range(48):
                step = 1 + i if i < 36 else i + 3  # 36 wallets up to step 36, 12 later ones
                illicit = i % 3 == 0
                cls = 1 if illicit else 2
                late = i < 30 and i % 5 == 0
                a = late_total if late else (2.0 if illicit else 0.0) + 0.1 * (i % 4)
                rows.append(f"w{i:02d},{step},{cls},{a},{0.5 * (i % 7)}")
                if late:
                    rows.append(f"w{i:02d},45,{cls},{a},{0.5 * (i % 7)}")
                if i:
                    txs[f"t{i}"] = (step, [f"w{i:02d}"], [f"w{i - 1:02d}"])
            raw = tmp_path / name
            raw.mkdir()
            write_fixture(raw, rows, txs)
            store = GraphStore(tmp_path / f"interim_{name}")
            elliptic_pp_actor_to_ir(raw, store, dataset="a")
            out.append(store)
        return out

    def test_gnn_training(self, stores, tmp_path) -> None:
        import torch
        from collusiongraph.training import train_gnn

        def weights(name: str, store: GraphStore, **extra) -> dict:
            run = train_gnn(
                {
                    "dataset": "a",
                    "store_root": str(store.root),
                    "output_dir": str(tmp_path / name),
                    "features": "raw",
                    "split": {"loss_end": 25, "train_end": 34, "test_start": 35},
                    "model": {"name": "graphsage", "hidden_dim": 8, "dropout": 0.0},
                    "epochs": 5,
                    "patience": 5,
                    "budgets": [4],
                    "train_label_policy": "history_as_of",
                    **extra,
                }
            )
            assert run.get("lifetime_features") == extra.get("lifetime_features")
            return torch.load(tmp_path / name / "model.pt", weights_only=True)

        def same(one: dict, two: dict) -> bool:
            return all(torch.equal(one[k], two[k]) for k in one)

        assert same(*[weights(f"gnn{i}", s) for i, s in enumerate(stores)])
        # the control with the published features does learn from the later totals
        leaky = [weights(f"ctl{i}", s, lifetime_features=True) for i, s in enumerate(stores)]
        assert not same(*leaky)

    def test_tree_training(self, stores, tmp_path) -> None:
        from collusiongraph.training import run_baselines

        def scores(name: str, store: GraphStore, **extra) -> pl.DataFrame:
            board = run_baselines(
                {
                    "dataset": "a",
                    "domain": "financial",
                    "store_root": str(store.root),
                    "output_dir": str(tmp_path / name),
                    "split": {"train_end": 34, "test_start": 35},
                    "baselines": ["b2_xgb"],
                    "budgets": [4],
                    "train_label_policy": "history_as_of",
                    "xgb": {"n_estimators": 5},
                    **extra,
                }
            )
            assert board.get("lifetime_features") == extra.get("lifetime_features")
            return pl.read_parquet(tmp_path / name / "scores/b2_xgb.parquet").sort("node_id")

        one, two = (scores(f"trees{i}", s) for i, s in enumerate(stores))
        assert one.equals(two)
        # the control with the published features does learn from the later totals
        one, two = (scores(f"ctl{i}", s, lifetime_features=True) for i, s in enumerate(stores))
        assert not one.equals(two)
