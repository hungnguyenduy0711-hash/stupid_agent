"""Package email_workflow — LangGraph workflow gửi email giả lập."""

from .workflow import (
    EMAIL_REGEX,
    MAX_RETRIES,
    EmailState,
    build_email_graph,
    default_send_email,
    error_node,
    run_workflow,
    success_node,
    validate_node,
)

__all__ = [
    "EMAIL_REGEX",
    "MAX_RETRIES",
    "EmailState",
    "build_email_graph",
    "default_send_email",
    "error_node",
    "run_workflow",
    "success_node",
    "validate_node",
]
