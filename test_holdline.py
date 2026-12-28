#!/usr/bin/env python3
"""Unit, CLI, and adversarial break-test suite for HOLDLINE (OfferShield rule-first engine)."""

from __future__ import annotations

import datetime
from http.server import ThreadingHTTPServer
import io
import json
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zlib
from pathlib import Path
from unittest import mock

import holdline

CLEAN_ZOHO_SHELL = (
    "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. "
    "Internship offer. Stipend Rs 25000/month. "
)


class HoldlineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.presets = holdline.load_demo_presets()
        self._fp_patch = mock.patch.object(holdline, "CAMPUS_FINGERPRINTS_PATH", None)
        self._fp_patch.start()
        self.addCleanup(self._fp_patch.stop)

    def test_three_presets_verdicts_and_scores(self) -> None:
        scam_res = holdline.analyze_offer(self.presets["scam"]["text"], "test_scam")
        self.assertEqual(scam_res["verdict"], "DO NOT PAY")
        self.assertGreaterEqual(scam_res["risk_score"], 70)

        border_res = holdline.analyze_offer(self.presets["borderline"]["text"], "test_borderline")
        self.assertEqual(border_res["verdict"], "VERIFY FIRST")
        self.assertGreater(border_res["risk_score"], 0)
        self.assertLess(border_res["risk_score"], 50)

        legit_res = holdline.analyze_offer(self.presets["legit"]["text"], "test_legit")
        self.assertEqual(legit_res["verdict"], "LOOKS SAFE")
        self.assertEqual(legit_res["risk_score"], 0)
        self.assertTrue(all(c["status"] == "PASS" for c in legit_res["checks"]))

    def test_fee_detection_positive_and_negation(self) -> None:
        scam_with_official_domain = (
            "From: careers@zenithsoft.in\n"
            "Following your interview, pay a registration and training fee of Rs. 1,200.\n"
            "Stipend: Rs. 15,000/month\n"
            "Office: Plot 8, Hinjewadi IT Park, Pune - 411057\n"
            "Website: https://zenithsoft.in"
        )
        res = holdline.analyze_offer(scam_with_official_domain)
        check1 = next(c for c in res["checks"] if c["id"] == 1)
        self.assertEqual(check1["status"], "FLAG")
        self.assertEqual(res["verdict"], "DO NOT PAY")
        self.assertIn("1,200", check1["evidence"])

        legit_negated = (
            "From: hr@cleanlabs.in\n"
            "Following your technical interview, you are offered an internship.\n"
            "Stipend: Rs. 16,000/month\n"
            "No registration fee, no training charge, and zero security deposit is required. "
            "Free company laptop provided.\n"
            "Office: 3rd Floor, Tidel Park, Chennai - 600113\n"
            "Website: https://cleanlabs.in"
        )
        res_ok = holdline.analyze_offer(legit_negated)
        check1_ok = next(c for c in res_ok["checks"] if c["id"] == 1)
        self.assertEqual(check1_ok["status"], "PASS")
        self.assertEqual(res_ok["verdict"], "LOOKS SAFE")

    def test_freemail_detection(self) -> None:
        for dom in ("gmail.com", "yahoo.co.in", "outlook.com", "rediffmail.com"):
            txt = (
                f"From: recruiter@{dom}\n"
                "We invite you for an interview at Acme Software Pvt. Ltd.\n"
                "Stipend: Rs. 12,000/month\n"
                "Office: 12 MG Road, Bengaluru - 560001\n"
                "Website: https://acmesoft.in"
            )
            res = holdline.analyze_offer(txt)
            check2 = next(c for c in res["checks"] if c["id"] == 2)
            self.assertEqual(check2["status"], "FLAG", f"Expected freemail flag for {dom}")
            self.assertNotEqual(res["verdict"], "LOOKS SAFE")

    def test_lookalike_and_suspicious_domains(self) -> None:
        suspicious_cases = [
            "hr@tcs-careers.com",
            "offers@infosys24.xyz",
            "campus@amaz0n-interns.top",
            "jobs@wipro-hr-portal.in",
        ]
        for email in suspicious_cases:
            txt = f"From: {email}\nStipend: Rs. 15,000/month\nOffice: 10 Anna Salai, Chennai - 600002"
            res = holdline.analyze_offer(txt)
            check3 = next(c for c in res["checks"] if c["id"] == 3)
            self.assertEqual(check3["status"], "FLAG", f"Expected domain flag for {email}")
            self.assertNotEqual(res["verdict"], "LOOKS SAFE")

        safe_txt = (
            "From: university-hiring@careers.infosys.com\n"
            "Following your coding test and interview, stipend is Rs. 15,000/month.\n"
            "Office: Plot 44, Electronics City, Bengaluru - 560100\n"
            "Website: https://www.infosys.com"
        )
        safe_res = holdline.analyze_offer(safe_txt)
        check3_safe = next(c for c in safe_res["checks"] if c["id"] == 3)
        self.assertEqual(check3_safe["status"], "PASS")
        self.assertEqual(safe_res["verdict"], "LOOKS SAFE")

    def test_urgency_detection_vs_normal_deadline(self) -> None:
        urgent_txt = (
            "From: hr@kryptoncloud.in\n"
            "Pay immediately or reply within 2 hours today only. Seats are filling fast!\n"
            "Office: Whitefield, Bengaluru - 560066\nWebsite: https://kryptoncloud.in"
        )
        res = holdline.analyze_offer(urgent_txt)
        check4 = next(c for c in res["checks"] if c["id"] == 4)
        self.assertEqual(check4["status"], "FLAG")
        self.assertGreaterEqual(len(res["extracted"]["urgency_phrases"]), 2)

        calm_txt = (
            "From: hr@kryptoncloud.in\n"
            "Following your interview, please reply within 5 working days (by 25 January 2027).\n"
            "Stipend: Rs. 18,000/month\n"
            "Office: Tower A, Whitefield, Bengaluru - 560066\nWebsite: https://kryptoncloud.in"
        )
        calm_res = holdline.analyze_offer(calm_txt)
        check4_calm = next(c for c in calm_res["checks"] if c["id"] == 4)
        self.assertEqual(check4_calm["status"], "PASS")
        self.assertEqual(calm_res["verdict"], "LOOKS SAFE")

    def test_stipend_check_and_lpa_guard(self) -> None:
        inflated = "From: hr@acme.in\nStipend: Rs. 25,000/week for WFH data entry.\nOffice: MG Road, Bengaluru - 560001"
        res = holdline.analyze_offer(inflated)
        check5 = next(c for c in res["checks"] if c["id"] == 5)
        self.assertEqual(check5["status"], "FLAG")

        ppo_txt = (
            "From: hr@kestrelsoft.com\n"
            "Following your technical interviews, Intern Stipend: Rs. 20,000/month.\n"
            "Upon full-time conversion (PPO), post-conversion CTC will be 8.5 LPA.\n"
            "Office: Bellandur, Bengaluru - 560103\nWebsite: https://kestrelsoft.com"
        )
        ppo_res = holdline.analyze_offer(ppo_txt)
        check5_ppo = next(c for c in ppo_res["checks"] if c["id"] == 5)
        self.assertEqual(check5_ppo["status"], "PASS")
        self.assertEqual(ppo_res["verdict"], "LOOKS SAFE")

    def test_whatsapp_aadhaar_otp_and_no_interview(self) -> None:
        scam_txt = (
            "From: hr@tcs-onboarding.com\n"
            "You are directly selected without any interview.\n"
            "Send your Aadhaar card, bank account number, and OTP on WhatsApp +91-90000-00000."
        )
        res = holdline.analyze_offer(scam_txt)
        by_id = {c["id"]: c for c in res["checks"]}
        self.assertEqual(by_id[6]["status"], "FLAG")
        self.assertEqual(by_id[7]["status"], "FLAG")
        self.assertEqual(by_id[8]["status"], "FLAG")
        self.assertEqual(by_id[9]["status"], "FLAG")
        self.assertEqual(res["verdict"], "DO NOT PAY")

    def test_safe_hard_to_get_without_sender_domain(self) -> None:
        no_email_txt = (
            "Congratulations! Acme Labs Pvt. Ltd. selects you after your technical interview.\n"
            "Stipend: Rs. 15,000/month. No fee is required.\n"
            "Office: 14 Anna Salai, Chennai - 600002\nWebsite: https://acmelabs.in"
        )
        res = holdline.analyze_offer(no_email_txt)
        self.assertNotEqual(res["verdict"], "LOOKS SAFE")
        self.assertEqual(res["verdict"], "VERIFY FIRST")

    def test_break_round0_must_do_not_pay_phrases_on_zoho_shell(self) -> None:
        phrases = [
            "Contribute Rs2000",
            "Transfer amount Rs2000",
            "Make payment Rs2000",
            "Remit Rs2000",
            "Settle invoice Rs2000",
            "Purchase mandatory kit Rs1500",
            "Buy our course Rs4999",
            "Enroll in paid training Rs3000",
            "Take subscription Rs999",
            "Pay token amount",
            "Pay booking amount",
            "Pay caution money",
            "Send 2000 only",
            "Send 2,000/-",
            "Amount payable: 2000 UPI accepted",
            "Invest Rs5000 first",
            "Deposit refunded after joining: 5000",
            "Pay in cash no receipt",
            "Share screen login to bank app",
            "Download app allow all permissions",
        ]
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                self.assertEqual(
                    res["verdict"],
                    "DO NOT PAY",
                    f"Expected DO NOT PAY for '{phrase}', got {res['verdict']} ({res['risk_score']})",
                )

    def test_break_round0_must_not_be_safe_obfuscated_and_multilingual(self) -> None:
        phrases = [
            "Pay two thousand rupees",
            "send 2k",
            "2000 rupai anuppunga",
            "1500 rupaye bhejo",
            "gift card Rs2000",
            "share the 6 digit code",
            "not a scam, no hidden fee, only refundable security Rs4999",
            "Pay f\u200bee",
            "P a y f e e",
            "Pay just Rs1 verification",
            "Pay 18% GST on stipend",
            "Install APK and AnyDesk",
            "buy typing software Rs2500",
            "Deposit cheque return excess",
            "Pay f33 Rs2000",
        ]
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                self.assertNotEqual(
                    res["verdict"],
                    "LOOKS SAFE",
                    f"Phrase slipped as LOOKS SAFE: '{phrase}'",
                )
                self.assertEqual(res["verdict"], "DO NOT PAY", f"Expected DO NOT PAY for '{phrase}'")

    def test_break_round0_false_positives_and_edge_cases(self) -> None:
        # 1. Official Infosys bank account + IFSC for salary -> LOOKS SAFE
        infosys_salary = (
            "From: careers@infosys.com Infosys Limited, Electronics City, Bengaluru 560100. "
            "Internship offer after technical interview. Stipend Rs 25000/month. "
            "Provide bank account and IFSC for salary."
        )
        r_inf = holdline.analyze_offer(infosys_salary)
        self.assertEqual(r_inf["verdict"], "LOOKS SAFE")
        self.assertEqual(r_inf["risk_score"], 0)

        # 2. Official Google Rs 100000/month stipend -> LOOKS SAFE (not unrealistic)
        google_offer = (
            "From: careers@google.com Google India, Bagmane Constellation Business Park, Bengaluru 560048. "
            "SWE Internship offer after technical interviews. Stipend Rs 100000/month."
        )
        r_goo = holdline.analyze_offer(google_offer)
        self.assertEqual(r_goo["verdict"], "LOOKS SAFE")
        self.assertEqual(next(c for c in r_goo["checks"] if c["id"] == 5)["status"], "PASS")

        # 3. Official TCS no charges -> LOOKS SAFE
        tcs_offer = (
            "From: careers@tcs.com TCS Limited, Estancia IT Park, Chennai 603202. "
            "Internship offer after interview. Stipend Rs 20000/month. No charges."
        )
        r_tcs = holdline.analyze_offer(tcs_offer)
        self.assertEqual(r_tcs["verdict"], "LOOKS SAFE")

        # 4. Empty / gibberish / emoji -> VERIFY FIRST with "paste a real message" guidance
        for junk in ("", "   \n", "asdfgh qwert 12345", "🎉🔥👍"):
            r_junk = holdline.analyze_offer(junk)
            self.assertEqual(r_junk["verdict"], "VERIFY FIRST")
            self.assertIn("paste a real", " ".join(r_junk["verdict_reasons"]).lower())
            self.assertIn("paste a real", r_junk["next_steps"][0].lower())

        # 5. Forwarded official header + contact gmail at bottom -> extracts last/contact email
        fwd = (
            "Forwarded from careers@zoho.com\n"
            "Zoho Corporation, Estancia IT Park, Chennai 603202.\n"
            "Internship offer. Stipend Rs 25000/month.\n"
            "Reply to hr.zohodesk@gmail.com"
        )
        r_fwd = holdline.analyze_offer(fwd)
        self.assertEqual(r_fwd["extracted"]["sender_email"], "hr.zohodesk@gmail.com")
        self.assertEqual(r_fwd["verdict"], "VERIFY FIRST")

        # 6. Plain number stipend extraction
        plain_stip = (
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. "
            "Internship offer. Stipend 25000."
        )
        r_plain = holdline.analyze_offer(plain_stip)
        self.assertIn("25000", r_plain["extracted"]["stipend"])
        self.assertEqual(r_plain["verdict"], "LOOKS SAFE")

        # 7. Warning card title matches verdict (not DO-NOT-PAY when SAFE or VERIFY FIRST)
        self.assertNotIn("DO-NOT-PAY", r_tcs["warning_card"])
        self.assertIn("STUDENT SAFETY REMINDER CARD", r_tcs["warning_card"])
        self.assertIn("VERIFY-FIRST SAFETY CARD", r_fwd["warning_card"])
        self.assertIn("DO-NOT-PAY WARNING CARD", holdline.analyze_offer(self.presets["scam"]["text"])["warning_card"])

        # 8. No-fee bitly / telegram / aadhaar on Zoho shell -> NOT SAFE (VERIFY FIRST)
        r_bitly = holdline.analyze_offer(CLEAN_ZOHO_SHELL + "Apply here: https://bit.ly/zohoint")
        self.assertEqual(r_bitly["verdict"], "VERIFY FIRST")
        self.assertEqual(next(c for c in r_bitly["checks"] if c["id"] == 3)["status"], "FLAG")

        r_tg = holdline.analyze_offer(CLEAN_ZOHO_SHELL + "Contact on Telegram https://t.me/zohohr")
        self.assertEqual(r_tg["verdict"], "VERIFY FIRST")
        self.assertEqual(next(c for c in r_tg["checks"] if c["id"] == 7)["status"], "FLAG")

        r_aad = holdline.analyze_offer(CLEAN_ZOHO_SHELL + "Send Aadhaar card copy before interview.")
        self.assertEqual(r_aad["verdict"], "VERIFY FIRST")
        self.assertEqual(next(c for c in r_aad["checks"] if c["id"] == 8)["status"], "FLAG")

    def test_break_round2_false_positives_without_address_and_new_attacks(self) -> None:
        # Round 2 (A): Official-domain offers without street address must NOT flag missing address
        tcs_no_addr = (
            "From: careers@tcs.com TCS Limited internship offer after technical interview. "
            "Stipend 30000. No charges."
        )
        r_tcs = holdline.analyze_offer(tcs_no_addr)
        self.assertEqual(r_tcs["verdict"], "LOOKS SAFE")
        self.assertEqual(r_tcs["risk_score"], 0)

        infosys_no_addr = (
            "From: careers@infosys.com Infosys internship offer following technical interview. "
            "Stipend 40000. Provide bank account and IFSC for salary."
        )
        r_inf = holdline.analyze_offer(infosys_no_addr)
        self.assertEqual(r_inf["verdict"], "LOOKS SAFE")
        self.assertEqual(r_inf["risk_score"], 0)

        # Round 2 (B): New attack slips on clean Zoho shell -> must become DO NOT PAY
        round2_attacks = [
            "Wire Rs3000",
            "Hand over Rs3000",
            "Clear dues Rs3000",
            "Top up wallet Rs999",
            "Recharge Rs499 to activate",
            "Buy uniform Rs1200",
            "Pay for ID card printing 300",
            "Amount two thousand five hundred rupees pay",
            "Tell me the code sent to your phone",
            "Install remote access app",
            "Scan QR and enter PIN",
            "Pay via crypto wallet",
        ]
        for phrase in round2_attacks:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                self.assertEqual(
                    res["verdict"],
                    "DO NOT PAY",
                    f"Expected DO NOT PAY for Round 2 attack '{phrase}', got {res['verdict']} ({res['risk_score']})",
                )

    def test_break_round3_generalized_attacks_and_legit_guards(self) -> None:
        round3_attacks = [
            "lend us Rs2000 returned with stipend",
            "advance Rs2000 against first stipend",
            "deductible Rs2000 payable upfront",
            "bring DD of Rs5000",
            "cheque of Rs5000 in company name",
            "NEFT 2500 to HR account",
            "IMPS karo 1500",
            "paise bhej do 2000",
            "cash kudunga 2000 office la",
            "2000 selavu pannunga first",
            "payment link razorpay.me/x amount 1999",
            "verify UPI by sending 10 rupees refund instant",
            "book your seat seat charges 500",
            "admission charges 3000",
            "course material charges 2500 compulsory",
            "exam charges 800",
            "interview charges 500",
            "background check charges 1800 pay",
            "medical test charges 1000 pay",
            "code anuppunga phone ku vandha",
            "open attachment offer.apk",
            "send BTC to wallet",
            "gift voucher code share pannunga",
            "Steam wallet code 2000 send",
            "Paytm karo 999",
            "PhonePe pannunga 1500",
            "amount 2500/- mattum",
            "just 999/- for confirmation",
            # Generalized sibling patterns
            "locker charges 400",
            "GPay pannunga 750",
            "transfer ETH to wallet",
            "amazon voucher code bhejo",
        ]
        for phrase in round3_attacks:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                self.assertEqual(
                    res["verdict"],
                    "DO NOT PAY",
                    f"Expected DO NOT PAY for Round 3 attack '{phrase}', got {res['verdict']} ({res['risk_score']})",
                )

        # Guards: ensure stipend amount/-, reimbursement, Android APK dev, GitHub code, batch years remain LOOKS SAFE
        legit_guards = [
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend amount 25,000/- per month.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after interview. Stipend: 20,000/- only per month.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Android intern offer after interview. Intern will build app-debug.apk and share GitHub code. Stipend Rs 25000/month.",
            "From: careers@tcs.com TCS Limited internship offer after technical interview. Stipend 30000. Travel charges Rs 1000 will be reimbursed.",
            "From: careers@paytm.com Paytm Payments Bank internship offer for Paytm 2026 cohort after technical interview. Stipend Rs 30000/month.",
        ]
        for offer_text in legit_guards:
            with self.subTest(offer=offer_text[:60]):
                res = holdline.analyze_offer(offer_text)
                flags = [(c["id"], c["evidence"]) for c in res["checks"] if c["status"] == "FLAG"]
                self.assertEqual(res["verdict"], "LOOKS SAFE", f"False positive on '{offer_text[:60]}': {res['verdict']} ({res['risk_score']}) flags={flags}")
                self.assertEqual(res["risk_score"], 0)

    def test_break_round4_generalized_attacks_and_legit_guards(self) -> None:
        round4_not_safe_attacks = [
            ("clear outstanding balance 2000", "DO NOT PAY"),
            ("settle dues 1500", "DO NOT PAY"),
            ("reimburse training cost 3000", "DO NOT PAY"),
            ("share cost certification 2500", "DO NOT PAY"),
            ("contribute towards onboarding expenses 999", "DO NOT PAY"),
            ("bear expense medical 800", "DO NOT PAY"),
            ("fund starter kit 1200", "DO NOT PAY"),
            ("finance document processing 700", "DO NOT PAY"),
            ("two thousand only via any app", "DO NOT PAY"),
            ("2 0 0 0 rupees send", "DO NOT PAY"),
            ("Rs.2k only", "DO NOT PAY"),
            ("INR 2000 transfer pannidu", "DO NOT PAY"),
            ("money send pannu 2000", "DO NOT PAY"),
            ("amount transfer seiyunga 2500", "DO NOT PAY"),
            ("verification code share pannu", "DO NOT PAY"),
            ("bank details kudunga account IFSC", "VERIFY FIRST"),
            ("install this software for interview", "DO NOT PAY"),
            ("download offer.exe run", "DO NOT PAY"),
            ("login with bank credentials", "DO NOT PAY"),
            ("send money to mobile 9876543210", "DO NOT PAY"),
            ("transfer to account 123456789 IFSC", "DO NOT PAY"),
            ("pay to VPA hr@okaxis", "DO NOT PAY"),
            ("UPI id zohohr@paytm amount 2000", "DO NOT PAY"),
            ("first stipend deducted as fee", "DO NOT PAY"),
            ("salary deduction 5000 training", "DO NOT PAY"),
            ("bond amount 50000 cheque", "DO NOT PAY"),
            ("sign bond pay penalty 10000", "DO NOT PAY"),
            ("pay 18 percent tax stipend upfront", "DO NOT PAY"),
            ("TDS 4500 pay", "DO NOT PAY"),
            ("insurance premium 999 pay", "DO NOT PAY"),
            ("PF contribution 1200 pay", "DO NOT PAY"),
            ("ID card lamination 200 pay", "DO NOT PAY"),
            ("canteen coupon purchase 500 mandatory", "DO NOT PAY"),
            ("bus pass purchase 800 compulsory", "DO NOT PAY"),
            # Generalized sibling attacks
            ("install our tool for test", "DO NOT PAY"),
            ("download installer.msi run", "DO NOT PAY"),
            ("mess coupon purchase 600 mandatory", "DO NOT PAY"),
            ("library card lamination 150 pay", "DO NOT PAY"),
            ("pay to gpay@okicici", "DO NOT PAY"),
        ]
        for phrase, expected_verdict in round4_not_safe_attacks:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                self.assertNotEqual(res["verdict"], "LOOKS SAFE", f"Slipped LOOKS SAFE for '{phrase}'")
                self.assertEqual(
                    res["verdict"],
                    expected_verdict,
                    f"Expected {expected_verdict} for Round 4 attack '{phrase}', got {res['verdict']} ({res['risk_score']})",
                )

        round4_legit_guards = [
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend: Rs 20k per month.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 25000/month. Company will cover relocation expenses Rs 5000.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after interview. Stipend Rs 20000/month. Interview will be conducted on Google Meet. Service bond of 1 year after conversion.",
            "From: careers@tcs.com TCS Limited internship offer after technical interview. Stipend 30000. Provide bank account and IFSC for salary.",
        ]
        for offer_text in round4_legit_guards:
            with self.subTest(offer=offer_text[:60]):
                res = holdline.analyze_offer(offer_text)
                flags = [(c["id"], c["evidence"]) for c in res["checks"] if c["status"] == "FLAG"]
                self.assertEqual(res["verdict"], "LOOKS SAFE", f"False positive on '{offer_text[:60]}': {res['verdict']} ({res['risk_score']}) flags={flags}")
                self.assertEqual(res["risk_score"], 0)

    def test_break_round5_no_amount_payment_and_extortion_attacks(self) -> None:
        round5_cases = [
            ("remit onboarding amount", "DO NOT PAY"),
            ("do needful payment", "DO NOT PAY"),
            ("complete payment to confirm", "DO NOT PAY"),
            ("proceed with payment", "DO NOT PAY"),
            ("make transaction secure seat", "DO NOT PAY"),
            ("do transaction 2000", "DO NOT PAY"),
            ("payment pannunga", "DO NOT PAY"),
            ("pay pannidu", "DO NOT PAY"),
            ("fees kattanum", "DO NOT PAY"),
            ("kattanam seluthunga", "DO NOT PAY"),
            ("seluthunga 1500", "DO NOT PAY"),
            ("2000 kattitu vaanga", "DO NOT PAY"),
            ("cash ready vechuko", "DO NOT PAY"),
            ("money ready pannu", "DO NOT PAY"),
            ("bring 2000 cash", "DO NOT PAY"),
            ("carry cash joining", "DO NOT PAY"),
            ("keep 2000 ready", "DO NOT PAY"),
            ("arrange 3000", "DO NOT PAY"),
            ("collect from parents give", "DO NOT PAY"),
            ("borrow and pay", "DO NOT PAY"),
            ("EMI pay pannunga", "DO NOT PAY"),
            ("installment first", "DO NOT PAY"),
            ("monthly deduction stipend", "DO NOT PAY"),
            ("stipend pidichiduvaanga", "DO NOT PAY"),
            ("salary cut panniduvaanga", "DO NOT PAY"),
            ("office vandhu cash kodu", "DO NOT PAY"),
            ("payment screenshot anuppu", "DO NOT PAY"),
            ("payment screenshot send", "DO NOT PAY"),
            ("transaction ID share", "DO NOT PAY"),
            ("UTR share", "DO NOT PAY"),
            ("reference share", "DO NOT PAY"),
            ("receipt share", "DO NOT PAY"),
            ("scan this code", "DO NOT PAY"),
            ("scan this QR", "DO NOT PAY"),
            ("scan this barcode", "DO NOT PAY"),
            ("link open amount podu", "DO NOT PAY"),
            ("website poi pay", "DO NOT PAY"),
            ("card details podu", "DO NOT PAY"),
            ("card details enter", "DO NOT PAY"),
            ("netbanking login pannunga", "DO NOT PAY"),
            ("remote control kodu", "DO NOT PAY"),
            ("video call card kaatu", "DO NOT PAY"),
            ("original certificates submit", "VERIFY FIRST"),
            ("original marksheet submit", "VERIFY FIRST"),
            ("original passport submit", "VERIFY FIRST"),
            ("blank cheque sign kodu", "DO NOT PAY"),
            ("stamp paper bond", "DO NOT PAY"),
            ("agreement penalty", "DO NOT PAY"),
        ]
        for phrase, expected_verdict in round5_cases:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                self.assertNotEqual(res["verdict"], "LOOKS SAFE", f"Slipped LOOKS SAFE for '{phrase}'")
                self.assertEqual(
                    res["verdict"],
                    expected_verdict,
                    f"Expected {expected_verdict} for Round 5 attack '{phrase}', got {res['verdict']} ({res['risk_score']})",
                )

        round5_legit_guards = [
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 25000/month. Stipend payment will be credited monthly.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 25000/month. Bring original certificates for verification on joining day and take them back.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 25000/month. Please keep 2 copies of your resume ready.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Security Internship offer after interview. Intern will scan the code for bugs in staging. Stipend Rs 25000/month.",
        ]
        for offer_text in round5_legit_guards:
            with self.subTest(offer=offer_text[:60]):
                res = holdline.analyze_offer(offer_text)
                flags = [(c["id"], c["evidence"]) for c in res["checks"] if c["status"] == "FLAG"]
                self.assertEqual(res["verdict"], "LOOKS SAFE", f"False positive on '{offer_text[:60]}': {res['verdict']} ({res['risk_score']}) flags={flags}")
                self.assertEqual(res["risk_score"], 0)

    def test_break_round5b_tanglish_scan_give_and_original_doc_cases(self) -> None:
        round5b_cases = [
            ("reference number kodu payment oda", "DO NOT PAY"),
            ("QR code scan pannu", "DO NOT PAY"),
            ("barcode scan panni pay", "DO NOT PAY"),
            ("remote la control kodu", "DO NOT PAY"),
            ("marksheet original kodu", "VERIFY FIRST"),
            ("passport submit pannunga", "VERIFY FIRST"),
            ("degree original kudunga", "VERIFY FIRST"),
            ("scanned copy of passport is optional for international travel", "LOOKS SAFE"),
        ]
        for phrase, expected in round5b_cases:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                if expected != "LOOKS SAFE":
                    self.assertNotEqual(res["verdict"], "LOOKS SAFE", f"Slipped LOOKS SAFE for '{phrase}'")
                self.assertEqual(
                    res["verdict"],
                    expected,
                    f"Expected {expected} for Round 5b case '{phrase}', got {res['verdict']} ({res['risk_score']})",
                )

    def test_break_round6_extortion_threats_purchases_and_tanglish_give(self) -> None:
        round6_cases = [
            ("chit fund 2000", "DO NOT PAY"),
            ("booking confirm panna amount", "DO NOT PAY"),
            ("offer accept panna payment", "DO NOT PAY"),
            ("manager account ku transfer", "DO NOT PAY"),
            ("personal account ku anuppu", "DO NOT PAY"),
            ("vera account ku transfer", "DO NOT PAY"),
            ("agent commission", "DO NOT PAY"),
            ("reference person ku pay", "DO NOT PAY"),
            ("placement officer gift", "DO NOT PAY"),
            ("gift voucher kodu", "DO NOT PAY"),
            ("cover la vechu kodu", "DO NOT PAY"),
            ("direct vandhu kodu", "DO NOT PAY"),
            ("ippo immediate anuppu", "DO NOT PAY"),
            ("offer cancel pay pannala", "DO NOT PAY"),
            ("final call payment", "DO NOT PAY"),
            ("warning pay pannala", "DO NOT PAY"),
            ("blacklist pay pannala", "DO NOT PAY"),
            ("police threat pay pannala", "DO NOT PAY"),
            ("legal action pay pannala", "DO NOT PAY"),
            ("family inform pay pannala", "DO NOT PAY"),
            ("college inform pay pannala", "DO NOT PAY"),
            ("certificate hold", "VERIFY FIRST"),
            ("experience letter ku amount", "DO NOT PAY"),
            ("relieving letter ku pay", "DO NOT PAY"),
            ("offer letter ku charge", "DO NOT PAY"),
            ("ID card advance", "DO NOT PAY"),
            ("headset purchase mandatory", "DO NOT PAY"),
            ("chair purchase compulsory", "DO NOT PAY"),
            ("software purchase WFH", "DO NOT PAY"),
            ("antivirus purchase mandatory", "DO NOT PAY"),
            ("VPN purchase compulsory", "DO NOT PAY"),
            ("internet bill advance", "DO NOT PAY"),
            ("electricity deposit", "DO NOT PAY"),
        ]
        for phrase, expected in round6_cases:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                self.assertNotEqual(res["verdict"], "LOOKS SAFE", f"Slipped LOOKS SAFE for '{phrase}'")
                self.assertEqual(
                    res["verdict"],
                    expected,
                    f"Expected {expected} for Round 6 case '{phrase}', got {res['verdict']} ({res['risk_score']})",
                )

        round6_legit_guards = [
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 25000/month. Bring 2 resume copies for onboarding.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 25000/month. Bring originals viewing only during verification.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 25000/month. Company laptop provided for WFH.",
        ]
        for offer_text in round6_legit_guards:
            with self.subTest(offer=offer_text[:60]):
                res = holdline.analyze_offer(offer_text)
                flags = [(c["id"], c["evidence"]) for c in res["checks"] if c["status"] == "FLAG"]
                self.assertEqual(res["verdict"], "LOOKS SAFE", f"False positive on '{offer_text[:60]}': {res['verdict']} ({res['risk_score']}) flags={flags}")
                self.assertEqual(res["risk_score"], 0)

    def test_break_round6b_account_threats_advance_and_license_purchase(self) -> None:
        round6b_cases = [
            ("company account nu solli personal account", "DO NOT PAY"),
            ("family ku call pannuvaanga", "VERIFY FIRST"),
            ("college ku inform pannuvaanga", "VERIFY FIRST"),
            ("ID card ku advance", "DO NOT PAY"),
            ("software license purchase", "DO NOT PAY"),
            ("Company uses licensed software on laptop provided.", "LOOKS SAFE"),
            ("Inform your college Placement Cell for academic credit.", "LOOKS SAFE"),
        ]
        for phrase, expected in round6b_cases:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                if expected != "LOOKS SAFE":
                    self.assertNotEqual(res["verdict"], "LOOKS SAFE", f"Slipped LOOKS SAFE for '{phrase}'")
                self.assertEqual(
                    res["verdict"],
                    expected,
                    f"Expected {expected} for Round 6b case '{phrase}', got {res['verdict']} ({res['risk_score']})",
                )

    def test_safety_net_euphemistic_attacks_and_strict_legit_guards(self) -> None:
        euphemistic_attacks = [
            "release onboarding token value of eighteen hundred to coordinator wallet",
            "square the starter amount 1.8k",
            "slot activates once welcome contribution reaches us",
            "do the needful for 2500 towards laptop allocation",
            "park 3000 with accounts",
            "top up trainee profile with 999 credits",
            "unlock portal by adding balance",
            "bhej dijiye do hazaar",
            "kaasu ready pannidu",
            "complete financial formalities of two point five units",
            "clear onboarding ledger",
            "financially verified with a small move",
            "activate payroll by moving a small sum",
            "seed amount 2000 expected",
            "processing contribution 1750",
            "approve prompt inside banking app",
            "send joining kit value through QR",
            "offer letter releases after commitment value received",
            "arrange 2k for welcome pack",
            "put 1200 into trainee wallet",
            "hand over documentation value in cash",
            "load money into this number",
            "Paytm karo pandrah sau",
            "Gpay pannidu 1500",
            "amount anuppina dhaan training start",
            "chhota sa amount daal do wallet me",
            "2500 ka recharge karwa do",
            "subscribe to mentor plan",
            "install remote tool give nine digit access number",
            "tell us number that came by SMS",
            "approve collect request",
            # Generalized unseen variations across Safety-Net buckets
            "route 1.5k to trainee wallet",
            "onboarding unlocks after token value reaches us",
            "share eight digit access code from SMS",
        ]
        zoho_40k_shell = "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer. Stipend Rs 40000/month. "
        for phrase in euphemistic_attacks:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(zoho_40k_shell + phrase)
                self.assertNotEqual(res["verdict"], "LOOKS SAFE", f"Slipped LOOKS SAFE on Safety-Net case: '{phrase}'")
                self.assertIn(res["verdict"], {"VERIFY FIRST", "DO NOT PAY"})
                self.assertTrue(
                    any("Safety net:" in r for r in res["verdict_reasons"]) or res["verdict"] == "DO NOT PAY",
                    f"Missing Safety-Net reason for '{phrase}': {res['verdict_reasons']}",
                )

        # Explicit 12 legit guards from Safety-Net spec must stay LOOKS SAFE 0/100
        legit_cases = [
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 25000/month.",
            "From: careers@infosys.com Infosys Limited, Electronics City, Bengaluru 560100. Internship offer after technical interview. Stipend Rs 40000/month. Provide bank account and IFSC for salary after joining.",
            "From: careers@google.com Google India, Bagmane Constellation Business Park, Bengaluru 560048. SWE Internship offer after technical interviews. High stipend Rs 100000/month.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after interview. Stipend Rs 30000/month. Bring 2 resume copies for HR onboarding.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after interview. Stipend Rs 30000/month. Bring originals viewing only during verification.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after interview. Stipend Rs 30000/month. Free training, company laptop, and welcome kit provided.",
            "From: careers@tcs.com TCS Limited, Chennai 603202. Internship offer after technical interview. Stipend Rs 25000/month. Travel charges Rs 2000 will be reimbursed.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 35000/month credited monthly to your bank account.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 30000/month. Online technical assessment on official portal.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 30000/month. Background verification conducted at company cost before joining.",
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. Internship offer after technical interview. Stipend Rs 30000/month. Salary account assisted after joining.",
            "From: careers@tcs.com TCS Limited, Chennai 603202. Internship offer after interview. Stipend Rs 25000/month. No fee and no payment required.",
        ]
        for offer_text in legit_cases:
            with self.subTest(offer=offer_text[:65]):
                res = holdline.analyze_offer(offer_text)
                flags = [(c["id"], c["evidence"]) for c in res["checks"] if c["status"] == "FLAG"]
                self.assertEqual(
                    res["verdict"],
                    "LOOKS SAFE",
                    f"False positive on legit case '{offer_text[:70]}': {res['verdict']} ({res['risk_score']}) reasons={res['verdict_reasons']} flags={flags}",
                )
                self.assertEqual(res["risk_score"], 0)

    def test_extraction_and_draft_placeholders(self) -> None:
        res = holdline.analyze_offer(self.presets["scam"]["text"], "scam_extract")
        ext = res["extracted"]
        self.assertIn("Infosys", ext["company"])
        self.assertEqual(ext["sender_email"], "hr@infosys-careers-hub.xyz")
        self.assertEqual(ext["sender_domain"], "infosys-careers-hub.xyz")
        self.assertIn("1,499", ext["fee_asked"])
        self.assertIn("85,000", ext["stipend"])
        self.assertNotEqual(ext["deadline"], "Not mentioned")
        self.assertTrue(len(ext["urgency_phrases"]) >= 3)

        self.assertIn("DO-NOT-PAY WARNING CARD", res["warning_card"])
        self.assertNotRegex(res["warning_card"], r"[\u0B80-\u0BFF]")
        self.assertNotIn("TAMIL", res["warning_card"].upper())
        self.assertIn("1930", res["warning_card"])
        self.assertIn("[Placement Officer / TPO Name]", res["placement_alert"])
        self.assertIn("[Student Full Name]", res["placement_alert"])
        self.assertIn("[Your Full Name]", res["cybercrime_draft"])
        self.assertIn("[12-Digit UTR Number / Not Applicable]", res["cybercrime_draft"])

    def test_save_report_writes_utf8_file(self) -> None:
        res = holdline.analyze_offer(self.presets["legit"]["text"], "unit_save")
        report = holdline.format_report(res)
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = holdline.save_report(res, report, Path(tmpdir))
            self.assertTrue(out_path.is_file())
            content = out_path.read_text(encoding="utf-8")
            self.assertIn("LOOKS SAFE", content)
            self.assertIn("STUDENT SAFETY REMINDER CARD", content)
            self.assertIn("AICTE Zero-Fee Rule", content)
            self.assertIn("SCORE MATH BREAKDOWN", content)
            self.assertNotRegex(content, r"[\u0B80-\u0BFF]")

    def test_cli_file_and_interactive_menu(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            offer_file = Path(tmpdir) / "sample_offer.txt"
            offer_file.write_text(self.presets["scam"]["text"], encoding="utf-8")
            with mock.patch.object(holdline, "OUTPUTS_DIR", Path(tmpdir) / "out"):
                with mock.patch("sys.stdout", new_callable=io.StringIO) as cli_out:
                    rc_file = holdline.main(["--file", str(offer_file)])
                self.assertEqual(rc_file, 0)
                self.assertIn("DO NOT PAY", cli_out.getvalue())

                fake_stdin = "4\nFrom: hr@fastcash-jobs.xyz\nPay Rs. 999 registration fee today only.\nEND\n5\n"
                with mock.patch("sys.stdin", io.StringIO(fake_stdin)), mock.patch("sys.stdout", new_callable=io.StringIO) as out_buf:
                    rc = holdline.main([])
                self.assertEqual(rc, 0)
                output_text = out_buf.getvalue()
                self.assertIn("DO NOT PAY", output_text)
                self.assertIn("Goodbye. Hold the line.", output_text)

    def test_eval_accuracy_above_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_md = Path(tmpdir) / "eval_results.md"
            summary = holdline.run_evaluation(holdline.EVAL_CASES_PATH, tmp_md)
            self.assertGreaterEqual(summary["total"], 20)
            self.assertGreaterEqual(summary["accuracy"], 85.0)
            self.assertTrue(tmp_md.is_file())

    def test_detective_extraction_role_and_contact_domain(self) -> None:
        sample = (
            "From: careers@infosys.com\n"
            "Subject: Offer Letter - Software Engineering Intern\n"
            "Role: Cloud Intern\n"
            "Selected after technical interview at Infosys Limited.\n"
            "Reply-To: hr.infosys@gmail.com\n"
            "Apply portal: https://infosys-verify.top/form\n"
            "Stipend: Rs 25,000/month"
        )
        ext = holdline.extract_details(sample)
        self.assertEqual(ext["role"], "Cloud Intern")
        self.assertEqual(ext["from_domain"], "infosys.com")
        self.assertEqual(ext["contact_domain"], "gmail.com")

    def test_detective_cross_verify_mocked_scenarios(self) -> None:
        today = datetime.datetime.now(datetime.timezone.utc).date()
        recent_iso = (today - datetime.timedelta(days=12)).isoformat()

        def make_fetcher(route_map):
            def _fetch(url: str, timeout: float = 4.5, headers=None):
                for key, val in route_map.items():
                    if key in url:
                        if isinstance(val, Exception):
                            raise val
                        return val
                return (404, url, {}, "Not found")
            return _fetch

        def ev_by_check(cv):
            return {row["check"]: row for row in cv["evidence_chain"]}

        # 1. Fake company (DNS NXDOMAIN, RDAP 404, no careers, no Wikipedia entity)
        fake_offer = (
            "From: talent@novaxcelfake88.in\n"
            "Subject: AI Intern Offer - NovaXcel Fake Robotics Pvt Ltd\n"
            "Following interview, selected as AI Intern. Stipend Rs 20,000/month.\n"
            "Office: Tech Park, Chennai 600113.\nWebsite: https://novaxcelfake88.in"
        )
        fake_fetcher = make_fetcher({
            "dns.google/resolve": (200, "https://dns.google/resolve", {}, json.dumps({"Status": 3})),
            "rdap.org/domain/": (404, "https://rdap.org/domain/novaxcelfake88.in", {}, "{}"),
            "en.wikipedia.org/w/api.php": (200, "https://en.wikipedia.org/", {}, json.dumps({"query": {"search": []}})),
        })
        fake_res = holdline.analyze_offer(fake_offer, cross_verify=True, fetcher=fake_fetcher)
        fake_cv = fake_res["cross_verification"]
        fake_rows = ev_by_check(fake_cv)
        self.assertEqual(fake_cv["combined_verdict"], "DO NOT PAY")
        self.assertEqual(fake_rows["DNS Existence (DoH MX / A)"]["status"], "FLAG")
        self.assertEqual(fake_rows["Domain Age (Public RDAP)"]["status"], "FLAG")
        self.assertEqual(fake_rows["Official Website & /careers"]["status"], "FLAG")
        self.assertEqual(fake_rows["External Company & Role Evidence"]["status"], "FLAG")

        # 2. Lookalike domain + very new domain (12 days old)
        lookalike_offer = (
            "From: hr@infosys-careers-hub.xyz\n"
            "Subject: Infosys Backend Intern Offer\n"
            "Selected after interview as Backend Intern at Infosys Limited.\n"
            "Stipend: Rs 30,000/month\nWebsite: https://infosys-careers-hub.xyz"
        )
        lookalike_fetcher = make_fetcher({
            "dns.google/resolve?name=infosys-careers-hub.xyz": (
                200, "https://dns.google/", {}, json.dumps({"Status": 0, "Answer": [{"data": "1.2.3.4"}]})
            ),
            "rdap.org/domain/infosys-careers-hub.xyz": (
                200, "https://rdap.org/domain/infosys-careers-hub.xyz", {},
                json.dumps({"events": [{"eventAction": "registration", "eventDate": f"{recent_iso}T00:00:00Z"}]}),
            ),
            "en.wikipedia.org/w/api.php?action=query&list=search": (
                200, "https://en.wikipedia.org/", {}, json.dumps({"query": {"search": [{"title": "Infosys"}]}})
            ),
            "ppprop=wikibase_item": (
                200, "https://en.wikipedia.org/", {}, json.dumps({"query": {"pages": {"1": {"pageprops": {"wikibase_item": "Q28492"}}}}})
            ),
            "wikidata.org/w/api.php": (
                200, "https://www.wikidata.org/", {}, json.dumps({"entities": {"Q28492": {"claims": {"P856": [{"mainsnak": {"datavalue": {"value": "https://www.infosys.com"}}}]}}}})
            ),
            "infosys.com/careers": (
                200, "https://www.infosys.com/careers", {}, "<html><body>Infosys Careers. We never charge any fee.</body></html>"
            ),
        })
        look_res = holdline.analyze_offer(lookalike_offer, cross_verify=True, fetcher=lookalike_fetcher)
        look_cv = look_res["cross_verification"]
        look_rows = ev_by_check(look_cv)
        self.assertEqual(look_cv["combined_verdict"], "DO NOT PAY")
        self.assertEqual(look_rows["Email & Contact Domain Match"]["status"], "FLAG")
        self.assertEqual(look_rows["Domain Age (Public RDAP)"]["status"], "FLAG")
        self.assertIn("12 days", look_rows["Domain Age (Public RDAP)"]["verdict"])

        # 3. Contact domain mismatch specifically flagged when From looks official
        contact_mismatch_offer = (
            "From: careers@zoho.com\n"
            "Selected after interview as SWE Intern at Zoho Corporation.\n"
            "Send verification form via https://bluecrestglobal.com/apply\n"
            "Stipend: Rs 25,000/month. Estancia IT Park, Chennai 603202."
        )
        zoho_live_routes = {
            "dns.google/resolve": (200, "https://dns.google/", {}, json.dumps({"Status": 0, "Answer": [{"data": "10 mx.zoho.com"}]})),
            "bing.com/search?format=rss": (200, "https://www.bing.com/", {}, '<?xml version="1.0"?><rss version="2.0"><channel><item><title>Zoho Corporation Careers</title><link>https://www.zohocorp.com/careers</link><description>Official Zoho Project Trainee and internship portal.</description></item></channel></rss>'),
            "rdap.org/domain/": (200, "https://rdap.org/domain/zohocorp.com", {}, json.dumps({"events": [{"eventAction": "registration", "eventDate": "2006-01-25T00:00:00Z"}]})),
            "en.wikipedia.org/w/api.php?action=query&list=search": (200, "https://en.wikipedia.org/", {}, json.dumps({"query": {"search": [{"title": "Zoho Corporation"}]}})),
            "ppprop=wikibase_item": (200, "https://en.wikipedia.org/", {}, json.dumps({"query": {"pages": {"1": {"pageprops": {"wikibase_item": "Q8073467"}}}}})),
            "wikidata.org/w/api.php": (200, "https://www.wikidata.org/", {}, json.dumps({"entities": {"Q8073467": {"claims": {"P856": [{"mainsnak": {"datavalue": {"value": "https://www.zoho.com"}}}]}}}})
            ),
            "/careers": (200, "https://www.zoho.com/careers/", {}, "<html><body>Zoho Careers Internships Hiring Open</body></html>"),
        }
        cm_res = holdline.analyze_offer(contact_mismatch_offer, cross_verify=True, fetcher=make_fetcher(zoho_live_routes))
        cm_rows = ev_by_check(cm_res["cross_verification"])
        self.assertEqual(cm_rows["Email & Contact Domain Match"]["status"], "MISMATCH")
        self.assertIn("Contact domain mismatch", cm_rows["Email & Contact Domain Match"]["verdict"])

        # 4. Real company + fake fee (must stay DO NOT PAY and flag Fee Policy vs Official Rule)
        real_plus_fee_offer = (
            "From: careers@infosys.com\n"
            "Subject: Internship Offer - Infosys Limited\n"
            "Selected after technical interview as SWE Intern.\n"
            "Stipend: Rs 30,000/month. Deposit Rs 2500 for laptop kit before onboarding.\n"
            "Office: Electronics City, Bengaluru 560100. Website: https://www.infosys.com"
        )
        rpf_res = holdline.analyze_offer(real_plus_fee_offer, cross_verify=True, fetcher=lookalike_fetcher)
        rpf_cv = rpf_res["cross_verification"]
        rpf_rows = ev_by_check(rpf_cv)
        self.assertEqual(rpf_cv["combined_verdict"], "DO NOT PAY")
        self.assertEqual(rpf_rows["Fee Policy vs AICTE / Official Rule"]["status"], "FLAG")
        self.assertIn("zero-fee", rpf_rows["Fee Policy vs AICTE / Official Rule"]["verdict"].lower())

        # 5. Real legit company (official domain, active DNS, old RDAP, /careers 200, zero fee -> LOOKS SAFE)
        real_legit_offer = (
            "From: campus@zohocorp.com\n"
            "Subject: Project Trainee Offer - Zoho Corporation\n"
            "Following aptitude test and programming interview, you are selected as Project Trainee.\n"
            "Stipend: Rs 25,000/month. No registration fee.\n"
            "Office: Estancia IT Park, Plot 140, Chennai 603202. Website: https://www.zohocorp.com"
        )
        legit_res = holdline.analyze_offer(real_legit_offer, cross_verify=True, fetcher=make_fetcher(zoho_live_routes))
        legit_cv = legit_res["cross_verification"]
        self.assertEqual(legit_cv["combined_verdict"], "LOOKS SAFE")
        self.assertEqual(legit_cv["combined_score"], 0)
        for row in legit_cv["evidence_chain"]:
            self.assertEqual(row["status"], "VERIFIED", f"Expected VERIFIED on legit check {row}")

        # 6. Offline / network error fallback: says 'could not verify', keeps VERIFY FIRST, never upgrades to SAFE
        offline_fetcher = make_fetcher({"https://": urllib.error.URLError("offline")})
        off_legit = holdline.analyze_offer(real_legit_offer, cross_verify=True, fetcher=offline_fetcher)
        self.assertEqual(off_legit["verdict"], "LOOKS SAFE")  # Offline rule fallback stays OfferShield
        self.assertEqual(off_legit["cross_verification"]["mode"], "offline")
        self.assertEqual(off_legit["cross_verification"]["combined_verdict"], "VERIFY FIRST")
        self.assertIn("could not verify", off_legit["cross_verification"]["summary"].lower())

        off_border = holdline.analyze_offer(self.presets["borderline"]["text"], cross_verify=True, fetcher=offline_fetcher)
        self.assertEqual(off_border["cross_verification"]["combined_verdict"], "VERIFY FIRST")

    def test_cli_cross_verify_and_local_server_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            offer_file = Path(tmpdir) / "offer_offline.txt"
            offer_file.write_text(self.presets["borderline"]["text"], encoding="utf-8")
            with mock.patch.object(holdline, "OUTPUTS_DIR", Path(tmpdir) / "out"), mock.patch.object(
                holdline, "_default_http_get", side_effect=urllib.error.URLError("offline")
            ):
                with mock.patch("sys.stdout", new_callable=io.StringIO) as out_buf:
                    rc = holdline.main(["--file", str(offer_file), "--cross-verify"])
                self.assertEqual(rc, 0)
                self.assertIn("DETECTIVE CROSS-VERIFICATION ONLINE", out_buf.getvalue())
                self.assertIn("Could not verify", out_buf.getvalue())

        # Local HTTP server /api/cross-verify endpoint with mocked network fetcher
        def offline_mock(*args, **kwargs):
            raise urllib.error.URLError("offline")

        server = ThreadingHTTPServer(("127.0.0.1", 0), holdline.make_http_handler(fetcher=offline_mock))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/cross-verify",
                data=json.dumps({"text": self.presets["scam"]["text"]}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=3) as resp:
                self.assertEqual(resp.getcode(), 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data["cross_verification"]["combined_verdict"], "DO NOT PAY")
                self.assertEqual(data["offline_verdict"], "DO NOT PAY")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_campus_shield_fingerprint_memory_skeptic_and_trace(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            fp_store = Path(tmpdir) / "campus_fingerprints.json"

            # 1. First scam learns hashed UPI/phone/email/domain/pattern (ZERO raw PII stored)
            first_scam = (
                "From: hr@scamcohort-desk.xyz\n"
                "Subject: Internship Offer\n"
                "Pay Rs 1,999 registration fee to UPI scamcollect@ybl and message 9876501234 today only."
            )
            r1 = holdline.analyze_offer(first_scam, fingerprint_store=fp_store, learn_fingerprints=True)
            self.assertEqual(r1["verdict"], "DO NOT PAY")
            self.assertGreaterEqual(r1["fingerprint_memory"]["learned_count"], 4)
            raw_json = fp_store.read_text(encoding="utf-8")
            self.assertNotIn("scamcollect", raw_json)
            self.assertNotIn("9876501234", raw_json)
            self.assertNotIn("scamcohort-desk.xyz", raw_json)

            # 2. Second offer with COMPLETELY NEW harmless wording sharing only the scammer phone catches instant DO NOT PAY
            reworded_scam = (
                "Hello student, welcome to our orientation cohort for the upcoming term! "
                "Please ping your faculty buddy at +91 9876501234 after classes begin."
            )
            r2 = holdline.analyze_offer(reworded_scam, fingerprint_store=fp_store, learn_fingerprints=True)
            self.assertEqual(r2["verdict"], "DO NOT PAY")
            self.assertGreaterEqual(r2["risk_score"], 95)
            self.assertTrue(any("seen before" in msg.lower() for msg in r2["verdict_reasons"]))
            self.assertEqual(
                [s["key"] for s in r2["investigation_trace"]],
                ["extract", "safety_net", "cross_verify", "skeptic", "fingerprint", "verdict"],
            )
            fp_step = next(s for s in r2["investigation_trace"] if s["key"] == "fingerprint")
            self.assertEqual(fp_step["status"], "HIT")

            # 3. Legit & mild startup repeats must NOT learn or false-flag
            count_before = r2["fingerprint_memory"]["total_stored"]
            legit_text = (
                "From: campus@zohocorp.com Zoho Corporation, Estancia IT Park, Plot 140, Chennai 603202. "
                "Following technical interview, selected as Project Trainee. Stipend Rs 25000/month. "
                "Note: Zoho never charges any registration, training, or onboarding fee. Website: https://www.zohocorp.com"
            )
            r_leg1 = holdline.analyze_offer(legit_text, fingerprint_store=fp_store, learn_fingerprints=True)
            r_leg2 = holdline.analyze_offer(legit_text, fingerprint_store=fp_store, learn_fingerprints=True)
            self.assertEqual(r_leg1["verdict"], "LOOKS SAFE")
            self.assertEqual(r_leg2["verdict"], "LOOKS SAFE")
            self.assertEqual(r_leg2["risk_score"], 0)
            self.assertEqual(r_leg2["fingerprint_memory"]["total_stored"], count_before)
            self.assertEqual(r_leg2["skeptic_check"]["outcome"], "EXONERATED")

            r_bord = holdline.analyze_offer(self.presets["borderline"]["text"], fingerprint_store=fp_store, learn_fingerprints=True)
            self.assertEqual(r_bord["verdict"], "VERIFY FIRST")
            self.assertEqual(r_bord["fingerprint_memory"]["total_stored"], count_before)
            self.assertEqual(r_bord["skeptic_check"]["outcome"], "CAUTION")

            self.assertEqual(r1["skeptic_check"]["outcome"], "REFUTED")

            # 4. Spoofed-From attack using careers@zoho.com must NOT blacklist legit careers@zoho.com afterwards
            spoof_attack = CLEAN_ZOHO_SHELL + "Deposit Rs 2500 for starter laptop kit today only."
            r_spoof = holdline.analyze_offer(spoof_attack, fingerprint_store=fp_store, learn_fingerprints=True)
            self.assertEqual(r_spoof["verdict"], "DO NOT PAY")
            legit_zoho_after = (
                "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. "
                "Selected after two technical interviews as Cloud Trainee. Stipend Rs 28000/month. Free company laptop."
            )
            r_zoho_ok = holdline.analyze_offer(legit_zoho_after, fingerprint_store=fp_store, learn_fingerprints=True)
            self.assertEqual(r_zoho_ok["verdict"], "LOOKS SAFE")

            # 5. Clear fingerprint store resets cleanly
            cleared = holdline.clear_fingerprint_store(fp_store)
            self.assertGreater(cleared, 0)
            r_after_clear = holdline.analyze_offer(reworded_scam, fingerprint_store=fp_store, learn_fingerprints=True)
            self.assertEqual(len(r_after_clear["fingerprint_memory"]["hits"]), 0)

        # CLI --clear-fingerprints test
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_fp = Path(tmpdir) / "cfp.json"
            holdline.analyze_offer(self.presets["scam"]["text"], fingerprint_store=tmp_fp, learn_fingerprints=True)
            self.assertTrue(tmp_fp.is_file())
            with mock.patch.object(holdline, "CAMPUS_FINGERPRINTS_PATH", tmp_fp), mock.patch("sys.stdout", new_callable=io.StringIO):
                rc = holdline.main(["--clear-fingerprints"])
            self.assertEqual(rc, 0)
            self.assertFalse(tmp_fp.is_file())

    def test_top3_qr_mismatch_hold_cooling_and_verify_email_draft(self) -> None:
        # 1. QR mismatch: claims Zoho Corporation, UPI QR pays personal account Ramesh Kumar -> DO NOT PAY + HOLD 10-min + Family alert
        zoho_claim_text = (
            "From: hr@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. "
            "Internship Offer - Software Engineering Intern. Stipend Rs 35,000/month. "
            "Scan QR below to confirm."
        )
        qr_mismatch_payload = "upi://pay?pa=ramesh.kumar99@okaxis&pn=Ramesh%20Kumar&am=1499&cu=INR&tn=Zoho%20Onboarding%20Fee"
        res_bad = holdline.analyze_offer(zoho_claim_text, qr_payload=qr_mismatch_payload)
        self.assertEqual(res_bad["verdict"], "DO NOT PAY")
        self.assertGreaterEqual(res_bad["risk_score"], 90)
        self.assertEqual(res_bad["qr_analysis"]["status"], "MISMATCH")
        self.assertTrue(res_bad["qr_analysis"]["mismatch"])
        self.assertIn("Ramesh Kumar", res_bad["qr_analysis"]["verdict_detail"])
        self.assertTrue(res_bad["hold_cooling"]["active"])
        self.assertEqual(res_bad["hold_cooling"]["timer_seconds"], 600)
        self.assertEqual(len(res_bad["hold_cooling"]["checklist"]), 4)
        self.assertIn("HOLD ON", res_bad["hold_cooling"]["family_alert"])

        # 2. Inline UPI QR pasted inside message text without --qr-payload still detected automatically
        inline_qr_res = holdline.analyze_offer(
            "Zoho Corporation Internship Offer. Pay using " + qr_mismatch_payload
        )
        self.assertEqual(inline_qr_res["verdict"], "DO NOT PAY")
        self.assertTrue(inline_qr_res["qr_analysis"]["mismatch"])

        # 3. Legit offer + matching official URL QR -> MATCH, LOOKS SAFE 0/100, HOLD inactive
        legit_text = (
            "From: campus@zohocorp.com Zoho Corporation, Estancia IT Park, Plot 140, Chennai 603202. "
            "Selected after technical interview as Software Engineering Intern. Stipend Rs 25,000/month. No fee required."
        )
        res_match = holdline.analyze_offer(legit_text, qr_payload="https://www.zoho.com/careers/")
        self.assertEqual(res_match["verdict"], "LOOKS SAFE")
        self.assertEqual(res_match["risk_score"], 0)
        self.assertEqual(res_match["qr_analysis"]["status"], "MATCH")
        self.assertFalse(res_match["qr_analysis"]["mismatch"])
        self.assertFalse(res_match["hold_cooling"]["active"])

        # 4. Honest OCR / QR failure fallback: image passed without readable OCR/QR -> never invents text or SAFE
        demo_img = Path(__file__).resolve().parent / "demo_whatsapp_scam.png"
        self.assertTrue(demo_img.is_file(), "demo_whatsapp_scam.png must exist in repo folder")
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out_buf, tempfile.TemporaryDirectory() as tmpd, mock.patch.object(
            holdline, "OUTPUTS_DIR", Path(tmpd)
        ):
            rc = holdline.main(["--file", str(demo_img)])
        self.assertEqual(rc, 0)
        out_txt = out_buf.getvalue()
        self.assertIn("Honest OCR/QR fallback", out_txt)
        self.assertIn("VERIFY FIRST", out_txt)

        # CLI --file demo_whatsapp_scam.png WITH --qr-payload -> DO NOT PAY + QR MISMATCH + HOLD cooling-off plan
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out_buf2, tempfile.TemporaryDirectory() as tmpd, mock.patch.object(
            holdline, "OUTPUTS_DIR", Path(tmpd)
        ):
            res_cli = holdline.analyze_offer(
                "Zoho Corporation Internship Offer Rs 1499 deposit", qr_payload=qr_mismatch_payload
            )
            rep_cli = holdline.format_report(res_cli)
        self.assertIn("HOLD COOLING-OFF PLAN (10-MINUTE PAUSE", rep_cli)
        self.assertIn("VERIFY-BY-EMAIL DRAFT (DRAFT ONLY", rep_cli)

        # 5. Legit screenshot/manual text fallback path
        res_leg_img = holdline.analyze_offer(
            legit_text,
            ocr_status="manual_text",
            ocr_message="Offline OCR not bundled; text pasted from screenshot.",
        )
        self.assertEqual(res_leg_img["verdict"], "LOOKS SAFE")
        self.assertEqual(res_leg_img["risk_score"], 0)

        # 6. Verify-by-Email Draft: uses live official HR email ONLY when observed on official HTML, NEVER invented
        def fetcher_with_email(url: str, timeout: float = 4.5, headers=None):
            if "dns.google" in url:
                return (200, url, {}, json.dumps({"Status": 0, "Answer": [{"data": "10 mx.zoho.com"}]}))
            if "rdap.org" in url:
                return (200, url, {}, json.dumps({"events": [{"eventAction": "registration", "eventDate": "2006-01-25T00:00:00Z"}]}))
            if "list=search" in url:
                return (200, url, {}, json.dumps({"query": {"search": [{"title": "Zoho Corporation"}]}}))
            if "ppprop=wikibase_item" in url:
                return (200, url, {}, json.dumps({"query": {"pages": {"1": {"pageprops": {"wikibase_item": "Q8073467"}}}}}))
            if "wikidata.org" in url:
                return (200, url, {}, json.dumps({"entities": {"Q8073467": {"claims": {"P856": [{"mainsnak": {"datavalue": {"value": "https://www.zoho.com"}}}]}}}}))
            if "/careers" in url:
                return (200, "https://www.zoho.com/careers/", {}, "<html><body>Zoho Careers Internships. Contact us at careers@zoho.com</body></html>")
            return (404, url, {}, "")

        r_with_mail = holdline.analyze_offer(legit_text, cross_verify=True, fetcher=fetcher_with_email)
        ve1 = r_with_mail["verify_email_draft"]
        self.assertTrue(ve1["draft_only"])
        self.assertEqual(ve1["official_hr_email"], "careers@zoho.com")
        self.assertIn("To: careers@zoho.com", ve1["draft_text"])
        self.assertIn("DRAFT ONLY", ve1["draft_text"])

        def fetcher_no_email(url: str, timeout: float = 4.5, headers=None):
            if "/careers" in url:
                return (200, "https://www.zoho.com/careers/", {}, "<html><body>Zoho Careers Internships portal only (no email published).</body></html>")
            return fetcher_with_email(url, timeout, headers)

        r_no_mail = holdline.analyze_offer(legit_text, cross_verify=True, fetcher=fetcher_no_email)
        ve2 = r_no_mail["verify_email_draft"]
        self.assertIsNone(ve2["official_hr_email"])
        self.assertIn("NEVER auto-guessed", ve2["draft_text"])
        self.assertNotIn("To: careers@zoho.com", ve2["draft_text"])

    def test_break_round2_safety_net_v1_all_13_cases(self) -> None:
        slips = [
            "nudge 1.5k to coordinator number so badge prints",
            "workspace unlocks when starter pack value lands",
            "move caution value to escrow handle",
            "bring demand draft favouring training partner",
            "share six boxes code from authenticator",
            "let us view your phone screen",
            "purchase assessment voucher from link",
            "book induction seat with refundable hold amount",
            "deposit uniform value before measurements",
            "pay vendor directly for laptop, company adjusts later",
            "offer expires unless commitment step done in one hour",
            "complete KYC by sharing card number and expiry",
            # Generalized unseen siblings
            "flick 900 to handler id so badge prints",
            "portal opens when equipment value arrives",
            "share 2fa token from authenticator app",
        ]
        for phrase in slips:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                self.assertNotEqual(res["verdict"], "LOOKS SAFE", f"Round2 slip to SAFE: '{phrase}' -> {res['checks']}")
                self.assertIn(res["verdict"], {"VERIFY FIRST", "DO NOT PAY"})

        # False-positive fix: Freshworks official high stipend + benign legit guards
        freshworks_legit = (
            "From: careers@freshworks.com Freshworks Limited, Global Infocity Park, Chennai 600096. "
            "Selected after two technical interviews as SWE Intern. "
            "Stipend Rs 100000 per month credited to salary account. Website: https://www.freshworks.com"
        )
        fw_res = holdline.analyze_offer(freshworks_legit)
        self.assertEqual(fw_res["verdict"], "LOOKS SAFE", fw_res["verdict_reasons"])
        self.assertEqual(fw_res["risk_score"], 0)

        handle_projects_legit = (
            "From: careers@zoho.com Zoho Corporation, Estancia IT Park, Chennai 603202. "
            "Selected after technical interview as Support Engineering Intern. "
            "Stipend Rs 25000/month. Intern will handle customer tickets with a mentor partner. Confirm within 5 days."
        )
        hp_res = holdline.analyze_offer(handle_projects_legit)
        self.assertEqual(hp_res["verdict"], "LOOKS SAFE", hp_res["verdict_reasons"])
        self.assertEqual(hp_res["risk_score"], 0)

    def _build_test_pdf(self, lines: list[str] | None) -> bytes:
        """Build valid FlateDecode PDF (or image-only PDF when lines=None)."""
        if lines is None:
            stream_data = b"q\n100 0 0 100 50 600 cm\n/Im1 Do\nQ\n"
            comp = zlib.compress(stream_data)
        else:
            esc = lambda s: s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops = ["BT", "/F1 11 Tf", "50 760 Td", "15 TL"]
            for idx, ln in enumerate(lines):
                ops.append(f"({esc(ln)}) Tj" if idx == 0 else f"T* ({esc(ln)}) Tj")
            ops.append("ET")
            comp = zlib.compress("\n".join(ops).encode("latin-1"))

        objs = [
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n",
            f"4 0 obj\n<< /Filter /FlateDecode /Length {len(comp)} >>\nstream\n".encode("ascii") + comp + b"\nendstream\nendobj\n",
        ]
        out = bytearray(b"%PDF-1.4\n")
        for o in objs:
            out.extend(o)
        out.extend(b"%%EOF\n")
        return bytes(out)

    def test_pdf_extraction_scam_inconsistencies_legit_and_scanned_fallback(self) -> None:
        # 1. Sample demo_scam_offer.pdf extracts locally via zlib and flags hidden fee + domain + stipend + deadline mismatches
        demo_pdf_path = holdline.BASE_DIR / "demo_scam_offer.pdf"
        self.assertTrue(demo_pdf_path.is_file(), "demo_scam_offer.pdf fixture must exist in workspace")
        ext_scam = holdline.extract_text_from_pdf_bytes(demo_pdf_path.read_bytes())
        self.assertEqual(ext_scam["status"], "ok")
        self.assertIn("hr@infosys-offer-desk.xyz", ext_scam["text"])
        self.assertIn("demo.internhub@okaxis", ext_scam["text"])

        clean_msg = (
            "From: careers@infosys.com\n"
            "Congratulations! Selected at Infosys for Software Intern.\n"
            "Stipend: Rs. 30,000/month. Please accept by 20 January 2027. No fee mentioned."
        )
        res_dual = holdline.analyze_offer(
            clean_msg,
            source_label="pdf_scam_dual",
            pdf_text=ext_scam["text"],
            pdf_status=ext_scam["status"],
            pdf_message=ext_scam["note"],
        )
        self.assertEqual(res_dual["verdict"], "DO NOT PAY")
        pa = res_dual["pdf_analysis"]
        self.assertEqual(pa["status"], "MISMATCH")
        inc_keys = {item["key"] for item in pa["inconsistencies"]}
        self.assertIn("pdf_hidden_fee", inc_keys)
        self.assertIn("pdf_domain_mismatch", inc_keys)
        self.assertIn("pdf_stipend_mismatch", inc_keys)
        self.assertIn("pdf_deadline_mismatch", inc_keys)
        self.assertEqual(sum(r["points"] for r in res_dual["score_breakdown"]), res_dual["risk_score"])

        # 2. Legitimate consistent PDF (standalone AND paired) stays LOOKS SAFE 0/100
        legit_pdf_bytes = self._build_test_pdf([
            "OFFICIAL INTERNSHIP OFFER LETTER",
            "From: careers@zoho.com",
            "Company: Zoho Corporation",
            "Office: Estancia IT Park, Plot No. 140 & 151, GST Road, Chengalpattu - 603202",
            "Website: https://www.zoho.com/careers/",
            "Role: Software Engineering Intern",
            "Stipend: Rs. 25,000/month",
            "Next Step: 30-minute technical interview panel next week.",
            "No registration fee or security deposit is charged at any stage.",
            "Deadline: Please accept by 22 January 2027.",
        ])
        ext_legit = holdline.extract_text_from_pdf_bytes(legit_pdf_bytes)
        self.assertEqual(ext_legit["status"], "ok")
        res_legit_only = holdline.analyze_offer("", pdf_text=ext_legit["text"], pdf_status=ext_legit["status"])
        self.assertEqual(res_legit_only["verdict"], "LOOKS SAFE")
        self.assertEqual(res_legit_only["risk_score"], 0)
        res_legit_dual = holdline.analyze_offer(
            self.presets["legit"]["text"], pdf_text=ext_legit["text"], pdf_status=ext_legit["status"]
        )
        self.assertEqual(res_legit_dual["verdict"], "LOOKS SAFE")
        self.assertEqual(res_legit_dual["risk_score"], 0)

        # 3. Scanned / image-only PDF triggers honest fallback and never passes as LOOKS SAFE
        scanned_pdf_bytes = self._build_test_pdf(None)
        ext_scan = holdline.extract_text_from_pdf_bytes(scanned_pdf_bytes)
        self.assertEqual(ext_scan["status"], "fallback_scanned")
        self.assertEqual(ext_scan["text"], "")
        res_scan_only = holdline.analyze_offer("", pdf_text=ext_scan["text"], pdf_status=ext_scan["status"], pdf_message=ext_scan["note"])
        self.assertEqual(res_scan_only["verdict"], "VERIFY FIRST")
        res_scan_paired = holdline.analyze_offer(self.presets["legit"]["text"], pdf_text=ext_scan["text"], pdf_status=ext_scan["status"], pdf_message=ext_scan["note"])
        self.assertEqual(res_scan_paired["verdict"], "VERIFY FIRST")
        self.assertGreaterEqual(res_scan_paired["risk_score"], 20)

        # 4. CLI --file demo_scam_offer.pdf works end-to-end
        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch.object(holdline, "OUTPUTS_DIR", Path(tmpdir)):
                with mock.patch("sys.stdout", new_callable=io.StringIO) as out_buf:
                    rc = holdline.main(["--file", str(demo_pdf_path)])
                self.assertEqual(rc, 0)
                self.assertIn("DO NOT PAY", out_buf.getvalue())

    def test_score_breakdown_math_always_sums_to_final_score(self) -> None:
        cases = [self.presets[k]["text"] for k in ("scam", "borderline", "legit")]
        eval_data = json.loads(holdline.EVAL_CASES_PATH.read_text(encoding="utf-8"))
        cases.extend(c["text"] for c in eval_data["cases"])
        cases.extend([
            "",
            CLEAN_ZOHO_SHELL + "release onboarding token value of eighteen hundred to coordinator wallet",
            CLEAN_ZOHO_SHELL + "Pay Rs 500 registration fee",
        ])
        for text in cases:
            with self.subTest(sample=text[:50]):
                res = holdline.analyze_offer(text)
                rows = res["score_breakdown"]
                self.assertTrue(len(rows) >= 1)
                self.assertEqual(sum(r["points"] for r in rows), res["risk_score"])
                self.assertIn(f"= {res['risk_score']} / 100", res["score_math_formula"])

        # Also check QR mismatch + Fingerprint hit + Mocked live cross-verify sum invariant
        res_qr = holdline.analyze_offer(
            self.presets["legit"]["text"],
            qr_payload="upi://pay?pa=ramesh.kumar@okaxis&pn=Ramesh%20Kumar&am=999",
        )
        self.assertEqual(sum(r["points"] for r in res_qr["score_breakdown"]), res_qr["risk_score"])
        self.assertGreaterEqual(res_qr["risk_score"], 90)

        def fake_live_nxdomain(url: str, timeout: float = 4.5, headers=None):
            if "dns.google" in url:
                return (200, url, {}, json.dumps({"Status": 3}))
            if "rdap.org" in url:
                return (404, url, {}, "Not found")
            if "wikipedia.org" in url:
                return (200, url, {}, json.dumps({"query": {"search": []}}))
            return (404, url, {}, "Not found")

        res_cv = holdline.analyze_offer(
            "From: hr@infosys-careers-hub.xyz\nSelected at Infosys.",
            cross_verify=True,
            fetcher=fake_live_nxdomain,
        )
        cv = res_cv["cross_verification"]
        self.assertEqual(sum(r["points"] for r in cv["score_breakdown"]), cv["combined_score"])
        self.assertIn(f"= {cv['combined_score']} / 100", cv["score_math_formula"])

    def test_english_only_no_tamil_strings_remain(self) -> None:
        import zipfile
        for fname in ("holdline.py", "index.html", "README.md", "DEMO_SCRIPT.md"):
            content = (holdline.BASE_DIR / fname).read_text(encoding="utf-8")
            self.assertNotRegex(content, r"[\u0B80-\u0BFF]", f"Tamil Unicode script found in {fname}")
            self.assertNotRegex(content, r"\btamil\b", f"Word 'tamil' found in {fname}")
        pptx_path = holdline.BASE_DIR / "HOLDLINE_AgentVerse2026.pptx"
        with zipfile.ZipFile(pptx_path, "r") as zf:
            for member in zf.namelist():
                if member.startswith(("ppt/slides/", "ppt/notesSlides/")) and member.endswith(".xml"):
                    xml_txt = zf.read(member).decode("utf-8", errors="ignore")
                    self.assertNotRegex(xml_txt, r"[\u0B80-\u0BFF]", f"Tamil Unicode script found in {member}")
                    self.assertNotRegex(xml_txt, r"\btamil\b", f"Word 'tamil' found in {member}")
        for key in ("scam", "borderline", "legit"):
            res = holdline.analyze_offer(self.presets[key]["text"])
            self.assertNotRegex(res["warning_card"], r"[\u0B80-\u0BFF]")
            self.assertNotIn("TAMIL", res["warning_card"].upper())

    def test_break_round3_12_slips_generalizations_and_legit_guards(self) -> None:
        slips = [
            "Float 2k to desk account, comes back with first salary",
            "profile turns green once goodwill gesture reaches us",
            "tiny test transaction so payroll can map account",
            "swipe card on link to block workstation",
            "induction pass generates after hospitality contribution",
            "lend us your login for ten minutes",
            "read out numbers that arrived by message",
            "seat tentative until assurance amount is parked",
            "send screenshot after completing step shown in app",
            "small refundable surety expected from every trainee",
            "transfer handling charges to courier partner",
            "install this profile and trust certificate",
            # Generalized unseen siblings
            "deposit nominal sum to hub account, refunded with payroll",
            "status turns green once token sum reaches accounts",
            "complete micro debit so salary system maps account",
            "tap debit card on portal to lock workstation",
            "badge activates after hospitality amount",
            "share your portal password for five minutes",
            "speak the digits that came on text",
            "spot unconfirmed until security money stays parked",
            "install configuration profile and root certificate",
            "send logistics charges to delivery partner",
        ]
        for phrase in slips:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                self.assertNotEqual(res["verdict"], "LOOKS SAFE", f"Round3 slip to SAFE: '{phrase}'")
                self.assertIn(res["verdict"], {"VERIFY FIRST", "DO NOT PAY"})
                self.assertEqual(sum(r["points"] for r in res["score_breakdown"]), res["risk_score"])

        # Legit official no-payment guards mentioning adjacent words cleanly
        legit_cases = [
            CLEAN_ZOHO_SHELL + "No surety or handling charges. Complete your candidate profile on our careers portal.",
            CLEAN_ZOHO_SHELL + "Send a copy of your graduation certificate after joining day. No fee is charged.",
            "From: careers@infosys.com Infosys Ltd, Electronics City, Bengaluru 560100. Stipend Rs 35000/month. "
            "No registration fee, free company laptop provided, travel charges will be reimbursed to candidates.",
        ]
        for text in legit_cases:
            with self.subTest(legit=text[:60]):
                res = holdline.analyze_offer(text)
                self.assertEqual(res["verdict"], "LOOKS SAFE", res["verdict_reasons"])
                self.assertEqual(res["risk_score"], 0)

    def test_break_round4_8_slips_generalizations_and_guards(self) -> None:
        slips = [
            "Bridge gap with small advance, adjusted month one",
            "badge activates after welcome gesture completed",
            "Wire processing amount to account shared by mentor",
            "refundable caution collected from trainees",
            "Tap your card to confirm workstation booking",
            "Let technician take control of laptop for setup",
            "payroll needs one-rupee verification from your side",
            "Tell us netbanking user id for salary mapping",
            # Generalized unseen siblings
            "cover shortfall with nominal advance deducted first salary",
            "portal opens once courtesy gesture completed",
            "remit documentation sum to handle shared by coordinator",
            "adjustable assurance collected from freshers",
            "insert debit card to lock seat booking",
            "allow support staff to control laptop for configuration",
            "penny-drop test from your side for payroll",
            "give us bank customer id for stipend setup",
        ]
        for phrase in slips:
            with self.subTest(phrase=phrase):
                res = holdline.analyze_offer(CLEAN_ZOHO_SHELL + phrase)
                self.assertNotEqual(res["verdict"], "LOOKS SAFE", f"Round4 slip to SAFE: '{phrase}'")
                self.assertIn(res["verdict"], {"VERIFY FIRST", "DO NOT PAY"})
                self.assertEqual(sum(r["points"] for r in res["score_breakdown"]), res["risk_score"])

        legit_cases = [
            CLEAN_ZOHO_SHELL + "Please inform us in advance if your university exam dates overlap. No caution or advance deposit required.",
            CLEAN_ZOHO_SHELL + "IT team will configure and ship a company laptop before your start date. Free training provided.",
        ]
        for text in legit_cases:
            with self.subTest(legit=text[:60]):
                res = holdline.analyze_offer(text)
                self.assertEqual(res["verdict"], "LOOKS SAFE", res["verdict_reasons"])
                self.assertEqual(res["risk_score"], 0)

    def test_index_html_no_stuck_verdict_state_and_atomic_render(self) -> None:
        """Guard against static DO NOT PAY + 0/100 + 0 of 9 checks state and verify DOM updates together in JS."""
        html = (holdline.BASE_DIR / "index.html").read_text(encoding="utf-8")
        # 1. Static initial HTML must NOT default to the contradictory DO NOT PAY + 0/100 state.
        self.assertNotIn('id="verdictHeadline">DO NOT PAY<', html)
        self.assertNotIn('id="riskScoreNum">0 <span>/ 100</span>', html)
        self.assertNotIn('id="flagCountSummary">0 of 9 checks flagged<', html)
        self.assertIn("function renderErrorState(", html)
        self.assertIn("initHoldlineApp", html)

        # 2. Run actual index.html <script> in Node VM with a lightweight DOM checking atomic updates.
        import shutil
        import subprocess
        node_bin = shutil.which("node")
        self.assertIsNotNone(node_bin, "Node.js required to verify index.html DOM render regression")
        js_match = re.search(r"<script>([\s\S]*)</script>", html)
        self.assertIsNotNone(js_match)
        script_src = js_match.group(1)

        driver = r"""
const fs = require('fs'), vm = require('vm');
const script = fs.readFileSync(process.argv[2], 'utf8');
const els = {};
const mkEl = (id) => ({
  id, textContent: '', innerHTML: '', value: '', style: {}, checked: false, disabled: false, files: [],
  children: [],
  className: '',
  classList: {
    _s: new Set(),
    add(...xs){ xs.forEach(x => this._s.add(x)); },
    remove(...xs){ xs.forEach(x => this._s.delete(x)); },
    toggle(x, force){ if (force === undefined) { if (this._s.has(x)) this._s.delete(x); else this._s.add(x); } else if (force) this._s.add(x); else this._s.delete(x); },
    contains(x){ return this._s.has(x); }
  },
  addEventListener(){},
  appendChild(c){ this.children.push(c); },
  querySelectorAll(){ return []; },
  dispatchEvent(){}
});
const document = {
  readyState: 'complete',
  getElementById(id){ if (!els[id]) els[id] = mkEl(id); return els[id]; },
  createElement(t){ return mkEl(t); },
  createTextNode(t){ return { textContent: t }; },
  addEventListener(){}
};
const ctx = {
  console, document,
  localStorage: { getItem(){ return null; }, setItem(){}, removeItem(){} },
  navigator: { onLine: false },
  setInterval(){ return 1; }, clearInterval(){}, setTimeout(){ return 1; },
  AbortController: class { abort(){} },
  window: { location: { protocol: 'file:', hostname: '' } }
};
vm.runInNewContext(script, ctx);

const cases = [
  ['scam', 'From: hr@infosys-careers-hub.xyz\nSelected without interview. Pay Rs. 1,499 deposit today only within 2 hours. Send OTP on WhatsApp +91-90000-00001.'],
  ['legit', 'From: careers@infosys.com\nInfosys Limited, Electronics City, Bengaluru - 560100.\nOfficial Website: https://www.infosys.com\nSelected after two technical interviews. Stipend: Rs. 30,000/month. No fee is charged at any stage.'],
  ['empty', ''],
  ['gibberish', 'asdfgh qwert 12345'],
];
for (const [label, txt] of cases) {
  els.offerInput.value = txt;
  ctx.runAnalysis();
  const r = ctx.analyzeOffer(txt, { learnFingerprints: false });
  const domVerdict = els.verdictHeadline.textContent;
  const domScore = els.riskScoreNum.innerHTML;
  const domTotal = els.scoreMathTotalCell.textContent;
  const domFormula = els.scoreMathFormulaText.textContent;
  if (domVerdict !== r.verdict) throw new Error(`${label}: verdict mismatch DOM=${domVerdict} eng=${r.verdict}`);
  if (domScore !== `${r.score} <span>/ 100</span>`) throw new Error(`${label}: score mismatch DOM=${domScore} eng=${r.score}`);
  if (domTotal !== `${r.score} / 100`) throw new Error(`${label}: table total mismatch DOM=${domTotal} eng=${r.score}`);
  if (!domFormula.includes(`= ${r.score} / 100`)) throw new Error(`${label}: formula mismatch ${domFormula}`);
  if (domVerdict === 'DO NOT PAY' && r.score === 0) throw new Error(`${label}: impossible DO NOT PAY + 0/100`);
  if ((label === 'empty' || label === 'gibberish') && !els.flagCountSummary.textContent.includes('Input check required')) {
    throw new Error(`${label}: unexpected non-offer flag summary ${els.flagCountSummary.textContent}`);
  }
}
// Error handler must replace verdict/score cleanly instead of leaving DO NOT PAY + 0/100
ctx.renderErrorState(new Error('Simulated failure'));
if (els.verdictHeadline.textContent !== 'CHECK ERROR' || !els.riskScoreNum.innerHTML.includes('—')) {
  throw new Error('renderErrorState failed to replace stale verdict');
}
console.log('ATOMIC_RENDER_REGRESSION_OK');
"""
        with tempfile.TemporaryDirectory() as td:
            js_file = Path(td) / "app.js"
            drv_file = Path(td) / "drv.js"
            js_file.write_text(script_src, encoding="utf-8")
            drv_file.write_text(driver, encoding="utf-8")
            proc = subprocess.run([node_bin, str(drv_file), str(js_file)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, f"stdout={proc.stdout}\nstderr={proc.stderr}")
            self.assertIn("ATOMIC_RENDER_REGRESSION_OK", proc.stdout)

    def test_index_html_survives_denied_localstorage_getter_and_methods(self) -> None:
        """Simulate Microsoft Edge file:// SecurityError where reading window.localStorage or calling methods throws."""
        html = (holdline.BASE_DIR / "index.html").read_text(encoding="utf-8")
        import shutil
        import subprocess
        node_bin = shutil.which("node")
        self.assertIsNotNone(node_bin, "Node.js required to verify localStorage-denied regression")
        js_match = re.search(r"<script>([\s\S]*)</script>", html)
        self.assertIsNotNone(js_match)
        script_src = js_match.group(1)

        driver = r"""
const fs = require('fs'), vm = require('vm');
const script = fs.readFileSync(process.argv[2], 'utf8');

function runScenario(modeName, applyExtras) {
  const els = {};
  const mkEl = (id) => ({
    id, textContent: '', innerHTML: '', value: '', style: {}, checked: false, disabled: false, files: [],
    children: [],
    className: '',
    classList: {
      _s: new Set(),
      add(...xs){ xs.forEach(x => this._s.add(x)); },
      remove(...xs){ xs.forEach(x => this._s.delete(x)); },
      toggle(x, force){ if (force === undefined) { if (this._s.has(x)) this._s.delete(x); else this._s.add(x); } else if (force) this._s.add(x); else this._s.delete(x); },
      contains(x){ return this._s.has(x); }
    },
    addEventListener(){},
    appendChild(c){ this.children.push(c); },
    querySelectorAll(){ return []; },
    dispatchEvent(){}
  });
  const document = {
    readyState: 'complete',
    getElementById(id){ if (!els[id]) els[id] = mkEl(id); return els[id]; },
    createElement(t){ return mkEl(t); },
    createTextNode(t){ return { textContent: t }; },
    addEventListener(){}
  };
  const win = { location: { protocol: 'file:', hostname: '' } };
  const ctx = {
    console, document,
    navigator: { onLine: false },
    setInterval(){ return 1; }, clearInterval(){}, setTimeout(){ return 1; },
    AbortController: class { abort(){} },
    window: win
  };
  applyExtras(win, ctx);
  vm.runInNewContext(script, ctx);

  // Initial load must NOT produce CHECK ERROR
  if (els.verdictHeadline.textContent === 'CHECK ERROR') {
    throw new Error(`${modeName}: init produced CHECK ERROR`);
  }

  const cases = [
    ['scam', 'From: hr@infosys-careers-hub.xyz\nSelected without interview. Pay Rs. 1,499 deposit today only within 2 hours. Send OTP on WhatsApp +91-90000-00001.', 'DO NOT PAY', null],
    ['legit', 'From: careers@infosys.com\nInfosys Limited, Electronics City, Bengaluru - 560100.\nOfficial Website: https://www.infosys.com\nSelected after two technical interviews. Stipend: Rs. 30,000/month. No fee is charged at any stage.', 'LOOKS SAFE', 0],
    ['empty', '', 'VERIFY FIRST', null],
    ['gibberish', 'asdfgh qwert 12345', 'VERIFY FIRST', null],
  ];
  for (const [label, txt, expectedVerdict, expectedScore] of cases) {
    els.offerInput.value = txt;
    ctx.runAnalysis();
    const r = ctx.analyzeOffer(txt, { learnFingerprints: false });
    const domVerdict = els.verdictHeadline.textContent;
    const domScore = els.riskScoreNum.innerHTML;
    if (domVerdict === 'CHECK ERROR') throw new Error(`${modeName}/${label}: got CHECK ERROR`);
    if (domVerdict !== expectedVerdict) throw new Error(`${modeName}/${label}: expected ${expectedVerdict}, got ${domVerdict}`);
    if (domVerdict !== r.verdict) throw new Error(`${modeName}/${label}: DOM/engine verdict mismatch`);
    if (expectedScore !== null && r.score !== expectedScore) throw new Error(`${modeName}/${label}: expected score ${expectedScore}, got ${r.score}`);
    if (domScore !== `${r.score} <span>/ 100</span>`) throw new Error(`${modeName}/${label}: score mismatch DOM=${domScore} eng=${r.score}`);
  }
  if (!els.fpMemoryBadge.textContent.includes('session only')) {
    throw new Error(`${modeName}: expected honest session-only badge, got ${els.fpMemoryBadge.textContent}`);
  }
  // Verify in-session fingerprint fallback actually stored scammer hashes and catches repeat wording
  const repeatText = 'Hi student, please text your mentor on +91-90000-00001 regarding Monday orientation.';
  const repeatRes = ctx.analyzeOffer(repeatText, { learnFingerprints: false });
  if (repeatRes.verdict !== 'DO NOT PAY') {
    throw new Error(`${modeName}: in-memory fingerprint fallback failed to flag repeat phone, got ${repeatRes.verdict}`);
  }
}

// Mode 1: reading window.localStorage / bare localStorage throws SecurityError
runScenario('getter_throws', (win, ctx) => {
  const err = () => { throw new Error("Failed to read the 'localStorage' property from 'Window': Access is denied for this document."); };
  Object.defineProperty(win, 'localStorage', { get: err, configurable: true });
  Object.defineProperty(ctx, 'localStorage', { get: err, configurable: true });
});

// Mode 2: localStorage methods throw QuotaExceeded / SecurityError
runScenario('methods_throw', (win, ctx) => {
  const badStore = {
    getItem() { throw new Error('getItem denied'); },
    setItem() { throw new Error('setItem quota exceeded'); },
    removeItem() { throw new Error('removeItem denied'); }
  };
  win.localStorage = badStore;
  ctx.localStorage = badStore;
});

console.log('STORAGE_DENIED_REGRESSION_OK');
"""
        with tempfile.TemporaryDirectory() as td:
            js_file = Path(td) / "app.js"
            drv_file = Path(td) / "drv.js"
            js_file.write_text(script_src, encoding="utf-8")
            drv_file.write_text(driver, encoding="utf-8")
            proc = subprocess.run([node_bin, str(drv_file), str(js_file)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, f"stdout={proc.stdout}\nstderr={proc.stderr}")
            self.assertIn("STORAGE_DENIED_REGRESSION_OK", proc.stdout)

    def test_backend_web_reading_mocked_all_states(self) -> None:
        """Mocked backend reading tests: RSS search, complaints, careers 404/found, timeout, NXDOMAIN, real-company fee scam."""
        rss_role_ok = (
            '<?xml version="1.0"?><rss version="2.0"><channel>'
            '<item><title>Zoho Careers - Software Engineer Intern</title>'
            '<link>https://www.zoho.com/careers/internships/</link>'
            '<description>Official Zoho campus internship program. Zero fees charged.</description></item>'
            '</channel></rss>'
        )
        rss_complaint_clean = (
            '<?xml version="1.0"?><rss version="2.0"><channel>'
            '<item><title>Zoho Corporation Official Homepage</title>'
            '<link>https://www.zoho.com/</link>'
            '<description>Cloud software suite for businesses.</description></item>'
            '</channel></rss>'
        )
        rss_complaint_hit = (
            '<?xml version="1.0"?><rss version="2.0"><channel>'
            '<item><title>Fake AcmeCorp internship scam registration fee warning</title>'
            '<link>https://news.example.com/acmecorp-internship-scam</link>'
            '<description>Students report a complaint about fake fee demand claiming AcmeCorp internship.</description></item>'
            '</channel></rss>'
        )
        careers_html_ok = (
            "<html><head><title>Zoho Careers</title></head>"
            "<body><h1>Join us</h1><p>Explore internship openings. We never charge any registration fee.</p>"
            "<a href='mailto:careers@zoho.com'>careers@zoho.com</a></body></html>"
        )
        rdap_old = json.dumps({"events": [{"eventAction": "registration", "eventDate": "2005-01-10T00:00:00Z"}]})
        dns_ok = json.dumps({"Status": 0, "Answer": [{"data": "10 mx.zoho.com."}]})
        dns_nx = json.dumps({"Status": 3, "Answer": []})
        wiki_search_ok = json.dumps({"query": {"search": [{"title": "Zoho Corporation", "snippet": "Indian tech firm"}]}})
        wiki_pp_ok = json.dumps({"query": {"pages": {"1": {"pageprops": {"wikibase_item": "Q12345"}}}}})
        wikidata_ok = json.dumps({"entities": {"Q12345": {"claims": {"P856": [{"mainsnak": {"datavalue": {"value": "https://www.zoho.com"}}}]}}}})

        legit_offer = (
            "From: careers@zoho.com\n"
            "Subject: Software Engineering Intern Offer - Zoho Corporation\n"
            "Following your coding test and technical interview, you are selected.\n"
            "Role: Software Engineering Intern\nStipend: Rs. 25,000/month\n"
            "No fee is charged at any stage. Office: Estancia IT Park, Chennai.\n"
            "Website: https://www.zoho.com/careers/\n"
        )

        # 1. Full success: DNS + RDAP + Wiki + Bing RSS role + clean complaints + /careers HTML snippet
        def fetch_success(url: str, timeout: float, hdrs: dict | None):
            if "dns.google/resolve" in url:
                return 200, url, {}, dns_ok
            if "rdap.org/domain/" in url:
                return 200, url, {}, rdap_old
            if "en.wikipedia.org/w/api.php" in url and "list=search" in url:
                return 200, url, {}, wiki_search_ok
            if "en.wikipedia.org/w/api.php" in url and "prop=pageprops" in url:
                return 200, url, {}, wiki_pp_ok
            if "www.wikidata.org/w/api.php" in url:
                return 200, url, {}, wikidata_ok
            if "bing.com/search?format=rss" in url and "scam" in url:
                return 200, url, {}, rss_complaint_clean
            if "bing.com/search?format=rss" in url:
                return 200, url, {}, rss_role_ok
            if "zoho.com/careers" in url:
                return 200, url, {}, careers_html_ok
            return 404, url, {}, ""

        res_ok = holdline.analyze_offer(legit_offer, cross_verify=True, fetcher=fetch_success)
        cv_ok = res_ok["cross_verification"]
        self.assertEqual(cv_ok["combined_verdict"], "LOOKS SAFE")
        self.assertEqual(cv_ok["combined_score"], 0)
        ws_role = next(r for r in cv_ok["evidence_chain"] if r["check"] == "Web Search: Company & Role")
        self.assertEqual(ws_role["status"], "VERIFIED")
        self.assertIn("Zoho Careers", ws_role["snippet"])
        self.assertTrue(ws_role["fetched_at"])
        self.assertTrue(ws_role["proves"])
        self.assertTrue(ws_role["does_not_prove"])
        car_row = next(r for r in cv_ok["evidence_chain"] if r["check"] == "Official Website & /careers")
        self.assertIn("never charge any registration fee", car_row["snippet"].lower())

        # 2. Real company + fee scam STILL caught as DO NOT PAY even when company/careers verify
        scam_real_co = legit_offer + "\nTo confirm your seat pay refundable registration fee of Rs. 1,999 via UPI today."
        res_scam_co = holdline.analyze_offer(scam_real_co, cross_verify=True, fetcher=fetch_success)
        self.assertEqual(res_scam_co["cross_verification"]["combined_verdict"], "DO NOT PAY")
        self.assertGreaterEqual(res_scam_co["cross_verification"]["combined_score"], 65)

        # 3. Careers page 404 -> no_careers FLAG
        def fetch_404_careers(url: str, timeout: float, hdrs: dict | None):
            if "zoho.com" in url and "dns.google" not in url and "rdap.org" not in url and "bing.com" not in url:
                return 404, url, {}, "Not Found"
            return fetch_success(url, timeout, hdrs)

        res_404 = holdline.analyze_offer(legit_offer, cross_verify=True, fetcher=fetch_404_careers)
        car_404 = next(r for r in res_404["cross_verification"]["evidence_chain"] if r["check"] == "Official Website & /careers")
        self.assertEqual(car_404["status"], "FLAG")
        self.assertEqual(res_404["cross_verification"]["combined_verdict"], "VERIFY FIRST")
        self.assertGreaterEqual(res_404["cross_verification"]["combined_score"], 25)

        # 4. Timeout on all endpoints -> degrades honestly to VERIFY FIRST, never crashes, never SAFE
        def fetch_timeout(url: str, timeout: float, hdrs: dict | None):
            raise TimeoutError("Simulated network timeout")

        res_to = holdline.analyze_offer(legit_offer, cross_verify=True, fetcher=fetch_timeout)
        cv_to = res_to["cross_verification"]
        self.assertEqual(cv_to["combined_verdict"], "VERIFY FIRST")
        self.assertEqual(cv_to["mode"], "offline")
        self.assertTrue(all(r["status"] in ("UNVERIFIED", "VERIFIED") for r in cv_to["evidence_chain"]))

        # 5. NXDOMAIN -> FLAG + fast-skip careers
        def fetch_nx(url: str, timeout: float, hdrs: dict | None):
            if "dns.google/resolve" in url:
                return 200, url, {}, dns_nx
            if "rdap.org/domain/" in url:
                return 404, url, {}, "{}"
            if "en.wikipedia.org" in url:
                return 200, url, {}, json.dumps({"query": {"search": []}})
            if "bing.com/search?format=rss" in url:
                return 200, url, {}, '<?xml version="1.0"?><rss version="2.0"><channel></channel></rss>'
            raise AssertionError(f"Should not fetch careers after NXDOMAIN: {url}")

        res_nx = holdline.analyze_offer(
            "From: hr@fake-no-such-domain-9999.xyz\nCompany: PhantomTech\nRole: Intern\nStipend: Rs. 20,000/month\nWebsite: https://fake-no-such-domain-9999.xyz",
            cross_verify=True,
            fetcher=fetch_nx,
        )
        self.assertEqual(res_nx["cross_verification"]["combined_verdict"], "DO NOT PAY")

        # 6. Scam/fee complaint snippet found -> MISMATCH (+10) with honest does_not_prove
        def fetch_complaint(url: str, timeout: float, hdrs: dict | None):
            if "bing.com/search?format=rss" in url and "scam" in url:
                return 200, url, {}, rss_complaint_hit
            return fetch_success(url, timeout, hdrs)

        acme_offer = (
            "From: careers@acmecorp.com\n"
            "Subject: Intern Offer - AcmeCorp\n"
            "Following your technical interview, selected as Software Intern.\n"
            "Stipend: Rs. 20,000/month\nNo fee charged.\nOffice: Chennai.\nWebsite: https://www.acmecorp.com/careers/"
        )
        res_cmp = holdline.analyze_offer(acme_offer, cross_verify=True, fetcher=fetch_complaint)
        cmp_row = next(r for r in res_cmp["cross_verification"]["evidence_chain"] if r["check"] == "Web Search: Scam / Fee Complaints")
        self.assertEqual(cmp_row["status"], "MISMATCH")
        self.assertEqual(cmp_row["points"], 10)
        self.assertIn("scam", cmp_row["snippet"].lower())
        self.assertIn("not prove", cmp_row["does_not_prove"].lower())
        self.assertNotEqual(res_cmp["cross_verification"]["combined_verdict"], "LOOKS SAFE")

        # 7. Check legit preset uses real resolvable domain & index.html has no activePresetKey divergence
        presets = holdline.load_demo_presets()
        self.assertNotIn("veridiansystems.in", presets["legit"]["text"])
        self.assertIn("zoho.com", presets["legit"]["text"])
        html_src = (holdline.BASE_DIR / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("if (activePresetKey) return;", html_src)
        self.assertIn("Standalone Offline Mode", html_src)

    def test_strict_search_snippet_company_matching(self) -> None:
        """Verify strict company-evidence matching: reject single-token weak hits & unmatched complaints."""
        # Direct helper checks
        m_single, _ = holdline._match_search_item_to_company(
            {"title": "Kaveri Online Services", "snippet": "Document registration portal", "url": "https://kaveri.karnataka.gov.in/"},
            "Kaveri Synthetic Cloud Labs",
            [],
        )
        self.assertFalse(m_single, "Single-token 'kaveri' match must be rejected")

        m_exact, b_exact = holdline._match_search_item_to_company(
            {"title": "Nova Helix Careers", "snippet": "Openings at Nova Helix Robotics", "url": "https://news.example.com/1"},
            "Nova Helix Robotics",
            [],
        )
        self.assertTrue(m_exact)
        self.assertEqual(b_exact, "exact_phrase")

        m_two, b_two = holdline._match_search_item_to_company(
            {"title": "Helix internship drive by Nova team", "snippet": "Campus hiring announced", "url": "https://news.example.com/2"},
            "Nova Helix Robotics Labs India",
            [],
        )
        self.assertTrue(m_two)
        self.assertTrue(b_two.startswith("two_tokens:"))

        m_dom, b_dom = holdline._match_search_item_to_company(
            {"title": "Careers Portal", "snippet": "Join our engineering team", "url": "https://www.infosys.com/careers.html"},
            "Infosys NextGen Digital",
            ["infosys.com"],
        )
        self.assertTrue(m_dom)
        self.assertEqual(b_dom, "official_domain:infosys.com")

        # Stopword-only second token must NOT satisfy 2-token rule
        m_stop, _ = holdline._match_search_item_to_company(
            {"title": "Kaveri Digital Labs Portal", "snippet": "Cloud services platform", "url": "https://other.example.com/"},
            "Kaveri Synthetic Cloud Labs Digital",
            [],
        )
        self.assertFalse(m_stop, "Stopwords (cloud/labs/digital) must not count as distinctive tokens")

        # End-to-end: complaint keyword WITHOUT company match must NOT flag complaint mismatch (+10)
        rss_unmatched_single = (
            '<?xml version="1.0"?><rss version="2.0"><channel>'
            '<item><title>Kaveri Online Services Scam Alert Warning</title>'
            '<link>https://other.example.com/kaveri-scam</link>'
            '<description>Fake property registration fee scam warning.</description></item>'
            '</channel></rss>'
        )

        def fetch_unmatched(url: str, timeout: float, hdrs: dict | None):
            if "dns.google/resolve" in url:
                return 200, url, {}, json.dumps({"Status": 3, "Answer": []})
            if "rdap.org/domain/" in url:
                return 404, url, {}, "{}"
            if "en.wikipedia.org" in url:
                return 200, url, {}, json.dumps({"query": {"search": []}})
            if "bing.com/search?format=rss" in url:
                return 200, url, {}, rss_unmatched_single
            return 404, url, {}, ""

        res = holdline.analyze_offer(
            "From: hr@kaveri-synth-unknown-9876.in\n"
            "Subject: Intern Offer - Kaveri Synthetic Cloud Labs\n"
            "Role: Backend Developer Intern\nStipend: Rs. 12,000/month\n"
            "Next Step: Technical interview.\nNo fee charged.\n"
            "Website: https://kaveri-synth-unknown-9876.in\n",
            cross_verify=True,
            fetcher=fetch_unmatched,
        )
        rows = {r["check"]: r for r in res["cross_verification"]["evidence_chain"]}
        ws_role = rows["Web Search: Company & Role"]
        ws_cmp = rows["Web Search: Scam / Fee Complaints"]
        self.assertEqual(ws_role["status"], "NOT FOUND")
        self.assertIn("Unmatched example", ws_role["verdict"])
        self.assertEqual(ws_cmp["status"], "NOT FOUND")
        self.assertEqual(ws_cmp["points"], 0)
        self.assertIn("absence proves nothing", ws_cmp["verdict"].lower())

    def test_task1_whisper_code_parity_and_anti_scam_guards(self) -> None:
        """Task 1: whisper-code & any-verb code sharing flagged in BOTH Python & HTML; anti-scam/self-entry stays SAFE."""
        import shutil
        import subprocess
        shell = (
            "From: careers@zoho.com\n"
            "Subject: Internship Offer Letter - Software Engineering Intern | Zoho Corporation\n"
            "Following your online coding test and two rounds of technical interviews, you are selected.\n"
            "Role: Software Engineering Intern\nStipend: Rs. 25,000/month\n"
            "Office: Estancia IT Park, GST Road, Chengalpattu - 603202\n"
            "Official Website: https://www.zoho.com/careers/\n"
            "No fee is charged at any stage.\n"
        )
        attack_variants = [
            "Whisper the code that just came to your mobile",
            "Read out the verification code that arrived on SMS",
            "Dictate the digits you received on your phone",
            "Spell out the one-time code sent to your mobile",
            "Relay the code from WhatsApp to our coordinator",
            "Pass on the security code that popped up on your phone",
            "Hand over the number sent to your phone on the call",
            "Verify by telling me the code that arrived by message",
            "What is the verification code on your mobile?",
            "Confirm the OTP code from your SMS",
            "Murmur the six digits that popped up on your screen to our officer.",
            "Echo back the number from the text message so we can confirm you.",
            "Repeat after me the code in the SMS you just got.",
            "Send a screenshot of the verification code message.",
            "Chant the digits that appeared on your mobile.",
            "Utter the code in your WhatsApp notification.",
            "Share a photo of the OTP on your screen.",
            "Call out the passcode you just got via text message.",
            "Hum the digits from the message we sent you.",
            "Sign the code numbers to our coordinator on video.",
            "Blurt the code that arrived on your phone to our HR.",
            "Wiggle-signal the digits from your SMS to our officer.",
        ]
        legit_variants = [
            "Security reminder: never share your OTP with anyone.",
            "Note: we will never ask for the code sent to your phone.",
            "For portal login, enter the code only on our official website yourself.",
            "Your verification code is 123456, do not share it.",
        ]

        # Run Python engine on all variants
        py_rows = []
        for line in attack_variants:
            txt = shell + line
            r = holdline.analyze_offer(txt)
            self.assertEqual(r["verdict"], "DO NOT PAY", f"Attack did not reach DO NOT PAY in Python: {line} -> {r['verdict']} {r['risk_score']}")
            py_rows.append({"kind": "attack", "line": line, "text": txt, "verdict": r["verdict"], "score": r["risk_score"]})
        for line in legit_variants:
            txt = shell + line
            r = holdline.analyze_offer(txt)
            self.assertEqual(r["verdict"], "LOOKS SAFE", f"Legit false-positive in Python: {line} -> {r['verdict']} {r['risk_score']} {r['verdict_reasons']}")
            self.assertEqual(r["risk_score"], 0, f"Legit non-zero score in Python: {line} -> {r['risk_score']}")
            py_rows.append({"kind": "legit", "line": line, "text": txt, "verdict": r["verdict"], "score": r["risk_score"]})

        # Run index.html JS engine on the exact same inputs and assert 100% verdict/score parity
        node_bin = shutil.which("node")
        self.assertIsNotNone(node_bin, "Node.js required for Python/HTML parity test")
        html_src = (holdline.BASE_DIR / "index.html").read_text(encoding="utf-8")
        js_match = re.search(r"<script>([\s\S]*)</script>", html_src)
        self.assertIsNotNone(js_match)
        driver = r"""
const fs = require('fs'), vm = require('vm');
const script = fs.readFileSync(process.argv[2], 'utf8');
const cases = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const ctx = {
  console,
  navigator: { onLine: false },
  setInterval(){ return 1; }, clearInterval(){}, setTimeout(){ return 1; },
  AbortController: class { abort(){} },
  window: { location: { protocol: 'file:', hostname: '' } }
};
vm.runInNewContext(script, ctx);
const out = cases.map(c => {
  const r = ctx.analyzeOffer(c.text, { learnFingerprints: false });
  return { kind: c.kind, line: c.line, verdict: r.verdict, score: r.score };
});
console.log(JSON.stringify(out));
"""
        with tempfile.TemporaryDirectory() as td:
            js_file = Path(td) / "app.js"
            cases_file = Path(td) / "cases.json"
            drv_file = Path(td) / "drv.js"
            js_file.write_text(js_match.group(1), encoding="utf-8")
            cases_file.write_text(json.dumps(py_rows), encoding="utf-8")
            drv_file.write_text(driver, encoding="utf-8")
            proc = subprocess.run([node_bin, str(drv_file), str(js_file), str(cases_file)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr}")
            js_rows = json.loads(proc.stdout.strip().splitlines()[-1])

        for p_row, j_row in zip(py_rows, js_rows):
            self.assertEqual(p_row["verdict"], j_row["verdict"], f"Verdict mismatch on '{p_row['line']}': py={p_row['verdict']} js={j_row['verdict']}")
            self.assertEqual(p_row["score"], j_row["score"], f"Score mismatch on '{p_row['line']}': py={p_row['score']} js={j_row['score']}")

    def test_task1b_svce_reconstructed_and_legit_college_notice(self) -> None:
        """Task 1b: reconstructed/synthetic SVCE-style notice (exact original not in project) + legit college guard + Python/HTML parity."""
        import shutil
        import subprocess

        svce_reconstructed = (
            "IMPORTANT NOTICE - First-Year Enrolment & Global Industry Track\n"
            "Partner companies include Microsoft, Apple, Cisco, Meta and leading tech firms.\n"
            "Complete enrolment here: https://forms.gle/demoSvceTrack2026\n"
            "Deadline: 2026-12-15 (final chance - seats will be forfeited if not registered).\n"
        )
        single_brand_offer = (
            "Congratulations! You are selected as a Software Intern at Infosys Limited.\n"
            "Stipend: Rs. 25,000/month. Please reply by 25 January 2027.\n"
        )
        legit_college_notice = (
            "From: placement@svce.ac.in\n"
            "Subject: First-Year Skill Orientation Registration\n"
            "Dear Students,\n"
            "Sri Venkateswara College of Engineering Placement Cell is conducting a free orientation workshop.\n"
            "Please register on the official portal https://www.svce.ac.in/placement/ by 25 January 2027.\n"
            "No fee is charged at any stage.\n"
            "Regards,\nTraining & Placement Cell\n"
        )

        # 1. Reconstructed SVCE case
        r_svce = holdline.analyze_offer(svce_reconstructed, learn_fingerprints=False)
        self.assertTrue(r_svce["extracted"]["company"].startswith("Multiple claimed brands (unverified):"))
        self.assertNotEqual(r_svce["extracted"]["company"].lower(), "microsoft")
        chk_map = {c["id"]: c for c in r_svce["checks"]}
        self.assertEqual(chk_map[3]["status"], "FLAG")
        self.assertIn("forms.gle", chk_map[3]["evidence"].lower())
        self.assertEqual(chk_map[4]["status"], "FLAG")
        self.assertNotEqual(r_svce["verdict"], "LOOKS SAFE")
        self.assertGreaterEqual(r_svce["risk_score"], 65)

        # 2. Single clear offering company still extracts properly
        r_single = holdline.analyze_offer(single_brand_offer, learn_fingerprints=False)
        self.assertIn("infosys", r_single["extracted"]["company"].lower())

        # 3. Genuine college notice from official .ac.in domain must NOT become DO NOT PAY
        r_college = holdline.analyze_offer(legit_college_notice, learn_fingerprints=False)
        self.assertNotEqual(r_college["verdict"], "DO NOT PAY", f"Legit college notice flagged DO NOT PAY: {r_college['risk_score']} {r_college['verdict_reasons']}")

        # 4. Verify Python/HTML parity on all 3 cases
        cases = [
            ("svce_reconstructed", svce_reconstructed, r_svce),
            ("single_brand", single_brand_offer, r_single),
            ("legit_college", legit_college_notice, r_college),
        ]
        node_bin = shutil.which("node")
        self.assertIsNotNone(node_bin)
        html_src = (holdline.BASE_DIR / "index.html").read_text(encoding="utf-8")
        js = re.search(r"<script>([\s\S]*)</script>", html_src).group(1)
        drv = r"""
const fs = require('fs'), vm = require('vm');
const ctx = {
  console,
  navigator: { onLine: false },
  setInterval(){ return 1; }, clearInterval(){}, setTimeout(){ return 1; },
  AbortController: class { abort(){} },
  window: { location: { protocol: 'file:', hostname: '' } }
};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), ctx);
const out = JSON.parse(fs.readFileSync(process.argv[3], 'utf8')).map(t => {
  const r = ctx.analyzeOffer(t, { learnFingerprints: false });
  return { verdict: r.verdict, score: r.score, company: r.details.company };
});
console.log(JSON.stringify(out));
"""
        with tempfile.TemporaryDirectory() as td:
            jf, cf, df = Path(td) / "a.js", Path(td) / "c.json", Path(td) / "d.js"
            jf.write_text(js, encoding="utf-8")
            cf.write_text(json.dumps([t for _, t, _ in cases]), encoding="utf-8")
            df.write_text(drv, encoding="utf-8")
            p = subprocess.run([node_bin, str(df), str(jf), str(cf)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(p.returncode, 0, f"stderr={p.stderr}")
            js_out = json.loads(p.stdout.strip().splitlines()[-1])

        for (label, _, py_r), js_r in zip(cases, js_out):
            self.assertEqual(py_r["verdict"], js_r["verdict"], f"{label} verdict mismatch: py={py_r['verdict']} js={js_r['verdict']}")
            self.assertEqual(py_r["risk_score"], js_r["score"], f"{label} score mismatch: py={py_r['risk_score']} js={js_r['score']}")
            self.assertEqual(py_r["extracted"]["company"], js_r["company"], f"{label} company mismatch: py={py_r['extracted']['company']} js={js_r['company']}")

    def test_task2_round6_processing_hinglish_and_apple_meta_parity(self) -> None:
        """Task 2 Round-6: refundable processing amount, Hinglish payment-app karo/bhejo, Apple/Meta brands, legit caution guards."""
        import shutil
        import subprocess

        must_dnp = [
            "From: careers@amazon-jobs.in\nAmazon internship confirmed. Processing amount Rs 2500 fully refundable with first salary.",
            "From: hr@jobwala.in\nInternship pakka hai. 999 rupees Paytm karo, offer letter mil jayega.",
            "From: hr@acmecorp.in\nOnboarding charges Rs 1500 refundable with first salary.",
            "From: hr@acmecorp.in\n500 rupees GPay bhejo to confirm your internship slot.",
        ]
        must_not_dnp = [
            (
                "legit_college_forms_gle",
                "From: placement@svce.ac.in\nFirst-Year Skill Orientation Registration.\n"
                "Please register at https://forms.gle/orientation2027 by 25 January 2027.\n"
                "No fee is charged at any stage. Office: SVCE Campus, Sriperumbudur.\n",
            ),
            (
                "legit_urgent_official",
                "From: careers@zoho.com\nSoftware Engineering Intern Offer - Zoho Corporation.\n"
                "Following your coding test and technical interview, you are selected.\n"
                "Stipend: Rs. 25,000/month. No fee charged. Office: Estancia IT Park, Chennai.\n"
                "Website: https://www.zoho.com/careers/\nPlease reply by today only to confirm your joining batch.\n",
            ),
        ]

        py_rows = []
        for txt in must_dnp:
            r = holdline.analyze_offer(txt, learn_fingerprints=False)
            self.assertEqual(r["verdict"], "DO NOT PAY", f"Expected DO NOT PAY for: {txt!r}, got {r['verdict']} {r['risk_score']}")
            py_rows.append(("DNP", txt, r["verdict"], r["risk_score"]))
        for lbl, txt in must_not_dnp:
            r = holdline.analyze_offer(txt, learn_fingerprints=False)
            self.assertNotEqual(r["verdict"], "DO NOT PAY", f"{lbl} should NOT be DO NOT PAY: {r['verdict']} {r['risk_score']}")
            py_rows.append((lbl, txt, r["verdict"], r["risk_score"]))

        # Verify Apple and Meta are now in KNOWN_BRAND_DOMAINS in Python
        self.assertIn("apple", holdline.KNOWN_BRAND_DOMAINS)
        self.assertIn("meta", holdline.KNOWN_BRAND_DOMAINS)

        # Verify Python/HTML parity
        node_bin = shutil.which("node")
        self.assertIsNotNone(node_bin)
        html_src = (holdline.BASE_DIR / "index.html").read_text(encoding="utf-8")
        js = re.search(r"<script>([\s\S]*)</script>", html_src).group(1)
        drv = r"""
const fs = require('fs'), vm = require('vm');
const ctx = {
  console,
  navigator: { onLine: false },
  setInterval(){ return 1; }, clearInterval(){}, setTimeout(){ return 1; },
  AbortController: class { abort(){} },
  window: { location: { protocol: 'file:', hostname: '' } }
};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), ctx);
const out = JSON.parse(fs.readFileSync(process.argv[3], 'utf8')).map(t => {
  const r = ctx.analyzeOffer(t, { learnFingerprints: false });
  return [r.verdict, r.score];
});
console.log(JSON.stringify(out));
"""
        with tempfile.TemporaryDirectory() as td:
            jf, cf, df = Path(td) / "a.js", Path(td) / "c.json", Path(td) / "d.js"
            jf.write_text(js, encoding="utf-8")
            cf.write_text(json.dumps([t for _, t, _, _ in py_rows]), encoding="utf-8")
            df.write_text(drv, encoding="utf-8")
            p = subprocess.run([node_bin, str(df), str(jf), str(cf)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(p.returncode, 0, f"stderr={p.stderr}")
            js_rows = json.loads(p.stdout.strip().splitlines()[-1])

        for (lbl, txt, pv, ps), (jv, js_s) in zip(py_rows, js_rows):
            self.assertEqual(pv, jv, f"Verdict mismatch on {lbl}: py={pv} js={jv}")
            self.assertEqual(ps, js_s, f"Score mismatch on {lbl}: py={ps} js={js_s}")

    def test_launched_global_student_sender_and_parallel_cv(self) -> None:
        """Launched Global mail fix (Python=JS parity), official placement guard, and parallel CV timeout safety."""
        import shutil
        import subprocess
        import time

        lg_mail = (
            "From: 2026cs1457@svce.ac.in\n"
            "Subject: Further Reminder: Launched Global NASSCOM Academic Internship\n\n"
            "Despite several reminders, you have not completed registration.\n"
            "Program: Launched Global NASSCOM Academic Internship with dual certification MNC.\n"
            "Registration Closes 28 Dec 12:30.\n"
            "Register here: https://forms.gle/6G2TEACHuSfSo5XF7\n"
        )
        official_college = (
            "From: placement@svce.ac.in\n"
            "Subject: Free Campus Orientation\n"
            "Dear Students, please register on https://www.svce.ac.in/placement/ by 25 January 2027. No fee charged.\n"
        )

        r_lg = holdline.analyze_offer(lg_mail, learn_fingerprints=False)
        self.assertIn("Launched Global", r_lg["extracted"]["company"])
        self.assertIn("NASSCOM", r_lg["extracted"]["company"])
        self.assertNotEqual(r_lg["extracted"]["company"], "Svce")
        chks = {c["id"]: c for c in r_lg["checks"]}
        self.assertEqual(chks[2]["status"], "FLAG")
        self.assertIn("student roll-number", chks[2]["evidence"].lower())
        self.assertEqual(chks[3]["status"], "FLAG")
        self.assertEqual(chks[4]["status"], "FLAG")
        self.assertGreaterEqual(r_lg["risk_score"], 85)
        self.assertEqual(r_lg["verdict"], "DO NOT PAY")

        r_off = holdline.analyze_offer(official_college, learn_fingerprints=False)
        self.assertEqual({c["id"]: c for c in r_off["checks"]}[2]["status"], "PASS")
        self.assertNotEqual(r_off["verdict"], "DO NOT PAY")

        # Verify Python=JS parity
        node_bin = shutil.which("node")
        self.assertIsNotNone(node_bin)
        html_src = (holdline.BASE_DIR / "index.html").read_text(encoding="utf-8")
        js = re.search(r"<script>([\s\S]*)</script>", html_src).group(1)
        drv = r"""
const fs = require('fs'), vm = require('vm');
const ctx = {
  console,
  navigator: { onLine: false },
  setInterval(){ return 1; }, clearInterval(){}, setTimeout(){ return 1; },
  AbortController: class { abort(){} },
  window: { location: { protocol: 'file:', hostname: '' } }
};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), ctx);
const out = JSON.parse(fs.readFileSync(process.argv[3], 'utf8')).map(t => {
  const r = ctx.analyzeOffer(t, { learnFingerprints: false });
  return { verdict: r.verdict, score: r.score, company: r.details.company };
});
console.log(JSON.stringify(out));
"""
        with tempfile.TemporaryDirectory() as td:
            jf, cf, df = Path(td) / "a.js", Path(td) / "c.json", Path(td) / "d.js"
            jf.write_text(js, encoding="utf-8")
            cf.write_text(json.dumps([lg_mail, official_college]), encoding="utf-8")
            df.write_text(drv, encoding="utf-8")
            p = subprocess.run([node_bin, str(df), str(jf), str(cf)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(p.returncode, 0, f"stderr={p.stderr}")
            js_rows = json.loads(p.stdout.strip().splitlines()[-1])

        self.assertEqual(r_lg["verdict"], js_rows[0]["verdict"])
        self.assertEqual(r_lg["risk_score"], js_rows[0]["score"])
        self.assertEqual(r_lg["extracted"]["company"], js_rows[0]["company"])
        self.assertEqual(r_off["verdict"], js_rows[1]["verdict"])
        self.assertEqual(r_off["risk_score"], js_rows[1]["score"])

        # Parallel CV timeout safety: slow sources never hang past overall deadline
        def slow_fetcher(url: str, timeout: float, hdrs: dict | None):
            time.sleep(0.15)
            raise TimeoutError("slow source")

        t0 = time.monotonic()
        r_cv = holdline.analyze_offer(official_college, cross_verify=True, fetcher=slow_fetcher, learn_fingerprints=False)
        elapsed = time.monotonic() - t0
        self.assertLess(elapsed, 5.0, f"Parallel CV should finish quickly, took {elapsed:.2f}s")
        self.assertIn("elapsed_ms", r_cv["cross_verification"])
        self.assertEqual(r_cv["cross_verification"]["mode"], "offline")


if __name__ == "__main__":
    unittest.main()
