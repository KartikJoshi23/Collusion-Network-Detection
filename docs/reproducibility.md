# Reproducibility Package (§7 step 33, M8)

*The article's reproducibility statement, in executable form. Every published
result comes from a committed config. A hygiene test keeps this map and
`configs/experiment/` consistent in both directions. Values below are
mean ± standard deviation over five seeds unless stated. Section S1 of the
supplement (`paper/ojcs/`) names the table or figure of the article that each
config feeds, and `paper/ojcs/numbers_manifest.yaml` names the stored file behind
each result that is printed with decimals. `PROGRESS.md` is the running record.*

## 1. Environment (frozen)

- Python 3.11 (`.python-version`), dependencies pinned in `uv.lock` — `uv sync`
  recreates the exact venv. Node 20+ with `frontend/package-lock.json` for the
  console.
- **Deliberate exclusion:** pyg-lib / torch-sparse are not installed on the
  Windows dev machines — `NeighborLoader` minibatching work (AMLworld) runs on
  a GPU/Linux machine only. Everything published to date is CPU, full-batch.
- Bootstrap: `uv sync` → `uv run pre-commit install` → `copy .env.example .env`
  → `uv run poe data` → `uv run poe test`.

## 2. Data (never redistributed)

`uv run poe data` downloads every dataset from its canonical source and
verifies byte-exact checksums against the committed manifests
(`data/manifests/*.json`, which also record licenses). AMLworld requires
per-machine Kaggle credentials (README). Per-dataset provenance and caveats:
`docs/datasheets/`.

## 3. The number → config map

Run any row with `uv run collusiongraph <verb> -c <config>` (the `train` verb
auto-dispatches on config shape). Outputs land in the gitignored
`eval_outputs/`; the ledger records the measured values.

### Elliptic++ (financial anchor; prevalence 0.065)

| Config (`configs/experiment/`) | Produces |
|---|---|
| `baselines_elliptic_pp.yaml` | B1 0.0576 / B2 0.8076 / B3 0.8104 AUC-PR, deterministic trees (byte-reproduce cross-machine); the article quotes B1 from here and B2/B3 from `baselines_elliptic_pp_multiseed.yaml` |
| `baselines_amlworld.yaml` | tree baselines on AMLworld HI-Small, at the scale of five million edges on a laptop CPU: B2 0.0157 and B3 0.0134 against a base rate of 0.0096 among 242,417 accounts. The cut by first appearance falls one hour into the data, where 41 of the 272,661 training accounts are illicit, so the article draws no conclusion about model families. B1 is omitted, because no rule thresholds are agreed. The labels were corrected on 2026-12-03, see the note at the end of this section |
| `injection_recovery_amlworld.yaml` | AMLworld in its DESIGNED role (§4.3 D2, "validating that the detector recovers known injected patterns") — five financial motif families planted into the real 5M-edge graph, no labels needed, giving the RQ2 finding a financial counterpart to the OCDS procurement study. At seed 0, the 2,000 highest scores among 262,921 accounts hold 0.563 of the members of common control for the floor, 0.138 for the rank fusion, 0.075 for DOMINANT and 0.038 for the GAE. No detector finds a member of a cycle, a fan-in, a fan-out or a pass-through chain |
| `gnn_elliptic_pp_gatv2_focal.yaml` | headline GATv2-focal single-seed run (seed-0 0.5492 on the master class) |
| `gnn_elliptic_pp_gatv2_focal_multiseed.yaml` | the headline GATv2: **0.4729 ± 0.0525** (5 seeds) |
| `gnn_elliptic_pp_gatv2_wce.yaml` / `gnn_elliptic_pp_gatv2_wce_multiseed.yaml` | −focal ablation: 0.4869 seed-0; **0.4388 ± 0.0505** (master; laptop-B measured 0.4435 ± 0.0615) — second-order |
| `gnn_elliptic_pp_sage_focal.yaml` / `gnn_elliptic_pp_sage_wce.yaml` | SAGE loss pair: 0.4743 vs 0.3882 (focal decisive on SAGE) |
| `gnn_elliptic_pp_gatv2_focal_unidir.yaml` | −bidirectional edges: 0.3549 (the strongest component ablation) |
| `gnn_elliptic_pp_gatv2_focal_multi.yaml` | raw+structural channels: 0.3781 (added channels hurt) |
| `gnn_elliptic_pp_gatv2_focal_line.yaml` | raw+line channel: 0.4986 (B-LG, not adopted) |
| `gnn_elliptic_pp_gatv2_focal_cf.yaml` | context-fusion arm (B-CF, not adopted) |
| `ensemble_elliptic_pp.yaml` | calibrated fusion seed-0 + members (unsup members ≤ prevalence) |
| `ensemble_elliptic_pp_multiseed.yaml` | **calibrated 0.4439 ± 0.0497 vs rank 0.0513 ± 0.0019**; DOMINANT 0.0413 ± 0.0004, GAE 0.0386 ± 0.0001, floor 0.0547 |
| `alert_queue_elliptic_pp.yaml` | M2-era SAGE queue (historical first queue) |
| `alert_queue_elliptic_pp_ensemble.yaml` | the published queue: 254 alerts, P@50 0.32 |
| `gnn_elliptic_actor_rgcn.yaml` / `alert_queue_elliptic_actor.yaml` | the wallet graph at seed 0: AUC-PR 0.1475, precision at 50 wallets 0.003; its queue holds 2,544 groups with no hit among the first 100 and a precision of 0.015 at 200. The explanations use this queue |
| `explanations_elliptic_actor.yaml` | 20/20 matcher bundles over the wallet queue, none with a proven motif; the groups have three to five wallets |
| `injection_recovery_elliptic_pp.yaml` | planted financial motifs in the transaction window, seed 0: the floor finds common control (1.00 at a budget of 1,000, 0.50 at 500); no other detector finds a member of any of the five families |
| `explanations_elliptic_pp.yaml` | 50/50 PGExplainer bundles |
| `explainer_ablation_elliptic_pp.yaml` | the §7-27 three-arm fidelity ablation (PGExplainer adopted) |
| `sensitivity_elliptic_pp.yaml` | NMS/hit-rule grid (queue protocol-robust) |
| `label_noise_elliptic_pp.yaml` | the three-seed noise curve: test 0.4827 ± 0.0616 on clean labels → 0.5978 ± 0.0248 at 20% (seeds 0–2; the article uses the five-seed curve below) |

The seed-0 paired-bootstrap rows (calibrated-vs-rank Δ +0.471 CI [0.441, 0.500];
GATv2-vs-B3 Δ −0.261 CI [−0.285, −0.235]) regenerate with `uv run collusiongraph
eval -c configs/experiment/significance_elliptic_pp.yaml`, which runs
`collusiongraph.eval.significance.compare_score_files` over the stored score
parquets. The article uses the per-seed rows of
`significance_elliptic_pp_multiseed.yaml` instead.

### Mendeley EU (procurement anchor; within-sample prevalence 0.358)

| Config | Produces |
|---|---|
| `baselines_mendeley_eu.yaml` | B1 0.3426 / B2 0.3925 / B3 0.3775 / B4 0.3811 (deterministic trees; the article quotes B2/B3 from `baselines_mendeley_eu_multiseed.yaml`) |
| `baselines_mendeley_b4_precomputed.yaml` | B4 + dataset screens: 0.3874 (wash-to-negative at the queue head) |
| `baselines_mendeley_screens_ablation.yaml` | B2+screens 0.4558; B3+screens 0.3450 (deterministic; the article quotes `baselines_mendeley_screens_ablation_multiseed.yaml`) |
| `gnn_mendeley_rgcn.yaml` / `gnn_mendeley_rgcn_multiseed.yaml` | the honest negative: 0.2731 seed-0; **0.2808 ± 0.0087, seed-stable below prevalence** |
| `transfer_loco_mendeley.yaml` | single-fold LOCO (country_5: 0.8025…, byte-reproduces cross-machine) |
| `transfer_loco_matrix_mendeley.yaml` | full 7×5 LOCO matrix: macro lift 1.17, largest market fails (0.90); pooled lift in `transfer_pooled_lift.yaml` |
| `alert_queue_mendeley_eu.yaml` | the published queue: 223 alerts; the top 129 tie at calibrated risk 1.0, so tie-aware P@18 is 0.40 against 0.39 for a random order |
| `explanations_mendeley_eu.yaml` | 20/20 matcher bundles (no learned attribution — R12) |
| `sensitivity_mendeley_eu.yaml` | protocol-sensitivity grid: flat under NMS; the hit rule moves P@18 from 0.40 to 0.39 and 0.37 |

### García Rodríguez / cross-domain / OCDS

| Config | Produces |
|---|---|
| `transfer_lomo_matrix_garcia.yaml` | 4×5 LOMO matrix: macro lift 1.57, positive on every market (Italy P@10 1.00); pooled lift in `transfer_pooled_lift.yaml` |
| `alert_queue_garcia_italy.yaml` | dashboard queue over the Italy LOMO fold (market-based `test_group`, precalibrated): 3 alerts, all confirmed cartels |
| `explanations_garcia_italy.yaml` | 3/3 matcher bundles over that queue, none with a proven motif. Each group is one tender with its 4 to 14 firms and their bids, and most procurement patterns need several tenders |
| `cross_domain_probe_proc2fin.yaml` | frozen-probe proc→fin: 0.1502 vs 0.065 prevalence (reproduces exactly with the stored encoder) |
| `cross_domain_probe_fin2proc.yaml` | frozen-probe fin→proc: 0.2841 on master, 0.2843 on laptop-B and the revision laptop, < 0.358 prevalence (negative) |
| `label_efficiency_proc2fin.yaml` / `label_efficiency_fin2proc.yaml` | label-efficiency curves: transfer never pays at ≤500 target labels, either direction |
| `injection_recovery_ocds_georgia.yaml` | at-scale injection, seed 0 (a test window of 162,387 nodes, 163,327 with the planted members); coordinated clusters 1.00 and common control 0.49 at 2,000 for the rank fusion |
| `injection_recovery_ocds_georgia_multiseed.yaml` | the result of the article, recall at 2,000: coordinated clusters **0.9163 ± 0.1873** (rank fusion, printed 0.92 ± 0.19), common control 0.5871 ± 0.0155 (DOMINANT); award-pattern motifs evade, with at most 0.1957 ± 0.0240 (market partition, DOMINANT). Before the repair of 3 December 2026 (Section 4), the first value was 0.9225 ± 0.1733 |

### Studies & serving

| Config | Produces |
|---|---|
| `practitioner_study.yaml` | §10.3 rater packets + manifest (runbook: `docs/practitioner_study.md`) |

Demo/serving artifacts rebuild with `uv run poe demo-artifacts` (twice — the
second pass wires explanations into `serving.json`); the Copilot goldens gate
is `uv run poe copilot-goldens` (needs `NVIDIA_API_KEY`).

### Added in November 2026

More seeds, diagnoses of the scores below the base rate, and the comparisons that
the article's claims rest on.

| Config | Produces |
|---|---|
| `baselines_elliptic_pp_multiseed.yaml` | B2, B3 over seeds 0–4 (subsample/colsample 0.8) with metrics per time step |
| `baselines_elliptic_pp_local_multiseed.yaml` | B2-local, B3-local (94 local columns) |
| `baselines_mendeley_eu_multiseed.yaml` | Mendeley B2, B3 over seeds 0–4 |
| `baselines_mendeley_screens_ablation_multiseed.yaml` | Mendeley B2+screens, B3+screens over seeds 0–4 |
| `baselines_elliptic_pp_calib_multiseed.yaml` | B3 trained on steps 1–29, input to the fusion below |
| `fusion_gatv2_b3_multiseed.yaml` | GATv2 + B3 calibrated fusion vs each member |
| `significance_elliptic_pp.yaml` | the seed-0 bootstrap, the committed source of the stored `significance.json` |
| `significance_elliptic_pp_multiseed.yaml` | paired bootstrap for every seed pair, plus seed-averaged scores |
| `diagnose_below_chance.yaml` | below-chance diagnostics: inverted-score AUC-PR, label encoding, split facts, feature shift, and per-window feature-label ROC-AUC |
| `gnn_mendeley_rgcn_nocomm_multiseed.yaml` | diagnostic ablation: the Mendeley R-GCN without the two component features, a test of the component-size explanation |
| `transfer_pooled_lift.yaml` | pooled and size-weighted lift, per-fold 95% CIs |
| `derived_numbers.yaml` | copilot grounding Wilson CI, probe lift, pre/post-step-43 AUC-PR, and the same windows for the per-graph pass, each noise rate and each regulariser arm |
| `label_noise_elliptic_pp_5seed.yaml` | label-noise curve on seeds 0–4: test 0.4729 ± 0.0525 clean → 0.5646 ± 0.0456 at 10% → 0.5507 ± 0.0690 at 20%; validation on the original labels 0.9380 → 0.9060 → 0.8602. The flips reach the validation labels that stop the training. The file therefore also keeps the validation value on the flipped labels (0.9380 → 0.6832 → 0.5642), which drops with the rate by construction and does not measure the model. The clean runs are the headline runs. Seeds 0–2 reuse the stored master runs, since this machine reproduces master's GATv2 bit for bit (Section 4); seeds 3–4 are new |
| `gnn_elliptic_pp_gatv2_focal_ls_multiseed.yaml` | regulariser arm: label smoothing ε = 0.1: test 0.4585 ± 0.0344, validation 0.9387, 2/5 seeds above clean |
| `gnn_elliptic_pp_gatv2_focal_wd_multiseed.yaml` | regulariser arm: weight decay 5e-3, ten times the headline: test 0.5403 ± 0.0286, validation 0.8996, 5/5 seeds above clean; steps 35–42 0.6588. Seeds 4 to 0 were trained by a scratchpad copy of this config with the seed list reversed, in a second process; this config then rewrote `multiseed.json` in seed order, skipping every trained seed (per-seed records identical; aggregates within 2.2e-16) |
| `gnn_elliptic_pp_gatv2_focal_do_multiseed.yaml` | regulariser arm: dropout 0.5: test 0.4874 ± 0.0362, validation 0.9419, 4/5 seeds above clean |
| `gnn_elliptic_pp_gatv2_focal_es_multiseed.yaml` | regulariser arm: early-stopping patience 5: test 0.4224 ± 0.0589, validation 0.8913, 0/5 seeds above clean |
| `gnn_elliptic_pp_gatv2_focal_valwin_multiseed.yaml` | alternative temporal validation window: loss on steps 1–31, validation on 32–34; test 0.4772 ± 0.0468, validation 0.9583, 2/5 seeds above clean (validation not comparable) |
| `explainer_metrics_elliptic_pp.yaml` | Fidelity+, Fidelity−, sparsity and arm overlap for three explainers on the same queue |
| `cross_domain_full_label_comparison.yaml` | full-label comparison of the frozen probe (stored encoders), a structural probe, a probe on B2's inputs, and five-seed B2 |
| `gnn_elliptic_pp_gatv2_focal_pergraphnorm_multiseed.yaml` | per-graph normalisation trained end to end, seed 0 only: the cross-check of the re-scoring runner (identical test scores, 0.6919) |
| `normalisation_rescore_elliptic_pp.yaml` | re-scores the five stored GATv2 checkpoints with frozen and with test-graph statistics: 0.4729 ± 0.0525 → 0.6853 ± 0.0052, p ≤ 0.001 on every seed; the gain lies in steps 35–42 |
| `gnn_elliptic_actor_rgcn_multiseed.yaml` | R-GCN on the wallet graph over seeds 0–4: **0.1614 ± 0.0190** (0.1361 to 0.1811) against a base rate of 0.053; precision at 50 and at 100 wallets 0.05 ± 0.12, because its highest scores tie |
| `alert_queue_elliptic_actor_multiseed.yaml` | the queue of 2,544 wallet groups for each seed: no hit among the first 50 on any seed, 0.004 ± 0.009 at 100 and 0.021 ± 0.008 at 200; 54 to 89 groups share the highest score. The groups hold 141 of the 4,889 confirmed illicit wallets (2.9%). Seed 0 equals the single queue group for group |

### Added in December 2026

Equal inputs and equal search effort for the two model families, more metrics, and
the cost of each detector.

| Config | Produces |
|---|---|
| `gnn_mendeley_rgcn_screens_multiseed.yaml` | the Mendeley R-GCN with B3's inputs (structural template and award screens) over seeds 0–4: 0.2672 ± 0.0021, so equal inputs do not lift it to the base rate of 0.358 |
| `transfer_loco_matrix_mendeley_xgb_structural.yaml` / `transfer_lomo_matrix_garcia_xgb_structural.yaml` | boosted trees on the held-out-market folds with the R-GCN's node features: pooled lift 0.97 ± 0.01 (Mendeley) and 1.30 ± 0.03 (García) |
| `transfer_loco_matrix_mendeley_b3.yaml` / `transfer_lomo_matrix_garcia_b3.yaml` | the same folds with B3's full inputs: pooled lift 0.93 ± 0.01 and 1.06 ± 0.02 |
| `transfer_pooled_lift_trees.yaml` | pooled, size-weighted and per-fold lift with intervals for the four tree matrices, computed as in `transfer_pooled_lift.yaml` |
| `gnn_search_mendeley.yaml` | random search over 24 configurations of the R-GCN: every test AUC-PR lies between 0.269 and 0.322, below the base rate of 0.358; validation picks the configuration that ranks 22nd of 24 on test (0.2939 ± 0.0320 over seeds 0–4), and the rank correlation of validation and test is 0.19 (p = 0.37) |
| `gnn_search_elliptic_pp.yaml` | random search over 12 configurations each of GATv2 and GraphSAGE: test AUC-PR 0.248 to 0.589, median 0.431; validation's first choice ranks 18th of 24 on test, and the rank correlation of validation and test is 0.14 (p = 0.50); the selected configurations reach 0.5372 ± 0.0348 (GATv2) and 0.4227 ± 0.0365 (GraphSAGE) over seeds 0–4; 5.4 hours on a laptop |
| `significance_elliptic_pp_search.yaml` | the paired bootstrap of `significance_elliptic_pp_multiseed.yaml` for both selected configurations against B3: on seed-averaged scores −0.264 [−0.287, −0.242] (GATv2) and −0.375 [−0.400, −0.349] (GraphSAGE), p ≤ 0.001 on every seed |
| `derived_classification.yaml` | ROC-AUC, precision, recall and F1 at a threshold of 0.5 for the main models over the five stored seeds (on Mendeley the R-GCN has the highest F1, 0.527, although its ROC-AUC is 0.363); precision at 100 for the unsupervised detectors and the two fusions; ROC-AUC of every detector below the base rate; the degrees of illicit and licit transactions in the test window |
| `compute_cost_elliptic_pp.yaml` | parameters, training time and scoring time of the detectors on one laptop processor: B2 17 s and B3 26 s for the whole run, the headline GATv2 16.6 min for one training run; run it on an idle machine, because the times depend on the load |
| `alert_queue_elliptic_pp_ensemble_multiseed.yaml` | the transaction queue rebuilt from the fusion scores of each seed: 254 alerts, P@50 0.34 ± 0.03, P@100 0.24 ± 0.01, P@200 0.135 ± 0.000; the first 50 alerts cover 8.7% of the confirmed illicit transactions, and all 254 hold 124 of the 1,083 (11.4%) |
| `alert_queue_elliptic_pp_b3_multiseed.yaml` | the same 254 groups ranked by the scores of B3, which is trained on steps 1–29 and calibrated on steps 30–34: P@50 0.41 ± 0.02, P@100 0.25 ± 0.00, P@200 0.132 ± 0.003. This is the queue from baseline scores that the red-team review asked for (RT-4) |
| `queue_resolution_elliptic_pp.yaml` | both transaction queues at seven resolutions of the Leiden step (0.5 to 50). At the published resolution of 1, the 64 groups of more than 100 members hold 959 of the 1,083 confirmed illicit transactions and leave the queue, so no ranking can exceed 0.54 at 50. At 20, the queue holds 63% of them and P@50 is 0.83 ± 0.03 for B3 and 0.51 ± 0.04 for the fusion. A sensitivity analysis on the test window; no setting is chosen from it |
| `queue_resolution_elliptic_pp_validation.yaml` | the same study on the validation window (steps 30–34) with the raw scores of B3 and budgets of 17, 33 and 67. A resolution of 10 is best there, at which B3 reaches 0.64 ± 0.02 at 50 on the test window |
| `alert_queue_mendeley_eu_multiseed.yaml` | the procurement queue rebuilt from the scores of each seed: 223 alerts, tie-aware precision 0.40 ± 0.00 at 4, 18 and 36; 129 or 130 alerts share the highest score on every seed. The 223 groups hold 316 of the 1,255 confirmed cartel firms and contracts (25%), and 125 of them are one firm with one contract |
| `cross_domain_multiseed.yaml` | the transfer between the two crimes over five encoder seeds, with an untrained encoder of the same shape as a control. Financial to procurement: 0.2844 ± 0.0120 for the trained encoder and 0.2936 ± 0.0115 for the untrained one (base rate 0.358). Procurement to financial: 0.1223 ± 0.0224 and 0.1480 ± 0.0190, against 0.1084 for a probe on the target's own structural template (base rate 0.065). Training on the other crime therefore adds nothing. With up to 250 target labels the trained encoder ranks below the own template in both directions |
| `derived_unit_under_review.yaml` | precision at 50, 100 and 200 for single transactions and for the groups built from the same scores, once among labeled items only and once with unlabeled items as misses. At 50, labeled items only: 0.77 ± 0.17 for transactions and 0.42 ± 0.01 for groups; unlabeled items as misses: 0.24 ± 0.07 and 0.34 ± 0.03. The second item repeats this for B3: 1.00 ± 0.00 and 0.48 ± 0.01, and 0.58 ± 0.05 and 0.41 ± 0.02 |
| `baselines_elliptic_actor_multiseed.yaml` | trees on the wallet graph over seeds 0–4: B2 0.5004 ± 0.0141 and B3 **0.6199 ± 0.0218** |
| `gnn_elliptic_actor_rgcn_lifetime_multiseed.yaml` | the R-GCN with the published totals of all training wallets, 0.3458 ± 0.0366. It measures the leak described below and is not a result of the protocol |
| `baselines_elliptic_actor_lifetime_multiseed.yaml` | the trees with the published totals, B2 0.5065 ± 0.0097 and B3 0.6876 ± 0.0043; also a measurement of the leak |
| `gnn_elliptic_actor_rgcn_no_block_heights_multiseed.yaml` | the R-GCN under the protocol without the four columns that hold block heights, which grow with time: 0.1355 ± 0.0071 |
| `gnn_elliptic_pp_gatv2_focal_no_time_step_multiseed.yaml` | the headline GATv2 without the column "Time step", which in the test period always lies beyond its training range: 0.4633 ± 0.0612 against 0.4729 ± 0.0525, so the column does not explain the distance to the trees |

**Wallet graph, corrected on 2026-12-03.** The published features of a wallet are totals
over its whole life. Of the 530,840 training wallets, 10,471 (2.0%) stay active after step
34, so their features described the test period. The release also lists the pairs of wallets
without dates, and 10,048 of the 1,820,121 training edges were later transactions. The
adapter now dates every edge by the transaction that links the two wallets, and the training
view hides the features of such wallets. Rebuild the store with `uv run collusiongraph
ingest --dataset elliptic_pp_actor`. Before the correction, this guide quoted 0.3400 ± 0.0632
for the R-GCN and a precision of 0.14 ± 0.03 at 50 groups for its queue. With the dated
edges, the published totals alone lift the R-GCN from 0.1614 to 0.3458 and B3 from 0.6199 to
0.6876.

**AMLworld, corrected on 2026-12-03.** An account is illicit when it takes part in a
laundering transaction, and the stored label counts the whole record. The training accounts
therefore carried labels from after the split, with 3,841 illicit accounts instead of 41. The
labels and features of the test accounts also counted the tail after the nominal window. The
adapter now writes dated labels, and `baselines_amlworld.yaml` takes them as of the split for
training and as of the fence for testing. Rebuild the store with `uv run collusiongraph ingest
--dataset amlworld_hi_small`. Before the correction, the trees scored 0.0063 and 0.0062
against a base rate of 0.0103. The training labels explain this, because the trees fall to
0.0059 and 0.0057 against 0.0096 when only these labels are put back.

The same check covered the probes that train on Mendeley firms in the transfer study. They
read the stored labels, which count the whole history of a firm, and now take them as of 2013
(`train_label_policy: mendeley_as_of`). The two sets of labels agree on all 638 training
firms. A rerun of `cross_domain_multiseed.yaml` reproduces all of its 599 values.

`derived_numbers.yaml` also gained the item `mendeley_queue_ties`: the precision of the
procurement queue when ties are broken by the stored order (0.50 at 4, 0.33 at 18) against
the tie-aware value (0.40 at both). The item `bootstrap_holm` corrects the 24 p values of
`significance_elliptic_pp_multiseed.yaml` and `significance_elliptic_pp_search.yaml` (largest
adjusted p value 0.024).

## 4. Seeds & determinism (measured, not assumed)

- Every config that trains a model, samples, or clusters carries an explicit
  `seed:` or `seeds:`. The other six only read stored files or measure times.
  Multi-seed campaigns run seeds 0–4 and are resumable (completed seeds are
  never retrained).
- **Byte-reproducible cross-machine (verified):** XGBoost baselines; the LOCO
  country_5 R-GCN fold; the García LOMO matrix.
- **Frozen-encoder probes (checked in 2026-11):** with the
  stored encoder weights, procurement→financial reproduces exactly (0.1502),
  while financial→procurement gives 0.2843 against 0.2841 on master. The
  difference persists with identical weights and does not depend on the
  torch thread count, so it is CPU-level floating-point variation in the
  probe pipeline, not encoder retraining.
- **Torch GNN training is machine-class dependent:** measured GATv2 seed-0
  0.5492 (master class) vs 0.5318 (laptop-C), a ±0.02 machine-class
  variance. The revision laptop (Intel Core i5-11300H, 4 cores / 8
  threads, 16 GB, CPU only) reproduces master's GATv2 bit for bit: seed 0
  (test AUC-PR 0.5492089151328867, best epoch 121), and seeds 3
  and 4 as the rate-0 points of `label_noise_elliptic_pp_5seed.yaml`
  (identical test scores, maximum difference 0.0), while two other trainings
  ran in parallel. Re-scoring the five stored master checkpoints here
  (`normalisation_rescore_elliptic_pp.yaml`) reproduces every seed's
  validation and test AUC-PR exactly. The R-GCN on the wallets reproduced
  the stored master run as well, before the wallet graph was corrected (seed 0,
  292,102 wallets, AUC-PR 0.2472721036304367, best epoch 13). After the
  correction both configs ran on the revision laptop. Seed 0 of
  `gnn_elliptic_actor_rgcn_multiseed.yaml` equals `gnn_elliptic_actor_rgcn.yaml`
  in every test score (AUC-PR 0.14747001881714036, best epoch 14). The main machine
  is an Intel Core i7-1195G7 (4 cores / 8 threads, 16 GB). Both are 11th-generation Intel
  Core (Tiger Lake) parts, which is consistent with the bit-identical
  results. Its NVIDIA MX450 is not used: every published number is a CPU
  run, and GPU arithmetic would not match.
- **Repaired on 2026-12-03: the seed of DOMINANT.** The detector samples pairs
  without an edge from Python's own random generator, which the seed of a config
  did not reach, so two runs of one config differed slightly. It is seeded now. The
  fusions, the bootstrap against rank fusion, and the planted-motif studies were
  repeated. The largest change in a mean AUC-PR was 0.0005. The calibrated scores of
  seed 0, and with them the published queue and its explanations, did not change.
- **Repaired on 2026-12-03: ties in the recall of planted motifs.** It ordered tied
  nodes by their index. It now counts them as a random order, like every other
  measure at a budget.
- **Seed variance (±0.05) dominates machine variance (±0.02)** — the paper
  quotes multi-seed means with stds, never a best seed. Where a comparison
  crosses machines (the wce campaign), the ledger records the confound.

## 5. Protocol guarantees

- **Leakage suite.** `uv run pytest backend/tests -m leakage` checks the strict
  temporal splits, features and neighbor aggregates as of a date, rule thresholds
  that are fitted on the training period, the dated labels and the fence of
  AMLworld, the isolation of held-out countries and markets, and the first-seen dates
  of the OCDS adapter.
- **Other tests.** Frozen input statistics, ties in a ranking, the rules of the
  review queue, and the bootstrap have tests in the main suite.
- **When they run.** CI runs lint, types, both suites, and the frontend build on
  every push to `main` and on every pull request. A push to another branch does not
  start it, so run `uv run poe check` there before a push.
- **One YAML = one experiment.** No published number exists without a committed
  config. `test_repro_map_matches_configs` fails if this document and
  `configs/experiment/` disagree in either direction, and
  `test_supplement_names_only_existing_configs` checks the map that the supplement
  prints.

## 6. The article and its numbers

The article and its supplement are in `paper/ojcs/`; the README there explains how to
build them. Three checks guard the text:

```bash
uv run python scripts/audit/verify_numbers.py --strict   # every printed decimal number against its stored file
uv run python scripts/ojcs_crossrefs.py                  # references between article and supplement
uv run pytest backend/tests/unit/test_repo_hygiene.py    # named configs, generated reference lists
```

The first check needs the result files in `eval_outputs/`, which git does not carry.
Run the configs of Section 3 first. Earlier drafts of the article, in other formats,
are in the git history up to commit 6484e12.
