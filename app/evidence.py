"""Compare historical answers and check the details in a proposed reply."""

from __future__ import annotations

import re
from collections import Counter

from app.textutil import error_codes, fold_digits, normalize, tokenize, without_error_codes

_DETAIL = re.compile(
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s]*)?"
    r"|\d+",
    re.I,
)
_COURTESY = set("تشکر سپاس خواهشمند نمایید حاصل کنید گرامی فرمایید محترم".split())
_CASE_UPDATE = re.compile(
    r"(?:ارجاع|اعلام|پیگیری|رفع|برطرف|انجام|تایید|ثبت|ارسال|بررسی|اقدام) (?:شد|گردید|شده است|گردیده است)\b"
    r"|به اشتراک گذاشته شد|تماس گرفته|امکان جواب دهی|امکان جوابدهی"
)
_DELIVERED_BY_EMAIL = re.compile(
    r"(?:اطلاعات|مشخصات)\b.{0,120}?\bایمیل\b.{0,60}?\bارسال (?:شد|گردید|شده است|گردیده است)\b"
)


def case_specific(text: str) -> bool:
    """An action taken on an old ticket is not evidence of action on a new one."""
    return bool(_CASE_UPDATE.search(normalize(text)))


def reusable_guidance(reply: str) -> str:
    """Keep the delivery channel, discarding assertions about the old account."""
    if not case_specific(reply):
        return reply
    text = normalize(reply)
    if _DELIVERED_BY_EMAIL.search(text):
        if "بدو تولید پایانه" in text or "زمان صدور پایانه" in text:
            return "برای یافتن اطلاعات پایانه، ایمیل اولیه زمان صدور پایانه را بررسی بفرمایید."
        if "ایمیل اولیه" in text:
            return "برای یافتن اطلاعات، ایمیل اولیه را بررسی بفرمایید."
        return "برای یافتن اطلاعات، ایمیل خود را بررسی بفرمایید."
    return ""


def details(text: str) -> set[str]:
    return set(_DETAIL.findall(fold_digits(text).lower()))


def supported_details(examples: list[dict]) -> set[str]:
    counts = Counter(
        value for item in examples for value in details(without_error_codes(item["expert_text"]))
    )
    return {value for value, count in counts.items() if count >= 2 and count > len(examples) / 2}


def grounded(draft: str, allowed: set[str], codes: set[str]) -> bool:
    if not draft or case_specific(draft) or "…" in draft:
        return False
    if not error_codes(draft).issubset(codes):
        return False
    return details(without_error_codes(draft)).issubset(allowed - codes)


def hide_unsupported(text: str, allowed: set[str]) -> str:
    def replace(match: re.Match) -> str:
        value = match.group()
        return value if value.lower() in allowed else "…"

    return _DETAIL.sub(replace, fold_digits(text))


def answer_signature(reply: str) -> tuple[set[str], set[str]]:
    words = set(tokenize(reply)) - _COURTESY
    contacts = {value for value in details(reply) if len(value) >= 5}
    return words, contacts


def agreement(left: tuple[set, set], right: tuple[set, set]) -> float:
    words, contacts = left
    other_words, other_contacts = right
    if contacts != other_contacts:
        return 0.0
    if contacts and all(value.isdigit() for value in contacts):
        return 1.0
    return 2 * len(words & other_words) / max(1, len(words) + len(other_words))
