"""
email_workflow/workflow.py
==========================

Triển khai workflow LangGraph xử lý yêu cầu gửi email (GIẢ LẬP, không dùng SMTP thật).

SƠ ĐỒ LUỒNG (ASCII)
--------------------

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

Giải thích các node
-------------------
- validate_node  : kiểm tra email người nhận bằng regex ``^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$``,
                   kiểm tra subject/content không được rỗng. Có lỗi -> ghi vào
                   ``state["error"]`` và rẽ sang error_node; ngược lại sang send_email_node.
- send_email_node: gọi hàm gửi email GIẢ LẬP (inject được để test). Thành công ->
                   success_node. Thất bại -> tăng retry_count; nếu retry_count < 3
                   thì quay lại chính nó (retry), nếu đủ 3 lần -> error_node.
                   Vòng lặp retry bị chặn bởi MAX_RETRIES = 3 nên KHÔNG infinite loop.
- success_node   : đặt status = "success", message = "Email sent successfully".
- error_node     : đặt status = "failed"; message = "Email sending failed" (lỗi gửi)
                   hoặc thông điệp lỗi validation (lỗi đầu vào); ghi trường error.

Cách chạy
---------
    python3 email_workflow/workflow.py          # demo nhanh
    python3 email_workflow/test_workflow.py     # chạy 3 test case, in state cuối
    pytest email_workflow/test_workflow.py -v -s
"""

from __future__ import annotations

import random
import re
from typing import Callable, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

# ---------------------------------------------------------------------------
# Cấu hình chung
# ---------------------------------------------------------------------------
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_RETRIES = 3           # chặn trên của retry_count -> không bao giờ lặp vô hạn
SEND_SUCCESS_RATE = 0.8   # xác suất gửi thành công của hàm giả lập mặc định


# ---------------------------------------------------------------------------
# State của graph
# ---------------------------------------------------------------------------
class EmailState(TypedDict, total=False):
    recipient_email: str   # email người nhận (input)
    subject: str           # tiêu đề (input)
    content: str           # nội dung (input)
    retry_count: int       # số lần đã thử lại (tối đa MAX_RETRIES)
    status: str            # "success" | "failed"
    error: str             # lý do lỗi (nếu có)
    message: str           # thông điệp trả về cho người dùng
    send_ok: bool          # cờ nội bộ: kết quả của lần gửi gần nhất


# ---------------------------------------------------------------------------
# Hàm gửi email GIẢ LẬP (mặc định) — có thể inject hàm khác qua build_email_graph()
# ---------------------------------------------------------------------------
def default_send_email(recipient_email: str, subject: str, content: str) -> bool:
    """Giả lập việc gửi email: trả về True/False ngẫu nhiên theo SEND_SUCCESS_RATE."""
    return random.random() < SEND_SUCCESS_RATE


# ---------------------------------------------------------------------------
# Các node
# ---------------------------------------------------------------------------
def validate_node(state: EmailState) -> dict:
    """Kiểm tra dữ liệu đầu vào. Nếu KHÔNG hợp lệ thì ghi lý do vào state['error']."""
    errors = []

    recipient = (state.get("recipient_email") or "").strip()
    if not recipient or not EMAIL_REGEX.match(recipient):
        errors.append("recipient_email không hợp lệ")

    if not (state.get("subject") or "").strip():
        errors.append("subject rỗng")

    if not (state.get("content") or "").strip():
        errors.append("content rỗng")

    if errors:
        return {"error": "; ".join(errors)}
    return {"error": ""}


def route_after_validate(state: EmailState) -> str:
    """Rẽ nhánh sau validate_node: 'send' (hợp lệ) hoặc 'error' (không hợp lệ)."""
    return "error" if state.get("error") else "send"


def _make_send_email_node(send_email_fn: Callable[[str, str, str], bool]):
    """Tạo send_email_node đóng gói qua closure để inject được hàm gửi email."""

    def send_email_node(state: EmailState) -> dict:
        ok = bool(
            send_email_fn(
                state.get("recipient_email", ""),
                state.get("subject", ""),
                state.get("content", ""),
            )
        )
        if ok:
            return {"send_ok": True}
        # Thất bại: tăng retry_count lên 1 (router sẽ quyết định retry hay dừng)
        return {"send_ok": False, "retry_count": int(state.get("retry_count", 0)) + 1}

    return send_email_node


def route_after_send(state: EmailState) -> str:
    """Rẽ nhánh sau send_email_node:
    - 'success': gửi thành công
    - 'retry'  : thất bại nhưng retry_count < MAX_RETRIES -> quay lại send_email_node
    - 'error'  : thất bại và đã retry đủ MAX_RETRIES lần -> error_node
    """
    if state.get("send_ok"):
        return "success"
    if int(state.get("retry_count", 0)) < MAX_RETRIES:
        return "retry"
    return "error"


def success_node(state: EmailState) -> dict:
    """Đích đến khi gửi thành công."""
    return {"status": "success", "message": "Email sent successfully", "error": ""}


def error_node(state: EmailState) -> dict:
    """Đích đến khi có lỗi: lỗi validation (đã ghi sẵn ở validate_node) hoặc lỗi gửi."""
    reason = state.get("error")
    if not reason:  # không phải lỗi validate -> lỗi gửi
        reason = "Email sending failed"
    return {"status": "failed", "message": reason, "error": reason}


# ---------------------------------------------------------------------------
# Build + compile graph
# ---------------------------------------------------------------------------
def build_email_graph(
    send_email_fn: Optional[Callable[[str, str, str], bool]] = None,
):
    """Xây dựng và compile graph.

    :param send_email_fn: hàm gửi email giả lập ``(recipient, subject, content) -> bool``.
                          Nếu None sẽ dùng ``default_send_email`` (kết quả ngẫu nhiên).
                          Inject hàm deterministic để phục vụ test.
    """
    if send_email_fn is None:
        send_email_fn = default_send_email

    builder = StateGraph(EmailState)
    builder.add_node("validate_node", validate_node)
    builder.add_node("send_email_node", _make_send_email_node(send_email_fn))
    builder.add_node("success_node", success_node)
    builder.add_node("error_node", error_node)

    builder.add_edge(START, "validate_node")

    # validate_node -> send_email_node | error_node
    builder.add_conditional_edges(
        "validate_node",
        route_after_validate,
        {"send": "send_email_node", "error": "error_node"},
    )

    # send_email_node -> success_node | send_email_node (retry) | error_node
    builder.add_conditional_edges(
        "send_email_node",
        route_after_send,
        {
            "success": "success_node",
            "retry": "send_email_node",
            "error": "error_node",
        },
    )

    builder.add_edge("success_node", END)
    builder.add_edge("error_node", END)

    return builder.compile()


def run_workflow(
    recipient_email: str,
    subject: str,
    content: str,
    send_email_fn: Optional[Callable[[str, str, str], bool]] = None,
) -> dict:
    """Tiện ích: build graph rồi invoke với input cho sẵn."""
    graph = build_email_graph(send_email_fn)
    return graph.invoke(
        {
            "recipient_email": recipient_email,
            "subject": subject,
            "content": content,
            "retry_count": 0,
        }
    )


# ---------------------------------------------------------------------------
# Demo nhanh khi chạy trực tiếp file này
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import json

    print("Demo 1 - email hợp lệ, hàm gửi luôn thành công:")
    result = run_workflow(
        "user@example.com", "Hello", "Noi dung test",
        send_email_fn=lambda *a, **k: True,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))

    print("\nDemo 2 - email không hợp lệ:")
    result = run_workflow("invalid-email", "Hello", "Noi dung test")
    print(json.dumps(result, ensure_ascii=False, indent=2))

    print("\nDemo 3 - gửi thất bại liên tiếp (retry tối đa %d lần):" % MAX_RETRIES)
    result = run_workflow(
        "user@example.com", "Hello", "Noi dung test",
        send_email_fn=lambda *a, **k: False,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
