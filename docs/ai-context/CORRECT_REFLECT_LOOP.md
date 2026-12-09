# CORRECT_REFLECT_LOOP — Scan2RAG failure-to-enforcement loop

When an agent makes a class of mistake twice, do not just correct the current file again. Turn the lesson into structure.

---

## 1. Trigger

Escalate to this loop when either condition is true:

1. The same correction is requested a second time in one task.
2. A known trap reappears in a new file/module/changed scope.

---

## 2. Fix escalation order

Fix at the highest layer that can actually prevent recurrence:

1. **Architecture / module boundary** — make the wrong shape hard to represent.
2. **Types / data schema** — reject invalid state at parse time.
3. **Lint rule / static analysis** — mechanically fail on the pattern.
4. **Test / gate** — fail when the invariant breaks.
5. **Docs** — only after the enforcement is proven stable.

Do not stop at prose if a mechanical enforcement is possible.

---

## 3. Required table

Maintain this pairing inside the change report or `KNOWN_TRAPS.md` when a new trap is discovered:

| Mistake / trap | Current enforcement | Gap / next action | Evidence |
|---|---|---|---|
| *(example only)* BMI boundary drift | `backend/tests/test_domain_behavior_verifier.py` | None for boundary unit logic | pytest output |
| Short `mc` → `mục` rule corrupts medical terms (`giác mạc`, `niêm mạc`, `mắc bệnh`, `bút mực`, `mặc quần`, `mức độ`) | `backend/tests/test_vietnamese_corrector.py` (113 cases) + `build_clean_corpus.py` known-artifact scan | Residual digit-bearing `mc` contexts documented in `P9_FINETUNE_READINESS.md` | 493 backend tests passed; `artifact_scan.clean=true` |
| Score-table selector trusts the breadcrumb: TT106 p8 form list (`Mẫu 6`) passes `_is_score_table` and wins any-doc max | `backend/tests/test_authoritative_answer_selector.py` (TT106 form-list test) + document scope TT105/TT88 in `select_max_score_evidence` | None | 493 backend tests passed; full-corpus probe → TT105 p23 value 6 |
| Dictionary key is a substring of its own value → multi-pass `correct()` doubles the text (`nh siêu âm` → `ảnh siêu âm` → `ảnhảnhảnhảnh…`) | `backend/tests/test_vietnamese_corrector_p9_owner.py` (idempotency `correct(correct(x)) == correct(x)` over 20 owner samples) | None | 493 backend tests passed; owner sample + 15 negative cases green |
| Owner OCR corrections live only in a review markdown → a later dictionary edit silently regresses them | `backend/tests/fixtures/p9_owner_corrections.json` (tracked golden fixture, 20 cases) + `extract_p9_owner_corrections.py` | Owner re-review of the regenerated P9-03 sample is still pending | 493 backend tests passed; fixture extracted from the archived owner review (SHA256 `2936C831…5A1`) |
| Consumables table extracted as medical-score facts (TT105 p59 / TT88 p65) | `reclassify_medical_consumables.py` + `audit_canonical_facts.py` + `check_canonical_sync_candidates.py` | None — owner review applied 2026-12-08 (18 p23/p29 approved, 19 p59/p65 reclassified) and runtime store synced | Experiment audit PASS (1698 facts, needs_human 996, authoritative 705); runtime audit PASS (1616 facts, needs_human 914, authoritative 705); 18/18 id + value match |
| Canonical approval lived only in a PowerShell batch → owner hit a cp932 console crash mid-batch, `CommandNotFoundException` (missing `.\`), and the decision record was not diffable in git | `apply_p9_canonical_review_md.py` (markdown = decision record; dry-run default; refuses empty/`agent`/placeholder reviewer, bad date, `Evidence checked != yes`) + `test_review_md_sandbox.py` | None — md flow is the default path, the `.ps1` batch stays as an alternative | Sandbox PASS (placeholder/agent/evidence=no refused, 18 applied to a temp copy, real stores untouched); owner run 2026-12-08 → experiment + runtime stores both show reviewer `Hà Minh Trí` on 18 facts, audit PASS |
| Owner round-2 review lived only in the regenerated `P9_CLEAN_CORPUS_SAMPLES.md` → the next rebuild overwrote it (corpus rebuild deletes the only copy of the review) | `extract_p9_owner_corrections_round2.py` (archives the owner section once, SHA256 `9de5548C…016D`, never overwrites an existing archive) + `backend/tests/fixtures/p9_owner_corrections_round2.json` (13 cases) | Owner round-3 review of the regenerated sample is still pending | Archive written before the rebuild; `verify_p12_corpus_round2.py` → 13/13 golden nodes OK, 9 damage classes at 0 |
| Owner citation target spans several OCR nodes → a node-local corrector can never reproduce the full target, and "fix the number" looks like a tempting shortcut | `p9_owner_corrections_round2.json` records `owner_target` (full citation) **and** `expected_after` (node-local) + `kind` (`correction`/`tail`/`regression`) | 22 residual nodes from 2 unapproved damage variants (`Sửa đổi, bổ sung mt s …`, `nghĩa vu quân s` variants) — owner decision P12-00F: keep unchanged, review in round 3 | Rebuild 6756 rows / 1771 changed; `number_lock` 0 diff; residual list printed by `verify_p12_corpus_round2.py` |
| Strict "key ⊄ value" rule cannot apply to the whole dictionary (v5 already has `mức đ` → `mức độ`) while dropping it re-opens the P11-02 doubling bug | Two-tier guard: `test_every_dictionary_value_is_stable_under_correct` (anti-cascade, whole dictionary) + `test_v6_key_is_not_a_substring_of_its_own_value` (strict, new v6 pairs) | None | 531 backend tests passed; `correct(value) == value` holds for every dictionary pair |
| Corpus rebuild fixes the OCR text but the canonical store keeps the old raw OCR → an owner-approved fact (`authoritative=true`, real reviewer) ships uncorrected text, and the audit still passes because it only checks flags/evidence | `data_experiments/qwen3.5-2b/scripts/refresh_canonical_conditions_v6.py` (dry-run default, backup, writes only `condition` on the owner-approved ids, idempotent + damage-marker + frozen-field guards) | No mechanical gate compares canonical `condition` against the rebuilt corpus yet — the parity script is advisory and case-only | Byte-diff store vs backup = exactly 6 `condition` lines; 6/6 conditions equal the rebuilt corpus rows; audit PASS with unchanged counts (1698 / 996 / 705) |
| Owner parks review content in the regenerated sample file → the next rebuild deletes it, and the round-2 extractor rewrites a tracked fixture with the new live-file hash | `move_p9_04_block_to_review_log.py` (moves the block verbatim into the durable review log, restores the sample to the generator output) + `extract_p9_owner_corrections_round2.py` (archive written once, never overwritten) | The extractor still records `sample_sha256_at_archive` from the live file, so re-running it dirties the tracked fixture — re-run only against the archived review | Restored sample is byte-identical to a fresh generator run (ignoring the `Generated:` line); archive SHA256 `9de5548c…016d` and both tracked fixtures unchanged |
| Test calls the real API with the real `PROCESSED_DIR` → every `pytest` run rewrites `data/processed/thông_tư_88.json` and stamps a **fake** `hitl_approved: true`, so acceptance metrics become order-dependent (same question, two answers) | `backend/tests/test_ocr_endpoints.py` (copies the corpus file into `tmp_path/processed/` + monkeypatches `ocr_endpoints.PROCESSED_DIR`) + `backend/tests/conftest.py::runtime_corpus_must_stay_immutable` (session autouse SHA-256 guard on every `data/processed/*.json`, start + teardown → `pytest.fail`) | None — a test can no longer write the production corpus without failing the whole session | `pytest backend/tests -q` → **536 passed**; corpus hashes identical before/after (5 files) |
| BM25 index and Qdrant store are rebuilt on their own schedule → they keep serving pre-correction OCR text while the corpus is clean, and `index-consistency` (count + id + required field only) still says PASS | Gate `corpus-freshness` (`scripts/audit_corpus_freshness.py`) compares SHA-256 **content** across processed ↔ BM25 ↔ Qdrant payload + the 14 owner-approved damage markers; rebuild scripts are dry-run-by-default with backup and before/after marker delta | None — drift now fails the gate instead of silently serving stale text | Gate PASS: processed 7.335 = bm25 7.335 = qdrant chunk_ids 7.335, `bm25_stale_chunks: 0`, `qdrant_stale_chunks: 0`, `rule_anchors: 3`, all 14 markers 0 in all three layers |
| `rebuild_critical_rules.py` recomputes `order` from the post-append state and the corrector rewrites machine-readable anchor titles → each rebuild churns the corpus hash and silently drifts the index | `scripts/rebuild_critical_rules.py` keeps the existing `order` (idempotent) + `scripts/correct_processed_text.py` never rewrites `title` of a node carrying `metadata.rule_anchor` + `backend/tests/test_correct_processed_text.py::test_rule_anchor_title_is_never_rewritten` | None | `rebuild_critical_rules.py` run twice → corpus hash unchanged; `correct_processed_text.py --dry-run` → 0 field changed on all 5 files |
| The freshness gate compared only the chunk **text** → a `source_tier` / `breadcrumb` / `page_numbers` change in the corpus but not in the index stayed invisible, while `fidelity_gate` reads `source_tier` from the Qdrant payload | `scripts/audit_corpus_freshness.py` compares **12 fields** across processed ↔ BM25 ↔ Qdrant payload (`bm25_field_drift` / `qdrant_field_drift`) and normalises both sides with the **same defaults** the ingest script uses (`"B"`, `"pending_signoff"`) | The gate still does not re-embed to prove the vectors match the text — that is the `vector-audit` gate's job | Gate PASS: `bm25_field_drift: {}`, `qdrant_field_drift: {}` (2026-12-09) |
| A new gate was added to `kit.config.json` but not to the CI `--skip` list → CI (clean checkout, gitignored artifacts absent) would fail the preflight and go red before merge | `.github/workflows/ci.yml` skips `corpus-freshness` (9 gates skipped, 5 run) + `docs/ai-context/TESTING_GUIDE.md` §1 lists the CI-skipped gates | No automated check yet that the gate list and the CI skip list stay in sync — candidate for a `doc-truth` claim | `node scripts/verify.mjs --fast` → 14/14 PASS locally; CI skip list contains `corpus-freshness` |
| The number lock compared the **multiset of digit runs** → a sign flip (`-3D` → `3D`) or a reordering (`10 và 19` → `19 và 10`) passed the guard even though it flips cận/viễn thị and swaps table values | `scripts/correct_processed_text.py` has a **second lock**: the ordered list of signed numeric values must be unchanged (`_signed_values`) + `backend/tests/test_correct_processed_text.py::test_sign_flip_is_blocked_even_when_the_digits_match` / `::test_number_reordering_is_blocked` | None — the owner-approved dictionary triggers neither lock (measured: 0 sign/order change over the 1175 applied fields) | Dry-run on the live corpus → 0 change, 0 violation; replay over the pre-apply backup → 1175 planned changes, 0 violations |
| The runtime corpus and the benchmark/experiment corpus are two different OCR bakes → the same owner-approved dictionary fires on one and not the other, and a "byte-identical to the reviewed output" claim silently only covers part of the corpus | Measured and documented: diff runtime bake (12/01–12/03) vs experiment bake (12/05) → **2794/6790** common nodes differ in source text; scope of the P13 apply re-measured → 970/1172 byte-identical, 202 differ, 3 nodes absent | **Owner decision**: keep the runtime bake (closed data layer) or re-ingest the experiment bake (re-embed + re-canonical + re-measure acceptance) | `docs/ai-context/KNOWN_TRAPS.md` §52; `docs/ROADMAP.md` Phase I "Còn mở" |

A mistake with no mechanical enforcement is allowed temporarily, but must be listed as a gap, not ignored.

---

## 4. Reflect after larger work

For large refactors, migrations, OCR/VLM corrections, or acceptance improvements:

1. List what was unexpectedly slow.
2. List every repeated correction class.
3. Record whether a script, lint rule, gate, or doc should own the correction next time.
4. Propose exactly one concrete archive step:
   - new lint rule
   - new gate
   - new test
   - new skill edit

---

## 5. Tool

Use:

```powershell
backend\.venv\Scripts\python.exe scripts\evaluation\correct_reflect_scan.py
```

Output:

- trap / heading
- detected mechanical enforcement keywords
- gap status
- local evidence JSON under `data/exports/evaluation_local/`

`correct_reflect_scan.py` never modifies docs or data. It only reports what is already enforceable.