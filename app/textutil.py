from __future__ import annotations

import re

_MARKER_SPLIT = re.compile(r"\|\s*(?=CUSTOMER_TICKET:|EXPERT_RESPONSE:)")
_NON_WORD = re.compile(r"[^\w\s]", re.UNICODE)
_WHITESPACE = re.compile(r"\s+")
_LETTERS = re.compile(r"[^\W\d_]", re.UNICODE)
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_ERROR_CODE = re.compile(
    r"(?:خطای?|ارور|error|code)\s*(?:کد|شماره|با کد)?\s*[:#-]?\s*(\d{2,4})(?!\d)",
    re.I,
)

STOPWORDS = {
    "و",
    "در",
    "به",
    "از",
    "را",
    "که",
    "این",
    "با",
    "برای",
    "آن",
    "یا",
    "تا",
    "روی",
    "است",
    "هست",
    "یک",
    "هم",
    "لطفا",
    "لطفاً",
    "سلام",
    "احترام",
    "باسلام",
}

SPAM_TOKENS = {"تست", "test", "testing", "fortest", "آزمایشی"}

_CHITCHAT_TOKENS = {
    "hello",
    "hi",
    "hey",
    "درود",
    "ممنون",
    "مرسی",
    "تشکر",
    "سپاس",
    "خوبی",
    "خوبید",
    "چطوری",
    "چطورید",
    "کی",
    "هستی",
    "هستید",
    "کیه",
    "کیستی",
    "تو",
    "شما",
    "who",
    "are",
    "you",
}


def clean_display(text: str | None) -> str:
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\ufeff", "").replace("\u200b", "")
    return text.strip().strip("|").strip()


def fold_persian(text: str) -> str:
    """Make Arabic and Persian spellings of the same word match."""
    return (
        text.replace("\u200c", "")
        .replace("\u200d", "")
        .replace("ي", "ی")
        .replace("ك", "ک")
        .replace("ى", "ی")
        .replace("ة", "ه")
    )


def fold_digits(text: str) -> str:
    return text.translate(_DIGITS)


def normalize(text: str | None) -> str:
    text = fold_digits(fold_persian(clean_display(text))).lower()
    text = _NON_WORD.sub(" ", text)
    return _WHITESPACE.sub(" ", text).strip()


def error_codes(text: str) -> set[str]:
    return set(_ERROR_CODE.findall(fold_digits(fold_persian(text))))


def without_error_codes(text: str) -> str:
    return _ERROR_CODE.sub("", fold_digits(fold_persian(text)))


def tokenize(text: str | None) -> list[str]:
    return [
        token
        for token in normalize(text).split()
        if len(token) > 1 and token not in STOPWORDS
    ]


def embed_document(subject: str, customer: str) -> str:
    subject = fold_persian(clean_display(subject))
    customer = fold_persian(clean_display(customer))
    if subject and customer:
        return f"{subject}\n{customer}"
    return subject or customer


def parse_description(description: str | None) -> tuple[str, str]:
    customers: list[str] = []
    experts: list[str] = []
    for part in _MARKER_SPLIT.split(description or ""):
        part = part.strip().strip("|").strip()
        if part.startswith("CUSTOMER_TICKET:"):
            customers.append(clean_display(part[len("CUSTOMER_TICKET:") :]))
        elif part.startswith("EXPERT_RESPONSE:"):
            experts.append(clean_display(part[len("EXPERT_RESPONSE:") :]))
    return _join_unique(customers), _join_unique(experts)


def is_chitchat(message: str) -> bool:
    """True when the message is only a greeting or a question about the assistant."""
    tokens = tokenize(message)
    if not tokens:
        return True
    return all(token in _CHITCHAT_TOKENS for token in tokens)


def exclusion_reason(subject: str, customer: str, expert: str) -> str | None:
    if not customer or not expert:
        return "empty"
    if _is_garbage_reply(expert):
        return "garbage_reply"
    if _is_test_spam(subject, customer):
        return "test_spam"
    return None


def _join_unique(parts: list[str]) -> str:
    seen: set[str] = set()
    ordered: list[str] = []
    for part in parts:
        key = _WHITESPACE.sub("", part)
        if part and key not in seen:
            seen.add(key)
            ordered.append(part)
    return "\n".join(ordered)


def _is_garbage_reply(text: str) -> bool:
    letters = "".join(_LETTERS.findall(fold_persian(text).lower()))
    if len(letters) < 8:
        return True
    if len(set(letters)) <= 2:
        return True
    most_common = max(set(letters), key=letters.count)
    return letters.count(most_common) / len(letters) >= 0.6


def _is_test_spam(subject: str, customer: str) -> bool:
    customer_tokens = tokenize(customer)
    if customer_tokens and all(token in SPAM_TOKENS for token in customer_tokens):
        return True
    tokens = tokenize(subject) + customer_tokens
    if not tokens:
        return True
    spam = sum(1 for token in tokens if token in SPAM_TOKENS)
    return spam >= 1 and spam / len(tokens) >= 0.5 and len(tokens) <= 8
