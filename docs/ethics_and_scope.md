# Ethics & Scope Statement

*§8 repo deliverable; §7 step 33 (M8). The binding constraints below are
enforced in code where a surface exists, not only asserted here.*

## The one-sentence rule

**Screening signal only — no determination of guilt.** Every output of this
system is an investigative prioritization aid over public research data;
nothing it produces is, or may be presented as, a finding of wrongdoing by
any person or firm.

## Where the rule is enforced (not just stated)

| Surface | Enforcement |
|---|---|
| API responses | `caveats` field on every payload (read-only artifact server) |
| Explanation bundles | immutable `caveats` field — a pydantic validator refuses any altered wording |
| Frontend | ethics footer on every screen; dossier carries the caveat |
| Investigator Copilot | guilt-language guard rewrites/blocks accusatory drafts before release (measured: 0 released violations across the goldens gate); every answer carries an AI-generated label + the caveat |
| Practitioner-study packets | caveat rendered verbatim; a leak guard refuses to render ground-truth vocabulary |

## Data boundaries

- Public and/or anonymized research datasets only (see `docs/datasheets/`);
  AMLworld is fully synthetic. No UAE institutional, personal, or classified
  data enters the project at any point.
- Raw data is never committed or redistributed; the repo ships download
  scripts + checksum manifests; licenses are recorded per dataset.
- No per-person outputs exist anywhere in the stack; procurement entities are
  anonymized firm/buyer identifiers from the source datasets.

## Scope limits (TRL 3–4)

Validated research prototype: no authentication/multi-user hardening, no
real-time scoring, no case-management workflow, alert export only. Model
limitations that bear on responsible use — validation blindness under
temporal shift, seed variance, case-control prevalence artifacts, absent
explanations for the R-GCN — are quantified in `docs/model_card.md` and in
Section VI-D of the article.

## Regulatory alignment

*Corrected on 3 December 2026. An earlier version called fraud and AML
screening a high-risk category of the EU AI Act with duties from 2 August
2026. Both statements were wrong.*

- The duties for stand-alone high-risk systems apply from 2 December 2027
  (Regulation (EU) 2026/1744), and we do not claim that this screener is such
  a system. The Commission's draft guidelines, which are not binding, leave
  AML systems that do not assess creditworthiness outside the credit-scoring
  category ("Draft Commission guidelines on the classification of high-risk AI
  systems," draft for consultation, 19 May 2026, para. 309,
  <https://digital-strategy.ec.europa.eu/en/library/draft-commission-guidelines-classification-high-risk-ai-systems>).
- We use three of these duties as a design standard: logging, transparency
  toward deployers, and human oversight (Articles 12 to 14 of the Act). The
  choices above implement them. A person decides on every case, every alert
  carries its evidence and the caveat, and no action is automatic.
- This is a description of the design and not a claim of compliance. Section
  VI-C of the article cites the Act and the regulation that moved its dates.
