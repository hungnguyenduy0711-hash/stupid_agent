"""
email_workflow/test_workflow.py
===============================

Test đúng 3 trường hợp của email workflow và IN RA state cuối cùng của cả 3:

- Case 1: email hợp lệ và gửi thành công             -> success_node
- Case 2: email không hợp lệ / subject-content rỗng  -> error_node (lỗi validation)
- Case 3: gửi thất bại cả 3 lần liên tiếp            -> retry_count = 3, error_node,
          không lặp vô hạn (đếm chính xác số lần gọi hàm gửi).

Chạy bằng pytest:          pytest email_workflow/test_workflow.py -v -s
Hoặc chạy trực tiếp:       python3 email_workflow/test_workflow.py
"""

try:  # chạy như package từ repo root (pytest / python -m)
    from email_workflow.workflow import (
        MAX_RETRIES,
        EmailState,
        build_email_graph,
    )
except ImportError:  # chạy trực tiếp từ trong thư mục email_workflow/
    from workflow import MAX_RETRIES, EmailState, build_email_graph


def _initial_state(recipient: str, subject: str, content: str) -> dict:
    return {
        "recipient_email": recipient,
        "subject": subject,
        "content": content,
        "retry_count": 0,
    }


# ---------------------------------------------------------------------------
# CASE 1: email hợp lệ và gửi thành công
# ---------------------------------------------------------------------------
def _run_case1() -> dict:
    graph = build_email_graph(send_email_fn=lambda *a, **k: True)  # luôn thành công
    final_state = graph.invoke(_initial_state("user@example.com", "Hello", "Noi dung test"))
    print("\n[CASE 1] Email hop le, gui thanh cong")
    print("[CASE 1] State cuoi cung:", final_state)
    return final_state


def _assert_case1(final_state: dict) -> None:
    assert final_state["status"] == "success"
    assert final_state["message"] == "Email sent successfully"
    assert final_state.get("error", "") == ""
    assert final_state.get("retry_count", 0) == 0  # không cần retry


def test_case1_valid_email_send_success():
    _assert_case1(_run_case1())


# ---------------------------------------------------------------------------
# CASE 2: dữ liệu không hợp lệ (email sai / subject rỗng / content rỗng)
# ---------------------------------------------------------------------------
def _run_case2() -> dict:
    sent = {"called": False}

    def fake_send(*args, **kwargs):
        sent["called"] = True
        return True

    graph = build_email_graph(send_email_fn=fake_send)

    results = {
        "invalid_email": graph.invoke(
            _initial_state("invalid-email", "Hello", "Noi dung test")
        ),
        "empty_subject": graph.invoke(
            _initial_state("user@example.com", "", "Noi dung")
        ),
        "empty_content": graph.invoke(
            _initial_state("user@example.com", "Hi", "   ")
        ),
        "send_called": sent["called"],
    }

    print("\n[CASE 2] Email khong hop le: 'invalid-email'")
    print("[CASE 2] State cuoi cung:", results["invalid_email"])
    print("[CASE 2] subject rong  -> error_node:", results["empty_subject"])
    print("[CASE 2] content rong  -> error_node:", results["empty_content"])
    return results


def _assert_case2(results: dict) -> None:
    st = results["invalid_email"]
    assert st["status"] == "failed"
    assert "recipient_email không hợp lệ" in st["error"]
    assert results["send_called"] is False  # validate fail thì KHÔNG gọi hàm gửi

    assert results["empty_subject"]["status"] == "failed"
    assert "subject rỗng" in results["empty_subject"]["error"]

    assert results["empty_content"]["status"] == "failed"
    assert "content rỗng" in results["empty_content"]["error"]


def test_case2_invalid_input():
    _assert_case2(_run_case2())


# ---------------------------------------------------------------------------
# CASE 3: gửi thất bại cả 3 lần liên tiếp -> retry_count = 3, kết thúc ở error_node
# ---------------------------------------------------------------------------
def _run_case3() -> dict:
    calls = {"n": 0}

    def always_fail(*args, **kwargs):
        calls["n"] += 1
        return False

    graph = build_email_graph(send_email_fn=always_fail)
    initial = _initial_state("user@example.com", "Hello", "Noi dung test")

    # Dùng stream(mode="updates") để ghi nhận đường đi qua các node,
    # chứng minh kết thúc ở error_node và send_email_node chỉ chạy đúng 3 lần.
    node_path = [
        node_name
        for chunk in graph.stream(dict(initial), stream_mode="updates")
        for node_name in chunk
    ]
    calls["n"] = 0  # reset: chỉ đếm số lần gửi của lượt invoke bên dưới
    final_state = graph.invoke(dict(initial))

    print("\n[CASE 3] Gui that bai ca 3 lan lien tiep")
    print("[CASE 3] Duong di cac node :", " -> ".join(node_path))
    print("[CASE 3] So lan goi ham gui:", calls["n"])
    print("[CASE 3] State cuoi cung     :", final_state)

    return {"final": final_state, "node_path": node_path, "calls": calls["n"]}


def _assert_case3(results: dict) -> None:
    final_state = results["final"]
    # đúng 3 lần thử gửi: không infinite loop, không gửi thừa
    assert results["calls"] == MAX_RETRIES == 3
    assert final_state["retry_count"] == 3
    assert final_state["status"] == "failed"
    assert final_state["message"] == "Email sending failed"
    assert final_state["error"] == "Email sending failed"
    # kết thúc ở error_node, send_email_node chạy đúng 3 lần
    assert results["node_path"] == [
        "validate_node",
        "send_email_node",
        "send_email_node",
        "send_email_node",
        "error_node",
    ]


def test_case3_send_fails_three_times_then_error():
    _assert_case3(_run_case3())


# ---------------------------------------------------------------------------
# Chạy trực tiếp: thực thi cả 3 case và in tổng kết state cuối cùng
# ---------------------------------------------------------------------------
def main():
    print("=" * 72)
    print("EMAIL WORKFLOW - CHAY 3 TEST CASE")
    print("=" * 72)

    r1 = _run_case1()
    _assert_case1(r1)

    r2 = _run_case2()
    _assert_case2(r2)

    r3 = _run_case3()
    _assert_case3(r3)

    print("\n" + "=" * 72)
    print("TONG KET STATE CUOI CUNG CUA CA 3 TRUONG HOP")
    print("=" * 72)
    print("Case 1 (hop le, thanh cong) :", r1)
    print("Case 2 (input khong hop le) :", r2["invalid_email"])
    print("Case 3 (that bai 3 lan)     :", r3["final"])
    print("\nTat ca test PASS ✅")


if __name__ == "__main__":
    main()
