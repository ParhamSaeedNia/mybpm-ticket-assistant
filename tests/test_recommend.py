import unittest
from unittest.mock import patch

import numpy as np

from app.evidence import grounded, reusable_guidance, supported_details
from app.index import TicketIndex
from app.recommend import CLARIFY, recommend


def ticket(number, question, reply):
    return {"id": number, "subject": "درگاه", "customer_text": question, "expert_text": reply}


class RecommendationTests(unittest.TestCase):
    def test_delivery_channel_can_be_reused_without_the_old_account_status(self):
        reply = "اطلاعات لازم به آدرس ایمیل شما ارسال شده است در ضمن پایانه شما مشکل مالیاتی دارد."
        guidance = reusable_guidance(reply)
        self.assertIn("ایمیل", guidance)
        self.assertNotIn("مالیاتی", guidance)
        self.assertNotIn("ارسال شده", guidance)
        self.assertEqual(reusable_guidance("درخواست شما به کارشناس ارجاع گردیده است."), "")
        self.assertFalse(grounded("اطلاعات شما ارسال گردیده است.", set(), set()))

    def test_error_code_cannot_be_reused_as_a_phone_number(self):
        self.assertTrue(grounded("خطای ۴۲۱ مربوط به آی پی است", set(), {"421"}))
        self.assertFalse(grounded("با شماره ۴۲۱ تماس بگیرید", set(), {"421"}))
        self.assertFalse(grounded("خطای ۲۱ مربوط به آی پی است", set(), {"421"}))

    def test_contact_requires_a_majority_of_distinct_cases(self):
        first = ticket(1, "اول", "شماره ۱۲۳۴۵ یا 12345")
        second = ticket(2, "دوم", "شماره 12345")
        third = ticket(3, "سوم", "شماره 54321")
        self.assertEqual(supported_details([first, third]), set())
        self.assertEqual(supported_details([first, second, third]), {"12345"})

    @patch("app.index.embed_query", return_value=np.array([1.0, 0.0]))
    def test_exclusion_on_a_small_index(self, _embed):
        rows = [
            ticket(1, "خطای 421", "نمونه اول"),
            ticket(2, "خطای ۴۲۱ هنگام پرداخت", "نمونه دوم"),
            ticket(3, "خطای 421 هنگام پرداخت", "نمونه تکراری"),
            ticket(4, "خطای 21", "کد متفاوت"),
            ticket(5, "خطای ۴۲۱ در سایت", "مشکل برطرف شد"),
        ]
        index = TicketIndex(rows, np.array([[1.0, 0.0]] + [[0.0, 1.0]] * 4))
        matches = index.search("درگاه", "خطای ٤٢١", exclude_id=1)
        self.assertEqual(len(matches), 2)
        self.assertIn(5, {item["id"] for item in matches})
        self.assertEqual(sum(item["id"] in (2, 3) for item in matches), 1)
        self.assertEqual(index.message_similarity("خطای 421", exclude_id=1), 0.0)

    @patch("app.recommend.generate_reply")
    @patch("app.index.embed_query", return_value=np.array([1.0, 0.0]))
    def test_relevant_question_with_case_update_is_visible_but_not_used_for_drafting(
        self, _embed, generate
    ):
        rows = [
            ticket(1, "از کجا لینگ درگاه پرداختمو بردارم", "اطلاعات ارسال شده است. مشکل مالیاتی دارید."),
            ticket(2, "لینک درگاهم را از کجا بردارم", "ایمیل اولیه را بررسی بفرمایید."),
            ticket(3, "لینک افزونه را میخواهم", "از افزونه مجاز استفاده کنید."),
        ]
        index = TicketIndex(rows, np.array([[0.855, 0.52], [0.832, 0.55], [0.70, 0.71]]))
        generate.return_value = "لطفاً ایمیل اولیه را بررسی بفرمایید."
        with patch("app.recommend.TicketIndex.load", return_value=index):
            result = recommend("لینک درگاه", "من چجوری لینک درگاه پرداختمو پیدا کنم")
        self.assertEqual([item["id"] for item in result["similar_tickets"]], [1, 2])
        prompt = generate.call_args.args[1]
        self.assertIn("ایمیل اولیه", prompt)
        self.assertNotIn("مالیاتی", prompt)
        self.assertNotIn("افزونه", prompt)
        self.assertEqual(result["confidence"], "low")

    @patch("app.recommend.TicketIndex.load")
    @patch("app.recommend.generate_reply")
    def test_conflicting_contacts_and_unsupported_draft(self, generate, load):
        index = load.return_value
        index.message_similarity.return_value = 0.9
        index.search.return_value = [
            dict(ticket(1, "پرسش اول", "با شماره 12345 تماس بگیرید"), score=0.95),
            dict(ticket(2, "پرسش دوم", "با شماره 54321 تماس بگیرید"), score=0.92),
        ]
        generate.return_value = "لطفاً مرحله بروز مشکل را بفرمایید."
        result = recommend("درگاه", "پرداخت انجام نمی‌شود")
        self.assertEqual(result["confidence"], "low")
        self.assertEqual(result["suggested_response"], generate.return_value)
        generate.return_value = "با شماره 12345 تماس بگیرید."
        self.assertEqual(recommend("درگاه", "پرداخت انجام نمی‌شود")["suggested_response"], CLARIFY)
