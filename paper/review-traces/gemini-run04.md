# Independent Review & Novelty Check — *Ontology Studio* (Revision 3)

> **Scope & verification note:** This review is based solely on the inlined Vietnamese manuscript (`1-demo-paper.md`) and web-search verification (grounding summaries, not full-text PDF downloads) performed on 2026-12-01. The seven referenced screenshots (`hinh/hinh-2-*.png`–`hinh-8-*.png`) and the private GitHub repository (`github.com/Maithikimngan/ontology`) could not be inspected. All external works relied on below were checked via web search and linked in the Verified Sources table at the end; any unverified reference is marked `[UNVERIFIED]`.

---

## PART A — Demo-Track Review (Semantic Web / Applied NLP)

### 1. Summary
Ontology Studio is a lightweight, single-process web application (FastAPI, flat YAML/JSON files, static HTML + Cytoscape) that helps non-technical business users construct a domain ontology for AI agents from Vietnamese business documents and legacy database schemas. An LLM proposes items across six types, each required to carry a verbatim source quote verified deterministically via string matching (`verify`), while a later-read document contradicting an existing item attaches a quote-verified, non-mutating contradiction flag (`verify_mau_thuan`, **N1**) that blocks approval or editing until a reviewer records a rationale; an optional second LLM pass (**N2**) only annotates pending items without rejecting them. Approved items are frozen into numbered snapshots (`v1`, `v2`, …) pinned to source-text SHA-256 hashes whose quotes are re-checked if documents change or are removed (`kiem_lai`, **N3**). Agents query only frozen releases via a stdio MCP server (`onto-mcp`) that returns an explicit "not yet in ontology vN" message on zero-hit searches and feeds persistent query misses back to reviewers as a gap list. The paper presents the system architecture and a nine-step walkthrough on a self-authored 9 KB Vietnamese tax-advisory corpus (plus a small local-model contrast run), explicitly noting that real-world document and user evaluations remain future work.

---

### 2. Strengths
- **Unusually candid, self-critical reporting (Sec. 3, Sec. 4, Sec. 5):** Unlike typical system demos that oversell LLM pipelines, the draft openly reports negative and mixed observations: the deterministic quote gate rejected 0/1,249 Claude proposals across 10 runs (Sec. 3), a 200-item fault-injection test showed 0/80 rejection of semantically wrong items with real quotes and 40/40 false rejection of valid paraphrased quotes (Sec. 5), a pre-N1 MCP QA pilot trailed RAG (29/32 vs. 30/32 at >2× cost; Sec. 5), a commercial product (Colrows) already implements most of the loop (Abstract, Sec. 4), and alphabetical filename ordering accidentally triggered the demo's chunk split (Sec. 5).
- **Clean separation of untrusted generation from deterministic gating and human authority (Sec. 1, Sec. 2):** Restricting LLMs to proposal and non-blocking annotation while enforcing deterministic string/referential checks, per-item human decisions with append-only edit histories, bulk-approve skipping rationale-required items, and frozen-only MCP serving is a sound, inspectable governance pattern well suited to non-technical curators.
- **Concrete, performable end-to-end demo script with live-demo hygiene (Sec. 3, Fig. 1–8):** The 9-step walkthrough exercises every mechanism in sequence (including an actual MCP-connected agent in Step 8, document mutation drift in Step 9, and a local `qwen2.5:3b` contrast run), cites concrete runnable scripts/artifacts (`experiments/tn8_kich_ban.py`, `experiments/ket-qua/tn8_kich_ban.json`), and pre-saves a checkpoint (`workspaces/demo-sau-buoc-2`) to handle the 7–15 min extraction latency.
- **Thoughtful lifecycle and Vietnamese-text engineering details (Sec. 2):** Unicode NFC + whitespace/smart-quote normalization for Vietnamese text, write-locking uploads/edits during extraction, read-only hardcoded metadata queries (`SELECT` on system catalogs) for DB ingestion, and SHA-256 snapshot retention with drift alerts (`kiem_lai`) reflect practical systems care.
- **Transparent related-work provenance (Sec. 4, Table 1, References):** Explicitly disclosing reading depth (full text vs. main sections vs. abstract only vs. product docs) and defining `"không rõ"` ("not stated in what we read") prevents overstated claims against neighbors.

---

### 3. Concerns

#### **C-1 — [CRITICAL] Submission-readiness blockers for a demo track: private repository, missing screencast/live demo, and Vietnamese-only draft/identifiers.**
- **Location:** Header note; Abstract (`"có mã nguồn công khai"`, `"hệ thống mã nguồn mở"`); Sec. 2 (`onto-mcp` tool names); Sec. 3; Sec. 4 (`"mã nguồn mở"`).
- **Evidence:** The header notes `[Repo trên GitHub đang để riêng tư; cần chuyển sang công khai trước khi nộp, rồi xoá ghi chú này.]`, yet the Abstract and Sec. 4 already claim open/public source availability. Demo tracks at international semantic-web (ISWC, ESWC, SEMANTiCS) and applied-NLP (ACL, EMNLP, EACL) venues almost universally require (i) English manuscripts, (ii) a public repository or live hosted instance inspectable during review, and (iii) a 3–5 minute screencast video (especially when live extraction takes 7–15 minutes). All MCP tool names (`danh_sach_bo`, `tim`, `xem_muc`, `lien_quan`) and UI labels are Vietnamese-only.
- **Resolution:** Flip the repository to public and remove the header note before submission; record and link a short screencast walking through Steps 1–9 plus the Ollama rejection run; translate the manuscript to English for international venues (and consider English aliases or i18n for UI/MCP tools, or explicitly target a Vietnamese venue such as VLSP/KSE/RIVF).

#### **C-2 — [MAJOR] Interlocking architectural loopholes weaken N1, N3, and Rule 2 during ontology updates, and the Abstract overstates N1.**
- **Location:** Abstract; Sec. 1 (Rule 2); Sec. 2 (`"Chỗ nói khác mục đã có"`, `"Duyệt"`, `"Giữ bản tài liệu theo lượt"`); Sec. 3 (Steps 2, 6, 9); Sec. 5 (`"Cờ mâu thuẫn..."`, `"Giữ bản tài liệu"`, `"Người duyệt làm được ít thao tác"`, `"Trùng lặp xét theo mã"`).
- **Evidence:** Although Sec. 5 candidly lists several limitations individually, connecting them exposes four concrete gaps in the core loop:
  1. *Abstract vs. Sec. 2/5 mismatch on N1:* The Abstract says a flagged item *"chỉ được duyệt khi người duyệt ghi căn cứ"* ("can only be approved when the reviewer records a rationale"), omitting that **already-approved** items receiving a later contradiction flag stay approved, can still be frozen into new releases, and emit **zero warnings** in `tim`, `lien_quan`, and YAML (only `xem_muc` returns the warning; Sec. 2 & Sec. 5). An agent answering from `tim` sees a silent contradiction.
  2. *Unresolvable stale/contradictory quote trap:* Sec. 5 admits item sources cannot be edited (*"nguồn của mục không sửa được"*), while Sec. 2 states rejected IDs are permanently skipped on re-runs (*"kể cả khi mục cũ đã bị người bỏ"*). Thus, when a reviewer edits an item's definition to follow a contradicting document (N1) or an updated policy (N3, Step 9), the approved item remains permanently pinned to the *contradicted or deleted* quote and old SHA-256—violating the spirit of Rule 1—whereas rejecting it permanently blocks re-proposal under the same ID.
  3. *Fragile chunking and 200-item ceiling already broken on the 9 KB toy corpus:* Sec. 5 admits the demo's planted contradiction (`chinh-sach-noi-bo.md` vs. `quy-trinh-lap-to-khai.md`) only crossed chunks because the `.sql` file sat alphabetically between them. Worse, re-running extraction on the *unchanged* 9 KB corpus in Step 6 added 57 items (`146 → 203`), immediately breaching the 200-item prompt cap beyond which items never receive contradiction flags or dedup context.
  4. *ID-only decision preservation:* Rule 2 promises new proposals never overwrite human decisions, yet ID-keyed deduplication let an unchanged corpus inflate by +39% (+57 items, including semantic duplicates) in one re-run, allowing rejected or edited concepts to re-enter under fresh IDs.
- **Resolution:** (i) Qualify the Abstract on already-approved flagged items—or better, surface contradiction warnings in `tim` and `lien_quan` (and optionally flag/gate them at freeze time); (ii) allow reviewers to re-anchor an item's quote/SHA-256 to a flag's verified quote or updated document span (and allow explicit replacement of rejected IDs); (iii) chunk *per document* (never letting alphabetical `.sql` placement split prose) and retrieve top-$k$ candidate existing items (e.g., lexical/BM25) instead of a hard first-200 cutoff.

#### **C-3 — [MAJOR] Scenario results in Section 3 do not match the documented commit (`542d96b`) due to a post-run behavior change.**
- **Location:** Header (`commit 542d96b`); Sec. 3 (intro & Step 6: `"lần này thêm 57 mục mới và 2 cờ"`); Sec. 5 (`"Cờ mâu thuẫn..."`: `"trong lượt chạy của kịch bản, một cờ như vậy còn sinh tiếp một cờ nữa ở lần đề xuất thứ hai, và chúng tôi đã tắt việc sinh tiếp này sau lượt chạy"`).
- **Evidence:** The manuscript states it describes commit `542d96b`, yet Sec. 5 reveals that chained auto-flagging—which produced at least one of the 2 flags reported in Step 6 of `tn8_kich_ban.json`—was disabled *after* the scenario run. The paper neither identifies which commit ran `tn8_kich_ban.py` nor re-runs the scenario on `542d96b`.
- **Resolution:** Re-run `experiments/tn8_kich_ban.py` on the final public commit, refresh `tn8_kich_ban.json`, `workspaces/demo-sau-buoc-2`, and affected counts/screenshots, and verify commit hash alignment.

#### **C-4 — [MAJOR] Overstated takeaway from the single `qwen2.5:3b` run, and opaque quantitative pilots buried in Section 5.**
- **Location:** Abstract; Sec. 3 (`"Khi nào cổng câu trích chặn mục"`); Sec. 5 (`"Câu trích có thật chưa chắc mục đã đúng"`, `"Chưa có đánh giá..."`).
- **Evidence:**
  1. From a single app run of `qwen2.5:3b` where only **6 items survived** (25 rejected; compare 146 items from Claude) with **zero audit of whether those 6 items were even semantically valid**, Sec. 3 concludes *"cổng này là thứ làm cho một model nhỏ tự host dùng được trong vòng duyệt"* ("this gate is what makes a small self-hosted model usable in the review loop"). Surviving 6 unaudited items shows queue-flooding defense, *not* practical usability.
  2. Conversely, the deterministic gate blocked **0/1,249** Claude proposals across 10 runs, while Sec. 5 cites two quantitative pilots—a 200-item fault-injection test (`40/40` hallucinated quotes rejected, `0/80` wrong-semantics/real-quote rejected, `40/40` valid paraphrases falsely rejected; LLM judge `0–1/80` false positives) and a 32-question MCP vs. RAG test (`29/32` vs. `30/32` at `>2×` cost)—without stating how the 5×40 classes were built, which LLM judge/RAG stack was used, how cost was defined (tokens, dollars, build+query?), or where the scripts/data live. Moreover, the 32-question pilot was never re-run with N1 active.
- **Resolution:** Narrow the `qwen2.5:3b` claim to what the data supports (preventing hallucinated proposals from flooding the queue), ideally adding one run with a realistic mid-sized self-hosted model (e.g., 14B–32B) and inspecting precision of surviving items. Give the 200-item fault-injection and 32-question pilots a compact, reproducible protocol summary (models, RAG baseline, cost definition, repo path) and re-run the 32 questions post-N1 if citing that comparison.

#### **C-5 — [MAJOR] Semantic-web terminology mismatch, late representational disclosure, and no concrete schema/payload example.**
- **Location:** Title; Abstract; Sec. 1; Sec. 2; Sec. 5 (`"Quy mô và định dạng"`).
- **Evidence:** Only in the seventh paragraph of Sec. 5 does the paper reveal that its output is a flat custom YAML list of 6 item types plus labeled edges with **no class hierarchy (`rdfs:subClassOf`), no axioms, no consistency checking, and no OWL/RDF/SKOS export**. For a Semantic Web venue (ISWC/ESWC), calling a non-hierarchical flat glossary/property graph an "ontology" without upfront framing or standard serialization is a major venue-fit hazard. (For an applied-NLP demo track this is minor, though readers in both communities still need to see what an actual item looks like.) Neither Sec. 2 nor Sec. 3 shows a concrete YAML/JSON item or MCP tool response payload.
- **Resolution:** Clarify upfront in Sec. 1/2 that the artifact is a *lightweight operational enterprise ontology / typed conceptual schema* for agent grounding (not an OWL DL TBox); add a concise 15–20 line snippet showing one frozen item (with provenance, SHA-256, rationale, and flag) and its `xem_muc` MCP JSON response; if targeting a Semantic Web venue, add a lightweight RDF/SKOS/OWL-Turtle export.

#### **C-6 — [MAJOR] Related Work & Table 1 omit key late-2026 neighbors and under-describe several cited systems.**
- **Location:** Sec. 2; Sec. 4 & Table 1; References.
- **Evidence:**
  1. *Omissions:* **SAGE [20]** (arXiv:2609.17775) is cited once in Sec. 2 but excluded from Sec. 4 and Table 1 despite combining enterprise guideline extraction, a versioned rule store with provenance, deterministic validation, NLI contradiction detection, and HITL routing. **Warranted Extraction [22]** is omitted from Sec. 4's deterministic quote-gate discussion despite gating queryability on deterministic verbatim-span matching + SHA-256 pinning. Uncited papers directly cover **C4** (Demand-Driven Context, arXiv:2603.14057; CogMG, arXiv:2406.17231), **C1** (ClimateKG, arXiv:2610.32725), **C3/N3** (ContextNest, arXiv:2607.02116; GROUND, arXiv:2608.26157; MOOSEDev, arXiv:2608.13662), and open-source schema+markdown MCP (`gogoymh/auto-ontology-mcp`).
  2. *Table 1 inaccuracies/under-descriptions* (detailed in Part B): **Colrows [16]** (`Nguồn` says `Không rõ` despite documented source-aligned lineage & source-version provenance; `Phục vụ agent` omits weak-evidence abstention), **GrOIL [2]** & **UniDataAgent [6]** (`Cách kiểm` says `Không rõ` despite abstract/title stating graph-grounded UDH mediation + SPARQL checks and constrained generation + question verification), **EvoOntology [5]** (`Đầu vào` vaguely says `Dữ liệu và lịch sử` instead of heterogeneous files, tables, databases + execution traces), and **Ontology Studio's own row** lists structural checks `(loại, mã trùng, quan hệ treo)` that Sec. 2 fails to document.
- **Resolution:** Add SAGE [20], Warranted Extraction [22], Demand-Driven Context, ContextNest, and `gogoymh/auto-ontology-mcp` to Sec. 4 (and key rows to Table 1), and correct the under-described cells above.

#### **C-7 — [MINOR] Internal text inconsistencies between Sections 2, 3, and Table 1, plus figure-order and model-logging slips.**
- **Location:** Sec. 2 (`"Kiểm câu trích"`, `"Chốt và phục vụ agent"`); Sec. 3 (Steps 1, 8, `"Khi nào cổng câu trích chặn mục"`, Fig. 2, Fig. 6); Table 1.
- **Evidence:**
  - Sec. 2 (`"Kiểm câu trích"`) never mentions checking item types (`loại`) or rejecting within-response duplicate IDs (`mã trùng`), yet Table 1 lists `(loại, mã trùng, quan hệ treo)` and Sec. 3 reports 72 within-response duplicate-ID rejections.
  - Sec. 2 (`"Chốt và phục vụ agent"`) says `xem_muc` returns filename, line number, and quote, omitting the **version number** and **reviewer rationale (`căn cứ`)** that Step 8 says the agent returned.
  - Step 1 cites `(Hình 2)` before Step 2 runs, whereas Hình 2's caption says *"sau bước 2"* (showing proposal output).
  - Hình 6 is first referenced *after* Step 9 (after Hình 7 and Hình 8), breaking sequential numbering.
  - Sec. 3 infers the exact model IDs (`claude-fable-5-2`, `claude-haiku-5-5`) from *other* CLI calls on the same day rather than recording them directly from the `tn8_kich_ban.py` run.
- **Resolution:** Document type and duplicate-ID checks in Sec. 2 and full `xem_muc` return fields (`số bản`, `căn cứ`, warning); re-anchor Fig. 2 to Step 2 and renumber Fig. 6–8 in citation order; log resolved model IDs directly in run output JSON.

#### **C-8 — [MINOR] Unverified live-DB demo path, unanalyzed gap-list blind spot, unexplained extraction latency, and unspecified server auth.**
- **Location:** Sec. 2 (`"Chốt và phục vụ agent"`, `"Lỗ hổng..."`, `"Từ cấu trúc database"`, `"Triển khai"`); Sec. 3 (Steps 1, 2, 8); Sec. 5.
- **Evidence:**
  - Live DB reading via DBHub 2.1.0 is supported only by a prior README note (not re-run for this paper), while Step 1 loads a static `.sql` file. Also, quoting a synthetic line `BẢNG tbl_NV (bảng, 4 cột)` verifies symbol existence, not semantic interpretation of cryptic VB6 abbreviations (e.g., `tbl_NV` could mean *Nhân viên* or *Nghiệp vụ*).
  - Because `tim` does accent-stripped prefix matching without synonyms and only zero-hit `tim` calls enter the gap list, (a) synonym phrasing causes false abstentions (likely behind the 2 false refusals in the 32-Q pilot) and noisy false gaps, while (b) missing attributes/rules on an *existing* entity return non-empty hits and therefore **never** appear in the gap list—a blind spot omitted from Sec. 5.
  - 7–15 minutes for 4 chunks (9 KB) + 8 Haiku calls is surprisingly slow for interactive curation and unexplained (nor is Ollama latency reported), and multi-user server authentication/authorization is unspecified beyond listing three roles.
- **Resolution:** Explain the latency bottleneck (and state Ollama runtime), document server auth briefly, clarify that live DBHub ingestion is outside the recorded 9-step walkthrough, and add the zero-hit-only gap-list blind spot to Sec. 5.

---

### 4. Dimension Scores (1–5)

| Dimension | Score | One-line basis |
|---|---:|---|
| **Novelty** | **3 / 5** | Every building block has close prior art (and Colrows mirrors the loop commercially), leaving a modest but defensible open-source systems-integration delta for a demo track. |
| **Soundness** | **3 / 5** | Clean untrusted-proposer / deterministic-gate / human-authority architecture, weakened by concrete lifecycle loopholes (already-approved flags missing in `tim`/`lien_quan`, uneditable stale quotes, filename-driven chunking, 200-item ceiling hit on run 2). |
| **Evidence** *(demo-calibrated)* | **3 / 5** | Working end-to-end 9-step system with an MCP-connected agent, 454 mock tests, and reproducible scripts, but relies on one 9 KB synthetic corpus, overstates `qwen2.5:3b` usability from 6 unaudited items, leaves Sec. 5 pilots opaque/pre-N1, and provides no inspectable repo/video yet. |
| **Significance** | **3 / 5** | Targets a genuine SME enterprise need (grounded agent ontologies for non-technical curators), constrained by scalability ceilings (200-item cap, 7–15 min latency, single-process lock) and lack of standard Semantic Web serialization. |
| **Clarity** | **4 / 5** | Clear, well-structured writing and useful workflow diagram, with minor Sec. 2/3/Table 1 mismatches, out-of-order Fig. 6, no concrete YAML/MCP payload example, and Vietnamese-only text for international venues. |
| **Reproducibility** | **2 / 5** | Names commit hash, scripts, and workspace checkpoints, but the repo is currently private, there is no screencast/live URL, the reported run predates a post-run behavior change, and model IDs were inferred from other CLI calls. |
| **Ethics/Limitations** | **4 / 5** | Exceptionally candid Sec. 5 covering hallucination semantics, PII retention in snapshots, prompt injection, and negative RAG pilot results; misses only the update/re-anchoring deadlock, zero-hit gap-list blind spot, and server auth details. |

---

### 5. Overall Score & Confidence
- **Overall Score:** **5 / 10 (Borderline negative)** — *Right on the cusp of borderline positive (6) for a demo track, held down primarily by currently private code / missing screencast, commit-to-result drift, unfixed N1/chunking/quote-re-anchoring loopholes, and missing key late-2026 related work; readily improvable to a 7 (weak accept).*
- **Confidence:** **4 / 5** *(Full manuscript audited and prior work verified via web search; unable to inspect the private repository, seven screenshots, or full PDFs of all 2026 preprints.)*

---

### 6. Top Three Changes That Would Most Raise the Score
1. **Make the artifact demo-ready and commit-consistent (resolves C-1 & C-3):** Open-source the repository, record a concise 3–5 minute screencast (covering Steps 1–9 + live local-model rejection), translate the paper to English (if targeting an international venue), include a 15-line YAML + `xem_muc` MCP payload snippet, and re-run `experiments/tn8_kich_ban.py` on the final public commit with direct model-ID logging.
2. **Close the core N1/N3/scaling loopholes (resolves C-2):** Chunk strictly per document (never letting `.sql` alphabetical ordering split prose), replace the hard first-200 prompt cap with lexical/BM25 top-$k$ retrieval of existing items, propagate open contradiction warnings into `tim`/`lien_quan` (not only `xem_muc`), and allow reviewers to re-anchor an edited item's source quote/SHA-256 to a contradicting flag's quote or updated document span.
3. **Tighten evidence claims and Related Work positioning (resolves C-4, C-5, C-6):** Replace the unsupported `qwen2.5:3b` "usable" claim with an audited check (ideally adding a realistic 14B–32B self-hosted model), either fully document or cleanly scope Sec. 5's fault-injection and 32-question pilots (ideally re-running the 32 questions post-N1), clarify lightweight-ontology scope upfront (adding optional SKOS/RDF export for Semantic Web venues), and integrate SAGE [20], Warranted Extraction [22], Demand-Driven Context, ContextNest, and `gogoymh/auto-ontology-mcp` into Sec. 4 / Table 1.

---

## PART B — Novelty Check (Under Verdict Limits)

### 1. Closest Prior Work & Verifiable One-Sentence Delta
- **Closest academic paper:** **Plant Memory** (Raj, arXiv:2610.19131), followed closely by **SAGE** (Sediqin et al., arXiv:2609.17775) and **Every Edge Needs a Quote** (Duran et al., arXiv:2610.32781).
- **Closest overall system (commercial, closed-source, non-peer-reviewed):** **Colrows** (`colrows.com/docs/saas`).
- **One-sentence verifiable delta:** *Unlike any published academic paper (e.g., Plant Memory, which is rule-first without LLM quote-gating, lacks versioned releases, and serves unverified facts over MCP) and unlike the closed-source commercial Colrows platform (which documents code-checked verbatim quotes for document Q&A answers rather than semantic-layer node admission and does not disclose SHA-256 quote-drift re-checking), Ontology Studio is an open-source, single-process tool that couples a deterministic verbatim-quote admission gate across both business documents and serialized database metadata with mandatory per-item human approval (including quote-verified, rationale-gated contradiction flags), SHA-256 source-snapshot drift re-checking, frozen-only MCP serving with explicit abstention, and zero-hit agent-miss gap logging.*

---

### 2. Component-by-Component Novelty Breakdown

| Component | Rating | One-sentence reason |
|---|---|---|
| **C1** Deterministic quote gate | **LOW** | Deterministic verbatim substring/span checking on LLM outputs is already established in *Every Edge Needs a Quote* (arXiv:2610.32781), LMKG (2026.akbc-1.23), AEVS (Computers 15(3):178), ClimateKG (arXiv:2610.32725), Warranted Extraction (TDCommons 11564), and Colrows *Ask Your Documents*. |
| **C2** Persistent per-item human decisions with frozen versions | **LOW** | Per-item approve/edit/reject queues preserving decisions across rebuilds exist in Plant Memory (arXiv:2610.19131), NVIDIA Auto Ontology, `gogoymh/auto-ontology-mcp`, and Yang et al. (CI '26), while versioned human-approved governance stores exist in Colrows, SAGE (arXiv:2609.17775), ContextNest (arXiv:2607.02116), and `data-olympus`. |
| **C3** MCP serving of frozen versions with explicit abstention | **LOW** | MCP serving of versioned/governed ontologies or context exists in Colrows (approved-only versioned MCP with weak-evidence abstention), EvoOntology (arXiv:2609.15779), Plant Memory, NVIDIA Auto Ontology (`check_answerable`), ContextNest, MOOSEDev (arXiv:2608.13662), Open Ontologies (arXiv:2605.09184), and `data-olympus` (`abstain` mode), while governed semantic-layer abstention is in GROUND (arXiv:2608.26157). |
| **C4** Agent-miss gap list | **LOW** | Turning agent lookup failures into a human curation backlog is directly implemented in Colrows (*"Agent semantic gap"* from zero-hit searches), *Demand-Driven Context* (arXiv:2603.14057), and CogMG (arXiv:2406.17231). |
| **C5** Schema-metadata input through the same check | **LOW** | Combining relational schemas with unstructured documents is common (RIGOR, Colrows, AgentOnto arXiv:2610.23317, ClimateKG, `gogoymh/auto-ontology-mcp`), and serializing schema metadata to plain text for substring matching is a simple adapter weaker than direct catalog-key grounding. |
| **C6** The whole loop (C1–C5 + N1–N3 integrated) | **MEDIUM** | No single published paper assembles this exact open-source closed loop (admission-time verbatim quote gate + mandatory per-item HITL with quote-verified rationale-gated conflict flags + SHA-256 drift re-checking + frozen-only abstaining MCP + miss-driven gap queue), though commercial Colrows covers most of the loop. |
| **N1** Contradiction flags (verified quote, non-mutating, rationale-gated) | **MEDIUM** | Surfacing cross-source contradictions for human resolution exists in Knowledge Pull Requests (arXiv:2609.26634), SAGE (arXiv:2609.17775), and Colrows (*"Definition conflict"*), while gating the conflict flag itself on the same deterministic verbatim-quote check and hard-requiring a recorded rationale before approval/edit is a modest, concrete refinement (currently weakened by the already-approved loophole and 200-item cap). |
| **N2** Optional annotating-only LLM pre-check | **LOW** | Delegating deterministic validation before an LLM reviewer and human adjudication is directly formulated by Bąba & Chudziak (arXiv:2610.27361), and Plant Memory (arXiv:2610.19131) already deploys an optional LLM "second reader" that never overwrites/rejects and only flags items for human review. |
| **N3** SHA-256 source-text pinning + quote re-checking on replace/remove | **MEDIUM** | Pinning verbatim spans to SHA-256 source hashes is already disclosed in Warranted Extraction (TDCommons 11564; see also ContextNest hash-chaining and [18]'s retained snapshots), whereas deterministically re-verifying surviving quotes across subsequent document replacements/removals (`kiem_lai`) to surface three drift states with snapshot retrieval adds a practical lifecycle-maintenance delta. |

---

### 3. Novelty Score & Verdict
- **Novelty Score:** **5 / 10** *(Clear, dense neighbors across every individual mechanism and a near-complete closed-source commercial twin in Colrows, but no single published paper contains the combined open-source loop + N1–N3; defensible integration delta for a demo/system track.)*
- **Verdict:** **PROCEED WITH CAUTION**
  - *Why not ABANDON (Verdict Limit #2):* No single published paper contains the complete combined loop + N1–N3. (Colrows is commercial closed-source product documentation, not a published paper, and still differs on open-source inspectability, admission-time verbatim-quote gating on semantic-layer nodes, and SHA-256 quote-drift re-checking.)
  - *Specific reasons the delta is thin/contested (Verdict Limit #3):* (1) Every single component (C1–C5, N2) has direct prior art, and N1/N3 have close partial prior art (SAGE/KPR/Colrows; Warranted Extraction/ContextNest); (2) Colrows overlaps almost the entire end-to-end architecture; (3) the headline differentiating safeguards currently look frail in the draft's own evidence (C1 triggered 0/1,249 times on Claude; N1 fired in the demo only via accidental `.sql` alphabetical chunk splitting, caps at 200 items, omits warnings in `tim`/`lien_quan`, and locks edited items onto stale quotes; and the only QA pilot did not outperform RAG).
  - *What makes it carry:* Position strictly as an **open-source Demo / Resource / System paper** (not a main research-track methods paper); make the repo + screencast public; close the N1/chunking/re-anchoring loopholes so the differentiating invariants genuinely hold under document evolution; and demonstrate empirically (even on a small realistic corpus or 14B–32B local model + post-N1 QA re-run) that the closed loop measurably prevents errors or saves curator effort over uncurated/RAG baselines.

---

### 4. What a Reviewer Would Cite Against It
Beyond papers already cited in the manuscript (especially **Plant Memory** [14], **Colrows** [16], **NVIDIA Auto Ontology** [15], **Every Edge Needs a Quote** [18], **LMKG** [17], **SAGE** [20], **Knowledge Pull Requests** [19], **Bąba & Chudziak** [21], and **Warranted Extraction** [22]), a knowledgeable semantic-web or applied-NLP reviewer is likely to cite:
1. **Demand-Driven Context (DDC)** — Navakoti & Navakoti, arXiv:2603.14057 (agent failure as primary human-curation signal in version-controlled typed knowledge bases — directly hits **C4/C2**).
2. **CogMG** — Zhou et al., arXiv:2406.17231 (logging unanswerable KG queries / missing triples for administrator review — directly hits **C4**).
3. **ClimateKG** — Acharya et al., arXiv:2610.32725 (combines structured dataset metadata + literature, discards triples whose evidence span is absent from the source before LLM validation — hits **C1/C5**).
4. **ContextNest** — Sulpovar et al., arXiv:2607.02116 (approved, SHA-256 hash-chained, versioned context artifacts with audit traces served via MCP — hits **C2/C3/N3**).
5. **GROUND** — Pillai, arXiv:2608.26157 (governed enterprise semantic definitions that restrict LLM agents and explicitly abstain on insufficient coverage — hits **C3**).
6. **`gogoymh/auto-ontology-mcp`** — GitHub open-source MCP derivative of NVIDIA Auto Ontology supporting **both database schemas and markdown vaults**, `draft`/`certified`/`deprecated` states (reverting edited certified items to draft), and re-scan preservation — directly narrows the open-source delta against **C2/C3/C5**.
7. **`knaisoma/data-olympus`** — GitHub git-versioned MCP knowledge base with pending review queue before commit and explicit `abstain` search mode — hits **C2/C3**.
8. **MOOSEDev** (Adam, NeSy 2026 Industry, arXiv:2608.13662) and **ProvenanceGuard** (arXiv:2606.18037) — ontology-grounded MCP memory with provenance/supersession and source-aware factuality/conflict verification for MCP agents.
9. **GUIDE** — Dalmia, Sediqin et al., arXiv:2608.12133 (sibling to SAGE: multi-agent governed document-to-artifact generation over a shared versioned rule store).
10. **AgentOnto** — Pan et al., arXiv:2610.23317 (enterprise ontology from databases + business documents + confirmed feedback — hits **C5**).
11. **Semantic Web MCP tooling (for ISWC/ESWC reviewers):** **Open Ontologies** (Rovai, arXiv:2605.09184), **`rudof-MCP`** (ESWC/ISWC 2026), and **Comunica MCP SPARQL** (ESWC 2026) — real OWL/RDF/SHACL/SPARQL MCP servers that highlight Ontology Studio's lack of Semantic Web standards.
12. **Wesslund et al.** (arXiv:2602.11886) and **"Verifiable by Construction"** (Zhang et al., ML4H 2026, arXiv:2609.15964) — directly contextualize why strict regex/quote matching over-rejects paraphrases while verbatim quote attachment alone leaves most claims only partially substantiated.

---

### 5. Misdescriptions, Under-Descriptions, and Omissions in Table 1 & Related Work
The draft's characterization of **Plant Memory [14]**, **AEVS [3]**, **LMKG [17]**, **Every Edge Needs a Quote [18]**, **NVIDIA Auto Ontology [15]**, **Yang et al. [4]**, **Knowledge Pull Requests [19]**, and **Bąba & Chudziak [21]** is **largely accurate and commendably careful** (with two important confirmations: NVIDIA Auto Ontology's certification really is a metadata/UI badge that does not block uncertified retrieval over MCP, and Bąba & Chudziak's 4-tier layered verification and ~1/10 LLM false-objection rate match the paper accurately). However, the following cells and passages need correction or tightening:

1. **Colrows [16] (Table 1 & Sec. 4):**
   - Table 1 sets `Nguồn cho từng phần tử` to `"Không rõ cho mục của lớp ngữ nghĩa"` and `Phục vụ agent` to `"Có, qua MCP; chỉ phần đã duyệt"`. While Colrows' public docs do not explicitly claim an admission-time verbatim-quote *hard gate* on semantic-layer nodes, they *do* document source-aligned lineage connecting graph assets back to physical/document sources, source-version tracking for point-in-time reproducibility, and weak-evidence abstention in *Ask Your Documents*. Updating `Nguồn` (to distinguish source lineage/versioning from verbatim-quote gating) and noting abstention in `Phục vụ agent` makes the comparison fairer.
2. **GrOIL [2] (Table 1):**
   - `Cách kiểm đầu ra của LLM` is marked `"Không rõ"`, even though the title and abstract explicitly specify **graph-grounded Unified Discourse-Hypergraph (UDH) constrained LLM mediation** and **ABox population for SPARQL-based verification**.
3. **UniDataAgent [6] (Table 1):**
   - `Cách kiểm đầu ra của LLM` is marked `"Không rõ"`, even though the abstract specifies **constrained generation and question verification** alongside expert-authored business skills.
4. **EvoOntology [5] (Table 1):**
   - `Đầu vào` is written vaguely as `"Dữ liệu và lịch sử dùng của agent"`; more accurately, EvoOntology ingests **heterogeneous enterprise files, spreadsheets, tables, and relational databases** (plus agent execution traces for self-evolution).
5. **RIGOR [1] (Table 1):**
   - `Đầu vào` lists `"Schema quan hệ và tài liệu đi kèm"`, omitting its retrieval over **external domain ontologies** (minor), and while the abstract emphasizes minimal human intervention during execution, RIGOR also has a companion interactive demo interface for expert review of validation choices (worth a brief nuance if read beyond the abstract).
6. **SAGE [20] & Warranted Extraction [22] (Structural Omissions in Sec. 4 / Table 1):**
   - Neither appears in Sec. 4 or Table 1 despite being cited in Sec. 2. In particular, omitting **Warranted Extraction [22]** from Sec. 4's discussion of deterministic verbatim-quote gates understates prior art for C1+N3 (Rosing gates queryability on deterministic verbatim-span matching against SHA-256 hash-pinned sources), and omitting **SAGE [20]** from Table 1 hides one of the closest academic neighbors for governed, versioned enterprise-guideline extraction with contradiction detection and HITL review.
7. **Ontology Studio row (Table 1 vs. Sec. 2):**
   - Lists structural checks `(loại, mã trùng, quan hệ treo)` that are partially omitted in Sec. 2 (`"Kiểm câu trích"`), and presents `"quyết định giữ qua các lần chạy lại; chỗ nói khác thành cờ"` without signaling the ID-only dedup and already-approved-item caveats documented in Sec. 5.
8. **Terminology ambiguity on [18] (Sec. 2 vs. Table 1):**
   - Sec. 2 (`"Giữ bản tài liệu theo lượt"`) refers to `"bản lưu bất biến của [18]"` (immutable retained source page snapshots), while Table 1 marks [18] `"Không rõ"` under `"Bản chốt bất biến"` (immutable ontology release versions). Both statements are individually defensible, but the near-identical Vietnamese phrasing (`bản lưu bất biến` vs. `bản chốt bất biến`) risks confusing readers into thinking Table 1 contradicts Sec. 2.

---

### Verified Sources Relied Upon (Web Search, 2026-12-01)
- **Plant Memory** (Raj, 2026): `https://arxiv.org/abs/2610.19131`
- **Colrows Documentation** (Review & Curation, Document Sources, Ask Your Documents, MCP, Provenance/Consensus): `https://colrows.com/docs/saas/index.html` (verified via `colrows.com/docs/saas` search results)
- **NVIDIA Auto Ontology**: `https://github.com/NVIDIA/auto-ontology` (plus third-party architectural review via `icorer.com` confirming uncertified retrieval behavior)
- **auto-ontology-mcp (community derivative)**: `https://github.com/gogoymh/auto-ontology-mcp`
- **SAGE** (Sediqin et al., 2026): `https://arxiv.org/abs/2609.17775`
- **GUIDE** (Dalmia, Sediqin et al., 2026): `https://arxiv.org/abs/2608.12133`
- **Knowledge Pull Requests** (Martin & Van Durme, 2026): `https://arxiv.org/abs/2609.26634`
- **On the LLM Verification for Argument Graph Generation** (Bąba & Chudziak, 2026): `https://arxiv.org/abs/2610.27361`
- **Every Edge Needs a Quote** (Duran, Tobler & Vallières, 2026): `https://arxiv.org/abs/2610.32781`
- **Warranted Extraction** (Rosing, TDCommons 11564, Sep 2026): verified on `https://www.tdcommons.org` (exact sub-path slug not verbatim-printed by search)
- **LMKG** (Pappacoda & Torroni, AKBC 2026): `https://aclanthology.org/2026.akbc-1.23`
- **AEVS** (Yang et al., *Computers* 15(3):178, 2026): `https://www.mdpi.com/2073-431X/15/3/178`
- **Yang, Min et al.** (CI '26 poster, *Human-AI Collaborative Ontology Editing*): verified on `https://dl.acm.org` (`acm.org`, DOI prefix `10.1145`; exact suffix not verbatim-printed)
- **RIGOR** (Fathallah et al., ISWC 2026): `https://arxiv.org/abs/2506.01232`
- **GrOIL** (Mridul et al., CIKM 2026): `https://arxiv.org/abs/2608.22135`
- **EvoOntology** (Chong et al., 2026): `https://arxiv.org/abs/2609.15779` and `https://github.com/ruc-datalab/EvoOntology`
- **UniDataAgent** (Duan et al., ICDM 2026): `https://arxiv.org/abs/2609.27257`
- **Vietnamese Legal Ontology** (Bui & Tran Minh, 2026): `https://arxiv.org/abs/2611.11426`
- **ClimateKG** (Acharya et al., 2026): `https://arxiv.org/abs/2610.32725`
- **Demand-Driven Context** (Navakoti & Navakoti, 2026): `https://arxiv.org/abs/2603.14057`
- **CogMG** (Zhou et al., 2024): `https://arxiv.org/abs/2406.17231`
- **ContextNest** (Sulpovar et al., 2026): `https://arxiv.org/abs/2607.02116`
- **GROUND** (Pillai, 2026): `https://arxiv.org/abs/2608.26157`
- **MOOSEDev** (Adam, NeSy 2026): `https://arxiv.org/abs/2608.13662`
- **AgentOnto** (Pan et al., 2026): `https://arxiv.org/abs/2610.23317`
- **Open Ontologies** (Rovai, 2026): `https://arxiv.org/abs/2605.09184`
- **ProvenanceGuard** (2026): `https://arxiv.org/abs/2606.18037`
- **Wesslund et al.** (2026): `https://arxiv.org/abs/2602.11886`
- **Verifiable by Construction** (Zhang et al., ML4H 2026): `https://arxiv.org/abs/2609.15964`
- **data-olympus**: `https://github.com/knaisoma/data-olympus`
- **rudof-MCP** & **Comunica MCP SPARQL** (ESWC/ISWC 2026): verified via `docs.rs`, `weso.es`, and `comunica.dev` search results
- **DBHub 2.1.0**, **`claude-fable-5-2`**, **`claude-haiku-5-5`**: verified via `github.com`, `anthropic.com`, and `claude.com` search results
