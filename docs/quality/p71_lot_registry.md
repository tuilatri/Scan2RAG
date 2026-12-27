# P71.1 — Lô G1 cho lỗi chữ xác nhận (ruling D1 đã ký cho TT106; batch còn lại chờ ruling)

> **Trạng thái 2026-12-18 (sau batch TT106 + hoàn nguyên):** owner đã ký **73 lô / 362 node của `thông_tư_106`**
> (`owner-ruling-2026-12-18-p71-r01`, `signed_by=tuilatri`); **327 lô** của TT88/TT105/TT68 vẫn `status=pending`
> chờ ruling riêng (P71.D2/D3/D4). **Batch TT106 đã được áp rồi hoàn nguyên byte-exact về nền P71**: theo ruling
> owner P71.D2 *"sau đó chạy acceptance 3 lượt, diff vẫn phải rỗng thì mới giữ"* — acceptance của **batch đã ký
> (73 lô / 362 node, index đầy đủ 7176 điểm) FAIL 3/3 lượt**: `answer_diffs` + `citation_diffs` = **AC-26** (citation
> 1 → 3) và **AC-27** (citation 3 → 1) trên cả 3 lượt, trong khi `metric_diffs` = `provider_diffs` = **0** (metrics vẫn
> xanh ⇒ đúng bẫy *"metrics xanh ≠ diff rỗng"*); ở trạng thái 58 lô / 287 node, AC-27 còn lật provider
> `lm_studio_local` → `deterministic_offline` do **timeout LLM cục bộ 105,5 s** khi context có table window ⇒
> `answer_hit` 78/78 → **77/78**, refusal 12/78 → 13/78. ⇒ **không giữ**. Bằng chứng:
> `data/exports/analysis/p71_acceptance_batch73.json` (FAIL 3 lượt), `p71_acceptance_restored.json` (GREEN),
> `p71_batch_verdict.json` + `p71_batch_verdict.log` (orchestrator), `p71_restore_baseline.json` (hoàn nguyên),
> `p71_shadow_compare.json` (cổng shadow). Sau hoàn nguyên: acceptance **diff rỗng** (78/29/68/43, refusal 12/78,
> cloud 0) + `verify --fast` 16/16 + audit lại khớp nền ⇒ trạng thái hiện tại **khớp nền P68 byte-exact**.
> **Áp lại được bằng 1 lệnh** (manifest vẫn giữ `status=approved` của owner):
> `python scripts/patch_p69_text_nodes.py --manifest docs/quality/p71_garble_patch_manifest.json --batch "thông_tư_106" --apply`
> — nhưng **cần ruling mới của owner** vì tiêu chí diff-rỗng không thỏa với batch này (xem `KNOWN_TRAPS` §93–§99).
> Chỉ node `confidence=confirmed` của audit P70.1 mới được sinh lô; tier D (bảng điểm) và node bảng không bao giờ được vá.
>
> **P71.X4 (2026-12-18, plan `121826_52_draft`) — tiêu chí mới đã chốt:** owner đã duyệt phương án **(a) "green-metrics + bounded-diff"**;
> ngân sách drift có chữ ký tại `docs/quality/p71_acceptance_budget.json` (`owner_ruling_ref="ok, bạn tiến hành đi"`,
> `signed_by=tuilatri`): `max_changed_questions = 2`, `max_citation_delta_per_question = 2`,
> `protected_metrics = [answer_hit, semantic_hit, citation_doc_hit, citation_page_hit]`,
> `forbidden_question_ids = ["AC-27"]` (AC-27 mất 2 nguồn trích dẫn ⇒ mất căn cứ pháp lý ⇒ cấm trôi).
> **Trạng thái batch TT106 dưới tiêu chí mới: CHƯA TÁI NGHIỆM THU** ⇒ **corpus vẫn ở nền P71, không có node nào được vá**.
> Lệnh tái nghiệm thu (1 lệnh, có guard + artifact máy-đọc-được):
> `python scripts/p71_acceptance_gate.py --runs 3 --budget docs/quality/p71_acceptance_budget.json`
> (nền đo đã được track tại `docs/quality/acceptance_baselines/` — sha `F20E6EAB…`).
> **Agent không được tự sửa file ngân sách để batch nào pass** (trap §102).
>
> **Cập nhật 2026-12-19 (tái nghiệm thu hoàn tất — ĐÃ GIỮ batch):** nền P68 không tái lập được bằng backend nào còn truy cập được (binary standalone thời P68 đã mất sau restart; LM Studio làm AC-65/AC-27 sai; standalone b13146 ≡ b13368) ⇒ owner đã chọn **re-baseline pin b13146** (`p71_rebaseline_b13146_ruling.json`, nền mới sha `B328EABB…`, gate PASS trực tiếp 3 lượt). Batch TT106 áp lại (73 lô/362 node, BM25 7173, Qdrant 7173+anchors=7176): shadow chỉ flagged AC-26/AC-27/AC-69 (0 `metric_breaking`); acceptance 3 lượt **metrics xanh toàn bộ** (78/78·29/29·68/68·43/43, cloud 0), bounded đúng 2/2 (AC-26, AC-27), vi phạm duy nhất `forbidden_question` AC-27 ⇒ owner đã chọn **except AC-27 cho batch này** (`p71_tt106_batch_ruling.json`: bỏ AC-27 khỏi `forbidden_question_ids`, AC-27 vẫn bị FAIL nếu suy giảm metric protected/vượt bounded) ⇒ rescore **PASS 3/3**. ⇒ **corpus hiện tại ĐÃ VÁ TT106** (362 node); rollback byte-exact vẫn qua snapshot `p71_pre_20261218_012735`. Batch TT88/TT105/TT68 (327 lô) vẫn `pending` chờ P71.D2/D3/D4 — bounded budget lũy tiến so với nền b13146 đã dùng 2/2 ⇒ mỗi batch sau cần ruling + (khả năng cao) nền mới riêng. Agent không tự sửa ngân sách ngoài các amendment có ruling ở trên.
> **Cập nhật nền đo 2026-12-19:** operating point hiện tại đã được promote thành nền riêng `b13146_tt106patched_acceptance1.json` (ruling `p71_post_tt106_baseline_ruling.json`; 3 lượt giống hệt, metrics xanh) và binary b13146 đã được giữ tại `data/tools/llama-b13146/` ngoài Temp. Bounded budget tính lại từ nền này cho batch TT88 (P71.D2) trở đi.
>
> **Batch TT88 tier A — ĐÃ GIỮ (2026-12-19, ruling `p71_d2_tt88_ruling.json`):** áp 154 lô/767 entries → BM25 7173 → Qdrant 7176. Acceptance lần đầu FAIL vì AC-39 lật refusal + đáp án sai ("không có đo huyết áp") do chunk căn cứ `thông_tư_88_chunk_0863` rơi khỏi context. Đã **rollback phẫu thuật 6 lô / 30 node** (`P71-G1-TT88-004`, `005`, `064`, `090`, `091`, `092`) qua 2 vòng, khôi phục context AC-39; gate lại **PASS** (metrics xanh toàn bộ, bounded 2/2 = AC-31, AC-45). Net áp **148 lô / 737 entries**. ⚠️ 6 lô trên vẫn `status=approved` trong manifest (bản ghi chữ ký của owner) nhưng **nội dung đã hoàn nguyên trong corpus — không áp lại** nếu không có ruling mới. Snapshot tiền-TT88: `data/_backup/p71_pre_tt88_20261219_134744/`. Còn lại: TT105 (P71.D3), TT68 (P71.D4) — bounded so với nền hậu-TT106 đã dùng 2/2, cần nền/ruling mới cho đợt sau.
>
> **Batch TT105 — ĐÃ GIỮ (2026-12-20, ruling `p71_d3_tt105_ruling.json`):** nền hậu-TT88 đã promote trước (`b13146_tt88patched_acceptance1.json`). Áp 151 lô/754 entries (103 thuần B + 47 hỗn hợp A+B + 1 thuần A) → BM25 7173 → Qdrant 7176. Gate lần đầu FAIL bounded 3 > 2 (AC-27/31/66; AC-39 về `known_drift` — đáp án đúng nhưng mất citation doc TT88 kỳ vọng, trong exception đã ký). Đã **rollback phẫu thuật 3 lô / 15 node** (`P71-G1-TT105-088`, `115`, `119`); gate lại **PASS** (bounded 2/2 = AC-27, AC-66). Net áp **148 lô / 739 entries**. ⚠️ 3 lô trên vẫn `approved` trong manifest (bản ghi chữ ký) nhưng **đã hoàn nguyên trong corpus — không áp lại** nếu không có ruling mới. Snapshot tiền-TT105: `data/_backup/p71_pre_tt105_20261219_164723/`. Còn lại: TT68 (P71.D4, 22 lô/108 entries) — bounded so với nền hậu-TT88 đã dùng 2/2, cần promote nền hậu-TT105 + ruling riêng.
>
> **Batch TT68 — ĐÃ GIỮ (2026-12-20, ruling `p71_d4_tt68_ruling.json` do agent ghi theo ủy quyền của owner, cần owner xem lại):** promote nền `b13146_post_diopter_rule_acceptance1.json` trước (trạng thái `main` sau PR #83) + snapshot `p71_pre_tt68_20261220_054132`. Áp 22 lô/108 entry (chỉ TT68 đổi) → BM25 7173 → Qdrant 7176. Shadow: 2 câu đổi context (AC-39, AC-45), 0 `metric_breaking`. Acceptance 3 lượt **PASS**, bounded 2/2 (AC-39, AC-45), metrics xanh toàn bộ ⇒ **giữ toàn bộ batch, không cần phẫu thuật**.
>
> **Tổng kết P71 — 400/400 lô manifest đã xử lý:** TT106 73 · TT88 154 · TT105 151 · TT68 22. Net áp sau phẫu thuật = **391 lô / 1954 node** (TT106 73 · TT88 148 · TT105 148 · TT68 22); **9 lô rollback** (`P71-G1-TT88-004/005/064/090/091/092`, `P71-G1-TT105-088/115/119`) vẫn `status=approved` trong manifest (bản ghi chữ ký) nhưng **đã hoàn nguyên trong corpus — không áp lại** nếu không có ruling mới. Snapshot hoàn nguyên từng đợt: `p71_pre_20261218_012735` (trước TT106) · `p71_pre_tt88_20261219_134744` · `p71_pre_tt105_20261219_164723` · `p71_pre_tt68_20261220_054132`. Còn mở ngoài phạm vi lô confirmed: **923 node hoãn** (P71.X2 — cần detector căn theo cả câu), 1822 `ambiguous` + 1977 `unaligned`, VL-1.8 p23/p24.
>
> **P71.X2 pilot (vá theo câu) — PASS, chỉ TT68 (2026-12-20):** sau audit lại, còn **1299** node confirmed / **2415** node có phát hiện (trước khi vá: 3245 / 4270) và **5325** node sạch. Detector mới ở `scripts/analyze_p71_x2_sentence_repair.py` (read-only) canh theo **câu** thay vì theo từ, vì root cause của 923 node bị hoãn là cổng `_context_matches` ±2 từ trượt khi node có nhiều lỗi liên tiếp. **687** node đủ điều kiện sau khi chạy lại cổng provenance của patcher (`new_content` phải là literal trong trang sạch — không nới). Pilot TT68: 4 lô/20 node/80 phát hiện (`risk_class=G2`, manifest draft `p71_x2_manifest_draft.json`, ruling `p71_x2_pilot_ruling.json` do agent ghi theo ủy quyền) → snapshot `p71_pre_x2pilot_20261220_083120` → shadow 1 câu đổi context, 0 `metric_breaking` → acceptance 3 lượt **PASS** (bounded 2/2, refusal **10/78** tốt hơn nền 11/78). **667 node còn lại chưa vá** — cần quyết định riêng sau pilot. tier D luôn loại (0 node tier D trong pilot).
>
> **Mở rộng X2 (ruling `p71_x2_expansion_ruling.json`, theo từng văn bản + snapshot riêng):** **HDCQY** 1 lô/2 node → shadow 0/78, acceptance **PASS**. **TT106** 27 lô/131 node → shadow 4 câu đổi context (0 `metric_breaking`), acceptance **FAIL chỉ vì bounded 5 > 2** (AC-39/41/45/60/65) với **mọi metric xanh** và refusal 10/78 (tốt hơn nền) ⇒ agent ghi ruling `p71_x2_tt106_acceptance_ruling.json` (**đánh dấu cần owner xem lại vì vượt số ngân sách đã ký**), promote nền `b13146_post_x2tt106_acceptance1.json`, **dừng chờ owner trước TT105/TT88**. Tổng đã vá sau X2: **153 node** (TT68 20 · HDCQY 2 · TT106 131) cộng G1 1954 node. Rollback từng đợt: `p71_pre_x2pilot_20261220_083120` · `p71_pre_x2hdcqy_20261220_095505` · `p71_pre_x2tt106_20261220_102100`.
>
> **TT105 (ruling `p71_x2_tt105_acceptance_ruling.json`):** 51 lô/254 node, 0 `validate_lot` refusal, chỉ TT105 đổi → BM25 7173 → Qdrant 7176. Shadow 5 câu đổi context (0 `metric_breaking`); acceptance 3 lượt **FAIL chỉ vì bounded 3 > 2** nhưng **`citation_doc_hit` về 68/68** (AC-39 lật false→true — hết cần exception) và refusal 10/78. Promote nền `b13146_post_x2tt105_acceptance1.json`; **dừng chờ owner trước TT88** (280 node). Tổng đã vá sau X2: **407 node** (TT68 20 · HDCQY 2 · TT106 131 · TT105 254) cộng G1 1954 node. Snapshot bổ sung: `p71_pre_x2tt105_20261220_112424`.
>
> **TT88 chia lô-con (ruling `p71_x2_tt88_subbatch_ruling.json`, builder thêm `--offset/--max-entries`):** **sub-1** (offset 0, 14 lô/70 node) → shadow **0/78**, acceptance **PASS bounded RỖNG** ⇒ cách chia lô-con giữ được tiêu chí đã ký. **sub-2** (offset 70, 14 lô/70 node) → acceptance **FAIL `metric_breaking` thật** (AC-60 mất `citation_doc_hit`+`citation_page_hit`; AC-39 bật refusal; 3/3 lượt đồng nhất) ⇒ **rollback byte-exact** từ `p71_pre_x2tt88sub2_20261220_164108` (12/12 file khớp sha, Qdrant 7176) và gate lại **PASS bounded rỗng**. **Dừng mở rộng theo ruling.** Tổng X2 giữ **477 node** (TT68 20 · HDCQY 2 · TT106 131 · TT105 254 · TT88 sub-1 70) cộng G1 1954 node; còn **140 node** TT88 chưa vá (offset 140/210). Snapshot: `p71_pre_x2tt88sub1_20261220_160258` · `p71_pre_x2tt88sub2_20261220_164108`.
>
> **Sub-3 (lô-con 35 node, owner duyệt tiếp 2026-12-21):** offset 70–105 (nửa đầu khoảng từng FAIL) → 7 lô/35 node, 0 `validate_lot` refusal → acceptance **FAIL `metric_breaking` trên AC-60 duy nhất** (tất định 3/3), AC-39 sạch ⇒ **range hỏng định vị được: offset 70–105, chỉ chạm citation của AC-60**. Rollback byte-exact (`p71_pre_x2tt88sub3_20261220_174817`, 0 sai sha, Qdrant 7176) → gate lại **PASS bounded rỗng**. **Dừng mở rộng**; bản đồ range ghi trong `p71_x2_tt88_subbatch_ruling.json` (`diagnosis_map_2026_12_21`): 0–70 sạch · 70–105 hỏng · 105–140 + 140–280 chưa thử. **Tổng X2 giữ 477 node** (không đổi); 175 node TT88 còn lại.
>
> **Sub-4 (offset 105–140, nửa còn lại) cũng FAIL ⇒ dừng X2:** 7 lô/35 node, 0 refusal, shadow chỉ AC-39, acceptance **FAIL `metric_breaking` trên AC-39** (refusal bật, 3/3) với AC-60 sạch ⇒ **cả hai nửa range 70–140 lật bộ câu, trên hai câu khác nhau**. Rollback byte-exact (`p71_pre_x2tt88sub4_20261221_030124`, 0 sai sha, Qdrant 7176) → gate **PASS**. **Kết luận ghi trong ruling** (`final_diagnosis_2026_12_21`): nguyên nhân là **suy dịch retrieval toàn corpus** (trap §97), không phải một bản vá hỏng ⇒ **dừng X2 tại 477 node**, không chia đôi thêm; hướng corpus tiếp theo là sửa phía retrieval (IDF ổn định / re-ranking aware-vá) trước.
>
> **Sub-5 (offset 140, 35 node) — ĐÃ GIỮ (2026-12-22):** làm batch kiểm chứng A/B cho `BM25_STABLE_IDF`; kết quả A/B **ngược dự đoán** (stable-ON 1 câu đổi vs production 0) nên **không bật mặc định** — xem `ACCEPTANCE_TIMELINE` 2026-12-22. Acceptance trên đúng backend pin **PASS**: bounded chỉ AC-45, metrics 78/78·29/29·68/68·43/43, refusal 10/78, cloud 0. Snapshot `p71_pre_x2tt88sub5_20261222_115446`. **Tổng X2 = 512 node**; còn **105 node** TT88 (offset 175/210).
>
> **Sub-6 (offset 175, 35 node) — ĐÃ GIỮ (2026-12-22):** 7 lô/35 entry, 0 `validate_lot` refusal; shadow **0/78 câu đổi**, 0 `metric_breaking`; acceptance 3 lượt **PASS** (bounded chỉ AC-45, metrics 78/78·29/29·68/68·43/43, refusal 10/78, cloud 0, guard backend xác nhận `b13146-ade310008`). Snapshot `p71_pre_x2tt88sub6_20261222_150317`. **Tổng X2 = 547 node** (G1 1954 + X2 547 = **2501 node** đã vá); còn **70 node** TT88 (offset 210–280, chưa thử). Bản đồ range TT88: 0–70 sạch · 70–140 hỏng (rollback) · 140–175 sạch · 175–210 sạch · 210–280 chưa thử. Vận hành: sau sự cố server chết + khởi động lại sai engine, gate có guard **`backend_mismatch`** (trap §112) — luôn xác minh `build_info` = `b13146-ade310008` trước khi tin verdict.
>
> **Sub-7 (offset 210–245, 35 node) — FAIL `metric_breaking` ⇒ rollback, dừng chuỗi (2026-12-25, ruling `p71_x2_tt88_sub7_ruling.json`):** dry-run builder trên toàn bộ 280 entries TT88: 0 `validate_lot` refusal; áp 7 lô/35 entry → BM25 7173 · Qdrant 7176. Shadow vs capture sub-6: **13/78 câu đổi context** (AC-39 mất chunk TT88, thay bằng chunk TT105). Acceptance 3 lượt **FAIL**: **AC-39 bật refusal cả 3 lượt với provider `lm_studio_local`** — regression thật, cùng dấu hiệu sub-4, không phải timeout ⇒ **rollback byte-exact** từ `p71_pre_x2tt88sub7_20261225_154244` (hashes 13/13 khớp, `audit_index_consistency` PASS). Gate xác nhận sau rollback: 2 lượt sạch đúng metrics nền (**78/78·29/29·68/68·43/43**, refusal 10/78, cloud 0) — AC-39 phục hồi; verdict còn FAIL vì `budget_exceeded` wording 4>2 (drift có từ trước sub7, thuộc quyết absorb chờ owner) và run 3 timeout khi server suy giảm (15,5 token/s). **Tổng X2 giữ 547 node (không đổi)**; còn **140 node** TT88 chưa vá (70–140 hỏng · 210–245 hỏng trên AC-39 · 245–280 chưa thử). ⚠️ 7 lô sub-7 trong manifest vẫn `status=approved` (bản ghi chữ ký) nhưng **nội dung đã hoàn nguyên trong corpus — không áp lại** nếu không có ruling mới. **Dừng chuỗi TT88 tại đây** theo điều kiện dừng trong ruling; thử tiếp 245–280 cần owner quyết hướng retrieval/absorb trước.
>
> **Sub-8 (offset 245, 35 node — lát cuối chưa thử) — ĐÃ GIỮ PASS diff rỗng (2026-12-27, ruling `p71_x2_tt88_sub8_ruling.json`):** snapshot `p71_pre_x2tt88sub8_20261227_062419`; 7 lô/35 entry, 0 `validate_lot` refusal → BM25 7173 · Qdrant 7176; shadow vs capture cùng ngày **0/78 câu đổi**; acceptance 3 lượt **PASS diff rỗng** (78/78·29/29·67/68·43/43, refusal 10/78, cloud 0, ~48 ms) ⇒ **giữ patch**, ghi nền mới `b13146_tt88sub8_acceptance1.json` (sha `E0890311…`) theo absorb-policy đã ratify. **Tổng X2 = 582 node** (G1 1954 + X2 582 = **2536 node** đã vá); còn **105 node** TT88 chưa vá (70–140 + 210–245, cả hai từng rollback 2 lần dưới cơ chế LLM-context cũ — cơ chế lật AC-39 đã gỡ cấu trúc từ bước 1b nhưng thử lại vẫn cần ruling + shadow-first riêng). Bản đồ range TT88: 0–70 sạch · 70–140 hỏng (cũ) · 140–210 sạch · 210–245 hỏng (cũ) · 245–280 sạch (sub-8).
>
> **Sub-9 (offset 105, range 105–140, 35 node — thử lại lát từng FAIL sub-4) — ĐÃ GIỮ PASS diff rỗng (2026-12-27, ruling `p71_x2_tt88_sub9_ruling.json`):** ⚠️ *deviation: plan duyệt thử 210–245 trước (rủi ro thấp hơn); lát này được chạy ngoài thứ tự và deviation được báo owner kèm bằng chứng đầy đủ.* Snapshot `p71_pre_x2tt88sub9_20261227_074306` (29/29 hashes verify trước khi apply); 7 lô/35 entry, 0 `validate_lot` refusal → BM25 7173 · Qdrant 7176 (anchors [7174–7176]) · `audit_index_consistency` PASS; shadow vs capture pre-sub8 **0/78 câu đổi**; acceptance 3 lượt **PASS diff rỗng** (78/78·29/29·67/68·43/43, refusal 10/78, cloud 0, 39.7–66.0 ms) ⇒ **giữ patch**, promote nền `b13146_tt88sub9_acceptance1.json` (sha `51422553…`). Hard sets trên corpus đã vá: **v1 13/13, v2 31/31, v3 25/25 — 0 miss, 0 LLM-path cả 9 lượt**. **Tổng X2 = 617 node** (G1 1954 + X2 617 = **2571 node** đã vá); còn **70 node** TT88 chưa vá (70–105 + 210–245). Bản đồ range TT88: 0–70 sạch · 70–105 hỏng (cũ, rollback 2 lần) · 105–140 sạch (sub-9) · 140–210 sạch · 210–245 hỏng (cũ, rollback 1 lần) · 245–280 sạch (sub-8).
>
> **Sub-10 (offset 210, range 210–245, 35 node — thử lại lát từng FAIL sub-7) — ĐÃ GIỮ PASS diff rỗng (2026-12-27, ruling `p71_x2_tt88_sub10_ruling.json`):** bước 13 theo đúng thứ tự plan duyệt. Snapshot `p71_pre_x2tt88sub10_20261227_140916` (**31/31 hashes verify trước khi apply**); 7 lô/35 entry, 0 `validate_lot` refusal → BM25 7173 · Qdrant 7176 (anchors [7174–7176]) · `audit_index_consistency` PASS; shadow vs capture cùng ngày **0/78 câu đổi** (sub-7 từng **13/78** dưới cơ chế LLM-context cũ); acceptance 3 lượt **PASS diff rỗng** (78/78·29/29·67/68·43/43, refusal 10/78, cloud 0, 66.5–76.1 ms) ⇒ **giữ patch**, promote nền `b13146_tt88sub10_acceptance1.json` (sha `304B0AB5…`). Hard sets: **v1 13/13, v2 31/31, v3 25/25 — 0 miss, 0 LLM-path cả 9 lượt**. **Tổng X2 = 652 node** (G1 1954 + X2 652 = **2606 node** đã vá); còn **35 node** TT88 chưa vá — duy nhất **70–105** (từng rollback 2 lần, lật cả AC-39 lẫn AC-60 dưới cơ chế cũ — lát rủi ro cao nhất còn lại, cần ruling + shadow-first riêng). Bản đồ range TT88: 0–70 sạch · 70–105 hỏng (cũ) · 105–140 sạch (sub-9) · 140–210 sạch · 210–245 sạch (sub-10) · 245–280 sạch (sub-8).
>
> **Sub-11 (offset 70, range 70–105, 35 node — lát cuối, từng FAIL 2 lần sub-2/sub-3) — ĐÃ GIỮ PASS diff rỗng, HOÀN TẤT X2-TT88 280/280 (2026-12-27, ruling `p71_x2_tt88_sub11_ruling.json`):** bước 14, lát rủi ro nhất trên hồ sơ (rollback 2 lần dưới cơ chế cũ: sub-2 lật AC-60 citation + AC-39 refusal; sub-3 lật AC-60). Snapshot `p71_pre_x2tt88sub11_20261227_153034` (**33/33 hashes verify trước khi apply**); 7 lô/35 entry, 0 `validate_lot` refusal → BM25 7173 · Qdrant 7176 (anchors [7174–7176]) · `audit_index_consistency` PASS; shadow vs capture cùng ngày **0/78 câu đổi** — bằng chứng mạnh nhất rằng cơ chế lật chính là định tuyến LLM cũ, không phải nội dung bản vá; acceptance 3 lượt **PASS diff rỗng** (78/78·29/29·67/68·43/43, refusal 10/78, cloud 0, 49.8–51.3 ms) ⇒ **giữ patch**, promote nền `b13146_tt88sub11_acceptance1.json` (sha `60D27401…`). Hard sets: **v1 13/13, v2 31/31, v3 25/25 — 0 miss, 0 LLM-path cả 9 lượt**. **HOÀN TẤT: X2-TT88 280/280 node** (cả 8 sub-batch + 2 lát retry sub-9/sub-11 đều giữ); **toàn bộ X2 eligible set = 687 node đã vá** (TT68 20 · HDCQY 2 · TT106 131 · TT105 254 · TT88 280). **Tổng G1 1954 + X2 687 = 2641 node.** Bản đồ range TT88 cuối cùng: **0–280 SẠCH TOÀN BỘ**. ⚠️ Các manifest sub-2/sub-3/sub-4/sub-7 vẫn giữ `status=approved` (bản ghi chữ ký) nhưng nội dung từng rollback đã được áp lại qua sub-9/sub-11 — không áp trùng các lô đó.

## Phạm vi

| Chỉ số | Giá trị |
|---|---|
| Node runtime | 6624 |
| Node lỗi chữ **xác nhận** | 3245 |
| Node đã có lô P69 (marker set) | 167 |
| Node xác nhận **ngoài** lô P69 | 3078 |
| **Node sinh lô G1** | **1991** |
| Node bị bỏ qua (kèm lý do) | 1254 |
| Số lô | 400 |

## Lý do bỏ qua

| Lý do | Node |
|---|---|
| candidate is not literal in the VL page | 923 |
| already in a P69 lot | 167 |
| candidate equals the current text | 64 |
| tier D (medical point table) | 59 |
| confirmed findings survive the repair (stray-character) | 23 |
| confirmed findings survive the repair (diacritic-mismatch) | 16 |
| word not found in node: MP….…/ | 1 |
| word not found in node: nh | 1 |

## Lô theo văn bản

| Văn bản | Lô | Node |
|---|---|---|
| `thông_tư_105` | 151 | 754 |
| `thông_tư_106` | 73 | 362 |
| `thông_tư_68` | 22 | 108 |
| `thông_tư_88` | 154 | 767 |

## Chi tiết node (theo văn bản)

| Lô | node_id | trang | tier | sửa | lớp |
|---|---|---|---|---|---|
| `P71-G1-TT105-001` | `thông_tư_105_point_32` | 1 | B | `kim`→`kiểm` | runtime,experiment,clean |
| `P71-G1-TT105-001` | `thông_tư_105_point_37` | 1 | B | `nhim`→`nhiệm`; `cúa`→`của`; `t`→`tổ`; `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-001` | `thông_tư_105_text_17` | 1 | B | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-001` | `thông_tư_105_text_19` | 1 | B | `cúa`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-001` | `thông_tư_105_text_20` | 1 | B | `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-002` | `thông_tư_105_text_23` | 1 | A | `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-002` | `thông_tư_105_text_24` | 1 | B | `khóe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-002` | `thông_tư_105_text_3` | 1 | B | `CQNG`→`CỘNG`; `HOI`→`HỘI`; `CHU`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT105-002` | `thông_tư_105_text_35` | 1 | B | `goi`→`gọi`; `phc`→`phục`; `v`→`vụ`; `ti`→`tại`; `ngǔ;`→`ngũ;`; `tuyn`→`tuyển`; `dng`→`dụng` | runtime,experiment,clean |
| `P71-G1-TT105-002` | `thông_tư_105_text_36` | 1 | B | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-003` | `thông_tư_105_text_7` | 1 | B | `DIÈN`→`ĐIỆN` | runtime,experiment,clean |
| `P71-G1-TT105-003` | `thông_tư_105_clause_42` | 2 | B | `k`→`kỳ` | runtime,experiment,clean |
| `P71-G1-TT105-003` | `thông_tư_105_clause_54` | 2 | B | `tuyn`→`tuyển`; `vic`→`việc`; `kim`→`kiểm` | runtime,experiment,clean |
| `P71-G1-TT105-003` | `thông_tư_105_clause_67` | 2 | B | `vic`→`việc` | runtime,experiment,clean |
| `P71-G1-TT105-003` | `thông_tư_105_clause_71` | 2 | B | `Hi`→`Hội`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-004` | `thông_tư_105_clause_75` | 2 | B | `tuyn`→`tuyển`; `vic`→`việc` | runtime,experiment,clean |
| `P71-G1-TT105-004` | `thông_tư_105_text_41` | 2 | A | `Điều`→`điều`; `chinh`→`chỉnh`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-004` | `thông_tư_105_text_43` | 2 | B | `cu`→`cầu`; `đi`→`đối`; `vi`→`với`; `sī`→`sĩ`; `h`→`hạ`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-004` | `thông_tư_105_text_44` | 2 | B | `ngǔ;`→`ngũ;`; `chc`→`chức`; `Quốc`→`quốc`; `chúc`→`chức`; `Quốc`→`quốc` | runtime,experiment,clean |
| `P71-G1-TT105-004` | `thông_tư_105_text_46` | 2 | B | `cp`→`cấp`; `đi`→`đối`; `vói`→`với` | runtime,experiment,clean |
| `P71-G1-TT105-005` | `thông_tư_105_text_47` | 2 | B | `chúc`→`chức`; `chc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-005` | `thông_tư_105_text_49` | 2 | B | `c`→`cơ`; `đon`→`đơn`; `v,`→`vị,`; `đn`→`đến`; `vic`→`việc`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT105-005` | `thông_tư_105_text_55` | 2 | B | `so`→`sơ`; `b`→`bộ`; `đi`→`đối`; `vói`→`với`; `đưc`→`được`; `goi`→`gọi`; `nghīa`→`nghĩa`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT105-005` | `thông_tư_105_text_59` | 2 | B | `lun`→`luận`; `đi`→`đối`; `vi`→`với`; `đuc`→`được`; `goi`→`gọi`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-005` | `thông_tư_105_text_60` | 2 | B | `đng`→`đồng`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT105-006` | `thông_tư_105_text_68` | 2 | B | `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT105-006` | `thông_tư_105_text_69` | 2 | B | `nhm`→`nhằm`; `li`→`lại` | runtime,experiment,clean |
| `P71-G1-TT105-006` | `thông_tư_105_text_73` | 2 | B | `tưng`→`tương`; `đưong`→`đương`; `lp`→`lập`; `đ`→`đề`; `ngh`→`nghị`; `ca`→`của`; `Chú`→`Chủ`; `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT105-006` | `thông_tư_105_text_76` | 2 | B | `đi`→`đối`; `vói`→`với`; `hoc`→`hoặc` | runtime,experiment,clean |
| `P71-G1-TT105-006` | `thông_tư_105_clause_80` | 3 | B | `vic`→`việc`; `hu`→`hậu`; `kim`→`kiểm` | runtime,experiment,clean |
| `P71-G1-TT105-007` | `thông_tư_105_clause_83` | 3 | B | `Hi`→`Hội`; `tuyn`→`tuyển`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-007` | `thông_tư_105_clause_87` | 3 | B | `Hi`→`Hội`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-007` | `thông_tư_105_clause_91` | 3 | B | `tuyn`→`tuyển`; `dng`→`dụng`; `vic`→`việc` | runtime,experiment,clean |
| `P71-G1-TT105-007` | `thông_tư_105_clause_97` | 3 | B | `Hi`→`Hội`; `tuyn`→`tuyển`; `dng`→`dụng`; `Hi`→`Hội`; `đòng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-007` | `thông_tư_105_point_116` | 3 | B | `Tiu`→`Tiêu`; `chun`→`chuẩn`; `Mt`→`Một`; `s`→`số`; `tiu`→`tiêu`; `tuyn`→`tuyển`; `chn`→`chọn` | runtime |
| `P71-G1-TT105-008` | `thông_tư_105_text_105` | 3 | B | `chúc`→`chức`; `Quốc`→`quốc`; `khiu`→`khiếu`; `ni`→`nại`; `v`→`về` | runtime,experiment,clean |
| `P71-G1-TT105-008` | `thông_tư_105_text_111` | 3 | A | `Đt`→`Đạt`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-008` | `thông_tư_105_text_112` | 3 | B | `tu`→`tư` | runtime,experiment,clean |
| `P71-G1-TT105-008` | `thông_tư_105_text_113` | 3 | B | `gi`→`gọi`; `nhp`→`nhập`; `ngǔ`→`ngũ`; `đi`→`đối`; `vói`→`với`; `nghin`→`nghiện`; `cht`→`chất`; `tin`→`tiền`; `cht`→`chất` | runtime,experiment,clean |
| `P71-G1-TT105-008` | `thông_tư_105_text_115` | 3 | B | `ca`→`của`; `phú`→`phủ`; `cht`→`chất`; `tin`→`tiền`; `cht.`→`chất.` | runtime,experiment,clean |
| `P71-G1-TT105-009` | `thông_tư_105_text_82` | 3 | B | `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-009` | `thông_tư_105_text_88` | 3 | B | `hot`→`hoạt`; `đng`→`động`; `đc`→`đốc`; `vin`→`viện`; `lp`→`lập` | runtime,experiment,clean |
| `P71-G1-TT105-009` | `thông_tư_105_text_90` | 3 | B | `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT105-009` | `thông_tư_105_text_92` | 3 | B | `Quân`→`quân`; `đuc`→`được`; `tuyn`→`tuyển`; `dng`→`dụng`; `Hi`→`Hội`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-009` | `thông_tư_105_text_93` | 3 | B | `khe`→`khỏe`; `ca`→`của`; `vin`→`viện`; `nhm`→`nhằm` | runtime,experiment,clean |
| `P71-G1-TT105-010` | `thông_tư_105_text_94` | 3 | B | `cu`→`cầu`; `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `b`→`bộ`; `Quân`→`quân`; `to`→`tạo` | runtime,experiment,clean |
| `P71-G1-TT105-010` | `thông_tư_105_text_96` | 3 | B | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-010` | `thông_tư_105_text_98` | 3 | B | `hot`→`hoạt`; `đng`→`động`; `đc`→`đốc`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-010` | `thông_tư_105_text_99` | 3 | B | `lp`→`lập`; `chi`→`chỉ`; `đo`→`đạo`; `hoc`→`hoặc`; `đè`→`đề`; `ngh`→`nghị`; `phi`→`phối`; `hp`→`hợp`; `ca`→`của`; `Trưng`→`Trưởng`; `(Ch`→`(Chủ`; `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT105-010` | `thông_tư_105_art_144` | 4 | B | `Phưong`→`Phương` | runtime,experiment,clean |
| `P71-G1-TT105-011` | `thông_tư_105_clause_125` | 4 | B | `tiêu`→`Tiêu`; `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `b;`→`bộ;`; `to`→`tạo`; `d`→`dự` | runtime,experiment,clean |
| `P71-G1-TT105-011` | `thông_tư_105_clause_132` | 4 | B | `tiêu`→`Tiêu`; `tuyn`→`tuyển`; `dng`→`dụng` | runtime,experiment,clean |
| `P71-G1-TT105-011` | `thông_tư_105_clause_140` | 4 | B | `Tiu`→`Tiêu`; `chun`→`chuẩn`; `thị`→`thể`; `ti`→`tại`; `mục`→`Mục` | runtime |
| `P71-G1-TT105-011` | `thông_tư_105_clause_142` | 4 | B | `vn`→`vấn`; `đè`→`đề` | runtime,experiment,clean |
| `P71-G1-TT105-011` | `thông_tư_105_clause_145` | 4 | A | `Phưong`→`Phương` | runtime,experiment,clean |
| `P71-G1-TT105-012` | `thông_tư_105_point_121` | 4 | A | `Tiu`→`Tiêu`; `chun`→`chuẩn`; `Đt`→`Đạt`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-012` | `thông_tư_105_point_127` | 4 | A | `tiêu`→`Tiêu`; `Đt`→`Đạt`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-012` | `thông_tư_105_point_129` | 4 | B | `tiêu`→`Tiêu`; `Đi`→`Đối`; `vói`→`với`; `chúc`→`chức`; `b`→`bộ`; `k`→`kỹ`; `thut`→`thuật` | runtime,experiment,clean |
| `P71-G1-TT105-012` | `thông_tư_105_point_134` | 4 | B | `tiêu`→`Tiêu`; `Đt`→`Đạt`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-012` | `thông_tư_105_point_136` | 4 | B | `tiêu`→`Tiêu`; `Đi`→`Đối`; `vói`→`với`; `chúc`→`chức`; `tuyn`→`tuyển`; `dng`→`dụng` | runtime,experiment,clean |
| `P71-G1-TT105-013` | `thông_tư_105_point_147` | 4 | A | `điểm`→`Điểm`; `Chi`→`Chỉ`; `trng`→`trạng`; `rt`→`rất`; `tt;`→`tốt;` | runtime,experiment,clean |
| `P71-G1-TT105-013` | `thông_tư_105_point_148` | 4 | A | `điểm`→`Điểm`; `Chi`→`Chỉ`; `trng`→`trạng`; `tt;`→`tốt;` | runtime,experiment,clean |
| `P71-G1-TT105-013` | `thông_tư_105_point_149` | 4 | A | `trng`→`trạng` | runtime,experiment,clean |
| `P71-G1-TT105-013` | `thông_tư_105_point_150` | 4 | A | `trng`→`trạng` | runtime,experiment,clean |
| `P71-G1-TT105-013` | `thông_tư_105_point_151` | 4 | A | `trng`→`trạng` | runtime,experiment,clean |
| `P71-G1-TT105-014` | `thông_tư_105_point_152` | 4 | A | `trng`→`trạng`; `rt`→`rất` | runtime,experiment,clean |
| `P71-G1-TT105-014` | `thông_tư_105_text_130` | 4 | B | `hp,`→`hẹp,`; `lc`→`lực`; `Quân`→`quân`; `B`→`Bộ` | runtime,experiment,clean |
| `P71-G1-TT105-014` | `thông_tư_105_text_133` | 4 | B | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-014` | `thông_tư_105_text_137` | 4 | B | `nghip`→`nghiệp`; `chúc`→`chức`; `ky`→`kỹ`; `thut`→`thuật` | runtime,experiment,clean |
| `P71-G1-TT105-014` | `thông_tư_105_text_138` | 4 | B | `hp,`→`hẹp,`; `lc`→`lực`; `Quân`→`quân` | runtime,experiment,clean |
| `P71-G1-TT105-015` | `thông_tư_105_clause_153` | 5 | B | `Phuong`→`Phương` | runtime,experiment,clean |
| `P71-G1-TT105-015` | `thông_tư_105_clause_169` | 5 | B | `Ni`→`Nội`; `so`→`sơ`; `tuyn`→`tuyến` | runtime,experiment,clean |
| `P71-G1-TT105-015` | `thông_tư_105_point_156` | 5 | A | `loại`→`Loại`; `Tt`→`Tất`; `c`→`cả`; `chi`→`chỉ`; `tiu`→`tiêu`; `đu`→`đều`; `đt`→`đạt` | runtime,experiment,clean |
| `P71-G1-TT105-015` | `thông_tư_105_point_157` | 5 | A | `loại`→`Loại`; `it`→`ít`; `nht`→`nhất`; `Chỉ`→`chỉ`; `b`→`bị` | runtime,experiment,clean |
| `P71-G1-TT105-015` | `thông_tư_105_point_158` | 5 | A | `loại`→`Loại`; `nht`→`nhất`; `Chỉ`→`chỉ`; `b`→`bị` | runtime,experiment,clean |
| `P71-G1-TT105-016` | `thông_tư_105_point_159` | 5 | A | `Loi`→`Loại`; `nht`→`nhất`; `Chỉ`→`chỉ`; `b`→`bị` | runtime,experiment,clean |
| `P71-G1-TT105-016` | `thông_tư_105_point_160` | 5 | A | `Loi`→`Lợi`; `nht`→`nhất`; `chi`→`chỉ`; `tiu`→`tiêu`; `b`→`bị` | runtime,experiment,clean |
| `P71-G1-TT105-016` | `thông_tư_105_point_161` | 5 | A | `Loi`→`Loại`; `it`→`ít`; `nht`→`nhất`; `Chỉ`→`chỉ`; `b`→`bị` | runtime,experiment,clean |
| `P71-G1-TT105-016` | `thông_tư_105_text_154` | 5 | A | `s`→`số`; `Chỉ`→`chỉ`; `đ`→`để`; `cu`→`cụ`; `th`→`thể` | runtime,experiment,clean |
| `P71-G1-TT105-016` | `thông_tư_105_text_155` | 5 | B | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT105-017` | `thông_tư_105_text_163` | 5 | B | `DÁM`→`ĐẢM` | runtime,experiment,clean |
| `P71-G1-TT105-017` | `thông_tư_105_text_164` | 5 | B | `mục`→`Mục`; `KHÁM`→`KHẤM`; `sức`→`SỨC`; `khỏe`→`KHỎE`; `THŪC`→`THỰC`; `HIĘN`→`HIỆN`; `NGHÃA`→`NGHĨA`; `VU`→`VỤ`; `S`→`SỬ` | runtime |
| `P71-G1-TT105-017` | `thông_tư_105_text_173` | 5 | B | `nhng`→`những`; `min`→`miễn`; `ti`→`tại`; `mục`→`Mục`; `Ph`→`Phụ` | runtime |
| `P71-G1-TT105-017` | `thông_tư_105_text_188` | 5 | A | `Mu`→`Mẫu`; `Ph`→`Phụ`; `luc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-017` | `thông_tư_105_clause_206` | 6 | B | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-018` | `thông_tư_105_clause_214` | 6 | B | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-018` | `thông_tư_105_point_210` | 6 | B | `Tồng`→`Tổng`; `hp,`→`hợp,`; `kt`→`kết`; `qu`→`quả`; `vói`→`với`; `Hi`→`Hội`; `đng`→`đồng`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT105-018` | `thông_tư_105_text_200` | 6 | A | `trưng`→`trường`; `hp`→`hợp`; `th`→`thể`; `cưng`→`cường`; `b,`→`bộ,`; `t`→`tế`; `cp`→`cấp`; `tinh`→`tỉnh` | runtime,experiment,clean |
| `P71-G1-TT105-018` | `thông_tư_105_text_204` | 6 | A | `ti`→`tại`; `Khoản`→`khoản`; `phài`→`phải`; `chng`→`chứng`; `chi`→`chỉ`; `ngh`→`nghề`; `hoc`→`hoặc`; `Giấy`→`giấy`; `ngh`→`nghề` | runtime,experiment,clean |
| `P71-G1-TT105-018` | `thông_tư_105_text_208` | 6 | B | `kt`→`kết`; `lun`→`luận`; `đi`→`đối`; `vi`→`với`; `tng`→`từng`; `đuc`→`được` | runtime,experiment,clean |
| `P71-G1-TT105-019` | `thông_tư_105_text_209` | 6 | B | `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT105-019` | `thông_tư_105_text_211` | 6 | B | `s`→`sự`; `cp`→`cấp`; `huyn`→`huyện`; `tinh,`→`tỉnh,`; `uong`→`ương`; `vit`→`viết` | runtime,experiment,clean |
| `P71-G1-TT105-019` | `thông_tư_105_text_218` | 6 | B | `huóng`→`hướng`; `dn`→`dẫn`; `vè`→`về`; `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-019` | `thông_tư_105_text_219` | 6 | B | `tc`→`tắc`; `vic`→`việc`; `tng`→`từng`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-019` | `thông_tư_105_text_220` | 6 | B | `đng;`→`đồng;`; `hi`→`hội`; `chn`→`chẩn`; `gi`→`gửi`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT105-020` | `thông_tư_105_text_221` | 6 | A | `s`→`sự`; `kim`→`kiểm`; `co`→`ở`; `Sở`→`cơ`; `Y`→`sở`; `tế`→`y`; `trong`→`tế`; `trưng`→`trong`; `hp`→`trường`; `cần`→`hợp`; `thiết;`→`cần`; `trc`→`thiết;`; `tip`→`trực`; `phn`→`tiếp`; `loi`→`phân`; `sc`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-020` | `thông_tư_105_text_222` | 6 | B | `khóe`→`khỏe`; `phiu`→`phiếu`; `t`→`tổ`; `chúc`→`chức`; `nghim`→`nghiệm` | runtime,experiment,clean |
| `P71-G1-TT105-020` | `thông_tư_105_clause_239` | 7 | B | `tc`→`tắc`; `vic`→`việc`; `ca`→`của`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-020` | `thông_tư_105_clause_246` | 7 | B | `Ni`→`Nội`; `súc`→`sức`; `khòe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-020` | `thông_tư_105_point_228` | 7 | B | `Üy`→`Ủy`; `Thung`→`Thường`; `trc,`→`trực,`; `Thu`→`Thư`; `k`→`ký`; `Hi`→`Hội`; `đng`→`đồng`; `nhim`→`nhiệm`; `lp`→`lập`; `d`→`dự` | runtime,experiment,clean |
| `P71-G1-TT105-021` | `thông_tư_105_point_241` | 7 | B | `Trưòng`→`Trường`; `hp`→`hợp`; `ca`→`của`; `Hi`→`Hội`; `đòng`→`đồng`; `thng`→`thống`; `nht`→`nhất`; `vè`→`về` | runtime,experiment,clean |
| `P71-G1-TT105-021` | `thông_tư_105_point_250` | 7 | B | `cn`→`cận`; `thúc`→`thức`; `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-021` | `thông_tư_105_point_258` | 7 | A | `Thời`→`thời`; `đa`→`địa`; `(Ra`→`(Rà`; `lnh`→`lệnh`; `gi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT105-021` | `thông_tư_105_text_227` | 7 | B | `hi`→`hội`; `chn`→`chẩn`; `ch`→`chủ`; `cuc`→`cuộc`; `hop`→`họp`; `Hi`→`Hội`; `đng`→`đồng`; `đuc`→`được`; `y`→`ủy`; `quyn;`→`quyền;` | runtime,experiment,clean |
| `P71-G1-TT105-021` | `thông_tư_105_text_229` | 7 | B | `tng`→`tổng`; `hp`→`hợp`; `quyt`→`quyết`; `phc`→`phục`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT105-022` | `thông_tư_105_text_230` | 7 | B | `chú`→`chủ`; `phi`→`phối`; `hp`→`hợp`; `vi`→`với`; `úy`→`ủy`; `cúa`→`của`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-022` | `thông_tư_105_text_232` | 7 | B | `khe`→`khỏe`; `liu`→`liệu`; `Hi`→`Hội`; `đng`→`đồng`; `khỏe,`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-022` | `thông_tư_105_text_236` | 7 | B | `kt`→`kết`; `lun`→`luận`; `đuc`→`được`; `đ`→`đề`; `xut`→`xuất`; `vói`→`với`; `chú`→`chủ`; `tch`→`tịch`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-022` | `thông_tư_105_text_237` | 7 | B | `đng`→`đồng`; `chi`→`chỉ`; `nghim`→`nghiệm`; `cu`→`cầu`; `đ`→`để`; `kt`→`kết`; `lun`→`luận` | runtime,experiment,clean |
| `P71-G1-TT105-022` | `thông_tư_105_text_242` | 7 | B | `loi`→`loại`; `Hi`→`Hội`; `đng`→`đồng`; `kt`→`kết`; `lun`→`luận`; `phiu`→`phiếu`; `kin`→`ý` | runtime,experiment,clean |
| `P71-G1-TT105-023` | `thông_tư_105_text_245` | 7 | B | `đ`→`đủ`; `bn,`→`bản,`; `ch`→`chữ`; `ca`→`của`; `tng`→`từng`; `Hi`→`Hội`; `đng.`→`đồng.` | runtime,experiment,clean |
| `P71-G1-TT105-023` | `thông_tư_105_text_251` | 7 | B | `chúc`→`chức`; `thn`→`thận`; `đuòng`→`đường` | runtime,experiment,clean |
| `P71-G1-TT105-023` | `thông_tư_105_text_253` | 7 | B | `ső);`→`số);`; `bng`→`ổ`; `tng`→`bụng`; `quát;`→`tổng`; `điện`→`quát;`; `tim;`→`điện`; `X-quang`→`tim;`; `tim`→`X-quang`; `phi`→`tim`; `thng;`→`phổi`; `xét`→`thẳng;`; `nghim`→`xét` | runtime,experiment,clean |
| `P71-G1-TT105-023` | `thông_tư_105_text_254` | 7 | B | `nuc`→`nước`; `tiu`→`tiểu`; `hin`→`hiện`; `Chù`→`Chủ`; `tch`→`tịch`; `Hi`→`Hội`; `đng`→`đồng`; `chi`→`chỉ`; `nghim`→`nghiệm` | runtime,experiment,clean |
| `P71-G1-TT105-023` | `thông_tư_105_text_255` | 7 | B | `cu`→`cầu`; `đ`→`để`; `kt`→`kết`; `lun`→`luận`; `đuc`→`được` | runtime,experiment,clean |
| `P71-G1-TT105-024` | `thông_tư_105_text_262` | 7 | B | `lc`→`lọc`; `thị`→`thể`; `lm`→`lâm`; `nu`→`nếu`; `đt`→`đạt` | runtime,experiment,clean |
| `P71-G1-TT105-024` | `thông_tư_105_text_264` | 7 | B | `úy`→`ủy`; `Hi`→`Hội`; `đng`→`đồng`; `trc`→`trực`; `tip`→`tiếp`; `Hi`→`Hội`; `đng`→`đồng`; `Quyết`→`quyết`; `dng`→`dùng` | runtime,experiment,clean |
| `P71-G1-TT105-024` | `thông_tư_105_clause_290` | 8 | B | `Đi`→`Đối`; `vói`→`với`; `đa`→`địa`; `phưong`→`phương`; `vin`→`viện`; `cp`→`cấp`; `huyn`→`huyện`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-024` | `thông_tư_105_point_270` | 8 | B | `chinh`→`chỉnh`; `Phiu`→`Phiếu`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-024` | `thông_tư_105_point_272` | 8 | B | `Tng`→`Tổng`; `hp,`→`hợp,`; `kt`→`kết`; `quă`→`quả`; `Mu`→`Mẫu` | runtime,experiment,clean |
| `P71-G1-TT105-025` | `thông_tư_105_point_296` | 8 | A | `Hi`→`Hội`; `đng`→`đồng`; `mi`→`mỗi`; `ni`→`nội` | runtime,experiment,clean |
| `P71-G1-TT105-025` | `thông_tư_105_text_267` | 8 | B | `chp`→`chụp`; `phi`→`phổi`; `thng.`→`thẳng.` | runtime,experiment,clean |
| `P71-G1-TT105-025` | `thông_tư_105_text_268` | 8 | B | `tổ`→`Tổ`; `tu`→`tư`; `vn`→`vấn`; `nghim`→`nghiệm`; `ca`→`của`; `Luật`→`luật`; `v`→`về` | runtime,experiment,clean |
| `P71-G1-TT105-025` | `thông_tư_105_text_269` | 8 | B | `chng`→`chống`; `đi`→`đối`; `vi`→`với`; `trưòng`→`trường`; `hp`→`hợp`; `đt`→`đạt` | runtime,experiment,clean |
| `P71-G1-TT105-025` | `thông_tư_105_text_275` | 8 | A | `hng`→`hằng`; `chinh`→`chỉnh` | runtime,experiment,clean |
| `P71-G1-TT105-026` | `thông_tư_105_text_278` | 8 | A | `thun`→`thuận`; `li`→`lợi`; `ngui`→`người`; `bào`→`bảo`; `đàm`→`đảm`; `đú`→`đủ`; `Điều`→`điều`; `kin`→`kiện`; `ti`→`tối`; `thiếu`→`thiểu`; `đ`→`để`; `đi`→`đối`; `vói`→`với` | runtime,experiment,clean |
| `P71-G1-TT105-026` | `thông_tư_105_text_282` | 8 | B | `sán`→`sản`; `ph`→`phụ`; `phái`→`phải`; `đám`→`đảm`; `bǎo`→`bảo`; `n`→`ồn` | runtime,experiment,clean |
| `P71-G1-TT105-026` | `thông_tư_105_text_286` | 8 | B | `kt`→`kết`; `lun.`→`luận.`; `nghim,`→`nghiệm,`; `chp`→`chụp`; `b`→`bố`; `vc`→`vực`; `nhung`→`nhưng`; `phi`→`phải`; `bo`→`bảo`; `đm`→`đảm` | runtime,experiment,clean |
| `P71-G1-TT105-026` | `thông_tư_105_text_291` | 8 | A | `chu`→`chịu`; `nhim`→`nhiệm`; `ni`→`nội`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-026` | `thông_tư_105_clause_302` | 9 | A | `Nhng`→`Những`; `cn`→`cần` | runtime,experiment,clean |
| `P71-G1-TT105-027` | `thông_tư_105_clause_322` | 9 | B | `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `tinh`→`tỉnh`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT105-027` | `thông_tư_105_clause_325` | 9 | B | `cu`→`cầu`; `Két`→`Kết`; `lun`→`luận`; `phǎi`→`phải`; `rő`→`rõ`; `trng`→`trạng` | runtime,experiment,clean |
| `P71-G1-TT105-027` | `thông_tư_105_point_303` | 9 | B | `Trưng`→`Trường`; `hp`→`hợp`; `mục`→`mắc`; `cp`→`cấp`; `th`→`thể`; `gim`→`giảm` | runtime |
| `P71-G1-TT105-027` | `thông_tư_105_point_316` | 9 | B | `Trưng`→`Trường`; `hp`→`hợp`; `mục`→`mắc`; `Bệnh`→`bệnh`; `đuc`→`được`; `mục`→`Mục` | runtime |
| `P71-G1-TT105-027` | `thông_tư_105_point_329` | 9 | B | `Đon`→`Đơn`; `đ`→`đề`; `ngh`→`nghị`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-028` | `thông_tư_105_text_306` | 9 | B | `cnh`→`cạnh`; `th`→`thể`; `bng`→`bằng`; `tù`→`từ`; `t`→`tế`; `gia`→`giữa`; `ngoc`→`ngoặc`; `đon).`→`đơn).`; `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT105-028` | `thông_tư_105_text_308` | 9 | B | `loi`→`loại`; `súc`→`sức`; `khòe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-028` | `thông_tư_105_text_310` | 9 | B | `đng`→`đồng`; `gi`→`gửi`; `tói`→`tới`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-028` | `thông_tư_105_text_311` | 9 | B | `co`→`cơ`; `Sở`→`sở`; `Y`→`y`; `đ`→`để`; `kt`→`kết`; `lun`→`luận`; `ti`→`tối`; `phài`→`phải`; `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT105-028` | `thông_tư_105_text_312` | 9 | A | `lun`→`luận`; `chi`→`chỉ`; `trưng`→`trường`; `hp`→`hợp` | runtime,experiment,clean |
| `P71-G1-TT105-029` | `thông_tư_105_text_315` | 9 | A | `tri`→`trị` | runtime,experiment,clean |
| `P71-G1-TT105-029` | `thông_tư_105_text_317` | 9 | A | `Ph`→`Phụ`; `luc`→`lục`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-029` | `thông_tư_105_text_318` | 9 | B | `đy`→`đầy`; `đú,`→`đủ,`; `din`→`diện`; `chc`→`chức`; `b`→`bị`; `Bệnh`→`bệnh`; `ành`→`ảnh`; `hưng`→`hưởng`; `đn`→`đến`; `khà`→`khả` | runtime,experiment,clean |
| `P71-G1-TT105-029` | `thông_tư_105_text_319` | 9 | B | `luyn`→`luyện`; `tp`→`tập`; `s,`→`sự,`; `đng,`→`động,`; `hot,`→`hoạt,`; `lung`→`lượng`; `tin`→`tiến`; `trin`→`triển` | runtime,experiment,clean |
| `P71-G1-TT105-029` | `thông_tư_105_text_323` | 9 | B | `s`→`sự`; `khiu`→`khiếu`; `ni`→`nại`; `đn`→`đến`; `súc`→`sức`; `khòe`→`khỏe`; `ca`→`của`; `đuc`→`được`; `gi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT105-030` | `thông_tư_105_text_326` | 9 | B | `Bệnh`→`bệnh`; `mục`→`Mục`; `mục`→`Mục`; `Ph`→`Phụ`; `lc`→`lục` | runtime |
| `P71-G1-TT105-030` | `thông_tư_105_text_333` | 9 | B | `khóe`→`khỏe`; `hoc`→`hoặc`; `Phiu`→`Phiếu` | runtime,experiment,clean |
| `P71-G1-TT105-030` | `thông_tư_105_text_336` | 9 | B | `cp`→`cấp`; `tinh`→`tỉnh`; `phi`→`phải`; `kt`→`kết`; `lun`→`luận`; `dn`→`dân`; `thc`→`thực` | runtime,experiment,clean |
| `P71-G1-TT105-030` | `thông_tư_105_clause_356` | 10 | B | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-030` | `thông_tư_105_clause_362` | 10 | B | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-031` | `thông_tư_105_point_347` | 10 | B | `Chú`→`Chủ`; `tch`→`tịch`; `Hi`→`Hội`; `ni`→`nội`; `hoc`→`hoặc`; `ngoi`→`ngoại` | runtime,experiment,clean |
| `P71-G1-TT105-031` | `thông_tư_105_point_348` | 10 | B | `y`→`Ủy`; `Thưòng`→`Thường`; `trc`→`trực`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng`; `hoc`→`hoặc` | runtime,experiment,clean |
| `P71-G1-TT105-031` | `thông_tư_105_point_375` | 10 | B | `y`→`Ủy`; `Thung`→`Thường`; `trc,`→`trực,`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng`; `nhim`→`nhiệm`; `lp`→`lập`; `d`→`dự` | runtime,experiment,clean |
| `P71-G1-TT105-031` | `thông_tư_105_text_346` | 10 | B | `tưong`→`tương` | runtime,experiment,clean |
| `P71-G1-TT105-031` | `thông_tư_105_text_349` | 10 | B | `cúa`→`của`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT105-032` | `thông_tư_105_text_351` | 10 | B | `cưòng;`→`cường;`; `b`→`bộ`; `hoc`→`hoặc`; `co`→`cơ`; `s`→`sở` | runtime,experiment,clean |
| `P71-G1-TT105-032` | `thông_tư_105_text_352` | 10 | B | `đa`→`địa`; `ca`→`của`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT105-032` | `thông_tư_105_text_354` | 10 | A | `ti`→`tại`; `Khoản`→`khoản`; `chúng`→`chứng`; `chi`→`chỉ`; `ngh`→`nghề`; `hoc`→`hoặc`; `Giấy`→`giấy`; `ngh`→`nghề` | runtime,experiment,clean |
| `P71-G1-TT105-032` | `thông_tư_105_text_355` | 10 | B | `hp`→`hợp`; `vói`→`với`; `ca`→`của`; `Luật`→`luật`; `v`→`về` | runtime,experiment,clean |
| `P71-G1-TT105-032` | `thông_tư_105_text_358` | 10 | B | `kt`→`kết`; `lun`→`luận`; `đi`→`đối`; `vói`→`với`; `tng`→`từng`; `chin`→`chiến`; `mói`→`mới`; `nhp`→`nhập` | runtime,experiment,clean |
| `P71-G1-TT105-033` | `thông_tư_105_text_361` | 10 | B | `nhn`→`nhận`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT105-033` | `thông_tư_105_text_366` | 10 | B | `dng,`→`dựng,`; `ph`→`phổ`; `bin`→`biến`; `ké`→`kế`; `hoch`→`hoạch`; `hưóng`→`hướng`; `dn`→`dẫn` | runtime,experiment,clean |
| `P71-G1-TT105-033` | `thông_tư_105_text_367` | 10 | B | `vè`→`về`; `chúc`→`chức`; `tc`→`tắc`; `vic,`→`việc,` | runtime,experiment,clean |
| `P71-G1-TT105-033` | `thông_tư_105_text_368` | 10 | B | `cá`→`các`; `Hi`→`Hội`; `đng;`→`đồng;`; `t`→`tổ`; `chúc`→`chức`; `hi`→`hội`; `chn`→`chẩn`; `gi`→`gửi`; `chin`→`chiến`; `sǐ`→`sĩ` | runtime,experiment,clean |
| `P71-G1-TT105-033` | `thông_tư_105_text_369` | 10 | A | `mói`→`mới`; `nhp`→`nhập`; `ngǔ`→`ngũ`; `kim`→`kiểm`; `co`→`ở`; `Sở`→`cơ`; `Y`→`sở`; `tế`→`y`; `khi`→`tế`; `cần`→`khi`; `thiết;`→`cần`; `phân`→`thiết;`; `loại`→`phân`; `sức`→`loại`; `khỏe`→`sức`; `và`→`khỏe`; `ký`→`và` | runtime,experiment,clean |
| `P71-G1-TT105-034` | `thông_tư_105_text_370` | 10 | B | `phiu`→`phiếu`; `hp`→`họp`; `nghim`→`nghiệm` | runtime,experiment,clean |
| `P71-G1-TT105-034` | `thông_tư_105_text_372` | 10 | B | `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT105-034` | `thông_tư_105_text_374` | 10 | B | `hi`→`hội`; `chn;`→`chẩn;`; `t`→`tổ`; `chúc`→`chức`; `hop`→`họp`; `Hi`→`Hội`; `đng`→`đồng`; `y`→`ủy`; `quyn;`→`quyền;` | runtime,experiment,clean |
| `P71-G1-TT105-034` | `thông_tư_105_text_376` | 10 | B | `tng`→`tổng`; `hp`→`hợp`; `quyt`→`quyết`; `thu,`→`thuốc,`; `vt`→`vật`; `tu`→`tư`; `phuc`→`phục`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT105-034` | `thông_tư_105_art_401` | 11 | B | `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-035` | `thông_tư_105_clause_383` | 11 | B | `tc`→`tắc`; `vic`→`việc`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT105-035` | `thông_tư_105_clause_385` | 11 | B | `Ni`→`Nội` | runtime,experiment,clean |
| `P71-G1-TT105-035` | `thông_tư_105_clause_407` | 11 | B | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `đi`→`đối` | runtime,experiment,clean |
| `P71-G1-TT105-035` | `thông_tư_105_clause_411` | 11 | B | `H`→`Hồ` | runtime,experiment,clean |
| `P71-G1-TT105-035` | `thông_tư_105_point_391` | 11 | B | `Phiu`→`Phiếu`; `Mu`→`Mẫu` | runtime,experiment,clean |
| `P71-G1-TT105-036` | `thông_tư_105_point_393` | 11 | B | `Tồng`→`Tổng`; `hp,`→`hợp,`; `kt`→`kết`; `quă`→`quả` | runtime,experiment,clean |
| `P71-G1-TT105-036` | `thông_tư_105_point_412` | 11 | B | `Đon`→`Đơn`; `đ`→`đề`; `ngh`→`nghị`; `ca`→`của`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-036` | `thông_tư_105_point_414` | 11 | B | `bn`→`bản`; `đ`→`đề`; `nghi`→`nghị`; `ca`→`của`; `chì`→`chỉ`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhân` | runtime,experiment,clean |
| `P71-G1-TT105-036` | `thông_tư_105_text_381` | 11 | B | `nghim`→`nghiệm`; `cu`→`cầu`; `đ`→`để`; `kt`→`kết`; `lun`→`luận` | runtime,experiment,clean |
| `P71-G1-TT105-036` | `thông_tư_105_text_382` | 11 | B | `hi`→`hội`; `chn`→`chẩn`; `hp`→`họp`; `Hi`→`Hội`; `đuc`→`được`; `triu`→`triệu`; `tp.`→`tập.` | runtime,experiment,clean |
| `P71-G1-TT105-037` | `thông_tư_105_text_394` | 11 | A | `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục`; `này.`→`này;` | runtime,experiment,clean |
| `P71-G1-TT105-037` | `thông_tư_105_text_404` | 11 | B | `vin`→`viện`; `tuyn`→`tuyến`; `ca`→`của`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận`; `tin`→`tiến` | runtime,experiment,clean |
| `P71-G1-TT105-037` | `thông_tư_105_text_405` | 11 | B | `khiu`→`khiếu`; `ni`→`nại`; `v`→`về`; `cúa`→`của`; `chin`→`chiến`; `sǐ`→`sĩ`; `mói`→`mới`; `nhp`→`nhập`; `ngǔ`→`ngũ`; `đ`→`đề`; `ngh`→`nghị`; `cúa`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-037` | `thông_tư_105_text_408` | 11 | B | `tung`→`tượng`; `tr`→`trở`; `Bc;`→`Bắc;`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-037` | `thông_tư_105_text_409` | 11 | B | `bệnh`→`Bệnh`; `vin`→`viện`; `đi`→`đối`; `tưng`→`tượng`; `tr`→`trở` | runtime,experiment,clean |
| `P71-G1-TT105-038` | `thông_tư_105_clause_421` | 12 | B | `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `hoc`→`hoặc` | runtime,experiment,clean |
| `P71-G1-TT105-038` | `thông_tư_105_clause_438` | 12 | B | `Phiu`→`Phiếu`; `chi`→`chỉ`; `tr`→`trị` | runtime,experiment,clean |
| `P71-G1-TT105-038` | `thông_tư_105_point_426` | 12 | B | `Phn`→`Phần`; `so`→`sơ`; `yu`→`yếu`; `Lệch`→`lịch`; `tin`→`tiền`; `s`→`sử`; `Bệnh`→`bệnh`; `hn`→`Phần`; `so`→`sơ`; `yu`→`yếu`; `Lệch`→`lịch`; `Chi`→`Chỉ` | runtime,experiment,clean |
| `P71-G1-TT105-038` | `thông_tư_105_point_429` | 12 | B | `Phn`→`Phần`; `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT105-038` | `thông_tư_105_point_436` | 12 | B | `xut`→`xuất`; `ngǔ,`→`ngũ,`; `phiu`→`phiếu`; `li`→`lại`; `Chi`→`Chỉ` | runtime,experiment,clean |
| `P71-G1-TT105-039` | `thông_tư_105_point_440` | 12 | B | `Vit`→`Viết`; `bng`→`bằng`; `hoc`→`hoặc`; `đuc`→`được`; `vit`→`viết`; `bng`→`bằng` | runtime |
| `P71-G1-TT105-039` | `thông_tư_105_point_442` | 12 | B | `đy`→`đầy`; `đ`→`đủ`; `ni`→`nội`; `phiu`→`phiếu` | runtime,experiment,clean |
| `P71-G1-TT105-039` | `thông_tư_105_point_443` | 12 | B | `Hi`→`Hội`; `đng`→`đồng`; `nghīa`→`nghĩa`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT105-039` | `thông_tư_105_text_422` | 12 | B | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `kt`→`kết`; `lun`→`luận`; `cui`→`cuối` | runtime,experiment,clean |
| `P71-G1-TT105-039` | `thông_tư_105_text_423` | 12 | B | `v`→`về`; `khiu`→`khiếu`; `ni`→`nại`; `ca`→`của`; `chin`→`chiến`; `mi`→`mới` | runtime,experiment,clean |
| `P71-G1-TT105-040` | `thông_tư_105_text_427` | 12 | B | `s`→`sự`; `cp`→`cấp`; `chu`→`chịu`; `nhim;`→`nhiệm;`; `tin`→`tiền`; `s`→`sử`; `Bệnh`→`bệnh`; `Trm`→`Trạm`; `t`→`tế`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT105-040` | `thông_tư_105_text_428` | 12 | B | `chu`→`chịu`; `nhim;`→`nhiệm.` | runtime,experiment,clean |
| `P71-G1-TT105-040` | `thông_tư_105_text_430` | 12 | B | `huyn`→`huyện`; `chu`→`chịu`; `nhim.`→`nhiệm.` | runtime,experiment,clean |
| `P71-G1-TT105-040` | `thông_tư_105_text_433` | 12 | B | `s`→`sự`; `cp`→`cấp`; `huyn`→`huyện` | runtime,experiment,clean |
| `P71-G1-TT105-040` | `thông_tư_105_text_435` | 12 | B | `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận`; `ti`→`tại`; `tuyn`→`tuyến`; `đưong;`→`đương;` | runtime,experiment,clean |
| `P71-G1-TT105-041` | `thông_tư_105_text_437` | 12 | B | `s`→`sự`; `cp`→`cấp`; `huyn`→`huyện`; `quán`→`quản`; `lý.`→`lý;` | runtime,experiment,clean |
| `P71-G1-TT105-041` | `thông_tư_105_text_449` | 12 | A | `dú`→`đủ`; `ti`→`tại`; `chinh`→`chỉnh`; `phiu`→`phiếu`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-041` | `thông_tư_105_clause_462` | 13 | B | `Mi`→`Mọi`; `trưc`→`trước`; `tr`→`trở`; `vè`→`về`; `đa`→`địa`; `phung`→`phương`; `(xut`→`(xuất`; `ngū,`→`ngũ,`; `phc`→`phục` | runtime,experiment,clean |
| `P71-G1-TT105-041` | `thông_tư_105_clause_478` | 13 | B | `lnh`→`lệnh`; `đng`→`động`; `Chi`→`Chỉ`; `s`→`sự`; `cp`→`cấp`; `huyn`→`huyện`; `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT105-041` | `thông_tư_105_clause_487` | 13 | B | `Ni`→`Nội`; `kim`→`kiểm` | runtime,experiment,clean |
| `P71-G1-TT105-042` | `thông_tư_105_point_489` | 13 | B | `Kim`→`Kiem`; `th`→`thẻ` | runtime,experiment,clean |
| `P71-G1-TT105-042` | `thông_tư_105_text_464` | 13 | B | `khe`→`khỏe`; `ky`→`kỳ`; `đ`→`để`; `luu`→`lưu`; `h`→`hồ`; `so`→`sơ`; `v`→`về`; `đa`→`địa`; `phuong,`→`phương,` | runtime,experiment,clean |
| `P71-G1-TT105-042` | `thông_tư_105_text_477` | 13 | B | `cht`→`chặt`; `ch`→`chẽ`; `cúa`→`của`; `bị.`→`bị,` | runtime,experiment,clean |
| `P71-G1-TT105-042` | `thông_tư_105_clause_502` | 14 | B | `so`→`sơ`; `tuyn`→`tuyển`; `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT105-042` | `thông_tư_105_clause_516` | 14 | B | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT105-043` | `thông_tư_105_clause_523` | 14 | B | `nhiệm`→`Nhiệm`; `ca`→`của`; `tc`→`tắc`; `vic`→`việc`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-043` | `thông_tư_105_clause_525` | 14 | B | `Ni`→`Nội`; `t`→`tổ`; `chúc`→`chức`; `so`→`sơ`; `tuyn`→`tuyển`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-043` | `thông_tư_105_point_490` | 14 | B | `mụch,`→`mạch,`; `huyt`→`huyết` | runtime |
| `P71-G1-TT105-043` | `thông_tư_105_point_491` | 14 | B | `hin`→`hiện`; `v`→`về`; `ni`→`nội`; `ngoi`→`ngoại` | runtime,experiment,clean |
| `P71-G1-TT105-043` | `thông_tư_105_point_493` | 14 | B | `k`→`kế`; `hoch`→`hoạch`; `hun`→`huấn`; `luyn`→`luyện`; `T`→`Tổ`; `kim`→`kiểm`; `lp`→`lập` | runtime,experiment,clean |
| `P71-G1-TT105-044` | `thông_tư_105_point_498` | 14 | B | `Tng`→`Tổng`; `hp,`→`hợp,`; `thng`→`thống`; `kt`→`kết`; `qu`→`quả`; `Mu`→`Mẫu`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-044` | `thông_tư_105_text_494` | 14 | B | `phiu`→`phiếu`; `kim`→`kiểm`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-044` | `thông_tư_105_text_497` | 14 | A | `Đièu`→`Điều` | runtime,experiment,clean |
| `P71-G1-TT105-044` | `thông_tư_105_text_504` | 14 | B | `hoc`→`hoặc`; `đon`→`đơn`; `v`→`vị` | runtime,experiment,clean |
| `P71-G1-TT105-044` | `thông_tư_105_text_508` | 14 | B | `đa`→`địa`; `hoc`→`hoặc`; `v`→`vị` | runtime,experiment,clean |
| `P71-G1-TT105-045` | `thông_tư_105_text_509` | 14 | B | `đa`→`địa`; `hoc`→`hoặc`; `phn`→`phần`; `Hi`→`Hội`; `đng`→`đồng`; `gm:`→`gồm:`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-045` | `thông_tư_105_text_510` | 14 | B | `đc`→`đốc`; `vin`→`viện`; `Hi`→`Hội`; `đng`→`đồng`; `đc`→`đốc`; `ph`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT105-045` | `thông_tư_105_text_511` | 14 | B | `ca`→`của`; `vin`→`viện`; `y`→`Ủy`; `Thuòng`→`Thường`; `trc`→`trực`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-045` | `thông_tư_105_text_513` | 14 | B | `úy`→`ủy`; `Hi`→`Hội`; `đng`→`đồng`; `b,`→`bộ,`; `cúa`→`của`; `vin`→`viện`; `đm`→`đảm` | runtime,experiment,clean |
| `P71-G1-TT105-045` | `thông_tư_105_text_520` | 14 | B | `cp`→`cấp`; `huyn`→`huyện`; `đi`→`đối`; `vói`→`với`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-046` | `thông_tư_105_clause_530` | 15 | B | `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-046` | `thông_tư_105_clause_544` | 15 | B | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-046` | `thông_tư_105_clause_549` | 15 | B | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-046` | `thông_tư_105_point_532` | 15 | B | `phn`→`phần`; `Hi`→`Hội`; `đng`→`đồng`; `súc`→`sức`; `khòe`→`khỏe`; `đc`→`đốc`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-046` | `thông_tư_105_point_535` | 15 | B | `Hi`→`Hội`; `đng`→`đồng`; `đc`→`đốc`; `hoc`→`hoặc`; `đc`→`đốc`; `vin`→`viện`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT105-047` | `thông_tư_105_point_536` | 15 | B | `Chù`→`Chủ`; `tch`→`tịch`; `Hi`→`Hội`; `đng:`→`đồng:`; `Hi`→`Hội`; `đng`→`đồng`; `thưng`→`thường`; `trc`→`trực`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT105-047` | `thông_tư_105_point_539` | 15 | B | `y`→`Ủy`; `Thung`→`Thường`; `trc`→`trực`; `Thu`→`Thư`; `Hi`→`Hội`; `chi`→`chỉ`; `hoc`→`hoặc`; `b`→`bộ` | runtime,experiment,clean |
| `P71-G1-TT105-047` | `thông_tư_105_point_541` | 15 | B | `y`→`ủy`; `Hi`→`Hội`; `đng`→`đồng`; `b,`→`bộ,`; `ca`→`của`; `vin`→`viện`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT105-047` | `thông_tư_105_point_547` | 15 | B | `Tồng`→`Tổng`; `hp,`→`hợp,`; `kt`→`kết`; `qu`→`quả`; `h`→`hồ`; `so`→`sơ` | runtime,experiment,clean |
| `P71-G1-TT105-047` | `thông_tư_105_point_562` | 15 | A | `Chú`→`Chủ`; `tch`→`tịch`; `Hi`→`Hội`; `đng:`→`đồng:`; `tuyn`→`tuyển`; `nhâp`→`nhập` | runtime,experiment,clean |
| `P71-G1-TT105-048` | `thông_tư_105_text_528` | 15 | A | `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-048` | `thông_tư_105_text_533` | 15 | B | `Quyết`→`quyết`; `lp,`→`lập,`; `b,`→`bộ,`; `ca`→`của`; `vin`→`viện`; `Chù`→`Chủ`; `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT105-048` | `thông_tư_105_text_534` | 15 | B | `(ph`→`(phụ`; `trưng`→`trường`; `sự;`→`sự` | runtime,experiment,clean |
| `P71-G1-TT105-048` | `thông_tư_105_text_538` | 15 | B | `trưng`→`trường`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT105-048` | `thông_tư_105_text_546` | 15 | B | `kt`→`kết`; `lun`→`luận`; `tuyn`→`tuyển`; `nhp`→`nhập`; `hc`→`học`; `ti`→`tại`; `truòng;`→`trường;` | runtime,experiment,clean |
| `P71-G1-TT105-049` | `thông_tư_105_text_548` | 15 | B | `Hi`→`Hội`; `ca`→`của`; `trưng.`→`trường.` | runtime,experiment,clean |
| `P71-G1-TT105-049` | `thông_tư_105_text_552` | 15 | B | `đng`→`động`; `cúa`→`của`; `Hi`→`Hội`; `đng,`→`đồng,`; `dng,`→`dựng,`; `ph`→`phổ`; `bin`→`biến`; `ké`→`kế`; `hoch`→`hoạch`; `huóng`→`hướng` | runtime,experiment,clean |
| `P71-G1-TT105-049` | `thông_tư_105_text_553` | 15 | B | `dn`→`dẫn`; `v`→`về`; `chc`→`chức`; `tc`→`tắc` | runtime,experiment,clean |
| `P71-G1-TT105-049` | `thông_tư_105_text_554` | 15 | B | `vic,`→`việc,`; `Hi`→`Hội`; `đng;`→`đồng;`; `t`→`tổ`; `chúc`→`chức`; `hi`→`hội`; `chn`→`chẩn`; `gi`→`gửi` | runtime,experiment,clean |
| `P71-G1-TT105-049` | `thông_tư_105_text_555` | 15 | A | `kim`→`kiểm`; `co`→`ở`; `Sở`→`cơ`; `Y`→`sở`; `tế`→`y`; `khác`→`tế`; `khi`→`khác`; `cần`→`khi`; `thiết;`→`cần`; `phân`→`thiết;`; `loại`→`phân`; `sức`→`loại`; `khỏe`→`sức`; `và`→`khỏe`; `ký`→`và`; `vào`→`ký`; `phiu`→`vào` | runtime,experiment,clean |
| `P71-G1-TT105-050` | `thông_tư_105_text_556` | 15 | B | `t`→`tổ`; `chúc`→`chức`; `hp`→`họp`; `nghim`→`nghiệm`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-050` | `thông_tư_105_text_557` | 15 | B | `khe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-050` | `thông_tư_105_text_564` | 15 | B | `kt`→`kết`; `lun`→`luận` | runtime,experiment,clean |
| `P71-G1-TT105-050` | `thông_tư_105_clause_575` | 16 | B | `tác`→`tắc`; `vic`→`việc`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-050` | `thông_tư_105_clause_577` | 16 | B | `Ni`→`Nội`; `t`→`tổ`; `chúc`→`chức`; `đi`→`đối` | runtime,experiment,clean |
| `P71-G1-TT105-051` | `thông_tư_105_clause_586` | 16 | B | `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `tinh`→`tỉnh` | runtime,experiment,clean |
| `P71-G1-TT105-051` | `thông_tư_105_clause_601` | 16 | B | `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-051` | `thông_tư_105_point_565` | 16 | B | `y`→`Ủy`; `Thưng`→`Thường`; `trc`→`trực`; `Thu`→`Thư`; `Hi`→`Hội`; `nhim`→`nhiệm`; `lp`→`lập`; `d`→`dự` | runtime,experiment,clean |
| `P71-G1-TT105-051` | `thông_tư_105_point_587` | 16 | B | `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `tinh`→`tỉnh` | runtime,experiment,clean |
| `P71-G1-TT105-051` | `thông_tư_105_point_602` | 16 | B | `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của`; `bệnh`→`Bệnh`; `vin`→`viện`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-052` | `thông_tư_105_text_568` | 16 | B | `liu`→`liệu`; `Hi`→`Hội`; `đng`→`đồng`; `hi`→`hội`; `chn`→`chẩn`; `hop`→`họp` | runtime,experiment,clean |
| `P71-G1-TT105-052` | `thông_tư_105_text_572` | 16 | B | `lung`→`lượng`; `kt`→`kết`; `lun`→`luận`; `đuc`→`được`; `đ`→`đề`; `xut`→`xuất`; `vi`→`với`; `chú`→`chủ`; `tch`→`tịch` | runtime,experiment,clean |
| `P71-G1-TT105-052` | `thông_tư_105_text_574` | 16 | B | `khóe`→`khỏe`; `đưc`→`được`; `hi`→`hội`; `chn`→`chẩn`; `hp`→`họp`; `Hi`→`Hội`; `đưc`→`được`; `triu`→`triệu`; `tp.`→`tập.` | runtime,experiment,clean |
| `P71-G1-TT105-052` | `thông_tư_105_text_580` | 16 | B | `Ph`→`Phụ`; `lc`→`lục`; `thng`→`thống`; `ti`→`tại`; `Mu`→`Mẫu`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-052` | `thông_tư_105_text_583` | 16 | B | `tuyn`→`tuyển`; `nhp`→`nhập`; `hc`→`học`; `(Thời`→`(thời`; `Giấy`→`giấy` | runtime,experiment,clean |
| `P71-G1-TT105-053` | `thông_tư_105_text_584` | 16 | B | `nhp`→`nhập`; `hoc).`→`học` | runtime,experiment,clean |
| `P71-G1-TT105-053` | `thông_tư_105_text_588` | 16 | B | `s`→`sự`; `khiu`→`khiếu`; `ni`→`nại`; `đn`→`đến`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-053` | `thông_tư_105_text_591` | 16 | A | `ngh`→`nghị`; `ca`→`của`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-053` | `thông_tư_105_text_593` | 16 | B | `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-053` | `thông_tư_105_text_595` | 16 | B | `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `tinh`→`tỉnh`; `phi`→`phải`; `kt`→`kết`; `lun`→`luận`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-054` | `thông_tư_105_text_596` | 16 | B | `khóe`→`khỏe`; `ca`→`của`; `Qun`→`Quân`; `đi`→`đội`; `d`→`dự`; `tuyn`→`tuyển`; `sự`→`sự.` | runtime,experiment,clean |
| `P71-G1-TT105-054` | `thông_tư_105_text_599` | 16 | B | `vè`→`về`; `khiu`→`khiếu`; `ni`→`nại`; `cúa`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-054` | `thông_tư_105_text_600` | 16 | B | `d`→`dự`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT105-054` | `thông_tư_105_text_603` | 16 | B | `bệnh`→`Bệnh`; `vin`→`viện`; `tip`→`tiếp`; `nhn,`→`nhận,`; `đ`→`đề` | runtime,experiment,clean |
| `P71-G1-TT105-054` | `thông_tư_105_clause_623` | 17 | B | `Kt`→`Kết`; `lun`→`luận`; `phi`→`phải`; `r`→`rõ`; `trng`→`trạng`; `Bệnh`→`bệnh`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-055` | `thông_tư_105_clause_638` | 17 | B | `Ni`→`Nội` | runtime,experiment,clean |
| `P71-G1-TT105-055` | `thông_tư_105_point_620` | 17 | B | `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-055` | `thông_tư_105_text_608` | 17 | B | `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-055` | `thông_tư_105_text_609` | 17 | B | `hoc`→`hoặc`; `thưng`→`thường`; `ti`→`tại`; `đa`→`địa`; `tr`→`trở` | runtime,experiment,clean |
| `P71-G1-TT105-055` | `thông_tư_105_text_611` | 17 | A | `ngh`→`nghị`; `ca`→`của`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-056` | `thông_tư_105_text_615` | 17 | B | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-056` | `thông_tư_105_text_616` | 17 | B | `bệnh`→`Bệnh`; `vin`→`viện`; `phài`→`phải`; `kt`→`kết`; `lun`→`luận`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-056` | `thông_tư_105_text_617` | 17 | B | `gi`→`gửi`; `h`→`hồ`; `kt`→`kết`; `qu`→`quả`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-056` | `thông_tư_105_text_618` | 17 | B | `s`→`sự`; `trưòng`→`trường`; `hoc`→`hoặc`; `đon`→`đơn`; `v`→`vị`; `tồng`→`tổng`; `hp`→`hợp` | runtime,experiment,clean |
| `P71-G1-TT105-056` | `thông_tư_105_text_621` | 17 | B | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `kt`→`kết`; `lun`→`luận`; `cui`→`cuối` | runtime,experiment,clean |
| `P71-G1-TT105-057` | `thông_tư_105_text_624` | 17 | A | `khe`→`khỏe`; `mục`→`Mục`; `mục`→`Mục`; `Ph`→`Phụ`; `lc`→`lục` | runtime |
| `P71-G1-TT105-057` | `thông_tư_105_text_625` | 17 | B | `MUc`→`Mục` | runtime,experiment,clean |
| `P71-G1-TT105-057` | `thông_tư_105_text_627` | 17 | B | `PHUC`→`phục`; `VU`→`vụ`; `TAI`→`tại`; `NGÜ;`→`ngũ;`; `TUYÊN`→`tuyển`; `DUNG`→`dụng`; `QUÂN`→`quân`; `NHÂN`→`nhân`; `CHUYÊN`→`chuyên`; `NGHIĘP,`→`nghiệp,` | runtime,experiment,clean |
| `P71-G1-TT105-057` | `thông_tư_105_text_635` | 17 | B | `chúc`→`chức`; `Quốc`→`quốc`; `ti`→`tại`; `Hi`→`Hội`; `đng`→`đồng`; `cúa`→`của`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-057` | `thông_tư_105_text_636` | 17 | A | `ti`→`tại`; `Khoản`→`khoản`; `tng`→`tổng` | runtime,experiment,clean |
| `P71-G1-TT105-058` | `thông_tư_105_text_639` | 17 | A | `ti`→`tại`; `Khoản`→`khoản`; `Điều.`→`Điều`; `chinh`→`chỉnh`; `Phiu`→`Phiếu`; `Mu`→`Mẫu`; `Ph`→`Phụ` | runtime,experiment,clean |
| `P71-G1-TT105-058` | `thông_tư_105_text_640` | 17 | B | `lc`→`lục`; `thng`→`thống`; `ti`→`tại`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-058` | `thông_tư_105_art_675` | 18 | B | `đm`→`đảm` | runtime,experiment,clean |
| `P71-G1-TT105-058` | `thông_tư_105_clause_645` | 18 | B | `Hi`→`Hội`; `đng`→`đồng`; `cúa`→`của`; `bệnh`→`Bệnh`; `vin`→`viện`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-058` | `thông_tư_105_clause_653` | 18 | B | `H`→`Hồ`; `so`→`sơ`; `đè`→`đề`; `ngh`→`nghị`; `Đon`→`Đơn`; `đ`→`đề`; `ngh`→`nghị`; `ca`→`của`; `nhn`→`nhân`; `Mu`→`Mẫu` | runtime,experiment,clean |
| `P71-G1-TT105-059` | `thông_tư_105_clause_657` | 18 | B | `Kt`→`Kết`; `lun`→`luận`; `phi`→`phải`; `r`→`rõ`; `trng`→`trạng`; `Bệnh`→`bệnh`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-059` | `thông_tư_105_clause_676` | 18 | B | `bǎo`→`bảo`; `đm`→`đảm`; `hot`→`hoạt`; `đng`→`động`; `đa`→`ở` | runtime,experiment,clean |
| `P71-G1-TT105-059` | `thông_tư_105_clause_679` | 18 | B | `báo`→`bảo`; `đm`→`đảm`; `hot`→`hoạt`; `đng`→`động`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-059` | `thông_tư_105_text_644` | 18 | B | `nghip,`→`nghiệp,`; `chúrc`→`chức`; `Quốc`→`quốc` | runtime,experiment,clean |
| `P71-G1-TT105-059` | `thông_tư_105_text_646` | 18 | B | `bệnh`→`Bệnh`; `vin`→`viện`; `tip`→`tiếp`; `nhn,`→`nhận,`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT105-060` | `thông_tư_105_text_648` | 18 | B | `dng`→`dụng`; `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-060` | `thông_tư_105_text_649` | 18 | B | `khiu`→`khiếu`; `ni`→`nại`; `đn`→`đến`; `đ`→`đề`; `ngh`→`nghị`; `v`→`vị`; `tuyn`→`tuyển`; `dng,`→`dụng,` | runtime,experiment,clean |
| `P71-G1-TT105-060` | `thông_tư_105_text_652` | 18 | B | `vin`→`viện`; `đon`→`đơn`; `v`→`vị`; `tr`→`trở` | runtime,experiment,clean |
| `P71-G1-TT105-060` | `thông_tư_105_text_654` | 18 | A | `phụ`→`Phụ`; `bǎn`→`bản`; `đ`→`đề`; `ngh`→`nghị`; `cúa`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-060` | `thông_tư_105_text_658` | 18 | A | `khe`→`khỏe`; `mục`→`Mục`; `mục`→`Mục`; `Ph`→`Phụ`; `lc`→`lục`; `thi`→`thời` | runtime |
| `P71-G1-TT105-061` | `thông_tư_105_text_660` | 18 | B | `phi`→`phải`; `kt`→`kết`; `lun`→`luận`; `gi`→`gửi`; `h`→`hồ`; `so,`→`sơ,`; `kt`→`kết`; `quà`→`quả`; `co`→`cơ` | runtime,experiment,clean |
| `P71-G1-TT105-061` | `thông_tư_105_text_662` | 18 | A | `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-061` | `thông_tư_105_text_664` | 18 | B | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `kt`→`kết`; `lun`→`luận`; `cui`→`cuối`; `v`→`về`; `khiu`→`khiếu` | runtime,experiment,clean |
| `P71-G1-TT105-061` | `thông_tư_105_text_665` | 18 | B | `ni`→`nại`; `trưng`→`trường`; `hp`→`hợp`; `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `b;`→`bộ;`; `to`→`tạo` | runtime,experiment,clean |
| `P71-G1-TT105-061` | `thông_tư_105_text_667` | 18 | B | `chc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-062` | `thông_tư_105_text_671` | 18 | B | `hin`→`hiện` | runtime,experiment,clean |
| `P71-G1-TT105-062` | `thông_tư_105_text_673` | 18 | B | `ngǔ,`→`ngũ;`; `tuyn`→`tuyển`; `dng`→`dụng`; `chúc`→`chức`; `Quốc`→`quốc`; `phòng`→`phòng.` | runtime,experiment,clean |
| `P71-G1-TT105-062` | `thông_tư_105_text_674` | 18 | A | `đưc`→`được`; `ti`→`tại`; `Ph`→`Phụ`; `luc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT105-062` | `thông_tư_105_text_677` | 18 | A | `phưong,`→`phương,`; `kim`→`kiểm`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-062` | `thông_tư_105_text_680` | 18 | B | `khe`→`khỏe`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT105-063` | `thông_tư_105_text_681` | 18 | B | `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `b,`→`bộ,` | runtime,experiment,clean |
| `P71-G1-TT105-063` | `thông_tư_105_clause_697` | 19 | B | `Cc`→`Cục`; `b`→`bộ`; `chi`→`chỉ`; `đo,`→`đạo,`; `huóng`→`hướng`; `dn`→`dẫn`; `đon`→`đơn`; `v`→`vị`; `thc`→`thực` | runtime,experiment,clean |
| `P71-G1-TT105-063` | `thông_tư_105_point_712` | 19 | B | `di,`→`dõi,`; `kim`→`kiểm`; `vic`→`việc` | runtime,experiment,clean |
| `P71-G1-TT105-063` | `thông_tư_105_text_683` | 19 | B | `chúc`→`chức`; `quốc.`→`quốc`; `nuc`→`nước`; `thuưng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-063` | `thông_tư_105_text_684` | 19 | B | `Quốc`→`quốc`; `bào`→`bảo`; `đàm.`→`đảm.`; `Hach`→`Hạch`; `mục`→`Mục`; `Tiu`→`Tiểu`; `Tit`→`Tiết` | runtime |
| `P71-G1-TT105-064` | `thông_tư_105_text_685` | 19 | B | `(Thuc`→`(Thuốc`; `bng`→`bông`; `Tit`→`Tiết`; `(Dng`→`(Dụng`; `cu),`→`cụ),`; `Tit`→`Tiết` | runtime |
| `P71-G1-TT105-064` | `thông_tư_105_text_686` | 19 | B | `Chưong`→`Chương` | runtime,experiment,clean |
| `P71-G1-TT105-064` | `thông_tư_105_text_687` | 19 | B | `TRÁCH`→`Trách`; `NHIĘM`→`nhiệm`; `CUA`→`của`; `CÁC`→`các`; `DON`→`đơn`; `VI`→`vị`; `TRÚC`→`trước`; `THUQC`→`thuộc`; `BỘ`→`bộ`; `QUỐC`→`quốc`; `PHÒNG`→`phòng` | runtime,experiment,clean |
| `P71-G1-TT105-064` | `thông_tư_105_text_695` | 19 | B | `dng`→`dụng`; `chc`→`chức`; `Quốc`→`quốc` | runtime,experiment,clean |
| `P71-G1-TT105-064` | `thông_tư_105_text_698` | 19 | B | `hin`→`hiện`; `v`→`về`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT105-065` | `thông_tư_105_text_701` | 19 | B | `truyn`→`truyền`; `rng`→`rộng`; `v`→`về`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-065` | `thông_tư_105_text_702` | 19 | B | `khe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-065` | `thông_tư_105_text_705` | 19 | A | `hoc`→`hoặc`; `th`→`thế`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-065` | `thông_tư_105_text_707` | 19 | A | `trin`→`triển`; `gp`→`gặp`; `vuóng`→`vướng`; `mác`→`mắc`; `cn`→`cần`; `giài`→`giải`; `quyt.`→`quyết.` | runtime,experiment,clean |
| `P71-G1-TT105-065` | `thông_tư_105_text_710` | 19 | B | `trin`→`triển` | runtime,experiment,clean |
| `P71-G1-TT105-066` | `thông_tư_105_text_714` | 19 | B | `đi`→`đối`; `vi`→`với`; `chc`→`chức`; `Quốc`→`quốc` | runtime,experiment,clean |
| `P71-G1-TT105-066` | `thông_tư_105_text_715` | 19 | B | `chc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-066` | `thông_tư_105_text_717` | 19 | B | `kip`→`kịp`; `thi`→`thời`; `khān,`→`khăn,` | runtime,experiment,clean |
| `P71-G1-TT105-066` | `thông_tư_105_art_754` | 20 | B | `hc`→`học`; `vin,`→`viện,`; `trưòng`→`trường` | runtime,experiment,clean |
| `P71-G1-TT105-066` | `thông_tư_105_clause_719` | 20 | B | `Chi`→`Chỉ`; `đo`→`đạo`; `B`→`Bộ`; `Chi`→`Chỉ`; `s`→`sự`; `cp`→`cấp`; `tinh`→`tỉnh`; `muu`→`mưu`; `y`→`Ủy` | runtime,experiment,clean |
| `P71-G1-TT105-067` | `thông_tư_105_clause_746` | 20 | B | `đo,`→`đạo,`; `huóng`→`hướng`; `dn,`→`dẫn,`; `kim`→`kiểm`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT105-067` | `thông_tư_105_clause_749` | 20 | B | `Phi`→`Phối`; `hp`→`hợp`; `vói`→`với`; `vin`→`viện`; `t`→`tổ`; `chúc`→`chức`; `đi`→`đối`; `vói`→`với` | runtime,experiment,clean |
| `P71-G1-TT105-067` | `thông_tư_105_text_720` | 20 | B | `cp`→`cấp`; `tinh`→`tỉnh`; `chi`→`chỉ`; `đo`→`đạo`; `y`→`Ủy`; `cp`→`cấp`; `huyn,`→`huyện,`; `y`→`Ủy`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT105-067` | `thông_tư_105_text_721` | 20 | B | `t`→`tổ`; `chúc`→`chức`; `so`→`sơ`; `tuyên`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT105-067` | `thông_tư_105_text_722` | 20 | A | `kim`→`kiểm`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-068` | `thông_tư_105_text_730` | 20 | A | `khe`→`khỏe`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-068` | `thông_tư_105_text_735` | 20 | A | `quán`→`quản`; `l,`→`lý,`; `kim`→`kiểm` | runtime,experiment,clean |
| `P71-G1-TT105-068` | `thông_tư_105_text_741` | 20 | B | `t`→`tổ`; `chúc`→`chức`; `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `ngū`→`ngũ` | runtime,experiment,clean |
| `P71-G1-TT105-068` | `thông_tư_105_text_743` | 20 | A | `nghip,`→`nghiệp,`; `chúc`→`chức`; `Quốc`→`quốc`; `đh`→`định`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-068` | `thông_tư_105_text_751` | 20 | B | `khóe`→`khỏe`; `đi`→`đối`; `vi`→`với`; `tuyn`→`tuyển`; `giài`→`giải`; `quyt`→`quyết`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-069` | `thông_tư_105_text_756` | 20 | A | `khe`→`khỏe`; `tuyn`→`tuyển`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT105-069` | `thông_tư_105_art_761` | 21 | B | `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-069` | `thông_tư_105_art_779` | 21 | B | `T`→`Tổ`; `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-069` | `thông_tư_105_art_789` | 21 | A | `Khoản`→`khoản`; `chuyn`→`chuyển`; `tip`→`tiếp` | runtime,experiment,clean |
| `P71-G1-TT105-069` | `thông_tư_105_clause_758` | 21 | B | `Đi`→`Đối`; `vói`→`với`; `trưàng`→`trường`; `hp`→`hợp`; `đú`→`đủ`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT105-070` | `thông_tư_105_clause_762` | 21 | B | `T`→`Tổ`; `chúc,`→`chức,` | runtime,experiment,clean |
| `P71-G1-TT105-070` | `thông_tư_105_clause_765` | 21 | B | `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-070` | `thông_tư_105_clause_769` | 21 | B | `Hng`→`Hằng`; `lp`→`lập`; `d`→`dự`; `bǎo`→`bảo`; `đă`→`đảm`; `đi`→`đối` | runtime,experiment,clean |
| `P71-G1-TT105-070` | `thông_tư_105_clause_780` | 21 | B | `B,`→`Bộ,`; `đa`→`địa`; `phưong`→`phương`; `phi`→`phối`; `hp`→`hợp`; `vói`→`với` | runtime,experiment,clean |
| `P71-G1-TT105-070` | `thông_tư_105_clause_790` | 21 | B | `Kt`→`Kết`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT105-071` | `thông_tư_105_text_764` | 21 | A | `hưng`→`hướng`; `dn,`→`dẫn,`; `ca`→`của`; `Cc`→`Cục` | runtime,experiment,clean |
| `P71-G1-TT105-071` | `thông_tư_105_text_770` | 21 | A | `tung`→`tượng`; `ti`→`tại`; `gi`→`gửi`; `đon`→`đơn`; `v`→`vị`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT105-071` | `thông_tư_105_text_771` | 21 | B | `trc`→`trực`; `tip`→`tiếp`; `đn`→`đến`; `Cc`→`Cục`; `đ`→`để`; `tng`→`tổng`; `hp,`→`hợp,`; `bǎo`→`bảo` | runtime,experiment,clean |
| `P71-G1-TT105-071` | `thông_tư_105_text_772` | 21 | B | `đm`→`đảm`; `s`→`sử`; `dng`→`dụng`; `hin`→`hiện` | runtime,experiment,clean |
| `P71-G1-TT105-071` | `thông_tư_105_text_774` | 21 | A | `Tng`→`Tổng`; `hp,`→`hợp,`; `thm`→`thẩm`; `ti`→`tại`; `Khoản`→`khoản` | runtime,experiment,clean |
| `P71-G1-TT105-072` | `thông_tư_105_text_775` | 21 | A | `bǎo`→`bảo`; `đm`→`đảm`; `đon`→`đơn`; `v`→`vị` | runtime,experiment,clean |
| `P71-G1-TT105-072` | `thông_tư_105_text_776` | 21 | B | `đ`→`để`; `s`→`sử`; `dng`→`dụng`; `quyt`→`quyết`; `ca`→`của`; `nuc`→`nước`; `phòng.`→`phòng` | runtime,experiment,clean |
| `P71-G1-TT105-072` | `thông_tư_105_text_781` | 21 | A | `kim`→`kiểm`; `vic`→`việc`; `kp`→`kịp`; `thi`→`thời` | runtime,experiment,clean |
| `P71-G1-TT105-072` | `thông_tư_105_text_784` | 21 | B | `chi`→`chỉ`; `đo`→`đạo`; `S,`→`Sở,`; `chc`→`chức`; `đa`→`địa` | runtime,experiment,clean |
| `P71-G1-TT105-072` | `thông_tư_105_text_785` | 21 | B | `phuong`→`phương`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT105-073` | `thông_tư_105_text_791` | 21 | A | `trưc`→`trước`; `tip`→`tiếp`; `tc`→`tục` | runtime,experiment,clean |
| `P71-G1-TT105-073` | `thông_tư_105_text_792` | 21 | A | `ti`→`tại`; `tch`→`tịch` | runtime,experiment,clean |
| `P71-G1-TT105-073` | `thông_tư_105_art_803` | 22 | B | `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT105-073` | `thông_tư_105_clause_800` | 22 | A | `tich`→`tịch` | runtime,experiment,clean |
| `P71-G1-TT105-073` | `thông_tư_105_text_806` | 22 | B | `trung`→`trưởng`; `đon`→`đơn`; `v`→`vị`; `ljên`→`liên`; `chu`→`chịu`; `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT105-074` | `thông_tư_105_text_812` | 22 | B | `Vǎn`→`Văn`; `phú;`→`phủ;` | runtime,experiment,clean |
| `P71-G1-TT105-074` | `thông_tư_105_text_815` | 22 | B | `uong`→`ương` | runtime,experiment,clean |
| `P71-G1-TT105-074` | `thông_tư_105_text_816` | 22 | B | `KTVB/B`→`KTVB/Bộ` | runtime,experiment,clean |
| `P71-G1-TT105-074` | `thông_tư_105_text_817` | 22 | B | `ch`→`chế` | runtime,experiment,clean |
| `P71-G1-TT105-074` | `thông_tư_105_text_818` | 22 | B | `Cuc:`→`Cục:`; `lc;`→`lực;`; `trung;`→`trường;`; `hun;`→`huấn;`; `b;`→`bộ;` | runtime,experiment,clean |
| `P71-G1-TT105-075` | `thông_tư_105_text_820` | 22 | B | `Cng`→`Công`; `phu`→`phủ` | runtime,experiment,clean |
| `P71-G1-TT105-075` | `thông_tư_105_text_821` | 22 | B | `Thưng`→`Thượng`; `tưóng`→`tướng`; `Hi`→`Hải`; `Sn`→`Sản` | runtime,experiment,clean |
| `P71-G1-TT105-075` | `thông_tư_105_text_1071` | 50 | B | `nng`→`nặng` | runtime,experiment,clean |
| `P71-G1-TT105-075` | `thông_tư_105_text_1074` | 50 | B | `ngc`→`ngực` | runtime,experiment,clean |
| `P71-G1-TT105-075` | `thông_tư_105_text_1077` | 50 | B | `thị`→`thể`; `thị`→`thể`; `ngui`→`người`; `đuc`→`được`; `phái`→`phải`; `bó`→`bỏ`; `hoc`→`hoặc` | runtime,experiment,clean |
| `P71-G1-TT105-076` | `thông_tư_105_text_1080` | 50 | B | `chiu`→`chiều`; `Ngưi`→`Người`; `đuc`→`được`; `phi`→`phải`; `đng`→`đứng`; `tu`→`ở`; `th`→`tư`; `thng,`→`thế`; `2`→`thẳng,`; `gót`→`2`; `chân`→`gót`; `chm`→`chân`; `vào`→`chạm`; `nhau,`→`vào`; `2`→`nhau,`; `tay`→`2` | runtime,experiment,clean |
| `P71-G1-TT105-076` | `thông_tư_105_text_1082` | 50 | B | `Thuc`→`Thước`; `Nu`→`Nếu`; `chiu`→`chiều`; `bng`→`bằng`; `bàn`→`ở`; `cân`→`bàn`; `thì`→`cân`; `phi`→`thì`; `chú`→`phải`; `kéo`→`chú`; `phn`→`ý`; `trên`→`kéo`; `cho`→`phần`; `ht`→`trên`; `c,`→`cho` | runtime,experiment,clean |
| `P71-G1-TT105-076` | `thông_tư_105_text_1083` | 50 | A | `Điều`→`điều`; `chinh`→`chỉnh`; `đ`→`để`; `láy`→`lấy`; `kt`→`kết`; `quà`→`quả`; `phn`→`phần`; `ca`→`của`; `thuc.`→`thước.` | runtime,experiment,clean |
| `P71-G1-TT105-076` | `thông_tư_105_text_1086` | 50 | B | `Ngưi`→`Người`; `đúng`→`đứng`; `v`→`vị`; `xưong`→`xương`; `bà`→`bả`; `chm`→`chạm`; `tưòng.`→`tường.`; `Thưc`→`Thước`; `đt`→`đặt`; `láy`→`lấy`; `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT105-076` | `thông_tư_105_text_1087` | 50 | B | `quá`→`quả`; `chm`→`chạm`; `đu`→`đầu`; `phái`→`phải`; `vi`→`với`; `tưòng.`→`tường.` | runtime,experiment,clean |
| `P71-G1-TT105-077` | `thông_tư_105_text_1088` | 50 | B | `ngc`→`ngực`; `(đi`→`(đối`; `vói`→`với`; `gii):`→`giới):`; `ngc`→`ngực`; `vói`→`với`; `trc`→`trục` | runtime,experiment,clean |
| `P71-G1-TT105-077` | `thông_tư_105_text_1089` | 50 | B | `phía`→`ở`; `trưc,`→`phía`; `qua`→`trước,`; `2`→`qua`; `b`→`2`; `dưới`→`bờ`; `xuong`→`dưới`; `bà`→`xương`; `vai`→`bả`; `phía`→`vai`; `sau.`→`ở`; `Dùng`→`phía`; `thước`→`sau.`; `dây`→`Dùng`; `đo,`→`thước`; `ngui`→`dây`; `đuc`→`đo,`; `đo`→`người`; `hít`→`được` | runtime,experiment,clean |
| `P71-G1-TT105-077` | `thông_tư_105_text_1090` | 50 | B | `th`→`thở`; `thung.`→`thường.`; `Đ`→`Để`; `ti`→`tối`; `th`→`thở`; `ti`→`tối`; `ly`→`lấy`; `tr`→`trị`; `cng`→`cộng`; `li`→`lại` | runtime,experiment,clean |
| `P71-G1-TT105-077` | `thông_tư_105_text_1091` | 50 | B | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT105-077` | `thông_tư_105_text_1093` | 50 | B | `ngc`→`ngực` | runtime,experiment,clean |
| `P71-G1-TT105-078` | `thông_tư_105_text_1095` | 50 | B | `chiu`→`chiều`; `nng`→`nặng` | runtime,experiment,clean |
| `P71-G1-TT105-078` | `thông_tư_105_text_1101` | 50 | B | `Phi`→`Phải`; `trc`→`trực`; `tip`→`tiếp`; `huóng`→`hướng`; `dn`→`dẫn`; `đc`→`đọc`; `tin`→`tiến`; `k`→`kỹ`; `thut`→`thuật` | runtime,experiment,clean |
| `P71-G1-TT105-078` | `thông_tư_105_text_1102` | 50 | B | `cúa`→`của`; `phát`→`ý`; `hin`→`phát`; `nhng`→`hiện`; `trưòng`→`những`; `hp`→`trường`; `ngưi`→`hợp`; `đc`→`người`; `không`→`đọc`; `trung`→`không` | runtime,experiment,clean |
| `P71-G1-TT105-078` | `thông_tư_105_text_1104` | 50 | B | `Bng`→`Bảng`; `phǎi:`→`phải:` | runtime,experiment,clean |
| `P71-G1-TT105-078` | `thông_tư_105_text_1111` | 51 | B | `Ngui`→`Người`; `chi`→`chỉ`; `dưi`→`dưới`; `tng`→`từng`; `ch,`→`chữ,`; `ngưi`→`người`; `đc`→`đọc`; `phǎi`→`phải`; `đc`→`đọc`; `ch`→`chữ`; `không`→`khoảng` | runtime,experiment,clean |
| `P71-G1-TT105-079` | `thông_tư_105_text_1112` | 51 | B | `mi`→`mỗi`; `chi`→`chỉ`; `đuc`→`được`; `đc`→`đọc`; `ch`→`chữ`; `mi`→`mới`; `kt`→`kết`; `qu`→`quả` | runtime,experiment,clean |
| `P71-G1-TT105-079` | `thông_tư_105_text_1131` | 51 | B | `bng`→`bằng`; `bàng`→`bảng`; `nh`→`nhẹ`; `nng`→`nặng`; `hình`→`ở`; `16,`→`hình`; `17`→`16,`; `theo`→`17`; `hưóng`→`theo` | runtime,experiment,clean |
| `P71-G1-TT105-079` | `thông_tư_105_text_1133` | 51 | B | `cu`→`cầu`; `mi`→`mỗi`; `đc`→`độc`; `Thời`→`thời`; `ti`→`tối` | runtime,experiment,clean |
| `P71-G1-TT105-079` | `thông_tư_105_text_1134` | 51 | B | `Đc`→`Đọc`; `tù`→`từ`; `đn`→`đến`; `nu`→`nếu`; `đc`→`độc`; `ch`→`chữ`; `thưòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-079` | `thông_tư_105_text_1135` | 51 | B | `Đc`→`Đọc`; `tù`→`từ`; `ch`→`chữ`; `tr`→`trở`; `xung`→`xuống`; `bt`→`bất`; `thưòng.`→`thường.` | runtime,experiment,clean |
| `P71-G1-TT105-080` | `thông_tư_105_text_1138` | 51 | B | `quy`→`Quy`; `hiu`→`hiệu`; `bng`→`bằng`; `ch`→`chữ` | runtime,experiment,clean |
| `P71-G1-TT105-080` | `thông_tư_105_text_1144` | 51 | B | `quy`→`Quy`; `v`→`về`; `hiu`→`hiệu`; `răng:`→`rằng:`; `Mi`→`Mỗi`; `răng`→`rằng`; `đu`→`đều`; `hiu`→`hiệu`; `bng`→`bằng`; `ch`→`chữ`; `s:`→`số:` | runtime,experiment,clean |
| `P71-G1-TT105-080` | `thông_tư_105_text_1154` | 53 | B | `cháy`→`chảy` | runtime,experiment,clean |
| `P71-G1-TT105-080` | `thông_tư_105_text_1155` | 53 | B | `hoc`→`hoặc` | runtime,experiment,clean |
| `P71-G1-TT105-080` | `thông_tư_105_text_1157` | 53 | B | `th`→`thở` | runtime,experiment,clean |
| `P71-G1-TT105-081` | `thông_tư_105_text_1158` | 53 | B | `th`→`thở`; `rt`→`rất` | runtime,experiment,clean |
| `P71-G1-TT105-081` | `thông_tư_105_text_1163` | 53 | B | `cung`→`cuống`; `rǎng`→`răng`; `chng`→`chằng`; `rǎng,`→`răng,`; `xưong`→`xương` | runtime,experiment,clean |
| `P71-G1-TT105-081` | `thông_tư_105_text_1164` | 53 | B | `ląi.`→`lợi.` | runtime,experiment,clean |
| `P71-G1-TT105-081` | `thông_tư_105_text_1165` | 53 | B | `cung`→`cuống`; `tn`→`tận`; `cùa`→`của`; `noi`→`nơi`; `mụch`→`mạch`; `thn`→`thần` | runtime,experiment,clean |
| `P71-G1-TT105-081` | `thông_tư_105_text_1166` | 53 | B | `dung`→`dưỡng`; `rǎng`→`răng`; `(thung`→`(thường`; `túy`→`tủy`; `hoi`→`hoại`; `t)`→`tử)`; `m,`→`ẩm,`; `rǎng`→`răng`; `càm`→`cảm`; `gō`→`gõ`; `dc`→`dọc` | runtime,experiment,clean |
| `P71-G1-TT105-082` | `thông_tư_105_text_1167` | 53 | B | `chm`→`chạm`; `li`→`lợi`; `cung`→`cuống`; `hoi`→`hơi`; `nè.`→`nề.`; `cung`→`cuống`; `cáp:`→`cấp:`; `li`→`lợi`; `hoc`→`hoặc`; `tuong`→`tương`; `úng`→`ứng` | runtime,experiment,clean |
| `P71-G1-TT105-082` | `thông_tư_105_text_1169` | 53 | B | `túy`→`tủy`; `t`→`tự`; `nhiu`→`nhiều`; `v`→`về`; `tòa,`→`tỏa,`; `d`→`dữ`; `di`→`dội`; `tng`→`từng` | runtime,experiment,clean |
| `P71-G1-TT105-082` | `thông_tư_105_text_1170` | 53 | B | `tùy`→`tủy`; `chóm`→`chớm`; `tùy`→`tủy`; `cáp,`→`cấp,`; `gō`→`gõ`; `hon`→`hơn`; `dc.`→`dọc.` | runtime,experiment,clean |
| `P71-G1-TT105-082` | `thông_tư_105_text_1171` | 53 | B | `quy`→`Quy`; `hiu`→`hiệu`; `ty`→`tủy`; `bng`→`bằng`; `ch`→`chữ`; `tuong`→`tương`; `t`→`tự`; `nhu`→`như`; `dn`→`dẫn` | runtime,experiment,clean |
| `P71-G1-TT105-082` | `thông_tư_105_text_1174` | 53 | B | `nn`→`nắn`; `tuyn`→`tuyến`; `s`→`sẽ`; `thy`→`thấy`; `cháy`→`chảy`; `mú`→`mủ`; `ng`→`ở`; `Sténon.`→`ống` | runtime,experiment,clean |
| `P71-G1-TT105-083` | `thông_tư_105_text_1175` | 53 | B | `Só`→`Số`; `Xuong`→`Xương`; `Khóp`→`Khớp`; `cn`→`cắn`; `binh`→`bình`; `thuòng`→`thường`; `đugc`→`được`; `ngui`→`người`; `đuc`→`được`; `ngm`→`ngâm` | runtime,experiment,clean |
| `P71-G1-TT105-083` | `thông_tư_105_text_1178` | 53 | B | `v`→`về`; `thn`→`thần` | runtime,experiment,clean |
| `P71-G1-TT105-083` | `thông_tư_105_text_1179` | 53 | A | `phiu`→`phiếu`; `chn`→`chẵn`; `thn`→`thần`; `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT105-083` | `thông_tư_105_text_1181` | 53 | A | `hoc`→`hoặc`; `thong`→`thoảng` | runtime,experiment,clean |
| `P71-G1-TT105-083` | `thông_tư_105_text_1183` | 53 | B | `Trm`→`Trầm`; `cm:`→`cảm:` | runtime,experiment,clean |
| `P71-G1-TT105-084` | `thông_tư_105_text_1184` | 53 | A | `Thưng`→`Thường`; `hoc`→`hoặc`; `thong`→`thoảng` | runtime,experiment,clean |
| `P71-G1-TT105-084` | `thông_tư_105_text_1186` | 53 | B | `thn`→`thần`; `lit`→`liệt` | runtime,experiment,clean |
| `P71-G1-TT105-084` | `thông_tư_105_text_1187` | 53 | A | `Thưng`→`Thường`; `hoc`→`hoặc`; `thinh`→`thỉnh`; `thong`→`thoảng` | runtime,experiment,clean |
| `P71-G1-TT105-084` | `thông_tư_105_text_1190` | 53 | B | `Só`→`Số`; `bệnh`→`Bệnh`; `đi,`→`đại,`; `truc`→`trực` | runtime,experiment,clean |
| `P71-G1-TT105-084` | `thông_tư_105_text_1192` | 54 | B | `Thuòng`→`Thường`; `bng`→`bụng`; `dc`→`dọc`; `đi`→`đại`; `ri`→`rối`; `lon`→`loạn`; `đi`→`đại`; `tin,`→`tiện,`; `hoc`→`hoặc`; `rát`→`rất`; `nh,`→`nhẹ,` | runtime,experiment,clean |
| `P71-G1-TT105-085` | `thông_tư_105_text_1195` | 54 | B | `hot`→`hoạt` | runtime,experiment,clean |
| `P71-G1-TT105-085` | `thông_tư_105_text_1197` | 54 | B | `hot`→`hoạt` | runtime,experiment,clean |
| `P71-G1-TT105-085` | `thông_tư_105_text_1199` | 54 | B | `nhiu`→`nhiều`; `đn`→`đến`; `hot,`→`hoạt,`; `thn`→`thần` | runtime,experiment,clean |
| `P71-G1-TT105-085` | `thông_tư_105_text_1200` | 54 | B | `trc,`→`trực,`; `đi`→`đại`; `xut`→`xuất`; `huyt:`→`huyết:`; `Thưng`→`Thường`; `nhiu`→`nhiều`; `loét`→`ổ`; `to,`→`loét`; `chy`→`to,`; `máu`→`chảy`; `ri`→`máu`; `rác`→`rải`; `trc`→`rác` | runtime,experiment,clean |
| `P71-G1-TT105-085` | `thông_tư_105_text_1204` | 54 | B | `hung`→`hưởng`; `t`→`tớ:`; `chúc`→`chức`; `ca`→`của`; `tr`→`trở`; `x`→`xơ`; `cn`→`cần` | runtime,experiment,clean |
| `P71-G1-TT105-086` | `thông_tư_105_text_1205` | 54 | B | `giũ`→`giữ` | runtime,experiment,clean |
| `P71-G1-TT105-086` | `thông_tư_105_text_1209` | 54 | B | `rn`→`rốn,`; `ca`→`của`; `đon`→`đoạn`; `thng`→`thẳng`; `phn`→`phần`; `đu`→`đều`; `Phn`→`Phần`; `suòn`→`sườn`; `đ`→`độ`; `phn`→`phần`; `rn`→`rốn`; `đ`→`độ`; `tù`→`từ` | runtime,experiment,clean |
| `P71-G1-TT105-086` | `thông_tư_105_text_1213` | 54 | B | `mức`→`Mức`; `nh:`→`nhẹ:`; `th`→`thở`; `nh,`→`nhẹ,`; `thinh`→`thỉnh`; `thong`→`thoảng`; `xut`→`xuất`; `hin`→`hiện`; `nhiu`→`nhiều`; `v`→`về`; `v`→`về`; `chua`→`chưa` | runtime,experiment,clean |
| `P71-G1-TT105-086` | `thông_tư_105_text_1216` | 54 | B | `ph`→`phụ`; `thi`→`thời`; `tit,`→`tiết,`; `tt.`→`tốt.` | runtime,experiment,clean |
| `P71-G1-TT105-086` | `thông_tư_105_text_1217` | 54 | B | `mức`→`Mức`; `nng:`→`nặng:`; `mục`→`Mắc`; `xut`→`xuất`; `hin`→`hiện`; `cà`→`cả`; `dng,`→`dẳng,` | runtime |
| `P71-G1-TT105-087` | `thông_tư_105_text_1219` | 54 | B | `xut`→`xuất`; `hin`→`hiện`; `tc`→`tục`; `phi`→`phải`; `nm`→`năm`; `vin.`→`viện.` | runtime,experiment,clean |
| `P71-G1-TT105-087` | `thông_tư_105_text_1221` | 54 | B | `Thng`→`Thống`; `nht`→`nhất`; `huyt`→`huyết`; `trinh`→`trình`; `huyt`→`huyết`; `(ban`→`(Ban` | runtime,experiment,clean |
| `P71-G1-TT105-087` | `thông_tư_105_text_1224` | 54 | B | `Nghi`→`Nghị`; `ngoi`→`ngợi`; `tnh`→`tĩnh`; `nht`→`nhất`; `trưc`→`trước`; `huyt`→`huyết` | runtime,experiment,clean |
| `P71-G1-TT105-087` | `thông_tư_105_text_1225` | 54 | B | `cht`→`chất`; `ruu,`→`rượu,`; `trưc`→`trước`; `gi.`→`giờ.` | runtime,experiment,clean |
| `P71-G1-TT105-087` | `thông_tư_105_text_1226` | 54 | B | `Tu`→`Tư`; `th`→`thế`; `chun:`→`chuẩn:`; `Ngưi`→`Người`; `đuc`→`được`; `uyt`→`huyết`; `ngi`→`ngồi`; `gh`→`ghế`; `ta,`→`tựa,`; `ty`→`tay`; `dưi`→`dưỡi`; `thng`→`thẳng`; `bn,`→`bàn,`; `np`→`nếp` | runtime,experiment,clean |
| `P71-G1-TT105-088` | `thông_tư_105_text_1228` | 54 | B | `đưòng,`→`đường,`; `tu`→`tư`; `th`→`thế`; `đng`→`đứng`; `nhm`→`nhằm`; `h`→`hạ`; `huyt`→`huyết`; `th`→`thế` | runtime,experiment,clean |
| `P71-G1-TT105-088` | `thông_tư_105_text_1234` | 55 | B | `mmHg/nhip`→`mmHg/nhịp`; `đp.`→`đập.`; `Huyt`→`Huyết`; `tuong`→`tương`; `úmg`→`ứng`; `vói`→`với`; `xut`→`xuất`; `hin`→`hiện`; `ting`→`tiếng`; `đp`→`đập`; `đu`→`đầu`; `cùa`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-088` | `thông_tư_105_text_1240` | 55 | B | `ln`→`lần`; `cn`→`cần`; `li`→`lại`; `tr`→`trị`; `huyt`→`huyết` | runtime,experiment,clean |
| `P71-G1-TT105-088` | `thông_tư_105_text_1241` | 55 | B | `nhn`→`nhận`; `ca`→`của`; `ln`→`lần`; `cui`→`cuối` | runtime,experiment,clean |
| `P71-G1-TT105-088` | `thông_tư_105_text_1242` | 55 | B | `Trưng`→`Trường`; `hp`→`hợp`; `ng,`→`ngờ,`; `th`→`thể`; `di`→`dõi`; `huyt`→`huyết`; `bng`→`bằng`; `t`→`tự`; `đng`→`động`; `ti`→`tại`; `hoc`→`hoặc`; `bng`→`bằng` | runtime,experiment,clean |
| `P71-G1-TT105-089` | `thông_tư_105_text_1243` | 55 | B | `huyt`→`huyết`; `t`→`tự`; `đng`→`động`; `gi`→`giờ`; `huyt`→`huyết` | runtime,experiment,clean |
| `P71-G1-TT105-089` | `thông_tư_105_text_1244` | 55 | B | `li`→`lại`; `s`→`số`; `đon`→`đơn`; `v`→`vị`; `dng`→`dạng`; `thu/huyt`→`thu/huyết`; `truong`→`trương`; `d`→`dụ` | runtime,experiment,clean |
| `P71-G1-TT105-089` | `thông_tư_105_text_1245` | 55 | B | `s`→`số`; `đon`→`đơn`; `v`→`vị`; `kt`→`kết`; `quà`→`quả`; `nguòi`→`người`; `đuc`→`được` | runtime,experiment,clean |
| `P71-G1-TT105-089` | `thông_tư_105_text_1247` | 55 | B | `mục`→`mức`; `chn`→`chọn`; `mục`→`mức`; `hon`→`hơn`; `đ`→`để`; `kt`→`kết`; `lun`→`luận`; `d:`→`dụ:`; `truong`→`trương` | runtime |
| `P71-G1-TT105-089` | `thông_tư_105_text_1248` | 55 | B | `kt`→`kết`; `lun`→`luận`; `v`→`về`; `huyt`→`huyết` | runtime,experiment,clean |
| `P71-G1-TT105-090` | `thông_tư_105_text_1250` | 55 | B | `bệnh`→`Bệnh`; `đ`→`độ`; `huóng`→`hướng`; `dn`→`dẫn`; `t`→`tế`; `s`→`số` | runtime,experiment,clean |
| `P71-G1-TT105-090` | `thông_tư_105_text_1277` | 55 | B | `"mụch`→`“mạch`; `ba"`→`ba”`; `(ngoi`→`(ngoại`; `phài`→`phải`; `đm`→`đếm`; `s`→`số`; `ngoi`→`ngoại` | runtime |
| `P71-G1-TT105-090` | `thông_tư_105_text_1278` | 55 | B | `Nu`→`Nếu`; `hin`→`hiện`; `ngoi`→`ngoại`; `nghim`→`nghiệm`; `vn`→`vận`; `đng`→`động`; `(chi`→`(chỉ`; `ngui`→`người` | runtime,experiment,clean |
| `P71-G1-TT105-090` | `thông_tư_105_text_1281` | 55 | B | `nu`→`Nếu`; `ngoi`→`ngoại`; `giàm`→`giảm`; `hoc`→`hoặc`; `cn`→`cần`; `đua`→`đưa`; `đn`→`đến`; `ti`→`tại`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-090` | `thông_tư_105_text_1285` | 55 | B | `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT105-091` | `thông_tư_105_text_1286` | 55 | B | `nghim`→`nghiệm` | runtime,experiment,clean |
| `P71-G1-TT105-091` | `thông_tư_105_text_1289` | 55 | B | `ngui`→`người`; `đuc`→`được`; `th`→`thử`; `phài`→`phải`; `đúng`→`đứng`; `c`→`cử`; `đng,`→`động,` | runtime,experiment,clean |
| `P71-G1-TT105-091` | `thông_tư_105_text_1295` | 56 | B | `phǎi`→`phải`; `xp`→`xếp`; `tù`→`từ`; `loi`→`loại`; `tr`→`trở` | runtime,experiment,clean |
| `P71-G1-TT105-091` | `thông_tư_105_text_1297` | 56 | B | `tnh`→`tĩnh`; `mụch`→`mạch`; `ng`→`ống`; `(nu`→`(nếu`; `lung`→`lượng`; `ng).`→`ống).`; `Trưc`→`Trước` | runtime |
| `P71-G1-TT105-091` | `thông_tư_105_text_1298` | 56 | B | `đo`→`đạo`; `DI,`→`DII,`; `su`→`sau`; `tip`→`tiếp`; `tc`→`tục`; `tmg`→`từng`; `đon`→`đoạn` | runtime,experiment,clean |
| `P71-G1-TT105-092` | `thông_tư_105_text_1299` | 56 | B | `Nu`→`Nếu`; `nhp`→`nhịp`; `đt`→`đạt`; `ln/phút`→`lần/phút`; `mụch`→`mạch`; `chm`→`chậm`; `cưòng`→`cường`; `cm.`→`cảm.`; `Nu`→`Nếu`; `nhip`→`nhịp` | runtime |
| `P71-G1-TT105-092` | `thông_tư_105_text_1300` | 56 | B | `ln/`→`lần/`; `mụch`→`mạch`; `chm`→`chậm`; `th`→`thể`; `cn`→`cần`; `đua`→`đưa`; `đn`→`đến` | runtime |
| `P71-G1-TT105-092` | `thông_tư_105_text_1301` | 56 | B | `mụch`→`mạch`; `ti`→`tại`; `vin.`→`viện..` | runtime |
| `P71-G1-TT105-092` | `thông_tư_105_text_1304` | 56 | B | `suòn`→`sườn`; `cnh`→`cạnh`; `c`→`ức`; `úc.`→`ức.`; `hin`→`hiện`; `ting`→`tiếng`; `thi`→`thổi`; `cn`→`cần`; `tà`→`tả`; `cuòng`→`cường`; `đ,`→`độ,`; `Thời`→`thời` | runtime,experiment,clean |
| `P71-G1-TT105-092` | `thông_tư_105_text_1305` | 56 | B | `sc;`→`sắc;`; `bit`→`biệt`; `r`→`rõ`; `ting`→`tiếng`; `thi`→`thổi`; `co`→`cơ`; `thc`→`thực`; `th.`→`thể.`; `Ting`→`Tiếng`; `thi`→`thổi`; `co`→`cơ`; `thuưòng`→`thường`; `nh,`→`nhỏ,` | runtime,experiment,clean |
| `P71-G1-TT105-093` | `thông_tư_105_text_1307` | 56 | B | `xáy`→`xảy`; `ngui`→`ở`; `trě`→`người`; `tui`→`trẻ`; `(hay`→`tuổi`; `xúc`→`(hay`; `đng),`→`xúc`; `không`→`động),`; `mục`→`không`; `bệnh`→`mắc`; `tim`→`bệnh`; `mụch`→`tim`; `là`→`mạch`; `sinh`→`là`; `lý.`→`sinh` | runtime |
| `P71-G1-TT105-093` | `thông_tư_105_text_1308` | 56 | B | `khóp`→`khớp` | runtime,experiment,clean |
| `P71-G1-TT105-093` | `thông_tư_105_text_1309` | 56 | B | `bệnh`→`Bệnh`; `khóp`→`khớp`; `nhim`→`nhiễm`; `khun:`→`khuẩn:`; `truòng`→`trường`; `hp`→`hợp`; `khóp`→`khớp`; `nhim`→`nhiễm`; `khun`→`khuẩn`; `nhu`→`như`; `cu`→`cầu` | runtime,experiment,clean |
| `P71-G1-TT105-093` | `thông_tư_105_text_1312` | 56 | B | `nhiu`→`nhiều`; `biu`→`biểu`; `hin`→`hiện` | runtime,experiment,clean |
| `P71-G1-TT105-093` | `thông_tư_105_text_1314` | 56 | A | `chúmg`→`chứng`; `ly`→`lý`; `hoc`→`hoặc`; `b`→`bị`; `lóng.`→`lỏng.`; `Đc`→`Đặc`; `cúa`→`của`; `triu`→`triệu`; `chúng`→`chứng`; `khóp`→`khớp`; `triu`→`triệu`; `chúng`→`chứng` | runtime,experiment,clean |
| `P71-G1-TT105-094` | `thông_tư_105_text_1317` | 56 | B | `*Ső`→`Số`; `bệnh`→`Bệnh`; `tuyn`→`tuyến`; `thung`→`thượng`; `thn`→`thận` | runtime,experiment,clean |
| `P71-G1-TT105-094` | `thông_tư_105_text_1318` | 56 | B | `bệnh`→`Bệnh`; `tuyn`→`tuyến`; `thưng`→`thượng`; `thn):`→`thận):` | runtime,experiment,clean |
| `P71-G1-TT105-094` | `thông_tư_105_text_1320` | 56 | B | `Đuòng`→`Đường`; `chi`→`chỉ`; `mục`→`mạc`; `li`→`lợi` | runtime |
| `P71-G1-TT105-094` | `thông_tư_105_text_1323` | 56 | B | `hch`→`hạch` | runtime,experiment,clean |
| `P71-G1-TT105-094` | `thông_tư_105_text_1324` | 56 | B | `ht`→`hạt`; `triu`→`triệu`; `chng`→`chứng` | runtime,experiment,clean |
| `P71-G1-TT105-095` | `thông_tư_105_text_1327` | 56 | B | `Thinh`→`Thỉnh`; `thong`→`thoảng`; `st.`→`sốt.` | runtime,experiment,clean |
| `P71-G1-TT105-095` | `thông_tư_105_text_1342` | 57 | B | `liu`→`liễu` | runtime,experiment,clean |
| `P71-G1-TT105-095` | `thông_tư_105_text_1348` | 57 | B | `Só`→`Số`; `Bênh`→`Bệnh`; `bong`→`bọng`; `nuc`→`nước` | runtime,experiment,clean |
| `P71-G1-TT105-095` | `thông_tư_105_text_1350` | 57 | B | `trưc`→`trước`; `tn`→`tổn`; `thuong,`→`thương,`; `tn`→`tổn`; `thuong`→`thương`; `mục,`→`mạc,`; `n`→`ổn` | runtime |
| `P71-G1-TT105-095` | `thông_tư_105_text_1352` | 57 | B | `tồn`→`tổn`; `thung`→`thương`; `mục,`→`mạc,`; `sp`→`sụp`; `dn,`→`dần,`; `lung`→`lượng`; `dt.`→`dặt.` | runtime |
| `P71-G1-TT105-096` | `thông_tư_105_text_1353` | 57 | B | `Bênh`→`Bệnh`; `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT105-096` | `thông_tư_105_text_1356` | 57 | B | `buóm`→`bướm` | runtime,experiment,clean |
| `P71-G1-TT105-096` | `thông_tư_105_text_1358` | 57 | B | `Bênh`→`Bệnh`; `váy`→`vảy` | runtime,experiment,clean |
| `P71-G1-TT105-096` | `thông_tư_105_text_1359` | 57 | B | `bệnh`→`Bệnh`; `váy`→`vảy`; `nn:`→`nến:`; `Biu`→`Biểu`; `hin`→`hiện`; `bng`→`bằng`; `đò,`→`đỏ,`; `cm,`→`cộm,`; `váy`→`vảy`; `trng`→`trắng`; `nhu`→`như`; `cù,`→`cừ,`; `d`→`dễ` | runtime,experiment,clean |
| `P71-G1-TT105-096` | `thông_tư_105_text_1362` | 57 | B | `*Só`→`Số`; `Tt`→`Tất`; `bm`→`bảm`; `ca`→`của`; `loi:`→`loại:`; `Gm`→`Gồm`; `nhng`→`những`; `loi`→`loại`; `nhu:`→`như:` | runtime,experiment,clean |
| `P71-G1-TT105-097` | `thông_tư_105_text_1370` | 57 | B | `hch`→`hạch`; `bn,`→`bẹn,`; `nghim`→`nghiệm`; `trc`→`trực`; `tip`→`tiếp`; `tim`→`tìm`; `duong`→`dương`; `tnh`→`tính` | runtime,experiment,clean |
| `P71-G1-TT105-097` | `thông_tư_105_text_1376` | 58 | B | `*Só`→`Số`; `Trī`→`Trĩ` | runtime,experiment,clean |
| `P71-G1-TT105-097` | `thông_tư_105_text_1378` | 58 | B | `rng`→`rộng`; `hu`→`hậu`; `rn`→`răn`; `mnh.`→`mạnh.` | runtime,experiment,clean |
| `P71-G1-TT105-097` | `thông_tư_105_text_1384` | 58 | B | `Trī`→`Trĩ`; `t`→`tự`; `đuc`→`được`; `t`→`tự`; `đuc`→`được`; `(phi`→`(phải`; `đy`→`đấy` | runtime,experiment,clean |
| `P71-G1-TT105-097` | `thông_tư_105_text_1386` | 58 | B | `tc`→`tắc`; `tīnh`→`tĩnh`; `mụch`→`mạch` | runtime |
| `P71-G1-TT105-098` | `thông_tư_105_text_1389` | 58 | B | `*Só`→`Số`; `bęt`→`bẹt` | runtime,experiment,clean |
| `P71-G1-TT105-098` | `thông_tư_105_text_1395` | 58 | B | `phài`→`phải`; `chua`→`chưa`; `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT105-098` | `thông_tư_105_text_1397` | 58 | B | `S`→`Sở`; `thy`→`thấy`; `nhung`→`nhưng`; `thy`→`thấy`; `thng`→`thẳng`; `cn`→`cần`; `nghimm`→`nghiệm` | runtime,experiment,clean |
| `P71-G1-TT105-098` | `thông_tư_105_text_1400` | 58 | B | `phu`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT105-098` | `thông_tư_105_text_1401` | 58 | B | `phái`→`phải` | runtime,experiment,clean |
| `P71-G1-TT105-099` | `thông_tư_105_text_1403` | 58 | B | `chi`→`chỉ`; `nn`→`nắn`; `bng,`→`bụng,`; `m`→`mỏ`; `vt,`→`vịt,`; `đo,`→`đạo,`; `chi`→`chỉ`; `hu`→`hậu` | runtime,experiment,clean |
| `P71-G1-TT105-099` | `thông_tư_105_text_1404` | 58 | A | `nhng`→`những`; `trưòng`→`trường`; `hp`→`hợp`; `Đi`→`Đối`; `vi`→`với`; `nguòi`→`người`; `ng`→`ngờ`; `ph`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT105-099` | `thông_tư_105_text_1406` | 58 | B | `Nu`→`Nếu`; `b`→`bộ`; `ph`→`phụ`; `sn`→`sản`; `chi`→`chỉ`; `sǐ`→`sĩ`; `ngoi`→`ngoại`; `th,`→`thế,`; `nhung`→`nhưng` | runtime,experiment,clean |
| `P71-G1-TT105-099` | `thông_tư_105_text_1408` | 58 | B | `Kt`→`Kết`; `quà`→`quả`; `sn`→`sản`; `ph`→`phụ`; `đuc`→`được`; `phn`→`phần`; `ngoi`→`ngoại`; `liu.`→`liễu.` | runtime,experiment,clean |
| `P71-G1-TT105-099` | `thông_tư_105_sec_1414` | 59 | B | `DINH`→`ĐỊNH`; `MÚC`→`MỨC`; `MOT`→`MỘT`; `SÓ`→`SỐ`; `VT`→`VẬT`; `TU`→`TƯ` | runtime,experiment,clean |
| `P71-G1-TT105-100` | `thông_tư_105_text_1410` | 59 | B | `DINH`→`ĐỊNH`; `MÚC`→`MỨC`; `VÀT`→`VẬT`; `TU`→`TƯ`; `HOAT`→`HOẠT`; `DĘNG`→`ĐỘNG` | runtime,experiment,clean |
| `P71-G1-TT105-100` | `thông_tư_105_text_1411` | 59 | B | `KIĒM`→`KIỂM`; `SO`→`SƠ`; `TUYĒN,`→`TUYỂN,`; `sức`→`SỨC`; `khỏe,`→`KHỔE,`; `SUC`→`SỨC`; `KHÓE`→`KHỔE` | runtime,experiment,clean |
| `P71-G1-TT105-100` | `thông_tư_105_text_1413` | 59 | B | `cua`→`của`; `B`→`Bộ`; `truóng`→`trưởng` | runtime,experiment,clean |
| `P71-G1-TT105-100` | `thông_tư_105_text_1415` | 59 | B | `định`→`Định`; `múc`→`mức`; `vt`→`vật`; `tur`→`tư`; `hoat`→`hoạt`; `đng`→`động`; `kim`→`kiểm`; `so`→`sơ`; `tuyn`→`tuyến`; `nguòi`→`người` | runtime,experiment,clean |
| `P71-G1-TT105-100` | `thông_tư_105_text_1416` | 60 | B | `nghim`→`nghiệm`; `cn`→`cận` | runtime,experiment,clean |
| `P71-G1-TT105-101` | `thông_tư_105_text_1420` | 60 | B | `dch`→`dịch`; `v`→`vụ`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-101` | `thông_tư_105_text_1421` | 60 | B | `quý`→`quỹ`; `co`→`cơ`; `s`→`sở`; `ca`→`của`; `nuóc`→`nước`; `huóng`→`hướng`; `dn`→`dẫn` | runtime,experiment,clean |
| `P71-G1-TT105-101` | `thông_tư_105_text_1425` | 60 | B | `hoc`→`hoặc`; `t`→`tổ`; `kim`→`kiểm`; `tp`→`tập`; `hun,`→`huấn,`; `so`→`sơ`; `kt,`→`kết,` | runtime,experiment,clean |
| `P71-G1-TT105-101` | `thông_tư_105_text_1426` | 60 | B | `tng`→`tổng`; `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT105-101` | `thông_tư_105_text_1428` | 60 | B | `chc`→`chức`; `hin`→`hiện`; `ca`→`của`; `nuc;`→`nước;` | runtime,experiment,clean |
| `P71-G1-TT105-102` | `thông_tư_105_text_1429` | 60 | B | `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT105-102` | `thông_tư_105_text_1430` | 60 | B | `chun`→`chuẩn`; `nhu`→`như`; `đuc`→`được`; `dung`→`dưỡng` | runtime,experiment,clean |
| `P71-G1-TT105-102` | `thông_tư_105_text_1432` | 60 | B | `ca`→`của`; `nuóc`→`nước` | runtime,experiment,clean |
| `P71-G1-TT105-102` | `thông_tư_105_sec_1443` | 61 | B | `PHÀN`→`PHẦN`; `CÂU`→`CẤU` | runtime,experiment,clean |
| `P71-G1-TT105-102` | `thông_tư_105_text_1436` | 61 | B | `PHIÉU`→`PHIẾU`; `CHÁN`→`CHẢN`; `DOÁN`→`ĐOÁN`; `B乖NH`→`BỆNH`; `THÀN`→`THẦN`; `THUÒNG`→`THƯỜNG`; `GĂP`→`GẶP` | runtime,experiment,clean |
| `P71-G1-TT105-103` | `thông_tư_105_text_1440` | 61 | B | `Ho`→`Họ` | runtime,experiment,clean |
| `P71-G1-TT105-103` | `thông_tư_105_sec_1458` | 62 | B | `KÉT`→`KẾT`; `LUN`→`LUẬN` | runtime,experiment,clean |
| `P71-G1-TT105-103` | `thông_tư_105_text_1447` | 62 | B | `thn`→`thần`; `lit`→`liệt` | runtime,experiment,clean |
| `P71-G1-TT105-103` | `thông_tư_105_text_1448` | 62 | B | `hi`→`hỏi`; `tun`→`tuần`; `bn`→`bạn` | runtime,experiment,clean |
| `P71-G1-TT105-103` | `thông_tư_105_text_1460` | 62 | B | `Nghingò`→`Nghi ngờ` | runtime,experiment,clean |
| `P71-G1-TT105-104` | `thông_tư_105_text_1461` | 62 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-104` | `thông_tư_105_text_1463` | 62 | B | `ngò`→`ngờ` | runtime,experiment,clean |
| `P71-G1-TT105-104` | `thông_tư_105_text_1464` | 62 | B | `thưòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-104` | `thông_tư_105_text_1466` | 62 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-104` | `thông_tư_105_text_1468` | 62 | B | `SÍ`→`SĨ` | runtime,experiment,clean |
| `P71-G1-TT105-105` | `thông_tư_105_text_1469` | 62 | B | `K`→`Ký`; `h`→`họ` | runtime,experiment,clean |
| `P71-G1-TT105-105` | `thông_tư_105_text_1471` | 63 | B | `MUC`→`MỤC`; `BI,`→`BỊ,`; `DUNG`→`DỤNG`; `CU`→`CỤ`; `TÉ`→`TẾ`; `TÓI`→`TỐI`; `THIĒU`→`THIỂU`; `CÚA`→`CỦA` | runtime,experiment,clean |
| `P71-G1-TT105-105` | `thông_tư_105_text_1472` | 63 | B | `HQI`→`HỘI`; `DÒNG`→`ĐỒNG`; `KHÁM`→`KHẢM`; `sức`→`SỨC`; `khỏe`→`KHỎE`; `THÚC`→`THỰC`; `HIĘN`→`HIỆN`; `NGHÍA`→`NGHĨA`; `VU`→`VỤ`; `SU`→`SỰ` | runtime,experiment,clean |
| `P71-G1-TT105-105` | `thông_tư_105_text_1480` | 68 | B | `kt`→`kết`; `lun`→`luận` | runtime,experiment,clean |
| `P71-G1-TT105-105` | `thông_tư_105_text_1484` | 68 | B | `ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT105-106` | `thông_tư_105_text_1487` | 68 | A | `ngc`→`ngực` | runtime,experiment,clean |
| `P71-G1-TT105-106` | `thông_tư_105_text_1489` | 68 | B | `MT`→`MT....../` | runtime,experiment,clean |
| `P71-G1-TT105-106` | `thông_tư_105_text_1491` | 68 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT105-106` | `thông_tư_105_text_1492` | 68 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-106` | `thông_tư_105_text_1493` | 68 | B | `thm`→`thầm` | runtime,experiment,clean |
| `P71-G1-TT105-107` | `thông_tư_105_text_1508` | 68 | B | `phu`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT105-107` | `thông_tư_105_text_1521` | 69 | B | `PHIÉU`→`PHIẾU`; `sức`→`SỨC`; `khỏe`→`KHỔE`; `NGHÃA`→`NGHĨA`; `VU`→`VỤ`; `SU`→`SỰ` | runtime,experiment,clean |
| `P71-G1-TT105-107` | `thông_tư_105_text_1533` | 69 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-107` | `thông_tư_105_text_1545` | 69 | B | `KÉT`→`KẾT`; `QUÀ`→`QUẢ`; `sức`→`SỨC`; `khỏe`→`KHỔE`; `NGHÃA`→`NGHĨA`; `VU`→`VỤ`; `SU`→`SỰ` | runtime,experiment,clean |
| `P71-G1-TT105-107` | `thông_tư_105_text_1546` | 69 | B | `nghim`→`nghiệm`; `cn`→`cận` | runtime,experiment,clean |
| `P71-G1-TT105-108` | `thông_tư_105_text_1547` | 69 | B | `thc`→`thức` | runtime,experiment,clean |
| `P71-G1-TT105-108` | `thông_tư_105_text_1552` | 69 | B | `Đuòng`→`Đường` | runtime,experiment,clean |
| `P71-G1-TT105-108` | `thông_tư_105_text_1562` | 69 | B | `tng`→`tổng`; `hp.`→`hợp....................` | runtime,experiment,clean |
| `P71-G1-TT105-108` | `thông_tư_105_text_1567` | 70 | B | `kt`→`kết`; `lun`→`luận` | runtime,experiment,clean |
| `P71-G1-TT105-108` | `thông_tư_105_text_1571` | 70 | B | `ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT105-109` | `thông_tư_105_text_1574` | 70 | A | `ngc`→`ngực` | runtime,experiment,clean |
| `P71-G1-TT105-109` | `thông_tư_105_text_1577` | 70 | B | `MP.../`→`MP....../`; `MT`→`MT....../` | runtime,experiment,clean |
| `P71-G1-TT105-109` | `thông_tư_105_text_1579` | 70 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT105-109` | `thông_tư_105_text_1582` | 70 | B | `thm`→`thầm` | runtime,experiment,clean |
| `P71-G1-TT105-109` | `thông_tư_105_sec_1610` | 71 | B | `YÉU`→`YÊU` | runtime,experiment,clean |
| `P71-G1-TT105-110` | `thông_tư_105_text_1609` | 71 | B | `PHIÉU`→`PHIẾU`; `SO`→`SƠ`; `TUY乖N`→`TUYỂN`; `sức`→`SỨC`; `khỏe`→`KHỎE`; `TUY乖N`→`TUYỂN`; `SU`→`SỰ` | runtime,experiment,clean |
| `P71-G1-TT105-110` | `thông_tư_105_text_1611` | 71 | B | `Ho`→`Họ` | runtime,experiment,clean |
| `P71-G1-TT105-110` | `thông_tư_105_text_1613` | 71 | B | `Giói`→`Giới` | runtime,experiment,clean |
| `P71-G1-TT105-110` | `thông_tư_105_text_1616` | 71 | B | `tôc`→`tộc` | runtime,experiment,clean |
| `P71-G1-TT105-110` | `thông_tư_105_text_1617` | 71 | B | `Ho`→`Họ` | runtime,experiment,clean |
| `P71-G1-TT105-111` | `thông_tư_105_text_1619` | 71 | B | `Ho`→`Họ`; `mę:`→`mẹ:` | runtime,experiment,clean |
| `P71-G1-TT105-111` | `thông_tư_105_text_1621` | 71 | B | `Noi`→`Nơi`; `đǎng`→`đăng`; `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-111` | `thông_tư_105_text_1622` | 71 | B | `Ch`→`Chỗ`; `hin`→`ở`; `nay`→`hiện`; `ca`→`nay`; `gia`→`của`; `đình:`→`gia` | runtime,experiment,clean |
| `P71-G1-TT105-111` | `thông_tư_105_text_1625` | 71 | B | `Bǎn`→`Bản` | runtime,experiment,clean |
| `P71-G1-TT105-111` | `thông_tư_105_text_1626` | 71 | B | `Lệch`→`lịch`; `tin`→`tiền`; `s`→`sử`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-112` | `thông_tư_105_text_1627` | 71 | B | `nhn`→`nhận`; `Lệch`→`lịch` | runtime,experiment,clean |
| `P71-G1-TT105-112` | `thông_tư_105_text_1628` | 71 | B | `nhn`→`nhận`; `tin`→`tiền`; `s`→`sử` | runtime,experiment,clean |
| `P71-G1-TT105-112` | `thông_tư_105_text_1632` | 71 | B | `Ngưòi`→`Người` | runtime,experiment,clean |
| `P71-G1-TT105-112` | `thông_tư_105_text_1633` | 71 | B | `KHÁM`→`KHẢM`; `SO`→`SƠ`; `TUYÊN`→`TUYỀN`; `sức`→`SỨC`; `khỏe`→`KHỎE`; `TUYĚN`→`TUYỀN`; `SÚ`→`SỰ` | runtime,experiment,clean |
| `P71-G1-TT105-112` | `thông_tư_105_text_1634` | 71 | B | `nghim`→`nghiệm`; `cn`→`cận` | runtime,experiment,clean |
| `P71-G1-TT105-113` | `thông_tư_105_text_1640` | 71 | B | `Đuòng`→`Đường` | runtime,experiment,clean |
| `P71-G1-TT105-113` | `thông_tư_105_text_1650` | 71 | B | `tng`→`tổng`; `hp.`→`hợp...................................................................................................................` | runtime,experiment,clean |
| `P71-G1-TT105-113` | `thông_tư_105_text_1652` | 71 | B | `bng`→`bụng`; `tồng`→`tổng` | runtime,experiment,clean |
| `P71-G1-TT105-113` | `thông_tư_105_text_1654` | 71 | B | `nu`→`nếu` | runtime,experiment,clean |
| `P71-G1-TT105-113` | `thông_tư_105_text_1659` | 72 | B | `ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT105-114` | `thông_tư_105_text_1661` | 72 | B | `Chiu`→`Chiều` | runtime,experiment,clean |
| `P71-G1-TT105-114` | `thông_tư_105_text_1662` | 72 | A | `ngc`→`ngực` | runtime,experiment,clean |
| `P71-G1-TT105-114` | `thông_tư_105_text_1667` | 72 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT105-114` | `thông_tư_105_text_1668` | 72 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-114` | `thông_tư_105_text_1669` | 72 | B | `thm`→`thầm` | runtime,experiment,clean |
| `P71-G1-TT105-115` | `thông_tư_105_text_1685` | 72 | B | `Chiu`→`Chiều`; `bng`→`bằng` | runtime,experiment,clean |
| `P71-G1-TT105-115` | `thông_tư_105_text_1686` | 72 | B | `nng`→`nặng` | runtime,experiment,clean |
| `P71-G1-TT105-115` | `thông_tư_105_text_1687` | 72 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-115` | `thông_tư_105_text_1697` | 73 | B | `Ånh`→`Ánh` | runtime,experiment,clean |
| `P71-G1-TT105-115` | `thông_tư_105_text_1698` | 73 | B | `PHIÉU`→`PHIẾU`; `sức`→`SỨC`; `khỏe`→`KHỔE`; `TUYĚN`→`TUYỂN`; `SÚ`→`SỰ` | runtime,experiment,clean |
| `P71-G1-TT105-116` | `thông_tư_105_text_1710` | 73 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-116` | `thông_tư_105_text_1722` | 73 | B | `KHÁM`→`KHẤM`; `sức`→`SỨC`; `khỏe`→`KHỎE`; `TUYĚN`→`TUYỀN`; `SU`→`SỬ` | runtime,experiment,clean |
| `P71-G1-TT105-116` | `thông_tư_105_text_1723` | 73 | B | `nghim`→`nghiệm`; `cn`→`cận` | runtime,experiment,clean |
| `P71-G1-TT105-116` | `thông_tư_105_text_1729` | 73 | B | `Đưòng`→`Đường` | runtime,experiment,clean |
| `P71-G1-TT105-116` | `thông_tư_105_text_1739` | 73 | B | `tồng`→`tổng`; `hp`→`hợp` | runtime,experiment,clean |
| `P71-G1-TT105-117` | `thông_tư_105_text_1744` | 74 | B | `kt`→`kết`; `lun`→`luận` | runtime,experiment,clean |
| `P71-G1-TT105-117` | `thông_tư_105_text_1748` | 74 | B | `ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT105-117` | `thông_tư_105_text_1750` | 74 | B | `Chiu`→`Chiều` | runtime,experiment,clean |
| `P71-G1-TT105-117` | `thông_tư_105_text_1751` | 74 | A | `ngc`→`ngực` | runtime,experiment,clean |
| `P71-G1-TT105-117` | `thông_tư_105_text_1752` | 74 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT105-118` | `thông_tư_105_text_1753` | 74 | B | `MP.../`→`MP....../`; `MT`→`MT....../` | runtime,experiment,clean |
| `P71-G1-TT105-118` | `thông_tư_105_text_1755` | 74 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT105-118` | `thông_tư_105_text_1756` | 74 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-118` | `thông_tư_105_text_1757` | 74 | B | `thm`→`thầm` | runtime,experiment,clean |
| `P71-G1-TT105-118` | `thông_tư_105_text_1773` | 74 | B | `Chiu`→`Chiều`; `bng`→`bằng` | runtime,experiment,clean |
| `P71-G1-TT105-119` | `thông_tư_105_text_1775` | 74 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-119` | `thông_tư_105_sec_1789` | 75 | B | `YÉU`→`YẾU` | runtime,experiment,clean |
| `P71-G1-TT105-119` | `thông_tư_105_text_1783` | 75 | B | `CONG`→`CỘNG`; `HOI`→`HỘI`; `CHÚ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT105-119` | `thông_tư_105_text_1786` | 75 | B | `PHIÉU`→`PHIẾU` | runtime,experiment,clean |
| `P71-G1-TT105-119` | `thông_tư_105_text_1812` | 75 | B | `KHÁM`→`KHẢM`; `sức`→`SỨC`; `khỏe`→`KHỔE`; `TUYĒN`→`TUYỂN`; `DUNG`→`DỤNG` | runtime,experiment,clean |
| `P71-G1-TT105-120` | `thông_tư_105_text_1813` | 75 | B | `nghim`→`nghiệm`; `cn`→`cận` | runtime,experiment,clean |
| `P71-G1-TT105-120` | `thông_tư_105_text_1834` | 75 | B | `nu`→`nếu` | runtime,experiment,clean |
| `P71-G1-TT105-120` | `thông_tư_105_text_1835` | 76 | B | `kt`→`kết`; `lun`→`luận` | runtime,experiment,clean |
| `P71-G1-TT105-120` | `thông_tư_105_text_1839` | 76 | B | `ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT105-120` | `thông_tư_105_text_1843` | 76 | B | `MP...../`→`MP....../`; `MT`→`MT....../` | runtime,experiment,clean |
| `P71-G1-TT105-121` | `thông_tư_105_text_1845` | 76 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT105-121` | `thông_tư_105_text_1846` | 76 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT105-121` | `thông_tư_105_text_1847` | 76 | B | `thm`→`thầm` | runtime,experiment,clean |
| `P71-G1-TT105-121` | `thông_tư_105_text_1872` | 77 | B | `V`→`Về`; `vic`→`việc` | runtime,experiment,clean |
| `P71-G1-TT105-121` | `thông_tư_105_text_1887` | 77 | B | `nhn`→`nhận`; `đuc`→`được`; `kt`→`kết`; `quà`→`quả`; `súc`→`sức`; `khòe/phúc`→`khỏe/phúc`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-122` | `thông_tư_105_text_1888` | 77 | B | `khóe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-122` | `thông_tư_105_text_1889` | 77 | B | `đt`→`đạt` | runtime,experiment,clean |
| `P71-G1-TT105-122` | `thông_tư_105_text_1892` | 77 | B | `vói`→`với`; `súc`→`sức`; `khòe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-122` | `thông_tư_105_text_1895` | 77 | B | `NGUÒI`→`NGƯỜI`; `VIÉT`→`VIẾT` | runtime,experiment,clean |
| `P71-G1-TT105-122` | `thông_tư_105_text_1896` | 77 | B | `h`→`họ` | runtime,experiment,clean |
| `P71-G1-TT105-123` | `thông_tư_105_sec_1904` | 78 | B | `MUC`→`MỤC`; `MÃU`→`MẪU` | runtime,experiment,clean |
| `P71-G1-TT105-123` | `thông_tư_105_text_1901` | 78 | B | `MÃU`→`MẪU` | runtime,experiment,clean |
| `P71-G1-TT105-123` | `thông_tư_105_text_1903` | 78 | B | `cúa`→`của` | runtime,experiment,clean |
| `P71-G1-TT105-123` | `thông_tư_105_text_1906` | 79 | B | `DON`→`đơn`; `THUC`→`THỰC` | runtime,experiment,clean |
| `P71-G1-TT105-123` | `thông_tư_105_text_1908` | 79 | B | `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT105-124` | `thông_tư_105_text_1909` | 79 | B | `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT105-124` | `thông_tư_105_text_1913` | 79 | B | `kêt`→`kết`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-124` | `thông_tư_105_text_1914` | 79 | B | `truòng`→`trường` | runtime,experiment,clean |
| `P71-G1-TT105-124` | `thông_tư_105_text_1915` | 79 | B | `khóe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-124` | `thông_tư_105_text_1919` | 79 | B | `két`→`kết`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-125` | `thông_tư_105_text_1920` | 79 | B | `khóe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-125` | `thông_tư_105_text_1921` | 79 | B | `kêt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT105-125` | `thông_tư_105_text_1929` | 79 | B | `nghip`→`nghiệp` | runtime,experiment,clean |
| `P71-G1-TT105-125` | `thông_tư_105_text_1930` | 79 | B | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-125` | `thông_tư_105_text_1932` | 79 | B | `kêt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT105-126` | `thông_tư_105_text_1937` | 79 | B | `dng`→`dụng` | runtime,experiment,clean |
| `P71-G1-TT105-126` | `thông_tư_105_text_1938` | 79 | B | `nghip`→`nghiệp` | runtime,experiment,clean |
| `P71-G1-TT105-126` | `thông_tư_105_text_1939` | 79 | B | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT105-126` | `thông_tư_105_text_1945` | 82 | B | `Kim`→`kiểm`; `sc`→`sức`; `kho`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-126` | `thông_tư_105_text_1946` | 82 | B | `Bát`→`Bắt`; `dàu`→`đầu` | runtime,experiment,clean |
| `P71-G1-TT105-127` | `thông_tư_105_text_1948` | 82 | B | `Ni`→`Nội` | runtime,experiment,clean |
| `P71-G1-TT105-127` | `thông_tư_105_text_1953` | 84 | B | `Mu`→`Mẫu`; `kt`→`kết`; `quá`→`quả` | runtime,experiment,clean |
| `P71-G1-TT105-127` | `thông_tư_105_text_1954` | 84 | B | `CQNG`→`CỘNG`; `HOI`→`HỘI`; `CHU`→`CHỦ`; `NGHÍA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT105-127` | `thông_tư_105_text_1959` | 84 | B | `Đia`→`Địa` | runtime,experiment,clean |
| `P71-G1-TT105-127` | `thông_tư_105_text_1961` | 84 | B | `Kt`→`Kết`; `qu`→`quả` | runtime,experiment,clean |
| `P71-G1-TT105-128` | `thông_tư_105_text_1967` | 84 | B | `luong`→`lượng` | runtime,experiment,clean |
| `P71-G1-TT105-128` | `thông_tư_105_text_1975` | 84 | B | `CHÙ`→`CHỦ`; `TICH`→`TỊCH`; `HQI`→`HỘI`; `DÔNG`→`ĐỒNG` | runtime,experiment,clean |
| `P71-G1-TT105-128` | `thông_tư_105_text_1978` | 84 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-128` | `thông_tư_105_text_1982` | 85 | B | `Mu`→`Mẫu`; `kt`→`kết`; `qu`→`quả`; `sc`→`sức`; `kho`→`khoẻ` | runtime,experiment,clean |
| `P71-G1-TT105-128` | `thông_tư_105_text_1983` | 85 | B | `huyn`→`huyện` | runtime,experiment,clean |
| `P71-G1-TT105-129` | `thông_tư_105_text_1984` | 85 | B | `CONG`→`CỘNG`; `HOI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT105-129` | `thông_tư_105_text_1987` | 85 | B | `cp`→`cấp`; `huyn`→`huyện` | runtime,experiment,clean |
| `P71-G1-TT105-129` | `thông_tư_105_text_1988` | 85 | B | `chc`→`chức`; `nưóc`→`nước` | runtime,experiment,clean |
| `P71-G1-TT105-129` | `thông_tư_105_text_1993` | 85 | B | `Kt`→`Kết`; `quă`→`quả`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-129` | `thông_tư_105_text_2006` | 85 | B | `TRUONG`→`TRƯỞNG` | runtime,experiment,clean |
| `P71-G1-TT105-130` | `thông_tư_105_text_2007` | 85 | B | `nhn`→`nhấn` | runtime,experiment,clean |
| `P71-G1-TT105-130` | `thông_tư_105_text_2008` | 85 | B | `Hi`→`Hội`; `huyn;`→`huyện;` | runtime,experiment,clean |
| `P71-G1-TT105-130` | `thông_tư_105_text_2009` | 85 | B | `du`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-130` | `thông_tư_105_text_2015` | 86 | B | `CONG`→`CỘNG`; `HI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÃA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT105-130` | `thông_tư_105_text_2019` | 86 | B | `Đia`→`Địa` | runtime,experiment,clean |
| `P71-G1-TT105-131` | `thông_tư_105_text_2021` | 86 | B | `Kt`→`Kết`; `qu`→`quả` | runtime,experiment,clean |
| `P71-G1-TT105-131` | `thông_tư_105_text_2023` | 86 | B | `Kt`→`Kết` | runtime,experiment,clean |
| `P71-G1-TT105-131` | `thông_tư_105_text_2037` | 86 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-131` | `thông_tư_105_text_2039` | 86 | B | `Bô`→`Bộ`; `tê`→`tế` | runtime,experiment,clean |
| `P71-G1-TT105-131` | `thông_tư_105_text_2042` | 87 | B | `CONG`→`CỘNG`; `HOI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHIA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT105-132` | `thông_tư_105_text_2051` | 87 | B | `nhn`→`nhận`; `chin`→`chiến`; `sī`→`sĩ`; `mói`→`mới` | runtime,experiment,clean |
| `P71-G1-TT105-132` | `thông_tư_105_text_2060` | 87 | B | `Tng`→`Tổng`; `s`→`số`; `loi`→`loại`; `tră`→`trả` | runtime,experiment,clean |
| `P71-G1-TT105-132` | `thông_tư_105_text_2061` | 87 | B | `loi`→`loại`; `tr:`→`trả:` | runtime,experiment,clean |
| `P71-G1-TT105-132` | `thông_tư_105_text_2073` | 87 | B | `TRUONG`→`TRƯỞNG` | runtime,experiment,clean |
| `P71-G1-TT105-132` | `thông_tư_105_text_2075` | 87 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-133` | `thông_tư_105_text_2076` | 87 | B | `Hi`→`Hội`; `đng`→`đồng`; `huyn;`→`huyện;` | runtime,experiment,clean |
| `P71-G1-TT105-133` | `thông_tư_105_text_2085` | 88 | B | `nhn`→`nhận`; `chin`→`chiến`; `sī`→`sĩ`; `mói`→`mới` | runtime,experiment,clean |
| `P71-G1-TT105-133` | `thông_tư_105_text_2092` | 88 | B | `khòe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-133` | `thông_tư_105_text_2094` | 88 | B | `khòe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-133` | `thông_tư_105_text_2095` | 88 | B | `Tồng`→`Tổng`; `s`→`số`; `loi`→`loại`; `tr`→`trả` | runtime,experiment,clean |
| `P71-G1-TT105-134` | `thông_tư_105_text_2096` | 88 | B | `loi`→`loại`; `tră:`→`trả:` | runtime,experiment,clean |
| `P71-G1-TT105-134` | `thông_tư_105_text_2108` | 88 | B | `THU`→`THỦ`; `TRUNG`→`TRƯỜNG`; `DON`→`ĐƠN`; `VI`→`VỊ` | runtime,experiment,clean |
| `P71-G1-TT105-134` | `thông_tư_105_text_2111` | 88 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-134` | `thông_tư_105_text_2112` | 88 | B | `Luu`→`Lưu` | runtime,experiment,clean |
| `P71-G1-TT105-134` | `thông_tư_105_text_2113` | 89 | B | `Mu`→`Mẫu`; `nhn`→`nhận`; `chin`→`chiến`; `sǐ`→`sĩ`; `mói`→`mới` | runtime,experiment,clean |
| `P71-G1-TT105-135` | `thông_tư_105_text_2114` | 89 | B | `CONG`→`CỘNG`; `HOI`→`HỘI`; `CHU`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT105-135` | `thông_tư_105_text_2118` | 89 | B | `Đia`→`Địa` | runtime,experiment,clean |
| `P71-G1-TT105-135` | `thông_tư_105_text_2119` | 89 | B | `nhn`→`nhận`; `chin`→`chiến`; `mói`→`mới` | runtime,experiment,clean |
| `P71-G1-TT105-135` | `thông_tư_105_text_2130` | 89 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-135` | `thông_tư_105_text_2134` | 89 | B | `Giao`→`giao`; `nhn`→`nhận`; `chin`→`chiến`; `sǐ`→`sĩ`; `mói`→`mới` | runtime,experiment,clean |
| `P71-G1-TT105-136` | `thông_tư_105_text_2135` | 89 | B | `hin`→`hiện`; `phài`→`phải` | runtime,experiment,clean |
| `P71-G1-TT105-136` | `thông_tư_105_text_2151` | 90 | B | `loi`→`loại`; `trá`→`trả` | runtime,experiment,clean |
| `P71-G1-TT105-136` | `thông_tư_105_text_2159` | 90 | B | `TRUONG`→`TRƯỜNG`; `DON`→`ĐƠN` | runtime,experiment,clean |
| `P71-G1-TT105-136` | `thông_tư_105_text_2160` | 90 | B | `Nhu`→`Như` | runtime,experiment,clean |
| `P71-G1-TT105-136` | `thông_tư_105_text_2161` | 90 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-137` | `thông_tư_105_text_2163` | 91 | B | `CONG`→`CỘNG`; `HOI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÍA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT105-137` | `thông_tư_105_text_2167` | 91 | B | `Đia`→`Địa` | runtime,experiment,clean |
| `P71-G1-TT105-137` | `thông_tư_105_text_2168` | 91 | B | `súrc`→`sức`; `khóe`→`khỏe`; `chin`→`chiến`; `mói`→`mới` | runtime,experiment,clean |
| `P71-G1-TT105-137` | `thông_tư_105_text_2179` | 91 | B | `khòe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-137` | `thông_tư_105_text_2181` | 91 | B | `Kt`→`Kết` | runtime,experiment,clean |
| `P71-G1-TT105-138` | `thông_tư_105_text_2182` | 91 | B | `loc`→`lọc` | runtime,experiment,clean |
| `P71-G1-TT105-138` | `thông_tư_105_text_2199` | 91 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-138` | `thông_tư_105_text_2200` | 91 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-138` | `thông_tư_105_text_2217` | 92 | B | `bet`→`bẹt` | runtime,experiment,clean |
| `P71-G1-TT105-138` | `thông_tư_105_text_2225` | 92 | B | `vê`→`về` | runtime,experiment,clean |
| `P71-G1-TT105-139` | `thông_tư_105_text_2226` | 92 | B | `vê`→`về` | runtime,experiment,clean |
| `P71-G1-TT105-139` | `thông_tư_105_text_2227` | 92 | B | `vê`→`về` | runtime,experiment,clean |
| `P71-G1-TT105-139` | `thông_tư_105_text_2234` | 92 | B | `TRUÕNG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime,experiment,clean |
| `P71-G1-TT105-139` | `thông_tư_105_text_2236` | 92 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-139` | `thông_tư_105_text_2237` | 92 | B | `Nhu`→`Như` | runtime,experiment,clean |
| `P71-G1-TT105-140` | `thông_tư_105_text_2244` | 93 | B | `So`→`sơ`; `tuyn`→`tuyển`; `súc`→`sức`; `kho`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT105-140` | `thông_tư_105_text_2245` | 93 | B | `Bǎt`→`Bắt`; `đàu`→`đầu`; `ngày.…`→`ngày......../......../........`; `Két`→`Kết`; `ngày..`→`ngày......../......../............` | runtime,experiment,clean |
| `P71-G1-TT105-140` | `thông_tư_105_text_2246` | 93 | B | `Ni`→`Nội` | runtime,experiment,clean |
| `P71-G1-TT105-140` | `thông_tư_105_text_2252` | 93 | B | `Đú`→`đủ` | runtime,experiment,clean |
| `P71-G1-TT105-140` | `thông_tư_105_text_2267` | 94 | B | `SÔ`→`SỐ` | runtime,experiment,clean |
| `P71-G1-TT105-141` | `thông_tư_105_text_2268` | 94 | B | `súc`→`sức`; `kho`→`khoẻ` | runtime,experiment,clean |
| `P71-G1-TT105-141` | `thông_tư_105_text_2269` | 94 | B | `Bát`→`Bắt`; `dàu`→`đầu` | runtime,experiment,clean |
| `P71-G1-TT105-141` | `thông_tư_105_text_2271` | 94 | B | `Ni`→`Nội` | runtime,experiment,clean |
| `P71-G1-TT105-141` | `thông_tư_105_text_2277` | 94 | B | `mi`→`mỗi`; `đt`→`đợt`; `tng`→`tổng`; `két`→`kết`; `vic`→`việc`; `cu`→`cấu`; `Bệnh`→`bệnh`; `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-141` | `thông_tư_105_sec_2289` | 95 | B | `TÔNG`→`TỔNG`; `HOP`→`HỢP` | runtime,experiment,clean |
| `P71-G1-TT105-142` | `thông_tư_105_text_2279` | 95 | B | `Mu`→`Mẫu`; `kt`→`kết`; `qu`→`quả`; `giám`→`giảm` | runtime,experiment,clean |
| `P71-G1-TT105-142` | `thông_tư_105_text_2281` | 95 | B | `CQNG`→`CỘNG`; `HOI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHIA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT105-142` | `thông_tư_105_text_2282` | 95 | B | `HD`→`HĐ`; `GDYK`→`GĐYK` | runtime,experiment,clean |
| `P71-G1-TT105-142` | `thông_tư_105_text_2285` | 95 | B | `Đia`→`Địa` | runtime,experiment,clean |
| `P71-G1-TT105-142` | `thông_tư_105_text_2296` | 95 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-143` | `thông_tư_105_text_2297` | 95 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-143` | `thông_tư_105_text_2298` | 95 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-143` | `thông_tư_105_text_2303` | 95 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-143` | `thông_tư_105_text_2304` | 95 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-143` | `thông_tư_105_text_2305` | 95 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT105-144` | `thông_tư_105_text_2306` | 95 | B | `TIÉT`→`TIẾT` | runtime,experiment,clean |
| `P71-G1-TT105-144` | `thông_tư_105_text_2315` | 95 | B | `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT105-144` | `thông_tư_105_text_2317` | 95 | B | `đon`→`đơn`; `v`→`vị`; `gi`→`gửi` | runtime,experiment,clean |
| `P71-G1-TT105-144` | `thông_tư_105_text_2334` | 97 | B | `Săn`→`Sản`; `phu`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT105-144` | `thông_tư_105_text_2335` | 97 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-145` | `thông_tư_105_text_2336` | 97 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-145` | `thông_tư_105_text_2337` | 97 | B | `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime,experiment,clean |
| `P71-G1-TT105-145` | `thông_tư_105_text_2338` | 97 | B | `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT105-145` | `thông_tư_105_text_2339` | 97 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-145` | `thông_tư_105_text_2341` | 98 | B | `Mu`→`Mẫu`; `kt`→`kết`; `quá`→`quả`; `(ca`→`(của`; `trung)`→`trường)` | runtime,experiment,clean |
| `P71-G1-TT105-146` | `thông_tư_105_text_2342` | 98 | B | `CONG`→`CỘNG`; `HQI`→`HỘI`; `CHU`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT105-146` | `thông_tư_105_text_2345` | 98 | B | `(Đia`→`(Địa`; `ngày....tháng...năǎm.`→`ngày....tháng...năm.....` | runtime,experiment,clean |
| `P71-G1-TT105-146` | `thông_tư_105_text_2358` | 99 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-146` | `thông_tư_105_text_2359` | 99 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-146` | `thông_tư_105_text_2360` | 99 | B | `DAT`→`ĐẠT`; `CHUÁN`→`CHUẨN` | runtime,experiment,clean |
| `P71-G1-TT105-147` | `thông_tư_105_text_2365` | 99 | B | `TRUÖNG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime,experiment,clean |
| `P71-G1-TT105-147` | `thông_tư_105_text_2367` | 99 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-147` | `thông_tư_105_text_2381` | 101 | B | `Sàn`→`Sản`; `phu`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT105-147` | `thông_tư_105_text_2382` | 101 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-147` | `thông_tư_105_text_2383` | 101 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-148` | `thông_tư_105_text_2384` | 101 | B | `DAT`→`ĐẠT`; `CHUÂN`→`CHUẨN` | runtime,experiment,clean |
| `P71-G1-TT105-148` | `thông_tư_105_text_2391` | 101 | B | `TRUONG`→`TRƯỞNG`; `DON`→`ĐON` | runtime,experiment,clean |
| `P71-G1-TT105-148` | `thông_tư_105_text_2392` | 101 | B | `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT105-148` | `thông_tư_105_text_2393` | 101 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-148` | `thông_tư_105_text_2400` | 102 | B | `(s`→`(sử`; `dung`→`dụng`; `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `b;`→`bộ;` | runtime,experiment,clean |
| `P71-G1-TT105-149` | `thông_tư_105_text_2412` | 103 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-149` | `thông_tư_105_text_2413` | 103 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-149` | `thông_tư_105_text_2414` | 103 | B | `DAT`→`ĐẠT`; `CHUÃN`→`CHUẨN` | runtime,experiment,clean |
| `P71-G1-TT105-149` | `thông_tư_105_text_2419` | 103 | B | `TRUÖNG`→`TRƯỞNG`; `DON`→`ĐỒN` | runtime,experiment,clean |
| `P71-G1-TT105-149` | `thông_tư_105_text_2420` | 103 | B | `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT105-150` | `thông_tư_105_text_2421` | 103 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT105-150` | `thông_tư_105_text_2425` | 105 | B | `Do'n`→`ĐƠN` | runtime,experiment,clean |
| `P71-G1-TT105-150` | `thông_tư_105_text_2427` | 105 | B | `Đon`→`ĐƠN`; `vį...`→`VỊ` | runtime,experiment,clean |
| `P71-G1-TT105-150` | `thông_tư_105_text_2428` | 105 | B | `Đon`→`ĐƠN`; `vį...`→`VỊ` | runtime,experiment,clean |
| `P71-G1-TT105-150` | `thông_tư_105_text_2437` | 105 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-151` | `thông_tư_105_text_2438` | 105 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT105-151` | `thông_tư_105_text_2439` | 105 | B | `đat`→`đạt`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT105-151` | `thông_tư_105_text_2444` | 105 | B | `TRUONG`→`TRƯỜNG`; `DON`→`ĐƠN` | runtime,experiment,clean |
| `P71-G1-TT105-151` | `thông_tư_105_text_2446` | 105 | B | `dáu`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT106-001` | `thông_tư_106_text_19` | 1 | B | `chc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT106-001` | `thông_tư_106_text_24` | 1 | B | `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT106-001` | `thông_tư_106_text_26` | 1 | B | `cua`→`của` | runtime,experiment,clean |
| `P71-G1-TT106-001` | `thông_tư_106_text_28` | 1 | B | `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT106-001` | `thông_tư_106_clause_39` | 2 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-002` | `thông_tư_106_point_48` | 2 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-002` | `thông_tư_106_point_53` | 2 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-002` | `thông_tư_106_point_59` | 2 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-002` | `thông_tư_106_point_63` | 2 | B | `Hi`→`Hội`; `đng`→`đồng`; `đc`→`đốc`; `vin`→`viện`; `hoc`→`hoặc`; `đc`→`đốc` | runtime,experiment,clean |
| `P71-G1-TT106-002` | `thông_tư_106_point_65` | 2 | B | `đc`→`đốc`; `vin`→`viện`; `hoc`→`hoặc`; `đc`→`đốc` | runtime,experiment,clean |
| `P71-G1-TT106-003` | `thông_tư_106_point_67` | 2 | B | `U`→`Uỷ`; `Thưng`→`Thường`; `trc`→`trực`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng`; `b`→`bộ`; `vin,`→`viện,` | runtime,experiment,clean |
| `P71-G1-TT106-003` | `thông_tư_106_point_69` | 2 | B | `u`→`uỷ`; `b,`→`bộ,`; `đon`→`đơn`; `v`→`vị`; `gm:`→`gồm:`; `bệnh`→`Bệnh` | runtime,experiment,clean |
| `P71-G1-TT106-003` | `thông_tư_106_text_40` | 2 | B | `"3.`→`“3.`; `Hi`→`Hội`; `đng`→`đồng`; `vc`→`vực`; `hi`→`hội`; `đng`→`đồng`; `hot`→`hoạt`; `đng`→`động` | runtime,experiment,clean |
| `P71-G1-TT106-003` | `thông_tư_106_text_42` | 2 | B | `uong`→`ương`; `gi`→`gọi`; `cp`→`cấp`; `tinh)`→`tỉnh)`; `Quyết`→`quyết`; `lp`→`lập`; `đ`→`đề`; `ngh`→`nghị` | runtime,experiment,clean |
| `P71-G1-TT106-003` | `thông_tư_106_text_43` | 2 | B | `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `vc`→`vực`; `đuc`→`được`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT106-004` | `thông_tư_106_text_49` | 2 | B | `"1.`→`“1.`; `Trm`→`Trạm`; `t`→`tế`; `cp`→`cấp`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT106-004` | `thông_tư_106_text_51` | 2 | B | `t`→`tế`; `ca`→`của`; `s`→`sự`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT106-004` | `thông_tư_106_text_52` | 2 | B | `chi`→`chỉ`; `th`→`thủ`; `vc.".`→`vực.”.` | runtime,experiment,clean |
| `P71-G1-TT106-004` | `thông_tư_106_text_55` | 2 | B | `cp`→`cấp`; `s`→`sự`; `lp`→`lập`; `muu`→`mưu` | runtime,experiment,clean |
| `P71-G1-TT106-004` | `thông_tư_106_text_56` | 2 | B | `Chù`→`Chủ`; `tch`→`tịch`; `y`→`Ủy`; `cp`→`cấp`; `gi`→`gọi`; `so`→`sơ`; `tuyn`→`tuyển`; `đi`→`đối`; `vi`→`với` | runtime,experiment,clean |
| `P71-G1-TT106-005` | `thông_tư_106_text_64` | 2 | B | `t`→`tế`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT106-005` | `thông_tư_106_text_66` | 2 | B | `t`→`tế`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT106-005` | `thông_tư_106_text_68` | 2 | B | `t,`→`tế,`; `t`→`tế`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT106-005` | `thông_tư_106_text_71` | 2 | A | `th`→`thủ`; `vc`→`vực`; `đi`→`đại`; `din`→`diện`; `đn`→`đơn`; `v`→`vị`; `trung`→`trường`; `hp`→`hợp` | runtime,experiment,clean |
| `P71-G1-TT106-005` | `thông_tư_106_text_72` | 2 | B | `th`→`thể`; `cưng`→`cường`; `b,`→`bộ,`; `t`→`tế`; `cp`→`cấp`; `tinh`→`tỉnh`; `hoc`→`hoặc`; `B`→`Bộ`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT106-006` | `thông_tư_106_text_73` | 2 | B | `s`→`sự`; `cp`→`cấp`; `tnh`→`tỉnh`; `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `tnh`→`tỉnh`; `Quyết`→`quyết`; `ngun`→`nguồn` | runtime,experiment,clean |
| `P71-G1-TT106-006` | `thông_tư_106_text_74` | 2 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT106-006` | `thông_tư_106_clause_105` | 3 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-006` | `thông_tư_106_clause_85` | 3 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-006` | `thông_tư_106_clause_91` | 3 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-007` | `thông_tư_106_clause_96` | 3 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-007` | `thông_tư_106_point_79` | 3 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-007` | `thông_tư_106_text_100` | 3 | B | `t`→`tế`; `thuc`→`thuộc`; `vin,`→`viện,`; `t,`→`tế,`; `t`→`tế`; `S`→`Sở` | runtime |
| `P71-G1-TT106-007` | `thông_tư_106_text_103` | 3 | B | `đuc`→`được`; `chi`→`chỉ`; `th`→`thủ`; `vc;`→`vực;`; `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT106-007` | `thông_tư_106_text_106` | 3 | B | `"b)`→`“b)`; `Chi`→`Chỉ`; `đo,`→`đạo,`; `u`→`uỷ`; `quyn`→`quyền`; `chi`→`chỉ`; `th`→`thủ`; `vc`→`vực`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT106-008` | `thông_tư_106_text_107` | 3 | B | `s`→`sự`; `cp`→`cấp`; `Trm`→`Trạm`; `t`→`tế`; `cp`→`cấp`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT106-008` | `thông_tư_106_text_108` | 3 | B | `Hi`→`Hội`; `đng`→`đồng`; `vc`→`vực`; `trin`→`triển`; `nghīa`→`nghĩa` | runtime,experiment,clean |
| `P71-G1-TT106-008` | `thông_tư_106_text_76` | 3 | A | `phn,`→`phận,`; `ti`→`tại`; `Khoản`→`khoản`; `phi`→`phải`; `chúng`→`chứng`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT106-008` | `thông_tư_106_text_77` | 3 | B | `ngh`→`nghề`; `hoc`→`hoặc`; `hp`→`hợp`; `vói`→`với`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT106-008` | `thông_tư_106_text_80` | 3 | B | `"b)`→`“b)`; `Tng`→`Tổng`; `hp,`→`hợp,`; `kt`→`kết`; `qu`→`quả`; `vi`→`với`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT106-009` | `thông_tư_106_text_81` | 3 | B | `đng`→`đồng`; `cp`→`cấp`; `tinh`→`tỉnh`; `B`→`Bộ`; `chi`→`chỉ`; `s`→`sự`; `cp`→`cấp`; `tinh)`→`tỉnh)` | runtime,experiment,clean |
| `P71-G1-TT106-009` | `thông_tư_106_text_83` | 3 | B | `t`→`tế`; `cp)`→`cấp)`; `kt`→`kết`; `qu`→`quả` | runtime,experiment,clean |
| `P71-G1-TT106-009` | `thông_tư_106_text_84` | 3 | B | `thú`→`thủ`; `vc`→`vực` | runtime,experiment,clean |
| `P71-G1-TT106-009` | `thông_tư_106_text_86` | 3 | B | `"a)`→`“a)`; `Thời`→`thời`; `kt`→`kết`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT106-009` | `thông_tư_106_text_87` | 3 | B | `khe`→`khỏe`; `t`→`tế`; `cp`→`cấp`; `phi`→`phối`; `hp`→`hợp`; `vói`→`với`; `Hi`→`Hội`; `đng`→`đồng`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT106-010` | `thông_tư_106_text_88` | 3 | B | `khóe`→`khỏe`; `vc`→`vực`; `đ`→`đủ` | runtime,experiment,clean |
| `P71-G1-TT106-010` | `thông_tư_106_text_89` | 3 | A | `ti`→`tại`; `chinh`→`chỉnh`; `phiu`→`phiếu` | runtime,experiment,clean |
| `P71-G1-TT106-010` | `thông_tư_106_text_90` | 3 | B | `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `xã.".`→`xã` | runtime,experiment,clean |
| `P71-G1-TT106-010` | `thông_tư_106_text_92` | 3 | B | `"b)`→`“b)`; `Trưòng`→`Trường`; `hp`→`hợp`; `đt`→`đạt`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT106-010` | `thông_tư_106_text_93` | 3 | B | `hoc`→`hoặc`; `t,`→`tế,`; `t`→`tế`; `bng`→`bằng`; `bn`→`bản`; `đn`→`đến`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT106-011` | `thông_tư_106_text_95` | 3 | B | `đia`→`địa`; `phuong`→`phương` | runtime,experiment,clean |
| `P71-G1-TT106-011` | `thông_tư_106_text_97` | 3 | B | `"1.`→`“1.`; `T`→`Tổ`; `kim`→`kiểm`; `vin,`→`viện,`; `t,`→`tế,` | runtime,experiment,clean |
| `P71-G1-TT106-011` | `thông_tư_106_text_98` | 3 | B | `t`→`tế`; `đuc`→`được`; `Quyết`→`quyết` | runtime,experiment,clean |
| `P71-G1-TT106-011` | `thông_tư_106_text_99` | 3 | B | `lp.`→`lập.`; `T`→`Tổ`; `kim`→`kiểm`; `nht`→`nhất`; `t`→`tổ`; `trung`→`trưởng` | runtime,experiment,clean |
| `P71-G1-TT106-011` | `thông_tư_106_point_118` | 4 | A | `tiu`→`tiểu`; `nhu`→`như` | runtime |
| `P71-G1-TT106-012` | `thông_tư_106_text_112` | 4 | A | `tip`→`tiếp`; `nhn,`→`nhận,`; `kt`→`kết`; `qu`→`quả`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT106-012` | `thông_tư_106_text_113` | 4 | B | `t`→`từ`; `Hi`→`Hội`; `đng`→`đồng`; `vc;`→`vực;` | runtime,experiment,clean |
| `P71-G1-TT106-012` | `thông_tư_106_text_117` | 4 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-012` | `thông_tư_106_text_119` | 4 | B | `"*S`→`Số`; `thị`→`Thị`; `thị`→`Thị`; `co`→`cơ`; `bn`→`bản`; `đ`→`để`; `súc`→`sức`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT106-012` | `thông_tư_106_text_121` | 4 | B | `Phi`→`Phải`; `trc`→`trực`; `tip`→`tiếp`; `huóng`→`hướng`; `dn`→`dẫn`; `đc`→`đọc`; `tin`→`tiến` | runtime,experiment,clean |
| `P71-G1-TT106-013` | `thông_tư_106_text_123` | 4 | B | `trưòng`→`trường`; `hp`→`hợp`; `ngưi`→`người`; `đc`→`đọc`; `thc`→`thực`; `hoc`→`hoặc`; `bit`→`biết`; `đc`→`đọc`; `hưóng`→`hướng`; `dn`→`dẫn` | runtime,experiment,clean |
| `P71-G1-TT106-013` | `thông_tư_106_text_133` | 4 | B | `Ngưài`→`Người`; `chi`→`chỉ`; `tùng`→`từng`; `ch,`→`chữ,`; `ngưi`→`người`; `đc`→`đọc`; `phài`→`phải`; `đc`→`đọc` | runtime,experiment,clean |
| `P71-G1-TT106-013` | `thông_tư_106_text_134` | 4 | B | `ch`→`chữ`; `khoāng`→`khoảng`; `mi`→`mỗi`; `chi`→`chỉ`; `đuc`→`được` | runtime,experiment,clean |
| `P71-G1-TT106-013` | `thông_tư_106_text_141` | 4 | B | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-013` | `thông_tư_106_point_169` | 5 | A | `tiu`→`tiểu`; `nhu`→`như` | runtime |
| `P71-G1-TT106-014` | `thông_tư_106_text_163` | 5 | B | `Só`→`Số` | runtime,experiment,clean |
| `P71-G1-TT106-014` | `thông_tư_106_text_164` | 5 | B | `bng`→`bằng`; `bng`→`bảng`; `múc`→`mức`; `đ`→`độ`; `nh`→`nhẹ`; `nng`→`nặng` | runtime,experiment,clean |
| `P71-G1-TT106-014` | `thông_tư_106_text_166` | 5 | B | `cu`→`cầu`; `mi`→`mỗi`; `đc`→`độc`; `Thời`→`thời`; `ti`→`tối` | runtime,experiment,clean |
| `P71-G1-TT106-014` | `thông_tư_106_text_167` | 5 | B | `Đc`→`Đọc`; `tù`→`từ`; `đn`→`đến`; `nu`→`nếu`; `đc`→`đọc`; `ch`→`chữ`; `thuòng.`→`thường.` | runtime,experiment,clean |
| `P71-G1-TT106-014` | `thông_tư_106_text_172` | 5 | B | `thn`→`thần`; `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT106-015` | `thông_tư_106_text_175` | 5 | A | `kt`→`kết`; `qu:`→`quả:`; `thuòng`→`thường`; `ngò`→`ngờ` | runtime,experiment,clean |
| `P71-G1-TT106-015` | `thông_tư_106_point_181` | 6 | B | `thn`→`thần`; `lit`→`liệt` | runtime,experiment,clean |
| `P71-G1-TT106-015` | `thông_tư_106_point_198` | 6 | B | `th`→`thế`; `cm`→`cụm`; `tù`→`từ`; `"Hi`→`“Hội`; `đng`→`đồng`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT106-015` | `thông_tư_106_point_205` | 6 | B | `th`→`thế`; `cm`→`cụm`; `tù`→`từ`; `"Hi`→`“Hội`; `đng`→`đồng`; `khỏe"`→`khỏe”`; `bng`→`bằng`; `cm`→`cụm`; `tù`→`từ`; `"Hi`→`“Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT106-015` | `thông_tư_106_text_178` | 6 | A | `Thung`→`Thường`; `hoc`→`hoặc`; `thinh`→`thỉnh`; `thong`→`thoảng` | runtime,experiment,clean |
| `P71-G1-TT106-016` | `thông_tư_106_text_179` | 6 | A | `kt`→`kết`; `qu:`→`quả:`; `thưng`→`thường`; `ng`→`ngờ` | runtime,experiment,clean |
| `P71-G1-TT106-016` | `thông_tư_106_text_182` | 6 | A | `Thung`→`Thường`; `hoc`→`hoặc`; `thinh`→`thỉnh`; `thong`→`thoảng` | runtime,experiment,clean |
| `P71-G1-TT106-016` | `thông_tư_106_text_185` | 6 | B | `cúa`→`của`; `B`→`Bộ`; `quốc`→`Quốc` | runtime,experiment,clean |
| `P71-G1-TT106-016` | `thông_tư_106_text_186` | 6 | B | `đļnh`→`định`; `đi`→`đối`; `tuơng`→`tượng` | runtime,experiment,clean |
| `P71-G1-TT106-016` | `thông_tư_106_text_193` | 6 | A | `"Ban`→`“Ban`; `cp`→`cấp`; `xã"`→`xã”`; `ti`→`tại`; `Khoản`→`khoản`; `Khoản`→`khoản` | runtime,experiment,clean |
| `P71-G1-TT106-017` | `thông_tư_106_text_196` | 6 | A | `chi`→`chỉ`; `th`→`thủ`; `vc"`→`vực”`; `ti`→`tại`; `Khoản`→`khoản`; `Khoản`→`khoản` | runtime,experiment,clean |
| `P71-G1-TT106-017` | `thông_tư_106_text_202` | 6 | A | `cm`→`cụm`; `tù`→`từ`; `"Hi`→`“Hội`; `đng`→`đồng`; `vc"`→`vực”`; `ti`→`tại`; `Khoản`→`khoản`; `đ`→`đề`; `Khoản`→`khoản` | runtime,experiment,clean |
| `P71-G1-TT106-017` | `thông_tư_106_text_206` | 6 | A | `vc"`→`vực”`; `ti`→`tại`; `Khoản`→`khoản`; `Khoản`→`khoản` | runtime,experiment,clean |
| `P71-G1-TT106-017` | `thông_tư_106_text_208` | 6 | B | `"Hi`→`“Hội`; `đng`→`đồng`; `cp`→`cấp`; `hoc`→`hoặc`; `chi`→`chỉ`; `th`→`thủ`; `vc"`→`vực”`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT106-017` | `thông_tư_106_art_220` | 7 | B | `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT106-018` | `thông_tư_106_point_212` | 7 | B | `th`→`thế`; `cm`→`cụm`; `tù`→`từ`; `"Cc`→`“Cục`; `trung"`→`trường”`; `bng`→`bằng`; `cm`→`cụm`; `tù`→`từ`; `"Cc`→`“Cục`; `hun`→`huấn` | runtime,experiment,clean |
| `P71-G1-TT106-018` | `thông_tư_106_text_222` | 7 | B | `cc`→`cục`; `tr`→`trị`; `Ch`→`Chủ`; `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT106-018` | `thông_tư_106_text_223` | 7 | B | `thut;`→`thuật;`; `U`→`Uỷ`; `tinh,`→`tỉnh,`; `ưng;`→`ương;`; `Th`→`Thủ` | runtime,experiment,clean |
| `P71-G1-TT106-018` | `thông_tư_106_text_224` | 7 | B | `trưng`→`trưởng`; `đon`→`đơn`; `v`→`vị`; `chu`→`chịu`; `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT106-018` | `thông_tư_106_text_229` | 7 | B | `Thù`→`Thủ`; `tuóng`→`tướng`; `phú`→`phủ`; `(đ`→`(để` | runtime,experiment,clean |
| `P71-G1-TT106-019` | `thông_tư_106_text_231` | 7 | B | `Vǎn`→`Văn`; `phù;`→`phủ;` | runtime,experiment,clean |
| `P71-G1-TT106-019` | `thông_tư_106_text_233` | 7 | B | `đon`→`đơn`; `v`→`vị` | runtime,experiment,clean |
| `P71-G1-TT106-019` | `thông_tư_106_text_234` | 7 | B | `tinh`→`tỉnh` | runtime,experiment,clean |
| `P71-G1-TT106-019` | `thông_tư_106_text_235` | 7 | B | `ch`→`chế`; `lc/BTTM`→`lực/BTTM` | runtime,experiment,clean |
| `P71-G1-TT106-019` | `thông_tư_106_text_236` | 7 | B | `hun-Nhà`→`huấn-Nhà`; `truòng/BTTM;`→`trường/BTTM;`; `t`→`tự`; `v/BTTM;`→`vệ/BTTM;` | runtime,experiment,clean |
| `P71-G1-TT106-020` | `thông_tư_106_text_237` | 7 | B | `b/TCCT`→`bộ/TCCT`; `hi/TCCT`→`hội/TCCT` | runtime,experiment,clean |
| `P71-G1-TT106-020` | `thông_tư_106_text_239` | 7 | B | `Cng`→`Công`; `TTDT`→`TTĐT` | runtime,experiment,clean |
| `P71-G1-TT106-020` | `thông_tư_106_text_240` | 7 | B | `Thuơng`→`Thượng`; `tuóng`→`tướng`; `Vū`→`Vũ`; `Hái`→`Hải`; `Sán`→`Sản` | runtime,experiment,clean |
| `P71-G1-TT106-020` | `thông_tư_106_text_241` | 7 | B | `Cồng`→`Công`; `TTDT/BQP`→`TTĐT/BQP` | runtime,experiment,clean |
| `P71-G1-TT106-020` | `thông_tư_106_text_242` | 7 | B | `Luu`→`Lưu` | runtime,experiment,clean |
| `P71-G1-TT106-021` | `thông_tư_106_text_253` | 14 | B | `ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT106-021` | `thông_tư_106_text_257` | 14 | B | `kinh`→`kính`; `MP….…/`→`MP....../`; `MT`→`MT....../`; `MP…..…/`→`MP....../` | runtime,experiment,clean |
| `P71-G1-TT106-021` | `thông_tư_106_text_259` | 14 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT106-021` | `thông_tư_106_text_261` | 14 | B | `thm`→`thầm` | runtime,experiment,clean |
| `P71-G1-TT106-021` | `thông_tư_106_text_274` | 14 | B | `phu`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT106-022` | `thông_tư_106_text_276` | 14 | B | `loại:....bàng`→`loại:......(bằng`; `chù`→`chữ` | runtime,experiment,clean |
| `P71-G1-TT106-022` | `thông_tư_106_sec_285` | 15 | B | `YÉU`→`YÊU` | runtime,experiment,clean |
| `P71-G1-TT106-022` | `thông_tư_106_text_281` | 15 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÚ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT106-022` | `thông_tư_106_text_283` | 15 | B | `PHIÉU`→`Phiếu`; `SO`→`sơ`; `TUYÊN`→`tuyển`; `TUY乖N`→`tuyển`; `SINH`→`sinh`; `QUÂN`→`quân`; `SU`→`sự` | runtime,experiment,clean |
| `P71-G1-TT106-022` | `thông_tư_106_text_288` | 15 | B | `Ho`→`Họ` | runtime,experiment,clean |
| `P71-G1-TT106-023` | `thông_tư_106_text_292` | 15 | B | `Ho`→`Họ` | runtime,experiment,clean |
| `P71-G1-TT106-023` | `thông_tư_106_text_294` | 15 | B | `Ho`→`Họ` | runtime,experiment,clean |
| `P71-G1-TT106-023` | `thông_tư_106_text_296` | 15 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT106-023` | `thông_tư_106_text_297` | 15 | B | `Ch`→`Chỗ`; `hin`→`ở`; `nay`→`hiện`; `ca`→`nay`; `gia`→`của`; `đình:`→`gia` | runtime,experiment,clean |
| `P71-G1-TT106-023` | `thông_tư_106_text_300` | 15 | B | `Bån`→`Bản`; `thân:`→`thân:........................................................................................................` | runtime,experiment,clean |
| `P71-G1-TT106-024` | `thông_tư_106_text_301` | 15 | B | `Lệch`→`lịch`; `tin`→`tiền`; `s`→`sử`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT106-024` | `thông_tư_106_text_302` | 15 | B | `nhn`→`nhận`; `Lệch`→`lịch` | runtime,experiment,clean |
| `P71-G1-TT106-024` | `thông_tư_106_text_303` | 15 | B | `nhn`→`nhận`; `tin`→`tiền`; `s`→`sử` | runtime,experiment,clean |
| `P71-G1-TT106-024` | `thông_tư_106_text_305` | 15 | B | `cúa`→`của`; `đia`→`địa`; `phưong`→`phương` | runtime,experiment,clean |
| `P71-G1-TT106-024` | `thông_tư_106_text_307` | 15 | B | `Nguòi`→`Người` | runtime,experiment,clean |
| `P71-G1-TT106-025` | `thông_tư_106_text_308` | 15 | B | `SO`→`SƠ`; `TUYĚN`→`TUYỂN`; `sức`→`SỨC`; `khỏe`→`KHỎE`; `TUY乖N`→`TUYỂN`; `SU`→`SỰ` | runtime,experiment,clean |
| `P71-G1-TT106-025` | `thông_tư_106_text_309` | 15 | B | `nghim`→`nghiệm`; `cn`→`cận` | runtime,experiment,clean |
| `P71-G1-TT106-025` | `thông_tư_106_text_318` | 15 | B | `Duòng`→`Đường` | runtime,experiment,clean |
| `P71-G1-TT106-025` | `thông_tư_106_text_321` | 15 | B | `Nuóc`→`Nước`; `tiu`→`tiểu`; `b:`→`bộ:`; `trong.`→`trọng..................` | runtime,experiment,clean |
| `P71-G1-TT106-025` | `thông_tư_106_text_330` | 15 | B | `tng`→`tổng`; `hp.`→`hợp...................................................................................................` | runtime,experiment,clean |
| `P71-G1-TT106-026` | `thông_tư_106_text_331` | 15 | B | `phi`→`phối` | runtime,experiment,clean |
| `P71-G1-TT106-026` | `thông_tư_106_text_333` | 15 | B | `Din`→`Điện` | runtime,experiment,clean |
| `P71-G1-TT106-026` | `thông_tư_106_text_334` | 15 | B | `nu`→`nếu` | runtime,experiment,clean |
| `P71-G1-TT106-026` | `thông_tư_106_text_339` | 16 | B | `ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT106-026` | `thông_tư_106_text_345` | 16 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT106-027` | `thông_tư_106_text_346` | 16 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT106-027` | `thông_tư_106_text_347` | 16 | B | `thàm`→`thầm` | runtime,experiment,clean |
| `P71-G1-TT106-027` | `thông_tư_106_text_360` | 16 | B | `phu`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT106-027` | `thông_tư_106_text_362` | 16 | B | `Chiu`→`Chiều`; `bng`→`bằng` | runtime,experiment,clean |
| `P71-G1-TT106-027` | `thông_tư_106_text_363` | 16 | B | `nng`→`nặng` | runtime,experiment,clean |
| `P71-G1-TT106-028` | `thông_tư_106_text_365` | 16 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT106-028` | `thông_tư_106_text_369` | 16 | B | `tch`→`tịch`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT106-028` | `thông_tư_106_text_370` | 16 | B | `du`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT106-028` | `thông_tư_106_sec_376` | 17 | B | `YÉU`→`YẾU` | runtime,experiment,clean |
| `P71-G1-TT106-028` | `thông_tư_106_text_372` | 17 | B | `CONG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT106-029` | `thông_tư_106_text_374` | 17 | B | `PHIÉU`→`PHIẾU`; `sức`→`SỨC`; `khỏe`→`KHỔE`; `TUY乖N`→`TUYỂN`; `SU`→`SỰ` | runtime,experiment,clean |
| `P71-G1-TT106-029` | `thông_tư_106_text_375` | 17 | B | `Ånh`→`$nh` | runtime,experiment,clean |
| `P71-G1-TT106-029` | `thông_tư_106_text_377` | 17 | B | `Ho`→`Họ` | runtime,experiment,clean |
| `P71-G1-TT106-029` | `thông_tư_106_text_383` | 17 | B | `Ho`→`Họ` | runtime,experiment,clean |
| `P71-G1-TT106-029` | `thông_tư_106_text_387` | 17 | B | `Noi`→`Nơi`; `đǎng`→`đăng`; `thưòng`→`thường`; `trú:`→`trú:............................................................................................` | runtime,experiment,clean |
| `P71-G1-TT106-030` | `thông_tư_106_text_388` | 17 | B | `Ch`→`Chỗ`; `hin`→`ở`; `nay`→`hiện`; `ca`→`nay`; `gia`→`của`; `đình:`→`gia` | runtime,experiment,clean |
| `P71-G1-TT106-030` | `thông_tư_106_text_390` | 17 | B | `dình`→`đình` | runtime,experiment,clean |
| `P71-G1-TT106-030` | `thông_tư_106_text_391` | 17 | B | `Bn`→`Bản` | runtime,experiment,clean |
| `P71-G1-TT106-030` | `thông_tư_106_text_392` | 17 | B | `Lệch`→`lịch`; `tin`→`tiền`; `s`→`sử`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT106-030` | `thông_tư_106_text_393` | 17 | B | `nhn`→`nhận`; `tin`→`tiền`; `s`→`sử` | runtime,experiment,clean |
| `P71-G1-TT106-031` | `thông_tư_106_text_394` | 17 | B | `nhn`→`nhận`; `Lệch`→`lịch` | runtime,experiment,clean |
| `P71-G1-TT106-031` | `thông_tư_106_text_396` | 17 | B | `cúa`→`của`; `đon`→`đơn` | runtime,experiment,clean |
| `P71-G1-TT106-031` | `thông_tư_106_text_397` | 17 | B | `cúa`→`của` | runtime,experiment,clean |
| `P71-G1-TT106-031` | `thông_tư_106_text_398` | 17 | B | `Nguòi`→`Người` | runtime,experiment,clean |
| `P71-G1-TT106-031` | `thông_tư_106_text_399` | 17 | B | `sức`→`SỨC`; `khỏe`→`KHỔE`; `TUYĚN`→`TUYỂN`; `SÚ`→`SỰ` | runtime,experiment,clean |
| `P71-G1-TT106-032` | `thông_tư_106_text_420` | 17 | B | `bung`→`bụng`; `tng`→`tổng` | runtime,experiment,clean |
| `P71-G1-TT106-032` | `thông_tư_106_text_422` | 17 | B | `nu`→`nếu` | runtime,experiment,clean |
| `P71-G1-TT106-032` | `thông_tư_106_text_427` | 18 | B | `ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT106-032` | `thông_tư_106_text_429` | 18 | A | `Chiu`→`Chiều`; `nng`→`nặng`; `ngc`→`ngực` | runtime,experiment,clean |
| `P71-G1-TT106-032` | `thông_tư_106_text_431` | 18 | B | `kinh`→`kính`; `MP….…/`→`MP....../`; `MT`→`MT....../` | runtime,experiment,clean |
| `P71-G1-TT106-033` | `thông_tư_106_text_433` | 18 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT106-033` | `thông_tư_106_text_434` | 18 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT106-033` | `thông_tư_106_text_435` | 18 | B | `thm`→`thầm` | runtime,experiment,clean |
| `P71-G1-TT106-033` | `thông_tư_106_text_448` | 18 | B | `phu`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT106-033` | `thông_tư_106_text_450` | 18 | B | `Chiu`→`Chiều`; `bng`→`bằng` | runtime,experiment,clean |
| `P71-G1-TT106-034` | `thông_tư_106_text_451` | 18 | B | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT106-034` | `thông_tư_106_sec_464` | 19 | B | `YÉU`→`YÊU` | runtime,experiment,clean |
| `P71-G1-TT106-034` | `thông_tư_106_text_458` | 19 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT106-034` | `thông_tư_106_text_460` | 19 | B | `PHIÉU`→`PHIẾU` | runtime,experiment,clean |
| `P71-G1-TT106-034` | `thông_tư_106_text_461` | 19 | B | `Ånh`→`Ảnh` | runtime,experiment,clean |
| `P71-G1-TT106-035` | `thông_tư_106_text_465` | 19 | B | `Ho`→`Họ` | runtime,experiment,clean |
| `P71-G1-TT106-035` | `thông_tư_106_text_471` | 19 | B | `Ho`→`Họ` | runtime,experiment,clean |
| `P71-G1-TT106-035` | `thông_tư_106_text_475` | 19 | B | `thưòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT106-035` | `thông_tư_106_text_476` | 19 | B | `Ch`→`Chỗ`; `hin`→`ở`; `nay`→`hiện`; `ca`→`nay`; `gia`→`của`; `đình:`→`gia` | runtime,experiment,clean |
| `P71-G1-TT106-035` | `thông_tư_106_text_478` | 19 | B | `dình`→`đình` | runtime,experiment,clean |
| `P71-G1-TT106-036` | `thông_tư_106_text_480` | 19 | B | `Lệch`→`lịch`; `tin`→`tiền`; `s`→`sử`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT106-036` | `thông_tư_106_text_481` | 19 | B | `nhn`→`nhận`; `Lệch`→`lịch` | runtime,experiment,clean |
| `P71-G1-TT106-036` | `thông_tư_106_text_482` | 19 | B | `nhn`→`nhận`; `tin`→`tiền`; `s`→`sử` | runtime,experiment,clean |
| `P71-G1-TT106-036` | `thông_tư_106_text_484` | 19 | B | `cúa`→`của`; `đon`→`đơn` | runtime,experiment,clean |
| `P71-G1-TT106-036` | `thông_tư_106_text_485` | 19 | B | `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT106-037` | `thông_tư_106_text_486` | 19 | B | `Nguòi`→`Người` | runtime,experiment,clean |
| `P71-G1-TT106-037` | `thông_tư_106_text_487` | 19 | B | `sức`→`SỨC`; `khỏe`→`KHỔE`; `TUYĚN`→`TUYỂN`; `DÚNG`→`DỤNG` | runtime,experiment,clean |
| `P71-G1-TT106-037` | `thông_tư_106_text_488` | 19 | B | `nghim`→`nghiệm`; `cn`→`cận` | runtime,experiment,clean |
| `P71-G1-TT106-037` | `thông_tư_106_text_496` | 19 | B | `Đuòng`→`Đường` | runtime,experiment,clean |
| `P71-G1-TT106-037` | `thông_tư_106_text_499` | 19 | B | `Nuóc`→`Nước`; `tiu`→`tiểu`; `b:`→`bộ:`; `Ti`→`Tỉ`; `trong......`→`trọng................` | runtime,experiment,clean |
| `P71-G1-TT106-038` | `thông_tư_106_text_508` | 19 | B | `tng`→`tổng`; `hp.`→`hợp...................................................................................................................` | runtime,experiment,clean |
| `P71-G1-TT106-038` | `thông_tư_106_text_509` | 19 | B | `phôi`→`phổi` | runtime,experiment,clean |
| `P71-G1-TT106-038` | `thông_tư_106_text_510` | 19 | B | `bng`→`bụng`; `tng`→`tổng` | runtime,experiment,clean |
| `P71-G1-TT106-038` | `thông_tư_106_text_512` | 19 | B | `nu`→`nếu` | runtime,experiment,clean |
| `P71-G1-TT106-038` | `thông_tư_106_text_517` | 20 | B | `ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT106-039` | `thông_tư_106_text_521` | 20 | B | `kinh`→`kính`; `MP….…/`→`MP....../`; `MT`→`MT....../` | runtime,experiment,clean |
| `P71-G1-TT106-039` | `thông_tư_106_text_523` | 20 | B | `lc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT106-039` | `thông_tư_106_text_524` | 20 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT106-039` | `thông_tư_106_text_525` | 20 | B | `thm`→`thầm` | runtime,experiment,clean |
| `P71-G1-TT106-039` | `thông_tư_106_text_539` | 20 | B | `phu`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT106-040` | `thông_tư_106_text_546` | 21 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT106-040` | `thông_tư_106_text_549` | 21 | B | `Vè`→`Về`; `vic`→`việc`; `súrc`→`sức`; `trong2`→`trong` | runtime,experiment,clean |
| `P71-G1-TT106-040` | `thông_tư_106_text_564` | 21 | B | `nhn`→`nhận`; `đuc`→`được`; `kt`→`kết`; `quá`→`quả`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT106-040` | `thông_tư_106_text_565` | 21 | B | `khóe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT106-040` | `thông_tư_106_text_566` | 21 | B | `đt`→`đạt` | runtime,experiment,clean |
| `P71-G1-TT106-041` | `thông_tư_106_text_567` | 21 | B | `Đ`→`Đề`; `ngh`→`nghị`; `đon`→`đơn`; `v`→`vị`; `gii`→`giải`; `quyt`→`quyết`; `đuc`→`được`; `đ`→`để` | runtime,experiment,clean |
| `P71-G1-TT106-041` | `thông_tư_106_text_569` | 21 | B | `khóe`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT106-041` | `thông_tư_106_text_572` | 21 | B | `NGUÒI`→`NGƯỜI` | runtime,experiment,clean |
| `P71-G1-TT106-041` | `thông_tư_106_sec_584` | 22 | B | `YÉU`→`YEU`; `LICH`→`lịch` | runtime,experiment,clean |
| `P71-G1-TT106-041` | `thông_tư_106_text_578` | 22 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÚ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT106-042` | `thông_tư_106_text_580` | 22 | B | `PHIÉU`→`PHIẾU` | runtime,experiment,clean |
| `P71-G1-TT106-042` | `thông_tư_106_text_581` | 22 | B | `Ånh`→`Ảnh` | runtime,experiment,clean |
| `P71-G1-TT106-042` | `thông_tư_106_text_595` | 22 | B | `thưòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT106-042` | `thông_tư_106_text_602` | 22 | B | `Ngưòi`→`Người` | runtime,experiment,clean |
| `P71-G1-TT106-042` | `thông_tư_106_text_604` | 22 | B | `nghim`→`nghiệm`; `cn`→`cận` | runtime,experiment,clean |
| `P71-G1-TT106-043` | `thông_tư_106_text_611` | 22 | B | `Đuòng`→`Đường` | runtime,experiment,clean |
| `P71-G1-TT106-043` | `thông_tư_106_text_614` | 22 | B | `Nuóc`→`Nước`; `tiu`→`tiểu`; `b:`→`bộ:`; `Ti`→`Tỉ`; `trng......`→`trọng..................` | runtime,experiment,clean |
| `P71-G1-TT106-043` | `thông_tư_106_text_624` | 22 | B | `bng`→`bụng`; `tng`→`tổng` | runtime,experiment,clean |
| `P71-G1-TT106-043` | `thông_tư_106_text_626` | 22 | B | `nu`→`nếu` | runtime,experiment,clean |
| `P71-G1-TT106-043` | `thông_tư_106_text_631` | 23 | B | `ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT106-044` | `thông_tư_106_text_635` | 23 | B | `kinh`→`kính`; `MP….…/`→`MP....../`; `MT`→`MT....../` | runtime,experiment,clean |
| `P71-G1-TT106-044` | `thông_tư_106_text_637` | 23 | B | `luc`→`lực` | runtime,experiment,clean |
| `P71-G1-TT106-044` | `thông_tư_106_text_638` | 23 | B | `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT106-044` | `thông_tư_106_text_639` | 23 | B | `thm`→`thầm` | runtime,experiment,clean |
| `P71-G1-TT106-044` | `thông_tư_106_text_652` | 23 | B | `phu`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT106-045` | `thông_tư_106_text_662` | 24 | B | `MÇC`→`MỤC`; `MÃU`→`MẪU`; `SÔ`→`SỐ`; `THÓNG`→`THỐNG` | runtime,experiment,clean |
| `P71-G1-TT106-045` | `thông_tư_106_text_671` | 25 | B | `nghip`→`nghiệp` | runtime,experiment,clean |
| `P71-G1-TT106-045` | `thông_tư_106_text_672` | 25 | B | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT106-045` | `thông_tư_106_text_680` | 25 | B | `nghip`→`nghiệp` | runtime,experiment,clean |
| `P71-G1-TT106-045` | `thông_tư_106_text_681` | 25 | B | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT106-046` | `thông_tư_106_text_684` | 26 | B | `CQNG`→`/`; `HÒA`→`CỘNG`; `XÃ`→`HÒA`; `HQI`→`XÃ`; `CHÙ`→`HỘI`; `NGHÎA`→`CHỦ`; `VIĘT`→`NGHĨA`; `NAM`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT106-046` | `thông_tư_106_text_687` | 26 | B | `.(Đia`→`(Địa`; `ngày......tháng......năǎm..`→`ngày........tháng........năm.....` | runtime,experiment,clean |
| `P71-G1-TT106-046` | `thông_tư_106_text_693` | 27 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT106-046` | `thông_tư_106_text_696` | 27 | B | `Dia`→`Địa` | runtime,experiment,clean |
| `P71-G1-TT106-046` | `thông_tư_106_text_713` | 27 | B | `SÓ`→`SỐ`; `LUQNG`→`LƯỢNG`; `DAT`→`ĐẠT`; `CHUÃN`→`CHUẨN`; `sức`→`SỨC`; `khỏe`→`KHỎE` | runtime,experiment,clean |
| `P71-G1-TT106-047` | `thông_tư_106_text_714` | 27 | B | `trang`→`trạng` | runtime,experiment,clean |
| `P71-G1-TT106-047` | `thông_tư_106_text_718` | 28 | B | `SÔ`→`SỞ` | runtime,experiment,clean |
| `P71-G1-TT106-047` | `thông_tư_106_text_721` | 28 | B | `Ni`→`Nội` | runtime,experiment,clean |
| `P71-G1-TT106-047` | `thông_tư_106_sec_750` | 30 | B | `TIÉT`→`TIẾT` | runtime,experiment,clean |
| `P71-G1-TT106-047` | `thông_tư_106_text_727` | 30 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT106-048` | `thông_tư_106_text_730` | 30 | B | `Đia`→`Địa` | runtime,experiment,clean |
| `P71-G1-TT106-048` | `thông_tư_106_text_736` | 30 | B | `luong`→`lượng` | runtime,experiment,clean |
| `P71-G1-TT106-048` | `thông_tư_106_text_751` | 30 | B | `Ho`→`họ` | runtime,experiment,clean |
| `P71-G1-TT106-048` | `thông_tư_106_text_760` | 30 | B | `phiu`→`phiếu` | runtime,experiment,clean |
| `P71-G1-TT106-048` | `thông_tư_106_text_763` | 30 | B | `NHN`→`NHẬN`; `KIÉN`→`KIẾN`; `NGH!`→`NGHỊ` | runtime,experiment,clean |
| `P71-G1-TT106-049` | `thông_tư_106_text_765` | 30 | B | `CHÙ`→`CHỦ`; `TICH`→`TỊCH`; `HQI`→`HỘI`; `DÒNG`→`ĐỒNG` | runtime,experiment,clean |
| `P71-G1-TT106-049` | `thông_tư_106_text_768` | 30 | B | `cp`→`cấp`; `tinh;`→`tỉnh;` | runtime,experiment,clean |
| `P71-G1-TT106-049` | `thông_tư_106_text_772` | 31 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT106-049` | `thông_tư_106_text_775` | 31 | B | `Đia`→`Địa` | runtime,experiment,clean |
| `P71-G1-TT106-049` | `thông_tư_106_text_781` | 31 | B | `luong`→`lượng` | runtime,experiment,clean |
| `P71-G1-TT106-050` | `thông_tư_106_text_807` | 31 | B | `THU`→`THỦ`; `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime,experiment,clean |
| `P71-G1-TT106-050` | `thông_tư_106_text_811` | 32 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT106-050` | `thông_tư_106_text_814` | 32 | B | `(ĐDia`→`(Địa`; `ngày....tháng...năǎm...`→`ngày.....tháng...năm.....` | runtime,experiment,clean |
| `P71-G1-TT106-050` | `thông_tư_106_text_816` | 32 | B | `Két`→`Kết`; `quă`→`quả`; `súrc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT106-050` | `thông_tư_106_text_819` | 32 | B | `luong`→`lượng` | runtime,experiment,clean |
| `P71-G1-TT106-051` | `thông_tư_106_text_834` | 32 | B | `THU`→`THỦ`; `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime,experiment,clean |
| `P71-G1-TT106-051` | `thông_tư_106_text_835` | 32 | B | `ho`→`họ`; `du`→`dấu` | runtime,experiment,clean |
| `P71-G1-TT106-051` | `thông_tư_106_text_843` | 33 | B | `nhn`→`nhận`; `chin`→`chiến`; `mói`→`mới` | runtime,experiment,clean |
| `P71-G1-TT106-051` | `thông_tư_106_text_845` | 33 | B | `Tng`→`Tổng`; `sô`→`số` | runtime |
| `P71-G1-TT106-051` | `thông_tư_106_text_849` | 33 | B | `Tng`→`Tổng`; `sô`→`số` | runtime,experiment,clean |
| `P71-G1-TT106-052` | `thông_tư_106_text_853` | 33 | B | `Tồng`→`Tổng`; `sô`→`số`; `loi`→`loại`; `tră`→`trả` | runtime |
| `P71-G1-TT106-052` | `thông_tư_106_text_854` | 33 | B | `tră`→`trả` | runtime |
| `P71-G1-TT106-052` | `thông_tư_106_text_867` | 33 | B | `THU`→`THỦ`; `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT106-052` | `thông_tư_106_text_868` | 33 | B | `h`→`họ`; `du)`→`dấu)` | runtime |
| `P71-G1-TT106-052` | `thông_tư_106_text_870` | 34 | B | `Mu`→`Mẫu`; `nhn`→`nhận`; `chin`→`chiến`; `mói`→`mới` | runtime |
| `P71-G1-TT106-053` | `thông_tư_106_text_871` | 34 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT106-053` | `thông_tư_106_text_874` | 34 | B | `(Đa`→`(Địa`; `ngày...tháng...năm..`→`ngày....tháng...năm.....` | runtime |
| `P71-G1-TT106-053` | `thông_tư_106_text_876` | 34 | B | `nhn`→`nhận`; `chin`→`chiến`; `mói`→`mới` | runtime |
| `P71-G1-TT106-053` | `thông_tư_106_text_882` | 34 | B | `Tng`→`Tổng` | runtime |
| `P71-G1-TT106-053` | `thông_tư_106_text_883` | 34 | B | `khôe`→`khỏe` | runtime |
| `P71-G1-TT106-054` | `thông_tư_106_text_886` | 34 | B | `Tồng`→`Tổng`; `loi`→`loại`; `trá`→`trả` | runtime |
| `P71-G1-TT106-054` | `thông_tư_106_text_887` | 34 | B | `trá`→`trả` | runtime |
| `P71-G1-TT106-054` | `thông_tư_106_text_893` | 34 | B | `THU`→`THỦ`; `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT106-054` | `thông_tư_106_text_894` | 34 | B | `h`→`họ`; `dáu)`→`dấu)` | runtime |
| `P71-G1-TT106-054` | `thông_tư_106_text_895` | 34 | B | `Luu`→`Lưu` | runtime |
| `P71-G1-TT106-055` | `thông_tư_106_text_896` | 36 | B | `LOĂI`→`LOẠI`; `TRÃ`→`TRẢ` | runtime |
| `P71-G1-TT106-055` | `thông_tư_106_text_909` | 36 | B | `phưong`→`phương` | runtime |
| `P71-G1-TT106-055` | `thông_tư_106_text_914` | 36 | B | `THU`→`THỦ`; `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT106-055` | `thông_tư_106_text_915` | 36 | B | `Nhu`→`Như` | runtime |
| `P71-G1-TT106-055` | `thông_tư_106_text_916` | 36 | B | `h`→`họ`; `du)`→`dấu)` | runtime |
| `P71-G1-TT106-056` | `thông_tư_106_text_918` | 37 | B | `CQNG`→`/`; `HÒA`→`CỘNG`; `XÃ`→`HÒA`; `HQI`→`XÃ`; `CHÙ`→`HỘI`; `NGHÎA`→`CHỦ`; `VIĘT`→`NGHĨA`; `NAM`→`VIỆT` | runtime |
| `P71-G1-TT106-056` | `thông_tư_106_text_920` | 37 | B | `Dia`→`Địa`; `ngày...tháng...năm`→`ngày.....tháng...năm` | runtime |
| `P71-G1-TT106-056` | `thông_tư_106_text_922` | 37 | B | `chin`→`chiến`; `mói`→`mới` | runtime |
| `P71-G1-TT106-056` | `thông_tư_106_text_955` | 37 | B | `duong`→`dương` | runtime |
| `P71-G1-TT106-056` | `thông_tư_106_text_956` | 37 | B | `duong`→`dương` | runtime |
| `P71-G1-TT106-057` | `thông_tư_106_text_971` | 38 | B | `bt`→`bẹt` | runtime |
| `P71-G1-TT106-057` | `thông_tư_106_text_978` | 38 | B | `vê`→`về` | runtime |
| `P71-G1-TT106-057` | `thông_tư_106_text_979` | 38 | B | `vê`→`về` | runtime |
| `P71-G1-TT106-057` | `thông_tư_106_text_983` | 38 | B | `DAT`→`ĐẠT` | runtime |
| `P71-G1-TT106-057` | `thông_tư_106_text_986` | 38 | B | `Ho`→`họ` | runtime |
| `P71-G1-TT106-058` | `thông_tư_106_text_992` | 38 | B | `THU`→`THỦ`; `TRUÕNG`→`TRƯỜNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT106-058` | `thông_tư_106_text_993` | 38 | B | `Nhu`→`Như` | runtime |
| `P71-G1-TT106-058` | `thông_tư_106_text_1000` | 39 | B | `So`→`sơ`; `tuyn`→`tuyển`; `súrc`→`sức` | runtime |
| `P71-G1-TT106-058` | `thông_tư_106_text_1002` | 39 | B | `Ni`→`Nội` | runtime |
| `P71-G1-TT106-058` | `thông_tư_106_text_1003` | 39 | B | `S`→`Số`; `Thng`→`Thống`; `so`→`sơ`; `tuyn`→`tuyển` | runtime |
| `P71-G1-TT106-059` | `thông_tư_106_text_1007` | 39 | B | `đù`→`đủ`; `DK`→`ĐK` | runtime |
| `P71-G1-TT106-059` | `thông_tư_106_text_1008` | 39 | B | `trang`→`trạng` | runtime |
| `P71-G1-TT106-059` | `thông_tư_106_text_1011` | 39 | B | `kin`→`kiện` | runtime |
| `P71-G1-TT106-059` | `thông_tư_106_text_1018` | 39 | B | `Thóng`→`Thống`; `s`→`sơ`; `tuyn`→`tuyển`; `mi`→`mỗi`; `cng`→`cộng`; `dn`→`dồn`; `ct`→`cột` | runtime |
| `P71-G1-TT106-059` | `thông_tư_106_text_1023` | 40 | B | `SÔ`→`SỞ` | runtime |
| `P71-G1-TT106-060` | `thông_tư_106_text_1026` | 40 | B | `Ni`→`Nội` | runtime |
| `P71-G1-TT106-060` | `thông_tư_106_text_1034` | 40 | B | `Thng`→`Thống`; `mi`→`mỗi`; `cng`→`cộng`; `ct`→`cột` | runtime |
| `P71-G1-TT106-060` | `thông_tư_106_text_1035` | 40 | B | `mi`→`mỗi`; `đt`→`đợt`; `tng`→`tổng`; `kt`→`kết`; `vięc`→`việc`; `cáu`→`cấu`; `Bệnh`→`bệnh`; `loi`→`loại` | runtime |
| `P71-G1-TT106-060` | `thông_tư_106_text_1037` | 41 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT106-060` | `thông_tư_106_text_1040` | 41 | B | `Đia`→`Địa` | runtime |
| `P71-G1-TT106-061` | `thông_tư_106_text_1051` | 41 | B | `loi`→`loại` | runtime |
| `P71-G1-TT106-061` | `thông_tư_106_text_1052` | 41 | B | `loi`→`loại` | runtime |
| `P71-G1-TT106-061` | `thông_tư_106_text_1053` | 41 | B | `loi`→`loại` | runtime |
| `P71-G1-TT106-061` | `thông_tư_106_text_1054` | 41 | B | `Kt`→`KẾT`; `quå`→`QUẢ`; `giám`→`GIÁM`; `định`→`ĐỊNH` | runtime |
| `P71-G1-TT106-061` | `thông_tư_106_text_1058` | 41 | B | `loi`→`loại` | runtime |
| `P71-G1-TT106-062` | `thông_tư_106_text_1059` | 41 | B | `loi`→`loại` | runtime |
| `P71-G1-TT106-062` | `thông_tư_106_text_1060` | 41 | B | `loi`→`loại` | runtime |
| `P71-G1-TT106-062` | `thông_tư_106_text_1061` | 41 | B | `TIÉT`→`TIẾT` | runtime |
| `P71-G1-TT106-062` | `thông_tư_106_text_1066` | 41 | B | `truóc`→`trước` | runtime |
| `P71-G1-TT106-062` | `thông_tư_106_text_1070` | 41 | B | `THU`→`THỦ`; `TRUONG`→`TRƯỞNG` | runtime |
| `P71-G1-TT106-063` | `thông_tư_106_text_1071` | 41 | B | `nhn`→`nhận` | runtime |
| `P71-G1-TT106-063` | `thông_tư_106_text_1072` | 41 | B | `h`→`họ`; `du)`→`dấu)` | runtime |
| `P71-G1-TT106-063` | `thông_tư_106_sec_1099` | 42 | B | `TIÉT`→`TIẾT` | runtime |
| `P71-G1-TT106-063` | `thông_tư_106_text_1075` | 42 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT106-063` | `thông_tư_106_text_1082` | 42 | B | `KÉT`→`KẾT`; `QUÀ`→`QUẢ`; `KHÁM`→`KHẤM`; `SO`→`SỞ`; `TUYÊN`→`TUYỂN`; `sức`→`SỨC`; `khỏe`→`KHỎE`; `TUY乖N`→`TUYỂN`; `QUÂN`→`QUẬN`; `SU`→`SỨ` | runtime |
| `P71-G1-TT106-064` | `thông_tư_106_text_1085` | 42 | B | `luong`→`lượng` | runtime |
| `P71-G1-TT106-064` | `thông_tư_106_text_1087` | 42 | B | `hoc`→`hoặc` | runtime |
| `P71-G1-TT106-064` | `thông_tư_106_text_1092` | 42 | B | `xép`→`xếp`; `DH`→`ĐH` | runtime |
| `P71-G1-TT106-064` | `thông_tư_106_text_1100` | 42 | B | `Ho`→`họ` | runtime |
| `P71-G1-TT106-064` | `thông_tư_106_text_1106` | 42 | B | `xép`→`xếp` | runtime |
| `P71-G1-TT106-065` | `thông_tư_106_text_1109` | 42 | B | `cáp`→`cấp` | runtime |
| `P71-G1-TT106-065` | `thông_tư_106_text_1110` | 42 | B | `phiéu`→`phiếu` | runtime |
| `P71-G1-TT106-065` | `thông_tư_106_text_1112` | 42 | B | `NHN`→`NHẬN`; `KIÉN`→`KIẾN`; `NGH!`→`NGHỊ` | runtime |
| `P71-G1-TT106-065` | `thông_tư_106_text_1114` | 42 | B | `CHÙ`→`CHỦ`; `TICH`→`TỊCH`; `HQI`→`HỘI`; `DÒNG`→`ĐỒNG` | runtime |
| `P71-G1-TT106-065` | `thông_tư_106_text_1117` | 42 | B | `cp`→`cấp`; `tinh;`→`tỉnh;` | runtime |
| `P71-G1-TT106-066` | `thông_tư_106_text_1119` | 42 | B | `cp`→`cấp` | runtime |
| `P71-G1-TT106-066` | `thông_tư_106_text_1121` | 43 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT106-066` | `thông_tư_106_text_1139` | 44 | B | `duong`→`dương` | runtime |
| `P71-G1-TT106-066` | `thông_tư_106_text_1140` | 44 | B | `duong`→`dương` | runtime |
| `P71-G1-TT106-066` | `thông_tư_106_text_1141` | 44 | B | `DAT`→`ĐẠT`; `CHUÂN`→`CHUẨN` | runtime |
| `P71-G1-TT106-067` | `thông_tư_106_text_1144` | 44 | B | `Ho`→`họ` | runtime |
| `P71-G1-TT106-067` | `thông_tư_106_text_1146` | 44 | B | `tuyn`→`tuyển` | runtime |
| `P71-G1-TT106-067` | `thông_tư_106_text_1148` | 44 | B | `THU`→`THỦ`; `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT106-067` | `thông_tư_106_text_1150` | 44 | B | `Cuc`→`Cục` | runtime |
| `P71-G1-TT106-067` | `thông_tư_106_text_1151` | 44 | B | `ho`→`họ`; `dáu`→`dấu` | runtime |
| `P71-G1-TT106-068` | `thông_tư_106_text_1168` | 46 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT106-068` | `thông_tư_106_text_1169` | 46 | B | `duong`→`dương` | runtime,experiment,clean |
| `P71-G1-TT106-068` | `thông_tư_106_text_1170` | 46 | B | `DAT`→`ĐẠT`; `CHUÃN`→`CHUẨN` | runtime |
| `P71-G1-TT106-068` | `thông_tư_106_text_1173` | 46 | B | `Ho`→`họ` | runtime |
| `P71-G1-TT106-068` | `thông_tư_106_text_1177` | 46 | B | `THU`→`THỦ`; `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT106-069` | `thông_tư_106_text_1179` | 46 | B | `Cuc`→`Cục` | runtime |
| `P71-G1-TT106-069` | `thông_tư_106_text_1182` | 47 | B | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT106-069` | `thông_tư_106_text_1185` | 47 | B | `(Dia`→`(Địa`; `ngày....tháng.…nǎm..`→`ngày....tháng...năm.....` | runtime |
| `P71-G1-TT106-069` | `thông_tư_106_text_1188` | 47 | B | `(s`→`(sử`; `dng`→`dụng`; `tuyên`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `ng`→`ngũ`; `b;`→`bộ;` | runtime |
| `P71-G1-TT106-069` | `thông_tư_106_text_1201` | 48 | B | `duong`→`dương` | runtime |
| `P71-G1-TT106-070` | `thông_tư_106_text_1202` | 48 | B | `duong`→`dương` | runtime |
| `P71-G1-TT106-070` | `thông_tư_106_text_1203` | 48 | B | `DAT`→`ĐẠT`; `CHUÂN`→`CHUẨN` | runtime |
| `P71-G1-TT106-070` | `thông_tư_106_text_1205` | 48 | B | `Ho`→`họ` | runtime |
| `P71-G1-TT106-070` | `thông_tư_106_text_1208` | 48 | B | `THÚ`→`THỦ`; `TRUÔNG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT106-070` | `thông_tư_106_text_1210` | 48 | B | `Cuc`→`Cục` | runtime |
| `P71-G1-TT106-071` | `thông_tư_106_text_1211` | 48 | B | `h`→`họ`; `du)`→`dấu)` | runtime |
| `P71-G1-TT106-071` | `thông_tư_106_text_1215` | 50 | B | `Đon`→`ĐƠN`; `vį...`→`VỊ` | runtime |
| `P71-G1-TT106-071` | `thông_tư_106_text_1216` | 50 | B | `Don`→`ĐƠN` | runtime |
| `P71-G1-TT106-071` | `thông_tư_106_text_1218` | 50 | B | `Don`→`ĐƠN` | runtime |
| `P71-G1-TT106-071` | `thông_tư_106_text_1228` | 50 | B | `duong`→`dương` | runtime |
| `P71-G1-TT106-072` | `thông_tư_106_text_1229` | 50 | B | `duong`→`dương` | runtime |
| `P71-G1-TT106-072` | `thông_tư_106_text_1230` | 50 | B | `DAT`→`ĐẠT`; `CHUÁN`→`CHUẨN` | runtime |
| `P71-G1-TT106-072` | `thông_tư_106_text_1232` | 50 | B | `Ho`→`họ` | runtime |
| `P71-G1-TT106-072` | `thông_tư_106_text_1235` | 50 | B | `THU`→`THỦ`; `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT106-072` | `thông_tư_106_text_1236` | 50 | B | `nhn`→`nhận` | runtime |
| `P71-G1-TT106-073` | `thông_tư_106_text_1237` | 50 | B | `Cuc`→`Cục` | runtime |
| `P71-G1-TT106-073` | `thông_tư_106_text_1238` | 50 | B | `h`→`họ`; `du)`→`dấu)` | runtime |
| `P71-G1-TT68-001` | `thông_tư_68_clause_29` | 1 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT68-001` | `thông_tư_68_point_30` | 1 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT68-001` | `thông_tư_68_point_35` | 1 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT68-001` | `thông_tư_68_text_12` | 1 | B | `tuyn`→`tuyển`; `chn`→`chọn`; `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT68-001` | `thông_tư_68_text_18` | 1 | B | `03/2025/ND-CP`→`03/2025/NĐ-CP`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT68-002` | `thông_tư_68_text_25` | 1 | B | `trưng`→`trưởng`; `tuyn`→`tuyển`; `chn`→`chọn`; `gi`→`gọi`; `ngũ.`→`ngũ` | runtime,experiment,clean |
| `P71-G1-TT68-002` | `thông_tư_68_text_28` | 1 | B | `chon`→`chọn`; `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT68-002` | `thông_tư_68_text_32` | 1 | A | `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT68-002` | `thông_tư_68_text_38` | 1 | B | `hoc`→`hoặc` | runtime,experiment,clean |
| `P71-G1-TT68-002` | `thông_tư_68_clause_52` | 2 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT68-003` | `thông_tư_68_point_55` | 2 | B | `thực`→`Thực`; `tt`→`tốt`; `truyn,`→`truyền,`; `ph`→`phổ`; `bin,`→`biến,`; `dc`→`dục`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT68-003` | `thông_tư_68_point_64` | 2 | A | `Chỉ`→`chỉ`; `hp`→`hợp`; `vi`→`với`; `Điều`→`điều`; `kin`→`kiện`; `ca`→`của`; `tùng`→`từng`; `đa`→`địa`; `phưong,`→`phương,` | runtime,experiment,clean |
| `P71-G1-TT68-003` | `thông_tư_68_point_67` | 2 | B | `thực`→`Thực`; `tuyn`→`tuyển`; `ngui`→`người`; `chc`→`chắc`; `ngưi`→`người`; `to`→`tạo` | runtime,experiment,clean |
| `P71-G1-TT68-003` | `thông_tư_68_text_41` | 2 | B | `"b)`→`“b)`; `đng`→`động`; `nht`→`nhất`; `phi`→`phải`; `trc`→`trực`; `tip`→`tiếp`; `dưng`→`dưỡng` | runtime,experiment,clean |
| `P71-G1-TT68-003` | `thông_tư_68_text_43` | 2 | B | `dch`→`dịch`; `y`→`Ủy` | runtime |
| `P71-G1-TT68-004` | `thông_tư_68_text_44` | 2 | B | `phuòng,`→`phường,`; `đc`→`đặc`; `gi`→`gọi`; `cp`→`cấp`; `nhn.".`→`nhận.”.` | runtime,experiment,clean |
| `P71-G1-TT68-004` | `thông_tư_68_text_46` | 2 | B | `"4.`→`“4.`; `đuc`→`được`; `tm`→`tạm`; `gi`→`gọi`; `min`→`miễn` | runtime,experiment,clean |
| `P71-G1-TT68-004` | `thông_tư_68_text_47` | 2 | B | `goi`→`gọi`; `nhp`→`nhập`; `ngū`→`ngũ`; `phǎi`→`phải`; `đuc`→`được`; `cng`→`cổng`; `đin`→`điện`; `t`→`tử`; `cp`→`cấp`; `yt`→`yết` | runtime,experiment,clean |
| `P71-G1-TT68-004` | `thông_tư_68_text_50` | 2 | B | `gi`→`gọi`; `thi`→`thời`; `hn`→`hạn` | runtime,experiment,clean |
| `P71-G1-TT68-004` | `thông_tư_68_text_51` | 2 | B | `cp`→`cấp`; `tinh`→`tỉnh` | runtime,experiment,clean |
| `P71-G1-TT68-005` | `thông_tư_68_text_53` | 2 | A | `nhim`→`nhiệm`; `ca`→`của`; `đa`→`địa`; `phưong`→`phương` | runtime,experiment,clean |
| `P71-G1-TT68-005` | `thông_tư_68_text_56` | 2 | B | `thc,`→`thức,`; `nhi`→`nhiệm`; `nht`→`nhất` | runtime,experiment,clean |
| `P71-G1-TT68-005` | `thông_tư_68_text_57` | 2 | B | `đ`→`độ`; `tui`→`tuổi`; `chi`→`chỉ`; `đo`→`đạo`; `đú`→`đủ` | runtime,experiment,clean |
| `P71-G1-TT68-005` | `thông_tư_68_text_60` | 2 | B | `nhim`→`nhiệm`; `t`→`tổ`; `chúc,`→`chức,` | runtime,experiment,clean |
| `P71-G1-TT68-005` | `thông_tư_68_text_61` | 2 | B | `trin`→`triển`; `tt`→`tốt`; `nhim`→`nhiệm`; `ca`→`của`; `cå`→`cả`; `h`→`hệ`; `thng`→`thống`; `tr`→`trị` | runtime,experiment,clean |
| `P71-G1-TT68-006` | `thông_tư_68_text_62` | 2 | B | `đa`→`địa`; `phuong;`→`phương;`; `ca`→`của`; `s`→`sự`; `cp`→`cấp`; `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT68-006` | `thông_tư_68_text_66` | 2 | B | `nhp`→`nhập`; `ngǔ;`→`ngũ;` | runtime,experiment,clean |
| `P71-G1-TT68-006` | `thông_tư_68_text_72` | 2 | B | `Chỉ`→`chỉ`; `ca`→`của`; `đa`→`địa`; `phuong`→`phương`; `đon`→`đơn`; `v;`→`vị;`; `chu`→`chịu`; `nhim`→`nhiệm`; `vè`→`về`; `cht`→`chất`; `lung`→`lượng` | runtime,experiment,clean |
| `P71-G1-TT68-006` | `thông_tư_68_text_75` | 2 | B | `hưóng`→`hướng`; `dn,`→`dẫn,`; `đc`→`đốc`; `kim`→`kiểm`; `tt`→`tốt`; `tuyn`→`tuyển`; `qun;`→`quân;`; `hng`→`hằng` | runtime,experiment,clean |
| `P71-G1-TT68-006` | `thông_tư_68_text_77` | 2 | B | `chc`→`chức`; `nghim,`→`nghiệm,`; `so`→`sơ`; `kt,`→`kết,`; `tng`→`tổng`; `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT68-007` | `thông_tư_68_point_101` | 3 | B | `Chi`→`Chỉ`; `đo`→`đạo`; `t`→`tổ`; `chúc`→`chức`; `duyt`→`duyệt`; `vic`→`việc`; `tm`→`tạm`; `hoān`→`hoãn`; `min`→`miễn`; `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT68-007` | `thông_tư_68_point_112` | 3 | A | `thực`→`Thực`; `nhim`→`nhiệm`; `ti`→`tại`; `Khoản`→`khoản`; `chi`→`chỉ`; `đo`→`đạo` | runtime,experiment,clean |
| `P71-G1-TT68-007` | `thông_tư_68_point_118` | 3 | B | `tổ`→`Tổ`; `so`→`sơ`; `tuyn;`→`tuyến;`; `lp`→`lập`; `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT68-007` | `thông_tư_68_point_82` | 3 | A | `thực`→`Thực`; `nhim`→`nhiệm`; `ti`→`tại`; `Khoản`→`khoản`; `chi`→`chỉ`; `đo`→`đạo` | runtime,experiment,clean |
| `P71-G1-TT68-007` | `thông_tư_68_point_86` | 3 | B | `Trc`→`Trực`; `tip`→`tiếp`; `chi`→`chỉ`; `đo`→`đạo`; `tá`→`tác`; `nm`→`nắm`; `chc`→`chắc`; `s`→`số` | runtime,experiment,clean |
| `P71-G1-TT68-008` | `thông_tư_68_text_102` | 3 | B | `nhp`→`nhập`; `ngu`→`ngũ`; `cht`→`chặt`; `chē,`→`chẽ,`; `ch,`→`chủ,`; `bng,`→`bằng,`; `đuc`→`được`; `Chú`→`Chủ`; `tch`→`tịch`; `y`→`Ủy` | runtime,experiment,clean |
| `P71-G1-TT68-008` | `thông_tư_68_text_105` | 3 | B | `phưong;`→`phương;`; `s`→`số`; `lung`→`lượng`; `goi`→`gọi`; `bn`→`bốn`; `ln`→`lần`; `vói`→`với`; `Chỉ`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT68-008` | `thông_tư_68_text_108` | 3 | B | `đng`→`đảng`; `ca`→`của`; `đưc`→`được`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT68-008` | `thông_tư_68_text_110` | 3 | B | `cm`→`cụm`; `y`→`Ủy`; `cp`→`cấp`; `tinh`→`tỉnh` | runtime,experiment,clean |
| `P71-G1-TT68-008` | `thông_tư_68_text_113` | 3 | B | `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT68-009` | `thông_tư_68_text_114` | 3 | B | `báo`→`bảo`; `đm`→`đảm`; `đ`→`đủ`; `Chỉ`→`chỉ`; `cht`→`chất`; `lung`→`lượng` | runtime,experiment,clean |
| `P71-G1-TT68-009` | `thông_tư_68_text_117` | 3 | B | `bo`→`bảo`; `đm`→`đảm`; `ch,`→`chủ,`; `bng,`→`bằng,`; `cht`→`chất`; `lung,`→`lượng,`; `hiu`→`hiệu`; `qu;`→`quả;` | runtime,experiment,clean |
| `P71-G1-TT68-009` | `thông_tư_68_text_83` | 3 | B | `Hi`→`Hội`; `đng`→`đồng`; `s,`→`sở,`; `y`→`Ủy` | runtime,experiment,clean |
| `P71-G1-TT68-009` | `thông_tư_68_text_84` | 3 | B | `cp`→`cấp`; `xā,`→`xã,`; `bo`→`bảo`; `đm`→`đảm`; `đú`→`đủ`; `Chỉ`→`chỉ`; `cht`→`chất`; `lung`→`lượng` | runtime,experiment,clean |
| `P71-G1-TT68-009` | `thông_tư_68_text_88` | 3 | B | `tp`→`tập`; `hun`→`huấn`; `b,`→`bộ,`; `chi`→`chỉ`; `đo`→`đạo`; `so`→`sơ`; `tuyn,`→`tuyển,` | runtime,experiment,clean |
| `P71-G1-TT68-010` | `thông_tư_68_text_89` | 3 | B | `tuyn,`→`tuyển,`; `duyt`→`duyệt`; `cht`→`chặt`; `ch,`→`chẽ,`; `bǎo`→`bảo`; `đm`→`đảm`; `chú,`→`chủ,`; `bng,`→`bằng,` | runtime,experiment,clean |
| `P71-G1-TT68-010` | `thông_tư_68_text_90` | 3 | A | `bch;`→`bạch;`; `to`→`tạo`; `Điều`→`điều`; `kin`→`kiện`; `thun`→`thuận`; `li`→`lợi`; `đ`→`để`; `đưc`→`được`; `so`→`sơ`; `tuyn,`→`tuyển,`; `tuyn`→`tuyển,` | runtime,experiment,clean |
| `P71-G1-TT68-010` | `thông_tư_68_text_96` | 3 | B | `báo`→`bảo`; `đm`→`đảm`; `đú`→`đủ`; `phn,`→`phần,`; `đày`→`đầy`; `đ`→`đủ`; `thit`→`thiết`; `b`→`bị`; `đa`→`địa` | runtime,experiment,clean |
| `P71-G1-TT68-010` | `thông_tư_68_text_97` | 3 | A | `bǎo`→`bảo`; `đm`→`đảm`; `thun`→`thuận`; `li`→`lợi`; `đ`→`đủ`; `Điều`→`điều`; `kin`→`kiện`; `đ`→`để` | runtime,experiment,clean |
| `P71-G1-TT68-010` | `thông_tư_68_text_98` | 3 | B | `tùng`→`từng`; `nhim`→`nhiệm`; `đi`→`đối`; `vói`→`với`; `t`→`tổ`; `chúc,`→`chức,` | runtime,experiment,clean |
| `P71-G1-TT68-011` | `thông_tư_68_point_146` | 4 | B | `Chi`→`Chỉ`; `đo`→`đạo`; `Hi`→`Hội`; `đng`→`đồng`; `tin`→`tiến` | runtime,experiment,clean |
| `P71-G1-TT68-011` | `thông_tư_68_text_119` | 4 | B | `Hi`→`Hội`; `đng`→`đồng`; `Chí`→`Chỉ`; `th`→`thủ`; `vc;`→`vực;`; `gi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT68-011` | `thông_tư_68_text_121` | 4 | B | `Chỉ`→`chỉ`; `gi`→`gọi`; `duyt`→`duyệt`; `nhp`→`nhập`; `ngǔ;`→`ngũ;` | runtime,experiment,clean |
| `P71-G1-TT68-011` | `thông_tư_68_text_124` | 4 | B | `min`→`miễn`; `gi`→`gọi`; `Lp,`→`Lập,`; `chinh`→`chỉnh`; `đy`→`đầy`; `đú`→`đủ`; `h`→`hồ`; `so`→`sơ` | runtime,experiment,clean |
| `P71-G1-TT68-011` | `thông_tư_68_text_125` | 4 | A | `th`→`thủ`; `tc`→`tục`; `đi`→`đối`; `vi`→`với`; `đú`→`đủ`; `Điều`→`điều`; `kin`→`kiện`; `gi`→`gọi`; `đ`→`để` | runtime,experiment,clean |
| `P71-G1-TT68-012` | `thông_tư_68_text_126` | 4 | B | `th`→`thủ`; `vc`→`vực` | runtime,experiment,clean |
| `P71-G1-TT68-012` | `thông_tư_68_text_128` | 4 | B | `Üy`→`Ủy`; `cp`→`cấp`; `noi`→`nơi`; `hot`→`hoạt`; `cng`→`cộng`; `đng`→`đồng`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT68-012` | `thông_tư_68_text_129` | 4 | B | `nhng`→`những`; `ni`→`nội` | runtime,experiment,clean |
| `P71-G1-TT68-012` | `thông_tư_68_text_131` | 4 | A | `kin`→`kiện`; `truòng`→`trường`; `hp`→`hợp`; `tm`→`tạm`; `gi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT68-012` | `thông_tư_68_text_132` | 4 | B | `min`→`diện`; `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT68-013` | `thông_tư_68_text_133` | 4 | B | `din`→`diện`; `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT68-013` | `thông_tư_68_text_134` | 4 | B | `tm`→`tạm`; `min`→`miễn`; `ngũ;`→`ngũ,` | runtime,experiment,clean |
| `P71-G1-TT68-013` | `thông_tư_68_text_135` | 4 | A | `đ`→`đủ`; `Điều`→`điều`; `kin`→`kiện` | runtime,experiment,clean |
| `P71-G1-TT68-013` | `thông_tư_68_text_137` | 4 | B | `tuyn`→`tuyển`; `Hi`→`Hội`; `đng`→`đồng`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT68-013` | `thông_tư_68_text_139` | 4 | B | `tuyn`→`tuyển`; `săn`→`sẵn` | runtime,experiment,clean |
| `P71-G1-TT68-014` | `thông_tư_68_text_141` | 4 | B | `đng`→`đồng`; `nhn`→`nhận`; `qun,`→`quân,`; `thng`→`thống`; `nht`→`nhất`; `cht`→`chốt`; `s;`→`số;`; `Quyết`→`quyết`; `gi`→`gọi`; `nhp`→`nhập`; `ngǔ;`→`ngũ;` | runtime,experiment,clean |
| `P71-G1-TT68-014` | `thông_tư_68_text_143` | 4 | B | `hưóng`→`hướng`; `dn`→`dẫn`; `đưc`→`được`; `nhn`→`nhận`; `Quyết`→`quyết`; `gi`→`gọi`; `lp`→`lập`; `t`→`tờ` | runtime,experiment,clean |
| `P71-G1-TT68-014` | `thông_tư_68_text_144` | 4 | B | `bǎo`→`bảo`; `him`→`hiểm`; `t`→`tế`; `mu),`→`mẫu),`; `nhn`→`nhận`; `ca`→`của`; `y`→`Ủy`; `cp`→`cấp`; `đ`→`để` | runtime,experiment,clean |
| `P71-G1-TT68-014` | `thông_tư_68_text_145` | 4 | B | `Chi`→`Chỉ`; `th`→`thủ`; `vc`→`vực`; `vi`→`với`; `h`→`hồ`; `so`→`sơ` | runtime,experiment,clean |
| `P71-G1-TT68-014` | `thông_tư_68_text_150` | 4 | A | `thng`→`thống`; `nht,`→`nhất,`; `tng`→`từng`; `chng`→`chủng`; `Điều`→`điều`; `kin`→`kiện`; `thi`→`thời`; `tit,`→`tiết,` | runtime,experiment,clean |
| `P71-G1-TT68-015` | `thông_tư_68_clause_183` | 5 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT68-015` | `thông_tư_68_point_161` | 5 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT68-015` | `thông_tư_68_point_171` | 5 | A | `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT68-015` | `thông_tư_68_point_189` | 5 | B | `y`→`Ủy`; `cp`→`cấp`; `tinh`→`tỉnh`; `hip`→`hiệp`; `đng`→`đồng`; `vi`→`với`; `cp`→`cấp`; `l`→`lữ`; `tưong`→`tương` | runtime,experiment,clean |
| `P71-G1-TT68-015` | `thông_tư_68_text_155` | 5 | B | `th`→`thể`; `nm`→`nắm`; `chc`→`chắc`; `tri,`→`trị,`; `đo`→`đạo`; `đc`→`đức`; `nhng`→`những`; `vn`→`vấn` | runtime,experiment,clean |
| `P71-G1-TT68-016` | `thông_tư_68_text_157` | 5 | B | `đ`→`để`; `Chi`→`Chỉ`; `th`→`thủ`; `vc`→`vực`; `đo`→`đơn`; `v`→`vị`; `nhn`→`nhận`; `bit,`→`biết,`; `Phi`→`Phối`; `hp`→`hợp` | runtime,experiment,clean |
| `P71-G1-TT68-016` | `thông_tư_68_text_164` | 5 | B | `cp`→`cấp`; `gi`→`gọi`; `nhp`→`nhập` | runtime,experiment,clean |
| `P71-G1-TT68-016` | `thông_tư_68_text_165` | 5 | B | `ngǔ;`→`ngũ;`; `phi`→`phối`; `hp`→`hợp`; `vói`→`với`; `B`→`Bộ`; `Chi`→`Chỉ`; `s`→`sự`; `cp`→`cấp`; `tinh,`→`tỉnh,`; `Chi`→`Chỉ`; `th`→`thủ` | runtime,experiment,clean |
| `P71-G1-TT68-016` | `thông_tư_68_text_168` | 5 | B | `hoc`→`hoặc`; `ha,`→`hỏa,`; `thu`→`thủy`; `bão`→`bảo`; `đm`→`đảm`; `tuyt`→`tuyệt`; `đi;`→`đối;` | runtime,experiment,clean |
| `P71-G1-TT68-016` | `thông_tư_68_text_172` | 5 | B | `"3.`→`“3.`; `thi`→`thời`; `hn`→`hạn`; `nhn`→`nhận`; `phi`→`phải`; `t`→`tổ`; `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT68-017` | `thông_tư_68_text_173` | 5 | B | `chin`→`chiến`; `mi`→`mới`; `đi`→`đồi`; `(nu`→`(nếu` | runtime,experiment,clean |
| `P71-G1-TT68-017` | `thông_tư_68_text_175` | 5 | B | `v`→`về`; `kip`→`kịp`; `thi`→`thời`; `hip`→`hiệp`; `đng`→`đồng`; `vói`→`với`; `Chi`→`Chỉ`; `thú`→`thủ` | runtime,experiment,clean |
| `P71-G1-TT68-017` | `thông_tư_68_text_177` | 5 | B | `Từ`→`từ`; `nhn`→`nhận`; `ti`→`tỉ`; `l`→`lệ`; `đi`→`đổi` | runtime,experiment,clean |
| `P71-G1-TT68-017` | `thông_tư_68_text_178` | 5 | B | `vói`→`với`; `Chỉ`→`chỉ`; `nhn`→`nhận`; `ca`→`của`; `đa`→`địa`; `phưong`→`phương`; `vi`→`với`; `đon`→`đơn`; `v.`→`vị.` | runtime,experiment,clean |
| `P71-G1-TT68-017` | `thông_tư_68_text_180` | 5 | B | `th`→`thủ`; `vc,`→`vực,`; `y`→`Ủy`; `cp`→`cấp`; `lp`→`lập`; `vǎn`→`văn`; `bn`→`bản`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT68-018` | `thông_tư_68_text_181` | 5 | B | `đi`→`đổi`; `(nu`→`(nếu`; `ti`→`tại`; `đon`→`đơn`; `v.`→`vị.`; `Hng`→`Hằng`; `nghim,`→`nghiệm,`; `so`→`sơ`; `kt,`→`kết,`; `tng`→`tổng` | runtime,experiment,clean |
| `P71-G1-TT68-018` | `thông_tư_68_text_188` | 5 | B | `nhp),`→`nhập),`; `cht`→`chốt`; `s,`→`số,`; `phưong`→`phương`; `nhn`→`nhận`; `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT68-018` | `thông_tư_68_text_190` | 5 | B | `đưong`→`đương`; `(cp`→`(cấp`; `dưi`→`dưới`; `trc`→`trực`; `tip`→`tiếp`; `đon`→`đơn`; `v`→`vị`; `B);`→`Bộ);` | runtime,experiment,clean |
| `P71-G1-TT68-018` | `thông_tư_68_clause_213` | 6 | B | `Tng`→`Tổng`; `muu`→`mưu`; `trung,`→`trưởng,`; `tinh,`→`tỉnh,`; `phó`→`phố` | runtime,experiment,clean |
| `P71-G1-TT68-018` | `thông_tư_68_text_193` | 6 | B | `(cp`→`(cấp`; `trc`→`trực`; `tip`→`tiếp`; `cp`→`cấp`; `su`→`sư`; `tưong`→`tương`; `đưong).`→`đương).` | runtime,experiment,clean |
| `P71-G1-TT68-019` | `thông_tư_68_text_196` | 6 | B | `v`→`vụ`; `s`→`sự` | runtime,experiment,clean |
| `P71-G1-TT68-019` | `thông_tư_68_text_197` | 6 | B | `cp`→`cấp`; `thng`→`thống`; `nht`→`nhất`; `v`→`về`; `Chỉ`→`chỉ`; `s`→`sự`; `goi`→`gọi`; `nhp`→`nhập`; `ngǔ`→`ngũ`; `thc`→`thực` | runtime,experiment,clean |
| `P71-G1-TT68-019` | `thông_tư_68_text_198` | 6 | B | `hin`→`hiện`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT68-019` | `thông_tư_68_text_201` | 6 | B | `hip`→`hiệp`; `đng`→`đồng`; `vói`→`với`; `y`→`Ủy`; `cp`→`cấp`; `tinh,`→`tỉnh,`; `y`→`Ủy`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT68-019` | `thông_tư_68_text_202` | 6 | B | `Chi`→`Chỉ`; `th`→`thủ`; `vc`→`vực`; `chu`→`chịu`; `nhim`→`nhiệm`; `nhng`→`những`; `ni`→`nội`; `hip`→`hiệp`; `đng.".`→`đồng.”.` | runtime,experiment,clean |
| `P71-G1-TT68-020` | `thông_tư_68_text_205` | 6 | B | `hp`→`hợp`; `cp`→`cấp`; `tinh`→`tỉnh`; `L`→`Lễ`; `nhn`→`nhận`; `ti`→`tại`; `Chi`→`Chỉ` | runtime,experiment,clean |
| `P71-G1-TT68-020` | `thông_tư_68_text_206` | 6 | B | `th`→`thủ`; `vc`→`vực`; `hoc`→`hoặc`; `cm`→`cụm`; `Chi`→`Chỉ`; `th`→`thủ`; `vc`→`vực`; `y`→`Ủy` | runtime,experiment,clean |
| `P71-G1-TT68-020` | `thông_tư_68_text_207` | 6 | B | `cp`→`cấp`; `tinh`→`tỉnh`; `đm`→`đảm`; `trng`→`trọng`; `gon`→`gọn` | runtime,experiment,clean |
| `P71-G1-TT68-020` | `thông_tư_68_text_208` | 6 | B | `tit`→`tiết`; `kim,`→`kiệm,`; `to`→`tạo`; `phn`→`phấn`; `khi`→`khởi`; `ca`→`của`; `hi`→`hội`; `bn`→`bản` | runtime,experiment,clean |
| `P71-G1-TT68-020` | `thông_tư_68_text_209` | 6 | B | `giao,`→`giao`; `nhn`→`nhận`; `gia`→`giữa`; `đa`→`địa`; `phưong`→`phương`; `đon`→`đơn`; `v`→`vị`; `đưc`→`được`; `kt`→`kết`; `cui`→`cuối`; `chưong`→`chương` | runtime,experiment,clean |
| `P71-G1-TT68-021` | `thông_tư_68_text_215` | 6 | A | `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT68-021` | `thông_tư_68_text_219` | 6 | B | `đồng`→`động`; `Lănh`→`Lãnh`; `đo`→`đạo` | runtime,experiment,clean |
| `P71-G1-TT68-021` | `thông_tư_68_text_221` | 6 | B | `tinh`→`tỉnh` | runtime,experiment,clean |
| `P71-G1-TT68-021` | `thông_tư_68_text_222` | 6 | B | `ph`→`phố` | runtime,experiment,clean |
| `P71-G1-TT68-021` | `thông_tư_68_text_224` | 6 | B | `đu`→`đầu`; `mi`→`mối` | runtime,experiment,clean |
| `P71-G1-TT68-022` | `thông_tư_68_text_225` | 6 | B | `Cuc`→`Cục`; `Kim`→`Kiểm`; `VBQPPLvà`→`VBQPPLVà`; `XLVPHC/B`→`XLVPHC/Bộ`; `Tu`→`Tư` | runtime,experiment,clean |
| `P71-G1-TT68-022` | `thông_tư_68_text_227` | 6 | B | `Cc`→`Cục`; `ch`→`chế` | runtime,experiment,clean |
| `P71-G1-TT68-022` | `thông_tư_68_text_228` | 6 | B | `Đai`→`Đại`; `tuóng`→`tướng`; `Nguyn`→`Nguyễn`; `Curong`→`Cương` | runtime,experiment,clean |
| `P71-G1-TT88-001` | `thông_tư_88_text_2` | 1 | A | `CONG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHĩA`→`NGHĨA`; `VI乖T`→`VIỆT` | runtime,experiment,clean |
| `P71-G1-TT88-001` | `thông_tư_88_text_20` | 1 | A | `chc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT88-001` | `thông_tư_88_text_22` | 1 | A | `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-001` | `thông_tư_88_text_7` | 1 | A | `cúa`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-001` | `thông_tư_88_text_43` | 2 | A | `kim`→`kiểm` | runtime,experiment,clean |
| `P71-G1-TT88-002` | `thông_tư_88_text_46` | 2 | A | `goi`→`gọi`; `phc`→`phục`; `v`→`vụ`; `ti`→`tại`; `tuyn`→`tuyển`; `dng`→`dụng` | runtime,experiment,clean |
| `P71-G1-TT88-002` | `thông_tư_88_text_47` | 2 | A | `chc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT88-002` | `thông_tư_88_text_48` | 2 | A | `nhim`→`nhiệm`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-002` | `thông_tư_88_text_52` | 2 | A | `Điều`→`điều`; `chinh`→`chỉnh`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-002` | `thông_tư_88_text_53` | 2 | A | `k`→`kỳ` | runtime,experiment,clean |
| `P71-G1-TT88-003` | `thông_tư_88_text_54` | 2 | A | `cu`→`cầu`; `đi`→`đối`; `vi`→`với`; `h`→`hạ`; `sǐ`→`sĩ`; `sǐ`→`sĩ`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-003` | `thông_tư_88_text_55` | 2 | A | `ngǔ;`→`ngũ;`; `chc`→`chức`; `Quốc`→`quốc`; `chúc`→`chức`; `Quốc`→`quốc` | runtime,experiment,clean |
| `P71-G1-TT88-003` | `thông_tư_88_text_57` | 2 | A | `cp`→`cấp`; `đi`→`đối`; `vi`→`với` | runtime,experiment,clean |
| `P71-G1-TT88-003` | `thông_tư_88_text_58` | 2 | A | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT88-003` | `thông_tư_88_text_60` | 2 | A | `đon`→`đơn`; `v,`→`vị,`; `đn`→`đến`; `vic`→`việc`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-004` | `thông_tư_88_text_61` | 2 | A | `kim`→`kiểm` | runtime,experiment,clean |
| `P71-G1-TT88-004` | `thông_tư_88_clause_100` | 3 | A | `tuyn`→`tuyển`; `vic`→`việc` | runtime,experiment,clean |
| `P71-G1-TT88-004` | `thông_tư_88_clause_78` | 3 | A | `tuyn`→`tuyển`; `vic`→`việc`; `kim`→`kiểm` | runtime,experiment,clean |
| `P71-G1-TT88-004` | `thông_tư_88_clause_82` | 3 | A | `vic`→`việc`; `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT88-004` | `thông_tư_88_clause_85` | 3 | A | `Hi`→`$`; `đng`→`Hội`; `khám`→`đồng`; `sức`→`khám`; `khỏe`→`sức`; `khu`→`khỏe`; `vc`→`khu`; `là`→`vực`; `hi`→`là`; `đng`→`hội`; `chuyên`→`đồng`; `môn,`→`chuyên`; `hot`→`môn,`; `đng`→`hoạt` | runtime,experiment,clean |
| `P71-G1-TT88-005` | `thông_tư_88_clause_92` | 3 | A | `vic`→`việc` | runtime,experiment,clean |
| `P71-G1-TT88-005` | `thông_tư_88_text_101` | 3 | A | `đi`→`đối`; `vói`→`với`; `hoc`→`hoặc` | runtime,experiment,clean |
| `P71-G1-TT88-005` | `thông_tư_88_text_102` | 3 | A | `d`→`dự`; `tuyn`→`tuyển`; `truóc`→`trước`; `k`→`kỳ`; `hoc`→`hoặc`; `tuyn`→`tuyển`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-005` | `thông_tư_88_text_77` | 3 | A | `tù`→`từ`; `ng`→`ngữ`; `đuc`→`được`; `hiu`→`hiểu`; `nhu`→`như` | runtime,experiment,clean |
| `P71-G1-TT88-005` | `thông_tư_88_text_79` | 3 | A | `so`→`sơ`; `b`→`bộ`; `đi`→`đối`; `vói`→`với`; `đuc`→`được`; `goi`→`gọi`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT88-006` | `thông_tư_88_text_83` | 3 | A | `lun`→`luận`; `đi`→`đối`; `vi`→`với`; `đưc`→`được`; `goi`→`gọi`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT88-006` | `thông_tư_88_text_87` | 3 | A | `uong`→`ương`; `goi`→`gọi`; `cp`→`cấp`; `lp`→`lập`; `ngh`→`nghị` | runtime,experiment,clean |
| `P71-G1-TT88-006` | `thông_tư_88_text_88` | 3 | A | `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `vc`→`vực`; `đuc`→`được`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-006` | `thông_tư_88_text_93` | 3 | A | `nhp`→`nhập`; `ngǔ`→`ngũ`; `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT88-006` | `thông_tư_88_text_94` | 3 | A | `nhm`→`nhằm`; `li`→`lại` | runtime,experiment,clean |
| `P71-G1-TT88-007` | `thông_tư_88_text_97` | 3 | A | `hot`→`hoạt`; `đng`→`động`; `Th`→`Thủ`; `trưng`→`trưởng`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận`; `(tù`→`(từ`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT88-007` | `thông_tư_88_clause_118` | 4 | A | `Hi`→`Hội`; `đng`→`đồng`; `so`→`sơ`; `tuyn`→`tuyển`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-007` | `thông_tư_88_clause_121` | 4 | A | `Hi`→`Hội`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-007` | `thông_tư_88_clause_125` | 4 | A | `tuyn`→`tuyển`; `dng`→`dụng`; `vic`→`việc` | runtime,experiment,clean |
| `P71-G1-TT88-007` | `thông_tư_88_clause_131` | 4 | A | `Hi`→`Hội`; `đng`→`đồng`; `tuyn`→`tuyển`; `dng`→`dụng`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-008` | `thông_tư_88_text_117` | 4 | A | `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-008` | `thông_tư_88_text_120` | 4 | A | `tuyn`→`tuyển`; `d`→`dự`; `tuyn`→`tuyển`; `sự.`→`sự` | runtime,experiment,clean |
| `P71-G1-TT88-008` | `thông_tư_88_text_122` | 4 | A | `hot`→`hoạt`; `đng`→`động`; `đc`→`đốc`; `vin`→`viện`; `lp`→`lập` | runtime,experiment,clean |
| `P71-G1-TT88-008` | `thông_tư_88_text_124` | 4 | A | `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT88-008` | `thông_tư_88_text_126` | 4 | A | `Quân`→`quân`; `đuc`→`được`; `tuyn`→`tuyển`; `dng`→`dụng`; `Hi`→`Hội`; `đng`→`đồng`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-009` | `thông_tư_88_text_127` | 4 | A | `khe`→`khỏe`; `ca`→`của`; `vin`→`viện`; `nhm`→`nhằm` | runtime,experiment,clean |
| `P71-G1-TT88-009` | `thông_tư_88_text_128` | 4 | A | `cu`→`cầu`; `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `b`→`bộ`; `Quân`→`quân`; `to`→`tạo`; `sī`→`sĩ` | runtime,experiment,clean |
| `P71-G1-TT88-009` | `thông_tư_88_text_130` | 4 | A | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT88-009` | `thông_tư_88_text_132` | 4 | A | `hot`→`hoạt`; `đng`→`động`; `đc`→`đốc`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT88-009` | `thông_tư_88_text_139` | 4 | A | `chc`→`chức`; `Quốc`→`quốc`; `khiu`→`khiếu`; `ni`→`nại`; `v`→`về` | runtime,experiment,clean |
| `P71-G1-TT88-010` | `thông_tư_88_text_145` | 4 | A | `Đt`→`Đạt`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-010` | `thông_tư_88_text_146` | 4 | A | `goi`→`gọi`; `đi`→`đối`; `vi`→`với`; `nghin`→`nghiện`; `cht`→`chất`; `tin`→`tiền`; `cht`→`chất` | runtime,experiment,clean |
| `P71-G1-TT88-010` | `thông_tư_88_text_148` | 4 | A | `ca`→`của`; `cht`→`chất`; `tin`→`tiền`; `cht.`→`chất.` | runtime,experiment,clean |
| `P71-G1-TT88-010` | `thông_tư_88_art_184` | 5 | A | `Phưong`→`Phương`; `súrc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-010` | `thông_tư_88_clause_165` | 5 | A | `tiêu`→`Tiêu`; `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `b;`→`bộ;`; `to`→`tạo`; `d`→`dự` | runtime,experiment,clean |
| `P71-G1-TT88-011` | `thông_tư_88_clause_172` | 5 | A | `tiêu`→`Tiêu`; `tuyn`→`tuyển`; `dng`→`dụng` | runtime,experiment,clean |
| `P71-G1-TT88-011` | `thông_tư_88_clause_182` | 5 | A | `vn`→`vấn` | runtime,experiment,clean |
| `P71-G1-TT88-011` | `thông_tư_88_clause_185` | 5 | A | `Phuong`→`Phương` | runtime,experiment,clean |
| `P71-G1-TT88-011` | `thông_tư_88_point_161` | 5 | A | `tiêu`→`Tiêu`; `Đt`→`Đạt`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-011` | `thông_tư_88_point_167` | 5 | A | `Tiu`→`Tiêu`; `chun`→`chuẩn`; `Đt`→`Đạt`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-012` | `thông_tư_88_point_169` | 5 | A | `tiêu`→`Tiêu`; `Đi`→`Đối`; `vi`→`với`; `chúc`→`chức`; `b`→`bộ`; `k`→`kỹ`; `thut`→`thuật` | runtime,experiment,clean |
| `P71-G1-TT88-012` | `thông_tư_88_point_174` | 5 | A | `tiêu`→`Tiêu`; `Đt`→`Đạt`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-012` | `thông_tư_88_point_176` | 5 | A | `tiêu`→`Tiêu`; `Đi`→`Đối`; `vi`→`với`; `chúc`→`chức`; `tuyn`→`tuyển`; `dng`→`dụng` | runtime,experiment,clean |
| `P71-G1-TT88-012` | `thông_tư_88_point_187` | 5 | A | `điểm`→`Điểm`; `Chi`→`Chỉ`; `trng`→`trạng`; `rt`→`rất`; `tt;`→`tốt;` | runtime,experiment,clean |
| `P71-G1-TT88-012` | `thông_tư_88_point_188` | 5 | A | `điểm`→`Điểm`; `Chi`→`Chỉ`; `trng`→`trạng`; `tt;`→`tốt;` | runtime,experiment,clean |
| `P71-G1-TT88-013` | `thông_tư_88_point_189` | 5 | A | `trng`→`trạng` | runtime,experiment,clean |
| `P71-G1-TT88-013` | `thông_tư_88_point_190` | 5 | A | `trng`→`trạng` | runtime,experiment,clean |
| `P71-G1-TT88-013` | `thông_tư_88_point_191` | 5 | A | `trng`→`trạng` | runtime,experiment,clean |
| `P71-G1-TT88-013` | `thông_tư_88_text_170` | 5 | A | `hp,`→`hẹp,`; `lc`→`lực`; `Quân`→`quân`; `B`→`Bộ` | runtime,experiment,clean |
| `P71-G1-TT88-013` | `thông_tư_88_text_173` | 5 | A | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT88-014` | `thông_tư_88_text_178` | 5 | A | `hp,`→`hẹp,`; `ngun`→`nguồn`; `lc`→`lực`; `Quân`→`quân` | runtime,experiment,clean |
| `P71-G1-TT88-014` | `thông_tư_88_art_205` | 6 | A | `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-014` | `thông_tư_88_clause_193` | 6 | A | `Phuong`→`Phương` | runtime,experiment,clean |
| `P71-G1-TT88-014` | `thông_tư_88_clause_210` | 6 | A | `Ni`→`Nội`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-014` | `thông_tư_88_clause_216` | 6 | A | `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-015` | `thông_tư_88_point_192` | 6 | A | `trng`→`trạng`; `rt`→`rất` | runtime,experiment,clean |
| `P71-G1-TT88-015` | `thông_tư_88_point_196` | 6 | A | `loại`→`Loại`; `Tt`→`Tất`; `c`→`cả`; `Chỉ`→`chỉ`; `đu`→`đều`; `đt`→`đạt` | runtime,experiment,clean |
| `P71-G1-TT88-015` | `thông_tư_88_point_197` | 6 | A | `loại`→`Loại`; `nht`→`nhất`; `Chỉ`→`chỉ`; `b`→`bị` | runtime,experiment,clean |
| `P71-G1-TT88-015` | `thông_tư_88_point_198` | 6 | A | `loại`→`Loại`; `nht`→`nhất`; `Chỉ`→`chỉ`; `b`→`bị` | runtime,experiment,clean |
| `P71-G1-TT88-015` | `thông_tư_88_point_199` | 6 | A | `Loi`→`Loại`; `nht`→`nhất`; `Chỉ`→`chỉ`; `b`→`bị` | runtime,experiment,clean |
| `P71-G1-TT88-016` | `thông_tư_88_point_200` | 6 | A | `Loi`→`Lợi`; `nht`→`nhất`; `Chỉ`→`chỉ`; `b`→`bị` | runtime,experiment,clean |
| `P71-G1-TT88-016` | `thông_tư_88_point_201` | 6 | A | `Loi`→`Loại`; `nht`→`nhất`; `chi`→`chỉ`; `tiu`→`tiêu`; `b`→`bị` | runtime,experiment,clean |
| `P71-G1-TT88-016` | `thông_tư_88_point_211` | 6 | A | `tin`→`tiền`; `s`→`sử`; `Bệnh`→`bệnh`; `bn`→`bản` | runtime,experiment,clean |
| `P71-G1-TT88-016` | `thông_tư_88_text_203` | 6 | A | `DÁM`→`ĐẢM` | runtime,experiment,clean |
| `P71-G1-TT88-016` | `thông_tư_88_text_204` | 6 | A | `MUc`→`Mục`; `sức`→`SỨC`; `khỏe`→`KHỔE`; `THÚC`→`THỰC`; `HIĘN`→`HIỆN`; `NGHÃA`→`NGHĨA`; `VU`→`VỤ`; `SU`→`SỰ` | runtime,experiment,clean |
| `P71-G1-TT88-017` | `thông_tư_88_text_208` | 6 | A | `t`→`tế`; `ca`→`của`; `chi`→`chỉ`; `s`→`sự`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT88-017` | `thông_tư_88_text_209` | 6 | A | `th`→`thủ`; `vc`→`vực` | runtime,experiment,clean |
| `P71-G1-TT88-017` | `thông_tư_88_text_214` | 6 | A | `nhng`→`những`; `min`→`miễn`; `ti`→`tại`; `mục`→`Mục`; `Ph`→`Phụ` | runtime |
| `P71-G1-TT88-017` | `thông_tư_88_clause_238` | 7 | A | `Hi`→`Hội`; `đng`→`đồng`; `vc`→`vực` | runtime,experiment,clean |
| `P71-G1-TT88-017` | `thông_tư_88_clause_257` | 7 | A | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `vc`→`vực` | runtime,experiment,clean |
| `P71-G1-TT88-018` | `thông_tư_88_point_229` | 7 | A | `chinh`→`chỉnh`; `ca`→`của`; `đưc`→`được`; `goi`→`gọi`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-018` | `thông_tư_88_point_232` | 7 | A | `Lp`→`Lập`; `mục`→`mắc`; `thuc`→`thuộc`; `min`→`miễn` | runtime |
| `P71-G1-TT88-018` | `thông_tư_88_point_235` | 7 | A | `Tng`→`Tổng`; `hp,`→`hợp,`; `thng`→`thống`; `kt`→`kết`; `qu`→`quả`; `so`→`sơ`; `tuyn`→`tuyển`; `Mu`→`Mẫu` | runtime,experiment,clean |
| `P71-G1-TT88-018` | `thông_tư_88_point_241` | 7 | A | `Hi`→`Hội`; `đng`→`đồng`; `đc`→`đốc`; `vin`→`viện`; `hoc`→`hoặc`; `đc`→`đốc` | runtime,experiment,clean |
| `P71-G1-TT88-018` | `thông_tư_88_point_243` | 7 | A | `đc`→`đốc`; `vin`→`viện`; `hoc`→`hoặc`; `đc`→`đốc` | runtime,experiment,clean |
| `P71-G1-TT88-019` | `thông_tư_88_point_245` | 7 | A | `U`→`Uỷ`; `Thưng`→`Thường`; `trc`→`trực`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng`; `b`→`bộ`; `vin,`→`viện,` | runtime,experiment,clean |
| `P71-G1-TT88-019` | `thông_tư_88_point_247` | 7 | A | `u`→`uỷ`; `b,`→`bộ,`; `đon`→`đơn`; `v`→`vị`; `gm:`→`gồm:`; `bệnh`→`Bệnh` | runtime,experiment,clean |
| `P71-G1-TT88-019` | `thông_tư_88_text_226` | 7 | A | `cp`→`cấp`; `gi`→`gọi`; `tuyn`→`tuyển`; `đi`→`đối`; `vi`→`với` | runtime,experiment,clean |
| `P71-G1-TT88-019` | `thông_tư_88_text_230` | 7 | A | `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-019` | `thông_tư_88_text_234` | 7 | A | `Hi`→`Hội`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT88-020` | `thông_tư_88_text_236` | 7 | A | `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-020` | `thông_tư_88_text_240` | 7 | A | `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-020` | `thông_tư_88_text_242` | 7 | A | `t`→`tế`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT88-020` | `thông_tư_88_text_244` | 7 | A | `t`→`tế`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT88-020` | `thông_tư_88_text_246` | 7 | A | `t,`→`tế,`; `t`→`tế`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT88-021` | `thông_tư_88_text_248` | 7 | A | `vin,`→`viện,`; `t,`→`tế,`; `t`→`tế`; `trm`→`trạm`; `t;`→`tế;`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT88-021` | `thông_tư_88_text_249` | 7 | A | `th`→`thủ`; `vc`→`vực`; `đi`→`đại`; `din`→`diện`; `đon`→`đơn`; `v`→`vị`; `trưòng`→`trường`; `hp`→`hợp` | runtime,experiment,clean |
| `P71-G1-TT88-021` | `thông_tư_88_text_250` | 7 | A | `th`→`thể`; `cưng`→`cường`; `b,`→`bộ,`; `t`→`tế`; `cp`→`cấp`; `tinh`→`tỉnh`; `hoc`→`hoặc`; `B`→`Bộ`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT88-021` | `thông_tư_88_text_251` | 7 | A | `s`→`sự`; `cp`→`cấp`; `tinh`→`tỉnh`; `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `tinh`→`tỉnh`; `Quyết`→`quyết`; `ngun`→`nguồn` | runtime,experiment,clean |
| `P71-G1-TT88-021` | `thông_tư_88_text_254` | 7 | A | `phn,`→`phận,`; `ti`→`tại`; `Khoản`→`khoản`; `phi`→`phải`; `chng`→`chứng`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT88-022` | `thông_tư_88_text_255` | 7 | A | `ngh`→`nghề`; `hoc`→`hoặc`; `Giấy`→`giấy`; `ngh`→`nghề`; `hp`→`hợp`; `vi`→`với`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-022` | `thông_tư_88_text_263` | 8 | A | `kt`→`kết`; `lun`→`luận`; `đi`→`đối`; `vi`→`với`; `tng`→`từng`; `đuc`→`được` | runtime,experiment,clean |
| `P71-G1-TT88-022` | `thông_tư_88_text_264` | 8 | A | `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT88-022` | `thông_tư_88_text_268` | 8 | A | `t`→`tế`; `cp)`→`cấp)`; `kt`→`kết`; `qu`→`quả` | runtime,experiment,clean |
| `P71-G1-TT88-022` | `thông_tư_88_text_269` | 8 | A | `th`→`thủ`; `vc`→`vực` | runtime,experiment,clean |
| `P71-G1-TT88-023` | `thông_tư_88_text_274` | 8 | A | `huóng`→`hướng`; `dn`→`dẫn`; `vè`→`về`; `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT88-023` | `thông_tư_88_text_275` | 8 | A | `tc`→`tắc`; `vic`→`việc`; `tng`→`từng`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT88-023` | `thông_tư_88_text_276` | 8 | A | `đng;`→`đồng;`; `hi`→`hội`; `chn`→`chẩn`; `gi`→`gửi`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT88-023` | `thông_tư_88_text_277` | 8 | A | `s`→`sự`; `kim`→`kiểm`; `co`→`ở`; `Sở`→`cơ`; `Y`→`sở`; `tế`→`y`; `trong`→`tế`; `trưng`→`trong`; `hp`→`trường`; `cần`→`hợp`; `thiết;`→`cần`; `trc`→`thiết;`; `tip`→`trực`; `phân`→`tiếp`; `loại`→`phân`; `sc`→`loại` | runtime,experiment,clean |
| `P71-G1-TT88-023` | `thông_tư_88_text_278` | 8 | A | `khe`→`khỏe`; `phiu`→`phiếu`; `nghim`→`nghiệm` | runtime,experiment,clean |
| `P71-G1-TT88-024` | `thông_tư_88_clause_319` | 9 | A | `tc`→`tắc`; `vic`→`việc`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `vc`→`vực` | runtime,experiment,clean |
| `P71-G1-TT88-024` | `thông_tư_88_point_308` | 9 | A | `y`→`Ủy`; `Thưng`→`Thường`; `trc,`→`trực,`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng`; `nhim`→`nhiệm`; `lp`→`lập`; `d`→`dự` | runtime,experiment,clean |
| `P71-G1-TT88-024` | `thông_tư_88_point_331` | 9 | A | `cn`→`cận`; `thúc`→`thức`; `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT88-024` | `thông_tư_88_point_339` | 9 | A | `Thời`→`thời`; `đa`→`địa`; `lnh`→`lệnh`; `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT88-024` | `thông_tư_88_text_309` | 9 | A | `tng`→`tổng`; `hp`→`hợp`; `quyt`→`quyết`; `phc`→`phục`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT88-025` | `thông_tư_88_text_310` | 9 | A | `chú`→`chủ`; `phi`→`phối`; `hp`→`hợp`; `vói`→`với`; `úy`→`ủy`; `cúa`→`của`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-025` | `thông_tư_88_text_312` | 9 | A | `khe`→`khỏe`; `liu`→`liệu`; `Hi`→`Hội`; `đng`→`đồng`; `khỏe,`→`khỏe` | runtime,experiment,clean |
| `P71-G1-TT88-025` | `thông_tư_88_text_317` | 9 | A | `đng`→`đồng`; `chi`→`chỉ`; `nghim`→`nghiệm`; `cu`→`cầu`; `đ`→`để`; `kt`→`kết`; `lun`→`luận` | runtime,experiment,clean |
| `P71-G1-TT88-025` | `thông_tư_88_text_323` | 9 | A | `loi`→`loại`; `Hi`→`Hội`; `đng`→`đồng`; `kt`→`kết`; `lun`→`luận`; `phiu`→`phiếu`; `kin`→`ý` | runtime,experiment,clean |
| `P71-G1-TT88-025` | `thông_tư_88_text_326` | 9 | A | `đ`→`đủ`; `bn,`→`bản,`; `ch`→`chữ`; `ca`→`của`; `tng`→`từng`; `Hi`→`Hội`; `đng.`→`đồng.` | runtime,experiment,clean |
| `P71-G1-TT88-026` | `thông_tư_88_text_332` | 9 | A | `chc`→`chức`; `thn`→`thận`; `đuòng`→`đường` | runtime,experiment,clean |
| `P71-G1-TT88-026` | `thông_tư_88_text_334` | 9 | A | `ső);`→`số);`; `bng`→`ổ`; `tng`→`bụng`; `quát;`→`tổng`; `điện`→`quát;`; `tim;`→`điện`; `X-quang`→`tim;`; `tim`→`X-quang`; `phi`→`tim`; `thng;`→`phổi`; `xét`→`thẳng;`; `nghim`→`xét` | runtime,experiment,clean |
| `P71-G1-TT88-026` | `thông_tư_88_text_335` | 9 | A | `nuóc`→`nước`; `tiu`→`tiểu`; `hin`→`hiện`; `Chú`→`Chủ`; `tch`→`tịch`; `Hi`→`Hội`; `đng`→`đồng`; `chi`→`chỉ`; `nghim`→`nghiệm` | runtime,experiment,clean |
| `P71-G1-TT88-026` | `thông_tư_88_text_336` | 9 | A | `cu`→`cầu`; `đ`→`để`; `kt`→`kết`; `lun`→`luận`; `đuc`→`được` | runtime,experiment,clean |
| `P71-G1-TT88-026` | `thông_tư_88_clause_369` | 10 | A | `(Đuơc`→`(Được`; `bő).`→`bỏ).` | runtime,experiment,clean |
| `P71-G1-TT88-027` | `thông_tư_88_point_349` | 10 | A | `chinh`→`chỉnh`; `Phiu`→`Phiếu`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-027` | `thông_tư_88_text_346` | 10 | A | `chp`→`chụp`; `phi`→`phổi`; `thng.`→`thẳng.` | runtime,experiment,clean |
| `P71-G1-TT88-027` | `thông_tư_88_text_347` | 10 | A | `tổ`→`Tổ`; `tu`→`tư`; `vn`→`vấn`; `nghim`→`nghiệm`; `ca`→`của`; `Luật`→`luật`; `v`→`về` | runtime,experiment,clean |
| `P71-G1-TT88-027` | `thông_tư_88_text_354` | 10 | A | `hng`→`hằng`; `chnh`→`chỉnh` | runtime,experiment,clean |
| `P71-G1-TT88-027` | `thông_tư_88_text_357` | 10 | A | `thun`→`thuận`; `li`→`lợi`; `ngui`→`người`; `bǎo`→`bảo`; `đm`→`đảm`; `đ`→`đủ`; `Điều`→`điều`; `kin`→`kiện`; `ti`→`tối`; `thiếu`→`thiểu`; `đ`→`để`; `đi`→`đối`; `vói`→`với` | runtime,experiment,clean |
| `P71-G1-TT88-028` | `thông_tư_88_text_361` | 10 | A | `sán`→`sản`; `ph`→`phụ`; `phái`→`phải`; `đm`→`đảm`; `báo`→`bảo`; `n`→`ồn` | runtime,experiment,clean |
| `P71-G1-TT88-028` | `thông_tư_88_text_365` | 10 | A | `kt`→`kết`; `lun.`→`luận.`; `nghim,`→`nghiệm,`; `chp`→`chụp`; `b`→`bố`; `vc`→`vực`; `nhung`→`nhưng`; `phi`→`phải`; `bo`→`bảo`; `đm`→`đảm` | runtime,experiment,clean |
| `P71-G1-TT88-028` | `thông_tư_88_clause_388` | 11 | A | `Nhng`→`Những`; `cn`→`cần` | runtime,experiment,clean |
| `P71-G1-TT88-028` | `thông_tư_88_point_382` | 11 | A | `Hi`→`Hội`; `đng`→`đồng`; `mi`→`mỗi`; `ni`→`nội` | runtime,experiment,clean |
| `P71-G1-TT88-028` | `thông_tư_88_point_389` | 11 | A | `Trưng`→`Trường`; `hp`→`hợp`; `mục`→`mắc`; `cp`→`cấp`; `th`→`thể`; `gim`→`giảm` | runtime |
| `P71-G1-TT88-029` | `thông_tư_88_point_401` | 11 | A | `Trưng`→`Trường`; `hp`→`hợp`; `mục`→`mắc`; `Bệnh`→`bệnh`; `đưc`→`được`; `mục`→`Mục` | runtime |
| `P71-G1-TT88-029` | `thông_tư_88_text_383` | 11 | A | `ct`→`cột`; `"điểm";`→`“Điểm”;`; `tt`→`tắt`; `s`→`số`; `ct`→`ở`; `"Lý`→`cột`; `do";`→`“Lý`; `ký`→`do”;` | runtime,experiment,clean |
| `P71-G1-TT88-029` | `thông_tư_88_text_392` | 11 | A | `cnh`→`cạnh`; `th`→`thể`; `bng`→`bằng`; `tù`→`từ`; `t`→`tế`; `gia`→`giữa`; `ngoc`→`ngoặc`; `đon).`→`đơn).`; `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT88-029` | `thông_tư_88_text_394` | 11 | A | `loi`→`loại` | runtime,experiment,clean |
| `P71-G1-TT88-029` | `thông_tư_88_text_396` | 11 | A | `đng`→`đồng`; `vc17`→`vực17`; `gi`→`gửi`; `ti`→`tới`; `ti`→`tại`; `Sở`→`sở`; `Y`→`y` | runtime,experiment,clean |
| `P71-G1-TT88-030` | `thông_tư_88_text_397` | 11 | A | `đ`→`để`; `kt`→`kết`; `lun`→`luận`; `ti`→`tối`; `phi`→`phải`; `kt`→`kết`; `lun`→`luận`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT88-030` | `thông_tư_88_text_398` | 11 | A | `trưng`→`trường`; `hp`→`hợp` | runtime,experiment,clean |
| `P71-G1-TT88-030` | `thông_tư_88_text_402` | 11 | A | `Ph`→`Phụ`; `lc`→`lục`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-030` | `thông_tư_88_text_403` | 11 | A | `vc19`→`$`; `đánh`→`^{19}`; `giá`→`$`; `đy`→`$`; `đú,`→`đánh`; `toàn`→`giá`; `din`→`đầy`; `chc`→`đủ,`; `năng`→`toàn`; `cơ`→`diện`; `quan`→`chức`; `b`→`năng`; `Bệnh`→`cơ`; `tật,`→`quan`; `mức`→`bị`; `độ`→`bệnh`; `nh`→`tật,` | runtime,experiment,clean |
| `P71-G1-TT88-030` | `thông_tư_88_clause_423` | 12 | A | `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `tinh`→`tỉnh`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT88-031` | `thông_tư_88_clause_427` | 12 | A | `cu`→`cầu`; `Kt`→`Kết`; `lun`→`luận`; `phǎi`→`phải`; `r`→`rõ`; `trng`→`trạng` | runtime,experiment,clean |
| `P71-G1-TT88-031` | `thông_tư_88_point_431` | 12 | A | `Đon`→`Đơn`; `đ`→`đề`; `ngh`→`nghị`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-031` | `thông_tư_88_text_424` | 12 | A | `s`→`sự`; `khiu`→`khiếu`; `ni`→`nại`; `đn`→`đến`; `ca`→`của`; `đuc`→`được`; `goi`→`gọi` | runtime,experiment,clean |
| `P71-G1-TT88-031` | `thông_tư_88_text_428` | 12 | A | `Bệnh`→`bệnh`; `mục`→`Mục`; `mục`→`Mục`; `Ph`→`Phụ`; `lc`→`lục` | runtime |
| `P71-G1-TT88-031` | `thông_tư_88_text_434` | 12 | A | `th`→`thủ`; `vc21;`→`vực` | runtime,experiment,clean |
| `P71-G1-TT88-032` | `thông_tư_88_text_436` | 12 | A | `khe`→`khỏe`; `hoc`→`hoặc`; `Phiu`→`Phiếu` | runtime,experiment,clean |
| `P71-G1-TT88-032` | `thông_tư_88_text_439` | 12 | A | `cp`→`cấp`; `tinh`→`tỉnh`; `phi`→`phải`; `kt`→`kết`; `lun`→`luận`; `thc`→`thực` | runtime,experiment,clean |
| `P71-G1-TT88-032` | `thông_tư_88_text_440` | 12 | A | `hin`→`hiện`; `gi`→`gửi`; `h`→`hồ`; `so,`→`sơ,`; `kt`→`kết`; `qu`→`quả`; `Hi`→`Hội`; `đng`→`đồng`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT88-032` | `thông_tư_88_text_441` | 12 | A | `s`→`sự`; `cp`→`cấp`; `hoc`→`hoặc`; `chi`→`chỉ`; `th`→`thủ`; `vc`→`vực` | runtime,experiment,clean |
| `P71-G1-TT88-032` | `thông_tư_88_text_443` | 12 | A | `v`→`về`; `khiu`→`khiếu`; `ni`→`nại`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-033` | `thông_tư_88_clause_459` | 13 | A | `sc`→`sức`; `ke`→`khỏe`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-033` | `thông_tư_88_clause_473` | 13 | A | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-033` | `thông_tư_88_clause_479` | 13 | A | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-033` | `thông_tư_88_point_464` | 13 | A | `Hi`→`Hội`; `ni`→`nội`; `hoc`→`hoặc`; `ngoi`→`ngoại` | runtime,experiment,clean |
| `P71-G1-TT88-033` | `thông_tư_88_point_465` | 13 | A | `y`→`Ủy`; `Thưòng`→`Thường`; `trc`→`trực`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng`; `hoc`→`hoặc` | runtime,experiment,clean |
| `P71-G1-TT88-034` | `thông_tư_88_point_492` | 13 | A | `y`→`Ủy`; `Thưng`→`Thường`; `trc,`→`trực,`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng`; `nhim`→`nhiệm`; `lp`→`lập`; `d`→`dự` | runtime,experiment,clean |
| `P71-G1-TT88-034` | `thông_tư_88_text_463` | 13 | A | `tưong`→`tương`; `đưong`→`đương` | runtime,experiment,clean |
| `P71-G1-TT88-034` | `thông_tư_88_text_466` | 13 | A | `ca`→`của`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT88-034` | `thông_tư_88_text_468` | 13 | A | `cưòng;`→`cường;`; `b`→`bộ`; `hoc`→`hoặc`; `s`→`sở` | runtime,experiment,clean |
| `P71-G1-TT88-034` | `thông_tư_88_text_469` | 13 | A | `đa`→`địa`; `ca`→`của`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT88-035` | `thông_tư_88_text_471` | 13 | A | `ti`→`tại`; `Khoản`→`khoản`; `chng`→`chứng`; `chi`→`chỉ`; `ngh`→`nghề`; `hoc`→`hoặc`; `Giấy`→`giấy`; `ngh`→`nghề` | runtime,experiment,clean |
| `P71-G1-TT88-035` | `thông_tư_88_text_472` | 13 | A | `hp`→`hợp`; `vi`→`với`; `ca`→`của`; `Luật`→`luật`; `v`→`về` | runtime,experiment,clean |
| `P71-G1-TT88-035` | `thông_tư_88_text_478` | 13 | A | `nhn`→`nhận`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT88-035` | `thông_tư_88_text_484` | 13 | A | `v`→`về`; `chúc`→`chức`; `tc`→`tắc`; `vic,`→`việc,` | runtime,experiment,clean |
| `P71-G1-TT88-035` | `thông_tư_88_text_485` | 13 | A | `Hi`→`Hội`; `đng;`→`đồng;`; `t`→`tổ`; `chúc`→`chức`; `hi`→`hội`; `chn`→`chẩn`; `gi`→`gửi`; `chin`→`chiến`; `sì`→`sĩ` | runtime,experiment,clean |
| `P71-G1-TT88-036` | `thông_tư_88_text_487` | 13 | A | `phiu`→`phiếu`; `hp`→`họp`; `nghim`→`nghiệm` | runtime,experiment,clean |
| `P71-G1-TT88-036` | `thông_tư_88_text_489` | 13 | A | `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT88-036` | `thông_tư_88_text_493` | 13 | A | `tng`→`tổng`; `hp`→`hợp`; `quyt`→`quyết`; `tiu`→`tiêu`; `phc`→`phục`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT88-036` | `thông_tư_88_art_518` | 14 | A | `đļnh`→`định`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-036` | `thông_tư_88_clause_500` | 14 | A | `tc`→`tắc`; `vic`→`việc`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `nghīa`→`nghĩa`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT88-037` | `thông_tư_88_clause_502` | 14 | A | `Ni`→`Nội` | runtime,experiment,clean |
| `P71-G1-TT88-037` | `thông_tư_88_clause_524` | 14 | A | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `đi`→`đối` | runtime,experiment,clean |
| `P71-G1-TT88-037` | `thông_tư_88_point_508` | 14 | A | `chnh`→`chỉnh`; `Phiu`→`Phiếu`; `Mu`→`Mẫu`; `Ph`→`Phụ` | runtime,experiment,clean |
| `P71-G1-TT88-037` | `thông_tư_88_point_510` | 14 | A | `Tng`→`Tổng`; `hp,`→`hợp,`; `kt`→`kết`; `qu`→`quả` | runtime,experiment,clean |
| `P71-G1-TT88-037` | `thông_tư_88_point_529` | 14 | A | `Đon`→`Đơn`; `đ`→`đề`; `ngh`→`nghị`; `ca`→`của`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-038` | `thông_tư_88_text_497` | 14 | A | `kt`→`kết`; `lun`→`luận`; `đưc`→`được`; `đ`→`đề`; `xut`→`xuất`; `vi`→`với`; `Chủ`→`chủ`; `Hi`→`Hội`; `đng`→`đồng`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT88-038` | `thông_tư_88_text_498` | 14 | A | `nghim`→`nghiệm`; `cu`→`cầu`; `đ`→`để`; `kt`→`kết`; `lun`→`luận` | runtime,experiment,clean |
| `P71-G1-TT88-038` | `thông_tư_88_text_499` | 14 | A | `hi`→`hội`; `chn`→`chẩn`; `hop`→`họp`; `Hi`→`Hội`; `đng`→`đồng`; `đưc`→`được`; `triu`→`triệu`; `tp.`→`tập.` | runtime,experiment,clean |
| `P71-G1-TT88-038` | `thông_tư_88_text_511` | 14 | A | `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-038` | `thông_tư_88_text_521` | 14 | A | `vin`→`viện`; `tuyn`→`tuyến`; `ca`→`của`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận`; `tin`→`tiến` | runtime,experiment,clean |
| `P71-G1-TT88-039` | `thông_tư_88_text_527` | 14 | A | `tr`→`trở` | runtime,experiment,clean |
| `P71-G1-TT88-039` | `thông_tư_88_clause_538` | 15 | A | `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `hoc`→`hoặc` | runtime,experiment,clean |
| `P71-G1-TT88-039` | `thông_tư_88_clause_542` | 15 | A | `Ni`→`Nội`; `Phiu`→`Phiếu` | runtime,experiment,clean |
| `P71-G1-TT88-039` | `thông_tư_88_clause_555` | 15 | A | `Phiu`→`Phiếu`; `chi`→`chỉ`; `tr`→`trị` | runtime,experiment,clean |
| `P71-G1-TT88-039` | `thông_tư_88_point_543` | 15 | A | `Phn`→`Phần`; `yu`→`yếu`; `Lệch`→`lịch`; `tin`→`tiền`; `s`→`sử`; `Bệnh`→`bệnh`; `Phn`→`Phần`; `yu`→`yếu`; `Lệch`→`lịch`; `chí`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT88-040` | `thông_tư_88_point_549` | 15 | A | `phiu`→`phiếu`; `chí`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT88-040` | `thông_tư_88_point_553` | 15 | A | `xut`→`xuất`; `phiu`→`phiếu`; `li`→`lại`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT88-040` | `thông_tư_88_text_539` | 15 | A | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `kt`→`kết`; `lun`→`luận`; `cui`→`cuối` | runtime,experiment,clean |
| `P71-G1-TT88-040` | `thông_tư_88_text_540` | 15 | A | `v`→`về`; `khiu`→`khiếu`; `ni`→`nại`; `ca`→`của`; `chin`→`chiến`; `mi`→`mới` | runtime,experiment,clean |
| `P71-G1-TT88-040` | `thông_tư_88_text_544` | 15 | A | `s`→`sự`; `cp`→`cấp`; `chu`→`chịu`; `nhim;`→`nhiệm;`; `tin`→`tiền`; `s`→`sử`; `Bệnh`→`bệnh`; `Trm`→`Trạm`; `t`→`tế`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT88-041` | `thông_tư_88_text_545` | 15 | A | `ghi`→`$`; `và`→`ghi`; `chu`→`và`; `trách`→`chịu`; `nhim;`→`trách` | runtime,experiment,clean |
| `P71-G1-TT88-041` | `thông_tư_88_text_547` | 15 | A | `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT88-041` | `thông_tư_88_text_552` | 15 | A | `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận`; `ti`→`tại`; `tuyn`→`tuyến`; `đưong;`→`đương;` | runtime,experiment,clean |
| `P71-G1-TT88-041` | `thông_tư_88_clause_578` | 16 | A | `nhn`→`nhận`; `Phiu`→`Phiếu`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-041` | `thông_tư_88_point_573` | 16 | A | `Vit`→`Viết`; `bng`→`bằng`; `mục`→`mực`; `hoc`→`hoặc`; `mục`→`mực`; `đưc`→`được`; `vit`→`viết`; `bng`→`bằng` | runtime |
| `P71-G1-TT88-042` | `thông_tư_88_point_575` | 16 | A | `đy`→`đày`; `đ`→`đủ`; `ni`→`nội`; `phiu`→`phiếu` | runtime,experiment,clean |
| `P71-G1-TT88-042` | `thông_tư_88_point_587` | 16 | A | `đú`→`đủ`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-042` | `thông_tư_88_text_577` | 16 | A | `lun`→`luận`; `v`→`về`; `tnh`→`tình`; `trng`→`trạng`; `tr`→`trừ`; `trưng`→`trường`; `hp`→`hợp`; `din`→`diễn`; `bin`→`biến`; `đc`→`đặc`; `bit`→`biệt`; `v`→`về` | runtime,experiment,clean |
| `P71-G1-TT88-042` | `thông_tư_88_text_581` | 16 | A | `khe`→`khỏe`; `vc`→`vực`; `đ`→`đủ` | runtime,experiment,clean |
| `P71-G1-TT88-042` | `thông_tư_88_text_582` | 16 | A | `ti`→`tại`; `chinh`→`chỉnh`; `phiu`→`phiếu` | runtime,experiment,clean |
| `P71-G1-TT88-043` | `thông_tư_88_text_583` | 16 | A | `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT88-043` | `thông_tư_88_text_586` | 16 | A | `đ`→`đủ`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận`; `quân;`→`quân` | runtime,experiment,clean |
| `P71-G1-TT88-043` | `thông_tư_88_text_590` | 16 | A | `phưong`→`phương`; `phái`→`phải`; `đú`→`đủ`; `phiu`→`phiếu`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-043` | `thông_tư_88_text_592` | 16 | A | `đon`→`đơn` | runtime,experiment,clean |
| `P71-G1-TT88-043` | `thông_tư_88_clause_613` | 17 | A | `Mi`→`Mọi`; `trưc`→`trước`; `tr`→`trở`; `vè`→`về`; `đa`→`địa`; `phưng`→`phương`; `(xut`→`(xuất`; `ngǔ,`→`ngũ,`; `phc`→`phục` | runtime,experiment,clean |
| `P71-G1-TT88-044` | `thông_tư_88_point_623` | 17 | A | `Trung`→`$`; `hp`→`Trường`; `không`→`hợp`; `đt`→`không`; `tiu`→`đạt`; `chuẩn`→`tiêu`; `sức`→`chuẩn`; `khe,`→`sức`; `Sở`→`khỏe,`; `Y`→`Sở`; `tế`→`Y`; `giao`→`tế`; `bệnh`→`giao`; `vin`→`bệnh` | runtime |
| `P71-G1-TT88-044` | `thông_tư_88_text_615` | 17 | A | `khe`→`khỏe`; `k`→`kỳ`; `đ`→`để`; `h`→`hồ`; `v`→`về`; `đa`→`địa`; `phưong,`→`phương,` | runtime,experiment,clean |
| `P71-G1-TT88-044` | `thông_tư_88_text_617` | 17 | A | `k`→`kỳ`; `chi`→`chỉ`; `th`→`thủ`; `vc30`→`vực30`; `đ`→`để` | runtime,experiment,clean |
| `P71-G1-TT88-044` | `thông_tư_88_text_624` | 17 | A | `hoc`→`hoặc`; `t,`→`tế,`; `t`→`tế`; `bng`→`bằng`; `bn`→`bản`; `đn`→`đến`; `chi`→`chỉ` | runtime,experiment,clean |
| `P71-G1-TT88-044` | `thông_tư_88_text_629` | 17 | A | `cht`→`chặt`; `ch`→`chẽ`; `ca`→`của`; `bị.`→`bị,` | runtime,experiment,clean |
| `P71-G1-TT88-045` | `thông_tư_88_point_656` | 18 | A | `mụch,`→`mạch,`; `huyt`→`huyết` | runtime |
| `P71-G1-TT88-045` | `thông_tư_88_point_657` | 18 | A | `hin`→`hiện`; `v`→`về`; `ni`→`nội`; `ngoi`→`ngoại` | runtime,experiment,clean |
| `P71-G1-TT88-045` | `thông_tư_88_point_662` | 18 | A | `dng`→`dựng`; `k`→`kế`; `hoch`→`hoạch`; `kim`→`kiểm`; `ni`→`nội`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-045` | `thông_tư_88_point_664` | 18 | A | `Tng`→`Tổng`; `hp,`→`hợp,`; `thng`→`thống`; `kt`→`kết`; `qu`→`quả`; `Mu`→`Mẫu`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-045` | `thông_tư_88_text_647` | 18 | A | `lp.`→`lập.`; `T`→`Tổ`; `kim`→`kiểm`; `nht`→`nhất`; `sì`→`sĩ`; `t`→`tổ`; `trung`→`trưởng` | runtime,experiment,clean |
| `P71-G1-TT88-046` | `thông_tư_88_text_651` | 18 | A | `đuc`→`được`; `chi`→`chỉ`; `th`→`thủ`; `vc;`→`vực;`; `kt`→`kết` | runtime,experiment,clean |
| `P71-G1-TT88-046` | `thông_tư_88_text_652` | 18 | A | `qu`→`quả`; `t`→`tế`; `cp`→`cấp` | runtime,experiment,clean |
| `P71-G1-TT88-046` | `thông_tư_88_text_660` | 18 | A | `phiu`→`phiếu`; `kim`→`kiểm`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-046` | `thông_tư_88_text_670` | 18 | A | `hoc`→`hoặc`; `đon`→`đơn`; `v`→`vị`; `đa`→`địa` | runtime,experiment,clean |
| `P71-G1-TT88-046` | `thông_tư_88_text_671` | 18 | A | `phn`→`phần`; `Hi`→`Hội`; `đng`→`đồng`; `ti`→`tại`; `Khoản`→`khoản` | runtime,experiment,clean |
| `P71-G1-TT88-047` | `thông_tư_88_text_673` | 18 | A | `đa`→`địa`; `hoc`→`hoặc`; `đon`→`đơn`; `v`→`vị` | runtime,experiment,clean |
| `P71-G1-TT88-047` | `thông_tư_88_text_674` | 18 | A | `đa`→`địa`; `hoc`→`hoặc`; `phn`→`phần`; `Hi`→`Hội`; `đng`→`đồng`; `gm:`→`gồm:`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-047` | `thông_tư_88_text_675` | 18 | A | `đc`→`đốc`; `vin`→`viện`; `Hi`→`Hội`; `đng`→`đồng`; `đc`→`đốc`; `ph`→`phụ` | runtime,experiment,clean |
| `P71-G1-TT88-047` | `thông_tư_88_text_676` | 18 | A | `ca`→`của`; `vin`→`viện`; `y`→`Ủy`; `Thưng`→`Thường`; `trc`→`trực`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-047` | `thông_tư_88_text_678` | 18 | A | `y`→`ủy`; `Hi`→`Hội`; `đng`→`đồng`; `b,`→`bộ,`; `ca`→`của`; `vin`→`viện`; `đm`→`đảm` | runtime,experiment,clean |
| `P71-G1-TT88-048` | `thông_tư_88_clause_686` | 19 | A | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-048` | `thông_tư_88_clause_693` | 19 | A | `nhiệm`→`Nhiệm`; `ca`→`của`; `tc`→`tắc`; `vic`→`việc`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-048` | `thông_tư_88_clause_695` | 19 | A | `Ni`→`Nội`; `t`→`tổ`; `chúc`→`chức`; `so`→`sơ`; `tuyn`→`tuyển`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-048` | `thông_tư_88_clause_701` | 19 | A | `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-048` | `thông_tư_88_point_704` | 19 | A | `phn`→`phần`; `Hi`→`Hội`; `đng`→`đồng`; `đc`→`đốc`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT88-049` | `thông_tư_88_point_707` | 19 | A | `Hi`→`Hội`; `đng`→`đồng`; `đc`→`đốc`; `hoc`→`hoặc`; `đc`→`đốc`; `vin`→`viện`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT88-049` | `thông_tư_88_point_708` | 19 | A | `Hi`→`Hội`; `đng`→`đồng`; `tch`→`tịch`; `trc`→`trực` | runtime,experiment,clean |
| `P71-G1-TT88-049` | `thông_tư_88_point_711` | 19 | A | `y`→`Ủy`; `Thưng`→`Thường`; `trc`→`trực`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng`; `chi`→`chỉ`; `hoc`→`hoặc`; `b`→`bộ` | runtime,experiment,clean |
| `P71-G1-TT88-049` | `thông_tư_88_point_713` | 19 | A | `y`→`ủy`; `Hi`→`Hội`; `đng`→`đồng`; `b,`→`bộ,`; `ca`→`của`; `vin`→`viện`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT88-049` | `thông_tư_88_text_688` | 19 | A | `d`→`dự`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-050` | `thông_tư_88_text_699` | 19 | A | `Ph`→`Phụ`; `lc`→`lục`; `này.`→`này;` | runtime,experiment,clean |
| `P71-G1-TT88-050` | `thông_tư_88_text_702` | 19 | A | `vin`→`viện`; `qun`→`quân`; `s`→`sự`; `ca`→`của`; `Cc`→`Cục`; `Qun`→`Quân` | runtime,experiment,clean |
| `P71-G1-TT88-050` | `thông_tư_88_text_705` | 19 | A | `Quyết`→`quyết`; `lp,`→`lập,`; `b,`→`bộ,`; `nhn`→`nhân`; `ca`→`của`; `vin`→`viện`; `Ch`→`Chủ`; `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT88-050` | `thông_tư_88_text_709` | 19 | A | `vin;`→`viện;`; `Hi`→`Hội`; `đng`→`đồng`; `Ch`→`Chủ`; `nhim`→`nhiệm`; `(ph`→`(phụ` | runtime,experiment,clean |
| `P71-G1-TT88-050` | `thông_tư_88_text_710` | 19 | A | `trưng`→`trường`; `đm`→`đảm`; `nhim;`→`nhiệm;` | runtime,experiment,clean |
| `P71-G1-TT88-051` | `thông_tư_88_clause_725` | 20 | A | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-051` | `thông_tư_88_clause_730` | 20 | A | `nhiệm`→`Nhiệm`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-051` | `thông_tư_88_clause_757` | 20 | A | `tc`→`tắc`; `vic`→`việc`; `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT88-051` | `thông_tư_88_clause_759` | 20 | A | `Ni`→`Nội`; `t`→`tổ`; `chúc`→`chức`; `đi`→`đối` | runtime,experiment,clean |
| `P71-G1-TT88-051` | `thông_tư_88_point_743` | 20 | A | `Hi`→`Hội`; `đng:`→`đồng:`; `tuyn`→`tuyển`; `nhp`→`nhập` | runtime,experiment,clean |
| `P71-G1-TT88-052` | `thông_tư_88_point_746` | 20 | A | `y`→`Ủy`; `Thung`→`Thường`; `trc`→`trực`; `Thu`→`Thư`; `Hi`→`Hội`; `đng`→`đồng`; `nhim`→`nhiệm`; `lp`→`lập`; `d`→`dự` | runtime,experiment,clean |
| `P71-G1-TT88-052` | `thông_tư_88_text_727` | 20 | A | `kt`→`kết`; `lun`→`luận`; `tuyn`→`tuyển`; `nhp`→`nhập`; `hc`→`học`; `ti`→`tại`; `truòng;`→`trường;` | runtime,experiment,clean |
| `P71-G1-TT88-052` | `thông_tư_88_text_729` | 20 | A | `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của`; `trưng.`→`trường.` | runtime,experiment,clean |
| `P71-G1-TT88-052` | `thông_tư_88_text_732` | 20 | A | `ca`→`của`; `truòng`→`trường`; `vè`→`về`; `kt`→`kết`; `lun`→`luận`; `tuyn`→`tuyển`; `nhp`→`nhập`; `hc;`→`học;`; `Điều`→`điều`; `hot`→`hoạt` | runtime,experiment,clean |
| `P71-G1-TT88-052` | `thông_tư_88_text_734` | 20 | A | `dn`→`dẫn`; `v`→`về`; `chc`→`chức`; `tc`→`tắc` | runtime,experiment,clean |
| `P71-G1-TT88-053` | `thông_tư_88_text_736` | 20 | A | `kim`→`kiểm`; `cơ`→`ở`; `Sở`→`cơ`; `Y`→`sở`; `tế`→`y`; `khác`→`tế`; `khi`→`khác`; `cần`→`khi`; `thiết;`→`cần`; `phân`→`thiết;`; `loại`→`phân`; `sức`→`loại`; `khỏe`→`sức`; `và`→`khỏe`; `ký`→`và`; `vào`→`ký`; `phiu`→`vào` | runtime,experiment,clean |
| `P71-G1-TT88-053` | `thông_tư_88_text_737` | 20 | A | `nghim`→`nghiệm`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-053` | `thông_tư_88_text_745` | 20 | A | `kt`→`kết`; `lun,`→`luận,` | runtime,experiment,clean |
| `P71-G1-TT88-053` | `thông_tư_88_text_747` | 20 | A | `tng`→`tổng`; `hp`→`hợp`; `quyt`→`quyết`; `phc`→`phục`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT88-053` | `thông_tư_88_text_750` | 20 | A | `liu`→`liệu`; `Hi`→`Hội`; `đng`→`đồng`; `hi`→`hội`; `chn`→`chẩn`; `hp`→`họp` | runtime,experiment,clean |
| `P71-G1-TT88-054` | `thông_tư_88_text_751` | 20 | A | `Hi`→`Hội`; `đng;`→`đồng;`; `thng`→`thống`; `ti`→`tại`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-054` | `thông_tư_88_text_754` | 20 | A | `lung`→`lượng`; `kt`→`kết`; `lun`→`luận`; `đưc`→`được`; `đ`→`đề`; `xut`→`xuất`; `vi`→`với`; `Chủ`→`chủ` | runtime,experiment,clean |
| `P71-G1-TT88-054` | `thông_tư_88_text_756` | 20 | A | `khe`→`khỏe`; `đưc`→`được`; `hi`→`hội`; `chn`→`chẩn`; `hop`→`họp`; `Hi`→`Hội`; `đng`→`đồng`; `đuc`→`được`; `triu`→`triệu`; `tp.`→`tập.` | runtime,experiment,clean |
| `P71-G1-TT88-054` | `thông_tư_88_text_760` | 20 | A | `vi`→`với`; `tuyn`→`tuyển`; `nhp`→`nhập`; `hc`→`học`; `ti`→`tại`; `Khoản`→`khoản` | runtime,experiment,clean |
| `P71-G1-TT88-054` | `thông_tư_88_art_765` | 21 | A | `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-055` | `thông_tư_88_clause_766` | 21 | A | `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `tinh`→`tỉnh` | runtime,experiment,clean |
| `P71-G1-TT88-055` | `thông_tư_88_clause_781` | 21 | A | `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT88-055` | `thông_tư_88_point_767` | 21 | A | `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `tinh`→`tỉnh` | runtime,experiment,clean |
| `P71-G1-TT88-055` | `thông_tư_88_point_782` | 21 | A | `đng`→`đồng`; `ca`→`của`; `vin`→`viện`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT88-055` | `thông_tư_88_text_763` | 21 | A | `tuyn`→`tuyển`; `nhp`→`nhập`; `hc`→`học`; `(Thời`→`(thời`; `Giấy`→`giấy` | runtime,experiment,clean |
| `P71-G1-TT88-056` | `thông_tư_88_text_768` | 21 | A | `s`→`sự`; `khiu`→`khiếu`; `ni`→`nại`; `đn`→`đến`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-056` | `thông_tư_88_text_771` | 21 | A | `ngh`→`nghị`; `ca`→`của`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-056` | `thông_tư_88_text_773` | 21 | A | `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-056` | `thông_tư_88_text_775` | 21 | A | `Hi`→`Hội`; `đng`→`đồng`; `cp`→`cấp`; `tinh`→`tỉnh`; `phi`→`phải`; `kt`→`kết`; `lun`→`luận`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-056` | `thông_tư_88_text_776` | 21 | A | `khe`→`khỏe`; `ca`→`của`; `d`→`dự`; `tuyn`→`tuyển`; `sự`→`sự.` | runtime,experiment,clean |
| `P71-G1-TT88-057` | `thông_tư_88_text_779` | 21 | A | `v`→`về`; `khiu`→`khiếu`; `ni`→`nại`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-057` | `thông_tư_88_text_780` | 21 | A | `d`→`dự`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-057` | `thông_tư_88_text_783` | 21 | A | `bệnh`→`Bệnh`; `vin`→`viện`; `tip`→`tiếp`; `nhn,`→`nhận,`; `đ`→`đề` | runtime,experiment,clean |
| `P71-G1-TT88-057` | `thông_tư_88_text_786` | 21 | A | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `trưòng,`→`trường,` | runtime,experiment,clean |
| `P71-G1-TT88-057` | `thông_tư_88_text_787` | 21 | A | `đon`→`đơn`; `v`→`vị`; `hoc`→`hoặc`; `thưòng`→`thường`; `ti`→`tại`; `đa`→`địa`; `tr`→`trở`; `Bc;`→`Bắc;`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT88-058` | `thông_tư_88_clause_815` | 22 | A | `Kt`→`Kết`; `lun`→`luận`; `phi`→`phải`; `r`→`rõ`; `trng`→`trạng`; `Bệnh`→`bệnh`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-058` | `thông_tư_88_clause_830` | 22 | A | `Ni`→`Nội` | runtime,experiment,clean |
| `P71-G1-TT88-058` | `thông_tư_88_clause_837` | 22 | A | `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của`; `bệnh`→`Bệnh`; `vin`→`viện`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-058` | `thông_tư_88_point_812` | 22 | A | `ca`→`của`; `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện` | runtime,experiment,clean |
| `P71-G1-TT88-058` | `thông_tư_88_text_800` | 22 | A | `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `trưng,`→`trường,`; `v`→`vị` | runtime,experiment,clean |
| `P71-G1-TT88-059` | `thông_tư_88_text_801` | 22 | A | `hoc`→`hoặc`; `thưòng`→`thường`; `ti`→`tại`; `đa`→`địa`; `tr`→`trở` | runtime,experiment,clean |
| `P71-G1-TT88-059` | `thông_tư_88_text_803` | 22 | A | `ngh`→`nghị`; `ca`→`của`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-059` | `thông_tư_88_text_807` | 22 | A | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-059` | `thông_tư_88_text_808` | 22 | A | `bệnh`→`Bệnh`; `vin`→`viện`; `qun`→`quân`; `phi`→`phải`; `kt`→`kết`; `lun`→`luận`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-059` | `thông_tư_88_text_809` | 22 | A | `gi`→`gửi`; `h`→`hồ`; `so,`→`sơ,`; `kt`→`kết`; `qu`→`quả`; `Hi`→`Hội`; `đng`→`đồng` | runtime,experiment,clean |
| `P71-G1-TT88-060` | `thông_tư_88_text_810` | 22 | A | `s`→`sự`; `trưòng`→`trường`; `hoc`→`hoặc`; `đon`→`đơn`; `v`→`vị`; `tng`→`tổng`; `hp`→`hợp` | runtime,experiment,clean |
| `P71-G1-TT88-060` | `thông_tư_88_text_813` | 22 | A | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `kt`→`kết`; `lun`→`luận`; `cui`→`cuối` | runtime,experiment,clean |
| `P71-G1-TT88-060` | `thông_tư_88_text_816` | 22 | A | `khe`→`khỏe`; `mục`→`Mục`; `mục`→`Mục`; `Ph`→`Phụ`; `lc`→`lục` | runtime |
| `P71-G1-TT88-060` | `thông_tư_88_text_819` | 22 | A | `PHųC`→`phục`; `VU`→`vụ`; `TAI`→`tại`; `NGÛ;`→`ngũ;`; `TUYĚN`→`tuyển`; `DļNG`→`dụng`; `QUÂN`→`quân`; `NHÂN`→`nhân`; `CHUYÊN`→`chuyên`; `NGHIĘP,`→`nghiệp,` | runtime,experiment,clean |
| `P71-G1-TT88-060` | `thông_tư_88_text_827` | 22 | A | `chc`→`chức`; `Quốc`→`quốc`; `ti`→`tại`; `Hi`→`Hội`; `đng`→`đồng`; `ca`→`của`; `vin`→`viện`; `qun`→`quân` | runtime,experiment,clean |
| `P71-G1-TT88-061` | `thông_tư_88_text_828` | 22 | A | `ti`→`tại`; `Khoản`→`khoản`; `tng`→`tổng` | runtime,experiment,clean |
| `P71-G1-TT88-061` | `thông_tư_88_text_831` | 22 | A | `ti`→`tại`; `Khoản`→`khoản`; `chnh`→`chỉnh`; `Phiu`→`Phiếu`; `Mu`→`Mẫu`; `Ph`→`Phụ` | runtime,experiment,clean |
| `P71-G1-TT88-061` | `thông_tư_88_text_832` | 22 | A | `lc`→`lục`; `thng`→`thống`; `ti`→`tại`; `Mu`→`Mẫu`; `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-061` | `thông_tư_88_text_838` | 22 | A | `bệnh`→`Bệnh`; `vin`→`viện`; `qun`→`quân`; `tip`→`tiếp`; `nhn,`→`nhận,`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-061` | `thông_tư_88_art_867` | 23 | A | `đm`→`đảm` | runtime,experiment,clean |
| `P71-G1-TT88-062` | `thông_tư_88_clause_845` | 23 | A | `H`→`Hồ`; `so`→`sơ`; `đè`→`đề`; `ngh`→`nghị`; `Đon`→`Đơn`; `đè`→`đề`; `ngh`→`nghị`; `ca`→`của`; `Mu`→`Mẫu` | runtime,experiment,clean |
| `P71-G1-TT88-062` | `thông_tư_88_clause_849` | 23 | A | `Kt`→`Kết`; `lun`→`luận`; `phi`→`phải`; `r`→`rõ`; `trng`→`trạng`; `Bệnh`→`bệnh`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-062` | `thông_tư_88_clause_871` | 23 | A | `báo`→`bảo`; `đm`→`đảm`; `hot`→`hoạt`; `đng`→`động`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-062` | `thông_tư_88_text_840` | 23 | A | `dng`→`dụng`; `chúc`→`chức`; `Quốc`→`quốc` | runtime,experiment,clean |
| `P71-G1-TT88-062` | `thông_tư_88_text_841` | 23 | A | `khiu`→`khiếu`; `ni`→`nại`; `đn`→`đến`; `đ`→`đề`; `ngh`→`nghị`; `đon`→`đơn`; `v`→`vị`; `tuyn`→`tuyển`; `dng,`→`dụng,` | runtime,experiment,clean |
| `P71-G1-TT88-063` | `thông_tư_88_text_843` | 23 | A | `v`→`vị`; `tr`→`trở`; `Bc;`→`Bắc;`; `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh` | runtime,experiment,clean |
| `P71-G1-TT88-063` | `thông_tư_88_text_844` | 23 | A | `vin`→`viện`; `đon`→`đơn`; `v`→`vị`; `tr`→`trở` | runtime,experiment,clean |
| `P71-G1-TT88-063` | `thông_tư_88_text_846` | 23 | A | `Ph`→`Phụ`; `lc`→`lục`; `bn`→`bản`; `đ`→`đề`; `ngh`→`nghị`; `ca`→`của` | runtime,experiment,clean |
| `P71-G1-TT88-063` | `thông_tư_88_text_850` | 23 | A | `khe`→`khỏe`; `mục`→`Mục`; `mục`→`Mục`; `Ph`→`Phụ`; `lc`→`lục`; `thi`→`thời` | runtime |
| `P71-G1-TT88-063` | `thông_tư_88_text_852` | 23 | A | `phi`→`phải`; `kt`→`kết`; `lun`→`luận`; `gi`→`gửi`; `h`→`hồ`; `so,`→`sơ,`; `kt`→`kết`; `quá`→`quả` | runtime,experiment,clean |
| `P71-G1-TT88-064` | `thông_tư_88_text_854` | 23 | A | `Ph`→`Phụ`; `lc`→`lục` | runtime,experiment,clean |
| `P71-G1-TT88-064` | `thông_tư_88_text_856` | 23 | A | `Hi`→`Hội`; `đng`→`đồng`; `bệnh`→`Bệnh`; `vin`→`viện`; `kt`→`kết`; `lun`→`luận`; `cui`→`cuối`; `v`→`về`; `khiu`→`khiếu` | runtime,experiment,clean |
| `P71-G1-TT88-064` | `thông_tư_88_text_857` | 23 | A | `ni`→`nại`; `trưng`→`trường`; `hp`→`hợp`; `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `b;`→`bộ;`; `to`→`tạo` | runtime,experiment,clean |
| `P71-G1-TT88-064` | `thông_tư_88_text_859` | 23 | A | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT88-064` | `thông_tư_88_text_863` | 23 | A | `hin`→`hiện` | runtime,experiment,clean |
| `P71-G1-TT88-065` | `thông_tư_88_text_865` | 23 | A | `ngǔ,`→`ngũ;`; `tuyn`→`tuyển`; `dng`→`dụng`; `chúc`→`chức`; `Quốc`→`quốc`; `phòng`→`phòng.` | runtime,experiment,clean |
| `P71-G1-TT88-065` | `thông_tư_88_text_869` | 23 | A | `phuong,`→`phương,`; `kim`→`kiểm`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-065` | `thông_tư_88_text_872` | 23 | A | `khe`→`khỏe`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-065` | `thông_tư_88_text_873` | 23 | A | `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `b,`→`bộ,` | runtime,experiment,clean |
| `P71-G1-TT88-065` | `thông_tư_88_text_875` | 23 | A | `chúc`→`chức`; `nuóc`→`nước`; `thuòng`→`thường` | runtime,experiment,clean |
| `P71-G1-TT88-066` | `thông_tư_88_text_876` | 23 | A | `Quốc`→`quốc`; `bo`→`bảo`; `đm.`→`đảm.`; `Hch`→`Hạch`; `mục`→`Mục`; `Tiu`→`Tiểu`; `Tit`→`Tiết` | runtime |
| `P71-G1-TT88-066` | `thông_tư_88_text_877` | 23 | A | `(Thuc`→`(Thuốc`; `Tit`→`Tiết`; `(Dng`→`(Dụng`; `c),`→`cụ),`; `Tit`→`Tiết` | runtime |
| `P71-G1-TT88-066` | `thông_tư_88_art_880` | 24 | A | `B`→`Bộ`; `Tng`→`Tổng`; `muưu`→`mưu` | runtime,experiment,clean |
| `P71-G1-TT88-066` | `thông_tư_88_point_904` | 24 | A | `kim`→`kiểm`; `vic`→`việc` | runtime,experiment,clean |
| `P71-G1-TT88-066` | `thông_tư_88_text_879` | 24 | A | `NHIĘM`→`NHIỆM`; `CÚA`→`CỦA`; `cơ`→`CƠ`; `quan,`→`QUAN,`; `DON`→`ĐƠN`; `VI`→`VỊ`; `TRÚC`→`TRỰC`; `THUQC`→`THUỘC` | runtime,experiment,clean |
| `P71-G1-TT88-067` | `thông_tư_88_text_887` | 24 | A | `tuyn`→`tuyển`; `dng`→`dụng`; `chc`→`chức`; `Quốc`→`quốc` | runtime,experiment,clean |
| `P71-G1-TT88-067` | `thông_tư_88_text_890` | 24 | A | `hin`→`hiện`; `v`→`về`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-067` | `thông_tư_88_text_893` | 24 | A | `truyn`→`truyền`; `rng`→`rộng`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-067` | `thông_tư_88_text_897` | 24 | A | `hoc`→`hoặc`; `th`→`thế`; `súc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-067` | `thông_tư_88_text_898` | 24 | A | `khe`→`khỏe`; `nu`→`nếu` | runtime,experiment,clean |
| `P71-G1-TT88-068` | `thông_tư_88_text_902` | 24 | A | `khe,`→`khỏe,`; `trin`→`triển` | runtime |
| `P71-G1-TT88-068` | `thông_tư_88_text_905` | 24 | A | `sc`→`sức`; `các`→`ở`; `cơ`→`các`; `quan,`→`cơ`; `đon`→`quan,`; `v`→`đơn`; `quân`→`vị`; `y`→`quân`; `trong`→`y` | runtime,experiment,clean |
| `P71-G1-TT88-068` | `thông_tư_88_text_906` | 24 | A | `đi`→`đối`; `vi`→`với`; `chúc`→`chức`; `Quốc`→`quốc` | runtime,experiment,clean |
| `P71-G1-TT88-068` | `thông_tư_88_text_907` | 24 | A | `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT88-068` | `thông_tư_88_art_920` | 25 | A | `B`→`Bộ`; `Tu`→`Tư`; `lnh`→`lệnh`; `Th`→`Thủ` | runtime,experiment,clean |
| `P71-G1-TT88-069` | `thông_tư_88_text_918` | 25 | A | `kp`→`kịp`; `thi`→`thời`; `khǎn,`→`khăn,` | runtime,experiment,clean |
| `P71-G1-TT88-069` | `thông_tư_88_text_919` | 25 | A | `vưóng`→`vướng`; `mục`→`mắc`; `đ`→`đề`; `xut`→`xuất`; `phưong`→`phương`; `gii`→`giải`; `quyt.`→`quyết.` | runtime |
| `P71-G1-TT88-069` | `thông_tư_88_text_923` | 25 | A | `hin`→`hiện`; `so`→`sơ`; `tuyn`→`tuyển`; `sc`→`sức`; `kh`→`khỏe`; `kim`→`kiểm`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-069` | `thông_tư_88_text_931` | 25 | A | `s`→`sự`; `cp`→`cấp`; `Trm`→`Trạm`; `t`→`tế`; `cp`→`cấp`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-069` | `thông_tư_88_text_932` | 25 | A | `Hi`→`Hội`; `đng`→`đồng`; `sc`→`sức`; `vc`→`vực`; `trin`→`triển` | runtime,experiment,clean |
| `P71-G1-TT88-070` | `thông_tư_88_text_936` | 25 | A | `tip`→`tiếp`; `nhn,`→`nhận,`; `kt`→`kết`; `qu`→`quả`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-070` | `thông_tư_88_text_937` | 25 | A | `Hi`→`Hội`; `đng`→`đồng`; `vc`→`vực` | runtime,experiment,clean |
| `P71-G1-TT88-070` | `thông_tư_88_text_941` | 25 | A | `so`→`sơ`; `tuyn`→`tuyển`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-070` | `thông_tư_88_text_942` | 25 | A | `kim`→`kiểm` | runtime,experiment,clean |
| `P71-G1-TT88-070` | `thông_tư_88_art_967` | 26 | A | `đon`→`đơn`; `v`→`vị` | runtime,experiment,clean |
| `P71-G1-TT88-071` | `thông_tư_88_art_976` | 26 | A | `hoc`→`học`; `vin,`→`viện,`; `trưòng`→`trường` | runtime,experiment,clean |
| `P71-G1-TT88-071` | `thông_tư_88_clause_968` | 26 | A | `Chi`→`Chỉ`; `đo,`→`đạo,`; `hưóng`→`hướng`; `dn,`→`dẫn,`; `kim`→`kiểm`; `đon`→`đơn`; `v`→`vị`; `nhn`→`nhận` | runtime,experiment,clean |
| `P71-G1-TT88-071` | `thông_tư_88_clause_980` | 26 | A | `Đi`→`Đối`; `vói`→`với`; `trưòng`→`trường`; `hp`→`hợp`; `đú`→`đủ`; `Hi`→`Hội` | runtime,experiment,clean |
| `P71-G1-TT88-071` | `thông_tư_88_clause_984` | 26 | A | `T`→`Tổ`; `chúc,`→`chức,` | runtime,experiment,clean |
| `P71-G1-TT88-071` | `thông_tư_88_clause_992` | 26 | A | `Hng`→`Hằng`; `lp`→`lập`; `d`→`dự`; `bo`→`bảo`; `đm`→`đảm`; `đi`→`đối` | runtime,experiment,clean |
| `P71-G1-TT88-072` | `thông_tư_88_text_963` | 26 | A | `t`→`tổ`; `chúc`→`chức`; `tuyn`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `ngǔ`→`ngũ` | runtime,experiment,clean |
| `P71-G1-TT88-072` | `thông_tư_88_text_965` | 26 | A | `nghip,`→`nghiệp,`; `chc`→`chức`; `Quốc`→`quốc`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-072` | `thông_tư_88_text_978` | 26 | A | `khe`→`khỏe`; `tuyn`→`tuyển`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-072` | `thông_tư_88_text_981` | 26 | A | `đng`→`đồng`; `trưòng`→`trường`; `gii`→`giải`; `quyt`→`quyết`; `loi`→`loại`; `tr`→`trả` | runtime,experiment,clean |
| `P71-G1-TT88-072` | `thông_tư_88_text_987` | 26 | A | `Hu`→`Hậu`; `cn`→`cần`; `-Ky`→`Kỹ`; `thut45`→`thuật45.` | runtime,experiment,clean |
| `P71-G1-TT88-073` | `thông_tư_88_text_993` | 26 | A | `tung`→`tượng`; `ti`→`tại`; `gi`→`gửi`; `đon`→`đơn`; `v`→`vị`; `cp`→`cấp`; `trc`→`trực` | runtime,experiment,clean |
| `P71-G1-TT88-073` | `thông_tư_88_text_994` | 26 | A | `tip`→`tiếp`; `đn`→`đến`; `Cc`→`Cục`; `đ`→`để`; `tng`→`tổng`; `hp,`→`hợp,`; `B`→`Bộ`; `quốc`→`Quốc` | runtime,experiment,clean |
| `P71-G1-TT88-073` | `thông_tư_88_art_1005` | 27 | A | `T`→`Tổ`; `chúc`→`chức` | runtime,experiment,clean |
| `P71-G1-TT88-073` | `thông_tư_88_art_1015` | 27 | A | `Khoản`→`khoản`; `chuyn`→`chuyển`; `tip`→`tiếp` | runtime,experiment,clean |
| `P71-G1-TT88-073` | `thông_tư_88_art_999` | 27 | A | `Cuc`→`Cục` | runtime,experiment,clean |
| `P71-G1-TT88-074` | `thông_tư_88_clause_1006` | 27 | A | `B,`→`Bộ,`; `đa`→`địa`; `phưong`→`phương`; `phi`→`phối`; `hp`→`hợp`; `vói`→`với` | runtime,experiment,clean |
| `P71-G1-TT88-074` | `thông_tư_88_clause_1009` | 27 | A | `y`→`Ủy`; `cp`→`cấp`; `tnh`→`tỉnh`; `trin`→`triển`; `ti`→`tại` | runtime,experiment,clean |
| `P71-G1-TT88-074` | `thông_tư_88_clause_1016` | 27 | A | `Kt`→`Kết`; `qu`→`quả`; `so`→`sơ`; `tuyn`→`tuyển`; `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-074` | `thông_tư_88_clause_1021` | 27 | A | `Vic`→`Việc`; `so`→`sơ`; `tuyn`→`tuyển` | runtime,experiment,clean |
| `P71-G1-TT88-074` | `thông_tư_88_text_1000` | 27 | A | `Tng`→`Tổng`; `hp,`→`hợp,`; `thm`→`thẩm`; `ti`→`tại`; `Khoản`→`khoản` | runtime,experiment,clean |
| `P71-G1-TT88-075` | `thông_tư_88_text_1001` | 27 | A | `bo`→`bảo`; `đm`→`đảm`; `đon`→`đơn`; `v`→`vị` | runtime,experiment,clean |
| `P71-G1-TT88-075` | `thông_tư_88_text_1002` | 27 | A | `đ`→`để`; `s`→`sử`; `dng`→`dụng`; `quyt`→`quyết`; `ca`→`của`; `nưc`→`nước`; `phòng.`→`phòng` | runtime,experiment,clean |
| `P71-G1-TT88-075` | `thông_tư_88_text_1007` | 27 | A | `kim`→`kiểm`; `vic`→`việc`; `kp`→`kịp`; `thi`→`thời` | runtime,experiment,clean |
| `P71-G1-TT88-075` | `thông_tư_88_text_1010` | 27 | A | `chi`→`chỉ`; `đo`→`đạo`; `S,`→`Sở,`; `chc`→`chức`; `đa`→`địa` | runtime,experiment,clean |
| `P71-G1-TT88-075` | `thông_tư_88_text_1011` | 27 | A | `phưong`→`phương`; `v`→`vụ` | runtime,experiment,clean |
| `P71-G1-TT88-076` | `thông_tư_88_text_1012` | 27 | A | `s;`→`sự;`; `so`→`sơ`; `tuyn`→`tuyển`; `kim`→`kiểm`; `d`→`dự` | runtime,experiment,clean |
| `P71-G1-TT88-076` | `thông_tư_88_text_1017` | 27 | A | `trưc`→`trước`; `tip`→`tiếp`; `tc`→`tục` | runtime,experiment,clean |
| `P71-G1-TT88-076` | `thông_tư_88_text_1018` | 27 | A | `ti`→`tại`; `tch`→`tịch` | runtime,experiment,clean |
| `P71-G1-TT88-076` | `thông_tư_88_text_1020` | 27 | A | `hin`→`hiện` | runtime,experiment,clean |
| `P71-G1-TT88-076` | `thông_tư_88_text_1022` | 27 | A | `sc`→`sức` | runtime,experiment,clean |
| `P71-G1-TT88-077` | `thông_tư_88_text_998` | 27 | A | `bo`→`bảo`; `đm`→`đảm`; `s`→`sử`; `dng`→`dụng`; `hin`→`hiện` | runtime,experiment,clean |
| `P71-G1-TT88-077` | `thông_tư_88_art_1035` | 28 | A | `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT88-077` | `thông_tư_88_clause_1032` | 28 | A | `tch`→`tịch` | runtime,experiment,clean |
| `P71-G1-TT88-077` | `thông_tư_88_text_1034` | 28 | A | `ht`→`hết` | runtime,experiment,clean |
| `P71-G1-TT88-077` | `thông_tư_88_text_1038` | 28 | A | `ưong;`→`ương;`; `Th`→`Thủ`; `trưng`→`trưởng`; `đon`→`đơn`; `v`→`vị`; `chu`→`chịu`; `nhim`→`nhiệm` | runtime,experiment,clean |
| `P71-G1-TT88-078` | `thông_tư_88_text_1041` | 28 | A | `THÚC`→`THỰC`; `BĂN`→`BẢN`; `HQP`→`HỢP`; `NHÁT`→`NHẤT` | runtime,experiment,clean |
| `P71-G1-TT88-078` | `thông_tư_88_text_1047` | 28 | A | `Thú`→`Thủ`; `tuóng`→`tướng`; `(đ`→`(để` | runtime,experiment,clean |
| `P71-G1-TT88-078` | `thông_tư_88_text_1051` | 28 | A | `đon`→`đơn`; `v`→`vị` | runtime,experiment,clean |
| `P71-G1-TT88-078` | `thông_tư_88_text_1054` | 28 | A | `Cng`→`Công`; `TTDT`→`TTĐT`; `phú`→`phủ` | runtime,experiment,clean |
| `P71-G1-TT88-078` | `thông_tư_88_text_1055` | 28 | A | `Cng`→`Công`; `TTDT/BQP;`→`TTĐT/BQP;` | runtime,experiment,clean |
| `P71-G1-TT88-079` | `thông_tư_88_text_1056` | 28 | A | `Thuương`→`Thượng`; `tuóng`→`tướng`; `Hái`→`Hải`; `Sán`→`Sản` | runtime,experiment,clean |
| `P71-G1-TT88-079` | `thông_tư_88_text_1057` | 28 | A | `Luu`→`Lưu` | runtime,experiment,clean |
| `P71-G1-TT88-079` | `thông_tư_88_sec_1068` | 29 | A | `CHUÃN`→`CHUẨN` | runtime,experiment,clean |
| `P71-G1-TT88-079` | `thông_tư_88_text_1065` | 29 | A | `VÁN`→`VẤN`; `DÊ`→`ĐỀ` | runtime,experiment,clean |
| `P71-G1-TT88-079` | `thông_tư_88_text_1115` | 35 | A | `rôi`→`rối`; `lon`→`loạn` | runtime,experiment,clean |
| `P71-G1-TT88-080` | `thông_tư_88_text_1120` | 35 | A | `mn`→`mạn` | runtime,experiment,clean |
| `P71-G1-TT88-080` | `thông_tư_88_text_1121` | 35 | A | `mn`→`mạn` | runtime,experiment,clean |
| `P71-G1-TT88-080` | `thông_tư_88_text_1122` | 35 | A | `mn`→`mạn` | runtime,experiment,clean |
| `P71-G1-TT88-080` | `thông_tư_88_text_1125` | 35 | A | `ngò`→`ngờ` | runtime,experiment,clean |
| `P71-G1-TT88-080` | `thông_tư_88_text_1126` | 35 | A | `ngò`→`ngờ` | runtime,experiment,clean |
| `P71-G1-TT88-081` | `thông_tư_88_text_1134` | 51 | A | `n`→`ổn` | runtime |
| `P71-G1-TT88-081` | `thông_tư_88_text_1136` | 51 | A | `đu`→`đầu` | runtime |
| `P71-G1-TT88-081` | `thông_tư_88_text_1145` | 56 | A | `ngc`→`ngực` | runtime |
| `P71-G1-TT88-081` | `thông_tư_88_text_1146` | 56 | A | `chỉ`→`Chỉ`; `khi`→`khối`; `co`→`cơ`; `th`→`thể`; `mi`→`mối`; `tưong`→`tương`; `gia`→`giữa` | runtime |
| `P71-G1-TT88-081` | `thông_tư_88_text_1153` | 56 | A | `Phi`→`Phải`; `trc`→`trực`; `tip`→`tiếp`; `hưóng`→`hướng`; `dn`→`dẫn`; `đc`→`đọc`; `tin`→`tiến`; `k`→`kỹ`; `thut`→`thuật` | runtime |
| `P71-G1-TT88-082` | `thông_tư_88_text_1154` | 56 | A | `cúa`→`của`; `hin`→`hiện`; `nhng`→`những`; `hp`→`hợp`; `đc`→`đọc` | runtime |
| `P71-G1-TT88-082` | `thông_tư_88_text_1163` | 56 | A | `Nguòi`→`Người`; `chi`→`chỉ`; `tùng`→`từng`; `ch,`→`chữ,`; `ngưi`→`người`; `đoc`→`đọc`; `phǎi`→`phải`; `đoc`→`đọc`; `ch`→`chữ` | runtime |
| `P71-G1-TT88-082` | `thông_tư_88_text_1164` | 56 | A | `không`→`khoảng`; `mi`→`mỗi`; `chi`→`chỉ`; `đuc`→`được`; `đc`→`đọc`; `ch`→`chữ`; `mi`→`mới`; `kt`→`kết`; `quà`→`quả` | runtime |
| `P71-G1-TT88-082` | `thông_tư_88_text_1179` | 58 | A | `Nhng`→`Những`; `dưi`→`dưới`; `phái`→`phải`; `hiu`→`hiệu`; `s`→`số` | runtime |
| `P71-G1-TT88-082` | `thông_tư_88_text_1184` | 58 | A | `hiu`→`hiệu` | runtime |
| `P71-G1-TT88-083` | `thông_tư_88_text_1185` | 58 | A | `s`→`số`; `phi`→`phải`; `hiu`→`hiệu` | runtime |
| `P71-G1-TT88-083` | `thông_tư_88_text_1187` | 58 | A | `nh`→`nhỏ`; `ci`→`cối`; `nh):`→`nhỏ):`; `s`→`số` | runtime |
| `P71-G1-TT88-083` | `thông_tư_88_text_1188` | 58 | A | `lón`→`lớn`; `ci`→`cối`; `lón):`→`lớn):`; `s`→`số`; `(rǎng`→`(răng` | runtime |
| `P71-G1-TT88-083` | `thông_tư_88_text_1189` | 58 | A | `súc`→`sức` | runtime |
| `P71-G1-TT88-083` | `thông_tư_88_text_1196` | 58 | A | `rǎng`→`(răng` | runtime |
| `P71-G1-TT88-084` | `thông_tư_88_text_1197` | 58 | A | `súc`→`sức` | runtime |
| `P71-G1-TT88-084` | `thông_tư_88_text_1206` | 58 | A | `gi:`→`giả:`; `Mt`→`Mất`; `già`→`giả`; `tt`→`tốt`; `đuc`→`được`; `sc`→`sức`; `ca`→`của` | runtime |
| `P71-G1-TT88-084` | `thông_tư_88_text_1215` | 58 | A | `mú`→`mủ`; `cháy`→`chảy`; `thuòng`→`thường` | runtime |
| `P71-G1-TT88-084` | `thông_tư_88_text_1216` | 58 | A | `hoc`→`hoặc` | runtime |
| `P71-G1-TT88-084` | `thông_tư_88_text_1224` | 59 | A | `cung`→`cuống`; `rǎng`→`răng`; `rǎng`→`răng`; `chng`→`chằng`; `rǎng,`→`răng,` | runtime |
| `P71-G1-TT88-085` | `thông_tư_88_text_1226` | 59 | A | `cung`→`cuống`; `rǎng:`→`răng:`; `tn`→`tận`; `ca`→`của`; `rǎng`→`răng`; `noi`→`nơi`; `mụch`→`mạch`; `thn`→`thần` | runtime |
| `P71-G1-TT88-085` | `thông_tư_88_text_1227` | 59 | A | `dưng`→`dưỡng`; `rǎng`→`răng`; `(thưòng`→`(thường`; `ty`→`tủy`; `hoi`→`hoại`; `t)`→`tử)`; `m,`→`ẩm,`; `rǎng`→`răng`; `cm`→`cảm`; `tri`→`trồi`; `dc`→`dọc` | runtime |
| `P71-G1-TT88-085` | `thông_tư_88_text_1228` | 59 | A | `chm`→`chạm`; `li`→`lợi`; `cung`→`cuống`; `hoi`→`hơi`; `n.`→`nề.`; `cung`→`cuống`; `cp:`→`cấp:`; `li`→`lợi`; `hoc`→`hoặc`; `tuong`→`tương`; `úng`→`ứng` | runtime |
| `P71-G1-TT88-085` | `thông_tư_88_text_1229` | 59 | A | `nè`→`nề` | runtime |
| `P71-G1-TT88-085` | `thông_tư_88_text_1232` | 59 | A | `quy`→`Quy`; `hiu`→`hiệu`; `ty`→`tủy`; `bng`→`bằng`; `ch`→`chữ`; `"T",`→`“T”,`; `t`→`tự`; `nhu`→`như`; `dn`→`dẫn` | runtime |
| `P71-G1-TT88-086` | `thông_tư_88_text_1234` | 59 | A | `*Só`→`Số`; `tuyn`→`tuyến`; `nuc`→`nước`; `bt:`→`bọt:`; `Biu`→`Biểu`; `hin`→`hiện`; `sung`→`sưng`; `vùng`→`ở`; `tuyn`→`vùng`; `mang`→`tuyến`; `tai.`→`mang`; `Nu`→`tai.`; `chưa`→`Nếu`; `n`→`chưa`; `định,`→`ổn`; `khi`→`định,` | runtime |
| `P71-G1-TT88-086` | `thông_tư_88_text_1236` | 59 | A | `Só`→`Số`; `Xuong`→`Xương`; `Khóp`→`Khớp`; `cn`→`cắn`; `thuòng`→`thường`; `đuc`→`được`; `ngui`→`người`; `đuc`→`được`; `ngm`→`ngậm` | runtime |
| `P71-G1-TT88-086` | `thông_tư_88_text_1239` | 59 | A | `v`→`về`; `thn`→`thần` | runtime |
| `P71-G1-TT88-086` | `thông_tư_88_text_1241` | 59 | A | `phiu`→`phiếu`; `chn`→`chẩn`; `thn`→`thần`; `nhu`→`như` | runtime |
| `P71-G1-TT88-086` | `thông_tư_88_text_1243` | 59 | A | `Thuòng`→`Thường`; `hoc`→`hoặc`; `thinh`→`thỉnh`; `thong`→`thoảng` | runtime |
| `P71-G1-TT88-087` | `thông_tư_88_text_1244` | 59 | A | `kt`→`kết`; `qu:`→`quả:`; `thuòng`→`thường`; `ng`→`ngờ` | runtime |
| `P71-G1-TT88-087` | `thông_tư_88_text_1246` | 59 | A | `Trm`→`Trầm`; `cm:`→`cảm:` | runtime |
| `P71-G1-TT88-087` | `thông_tư_88_text_1247` | 59 | A | `Thưng`→`Thường`; `hoc`→`hoặc`; `thinh`→`thỉnh`; `thong`→`thoảng`; `điểm.`→`điểm` | runtime |
| `P71-G1-TT88-087` | `thông_tư_88_text_1248` | 59 | A | `kt`→`kết`; `qu:`→`quả:`; `Binh`→`Bình`; `thưòng`→`thường`; `ng`→`ngờ` | runtime |
| `P71-G1-TT88-087` | `thông_tư_88_text_1250` | 59 | A | `thn`→`thần`; `lit`→`liệt` | runtime |
| `P71-G1-TT88-088` | `thông_tư_88_text_1251` | 59 | A | `Thưòng`→`Thường`; `hoc`→`hoặc`; `thinh`→`thỉnh`; `thong`→`thoảng` | runtime |
| `P71-G1-TT88-088` | `thông_tư_88_text_1256` | 59 | A | `Thưng`→`Thường`; `bng`→`bụng`; `dc`→`dọc`; `đi`→`đại`; `ri`→`rối`; `lon`→`loạn`; `đi`→`đại`; `tin,`→`tiện,`; `hoc`→`hoặc`; `rt`→`rất`; `nh,`→`nhẹ,` | runtime |
| `P71-G1-TT88-088` | `thông_tư_88_text_1262` | 60 | A | `mip`→`mịp` | runtime |
| `P71-G1-TT88-088` | `thông_tư_88_text_1264` | 60 | A | `hot`→`hoạt` | runtime |
| `P71-G1-TT88-088` | `thông_tư_88_text_1266` | 60 | A | `hot`→`hoạt` | runtime |
| `P71-G1-TT88-089` | `thông_tư_88_text_1268` | 60 | A | `nhiu`→`nhiều`; `đn`→`đến`; `hot,`→`hoạt,`; `thn`→`thần` | runtime |
| `P71-G1-TT88-089` | `thông_tư_88_text_1269` | 60 | A | `trc,`→`trực,`; `đi`→`đại`; `xut`→`xuất`; `huyt:`→`huyết:`; `Thưng`→`Thường`; `nhiu`→`nhiều`; `loét`→`ổ`; `to,`→`loét`; `chy`→`to,`; `máu`→`chảy`; `ri`→`máu`; `rác`→`rải`; `trc`→`rác` | runtime |
| `P71-G1-TT88-089` | `thông_tư_88_text_1272` | 60 | A | `mn`→`mạn`; `tn`→`tồn`; `ti:`→`tại:`; `loi`→`loại`; `vim`→`viêm`; `mn`→`mạn`; `th`→`thể`; `nh`→`nhẹ`; `tin`→`tiến`; `trin,`→`triển,`; `nh`→`ảnh` | runtime |
| `P71-G1-TT88-089` | `thông_tư_88_text_1273` | 60 | A | `ung`→`hưởng`; `tói`→`tới`; `chc`→`chức`; `ca`→`của`; `tr`→`trở`; `cn`→`cần`; `gi`→`giữ` | runtime |
| `P71-G1-TT88-089` | `thông_tư_88_text_1282` | 60 | A | `mức`→`Mức`; `nh:`→`nhẹ:`; `th`→`thở`; `nh,`→`nhẹ,`; `thinh`→`thỉnh`; `thong`→`thoảng`; `xut`→`xuất`; `hin`→`hiện`; `nhiu`→`nhiều`; `v`→`về`; `v`→`về`; `chua`→`chưa` | runtime |
| `P71-G1-TT88-090` | `thông_tư_88_text_1285` | 60 | A | `ph`→`phụ`; `thi`→`thời`; `tit,`→`tiết,`; `tt.`→`tốt.` | runtime |
| `P71-G1-TT88-090` | `thông_tư_88_text_1286` | 60 | A | `mức`→`Mức`; `nng:`→`nặng:`; `mục`→`Mắc`; `con`→`cơn`; `xut`→`xuất`; `hin`→`hiện`; `c`→`cả`; `dng,`→`dẳng,` | runtime |
| `P71-G1-TT88-090` | `thông_tư_88_text_1287` | 60 | A | `bin`→`biến`; `chng`→`chứng`; `ph`→`phế`; `thng,`→`thũng,`; `ph`→`phế`; `mn,`→`mạn,`; `ph`→`phế`; `qun`→`quản`; `mn,`→`mạn,`; `gn`→`gần`; `cng`→`cũng` | runtime |
| `P71-G1-TT88-090` | `thông_tư_88_text_1288` | 60 | A | `con`→`cơn`; `xut`→`xuất`; `hin`→`hiện`; `tc`→`tục`; `phi`→`phải`; `nm`→`nằm`; `vin.`→`viện.` | runtime |
| `P71-G1-TT88-090` | `thông_tư_88_text_1290` | 60 | A | `Thng`→`Thống`; `nht`→`nhất`; `huyt`→`huyết`; `huyt`→`huyết`; `hàn`→`hành` | runtime |
| `P71-G1-TT88-091` | `thông_tư_88_text_1293` | 60 | A | `Nghi`→`Nghỉ`; `ngoi`→`ngơi`; `tīnh`→`tĩnh`; `nht`→`nhất`; `truc`→`trước`; `huyt`→`huyết` | runtime |
| `P71-G1-TT88-091` | `thông_tư_88_text_1294` | 60 | A | `cht`→`chất`; `ruu,`→`rượu,`; `truc`→`trước`; `gi.`→`giờ.` | runtime |
| `P71-G1-TT88-091` | `thông_tư_88_text_1295` | 60 | A | `Tu`→`Tư`; `th`→`thế`; `chun:`→`chuẩn:`; `Ngưi`→`Người`; `đuc`→`được`; `huyt`→`huyết`; `ngi`→`ngồi`; `gh`→`ghế`; `ta,`→`tựa,`; `dưới`→`dưỡi`; `thng`→`thẳng`; `np`→`nếp` | runtime |
| `P71-G1-TT88-091` | `thông_tư_88_text_1297` | 60 | A | `đưng,`→`đường,`; `tu`→`tư`; `th`→`thế`; `đng`→`đứng`; `nhm`→`nhằm`; `h`→`hạ`; `huyt`→`huyết`; `tu`→`tư`; `th`→`thế` | runtime |
| `P71-G1-TT88-091` | `thông_tư_88_text_1305` | 61 | A | `chuyn`→`chuyện`; `huyt`→`huyết` | runtime |
| `P71-G1-TT88-092` | `thông_tư_88_text_1307` | 61 | A | `đ`→`để`; `di`→`dõi`; `huyt`→`huyết`; `v`→`về` | runtime |
| `P71-G1-TT88-092` | `thông_tư_88_text_1309` | 61 | A | `ln`→`lần`; `cn`→`cần`; `li`→`lại`; `nghi`→`nghỉ`; `tr`→`trị`; `huyt`→`huyết` | runtime |
| `P71-G1-TT88-092` | `thông_tư_88_text_1310` | 61 | A | `nhn`→`nhận`; `ca`→`của`; `ln`→`lần`; `cui`→`cuối` | runtime |
| `P71-G1-TT88-092` | `thông_tư_88_text_1311` | 61 | A | `Trưng`→`Trường`; `hp`→`hợp`; `ng,`→`ngờ,`; `th`→`thể`; `di`→`dõi`; `huyt`→`huyết`; `bng`→`bằng`; `t`→`tự`; `đng`→`động`; `ti`→`tại`; `hoc`→`hoặc`; `bng`→`bằng` | runtime |
| `P71-G1-TT88-092` | `thông_tư_88_text_1312` | 61 | A | `huyt`→`huyết`; `t`→`tự`; `đng`→`động`; `gi`→`giờ`; `huyt`→`huyết` | runtime |
| `P71-G1-TT88-093` | `thông_tư_88_text_1313` | 61 | A | `li`→`lại`; `s`→`số`; `đon`→`đơn`; `v`→`vị`; `dng`→`dạng`; `thu/huyt`→`thu/huyết`; `truong`→`trương`; `d`→`dụ` | runtime |
| `P71-G1-TT88-093` | `thông_tư_88_text_1314` | 61 | A | `s`→`số`; `đon`→`đơn`; `v`→`vị`; `kt`→`kết`; `qu`→`quả`; `ngưi`→`người`; `đuc`→`được` | runtime |
| `P71-G1-TT88-093` | `thông_tư_88_text_1316` | 61 | A | `mục`→`mức`; `chn`→`chọn`; `mục`→`mức`; `hon`→`hơn`; `đ`→`để`; `kt`→`kết`; `lun`→`luận`; `d:`→`dụ:`; `trưong`→`trương` | runtime |
| `P71-G1-TT88-093` | `thông_tư_88_text_1317` | 61 | A | `kt`→`kết`; `lun`→`luận`; `v`→`về`; `huyt`→`huyết` | runtime |
| `P71-G1-TT88-093` | `thông_tư_88_text_1319` | 61 | A | `bệnh`→`Bệnh`; `đ`→`độ`; `hưng`→`hướng`; `dn`→`dẫn`; `t`→`tế`; `s`→`số` | runtime |
| `P71-G1-TT88-094` | `thông_tư_88_text_1328` | 61 | A | `Huyt`→`huyết` | runtime |
| `P71-G1-TT88-094` | `thông_tư_88_text_1346` | 61 | A | `"mụch`→`“mạch`; `ba"`→`ba”`; `(ngoi`→`(ngoại`; `phi`→`phải`; `đm`→`đếm`; `s`→`số`; `ngoi`→`ngoại` | runtime |
| `P71-G1-TT88-094` | `thông_tư_88_text_1347` | 61 | A | `Nu`→`Nếu`; `hin`→`hiện`; `ngoi`→`ngoại`; `nghim`→`nghiệm`; `vn`→`vận`; `đng`→`động`; `(chi`→`(chỉ`; `ngưòi`→`người` | runtime |
| `P71-G1-TT88-094` | `thông_tư_88_text_1350` | 61 | A | `nu`→`Nếu`; `ngoi`→`ngoại`; `gim`→`giảm`; `hoc`→`hoặc`; `cn`→`cần`; `đua`→`đưa`; `đn`→`đến`; `ti`→`tại`; `vin`→`viện` | runtime |
| `P71-G1-TT88-094` | `thông_tư_88_text_1354` | 61 | A | `vin`→`viện` | runtime |
| `P71-G1-TT88-095` | `thông_tư_88_text_1355` | 61 | A | `nghim`→`nghiệm` | runtime |
| `P71-G1-TT88-095` | `thông_tư_88_text_1358` | 61 | A | `thng`→`thẳng`; `vi`→`với`; `chy`→`chạy`; `ly`→`lấy`; `mụch`→`mạch`; `đu`→`đầu`; `ca`→`của`; `tng`→`từng` | runtime |
| `P71-G1-TT88-095` | `thông_tư_88_text_1359` | 61 | A | `nguòi`→`người`; `đuc`→`được`; `th`→`thử`; `phái`→`phải`; `đúng`→`đứng`; `c`→`cử`; `đng,`→`động,` | runtime |
| `P71-G1-TT88-095` | `thông_tư_88_text_1366` | 62 | A | `mụch`→`Mạch`; `thuòng`→`thường`; `nghi`→`nghỉ`; `ln/phút,`→`lần/phút,`; `cn`→`cần`; `đuc`→`được`; `tin`→`tiến`; `nghim`→`nghiệm` | runtime |
| `P71-G1-TT88-095` | `thông_tư_88_text_1367` | 62 | A | `tnh`→`tĩnh`; `mụch`→`mạch`; `ng`→`ống`; `(nu`→`(nếu`; `lung`→`lượng`; `ng).`→`ống).`; `Truc`→`Trước` | runtime |
| `P71-G1-TT88-096` | `thông_tư_88_text_1368` | 62 | A | `đo`→`đạo`; `DI,`→`DII,`; `tip`→`tiếp`; `tc`→`tục`; `tmg`→`từng`; `đon`→`đoạn` | runtime |
| `P71-G1-TT88-096` | `thông_tư_88_text_1370` | 62 | A | `ln/`→`lần/`; `mụch`→`mạch`; `chm`→`chậm`; `th`→`thể`; `cn`→`cần`; `đua`→`đưa`; `đn`→`đến` | runtime |
| `P71-G1-TT88-096` | `thông_tư_88_text_1371` | 62 | A | `mụch`→`mạch`; `ti`→`tại`; `vin.`→`viện.` | runtime |
| `P71-G1-TT88-096` | `thông_tư_88_text_1375` | 62 | A | `sc;`→`sắc;`; `bit`→`biệt`; `r`→`rõ`; `ting`→`tiếng`; `thi`→`thổi`; `co`→`cơ`; `thc`→`thực`; `th.`→`thể.`; `Ting`→`Tiếng`; `thi`→`thổi`; `co`→`cơ`; `thưòng`→`thường`; `nh,`→`nhỏ,` | runtime |
| `P71-G1-TT88-096` | `thông_tư_88_text_1378` | 62 | A | `Só`→`Số`; `khóp`→`khớp` | runtime |
| `P71-G1-TT88-097` | `thông_tư_88_text_1379` | 62 | A | `-bệnh`→`Bệnh`; `khóp`→`khớp`; `nhim`→`nhiễm`; `khun:`→`khuẩn:`; `trung`→`trường`; `hp`→`hợp`; `khóp`→`khớp`; `nhim`→`nhiễm`; `khun`→`khuẩn`; `nhu`→`như`; `lên`→`liên`; `cu`→`cầu` | runtime |
| `P71-G1-TT88-097` | `thông_tư_88_text_1382` | 62 | A | `nhiu`→`nhiều`; `biu`→`biểu`; `hin`→`hiện` | runtime |
| `P71-G1-TT88-097` | `thông_tư_88_text_1384` | 62 | A | `chúng`→`chứng`; `ly`→`lỵ`; `hoc`→`hoặc`; `b`→`bị`; `lóng.`→`lỏng.`; `Đc`→`Đặc`; `ca`→`của`; `triu`→`triệu`; `chúng`→`chứng`; `khóp`→`khớp`; `triu`→`triệu`; `chng`→`chứng` | runtime |
| `P71-G1-TT88-097` | `thông_tư_88_text_1388` | 62 | A | `bệnh`→`Bệnh`; `tuyn`→`tuyến`; `thung`→`thượng`; `thn):`→`thận):` | runtime |
| `P71-G1-TT88-097` | `thông_tư_88_text_1390` | 62 | A | `Đưòng`→`Đường`; `chi`→`chỉ`; `mục`→`mạc`; `li`→`lợi` | runtime |
| `P71-G1-TT88-098` | `thông_tư_88_text_1394` | 62 | A | `ht`→`hạt`; `triu`→`triệu`; `chng`→`chứng` | runtime |
| `P71-G1-TT88-098` | `thông_tư_88_text_1397` | 62 | A | `Thinh`→`Thỉnh`; `thong`→`thoảng`; `st.`→`sốt.` | runtime |
| `P71-G1-TT88-098` | `thông_tư_88_text_1399` | 62 | A | `Tinh`→`Tình`; `trng`→`trạng`; `sp`→`sụp`; `dn.`→`dần.` | runtime |
| `P71-G1-TT88-098` | `thông_tư_88_text_1400` | 62 | A | `Só`→`Số` | runtime |
| `P71-G1-TT88-098` | `thông_tư_88_text_1412` | 63 | A | `liu`→`liễu` | runtime |
| `P71-G1-TT88-099` | `thông_tư_88_text_1418` | 63 | A | `Só`→`Số`; `bệnh`→`Bệnh`; `bong`→`bọng`; `nuc`→`nước` | runtime |
| `P71-G1-TT88-099` | `thông_tư_88_text_1420` | 63 | A | `truc`→`trước`; `tn`→`tổn`; `thưong,`→`thương,`; `tn`→`tổn`; `thưong`→`thương`; `mục,`→`mạc,`; `n`→`ổn` | runtime |
| `P71-G1-TT88-099` | `thông_tư_88_text_1422` | 63 | A | `thưong`→`thương`; `mục,`→`mạc,`; `sp`→`sụp`; `dn,`→`dần,`; `lưng`→`lượng`; `dt.`→`dặt.` | runtime |
| `P71-G1-TT88-099` | `thông_tư_88_text_1423` | 63 | A | `*Só`→`Số`; `bệnh`→`Bệnh`; `kt`→`kết` | runtime |
| `P71-G1-TT88-099` | `thông_tư_88_text_1426` | 63 | A | `hinh`→`hình`; `buóm`→`bướm` | runtime |
| `P71-G1-TT88-100` | `thông_tư_88_text_1428` | 63 | A | `Só`→`Số`; `vy`→`vảy` | runtime |
| `P71-G1-TT88-100` | `thông_tư_88_text_1436` | 63 | A | `xo`→`xơ`; `thn`→`thân` | runtime |
| `P71-G1-TT88-100` | `thông_tư_88_text_1438` | 63 | A | `đon`→`đoạn` | runtime |
| `P71-G1-TT88-100` | `thông_tư_88_text_1440` | 63 | A | `hch`→`hạch`; `bn,`→`bẹn,`; `nghim`→`nghiệm`; `trc`→`trực`; `tip`→`tiếp`; `tm`→`tìm`; `duong`→`dương` | runtime |
| `P71-G1-TT88-100` | `thông_tư_88_text_1442` | 63 | A | `nghim`→`nghiệm`; `huyt`→`huyết`; `phn`→`phản`; `ng`→`ứng`; `duong`→`dương`; `nghim`→`nghiệm`; `trc`→`trực`; `tip`→`tiếp`; `duong`→`dương`; `mnh.`→`mạnh.` | runtime |
| `P71-G1-TT88-101` | `thông_tư_88_text_1446` | 63 | A | `đon`→`đoạn` | runtime |
| `P71-G1-TT88-101` | `thông_tư_88_text_1448` | 63 | A | `nh`→`nhỏ`; `vùng`→`ở`; `tì`→`vùng`; `đè`→`tỉ`; `ca`→`đè`; `c`→`của`; `2`→`cả`; `gan`→`2`; `bàn`→`gan`; `chân.`→`bàn`; `Tn`→`chân.`; `thưong`→`Tổn`; `phát`→`thương`; `trin`→`phát`; `nhiu`→`triển`; `gây`→`nhiều`; `cm,`→`gây` | runtime |
| `P71-G1-TT88-101` | `thông_tư_88_text_1449` | 64 | A | `li.`→`lại.`; `tr`→`trị`; `rt`→`rất`; `khi).`→`khỏi).`; `bệnh`→`Bệnh`; `yu`→`yếu`; `t`→`tố` | runtime |
| `P71-G1-TT88-101` | `thông_tư_88_text_1453` | 64 | A | `rng`→`rộng`; `hu`→`hậu`; `rn`→`rặn`; `mnh.`→`mạnh.` | runtime |
| `P71-G1-TT88-101` | `thông_tư_88_text_1459` | 64 | A | `Tri`→`Trĩ`; `t`→`tự`; `đưc`→`được`; `t`→`tự`; `đưc`→`được`; `(phi`→`(phải`; `đy`→`đẩy` | runtime |
| `P71-G1-TT88-102` | `thông_tư_88_text_1461` | 64 | A | `tc`→`tắc`; `tīnh`→`tĩnh`; `mụch`→`mạch`; `trī.`→`trĩ.` | runtime |
| `P71-G1-TT88-102` | `thông_tư_88_text_1464` | 64 | A | `bt`→`bẹt` | runtime |
| `P71-G1-TT88-102` | `thông_tư_88_text_1470` | 64 | A | `hon`→`hơn`; `phi`→`phải`; `goi`→`gọi` | runtime |
| `P71-G1-TT88-102` | `thông_tư_88_text_1472` | 64 | A | `Sò`→`Sờ`; `thy`→`thấy`; `nhung`→`nhưng`; `thy`→`thấy`; `đúng`→`đứng`; `thng`→`thẳng`; `cn`→`cần`; `nghimm`→`nghiệm` | runtime |
| `P71-G1-TT88-102` | `thông_tư_88_text_1476` | 64 | A | `phái`→`phải` | runtime |
| `P71-G1-TT88-103` | `thông_tư_88_text_1478` | 64 | A | `chi`→`chỉ`; `nn`→`nắn`; `bng,`→`bụng,`; `m`→`mỏ`; `vt,`→`vịt,`; `đo,`→`đạo,`; `chi`→`chỉ`; `hu`→`hậu` | runtime |
| `P71-G1-TT88-103` | `thông_tư_88_text_1479` | 64 | A | `nhng`→`những`; `truòng`→`trường`; `hp`→`hợp`; `Đi`→`Đối`; `vói`→`với`; `nguòi`→`người`; `ngò`→`ngờ`; `ph`→`phụ` | runtime |
| `P71-G1-TT88-103` | `thông_tư_88_text_1483` | 64 | A | `Kt`→`Kết`; `quá`→`quả`; `sán`→`sản`; `ph`→`phụ`; `đuc`→`được`; `phn`→`phần`; `ngoi`→`ngoại`; `liu.`→`liễu.` | runtime |
| `P71-G1-TT88-103` | `thông_tư_88_text_1484` | 65 | A | `Ph`→`Phụ`; `luc`→`lục` | runtime |
| `P71-G1-TT88-103` | `thông_tư_88_text_1486` | 65 | A | `KIÊM`→`KIỂM`; `SO`→`SƠ`; `TUYĚN,`→`TUYỂN,`; `sức`→`SỨC`; `khỏe,`→`KHỔE,`; `sức`→`SỨC`; `khỏe`→`KHỔE` | runtime |
| `P71-G1-TT88-104` | `thông_tư_88_text_1504` | 65 | A | `măt`→`mặt` | runtime |
| `P71-G1-TT88-104` | `thông_tư_88_text_1512` | 66 | A | `nghim`→`nghiệm`; `cn`→`cận` | runtime |
| `P71-G1-TT88-104` | `thông_tư_88_text_1516` | 66 | A | `dch`→`dịch`; `v`→`vụ`; `ca`→`của` | runtime |
| `P71-G1-TT88-104` | `thông_tư_88_text_1517` | 66 | A | `qu`→`quỹ`; `co`→`cơ`; `s`→`sở`; `ca`→`của`; `nuóc`→`nước`; `hưóng`→`hướng`; `dn`→`dẫn` | runtime |
| `P71-G1-TT88-104` | `thông_tư_88_text_1521` | 66 | A | `hoc`→`hoặc`; `t`→`tổ`; `kim`→`kiểm`; `(gm:`→`(gồm:`; `tp`→`tập`; `hun,`→`huấn,` | runtime |
| `P71-G1-TT88-105` | `thông_tư_88_text_1524` | 66 | A | `chc`→`chức`; `hin`→`hiện`; `ca`→`của`; `nưc;`→`nước;` | runtime |
| `P71-G1-TT88-105` | `thông_tư_88_text_1525` | 66 | A | `Hi`→`Hội`; `đng`→`đồng`; `vc`→`vực` | runtime |
| `P71-G1-TT88-105` | `thông_tư_88_sec_1538` | 67 | A | `PHÀN`→`PHẦN`; `HI`→`HỎI` | runtime |
| `P71-G1-TT88-105` | `thông_tư_88_text_1537` | 67 | A | `Đon`→`Đơn` | runtime |
| `P71-G1-TT88-105` | `thông_tư_88_sec_1553` | 68 | A | `KÉT`→`KẾT`; `LUN`→`LUẬN` | runtime |
| `P71-G1-TT88-106` | `thông_tư_88_text_1542` | 68 | A | `thn`→`thần`; `lit`→`liệt` | runtime |
| `P71-G1-TT88-106` | `thông_tư_88_text_1545` | 68 | A | `hi`→`hỏi`; `tun`→`tuần`; `bn`→`bạn` | runtime |
| `P71-G1-TT88-106` | `thông_tư_88_text_1555` | 68 | A | `ngò`→`ngờ` | runtime |
| `P71-G1-TT88-106` | `thông_tư_88_text_1556` | 68 | A | `thuòng`→`thường` | runtime |
| `P71-G1-TT88-106` | `thông_tư_88_text_1558` | 68 | A | `ngò`→`ngờ` | runtime |
| `P71-G1-TT88-107` | `thông_tư_88_text_1559` | 68 | A | `thưòng`→`thường` | runtime |
| `P71-G1-TT88-107` | `thông_tư_88_text_1561` | 68 | A | `thưòng`→`thường` | runtime |
| `P71-G1-TT88-107` | `thông_tư_88_text_1563` | 68 | A | `SI`→`SĨ` | runtime |
| `P71-G1-TT88-107` | `thông_tư_88_text_1564` | 68 | A | `h`→`họ` | runtime |
| `P71-G1-TT88-107` | `thông_tư_88_text_1566` | 69 | A | `MĘC`→`MỤC`; `BI,`→`BỊ,`; `DUNG`→`DỤNG`; `CU`→`CỤ`; `TÉ`→`TẾ`; `TÓI`→`TỐI`; `THIÊU`→`THIỂU`; `CŪA`→`CỦA` | runtime |
| `P71-G1-TT88-108` | `thông_tư_88_text_1567` | 69 | A | `HOI`→`HỘI`; `DÒNG`→`ĐỒNG`; `VÚC`→`VỰC` | runtime |
| `P71-G1-TT88-108` | `thông_tư_88_text_1586` | 76 | A | `lc`→`lực` | runtime |
| `P71-G1-TT88-108` | `thông_tư_88_text_1587` | 76 | A | `thuòng`→`thường` | runtime |
| `P71-G1-TT88-108` | `thông_tư_88_text_1588` | 76 | A | `thm`→`thầm` | runtime |
| `P71-G1-TT88-108` | `thông_tư_88_text_1600` | 76 | A | `phu`→`phụ` | runtime |
| `P71-G1-TT88-109` | `thông_tư_88_text_1604` | 76 | A | `Ch`→`Chủ`; `tich`→`tịch`; `Hi`→`Hội`; `đng`→`đồng` | runtime |
| `P71-G1-TT88-109` | `thông_tư_88_text_1605` | 76 | A | `du`→`dấu` | runtime |
| `P71-G1-TT88-109` | `thông_tư_88_sec_1611` | 77 | A | `YÉU`→`YEU` | runtime |
| `P71-G1-TT88-109` | `thông_tư_88_text_1607` | 77 | A | `CONG`→`CỘNG`; `HI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-109` | `thông_tư_88_text_1610` | 77 | A | `PHIÉU`→`Phiếu`; `SO`→`sơ`; `TUY乖N`→`tuyển`; `TUYÊN`→`tuyển`; `SINH`→`sinh`; `QUÂN`→`quân`; `SU`→`sự` | runtime |
| `P71-G1-TT88-110` | `thông_tư_88_text_1622` | 77 | A | `thưòng`→`thường` | runtime |
| `P71-G1-TT88-110` | `thông_tư_88_text_1623` | 77 | A | `Ch`→`Chỗ`; `hin`→`ở`; `nay`→`hiện`; `ca`→`nay`; `gia`→`của`; `đình:`→`gia` | runtime |
| `P71-G1-TT88-110` | `thông_tư_88_text_1626` | 77 | A | `Bn`→`Bản` | runtime |
| `P71-G1-TT88-110` | `thông_tư_88_text_1627` | 77 | A | `Lệch`→`lịch`; `tin`→`tiền`; `s`→`sử`; `ca`→`của` | runtime |
| `P71-G1-TT88-110` | `thông_tư_88_text_1628` | 77 | A | `nhn`→`nhận`; `Lệch`→`lịch` | runtime |
| `P71-G1-TT88-111` | `thông_tư_88_text_1629` | 77 | A | `nhn`→`nhận`; `tin`→`tiền`; `s`→`sử` | runtime |
| `P71-G1-TT88-111` | `thông_tư_88_text_1631` | 77 | A | `cúa`→`của`; `đia`→`địa`; `phưong`→`phương` | runtime |
| `P71-G1-TT88-111` | `thông_tư_88_text_1635` | 77 | A | `nghim`→`nghiệm`; `cn`→`cận` | runtime |
| `P71-G1-TT88-111` | `thông_tư_88_text_1641` | 77 | A | `Đuòng`→`Đường` | runtime |
| `P71-G1-TT88-111` | `thông_tư_88_text_1652` | 77 | A | `tng`→`tổng`; `hp.`→`hợp...................................................................................................................` | runtime |
| `P71-G1-TT88-112` | `thông_tư_88_text_1654` | 77 | A | `bng`→`bụng`; `tng`→`tổng` | runtime |
| `P71-G1-TT88-112` | `thông_tư_88_text_1656` | 77 | A | `nu`→`nếu` | runtime |
| `P71-G1-TT88-112` | `thông_tư_88_text_1663` | 78 | A | `Chiu`→`Chiều`; `nng`→`nặng`; `ngc`→`ngực` | runtime |
| `P71-G1-TT88-112` | `thông_tư_88_text_1665` | 78 | A | `MP….…/`→`MP....../`; `MT`→`MT....../` | runtime |
| `P71-G1-TT88-112` | `thông_tư_88_text_1667` | 78 | A | `lc`→`lực` | runtime |
| `P71-G1-TT88-113` | `thông_tư_88_text_1668` | 78 | A | `thuòng`→`thường` | runtime |
| `P71-G1-TT88-113` | `thông_tư_88_text_1669` | 78 | A | `thm`→`thầm` | runtime |
| `P71-G1-TT88-113` | `thông_tư_88_text_1682` | 78 | A | `phu`→`phụ` | runtime |
| `P71-G1-TT88-113` | `thông_tư_88_text_1684` | 78 | A | `Chiu`→`Chiều`; `bng`→`bằng` | runtime |
| `P71-G1-TT88-113` | `thông_tư_88_text_1685` | 78 | A | `nng`→`nặng` | runtime |
| `P71-G1-TT88-114` | `thông_tư_88_text_1688` | 78 | A | `Ngaày...`→`Ngày..........`; `tháng....`→`tháng..........`; `hām..`→`năm............` | runtime |
| `P71-G1-TT88-114` | `thông_tư_88_text_1689` | 78 | A | `Hi`→`Hội`; `đng`→`đồng` | runtime |
| `P71-G1-TT88-114` | `thông_tư_88_text_1690` | 78 | A | `du`→`dấu` | runtime |
| `P71-G1-TT88-114` | `thông_tư_88_text_1692` | 79 | A | `CONG`→`CỘNG`; `HQI`→`HỘI`; `CHÚ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-114` | `thông_tư_88_text_1694` | 79 | A | `Ånh`→`Ảnh` | runtime |
| `P71-G1-TT88-115` | `thông_tư_88_text_1699` | 79 | A | `Giói`→`Giới` | runtime |
| `P71-G1-TT88-115` | `thông_tư_88_text_1701` | 79 | A | `Nghè`→`Nghề`; `nghip:`→`nghiệp:...................................` | runtime |
| `P71-G1-TT88-115` | `thông_tư_88_text_1705` | 79 | A | `Ho`→`Họ`; `mę:`→`mẹ:.......................................` | runtime |
| `P71-G1-TT88-115` | `thông_tư_88_text_1707` | 79 | A | `thưòng`→`thường` | runtime |
| `P71-G1-TT88-115` | `thông_tư_88_text_1708` | 79 | A | `Ch`→`Chỗ`; `hin`→`ở`; `nay`→`hiện`; `ca`→`nay`; `gia`→`của`; `đình:`→`gia` | runtime |
| `P71-G1-TT88-116` | `thông_tư_88_text_1712` | 79 | A | `Lệch`→`lịch`; `tin`→`tiền`; `s`→`sử`; `ca`→`của` | runtime |
| `P71-G1-TT88-116` | `thông_tư_88_text_1713` | 79 | A | `nhn`→`nhận`; `Lệch`→`lịch` | runtime |
| `P71-G1-TT88-116` | `thông_tư_88_text_1714` | 79 | A | `nhn`→`nhận`; `tin`→`tiền`; `s`→`sử` | runtime |
| `P71-G1-TT88-116` | `thông_tư_88_text_1716` | 79 | A | `cúa`→`của`; `đon`→`đơn` | runtime |
| `P71-G1-TT88-116` | `thông_tư_88_text_1717` | 79 | A | `ca`→`của` | runtime |
| `P71-G1-TT88-117` | `thông_tư_88_text_1719` | 79 | A | `sức`→`SỨC`; `khỏe`→`KHỔE`; `TUYÊN`→`TUYỂN`; `SŪ`→`SỰ` | runtime |
| `P71-G1-TT88-117` | `thông_tư_88_text_1720` | 79 | A | `nghim`→`nghiệm`; `cn`→`cận` | runtime |
| `P71-G1-TT88-117` | `thông_tư_88_text_1726` | 79 | A | `Đuòng`→`Đường` | runtime |
| `P71-G1-TT88-117` | `thông_tư_88_text_1737` | 79 | A | `tng`→`tổng`; `hp.`→`hợp...................................................................................................................` | runtime |
| `P71-G1-TT88-117` | `thông_tư_88_text_1739` | 79 | A | `bng`→`bụng`; `tng`→`tổng` | runtime |
| `P71-G1-TT88-118` | `thông_tư_88_text_1741` | 79 | A | `nu`→`nếu` | runtime |
| `P71-G1-TT88-118` | `thông_tư_88_text_1748` | 80 | A | `Chiu`→`Chiều`; `nng`→`nặng`; `ngc`→`ngực` | runtime |
| `P71-G1-TT88-118` | `thông_tư_88_text_1750` | 80 | A | `MP….…/`→`MP....../`; `MT`→`MT....../` | runtime |
| `P71-G1-TT88-118` | `thông_tư_88_text_1752` | 80 | A | `lc`→`lực` | runtime |
| `P71-G1-TT88-118` | `thông_tư_88_text_1753` | 80 | A | `thuòng`→`thường` | runtime |
| `P71-G1-TT88-119` | `thông_tư_88_text_1754` | 80 | A | `thàm`→`thầm` | runtime |
| `P71-G1-TT88-119` | `thông_tư_88_text_1769` | 80 | A | `Chiu`→`Chiều`; `bng`→`bằng` | runtime |
| `P71-G1-TT88-119` | `thông_tư_88_text_1771` | 80 | A | `loi`→`loại` | runtime |
| `P71-G1-TT88-119` | `thông_tư_88_text_1775` | 80 | A | `tch`→`tịch`; `Hi`→`Hội` | runtime |
| `P71-G1-TT88-119` | `thông_tư_88_text_1776` | 80 | A | `dáu`→`dấu` | runtime |
| `P71-G1-TT88-120` | `thông_tư_88_text_1781` | 81 | A | `Ånh`→`Ảnh` | runtime |
| `P71-G1-TT88-120` | `thông_tư_88_text_1786` | 81 | A | `Giói`→`Giới` | runtime |
| `P71-G1-TT88-120` | `thông_tư_88_text_1795` | 81 | A | `thưòng`→`thường` | runtime |
| `P71-G1-TT88-120` | `thông_tư_88_text_1796` | 81 | A | `Ch`→`Chỗ`; `hin`→`ở`; `nay`→`hiện`; `ca`→`nay`; `gia`→`của`; `đình:`→`gia` | runtime |
| `P71-G1-TT88-120` | `thông_tư_88_text_1800` | 81 | A | `Lệch`→`lịch`; `tin`→`tiền`; `s`→`sử`; `ca`→`của` | runtime |
| `P71-G1-TT88-121` | `thông_tư_88_text_1801` | 81 | A | `nhn`→`nhận`; `Lệch`→`lịch` | runtime |
| `P71-G1-TT88-121` | `thông_tư_88_text_1802` | 81 | A | `nhn`→`nhận`; `tin`→`tiền`; `s`→`sử` | runtime |
| `P71-G1-TT88-121` | `thông_tư_88_text_1804` | 81 | A | `cůa`→`của`; `đon`→`đơn`; `v!`→`vị` | runtime |
| `P71-G1-TT88-121` | `thông_tư_88_text_1805` | 81 | A | `ca`→`của` | runtime |
| `P71-G1-TT88-121` | `thông_tư_88_text_1807` | 81 | A | `sức`→`SỨC`; `khỏe`→`KHỔE`; `TUYĚN`→`TUYỂN`; `DNG`→`DỤNG` | runtime |
| `P71-G1-TT88-122` | `thông_tư_88_text_1808` | 81 | A | `nghim`→`nghiệm`; `cn`→`cận` | runtime |
| `P71-G1-TT88-122` | `thông_tư_88_text_1815` | 81 | A | `Đuòng`→`Đường` | runtime |
| `P71-G1-TT88-122` | `thông_tư_88_text_1826` | 81 | A | `tng`→`tổng`; `hp.`→`hợp...................................................................................................................` | runtime |
| `P71-G1-TT88-122` | `thông_tư_88_text_1828` | 81 | A | `bng`→`bụng`; `tng`→`tổng` | runtime |
| `P71-G1-TT88-122` | `thông_tư_88_text_1830` | 81 | A | `nu`→`nếu` | runtime |
| `P71-G1-TT88-123` | `thông_tư_88_text_1841` | 82 | A | `lc`→`lực` | runtime |
| `P71-G1-TT88-123` | `thông_tư_88_text_1842` | 82 | A | `thuòng`→`thường` | runtime |
| `P71-G1-TT88-123` | `thông_tư_88_text_1843` | 82 | A | `thm`→`thầm` | runtime |
| `P71-G1-TT88-123` | `thông_tư_88_text_1856` | 82 | A | `phu`→`phụ` | runtime |
| `P71-G1-TT88-123` | `thông_tư_88_text_1862` | 83 | A | `Mu`→`Mẫu`; `Đon`→`Đơn`; `đ`→`đề`; `ngh`→`nghị` | runtime |
| `P71-G1-TT88-124` | `thông_tư_88_text_1863` | 83 | A | `CQNG`→`CỘNG`; `HOI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-124` | `thông_tư_88_text_1866` | 83 | A | `Vè`→`Về`; `vic`→`việc` | runtime |
| `P71-G1-TT88-124` | `thông_tư_88_text_1867` | 83 | A | `gi`→`gửi` | runtime |
| `P71-G1-TT88-124` | `thông_tư_88_text_1877` | 83 | A | `thưòng`→`thường` | runtime |
| `P71-G1-TT88-124` | `thông_tư_88_text_1881` | 83 | A | `tôi`→`……/……/……,`; `nhn`→`tôi`; `đuc`→`nhận`; `két`→`được`; `quà`→`kết`; `khám`→`quả`; `súrc`→`khám`; `khòe/phúc`→`sức`; `tra`→`khỏe/phúc`; `súc`→`tra`; `khǒe`→`sức`; `là`→`khỏe` | runtime |
| `P71-G1-TT88-125` | `thông_tư_88_text_1882` | 83 | A | `đt`→`đạt` | runtime |
| `P71-G1-TT88-125` | `thông_tư_88_text_1883` | 83 | A | `Đ`→`Đề`; `ngh`→`nghị`; `v`→`vị`; `gii`→`giải`; `quyt`→`quyết`; `đuc`→`được`; `đ`→`để`; `trng`→`trạng`; `súc`→`sức` | runtime |
| `P71-G1-TT88-125` | `thông_tư_88_text_1888` | 83 | A | `h`→`họ` | runtime |
| `P71-G1-TT88-125` | `thông_tư_88_text_1892` | 84 | A | `CONG`→`CỘNG`; `HOI`→`HỘI`; `CHÚ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-125` | `thông_tư_88_text_1894` | 84 | A | `Ånh`→`$nh` | runtime |
| `P71-G1-TT88-126` | `thông_tư_88_text_1909` | 84 | A | `thưòng`→`thường` | runtime |
| `P71-G1-TT88-126` | `thông_tư_88_text_1910` | 84 | A | `Ch`→`Chỗ`; `hin`→`ở`; `nay`→`hiện`; `ca`→`nay`; `gia`→`của`; `đình:`→`gia` | runtime |
| `P71-G1-TT88-126` | `thông_tư_88_text_1914` | 84 | A | `đoan`→`đoạn`; `Lệch`→`lịch`; `tin`→`tiền`; `s`→`sử`; `ca`→`của`; `tôi.`→`tôi` | runtime |
| `P71-G1-TT88-126` | `thông_tư_88_text_1939` | 84 | A | `nu`→`nếu` | runtime |
| `P71-G1-TT88-126` | `thông_tư_88_text_1948` | 85 | A | `MP….…/`→`MP....../`; `MT`→`MT....../` | runtime |
| `P71-G1-TT88-127` | `thông_tư_88_text_1950` | 85 | A | `lc`→`lực` | runtime |
| `P71-G1-TT88-127` | `thông_tư_88_text_1951` | 85 | A | `thuòng`→`thường` | runtime |
| `P71-G1-TT88-127` | `thông_tư_88_text_1952` | 85 | A | `thm`→`thầm` | runtime |
| `P71-G1-TT88-127` | `thông_tư_88_text_1965` | 85 | A | `phu`→`phụ` | runtime |
| `P71-G1-TT88-127` | `thông_tư_88_text_1969` | 85 | A | `Ch`→`Chủ`; `tich`→`tịch`; `Hi`→`Hội` | runtime |
| `P71-G1-TT88-128` | `thông_tư_88_text_1970` | 85 | A | `du`→`dấu` | runtime |
| `P71-G1-TT88-128` | `thông_tư_88_text_1972` | 86 | A | `MÃU`→`MẪU` | runtime |
| `P71-G1-TT88-128` | `thông_tư_88_text_1975` | 86 | A | `MÇC`→`MỤC`; `MÃU`→`MẪU`; `SÔ`→`SỐ`; `THÓNG`→`THỐNG` | runtime |
| `P71-G1-TT88-128` | `thông_tư_88_text_1980` | 87 | A | `truòng`→`trường` | runtime |
| `P71-G1-TT88-128` | `thông_tư_88_text_1995` | 87 | A | `nghip`→`nghiệp` | runtime |
| `P71-G1-TT88-129` | `thông_tư_88_text_1996` | 87 | A | `chúc`→`chức` | runtime |
| `P71-G1-TT88-129` | `thông_tư_88_text_2004` | 87 | A | `nghip`→`nghiệp` | runtime |
| `P71-G1-TT88-129` | `thông_tư_88_text_2005` | 87 | A | `chúc`→`chức` | runtime |
| `P71-G1-TT88-129` | `thông_tư_88_sec_2006` | 88 | A | `BIÊU`→`BIỂU`; `MÃU`→`MẪU` | runtime |
| `P71-G1-TT88-129` | `thông_tư_88_text_2008` | 88 | A | `CQNG`→`/`; `HÒA`→`CỘNG`; `XÃ`→`HÒA`; `HQI`→`XÃ`; `CHÙ`→`HỘI`; `NGHÎA`→`CHỦ`; `VIĘT`→`NGHĨA`; `NAM`→`VIỆT` | runtime |
| `P71-G1-TT88-130` | `thông_tư_88_text_2011` | 88 | A | `.(Đia`→`........`; `danh),`→`(Địa`; `ngày......háng......nm..`→`danh),` | runtime |
| `P71-G1-TT88-130` | `thông_tư_88_text_2017` | 89 | A | `CONG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-130` | `thông_tư_88_text_2019` | 89 | A | `Dia`→`Địa`; `ngày....tháng.….năm`→`ngày....tháng...năm` | runtime |
| `P71-G1-TT88-130` | `thông_tư_88_text_2036` | 89 | A | `SÓ`→`SỐ`; `LUQNG`→`LƯỢNG`; `DAT`→`ĐẠT`; `CHUÃN`→`CHUẨN`; `sức`→`SỨC`; `khỏe`→`KHỎE` | runtime |
| `P71-G1-TT88-130` | `thông_tư_88_text_2040` | 90 | A | `Quyn`→`Quyền` | runtime |
| `P71-G1-TT88-131` | `thông_tư_88_text_2044` | 90 | A | `Ni`→`Nội` | runtime |
| `P71-G1-TT88-131` | `thông_tư_88_text_2053` | 91 | A | `Thng`→`Thống`; `mi`→`mỗi`; `cng`→`cộng`; `ct`→`cột` | runtime |
| `P71-G1-TT88-131` | `thông_tư_88_text_2055` | 91 | A | `đt:`→`đạt:`; `thị`→`Thể`; `Ni`→`Nội`; `Ngoi`→`Ngoại`; `Mt;`→`Mắt;`; `Mi`→`Mũi`; `Hng;`→`Họng;`; `Mt;`→`Mặt;` | runtime |
| `P71-G1-TT88-131` | `thông_tư_88_text_2057` | 92 | A | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-131` | `thông_tư_88_text_2060` | 92 | A | `(Dia`→`(Địa`; `ngày....tháng...năǎm....`→`ngày.....tháng...năm.....` | runtime |
| `P71-G1-TT88-132` | `thông_tư_88_text_2062` | 92 | A | `Kt`→`Kết`; `qu`→`quả`; `so`→`sơ`; `tuyn`→`tuyển` | runtime |
| `P71-G1-TT88-132` | `thông_tư_88_sec_2082` | 93 | A | `TIÉT`→`TIẾT` | runtime |
| `P71-G1-TT88-132` | `thông_tư_88_text_2065` | 93 | A | `CĘNG`→`CỘNG`; `HI`→`HỘI`; `CHÚ`→`CHỦ`; `NGHÃA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-132` | `thông_tư_88_text_2086` | 94 | A | `nhn`→`nhận` | runtime |
| `P71-G1-TT88-132` | `thông_tư_88_text_2087` | 94 | A | `CHU`→`CHỦ`; `TICH`→`TỊCH`; `HQI`→`HỘI`; `DÒNG`→`ĐỒNG` | runtime |
| `P71-G1-TT88-133` | `thông_tư_88_text_2089` | 94 | A | `r`→`rõ`; `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-133` | `thông_tư_88_text_2090` | 94 | A | `cp`→`cấp` | runtime |
| `P71-G1-TT88-133` | `thông_tư_88_text_2094` | 95 | A | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÚ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-133` | `thông_tư_88_text_2097` | 95 | A | `Dia`→`Địa` | runtime |
| `P71-G1-TT88-133` | `thông_tư_88_text_2104` | 95 | A | `luơng`→`lượng` | runtime |
| `P71-G1-TT88-134` | `thông_tư_88_text_2114` | 96 | A | `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT88-134` | `thông_tư_88_text_2115` | 96 | A | `nhn`→`nhận` | runtime |
| `P71-G1-TT88-134` | `thông_tư_88_text_2116` | 96 | A | `r`→`rõ`; `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-134` | `thông_tư_88_text_2119` | 98 | A | `CONG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHĩA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-134` | `thông_tư_88_text_2124` | 98 | A | `nhn`→`nhận`; `chin`→`chiến`; `sī`→`sĩ`; `mói`→`mới` | runtime |
| `P71-G1-TT88-135` | `thông_tư_88_text_2134` | 98 | A | `Tồng`→`Tổng`; `s`→`số`; `loi`→`loại`; `tră`→`trả` | runtime |
| `P71-G1-TT88-135` | `thông_tư_88_text_2135` | 98 | A | `loi`→`loại`; `trå:`→`trả:` | runtime |
| `P71-G1-TT88-135` | `thông_tư_88_text_2147` | 98 | A | `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT88-135` | `thông_tư_88_text_2149` | 98 | A | `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-135` | `thông_tư_88_text_2152` | 99 | A | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-136` | `thông_tư_88_text_2156` | 99 | A | `nhn`→`nhận`; `chin`→`chiến`; `mói`→`mới` | runtime |
| `P71-G1-TT88-136` | `thông_tư_88_text_2166` | 99 | A | `Tng`→`Tổng`; `s`→`số`; `loi`→`loại`; `tr`→`trả` | runtime |
| `P71-G1-TT88-136` | `thông_tư_88_text_2167` | 99 | A | `tră`→`trả` | runtime |
| `P71-G1-TT88-136` | `thông_tư_88_text_2172` | 99 | A | `THÜ`→`THỦ`; `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT88-136` | `thông_tư_88_text_2174` | 99 | A | `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-137` | `thông_tư_88_text_2175` | 99 | A | `Luu`→`Lưu` | runtime |
| `P71-G1-TT88-137` | `thông_tư_88_text_2177` | 100 | A | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÚ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-137` | `thông_tư_88_text_2183` | 100 | A | `KÉT`→`KẾT`; `QUÀ`→`QUẢ`; `TUYĚN`→`TUYỂN`; `CHQN`→`CHỌN`; `sức`→`SỨC`; `khỏe`→`KHỔE`; `NHN`→`NHẬN`; `CHIÉN`→`CHIẾN`; `Sĩ`→`SĨ`; `MÓI`→`MỚI` | runtime |
| `P71-G1-TT88-137` | `thông_tư_88_text_2194` | 100 | A | `loi`→`loại` | runtime |
| `P71-G1-TT88-137` | `thông_tư_88_text_2195` | 100 | A | `loi`→`loại` | runtime |
| `P71-G1-TT88-138` | `thông_tư_88_text_2206` | 101 | A | `TRÃ`→`TRẢ` | runtime |
| `P71-G1-TT88-138` | `thông_tư_88_text_2219` | 101 | A | `phuong`→`phương` | runtime |
| `P71-G1-TT88-138` | `thông_tư_88_text_2225` | 102 | A | `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT88-138` | `thông_tư_88_text_2227` | 102 | A | `r`→`rõ`; `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-138` | `thông_tư_88_text_2230` | 103 | A | `CONG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-139` | `thông_tư_88_text_2234` | 103 | A | `chin`→`chiến`; `mói`→`mới` | runtime |
| `P71-G1-TT88-139` | `thông_tư_88_text_2246` | 103 | A | `loc`→`lộc` | runtime |
| `P71-G1-TT88-139` | `thông_tư_88_text_2269` | 104 | A | `duong`→`dương` | runtime |
| `P71-G1-TT88-139` | `thông_tư_88_text_2270` | 104 | A | `duong`→`dương` | runtime |
| `P71-G1-TT88-139` | `thông_tư_88_text_2271` | 104 | A | `chin`→`chiến` | runtime |
| `P71-G1-TT88-140` | `thông_tư_88_text_2276` | 104 | A | `ni`→`nội` | runtime |
| `P71-G1-TT88-140` | `thông_tư_88_text_2282` | 104 | A | `bt`→`bẹt` | runtime |
| `P71-G1-TT88-140` | `thông_tư_88_text_2295` | 104 | A | `DAT`→`ĐẠT` | runtime |
| `P71-G1-TT88-140` | `thông_tư_88_text_2302` | 105 | A | `THU`→`THỦ`; `TRUNG`→`TRƯỞNG`; `DON`→`ĐƠN`; `VI`→`VỊ` | runtime |
| `P71-G1-TT88-140` | `thông_tư_88_text_2304` | 105 | A | `r`→`rõ`; `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-141` | `thông_tư_88_text_2309` | 106 | A | `Quyn`→`Quyền` | runtime |
| `P71-G1-TT88-141` | `thông_tư_88_text_2311` | 106 | A | `tuyn`→`tuyển` | runtime |
| `P71-G1-TT88-141` | `thông_tư_88_text_2313` | 106 | A | `Ni`→`Nội` | runtime |
| `P71-G1-TT88-141` | `thông_tư_88_text_2314` | 106 | A | `S`→`Số`; `Thng`→`Thống`; `so`→`sơ`; `tuyn`→`tuyển` | runtime |
| `P71-G1-TT88-141` | `thông_tư_88_text_2322` | 106 | A | `kin`→`kiện` | runtime |
| `P71-G1-TT88-142` | `thông_tư_88_text_2327` | 106 | A | `min`→`miễn` | runtime |
| `P71-G1-TT88-142` | `thông_tư_88_text_2329` | 107 | A | `Thng`→`Thống`; `tuyn`→`tuyển`; `mi`→`mỗi`; `cng`→`cộng`; `ct`→`cột` | runtime |
| `P71-G1-TT88-142` | `thông_tư_88_text_2333` | 107 | A | `Quyn`→`Quyền` | runtime |
| `P71-G1-TT88-142` | `thông_tư_88_text_2337` | 107 | A | `Ni`→`Nội` | runtime |
| `P71-G1-TT88-142` | `thông_tư_88_text_2346` | 108 | A | `Thng`→`Thống`; `mi`→`mỗi`; `cng`→`cộng`; `ct`→`cột` | runtime |
| `P71-G1-TT88-143` | `thông_tư_88_text_2349` | 109 | A | `CQNG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÃA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-143` | `thông_tư_88_text_2362` | 109 | A | `loi`→`loại` | runtime |
| `P71-G1-TT88-143` | `thông_tư_88_text_2363` | 109 | A | `loi`→`loại` | runtime |
| `P71-G1-TT88-143` | `thông_tư_88_text_2364` | 109 | A | `loi`→`loại` | runtime |
| `P71-G1-TT88-143` | `thông_tư_88_text_2369` | 109 | A | `loi`→`loại` | runtime |
| `P71-G1-TT88-144` | `thông_tư_88_text_2370` | 109 | A | `loi`→`loại` | runtime |
| `P71-G1-TT88-144` | `thông_tư_88_text_2371` | 109 | A | `loi`→`loại` | runtime |
| `P71-G1-TT88-144` | `thông_tư_88_text_2372` | 109 | A | `TIÉT`→`TIẾT` | runtime |
| `P71-G1-TT88-144` | `thông_tư_88_text_2376` | 109 | A | `truóc`→`trước` | runtime |
| `P71-G1-TT88-144` | `thông_tư_88_text_2382` | 109 | A | `nhn`→`nhận` | runtime |
| `P71-G1-TT88-145` | `thông_tư_88_text_2383` | 109 | A | `h`→`họ`; `du)`→`dấu)` | runtime |
| `P71-G1-TT88-145` | `thông_tư_88_sec_2405` | 110 | A | `TIÊT`→`TIẾT` | runtime |
| `P71-G1-TT88-145` | `thông_tư_88_text_2385` | 110 | A | `Mu`→`Mẫu`; `kt`→`kết`; `qu`→`quả`; `so`→`sơ`; `tuyn`→`tuyển`; `src`→`sức`; `khe`→`khỏe` | runtime |
| `P71-G1-TT88-145` | `thông_tư_88_text_2386` | 110 | A | `CONG`→`CỘNG`; `HQI`→`HỘI`; `CHÚ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-145` | `thông_tư_88_text_2389` | 110 | A | `Dia`→`Địa` | runtime |
| `P71-G1-TT88-146` | `thông_tư_88_text_2393` | 110 | A | `KÉT`→`KẾT`; `QUÀ`→`QUẢ`; `SO`→`SỞ`; `TUY乖N`→`TUYỂN`; `sức`→`SỨC`; `khỏe`→`KHỎE`; `TUY乖N`→`TUYỂN`; `SU`→`SỰ` | runtime |
| `P71-G1-TT88-146` | `thông_tư_88_text_2396` | 110 | A | `hoc`→`hoặc` | runtime |
| `P71-G1-TT88-146` | `thông_tư_88_text_2397` | 110 | A | `luơng`→`lượng` | runtime |
| `P71-G1-TT88-146` | `thông_tư_88_text_2401` | 110 | A | `xép`→`xếp` | runtime |
| `P71-G1-TT88-146` | `thông_tư_88_text_2404` | 110 | A | `DH`→`ĐH` | runtime |
| `P71-G1-TT88-147` | `thông_tư_88_text_2408` | 110 | A | `xép`→`xếp` | runtime |
| `P71-G1-TT88-147` | `thông_tư_88_sec_2410` | 111 | A | `NHN`→`NHẬN`; `KIÉN`→`KIẾN`; `NGHI`→`NGHỊ` | runtime |
| `P71-G1-TT88-147` | `thông_tư_88_text_2411` | 111 | A | `CHU`→`CHỦ`; `TICH`→`TỊCH`; `HQI`→`HỘI`; `DÒNG`→`ĐỒNG` | runtime |
| `P71-G1-TT88-147` | `thông_tư_88_text_2414` | 111 | A | `r`→`rõ`; `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-147` | `thông_tư_88_text_2415` | 111 | A | `cp`→`cấp` | runtime |
| `P71-G1-TT88-148` | `thông_tư_88_text_2417` | 111 | A | `cp`→`cấp` | runtime |
| `P71-G1-TT88-148` | `thông_tư_88_text_2418` | 112 | A | `CONG`→`CỘNG`; `HQI`→`HỘI`; `CHÙ`→`CHỦ`; `NGHÎA`→`NGHĨA`; `VIĘT`→`VIỆT`; `NAN`→`NAM` | runtime |
| `P71-G1-TT88-148` | `thông_tư_88_text_2429` | 113 | A | `Mt`→`Mất` | runtime |
| `P71-G1-TT88-148` | `thông_tư_88_text_2439` | 113 | A | `duong`→`dương` | runtime |
| `P71-G1-TT88-148` | `thông_tư_88_text_2440` | 113 | A | `duong`→`dương` | runtime |
| `P71-G1-TT88-149` | `thông_tư_88_text_2441` | 113 | A | `DAT`→`ĐẠT`; `CHUÃN`→`CHUẨN` | runtime |
| `P71-G1-TT88-149` | `thông_tư_88_text_2444` | 113 | A | `tuyn`→`tuyển` | runtime |
| `P71-G1-TT88-149` | `thông_tư_88_text_2448` | 113 | A | `THU`→`THỦ`; `TRUNG`→`TRƯỞNG`; `DON`→`ĐƠN`; `VI`→`VỊ` | runtime |
| `P71-G1-TT88-149` | `thông_tư_88_text_2450` | 113 | A | `Cc`→`Cục` | runtime |
| `P71-G1-TT88-149` | `thông_tư_88_text_2451` | 113 | A | `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-150` | `thông_tư_88_text_2473` | 115 | A | `duong`→`dương` | runtime |
| `P71-G1-TT88-150` | `thông_tư_88_text_2474` | 115 | A | `duong`→`dương` | runtime |
| `P71-G1-TT88-150` | `thông_tư_88_text_2483` | 115 | A | `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT88-150` | `thông_tư_88_text_2484` | 115 | A | `Cc`→`Cục` | runtime |
| `P71-G1-TT88-150` | `thông_tư_88_text_2485` | 115 | A | `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-151` | `thông_tư_88_text_2487` | 116 | A | `CONG`→`CỘNG`; `HQI`→`HỘI`; `CHU`→`CHỦ`; `NGHĩA`→`NGHĨA`; `VIĘT`→`VIỆT` | runtime |
| `P71-G1-TT88-151` | `thông_tư_88_text_2490` | 116 | A | `(Da`→`(Địa`; `ngày.tháng…nǎm`→`ngày....tháng...năm.....` | runtime |
| `P71-G1-TT88-151` | `thông_tư_88_text_2493` | 116 | A | `(s`→`(sử`; `dng`→`dụng`; `tuyên`→`tuyển`; `dng`→`dụng`; `đi`→`đội`; `b;`→`bộ;` | runtime |
| `P71-G1-TT88-151` | `thông_tư_88_text_2509` | 117 | A | `duong`→`dương` | runtime |
| `P71-G1-TT88-151` | `thông_tư_88_text_2510` | 117 | A | `duong`→`dương` | runtime |
| `P71-G1-TT88-152` | `thông_tư_88_text_2511` | 117 | A | `DAT`→`ĐẠT`; `CHUÃN`→`CHUẨN` | runtime |
| `P71-G1-TT88-152` | `thông_tư_88_text_2516` | 117 | A | `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT88-152` | `thông_tư_88_text_2518` | 117 | A | `Cc`→`Cục` | runtime |
| `P71-G1-TT88-152` | `thông_tư_88_text_2519` | 117 | A | `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-152` | `thông_tư_88_text_2529` | 119 | A | `Mt`→`Mất` | runtime |
| `P71-G1-TT88-153` | `thông_tư_88_text_2539` | 119 | A | `duong`→`dương` | runtime |
| `P71-G1-TT88-153` | `thông_tư_88_text_2540` | 119 | A | `duong`→`dương` | runtime |
| `P71-G1-TT88-153` | `thông_tư_88_text_2541` | 119 | A | `DAT`→`ĐẠT`; `CHUÃN`→`CHUẨN` | runtime |
| `P71-G1-TT88-153` | `thông_tư_88_text_2546` | 119 | A | `THÜ`→`THỦ`; `TRUONG`→`TRƯỞNG`; `DON`→`ĐƠN` | runtime |
| `P71-G1-TT88-153` | `thông_tư_88_text_2547` | 119 | A | `nhn`→`nhận` | runtime |
| `P71-G1-TT88-154` | `thông_tư_88_text_2548` | 119 | A | `h`→`họ`; `du`→`dấu` | runtime |
| `P71-G1-TT88-154` | `thông_tư_88_text_2549` | 119 | A | `Cc`→`Cục` | runtime |

## Cách ký

1. Owner đưa **một ruling cho một văn bản**, ví dụ: *"ký toàn bộ lô TT106, ref P71-R01"*.
2. Agent chép **nguyên văn** ruling đó vào `docs/quality/p71_garble_patch_manifest.json`: `status=approved`, `owner_ruling_ref`, `signed_by`, `signed_at` — chỉ các lô thuộc văn bản/tier nêu trong ruling.
3. Mọi lô ngoài phạm vi ruling vẫn `pending` và không thể áp (công cụ từ chối lô chưa ký).
