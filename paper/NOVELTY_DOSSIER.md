# NOVELTY DOSSIER: Ontology Studio

Prepared 2026-12-01 for an independent cross-model novelty reviewer. You are that reviewer. You have not seen any
other reviewer's verdict or score, on purpose. Judge from this dossier and from the draft itself.

## Your task

1. Read the draft (Vietnamese): `2-paper-nghien-cuu.md` in this same folder. Read all of it.
2. Read the candidate prior work below. You may search the web to check any entry or to look for work this list
   missed; if you do, give the URL you opened. Never cite a paper, arXiv ID, DOI or venue from memory without
   marking it `[UNVERIFIED]`.
3. Answer, in English:
   - Is this method novel? Judge the combination and the findings, not only each part.
   - What is the single closest prior work, and what is the delta in one sentence a reviewer could verify?
   - For each core claim C1-C7: novelty HIGH / MEDIUM / LOW with a one-sentence reason.
   - Score X/10 (anchor: 5/10 = clear neighbours but a defensible delta worth a pilot; 1-3 only when a named
     published paper already contains the result).
   - Recommendation: PROCEED / PROCEED WITH CAUTION / ABANDON.
   - What would a reviewer most likely cite against it?
   - One-sentence honest positioning.
   - Anything in the candidate list you believe is described wrongly, and anything you think is missing.
4. Do not edit any file. Reply with the report only.

## Proposed method

Ontology Studio. An LLM proposes ontology items (entity, attribute, relation, state, internal rule, legal rule)
from business documents and from database schema metadata (table and column names, types, keys, comments; no row
data). Each item must carry a verbatim quote. Code rejects the item when the quote is not found in the source by
normalised string matching (minimum 8 characters, whitespace and curly-quote normalisation); no LLM judge is used.
A human approves, edits or rejects each item; later proposal runs never overwrite an existing item id. Approved
items are frozen into immutable numbered versions. An AI agent reads only frozen versions through an MCP server
(tools: list sets, keyword search, view item with file/line/quote, relations of an item) and receives an explicit
"not in ontology version N" on a miss. Missed search keywords are logged and shown back to the human reviewer as a
gap list. The draft states four invariants (B1 quote exists, B2 human decisions preserved, B3 agent sees only
frozen versions, B4 no dangling relations) and points to the unit tests that hold each.

Empirical status: a pilot only, on a self-written ~9,000-character corpus. (i) 456 real proposals, 0 rejected by
the quote check. (ii) Fault injection, 40 items per class: string match rejects all fabricated-quote items and
all correct items whose quote was paraphrased, and rejects none of the items whose quote is real but whose
definition is wrong or belongs to another item; an LLM judge (large or small model) rejects all three fault
classes with 0-1 false rejects. (iii) Agent QA, 42 questions: BM25 RAG 30/32 correct, unreviewed ontology via MCP
29/32, both 10/10 correct refusals, MCP path costs more than twice as much. The human-reviewed condition was not
run. One observed failure: two documents state different deadlines; the ontology kept only one, marked "certain".

## Core claims

- C1. Deterministic verbatim-quote check (string match, not an LLM judge) as an admission gate for LLM-extracted
  ontology items.
- C2. Human per-item decisions persist across LLM re-runs (never overwrite), with immutable frozen versions.
- C3. MCP serving restricted to frozen, human-approved versions, with explicit abstention on a miss.
- C4. Agent search misses logged and fed back to the human curator as a gap list.
- C5. Ontology from schema metadata only (no row data), passed through the same quote check as documents.
- C6. The whole closed loop in one system.
- C7. The empirical questions: (a) string match vs LLM judge as the check; (b) agent QA over a curated ontology
  via MCP vs plain RAG, and what human review adds over an unreviewed ontology.

## Candidate prior work found in the literature search (2026-12-01)

Each entry was opened by the searcher unless marked `[UNVERIFIED]`. Most were read at abstract level only. The
descriptions are the searcher's reading; check any that matter to your verdict.

Already cited in the draft:

- RIGOR, Fathallah et al., arXiv 2506.01232 (accepted ISWC 2026): ontology from relational schema plus
  documentation, provenance, Judge-LLM; "minimal human intervention".
- GrOIL, Mridul et al., arXiv 2608.22135: ontology induction from documents, each term points to a source passage.
- AEVS, Yang et al., Computers 15(3):178, 2026: LLM-generated anchors with character positions; four deterministic
  matching strategies; unmatched triples go to an LLM verifier; no human; ablation F1 change -0.010 to +0.011.
- Yang, Min et al., CI '26 poster (2 pages): LLM proposes edits to an existing ontology; human accept / modify /
  reject; 119 decisions, 58.0% accepted, 10.1% modified, 31.9% rejected.
- EvoOntology, Chong et al., arXiv 2609.15779: ontology layer served to data agents as an MCP server; self-evolving;
  full text says it keeps a versioned ontology state with evidence nodes and accepts edits after automated paired
  validation, not human review.
- UniDataAgent, Duan et al., arXiv 2609.27257: versioned enterprise ontology with selected expert review; abstract
  reports 95.0% strict accuracy with ontology grounding vs 72.5% for document RAG.
- OntoKGen (arXiv 2412.00608), DRAGON-AI (arXiv 2312.10904), De Jure (arXiv 2604.02276), LLMs4SchemaDiscovery
  (ESWC 2025, arXiv 2504.00752), Talukder et al. (arXiv 2604.23090), ViLO (Vietnam J. Comp. Sci. 9(3), 2022),
  Vietnamese Legal Ontology (arXiv 2611.11426).

Not cited in the draft:

- Plant Memory, Akash Raj, arXiv 2610.19131: verified maintenance ontology for agents. Evidence per fact; review
  queue with verify / correct / reject and audit log; "Rebuilds preserve verification decisions for any fact whose
  extracted value is unchanged"; served to agents through an MCP server (13 tools); generates knowledge-gap
  questions. Lacks: quote check on LLM output (it is rule-first over SAP work orders), frozen versions ("Ontology
  changes are audited but not yet versioned or reversible"), verified-only serving (unverified facts are served
  with a label), gap list from agent misses.
- LMKG, Pappacoda and Torroni, AKBC 2026 (ACL Anthology 2026.akbc-1.23): every entity and triple carries an
  LLM-supplied evidence quote; a deterministic resolver locates it by exact, case-insensitive and
  whitespace-tolerant matching; a failed match leaves the span empty, an LLM "evidence refiner" removes items; no
  human. Also reports QA over extracted graphs worse than over full passages on HotpotQA.
- "Every Edge Needs a Quote", Duran et al., arXiv 2610.32781: every KG edge must be supported by a verbatim quote
  that is one contiguous span of normalised page text; "No model is asked whether a quote is on the page"; then a
  five-call LLM voting panel on nine criteria; no per-item human gate.
- ClimateKG, Acharya et al., arXiv 2610.32725 (DOI points to AACL 2026): evidence presence function, a triple is
  discarded unless its span is in the document; then an LLM validator; LLM-vs-human agreement kappa 0.640-0.700 on
  1,000 triples.
- Wesslund et al., arXiv 2602.11886: strict regex gives 65.2% apparent subject hallucination, regex plus LLM judge
  gives 1.6%; exact matching alone "substantially overestimates hallucination rates".
- "Verifiable by Construction", Zhang et al., ML4H 2026, arXiv 2609.15964: a model attached quotes to 98.0% of
  claims but only 37.1% were fully substantiated.
- Demand-Driven Context, Navakoti and Navakoti, arXiv 2603.14057: agent failure is the primary curation signal;
  a human fills gaps; typed entities in version-controlled markdown with PR review; no extraction from documents,
  no quote check, no MCP.
- CogMG, Zhou et al., arXiv 2406.17231: when the KG cannot answer, missing triples are logged and shown to
  administrators with the originating query; the LLM completes the gap from its own parameters first.
- Colrows (commercial product documentation, 2026): an "Agent semantic gap" inquiry opens when searches that found
  nothing for the same term occur in three agent runs; a curator adds the definition or dismisses it.
- NVIDIA Auto Ontology (GitHub README, 2026): semantic layer from enterprise metadata with value profiling; expert
  certification; read-only MCP tools including `check_answerable`. No documents, no quote gate, no versioning
  described.
- auto-ontology-mcp (GitHub, unaffiliated): draft / certified / deprecated term states; re-scans keep reviewed
  terms; MCP; samples rows.
- data-olympus (MCP server listing, pre-1.0): `abstain` search mode, pending queue before commit, git versioning;
  an engineering-decision knowledge base, not an LLM-extracted ontology.
- GROUND, Pillai, arXiv 2608.26157: governed semantic layer, "retries or abstains"; no MCP.
- ContextNest, Sulpovar et al., arXiv 2607.02116: approved, hash-chained, versioned context artifacts served by an
  MCP server with audit traces; documents, not ontology items.
- MOOSEDev, Adam, NeSy 2026 Industry, arXiv 2608.13662: ontology-grounded project memory via MCP with provenance
  and supersession; large wins over a vector baseline on supersession / completeness / negation questions, parity
  on relevance recall.
- AgentOnto, Pan et al., arXiv 2610.23317: ontology from databases, business documents and example tasks, folding
  in confirmed feedback.
- Large Ontology Models, Zhang and Zhu, arXiv 2602.00029: enterprise ontology from structured databases plus text.
- Open Ontologies, Rovai, arXiv 2605.09184: ontology tools via MCP; MCP tool access F1 0.717 vs raw OWL file 0.323.
- FAOS, Tuan and Sanyal, arXiv 2604.00555: ontology-coupled agents beat ungrounded ones; larger benefit in
  Vietnam-localised domains; hand-built ontology.
- KDAF, Lunyakin, arXiv 2608.20661: ontology-based retrieval statistically indistinguishable from BM25 in accuracy;
  the gain is citation traceability.
- Orzechowski et al., arXiv 2610.37809: a curated ontology used as a checker is barely better than random flags.
- Sequeda et al., arXiv 2311.07509: 16% to 54% accuracy with a knowledge graph over SQL.
- Rumiantsau and Fokeev, arXiv 2604.25149: a hand-written semantic-layer document adds 17-23 points.
- Warranted Extraction, Rosing, TDCommons 11564 (defensive disclosure, not peer reviewed): LLM as untrusted
  proposer, deterministic verifier to a verbatim span in a hash-pinned source.
- `[UNVERIFIED]` Echo-LLM (Dalal and McGinty, DOI 10.52825/ocp.v8i.3173): lexical verification plus NLI.
- `[UNVERIFIED]` Neural Maze blog post (Oct 2026): an `is_verbatim_quote` function with whitespace normalisation
  and a minimum-length threshold that drops the claim.

## Verdict limits (apply these verbatim)

```
=== NOVELTY VERDICT LIMITS (these bound how you judge, never how widely you search) ===
Search exhaustively; judge calibrated. Two failures waste months equally:
passing an idea a published paper already contains, and killing a viable idea
because the territory has neighbors.
1. Proximity is information, not a verdict. Someone working nearby goes in the
   report; it is not by itself a reason to reject.
2. ABANDON has exactly one qualification: a specific published paper already
   contains this result — name that paper. No named paper, no ABANDON.
3. Crowded-but-deltaed is PROCEED: state the delta in one sentence a reviewer
   could verify. Thin or contested delta is PROCEED WITH CAUTION — say what
   would make it carry, not why it should die. CAUTION is not a safe middle:
   if you cannot name the specific thing that makes the delta thin, the
   verdict is PROCEED.
4. Concurrent or competing work is not a veto. That is a race — report it and
   let the user decide whether to run it.
5. A direct attack on a central problem is legitimate novelty when nobody has
   executed it well. "This area is hot" does not mean "this area is taken."
6. This check is an early gate, never the last one — more triage, pilots, or
   external review still stand between any idea and a paper, whatever order
   this run uses. A wrongly passed idea dies cheaply at one of them; a wrongly
   killed idea is never seen again. When torn between two verdicts, choose the
   more permissive one.
Say plainly when an idea clears the check. Do not manufacture overlap.
```
