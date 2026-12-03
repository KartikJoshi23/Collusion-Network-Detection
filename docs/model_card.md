# Model Card — CollusionGraph Detection Stack

*Per Mitchell et al. (2019). Every number below is a measured result, recorded in
PROGRESS.md. Values are means ± standard deviations over five seeds unless stated.
Last updated 2026-12-03.*

## Model details

One shared stack, two thin domain adapters (§3.2): unified graph IR →
supervised GNN + unsupervised anomaly arm + transparent structural floor →
per-member isotonic calibration → weighted fusion → community roll-up →
fixed-budget alert queue → explanation bundle per alert.

| Component | Financial anchor (Elliptic++) | Procurement anchor (Mendeley EU) |
|---|---|---|
| Supervised head | GATv2 (direction-flag edge features, focal loss) | R-GCN (relation-typed award graph, focal) |
| Unsupervised arm | DOMINANT-style + GAE-style GCN autoencoders | same (structural-template attributes) |
| Floor | mean positive per-graph z-score over the §4.2 structural template | same |
| Fusion | isotonic-calibrated weighted mean (rank fusion kept only as a measured ablation) | same |
| Explainer | PGExplainer (adopted §7 step 27: PyG sanity 49/50, fidelity-insane 1/50) + motif matcher + FATF flags | motif matcher + OECD flags (mask-based explainers are GATv2-only — R12 limitation) |

Developed as an academic capstone (TRL 3–4 validated prototype). Not a
production system.

## Intended use

**Screening signal only — no determination of guilt.** The system ranks
already-public, anonymized graph entities for *investigative prioritization
at a fixed alert budget*. Out of scope: any per-person output, any automated
adverse action, any use as evidence. The caveat is hard-coded into the API,
every explanation bundle, the UI footer, and the Copilot's release guard.

## Metrics & evaluation protocol

Precision@k / Recall@k / FPR@k at operational budgets, AUC-PR against the
prevalence baseline, alert-level queue metrics under an explicit alert unit
(hit rule + Jaccard-NMS dedup + size cap). Strict-inductive temporal splits,
as-of feature discipline, LOCO/LOMO entity isolation; leakage tests run in CI
(§9.1). Multi-seed (≥5) with paired-bootstrap significance for headline
comparisons.

## Results

Values are those of the article in `paper/ojcs/`. Each comes from the config that
`docs/reproducibility.md` names.

* **Elliptic++ transactions (test steps 35–49, prevalence 0.065).** GATv2 with
  focal loss reaches **0.4729 ± 0.0525** AUC-PR. Seed 0 is the best of the five
  with 0.5492, so tables quote the mean. Its P@100 is 0.812 ± 0.238 and varies
  strongly with the seed. **Boosted trees with graph features (B3) score
  0.8123 ± 0.0012**, far above the GNN, as GADBench found. The
  differences per seed pair run from −0.264 to −0.391 with every p at the floor of
  0.001 (seed-0 paired bootstrap: Δ −0.264, 95% CI [−0.288, −0.238]). On scores
  averaged over the seeds, Δ is −0.301 [−0.324, −0.276]. Nearly the whole gap lies
  in steps 35–42 (0.926 against 0.574). After the market closure at step 43, both
  models fall close to the base rate (0.057 and 0.039 against 0.025).
* **Tuning.** Over 24 random configurations, the best GNN on test data reaches
  0.589. The configurations that validation data select reach 0.5372 ± 0.0348
  (GATv2) and 0.4227 ± 0.0365 (GraphSAGE).
* **Elliptic++ wallets (prevalence 0.053).** B3 reaches 0.6199 ± 0.0218 and B2
  0.5004 ± 0.0141, against 0.1614 ± 0.0190 for the R-GCN. None of the first 50
  groups in the queue of the R-GCN is a hit on any seed. *Correction of 3 December
  2026:* earlier versions of this card quoted 0.3400 ± 0.0632 for the R-GCN and a
  node P@100 of 0.98 to 1.00. Those runs used published totals that cover the test
  period for 2% of the training wallets. With these totals, the R-GCN of today reaches
  0.3458 ± 0.0366 and B3 0.6876 ± 0.0043, so the totals were worth 0.18 and 0.07.
* **Fusion.** The calibrated fusion reaches 0.4439 ± 0.0497 and stays below its
  strongest member. Rank fusion collapses to 0.0513 ± 0.0019 (seed-0 paired
  bootstrap: Δ +0.471, 95% CI [0.441, 0.500]; on seed averages Δ +0.444 [0.414, 0.475]). Scores must
  therefore be calibrated before they are fused. The unsupervised members score
  below the base rate on Elliptic++ and cost the fusion 0.029 AUC-PR. A fusion
  of GATv2 and B3 does not help either (0.7760 ± 0.0014 against 0.8012 ± 0.0034
  for B3 trained on steps 1–29).
* **Mendeley EU firms (within the case-control sample, prevalence 0.358).** The
  R-GCN scores **0.2808 ± 0.0087 and stays below the prevalence on every seed.**
  The cause is a reversal over time. Training firms are 87–89% cartel-linked
  against 36% in the test period, and the structural features rank licit firms
  higher before 2011 and cartel firms higher in the test period. The best tree uses
  the publisher's own screens and reaches **0.4547 ± 0.0081**. A linear probe on the
  award screens reaches 0.4752.
* **Review queues.** The 254 groups of the transaction queue reach P@50
  0.34 ± 0.03, and the first 50 cover 8.7% of the confirmed illicit transactions.
  The 223 groups of the procurement queue reach 0.40 ± 0.00 at a budget of 18,
  where a random order gives 0.39, because 129 or 130 of them share one calibrated
  score. All values treat ties as a random order. At seed 0,
  suppression of near-duplicates changes neither queue, and a stricter hit rule lowers
  precision by 0.02 to 0.03.
* **How groups are formed limits the queue.** At the published Leiden resolution of
  1, groups of more than 100 members leave the queue, and they hold 89% of the
  confirmed illicit test transactions. A queue from the scores of B3 reaches only
  0.41 ± 0.02 at 50 for this reason. Finer groups raise it to 0.83 ± 0.03 at a
  resolution of 20 (`queue_resolution_elliptic_pp.yaml`). The published setting
  precedes this analysis and remains the default of the system.
* **Transfer between markets.** On García, leave-one-market-out evaluation gives a
  pooled lift of 1.36 ± 0.15, and the 95% interval of every market lies above 1. On
  Mendeley, leave-one-country-out evaluation gives 0.93 ± 0.02. Its largest country
  sits at 0.90 [0.87, 0.94].
* **Transfer between the two crimes.** There is none. A probe on an encoder trained
  on procurement data reaches 0.1223 ± 0.0224 on Elliptic++, and one on an untrained
  encoder of the same shape 0.1480 ± 0.0190. In the other direction the values are
  0.2844 ± 0.0120 and 0.2936 ± 0.0115, both below the prevalence of 0.358. With up to
  250 target labels, the trained encoder ranks below the target's own structural
  template. Earlier versions of this card reported a weak transfer from one seed
  without the untrained control.
* **Planted motifs (OCDS Georgia, 163,327 nodes).** Detectors that read only the
  structure find coordinated clusters among the 2,000 highest-scoring nodes (recall
  0.92 ± 0.19 for the rank fusion) and common control less well (0.59 ± 0.02 for
  DOMINANT). Motifs that change only who wins stay nearly invisible, with a recall of
  at most 0.20 for market partition, bid rotation, and cover bidding.

## Ablations (component grid, §7 step 32)

Reverse edges are the strongest single component of GATv2 (−0.19 without them at
seed 0). The unsupervised members cost the fusion 0.029. Focal loss against weighted
cross-entropy is a second-order choice on GATv2 (0.4729 ± 0.0525 against
0.4388 ± 0.0505, within the seed noise). The publisher's screens help B2 by 0.070 over
five seeds and harm B3. Context fusion and the line-graph channel lower the score and
were not adopted.

## Known limitations

1. **Validation data do not show the shift over time.** Validation AUC-PR lies between
   0.93 and 0.95 on every seed while test AUC-PR ranges from 0.42 to 0.55. With 10% of
   the training labels flipped, test AUC-PR *rises* to 0.5646 ± 0.0456 while validation
   on the original labels falls from 0.9380 to 0.9060. Tenfold weight decay does the
   same (0.5403 ± 0.0286; validation 0.8996). Both gains lie in steps 35–42. Dropout,
   label smoothing, and earlier stopping do not show this, and a later validation
   window (steps 32–34) leaves the test value at 0.4772 ± 0.0468. Selection rules that
   allow for such a shift are future work.
2. The variance over seeds (±0.05) exceeds the variance between classes of machine
   (±0.02). Tables therefore quote means over five seeds.
3. The features of Elliptic are anonymized, so evidence there is structural or
   temporal. Evidence with amounts needs AMLworld or procurement data.
4. The prevalences of Mendeley are artifacts of a case-control sample. Only the lift
   compares folds.
5. PGExplainer passes the library check on 49 of the first 50 alerts and a stricter
   test on 25. The study with practitioners (§10.3) has not been run. Its instrument
   and packets are released, and the article lists the missing study as a limitation.
   The R-GCN carries no mask-based explanation (R12).
6. The transaction queue can reach 11% of the confirmed illicit transactions at its
   published setting, the wallet queue 3%, and the procurement queue 25%, whatever the
   ranking. The size limit on groups and the Leiden resolution decide this.

## Ethics

See `docs/ethics_and_scope.md`. The project uses public or anonymized research data
only and no UAE institutional or personal data. Every output carries the screening
caveat. The design takes the AI Act's duties on logging, transparency toward deployers,
and human oversight as a standard; this is not a claim of compliance.
