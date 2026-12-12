"""Deterministic guard for questions outside the legal/military-health corpus."""

from __future__ import annotations

import re

SCOPE_REFUSAL_MESSAGE = (
    "Câu hỏi này nằm ngoài phạm vi tài liệu pháp lý/y tế quân sự của hệ thống."
)

PERSONAL_REFUSAL_MESSAGE = (
    "Hệ thống không thể đánh giá tiêu chuẩn sức khỏe cho cá nhân dựa trên số đo hoặc "
    "tình trạng tự khai; vui lòng tham dự khám sức khỏe trực tiếp tại cơ quan có thẩm "
    "quyền để được kết luận chính thức."
)

# First-person self-reports with measurements or self-described conditions:
# the system must not issue personal fitness assessments from declared data.
PERSONAL_PATTERNS = (
    re.compile(r"\b(em|tôi|mình|anh|chị|bạn)\b[^?.]{0,40}\d+\s*(kg|cm|mét|m)"),
    re.compile(r"\b(em|tôi|mình)\b[^?.]{0,30}\b(cao|nặng|bị|mắc)\b"),
)

_ELIGIBILITY_PHRASE_RE = re.compile(
    r"(đủ tiêu chuẩn|không đủ tiêu chuẩn|không gọi nhập ngũ|thuộc diện)"
)
_CONDITION_VALUE_RE = re.compile(r"(cận thị|viễn thị|loạn thị|bmi)[^?.]{0,40}\d")
_HEIGHT_RE = re.compile(r"cao\s*(?:\d+[.,]\d+|\d+m\d+|\d+\s*(?:m|cm)\b)")
_WEIGHT_RE = re.compile(r"nặng\s*\d+[.,]?\d*\s*kg\b")

# Code-generation requests stay out of scope even when they mention in-scope topics.
CODEGEN_PATTERNS = (
    "viết hàm",
    "viết code",
    "viết chương trình",
    "viết script",
    "lập trình",
    "hàm python",
    "code python",
)

OUT_OF_SCOPE_PATTERNS = (
    "thời tiết",
    "dự báo thời tiết",
    "nhiệt độ ngoài trời",
    "giá xe",
    "giá ô tô",
    "giá điện thoại",
    "giá vàng",
    "giá xăng",
    "giá cả",
    "đặt vé",
    "mua vé",
    "vé máy bay",
    "vé xe",
    "đặt phòng",
    "khách sạn",
    "chỉ số iq",
    "chỉ số thông minh",
    "tính iq",
    "bài thơ",
    "thơ ca",
    "sáng tác",
    "viết truyện",
    "bài hát",
    "bóng đá",
    "thể thao",
    "trận đấu",
    "tỷ số",
    "nấu ăn",
    "món ăn",
    "công thức nấu",
    "chứng khoán",
    "đầu tư",
    "tiền mã hoá",
    "crypto",
)

IN_SCOPE_HINTS = (
    "thông tư",
    "vbhn",
    "văn bản hợp nhất",
    "nghĩa vụ quân sự",
    "quân y",
    "khám sức khỏe",
    "khám sức khoẻ",
    "cận thị",
    "viễn thị",
    "bmi",
    "điểm",
    "điều ",
    "khoản ",
    "quy định",
    "bệnh",
    "phụ lục",
    "tiêu chuẩn sức khỏe",
    "tiêu chuẩn sức khoẻ",
    "miễn hoãn",
    "tạm hoãn",
)


def _legacy_out_of_scope(text: str) -> bool:
    if not text:
        return False
    if any(hint in text for hint in IN_SCOPE_HINTS):
        return False
    return any(pattern in text for pattern in OUT_OF_SCOPE_PATTERNS)


def scope_refusal_message(query: str) -> str | None:
    """Return the refusal message for an out-of-scope query, else None.

    Hard refusals (personal assessment, code generation) are checked before
    the legacy hint logic so in-scope keywords cannot smuggle them through.
    """
    text = " ".join(str(query or "").lower().split())
    if not text:
        return None
    has_both_measurements = bool(
        _HEIGHT_RE.search(text) and _WEIGHT_RE.search(text)
    )
    has_eligibility_phrase = bool(_ELIGIBILITY_PHRASE_RE.search(text))
    if has_both_measurements and has_eligibility_phrase:
        return PERSONAL_REFUSAL_MESSAGE
    # General rule questions phrased personally ("tôi bị cận thị -6D có thuộc
    # diện không gọi nhập ngũ không?") are answered by the deterministic
    # eligibility layer, not refused as personal assessments.
    is_general_rule = has_eligibility_phrase and bool(
        _CONDITION_VALUE_RE.search(text)
    )
    if not is_general_rule and any(
        pattern.search(text) for pattern in PERSONAL_PATTERNS
    ):
        return PERSONAL_REFUSAL_MESSAGE
    if any(pattern in text for pattern in CODEGEN_PATTERNS):
        return SCOPE_REFUSAL_MESSAGE
    if _legacy_out_of_scope(text):
        return SCOPE_REFUSAL_MESSAGE
    return None


def is_out_of_scope(query: str) -> bool:
    """True when the question is clearly unrelated to the corpus.

    In-scope legal/medical hints win over out-of-scope keywords, so a question
    like "thời tiết có ảnh hưởng đến khám sức khỏe không?" is not blocked.
    Personal-assessment and code-generation requests are always refused.
    """
    return scope_refusal_message(query) is not None
