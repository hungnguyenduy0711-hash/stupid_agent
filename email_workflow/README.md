# Email Workflow (LangGraph)

Workflow LangGraph xử lý yêu cầu gửi email — **giả lập**, không dùng SMTP thật.
Vòng lặp retry có giới hạn (tối đa 3 lần), không infinite loop.

## Sơ đồ luồng

```text
    INPUT (recipient_email, subject, content)
        |
        v
    +----------------+                      +-------------+
    | validate_node  | ---- khong hop le -> | error_node  | ----> END (status="failed")
    +----------------+                      +-------------+
        | hop le                                  ^
        v                                         |
    +-----------------+   thanh cong   +---------------+
    | send_email_node | -------------> | success_node  | ----> END (status="success")
    +-----------------+                +---------------+
        ^     |
        |     +-- that bai va retry_count < 3:
        |         tang retry_count them 1 va quay lai send_email_node
        +-----+
              +-- that bai va retry_count >= 3 (da retry du 3 lan):
                  chuyen den error_node ----> END (status="failed")
```

Luồng tóm tắt: `input → validate_node → (error_node | send_email_node) →
(success_node | retry send_email_node tối đa 3 lần | error_node)`.

## Các node

| Node | Nhiệm vụ |
|---|---|
| `validate_node` | Kiểm tra email người nhận bằng regex `^[^@\s]+@[^@\s]+\.[^@\s]+$`, kiểm tra `subject`/`content` không rỗng. Có lỗi → ghi lý do vào `state["error"]` → `error_node`; hợp lệ → `send_email_node`. |
| `send_email_node` | Gọi hàm gửi email **giả lập** (inject được để test). Thành công → `success_node`. Thất bại → tăng `retry_count`; nếu `retry_count < 3` quay lại chính nó (retry), đủ 3 lần → `error_node`. |
| `success_node` | Đặt `status = "success"`, message `"Email sent successfully"`. |
| `error_node` | Đặt `status = "failed"`, message `"Email sending failed"` (lỗi gửi) hoặc thông điệp lỗi validation (lỗi đầu vào), ghi trường `error`. |

## State

`EmailState` (TypedDict) gồm: `recipient_email`, `subject`, `content`,
`retry_count`, `status`, `error`, `message`, `send_ok` (cờ nội bộ).

## Cài đặt

```bash
pip install langgraph        # (hoặc: pip install --break-system-packages langgraph)
```

## Chạy thử / chạy test

```bash
# Demo nhanh (3 kịch bản)
python3 email_workflow/workflow.py

# Chạy 3 test case, in state cuối cùng của cả 3
python3 email_workflow/test_workflow.py

# Hoặc dùng pytest
pytest email_workflow/test_workflow.py -v -s
```

## Inject hàm gửi email để test

```python
from email_workflow.workflow import build_email_graph

graph = build_email_graph(send_email_fn=lambda r, s, c: False)  # luôn thất bại
final = graph.invoke({
    "recipient_email": "user@example.com",
    "subject": "Hi",
    "content": "Hello",
    "retry_count": 0,
})
print(final)  # -> status="failed", retry_count=3, error="Email sending failed"
```

## Kết quả mong đợi của 3 test

1. **Email hợp lệ + gửi thành công** → `status="success"`, `message="Email sent successfully"`, `retry_count=0`.
2. **Input không hợp lệ** (`"invalid-email"`, subject/content rỗng) → `status="failed"`, `error` chứa lý do validation, không gọi hàm gửi.
3. **Gửi thất bại 3 lần liên tiếp** → `retry_count=3`, kết thúc ở `error_node`, `message="Email sending failed"`, hàm gửi được gọi đúng 3 lần (không lặp vô hạn).
