# HOLDLINE Evaluation Results

- **Dataset**: `eval_cases.json` (all **24** cases are **synthetic labelled cases** created for HOLDLINE testing)
- **Run Timestamp**: 2026-12-27 11:05:49
- **Accuracy**: **100.00%** (24 / 24 correct)

## Confusion Matrix

Rows = Expected Verdict, Columns = Predicted Verdict

| Expected \ Predicted | DO NOT PAY | VERIFY FIRST | LOOKS SAFE |
| --- | ---: | ---: | ---: |
| DO NOT PAY | 8 | 0 | 0 |
| VERIFY FIRST | 0 | 8 | 0 |
| LOOKS SAFE | 0 | 0 | 8 |

## Per-Case Breakdown

| Case ID | Category | Expected | Predicted | Score | Flags | Result |
| --- | --- | --- | --- | ---: | --- | --- |
| eval_01 | classic_scam | DO NOT PAY | DO NOT PAY | 100 | 1, 3, 4, 5, 6, 7, 8, 9 | PASS |
| eval_02 | tricky_official_domain_with_fee | DO NOT PAY | DO NOT PAY | 65 | 1 | PASS |
| eval_03 | scam_otp_and_brand_spoof_no_fee | DO NOT PAY | DO NOT PAY | 100 | 3, 4, 6, 8 | PASS |
| eval_04 | scam_freemail_deposit_whatsapp | DO NOT PAY | DO NOT PAY | 100 | 1, 2, 6, 7, 9 | PASS |
| eval_05 | scam_typosquat_number_domain | DO NOT PAY | DO NOT PAY | 100 | 1, 3, 4, 6, 9 | PASS |
| eval_06 | scam_unbelievable_wfh_stipend | DO NOT PAY | DO NOT PAY | 100 | 1, 5, 6, 7, 9 | PASS |
| eval_07 | scam_fake_aicte_portal | DO NOT PAY | DO NOT PAY | 100 | 1, 3, 4, 6, 7, 9 | PASS |
| eval_08 | scam_brand_spoof_otp_whatsapp | DO NOT PAY | DO NOT PAY | 100 | 3, 4, 6, 7, 8 | PASS |
| eval_09 | tricky_borderline_startup_gmail_no_fee | VERIFY FIRST | VERIFY FIRST | 20 | 2 | PASS |
| eval_10 | borderline_outlook_startup | VERIFY FIRST | VERIFY FIRST | 35 | 2, 6 | PASS |
| eval_11 | borderline_whatsapp_forward_no_email | VERIFY FIRST | VERIFY FIRST | 25 | 6 | PASS |
| eval_12 | borderline_remote_whatsapp_no_address | VERIFY FIRST | VERIFY FIRST | 35 | 7 | PASS |
| eval_13 | borderline_direct_selection_no_fee | VERIFY FIRST | VERIFY FIRST | 25 | 9 | PASS |
| eval_14 | borderline_yahoo_no_website | VERIFY FIRST | VERIFY FIRST | 30 | 2, 6 | PASS |
| eval_15 | borderline_official_domain_high_urgency | VERIFY FIRST | VERIFY FIRST | 20 | 4 | PASS |
| eval_16 | borderline_asks_aadhaar_upfront | VERIFY FIRST | VERIFY FIRST | 25 | 8 | PASS |
| eval_17 | tricky_legit_small_stipend | LOOKS SAFE | LOOKS SAFE | 0 | None | PASS |
| eval_18 | tricky_legit_fee_negation | LOOKS SAFE | LOOKS SAFE | 0 | None | PASS |
| eval_19 | tricky_legit_with_ppo_ctc | LOOKS SAFE | LOOKS SAFE | 0 | None | PASS |
| eval_20 | tricky_legit_anti_scam_notice | LOOKS SAFE | LOOKS SAFE | 0 | None | PASS |
| eval_21 | legit_academic_ac_in | LOOKS SAFE | LOOKS SAFE | 0 | None | PASS |
| eval_22 | legit_known_brand_official_domain | LOOKS SAFE | LOOKS SAFE | 0 | None | PASS |
| eval_23 | legit_known_brand_subdomain | LOOKS SAFE | LOOKS SAFE | 0 | None | PASS |
| eval_24 | legit_biotech_org_domain | LOOKS SAFE | LOOKS SAFE | 0 | None | PASS |
