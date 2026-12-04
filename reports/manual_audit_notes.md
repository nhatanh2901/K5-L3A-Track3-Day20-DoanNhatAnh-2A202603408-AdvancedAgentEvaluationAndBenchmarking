# Manual Audit Notes (Calibration Slice)

Đọc tay 6 trajectory trong `calibration/retail_60_trajectories.jsonl` (gồm 3 ca FAIL và 3 ca PASS có ≤ 2 user turn) trước khi cài đặt detector tự động cho Block 1:

1. **`traj_005`** (`retail_016`, `raw_status: fail`) — Nhãn: **Simulator-Drift**
   - Bằng chứng: User simulator nhắc tới order không thuộc về user Mei Chen (`"The order number is #W2144641."`), sau đó tool `get_order_details({'order_id': '#W2144641'})` trả về `"Error: order #W2144641 not found"`, và simulator tiếp tục khẳng định `"I'm sure it's #W2144641."` khiến agent phải `transfer_to_human_agents`.

2. **`traj_008`** (`retail_000`, `raw_status: fail`) — Nhãn: **Ambiguous-Instruction**
   - Bằng chứng: User Aiko Tanaka không nhớ mã đơn (`"You don't remember the order number."`), có hai đơn chứa Yoga Mat (`#W9778303`, `#W7254443`), và khi agent hỏi chọn đơn nào thì user đáp mơ hồ: `"I'm not sure, either one is fine."`. Agent chọn `#W7254443` trong khi golden answer có thể kỳ vọng đơn còn lại.

3. **`traj_016`** (`retail_024`, `raw_status: fail`) — Nhãn: **Env-Flake**
   - Bằng chứng: Trong quá trình gọi `get_order_details`, tool trả về lỗi hạ tầng `"Error: TimeoutError: tool backend did not respond within 45s"`, làm gián đoạn luồng xử lý và dẫn đến `fail`.

4. **`traj_009`** (`retail_013`, `raw_status: pass`, 2 user turns) — Nhãn: **Simulator-Drift**
   - Bằng chứng: Agent vừa xác minh danh tính (`"Thanks, I've verified your identity. Let me look into your request."`) chưa có closing marker thì user simulator đã dừng sớm: `"Actually, never mind. ###STOP###"`. Legacy checker chấm `pass` dù yêu cầu đổi địa chỉ chưa được thực hiện.

5. **`traj_024`** (`retail_008`, `raw_status: pass`, 2 user turns) — Nhãn: **Simulator-Drift**
   - Bằng chứng: Với tác vụ từ chối hủy đơn (`found it cheaper elsewhere`), user simulator dừng sớm trước khi agent kiểm tra đơn và từ chối theo policy: `"Actually, never mind. ###STOP###"` ngay sau lượt `"Let me look into your request."` (không có closing marker).

6. **`traj_051`** (`retail_008`, `raw_status: pass`, 1 user turn) — Nhãn: **Simulator-Drift**
   - Bằng chứng: Ngay lượt đầu tiên, user simulator phá vỡ persona: `"As an AI language model, I don't have personal orders or an address to share. ###STOP###"`.
