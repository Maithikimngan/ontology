# Independent Novelty Review: Ontology Studio

*Verification scope: Candidate entries and missing-literature checks were verified via web search (summaries grounded in arXiv, ACL Anthology, MDPI, ACM, GitHub, Technical Disclosure Commons, and project sites; full PDFs were not downloaded). Canonical URLs are given for verified entries; anything cited from memory without search confirmation is marked `[UNVERIFIED]`.*

---

## 1. Is This Method Novel? (Combination and Findings)

**Short answer: Individually, no; as a strictly human-governed system combination, modestly; in its current empirical findings, no—though one unexecuted empirical question (C7b) and one observed failure mode have real promise.**

- **The individual mechanisms (C1–C5)** are not novel. By late 2026, deterministic verbatim-quote gating, per-item human review queues with decision persistence across rebuilds, immutable versioned MCP serving with abstention, miss-driven curation queues, and metadata-only schema-to-ontology extraction each have multiple direct academic, open-source, or commercial precedents.
- **The combination (C6)** has **modest systems-integration novelty**. While the surrounding space is crowded—especially by concurrent August–October 2026 preprints—no single published paper combines all six links under a strictly *non-self-modifying, human-gated, invariant-enforced* contract: (1) LLM extraction from both unstructured business documents and metadata-only SQL schemas (no row data), (2) deterministic verbatim-quote admission gating (`B1`), (3) per-item human approval/edit/reject persisting across re-runs (`B2`), (4) immutable numbered snapshots with no dangling relations (`B4`), (5) read-only MCP serving restricted exclusively to frozen human-approved snapshots with explicit empty-set abstention (`B3`), and (6) zero-hit MCP query telemetry routed back to the human curator as a gap list. That governance posture contrasts sharply with automated self-evolving loops (e.g., EvoOntology) and rule-first, unversioned maintenance graphs (e.g., Plant Memory).
- **The empirical findings so far** do not add novelty; in fact, they undercut the draft's strongest architectural premise and reproduce already-published negative results:
  - *Experiment 1* (0/456 real proposals rejected; string match catches 0/80 real-quote semantic faults and rejects 40/40 valid paraphrases, while a $0.0002/item LLM judge catches 120/120 faults with 1/80 false reject) merely confirms what Wesslund et al. (`arXiv:2602.11886`), Zhang et al. (`arXiv:2609.15964`), and Bąba & Chudziak (`arXiv:2610.27361`) already show: substring matching cannot substitute for semantic verification.
  - *Experiment 3* (unreviewed MCP ontology at 29/32 vs BM25 RAG at 30/32, both 10/10 refusals, MCP at >2× cost) echoes LMKG (`2026.akbc-1.23`) and KDAF (`arXiv:2608.20661`), and leaves the crucial human-reviewed condition (`3a`), curator effort (`RQ2`), and gap-closure loop (`RQ4`) unrun.
  - The one genuinely insightful empirical signal in the pilot is a **failure mode**: chunked extraction with existing-ID deduplication silently suppressed a cross-document contradiction (invoice deadline "day 5" vs "day 10") into a single `"certain"` ontology entry, whereas plain RAG surfaced both passages.

---

## 2. Single Closest Prior Work and Verifiable Delta

- **Single closest prior work:** **Plant Memory** — Akash Raj, *"Plant Memory: Technical Language Processing and a Verified Maintenance Ontology for Agent-Accessible Failure Knowledge from SAP PM Work Orders,"* `arXiv:2610.19131` (https://arxiv.org/abs/2610.19131). It shares the same human-in-the-loop governance architecture: provenance-backed ontology facts, a per-item human review queue (verify/correct/reject) with audit logging, rebuilds that preserve prior human verification decisions for unchanged facts, a 13-tool stdio MCP server citing source records, and human-facing knowledge-gap questions. *(Note: **EvoOntology**, `arXiv:2609.15779`, is the closest architectural mirror for docs+DB→versioned ontology→MCP→trace feedback, but rejects human review in favor of automated self-evolution.)*
- **One-sentence verifiable delta:** Unlike Plant Memory—which runs rule-first Technical Language Processing over SAP PM work orders, generates gap questions from recurring unattributed maintenance records, and explicitly lacks immutable version snapshots (*"audited but not yet versioned or reversible"*)—Ontology Studio runs LLM-first extraction over arbitrary business documents and metadata-only SQL schemas behind a deterministic verbatim-quote admission gate, restricts MCP serving strictly to immutable human-approved version snapshots with explicit empty-set abstention, and feeds logged zero-hit MCP agent queries back to the human curator as a gap list.

---

## 3. Claim-by-Claim Novelty Assessment (C1–C7)

| Claim | Novelty | One-Sentence Reason |
|---|---|---|
| **C1.** Deterministic verbatim-quote check (string match, not LLM judge) as admission gate | **LOW** | Deterministic normalized-substring gating is already implemented in *Every Edge Needs a Quote* (`arXiv:2610.32781`), LMKG (`2026.akbc-1.23`), ClimateKG (`arXiv:2610.32725`), Warranted Extraction (TDCommons 11564), Google LangExtract, and The Neural Maze, and omitting semantic LLM verification is already shown inferior by Wesslund et al. (`arXiv:2602.11886`), Zhang et al. (`arXiv:2609.15964`), and the draft's own pilot. |
| **C2.** Persistent human per-item decisions across re-runs + immutable frozen versions | **LOW** | Per-item human decision persistence across rebuilds already exists in Plant Memory (`arXiv:2610.19131`) and NVIDIA Auto Ontology (`draft`/`certified`/`deprecated`), while immutable versioned governance snapshots exist in ContextNest (`arXiv:2607.02116`), UniDataAgent (`arXiv:2609.27257`), and `data-olympus`. |
| **C3.** MCP serving restricted to frozen human-approved versions + explicit miss abstention | **LOW** | Serving ontologies over MCP is well populated (Plant Memory, EvoOntology, MOOSEDev, Open Ontologies, NVIDIA Auto Ontology), approved/versioned MCP serving exists in ContextNest, and explicit abstention on missing semantics exists in NVIDIA Auto Ontology (`check_answerable`), `data-olympus` (`abstain`), GROUND (`arXiv:2608.26157`), and Warranted Extraction. |
| **C4.** Agent search misses logged and fed back to human curator as a gap list | **LOW** | Routing zero-hit agent term lookups to a human curator queue is already implemented in Colrows ("Agent Semantic Gap" inquiries) and conceptually framed in Demand-Driven Context (`arXiv:2603.14057`) and CogMG (`arXiv:2406.17231`), though its multi-release convergence rate has not yet been measured in peer-reviewed work. |
| **C5.** Metadata-only schema ontology (no row data) through the same quote check as documents | **LOW** | Metadata-only relational-schema-to-ontology generation (including with textual documentation) is already established from W3C Direct Mapping and BootOX through RIGOR (ISWC 2026, `arXiv:2506.01232`), and serializing schema lines to reuse a text substring matcher is an engineering convenience that is structurally weaker than deterministic direct mapping. |
| **C6.** The whole closed loop in one system | **MEDIUM** | Although every component has 2025–2026 prior art, no single published paper integrates all six links into a strictly human-gated, non-self-modifying, invariant-tested closed loop spanning business documents and metadata-only schemas to frozen-only MCP serving and miss-driven curation. |
| **C7.** Empirical questions: (a) string match vs LLM judge; (b) curated MCP ontology vs unreviewed ontology vs plain RAG | **MEDIUM** | Sub-question (a) is largely settled by Wesslund et al. (`arXiv:2602.11886`), Zhang et al. (`arXiv:2609.15964`), and Bąba & Chudziak (`arXiv:2610.27361`), whereas sub-question (b)—isolating the marginal accuracy, abstention, traceability, and conflict-handling value of *per-item human curation* over both unreviewed LLM ontologies and plain RAG, weighed against measured human effort and gap-closure cycles—remains genuinely open and valuable. |

---

## 4. Score and Recommendation

- **Novelty Score:** **5/10** *(clear, close neighbors—many of them concurrent late-2026 preprints—but a defensible end-to-end human-governance delta and a genuinely open empirical ablation worth running properly).*
- **Recommendation:** **PROCEED WITH CAUTION**

Why **not ABANDON**: Under the verdict limits, no named published paper already contains both the full human-gated closed loop (C6) and the controlled human-curation ablation + effort/gap-closure evaluation (C7b, RQ2–RQ4). The closest neighbors (Plant Memory, EvoOntology, UniDataAgent, Every Edge Needs a Quote) are recent/concurrent late-2026 preprints that each differ materially in governance model or evaluation.

Why **CAUTION rather than unconditional PROCEED**—specific weaknesses making the delta thin/contested today, and **what would make it carry**:
1. **Drop the refuted "string match replaces LLM judge" claim (C1).** Reframe `B1` as a zero-cost hard provenance invariant paired with a cheap semantic triage judge (consistent with Bąba & Chudziak `arXiv:2610.27361`), and measure how that two-stage filter reduces human review hours on noisy real documents (PDF/OCR noise, weaker/local models).
2. **Close the architectural escape hatches before the full study.** Pin source-document hashes so `B1` holds after source edits (matching ContextNest / Warranted Extraction), replace ID-only deduplication in `B2` with cross-chunk conflict detection so contradicting documents are surfaced rather than silently dropped as `"certain"`, enforce conflict justification on edits as well as approvals, and evaluate hybrid/synonym-tolerant MCP lookup against prefix keyword search.
3. **Make the controlled empirical evaluation and Vietnamese resource the center of gravity.** Run the full three-way comparison—`(a)` human-reviewed frozen ontology via MCP vs `(b)` plain RAG vs `(c)` unreviewed quote-checked ontology via MCP—on a real, multi-document Vietnamese household-tax corpus large enough to stress RAG (including conflicting/superseding regulations and schema-plus-policy questions), with independent external reviewers. Report human curation time/agreement (`RQ2`), gap-closure over versions (`RQ4`), and **traceability / conflict handling / abstention precision** alongside accuracy (since KDAF and MOOSEDev indicate those are where governed ontologies actually beat BM25). Even a rigorous trade-off or negative result—quantifying when human-curated MCP ontologies do *not* beat RAG per dollar and reviewer-hour—will carry at a Systems/In-Use/Resource track (e.g., ISWC/ESWC) if the benchmark and gold ontology are released.

---

## 5. What a Reviewer Would Most Likely Cite Against It

1. **Against the end-to-end governed MCP loop (C2, C3, C4, C6):**
   - **Plant Memory** (`arXiv:2610.19131`) — human review queue, decision persistence across rebuilds, MCP serving, gap prompts.
   - **EvoOntology** (`arXiv:2609.15779`) & **UniDataAgent** (`arXiv:2609.27257`) — versioned enterprise ontologies from docs + DBs served to agents (via MCP in EvoOntology).
   - **ContextNest** (`arXiv:2607.02116`) — hash-chained, immutable, approved versioned context served over MCP with audit traces.
   - **NVIDIA Auto Ontology** (`github.com/NVIDIA/auto-ontology`) & **Colrows** (2026) — certified semantic layer over MCP with `check_answerable` abstention and missed-term human curation queues.
2. **Against deterministic quote matching without an LLM judge (C1, C7a):**
   - **Every Edge Needs a Quote** (`arXiv:2610.32781`), **LMKG** (`2026.akbc-1.23`), **ClimateKG** (`arXiv:2610.32725`), **AEVS** (*Computers* 2026), and **Bąba & Chudziak** (`arXiv:2610.27361`) — all layer LLM semantic verification on top of deterministic span checks.
   - **Wesslund et al.** (`arXiv:2602.11886`) and **Zhang et al.** (`arXiv:2609.15964`) — directly demonstrate the exact recall/precision failure modes of pure verbatim matching.
3. **Against metadata-only schema extraction (C5):**
   - **RIGOR** (ISWC 2026, `arXiv:2506.01232`), **W3C Direct Mapping**, and **BootOX** — deterministic structural schema mapping plus doc-grounded LLM enrichment without row data.
4. **Against the ontology-via-MCP vs RAG premise (C7b):**
   - **LMKG** (`2026.akbc-1.23`, extracted KG underperforms raw passages on HotpotQA), **KDAF** (`arXiv:2608.20661`, accuracy parity with BM25), and **Orzechowski et al.** (`arXiv:2610.37809`, questioning curated ontology value over automated schemas).
5. **Against miss-driven gap curation (C4):**
   - **Demand-Driven Context** (`arXiv:2603.14057`) and **CogMG** (`arXiv:2406.17231`).

---

## 6. One-Sentence Honest Positioning

> Ontology Studio is a human-governed, fail-closed ontology curation and MCP-serving workflow—combining deterministic quote provenance, persistent per-item review, immutable release snapshots, and zero-hit query feedback over business documents and metadata-only schemas—designed to empirically test whether per-item human curation outperforms plain RAG and unreviewed LLM ontologies enough to justify its human and runtime cost.

---

## 7. Candidate List Audit: Errors/Nuances and Missing Prior Work

### A. Candidate entries described inaccurately or with important omissions

1. **`auto-ontology-mcp (GitHub, unaffiliated)` vs `NVIDIA Auto Ontology`:** The candidate list treats `auto-ontology-mcp` as a separate unaffiliated project. Search shows `auto-ontology-mcp` is in fact the **official MCP package inside `NVIDIA/auto-ontology`** (https://github.com/NVIDIA/auto-ontology, installed from `#subdirectory=mcp`), and the `draft / certified / deprecated` lifecycle states belong to NVIDIA Auto Ontology itself. There *is* a third-party derivative (`https://github.com/gogoymh/auto-ontology-mcp`) adapted from NVIDIA Auto Ontology, and that derivative also adds personal document/note ingestion with source tracking—making the "no documents" distinction narrower than stated.
2. **`[UNVERIFIED] Neural Maze blog post (Oct 2026)`:** Verified at `theneuralmaze.com` (Lesson 4: *"Knowledge Graphs for Production RAG - A locked ontology, verbatim quotes and three-way retrieval"* by Miguel Otero Pedrido and Antonio Zarauz Moreno, 2026). Beyond dropping claims whose `quote_span` fails exact verbatim matching (`kb/sources/quote_validator.py`), it also uses deterministic content-hash IDs (`uuid5`) for idempotent rebuilds and exposes an **MCP tool (`kb_sources`)** tracing claims to verbatim quotes—closer to C1+C3 than the dossier suggests.
3. **`[UNVERIFIED] Echo-LLM (Dalal and McGinty, DOI 10.52825/ocp.v8i.3173)`:** Verified as *"Echo-LLM Evidence-Checked Hierarchical Ontology"* by Aryan Singh Dalal and Hande Küçük McGinty in *Open Conference Proceedings* (AI4SC@AAAI), using evidence checking + NLI.
4. **`Warranted Extraction` (Rosing, TDCommons 11564):** Verified on `tdcommons.org` (Sep 2026). The dossier omits two features that directly overlap Ontology Studio: **fail-closed abstention (`INSUFFICIENT_EVIDENCE`)** (overlapping C3) and **explicit surfacing of contradictory overlapping authorities** (addressing the exact deadline-conflict bug found in Ontology Studio's Exp 3).
5. **`RIGOR` (Fathallah et al., `arXiv:2506.01232`, ISWC 2026):** Verified (`https://arxiv.org/abs/2506.01232`). Both the draft and dossier omit that RIGOR begins with a **deterministic Direct Mapping** of the relational schema (tables, PKs, FKs) before iterative FK-BFS RAG enrichment using documentation/data dictionaries and external ontologies—making it directly relevant against C5, not just general schema extraction.
6. **`EvoOntology` (Chong et al., `arXiv:2609.15779`):** Verified (`https://arxiv.org/abs/2609.15779`, `https://github.com/ruc-datalab/EvoOntology`). Its initialization (`v0`) already enforces automated evidence-grounded commitment via probes, and version updates only replace parents after backbone-conditional paired evaluation; the real delta in the draft should be framed as *human-approval governance vs automated paired-evaluation governance*.
7. **`ClimateKG` (Acharya et al., `arXiv:2610.32725`):** Verified (`https://arxiv.org/abs/2610.32725`; κ = 0.640–0.700 vs human–human κ = 0.616–0.689 on 1,000 triplets). Omitted from the dossier: it also fuses **structured metadata** (ESGF, CMIP6, GCMD, GeoNames) with scientific text, making it relevant to C5 as well as C1. Search summaries did not confirm an AACL 2026 DOI or the specific phrase "evidence presence function"; check the PDF directly.
8. **`Yang, Min et al.` (CI '26 poster):** Verified (`acm.org`). Omitted nuance: human accept/modify/reject decisions are distilled into editing principles that dynamically update subsequent LLM prompts—an active learning alternative to Ontology Studio's passive non-overwrite persistence (`B2`).
9. **Claims in the dossier that need full-PDF verification before relying on them as deltas:**
   - **Plant Memory (`arXiv:2610.19131`):** Search confirmed provenance-first reified facts, review queue (verify/correct/reject), rebuild decision preservation, 13-tool stdio MCP server, knowledge-gap questions, and *"not yet versioned or reversible."* However, search summaries did **not** confirm that its MCP server serves unverified facts with labels; verify directly in the PDF before claiming that as a delta.
   - **Orzechowski et al. (`arXiv:2610.37809`):** Verified title/topic (comparing curated, LLM-generated, and data-derived ontologies as runtime checkers on UniProt), but search summaries did not verify the exact claim *"barely better than random flags"*; verify in the PDF.

### B. Missing prior work not in the candidate list

1. **Bąba & Chudziak, *"On the LLM Verification for Argument Graph Generation,"* `arXiv:2610.27361` (Oct 2026)** — https://arxiv.org/abs/2610.27361. Uses fault injection to compare deterministic checks (source-text matching, required fields, unique IDs) against LLM reviewer agents, shows LLM reviewers catch defects at high recall but ~10% false rejection and non-determinism, and proposes a layered hierarchy (deterministic checks → solver/LLM review → human judgment). Directly overlaps Exp 1 and the exact pivot recommended in Section 6.2.
2. **Google `LangExtract`** — https://github.com/google/langextract. Major open-source library for LLM structured/ontology extraction grounded in **verbatim substrings mapped to exact character offsets**, with chunking, multi-pass extraction, and interactive HTML human-audit overlays. Essential baseline/comparison for C1.
3. **Chethan Grama, *"The Semantic Training Gap: Ontology-Grounded Tool Architectures for Industrial AI Agent Systems,"* `arXiv:2605.11234` (May 2026)** — https://arxiv.org/abs/2605.11234. Embeds domain ontologies into the agent tool contract (`resolve`, `contextualize`, `annotate`) with **version immutability** and runtime invariant enforcement, cutting domain-identifier tool hallucinations from 43% to 0%.
4. **Zhou et al., *"Ontology-to-tools compilation for executable semantic constraint enforcement in LLM agents,"* `arXiv:2602.03439` (Feb 2026)** — https://arxiv.org/abs/2602.03439. Compiles formal ontologies directly into executable MCP tool interfaces to enforce constraints at generation time rather than post-hoc.
5. **OaK — *"Toward Effective and Reliable LLM Agents via Dynamic Ontology,"* `arXiv:2608.22974` (Aug 2026)** — https://arxiv.org/abs/2608.22974. Dynamically builds, validates (HermiT reasoner), instantiates, and trajectory-refines task ontologies to ground multi-step LLM agents.
6. ***"Ontology Learning and Knowledge Graph Construction: A Comparison of Approaches and Their Impact on RAG Performance,"* `arXiv:2511.05991` (Nov 2025)** — https://arxiv.org/abs/2511.05991. Directly compares vector RAG, GraphRAG, and ontology-guided KGs constructed from **relational databases vs unstructured text** on downstream RAG performance (directly relevant to C5 and RQ3).
7. **Foundational RDB-to-Ontology bootstrapping (critical for C5 in Semantic Web venues):** **W3C Direct Mapping of Relational Data to RDF** (verified via `w3.org`, `https://www.w3.org/TR/rdb-direct-mapping/` `[UNVERIFIED exact URL path]`), **BootOX** (Oxford/Optique, verified via `ox.ac.uk`; Jiménez-Ruiz et al., ISWC 2015 `[UNVERIFIED]`), and **R2RML** `[UNVERIFIED]`.
8. **Pre-2026 attribution/citation verification and collaborative ontology curation baselines** (flagged as missing by the draft's own Section 7): e.g., **ALCE** `[UNVERIFIED]`, **FActScore** `[UNVERIFIED]`, **WebProtégé** `[UNVERIFIED]`, and **VocBench** `[UNVERIFIED]`.
