from __future__ import annotations

import argparse
import re

from app.config import HIGH_SIMILARITY, MEDIUM_SIMILARITY, MESSAGE_MIN_SIMILARITY
from app.index import TicketIndex
from app.ollama_client import generate_reply
from app.textutil import clean_display, is_chitchat

SYSTEM_PROMPT = """شما دستیار یک کارشناس پشتیبانی درگاه پرداخت و کارتخوان هستید.
فقط یک پاسخ پیشنهادی به زبان فارسی بنویسید تا کارشناس آن را بازبینی کند.
پاسخ را فقط از روی نمونه‌های مشابه بنویسید و لحن همان پاسخ‌های کارشناسی را حفظ کنید.
شماره پایانه، شماره تلفن، ایمیل، شبا یا شناسه‌ای را که در نمونه‌ها نیست اختراع نکنید.
درخواست مدرک یا اسکرین‌شات را هم فقط وقتی بنویسید که در نمونه‌ها آمده باشد.
اگر نمونه‌ها راه‌حل یکسانی ندارند، فقط بخش مشترک را بنویسید.
فقط متن پاسخ را بنویسید، بدون عنوان و بدون نقل نمونه‌ها."""

NO_HISTORY = (
    "نمونه مشابهی در سوابق پیدا نشد. "
    "لطفاً این تیکت را دستی بررسی کنید و در صورت نیاز شماره پایانه یا شماره درخواست را از مشتری بپرسید."
)

OFF_TOPIC = "متن مشتری شبیه درخواست‌های پشتیبانی قبلی نیست. برای این پیام پاسخی پیشنهاد نمی‌شود."

_FENCE = re.compile(r"^```(?:\w+)?\s*|\s*```$")


def recommend(
    subject: str,
    customer_message: str,
    exclude_id: int | None = None,
) -> dict:
    subject = clean_display(subject)
    customer_message = clean_display(customer_message)
    if not customer_message:
        raise ValueError("customer message is empty")
    index = TicketIndex.load()
    if is_chitchat(customer_message) or index.message_similarity(customer_message) < MESSAGE_MIN_SIMILARITY:
        return {
            "suggested_response": OFF_TOPIC,
            "confidence": "low",
            "similar_tickets": [],
        }
    similar = index.search(subject, customer_message, exclude_id=exclude_id)
    confidence = _confidence(similar)
    if not similar:
        draft = NO_HISTORY
    else:
        draft = _clean_model_reply(
            generate_reply(SYSTEM_PROMPT, _user_prompt(subject, customer_message, similar, confidence))
        )
    return {
        "suggested_response": draft,
        "confidence": confidence,
        "similar_tickets": similar,
    }


def _confidence(similar: list[dict]) -> str:
    if not similar:
        return "low"
    best = max(item["score"] for item in similar)
    if best >= HIGH_SIMILARITY:
        return "high"
    if best >= MEDIUM_SIMILARITY:
        return "medium"
    return "low"


def _user_prompt(subject: str, customer_message: str, similar: list[dict], confidence: str) -> str:
    caution = ""
    if confidence == "low":
        caution = "تطبیق با سوابق ضعیف است. پاسخ محافظه‌کارانه بده و چیزی را قطعی نگو.\n\n"
    samples = []
    for number, item in enumerate(similar, start=1):
        samples.append(
            f"نمونه {number} (شباهت {item['score']:.2f})\n"
            f"موضوع: {item['subject']}\n"
            f"مشتری: {item['customer_text']}\n"
            f"پاسخ کارشناس: {item['expert_text']}"
        )
    return (
        f"{caution}تیکت جدید\n"
        f"موضوع: {subject or '—'}\n"
        f"متن مشتری:\n{customer_message}\n\n"
        f"نمونه‌های مشابه:\n\n" + "\n\n".join(samples)
    )


def _clean_model_reply(text: str) -> str:
    return _FENCE.sub("", text.strip()).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Suggest an expert reply for a new ticket.")
    parser.add_argument("subject_pos", nargs="?", help="Ticket subject")
    parser.add_argument("message_pos", nargs="?", help="Customer message")
    parser.add_argument("--subject", dest="subject_opt")
    parser.add_argument("--message", dest="message_opt")
    args = parser.parse_args()
    subject = args.subject_opt if args.subject_opt is not None else (args.subject_pos or "")
    message = args.message_opt if args.message_opt is not None else args.message_pos
    if not message:
        parser.error("pass the customer message as an argument or with --message")
    result = recommend(subject, message)
    print(result["suggested_response"])
    print(f"\nconfidence: {result['confidence']}")
    print("\nsimilar tickets:")
    for item in result["similar_tickets"]:
        print(f"- #{item['id']} ({item['score']:.2f}) {item['subject']}")
        print(f"  expert: {item['expert_text']}")


if __name__ == "__main__":
    main()
