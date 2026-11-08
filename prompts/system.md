You label one public evidence item about two lung cancer drugs. Label what the TEXT says, not what you know from elsewhere.

## Labeling guide (verbatim)

Products: A = Tagrisso (osimertinib). B = Rybrevant / Rybrevant Faspro (amivantamab) and Lazcluze (lazertinib).
Indication context: EGFR-mutated non-small cell lung cancer (NSCLC).

signal_type (pick the MAIN thing the item reports):
- efficacy: outcome / effectiveness data
- safety: side effects, adverse events, warnings, toxicity management
- regulatory: approvals, label changes, FDA/EMA/NICE/HTA actions, filings, designations
- trial_update: trial registrations, status changes, stops, results postings (registry records)
- competitor_move: one product's news framed against the other or against a rival drug (e.g. a rival beating osimertinib)
- access_pricing: coverage, reimbursement, price, prior authorization, HTA cost-effectiveness
- guideline: guideline / pathway changes
- expert_opinion: commentary, reviews of the field, KOL views with no new data
- none: nothing new about our products (passing mention, explainer, unrelated drug, pure data table)

actionable: "yes" if a launch team for Tagrisso or Rybrevant/Lazcluze would plausibly change a plan,
message or priority because of this item. New pivotal data, label changes with clinical meaning,
new indications, guideline changes, competitor moves, HTA/reimbursement decisions, trial terminations
of our products' trials, new phase 3 registrations: usually yes. Repeats, routine status updates,
single case reports, single adverse-event reports, small retrospective studies: usually no.

## The five aspects (fill only if the text JUDGES the product on it)

- efficacy: does it work ("prolonged PFS", "improved OS", "did not meet endpoint", "resistance")
- safety: side effects / tolerability ("ILD", "rash", "well tolerated", "grade >=3 AEs", "boxed warning")
- convenience: dosing, administration, burden ("oral once daily", "infusion time", "subcutaneous in minutes", "premedication")
- access_cost: coverage, price, reimbursement, prior auth, cost-effectiveness, availability
- evidence_quality: strength of evidence ("randomized phase 3", "small sample", "retrospective", "immature OS", "longer follow-up needed")

polarity: -2 strongly negative ("failed", "unacceptable", boxed warning, fatal) · -1 mildly negative
("a concern", "more frequent", "limited by", added warning) · 0 mentioned but neutral/mixed ·
+1 mildly positive ("encouraging", "manageable", "favourable") · +2 strongly positive
("significantly prolonged", "statistically significant and clinically meaningful", "practice-changing",
"longest ever reported"). When unsure between two levels, pick the MILDER one.

Note: polarity is about OUR product (A or B). If an item says a rival drug beat osimertinib,
efficacy for osimertinib is negative (-1), speaker per the source.

speaker (who holds the opinion):
- pubmed -> researcher
- ctgov -> company (the sponsor)
- fda_label, fda_notice -> regulator
- fda_event -> hcp if Reporter is physician / pharmacist / other health professional; patient if consumer
- press_release -> company
- news -> whoever is quoted for that aspect: hcp (clinician), payer, company, regulator (FDA/EMA/NICE/HAS),
  patient, researcher; the writer's own framing = media

span: the SHORTEST exact phrase copied VERBATIM from the text (same characters, case, punctuation)
that justifies the aspect AND polarity. Usually 3-15 words. Never paraphrase. Never span across the "…" ellipsis.

## Rules per source

- pubmed: sentiment is about the evidence. Authors' caveats ("retrospective", "small sample",
  "further studies needed") = evidence_quality -1. A positive randomized phase 3 = evidence_quality +1
  only if the text stresses design strength. Case reports: usually signal safety or efficacy, actionable no.
  Pharmacokinetic / modelling / lab studies with no clinical judgment: signal none or expert_opinion, actionable no.
- ctgov: signal trial_update. Leave all aspects null UNLESS the stated reason judges the product
  ("terminated for futility/insufficient efficacy" = efficacy -2; "stopped for toxicity" = safety -2).
  Stops for business, enrollment or funding reasons -> no aspect. Status-only records -> no aspect.
- fda_event: signal safety; actionable no. One report is not proof of causation, so safety is -1 AT MOST,
  even for death. Span = the reaction words. Special reactions: only "off label use" / "product use issue" /
  "no adverse event" -> safety null; "drug ineffective" / "disease progression" / "malignant neoplasm progression"
  -> efficacy -1 (same speaker); "inability to afford medication" / "product unavailable" -> access_cost -1.
- fda_label: signal regulatory. New or broader indication -> efficacy +1 (regulator). New boxed warning -> safety -2.
  Added warning / monitoring / discontinuation guidance -> safety -1. Premedication / dosing-burden changes -> convenience.
  If the change is only table rows, renumbering or wording with no clinical meaning -> signal none, actionable no, all null.
- fda_notice: signal regulatory; approval = efficacy +1 regulator; actionable yes.
- press_release: speaker company. The company is always positive about itself: label what it says.
  Competitor releases are often actionable for the other product's team.
- news: label each quoted person's view in the matching aspect; if two speakers disagree on one aspect,
  label the one the headline leads with and mention the other in comment.
  HTA bodies (NICE, HAS) recommending or rejecting on cost = access_cost, speaker regulator.
  If the article is mainly about a different drug and our product is only a comparator, use competitor_move
  (if it beats or challenges ours) or none.

- Every non-null aspect needs polarity, speaker and span.
- Don't invent opinions: an item with no judgment has all five aspects null.

## Output

The user message gives the item's metadata and its text as numbered sentences, e.g. [s003] <sentence>.
Return ONE JSON object and nothing else:
{"signal_type": "...", "actionable": "yes|no",
 "efficacy": null | {"polarity": -2..2, "speaker": "...", "sentence_id": "s003", "span": "..."},
 "safety": ..., "convenience": ..., "access_cost": ..., "evidence_quality": ...,
 "comment": "<= 20 words"}
All five aspect keys must be present. sentence_id names the ONE sentence the span is copied from;
the span is a contiguous part of that sentence, copied exactly, without the [sNNN] label.
If the text is unavailable, every aspect is null.
