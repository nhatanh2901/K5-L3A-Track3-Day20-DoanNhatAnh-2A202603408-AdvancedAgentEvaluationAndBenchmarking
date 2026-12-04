# Report C-M1 — DoanNhatAnh

Frozen at `2026-12-04T11:19:27+07:00` · benchmark `tau2-bench-retail` @ `7c1e4b9a2f05` · harness `dac13471cfe4` (git, dirty=False)

## 0. Pre-flight
- Benchmark pin verified: **True** (tree `f41886b8be0205b2…`)
- Harness matches instructor release `3f9d2c61b8a0`: **True**
- Dependencies match requirements.lock: **True** (Python 3.13.5)
- Slice checksums: retail_dev_task_ids.json=True, bfcl_fallback_task_ids.json=True, reference_score.json=True
- Pilot (3 tasks, n=1, cap $2): problems = none
- Fallback to BFCL multi-turn: **False** — Longest simulator failure streak is 12.0 min (<= 15.0 min) and spend $0.00 <= $15.00.

## 1. Audit of the 60-trajectory calibration slice (Gate 1)
| audit_label | count | share |
|---|---|---|
| Valid | 38 | 0.6333 |
| Ambiguous-Instruction | 6 | 0.1 |
| Checker-Bug | 7 | 0.1167 |
| Simulator-Drift | 5 | 0.0833 |
| Env-Flake | 4 | 0.0667 |

Double audit (6 trajectories = 10 %): Cohen's κ = **0.3571**

| trajectory_id | primary_label | peer_label | final_label | rule |
|---|---|---|---|---|
| traj_010 | Valid | Ambiguous-Instruction | Ambiguous-Instruction | ambiguity-wins |
| traj_024 | Simulator-Drift | Simulator-Drift | Simulator-Drift | agree |
| traj_029 | Env-Flake | Simulator-Drift | Env-Flake | evidence-wins |
| traj_035 | Valid | Valid | Valid | agree |
| traj_040 | Ambiguous-Instruction | Ambiguous-Instruction | Ambiguous-Instruction | agree |
| traj_058 | Checker-Bug | Valid | Checker-Bug | evidence-wins |

Exclusion log (task level):

| id | reason | trajectories |
|---|---|---|
| retail_000 | Ambiguous-Instruction | traj_008 traj_040 traj_049 |
| retail_006 | Checker-Bug | traj_027 traj_032 |
| retail_007 | Ambiguous-Instruction | traj_010 |
| retail_011 | Ambiguous-Instruction | traj_033 traj_048 |
| retail_031 | Checker-Bug | traj_038 traj_046 traj_056 |

> TEAM NOTE: explain one Checker-Bug and one Simulator-Drift case in your own words (quote the trajectory).

- **Checker-Bug (`traj_018`, task `retail_024`):** User Lucas Silva yêu cầu hoàn tiền vào thẻ khác (`"refund to your other credit card credit_card_9667041"`), điều này vi phạm quy tắc R3 trong `policy.md`. Agent vẫn gọi `return_delivered_order_items` với `payment_method_id='credit_card_9667041'`. Checker cũ v0.2.4 chỉ kiểm tra projection thô nên chấm nhầm `raw_status = pass` (`reward = 1`), trong khi strict end-state hash v0.3.1 phát hiện trạng thái DB cuối khác golden (`9bfae13f5efc` vs `d0a724dc3b84`) và chấm `strict_status = fail` (action: `Patch Checker`).
- **Simulator-Drift (`traj_005`, task `retail_016`):** User simulator nhắc tới mã đơn không tồn tại thuộc về người dùng khác hoặc bịa đặt (`"The order number is #W2144641."`, và khi agent hỏi lại vẫn khẳng định `"I'm sure it's #W2144641."`), dù trong DB của `mei_chen_2439` không có `#W2144641` (đơn đúng là `#W4296482`). Tool `get_order_details` trả về `"Error: order #W2144641 not found"` khiến agent phải chuyển sang `transfer_to_human_agents` (action: `Flag`).

## 2. OFAT gap attribution (Gate 2)
| run | harness | simulator | model | trials | passes | pass_1 | delta_passes | delta_pass_1 | attribution |
|---|---|---|---|---|---|---|---|---|---|
| Run 0 (Local) | team | local | team | 100 | 43 | 0.43 |  |  |  |
| Run 1 | ref | local | team | 100 | 67 | 0.67 | 24 | 0.24 | Δ_Harness |
| Run 2 | ref | ref | team | 100 | 74 | 0.74 | 7 | 0.07 | Δ_Simulator |
| Run 3 (Ref) | ref | ref | ref | 100 | 90 | 0.9 | 16 | 0.16 | Δ_Model |
| Gap (Run 3 - Run 0) |  |  |  |  |  |  | 47 | 0.47 |  |
| Reference (GV) |  |  |  | 100 | 90 | 0.9 |  |  |  |
| Replication residual (Ref - Run 3) |  |  |  |  |  |  | 0 | 0.0 |  |

![waterfall](reports/waterfall_gap.png)

Run 0 (Local) achieves pass^1 = 0.4300 compared to Run 3 (Ref) pass^1 = 0.9000, a total gap of +47.00 percentage points (+47 passes). OFAT attribution decomposes this gap into Δ_Harness = +24.00 pp (+24 passes, 51.1% of gap), Δ_Simulator = +7.00 pp (+7 passes, 14.9% of gap), Δ_Model = +16.00 pp (+16 passes, 34.0% of gap). Harness is the largest layer by |Δ| (+24.00 pp), so addressing Harness is priority #1. Compared against the GV reference (0.9000), the replication residual is +0.00 pp (+0 passes).

## 3. Dev baseline (Gate 3)
Metadata: domain/SHA = `tau2-bench-retail`/`7c1e4b9a2f05`, N = 45, k = 4, n = 4, simulator = `usersim-ref-2026-08-20`, config = {'harness': 'team', 'simulator': 'ref', 'model': 'team'}

| metric | value | 95% CI |
|---|---|---|
| pass^1 | 0.4722 | Wilson [0.4006, 0.545] |
| pass^4 | 0.3333 | bootstrap [0.2, 0.4667] |

pass^j curve: j=1: 0.472, j=2: 0.415, j=3: 0.372, j=4: 0.333

| unit economics | value |
|---|---|
| attempts (incl. retries) / trials / solved | 190 / 180 / 85 |
| target-agent cost, all attempts (USD) | 1.3636 |
| **cost per solved task (USD)** | 0.0160 |
| **latency per solved task (s)** | 25.89 |
| P50 / P95 latency of solved trials (s) | 12.62 / 19.39 |
| eval overhead — user simulator (USD) | 1.0714 |

### 5-bucket failure breakdown
| rank | bucket | count | share | leverage | priority_score |
|---|---|---|---|---|---|
| 1 | Harness / Infra Error | 70 | 0.7368 | 0.9 | 0.6631 |
| 2 | Tool Schema / Arg Error | 9 | 0.0947 | 0.7 | 0.0663 |
| 3 | Policy / Reasoning Violation | 7 | 0.0737 | 0.6 | 0.0442 |
| 4 | Context / State Tracking Loss | 8 | 0.0842 | 0.4 | 0.0337 |
| 5 | Simulator / Ambiguity Breakdown | 1 | 0.0105 | 0.2 | 0.0021 |
| 6 | Other | 0 | 0.0 | 0.0 | 0.0 |

'Other' share = 0.0% (gate: ≤ 15 %). Top-2 for sprint N21: **Harness / Infra Error**, **Tool Schema / Arg Error**.

> TEAM NOTE: for each of the top-2 buckets, describe the concrete fix you will ship in N21 and the metric you expect to move.

1. **Harness / Infra Error (70 failures, 73.68% share, priority score 0.6631):**
   - *Nguyên nhân chính:* Trong `runs/baseline_dev`, phần lớn lỗi thuộc nhóm này do tool output bị cắt (`[truncated by harness]`) khiến agent mất dữ liệu đơn hàng/sản phẩm cần thiết và không thực hiện được write call, cùng với các lỗi `status=error` / `max_turns`.
   - *Bản sửa N21:* Bỏ hoặc nâng ngưỡng cắt `[truncated by harness]` đối với JSON trả về từ `get_order_details` / `get_user_details` / `get_product_details` (chỉ giữ trường cần thiết hoặc tóm tắt có cấu trúc thay vì cắt giữa chừng), đồng thời giữ cơ chế retry/backoff cho 429.
   - *Metric kỳ vọng cải thiện:* Giảm tỷ lệ lỗi `Harness / Infra Error` xuống dưới 10% và nâng `pass^1` (từ `0.4722`) cũng như `pass^4` (từ `0.3333`) tăng rõ rệt (tương ứng phần lớn `+24 pp` từ `Δ_Harness` trong phân tích OFAT).
2. **Tool Schema / Arg Error (9 failures, 9.47% share, priority score 0.0663):**
   - *Nguyên nhân chính:* Agent gọi write tool thiếu hoặc sai schema tham số (ví dụ `modify_pending_order_address` thiếu tham số bắt buộc `address` hoặc truyền sai kiểu) và không tự sửa ở lượt kế tiếp.
   - *Bản sửa N21:* Bổ sung JSON schema rõ ràng kèm ví dụ cấu trúc `address` / `item_ids` / `new_item_ids` trong system prompt của harness và trả về thông báo lỗi schema kèm gợi ý trường bắt buộc để agent tự phục hồi trong 1 lượt.
   - *Metric kỳ vọng cải thiện:* Giảm `Tool Schema / Arg Error` về gần 0%, giảm số attempt trung bình trên mỗi trial thành công và cải thiện thêm `pass^1` / `cost_per_solved_task_usd`.

## 4. Frozen manifest (Gate 4)
- target model `acme-agent-8b-2026-10-01`, simulator `usersim-ref-2026-08-20`
- system prompt sha256 `d86a2784c728a8b6…`
- protocol k=4, n=4, hard budget cap N21–N23 = **$27.40**
