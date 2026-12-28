#!/usr/bin/env python3
"""
HOLDLINE - Autonomous Internship & Placement Offer Verification Agent (OfferShield Engine)
Python standard library only. Works 100% offline. No paid APIs. Privacy-first.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import datetime
import hashlib
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import ssl
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path
from typing import Any, Callable

# Ensure clean UTF-8 output on Windows consoles (for Unicode symbols and Rupee sign)
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
DEMO_CASES_PATH = BASE_DIR / "demo_cases.json"
EVAL_CASES_PATH = BASE_DIR / "eval_cases.json"
EVAL_RESULTS_PATH = BASE_DIR / "eval_results.md"
OUTPUTS_DIR = BASE_DIR / "outputs"
CAMPUS_FINGERPRINTS_PATH = BASE_DIR / "campus_fingerprints.json"

VERDICTS = ("DO NOT PAY", "VERIFY FIRST", "LOOKS SAFE")

INVISIBLE_CHARS_RE = re.compile(r"[\u200B-\u200F\u202A-\u202E\u2060-\u206F\uFEFF\u00AD\u034F\u180E]")

FREE_MAIL_DOMAINS = {
    "gmail.com",
    "googlemail.com",
    "yahoo.com",
    "yahoo.co.in",
    "yahoo.in",
    "ymail.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "msn.com",
    "rediffmail.com",
    "icloud.com",
    "me.com",
    "protonmail.com",
    "proton.me",
    "aol.com",
    "mail.com",
    "gmx.com",
    "inbox.com",
}

ODD_TLDS = {
    "xyz", "top", "click", "buzz", "club", "tk", "ml", "ga", "cf", "gq",
    "icu", "vip", "pw", "work", "online", "site", "website", "space",
    "fun", "monster", "win", "bid", "loan", "shop", "rest", "cfd", "sbs",
}

URL_SHORTENERS = {
    "bit.ly", "tinyurl.com", "rb.gy", "cutt.ly", "is.gd", "shorturl.at",
    "t.co", "ow.ly", "tiny.cc",
}

NON_OFFICIAL_SITE_DOMAINS = FREE_MAIL_DOMAINS | URL_SHORTENERS | {
    "wa.me", "whatsapp.com", "chat.whatsapp.com", "api.whatsapp.com",
    "t.me", "telegram.me", "telegram.org", "forms.gle", "docs.google.com",
}

KNOWN_BRAND_DOMAINS: dict[str, list[str]] = {
    "tcs": ["tcs.com", "tata.com"],
    "infosys": ["infosys.com"],
    "wipro": ["wipro.com"],
    "accenture": ["accenture.com"],
    "cognizant": ["cognizant.com"],
    "capgemini": ["capgemini.com"],
    "hcl": ["hcltech.com", "hcl.com"],
    "techmahindra": ["techmahindra.com"],
    "ibm": ["ibm.com"],
    "google": ["google.com", "withgoogle.com"],
    "microsoft": ["microsoft.com"],
    "apple": ["apple.com"],
    "meta": ["meta.com", "fb.com"],
    "amazon": ["amazon.com", "amazon.in", "amazon.jobs"],
    "flipkart": ["flipkart.com"],
    "zoho": ["zoho.com", "zohocorp.com"],
    "deloitte": ["deloitte.com"],
    "oracle": ["oracle.com"],
    "adobe": ["adobe.com"],
    "paytm": ["paytm.com", "one97.com"],
    "razorpay": ["razorpay.com"],
    "swiggy": ["swiggy.com", "swiggy.in"],
    "zomato": ["zomato.com"],
    "freshworks": ["freshworks.com"],
    "nvidia": ["nvidia.com"],
    "intel": ["intel.com"],
    "cisco": ["cisco.com"],
    "qualcomm": ["qualcomm.com"],
    "samsung": ["samsung.com"],
    "atlassian": ["atlassian.com"],
    "salesforce": ["salesforce.com"],
    "goldman": ["gs.com", "goldmansachs.com"],
    "jpmorgan": ["jpmorgan.com", "jpmchase.com", "jpmorganchase.com"],
    "aicte": ["aicte-india.org", "aicte.gov.in"],
}

TIER1_HIGH_STIPEND_ROOTS = {
    "google.com", "withgoogle.com", "microsoft.com", "amazon.com", "amazon.in", "amazon.jobs",
    "adobe.com", "nvidia.com", "qualcomm.com", "intel.com", "atlassian.com", "salesforce.com",
    "gs.com", "goldmansachs.com", "jpmorgan.com", "jpmchase.com", "jpmorganchase.com",
    "oracle.com", "flipkart.com", "razorpay.com", "zoho.com", "zohocorp.com", "freshworks.com",
    "swiggy.com", "swiggy.in", "zomato.com", "phonepe.com", "cred.club", "postman.com",
    "browserstack.com", "meesho.com",
    "cisco.com", "ibm.com", "samsung.com", "apple.com", "meta.com", "uber.com",
    "paypal.com", "intuit.com", "vmware.com", "servicenow.com", "sprinklr.com",
    "deshaw.com", "tower-research.com",
}

LURE_DOMAIN_WORDS = {
    "hr", "career", "careers", "job", "jobs", "intern", "interns",
    "internship", "internships", "offer", "offers", "hiring", "portal",
    "verify", "onboarding", "desk", "cell", "official", "support",
    "recruitment", "recruit", "talent", "campus", "placement",
}

SPELLED_NUMBER_WORDS = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    "thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|lakh|lakhs|crore"
)

OFFER_CONTEXT_WORDS_RE = re.compile(
    r"\b(?:intern|internship|offer|job|placement|stipend|salary|company|hr|career|careers|"
    r"interview|role|position|selected|shortlisted|joining|onboarding|pay|fee|deposit|"
    r"upi|otp|aadhaar|aadhar|bank|whatsapp|telegram|rs|inr|rupees|rupai|rupaye|vpa|bond|tds|deduction|exe|credentials|payment|transaction|utr|cash|kattanam|seluthunga|cheque|passport|marksheet)\b",
    flags=re.IGNORECASE,
)


def _normalize_invisible(text: str) -> str:
    nfkc = unicodedata.normalize("NFKC", text)
    return INVISIBLE_CHARS_RE.sub("", nfkc)


def _collapse_spaced_letters(text: str) -> str:
    """Collapse obfuscated single-letter runs ('P a y f e e') and spaced digit runs ('2 0 0 0')."""
    def _join_run(match: re.Match[str]) -> str:
        return re.sub(r"[ \t._-]+", "", match.group(0))

    collapsed = re.sub(r"\b[A-Za-z](?:[ \t._-][A-Za-z]){2,}\b", _join_run, text)
    return re.sub(r"\b\d(?:[ \t]\d){2,}\b", lambda m: re.sub(r"[ \t]+", "", m.group(0)), collapsed)


def _deleet_words(text: str) -> str:
    """Normalize leetspeak tokens like 'f33', 'p4y', '0tp', 'ca$h' while leaving pure numbers and 'Rs2000' intact."""
    trans = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})

    def _fix_tok(match: re.Match[str]) -> str:
        tok = match.group(0)
        if re.match(r"^(?:rs|inr|re)\d+$", tok, flags=re.IGNORECASE):
            return tok
        if re.search(r"[A-Za-z]", tok) and re.search(r"[013457@$]", tok):
            return tok.translate(trans)
        return tok

    return re.sub(r"[A-Za-z0-9@$]{2,}", _fix_tok, text)


def _build_text_views(raw_text: str) -> tuple[str, list[str]]:
    clean = _normalize_invisible(raw_text)
    despaced = _collapse_spaced_letters(clean)
    deleeted = _deleet_words(despaced)
    views: list[str] = []
    for v in (clean, despaced, deleeted):
        if v not in views:
            views.append(v)
    return clean, views


def _clean_snippet(snippet: str, max_len: int = 130) -> str:
    cleaned = re.sub(r"\s+", " ", snippet).strip()
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3].rstrip() + "..."
    return cleaned


def _tight_clause_before(text: str, start_idx: int, lookback: int = 85) -> str:
    """Split on sentence boundaries and pivot words ('only/but/except/however') so 'no hidden fee, only Rs4999' never hides Rs4999, while 'never ask for OTP, Aadhaar, or registration fees' keeps its negation."""
    window_start = max(0, start_idx - lookback)
    prefix = text[window_start:start_idx]
    parts = re.split(r"[.!?\n;:]+|\b(?:only|but|except|however|just)\b", prefix, flags=re.IGNORECASE)
    return parts[-1].lower() if parts else ""


def _clause_before(text: str, start_idx: int, lookback: int = 90) -> str:
    window_start = max(0, start_idx - lookback)
    prefix = text[window_start:start_idx]
    parts = re.split(r"[.!?\n;]+", prefix)
    return parts[-1].lower() if parts else ""


def _has_negation_in_clause(clause: str, patterns: tuple[str, ...]) -> bool:
    return any(re.search(pat, clause, flags=re.IGNORECASE) for pat in patterns)


def _normalize_domain_leetspeak(value: str) -> str:
    return value.translate(str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t"}))


def _extract_domain_from_url(url: str) -> str:
    m = re.match(r"(?:https?://)?(?:www\.)?([A-Za-z0-9.-]+\.[A-Za-z]{2,})", url, flags=re.IGNORECASE)
    return m.group(1).lower() if m else ""


def _is_official_brand_domain(domain: str, official_roots: list[str]) -> bool:
    d = domain.lower()
    return any(d == root or d.endswith("." + root) for root in official_roots)


def _is_tier1_official_domain(domain: str) -> bool:
    d = domain.lower()
    return any(d == root or d.endswith("." + root) for root in TIER1_HIGH_STIPEND_ROOTS)


def _inspect_domain_suspicion(domain: str) -> str | None:
    d = domain.lower().strip(".")
    if not d or "." not in d:
        return None
    if d in FREE_MAIL_DOMAINS:
        return None
    if d == "forms.gle":
        return "shortened form link 'forms.gle' hides real destination and owner"
    if d in URL_SHORTENERS:
        return f"URL shortener '{d}' hides real destination"
    if d in {"wa.me", "whatsapp.com", "chat.whatsapp.com", "api.whatsapp.com", "t.me", "telegram.me", "telegram.org", "docs.google.com"}:
        return None

    parts = d.split(".")
    tld = parts[-1]
    if tld in ODD_TLDS:
        return f"odd/high-risk domain ending '.{tld}'"

    if len(parts) >= 3 and parts[-2] in {"co", "ac", "gov", "org", "edu", "net"} and len(parts[-1]) == 2:
        host_labels = parts[:-2]
    else:
        host_labels = parts[:-1]

    registrable = host_labels[-1] if host_labels else parts[0]
    full_host_joined = ".".join(host_labels)
    normalized_host = _normalize_domain_leetspeak(full_host_joined.replace("-", ""))

    for brand, official_roots in KNOWN_BRAND_DOMAINS.items():
        if _is_official_brand_domain(d, official_roots):
            continue
        if brand in full_host_joined.replace("-", "") or brand in normalized_host:
            return f"known brand '{brand}' used inside unofficial domain '{d}'"

    if registrable.count("-") >= 2:
        return f"multiple hyphens in domain '{d}'"

    if "-" in registrable:
        tokens = set(registrable.split("-"))
        if tokens & LURE_DOMAIN_WORDS:
            return f"hyphenated hiring-style domain '{d}'"

    if re.search(r"[a-z]\d[a-z]", registrable) or re.search(r"\d{2,}", registrable):
        return f"numbers/lookalike digits in domain '{d}'"

    return None


def _parse_amount(num_str: str, multiplier_word: str | None = None) -> float | None:
    cleaned = num_str.replace(",", "").strip()
    try:
        val = float(cleaned)
    except ValueError:
        return None
    if multiplier_word:
        mw = multiplier_word.lower()
        if mw == "k":
            val *= 1000.0
        elif mw in {"lakh", "lakhs", "lac", "lacs"}:
            val *= 100000.0
    return val


def is_non_offer_input(clean_text: str) -> bool:
    """Detect empty, emoji-only, or gibberish text that lacks readable offer or scam structure."""
    stripped = clean_text.strip()
    if not stripped:
        return True
    despaced = _collapse_spaced_letters(stripped)
    deleeted = _deleet_words(despaced)
    for variant in (stripped, despaced, deleeted):
        if re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", variant):
            return False
        if re.search(r"(?:https?://|www\.)\S+", variant, flags=re.IGNORECASE):
            return False
        if OFFER_CONTEXT_WORDS_RE.search(variant) or re.search(r"\b(?:payfee|anydesk|teamviewer|apk|rupai|roobai|rupaye)\b", variant, flags=re.IGNORECASE):
            return False
    alpha_chars = re.findall(r"[A-Za-z\u0B80-\u0BFF\u0900-\u097F]", stripped)
    words_2plus = re.findall(r"[A-Za-z\u0B80-\u0BFF\u0900-\u097F]{2,}", stripped)
    if len(alpha_chars) < 12 or len(words_2plus) < 4:
        return True
    return len(words_2plus) < 8


def _detect_fee_evidence(clean_text: str, views: list[str]) -> str | None:
    """Check AICTE rule: any fee, payment, purchase, deposit, token, kit, course, training, tax, or cash charge."""
    fee_neg_pats = (
        r"\bno\s+(?:[A-Za-z]+\s+){0,4}?(?:fee|fees|charge|charges|deposit|cost|payment|transaction|remittance|bond|penalty|deduction|surety|assurance|contribution|goodwill|handling|courier|caution|advance|token|earnest)\b",
        r"\bzero\s+(?:[A-Za-z]+\s+){0,4}?(?:fee|fees|charge|charges|deposit|cost|payment|transaction|remittance|bond|penalty|deduction|surety|assurance|contribution|goodwill|handling|courier|caution|advance|token|earnest)\b",
        r"\bfree\s+of\s+(?:cost|charge|charges|surety)\b",
        r"\bfree\s+(?:company\s+)?laptop\b",
        r"\bfree\s+(?:training|course|certification)\b",
        r"\b(?:never|do\s+not|don't|does\s+not|doesn't|not)\s+(?:ask|asks|charge|charges|collect|collects|require|requires|demand|demands|pay|pays)\b",
        r"\bwithout\s+(?:any\s+)?(?:fee|fees|charge|charges|deposit|payment)\b",
        r"\b(?:charges?|fees?)\s*[:\-]\s*(?:nil|none|zero|0|na|n/a)\b",
        r"\bcompany\s+(?:bears|pays|covers|handles)\b",
        r"\bpaid\s+by\s+(?:the\s+)?(?:company|employer)\b",
        r"\bin[- ]?charge\b",
        r"\bno\s+cost\b",
        r"\bfree\s+(?:company\s+)?(?:laptop|headset|chair|software|antivirus|vpn|kit)\b",
        r"\b(?:company|employer|we)\s+(?:will\s+)?provide(?:s|d)?\b|\bprovided\s+by\s+(?:the\s+)?(?:company|employer)\b|\blaptop\s+(?:will\s+be\s+)?provided\b",
        r"\b(?:company|employer|we|firm|organization)\s+(?:will\s+|shall\s+)?(?:bear|bears|cover|covers|fund|funds|sponsor|sponsors|reimburse|reimburses|pay|pays)\b",
        r"\b(?:company|employer|we|hr|payroll)\s+(?:will\s+)?(?:remit|process|credit|disburse|release)\s+(?:your\s+)?(?:monthly\s+)?(?:stipend|salary|allowance)\b",
        r"\b(?:stipend|salary|allowance)\s+(?:payment|transfer|disbursement)\s+(?:will\s+be|is)\s+(?:credited|processed|made|paid)\b",
        r"\b(?:statutory|government|govt)\s+(?:[A-Za-z]+\s+){0,2}?deduction\b",
        r"\bwill\s+be\s+reimbursed\b|\breimbursed\s+to\s+(?:you|the\s+intern|candidates?)\b",
        r"\b(?:travel|relocation|commute|conveyance|internet|broadband)\s+(?:charges?|expenses?|allowance)\s+(?:will\s+be\s+|are\s+)?reimburs(?:ed|able)\b",
    )

    # Patterns ordered from specific payment/purchase/fee demands to broader currency-send demands
    # Tuple of (pattern, tag) where tag "bare_slash" applies an extra check so "Stipend amount 25,000/-" is never flagged.
    fee_patterns: list[tuple[str, str]] = [
        # 1. Explicit payment/transfer/wire/hand over/clear dues/top up/recharge/remit/settle/invest/send + currency/number/k-suffix/spelled
        (rf"(?:pay|paying|wire(?:\s+transfer)?|wiring|hand\s+over|handing\s+over|clear(?:\s+(?:the|your|pending))?\s+dues|top[- ]?up(?:\s+(?:the|your|our)?\s*wallet)?|recharge|recharging|contribute|contributing|transfer(?:\s+amount)?|transferring|make\s+(?:a\s+)?payment(?:\s+of)?|remit|remitting|settle(?:\s+invoice)?|invest|investing|send|sending|deposit|depositing|submit\s+payment|lend|lending|loan|advance|advancing)\s+(?:just\s+|only\s+|us\s+|me\s+)?(?:a\s+|an\s+|the\s+)?(?:rs\.?|inr|re\.?|₹|\$)\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*(?:k|/-|only))?(?:\s+[A-Za-z]+){{0,2}}", "std"),
        (r"(?:pay|paying|wire(?:\s+transfer)?|wiring|hand\s+over|handing\s+over|clear(?:\s+(?:the|your|pending))?\s+dues|top[- ]?up(?:\s+(?:the|your|our)?\s*wallet)?|recharge|recharging|contribute|contributing|transfer(?:\s+amount)?|transferring|make\s+(?:a\s+)?payment(?:\s+of)?|remit|remitting|settle(?:\s+invoice)?|invest|investing|send|sending|deposit|depositing|lend|lending|loan|advance|advancing)\s+(?:just\s+|only\s+|us\s+|me\s+)?[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*(?:rupees?|inr|rs\.?|₹|rupai|roobai|roopa|rupaye|rupaya|k\b|/-|only\b)", "std"),
        (r"\b(?:pay|paying|wire(?:\s+transfer)?|wiring|hand\s+over|handing\s+over|remit|remitting|contribute|invest|recharge|recharging|top[- ]?up|lend|lending|loan)\s+(?:just\s+|only\s+|us\s+|me\s+)?(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*(?:rupees?|rs\.?|inr|₹)?\b(?!\s*(?:batch|passout|pass-out|students|graduates|candidates|cohort|resumes|copies|days?|weeks?|months?|years?|hrs?|hours?|mins?|minutes?|%|percent))", "std"),
        (r"\b(?:send|sending|transfer|transferring|deposit|depositing|advance|advancing|deduct|deductible)\s+(?:just\s+|only\s+|us\s+|me\s+|of\s+)?[1-9]\d{2,}(?:,\d+)*(?:\.\d+)?\b(?!\s*(?:batch|passout|pass-out|students|graduates|candidates|cohort|resumes|copies|days?|weeks?|months?|years?|hrs?|hours?|mins?|minutes?|%|percent))", "std"),
        (r"\b(?:deductible|deducted\s+upfront|payable\s+upfront)\s+(?:of\s+|amount\s+)?(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*(?:k|/-))?|\b(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*(?:k|/-))?\s+(?:payable\s+upfront|upfront\b|deductible\b)", "std"),
        (rf"(?:pay|paying|wire|send|sending|transfer|contribute|remit|deposit|invest|lend|advance)\s+(?:just\s+|only\s+|us\s+|me\s+)?(?:rs\.?|inr|₹)?\s*(?:(?:{SPELLED_NUMBER_WORDS})\s+){{1,6}}(?:rupees?|inr|rs\.?|rupai|roobai|rupaye|only)?", "std"),
        (rf"(?:amount\s+)?(?:(?:{SPELLED_NUMBER_WORDS})\s+){{1,6}}(?:rupees?|inr|rs\.?|rupai|roobai|rupaye)\s*(?:to\s+)?(?:pay|send|transfer|deposit|only|anuppunga|bhejo|kattunga|payable|required|mandatory)\b", "std"),
        # 2. Purchase / buy / enroll / take subscription / mandatory kit / uniform / ID card printing / paid training / typing software
        (r"(?:pay|contribute|transfer|remit|send|deposit)\s+(?:a\s+|an\s+|the\s+)?(?:refundable\s+|one-time\s+)?(?:[A-Za-z-]+\s+){0,6}?(?:fee|deposit|charge|charges)\s*(?:of\s*)?(?:rs\.?|inr|₹|\$)\s*\d[\d,]*(?:\.\d+)?(?:/-)?", "std"),
        (r"(?:purchase|buy|order)\s+(?:our\s+|the\s+|a\s+|an\s+)?(?:mandatory\s+)?(?:[A-Za-z-]+\s+){0,3}?(?:kit|course|training|software|tool|package|module|subscription|license|pass|bundle|uniform|blazer|lanyard|badge|id\s*card)(?:\s+(?:for\s+)?(?:rs\.?|inr|₹|\$)?\s*\d[\d,]*(?:\.\d+)?(?:\s*k|/-)?)?", "std"),
        (r"(?:pay|send|transfer|charge|deposit)\s+for\s+(?:a\s+|the\s+|your\s+)?(?:[A-Za-z-]+\s+){0,4}?(?:id\s*card(?:\s+printing)?|printing|uniform|badge|verification|kit|course|training|software|certificate|onboarding|registration|background\s+check)\b(?:\s+(?:rs\.?|inr|₹|\$)?\s*\d[\d,]*)?", "std"),
        (r"(?:enroll|enrol|join|register)\s+(?:in\s+|for\s+)?(?:paid|our\s+paid)\s+(?:training|course|program|internship|bootcamp|workshop)(?:\s+(?:rs\.?|inr|₹|\$)?\s*\d[\d,]*(?:\.\d+)?)?", "std"),
        (r"(?:take|buy|pay\s+for|get)\s+(?:a\s+|our\s+)?(?:monthly\s+|annual\s+|paid\s+)?subscription(?:\s+(?:of\s+|for\s+)?(?:rs\.?|inr|₹|\$)?\s*\d[\d,]*(?:\.\d+)?)?", "std"),
        # 3. Token amount / booking amount / caution money / DD / cheque / NEFT / IMPS / payment apps / payment links / QR / UPI / crypto / voucher
        (r"(?:pay|send|deposit|transfer|submit)\s+(?:a\s+|the\s+|your\s+)?(?:refundable\s+|initial\s+|one-time\s+)?(?:token\s+amount|token\s+money|booking\s+amount|seat\s+booking|slot\s+booking|caution\s+money|caution\s+deposit|security\s+amount|advance\s+amount)", "std"),
        (r"\b(?:clear\s+(?:your\s+|the\s+|pending\s+)?dues|top[- ]?up\s+(?:your\s+|the\s+|our\s+)?wallet|recharge\b[^.\n]{0,35}\b(?:to\s+activate|wallet|account)|hand\s+over\s+cash|wire\s+(?:money|funds|transfer))\b", "std"),
        (r"\b(?:bring|submit|issue|draw|make|send|prepare|hand\s+over|deposit|give|deliver|arrange)?\s*(?:a\s+|an\s+|the\s+)?(?:dd|demand\s+draft|cheque|cashier'?s\s+check|banker'?s\s+cheque|pay\s+order)\s+(?:of\s+|for\s+|worth\s+)?(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*(?:k|/-))?(?:\s+in\s+(?:company(?:'s)?|favor|favour)\s+name)?|\b(?:dd|demand\s+draft|cheque|pay\s+order)\s+in\s+(?:company(?:'s)?|favor|favour)\s+(?:of|name)\b", "std"),
        (r"\b(?:neft|imps|rtgs|upi)\s+(?:karo|kijiye|kiya|pannunga|panunga|pannungo|kattu|kattunga|podu|podunga|send|transfer|pay|bhejo|bhejiye|jama\s+karo|of|for|amount)?\s*(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*(?:k|/-))?\b(?!\s*(?:%|percent|apps?|ids?|numbers?|pins?|accounts?|batch|students))", "std"),
        (r"\b(?:paytm|phonepe|phone\s+pe|gpay|google\s*pay|bhim)\s+(?:(?:karo|kijiye|kiya|pannunga|panunga|pannungo|kattu|kattunga|podu|podunga|send|transfer|pay|bhejo|bhejiye|jama\s+karo)\s+(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?|(?:rs\.?|inr|₹|\$)\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?|[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*(?:k\b|/-|only\b|to\s+))", "std"),
        (r"\b(?:rs\.?|inr|₹|\$)?\s*[1-9]\d{2,}(?:,\d+)*(?:\.\d+)?(?:\s*(?:k|/-))?\s+(?:via\s+|through\s+|by\s+|on\s+|using\s+)?(?:neft|imps|rtgs|paytm|phonepe|gpay|google\s*pay|bhim)\s+(?:karo|pannunga|panunga|kattu|kattunga|podu|bhejo|to\s+(?:hr|company|our|this|account))\b", "std"),
        (r"\b(?:payment\s+link|pay\s+link|razorpay\.me/\S+|rzp\.io/\S+|paytm\.me/\S+|phon\.pe/\S+|instamojo\.com/\S+|cashfree\.com/\S+|paypal\.me/\S+|buy\.stripe\.com/\S+)\b", "std"),
        (r"\b(?:pay|paying|send|sending|transfer|transferring|deposit|depositing|remit|buy|withdraw|convert)\s+(?:any\s+|some\s+|the\s+|[\d.,]+\s+)?(?:via\s+|through\s+|using\s+|by\s+|in\s+|to\s+)?(?:crypto(?:currency)?|usdt|btc|bitcoin|eth|ethereum|sol|solana|bnb|trx|tron|usdc|doge|ltc|xrp|tether|binance(?:\s+pay)?|metamask)\b", "std"),
        (r"\b(?:crypto\s+wallet|send\s+usdt|pay\s+in\s+(?:crypto|bitcoin|usdt)|(?:crypto(?:currency)?|usdt|btc|bitcoin|eth|ethereum)\s+(?:to\s+)?(?:our\s+|this\s+|the\s+|a\s+)?(?:wallet|address))\b", "std"),
        (r"\bscan\s+(?:(?:this|the|below|attached|our|a)\s+)?(?:qr(?:\s+code)?|barcode|bar\s+code|payment\s+code|upi\s+code|code(?=\s*(?:pann?(?:u|unga|i|idu)|now|to\s+pay|\b)))\b(?!\s*(?:for\s+(?:attendance|bugs|vulnerabilities|issues|security)|snippet|base|repository|repo))|\b(?:qr(?:\s+code)?|barcode|bar\s+code|payment\s+code|upi\s+code)\s+scan\s*(?:pann?(?:u|unga|i|idu|idunga)|seiy?(?:u|unga)|karo|kijiye|and\s+(?:pay|send)|to\s+(?:pay|send|verify))?\b", "std"),
        (r"\b(?:upi\s+payment|verify\s+(?:your\s+)?upi[^.\n]{0,35}\b\d+|scan\s+(?:this\s+|the\s+|a\s+)?qr(?:\s+code)?\s+(?:to|and)\s+(?:pay|enter\s+(?:upi\s+)?pin|receive\s+(?:stipend|money|payment)|claim\s+stipend|verify\s+upi)|pay\s+(?:via|through|by)\s+qr)\b", "std"),
        (r"(?:amount\s+payable|payable\s+amount|total\s+payable|fee\s+payable)\s*[:\-]?\s*(?:rs\.?|inr|₹|\$)?\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|/-|upi(?:\s+accepted)?))?", "std"),
        (r"(?:refundable\s+)?(?:security|caution|registration|training|laptop|onboarding|verification|documentation|portal|booking)\s*(?:deposit|fee|fees|charge|charges|money|amount)?\s*(?:refunded\s+after\s+joining)?\s*[:\-]?\s*(?:of\s+)?(?:rs\.?|inr|₹|\$)?\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|/-))?", "std"),
        (r"\b(?:refundable\s+|security\s+|caution\s+)?deposit(?:\s+refunded(?:\s+after\s+joining)?)?\s*(?:of\s*|[:\-]\s*)\s*(?:rs\.?|inr|₹|\$)?\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|/-))?", "std"),
        (r"\b(?:pay|send|transfer)\s+(?:rs\.?|inr|₹|\$)?\s*\d[\d,]*(?:\.\d+)?\s*(?:towards|for|as)\s+(?:refundable\s+)?deposit\b", "std"),
        (r"(?:rs\.?|inr|₹|\$)\s*\d[\d,]*(?:\.\d+)?(?:/-)?\s*(?:only\s+)?(?:towards|for|as)?\s*(?:a\s+)?(?:refundable\s+)?(?:registration|training|security|laptop|kit|equipment|onboarding|verification|documentation|processing|portal|booking|slot|seat|admission|exam|interview|background\s+check|medical\s+test|certificate|admin|joining|caution|id\s*card|course(?:\s+material)?|software|subscription)[A-Za-z\s-]{0,30}?(?:fee|deposit|charge|charges|amount)?", "std"),
        (r"(?:refundable\s+)?(?:registration|training|security|laptop|kit|equipment|onboarding|verification|documentation|processing|portal|seat\s+booking|slot\s+booking|certificate|admin|joining|caution|id\s*card)\s*(?:and\s+[A-Za-z]+\s+){0,2}(?:fee|fees|deposit|charge|charges|money)\b", "std"),
        # Generalized "<item> charges / fees / deposit / dues / balance / cost / expense <amount>" + liability verbs + seat/slot booking + purchase + deductions + bond + tax + mandatory pay
        (r"\b(?:clear|settle|reimburse|share|split|bear|cover|fund|finance|sponsor|contribute(?:\s+towards)?)\s+(?:the\s+|your\s+|our\s+|an?\s+|any\s+)?(?:outstanding\s+|pending\s+|remaining\s+|partial\s+|initial\s+|starter\s+|onboarding\s+|document\s+|training\s+|certification\s+|medical\s+|course\s+)?(?:[A-Za-z-]+\s+){0,3}?(?:balance|dues?|costs?|expenses?|kit|processing|certification|training|onboarding|verification|medical|background\s+check|amount|fees?|charges?|bill|invoice)\b[^.\n]{0,25}?(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*(?:k|/-|only))?\b(?!\s*(?:%|percent|batch|passout|pass-out|students|employees|interns|people|members|positions|openings|seats|months|weeks|days|years|hrs|hours|credits|marks|cgpa|gpa|words))", "std"),
        (r"\b(?:[A-Za-z-]+\s+){0,3}?(?:charges|fees|fee|deposit|dues|outstanding\s+balance|balance\s+(?:amount|due)|expenses?|costs?|penalt(?:y|ies))\s*(?:is|are|of|for|:|-)?\s*(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*(?:k|/-|only))?\b(?!\s*(?:%|percent|batch|passout|pass-out|students|employees|interns|people|members|positions|openings|seats|months|weeks|days|years|hrs|hours|credits|marks|cgpa|gpa|words))", "std"),
        (r"\bbook\s+(?:your\s+|the\s+|a\s+)?(?:seat|slot|spot)\b[^.\n]{0,35}\b(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?", "std"),
        (r"\b(?:pay|paying|send|sending|transfer|transferring|deposit|depositing|remit|remitting|wire|wiring)\s+(?:money|funds|cash|payment|fee|amount|rs\.?|inr|₹|\$)?\s*(?:to|on|via|at)\s+(?:this\s+|the\s+|our\s+|hr\s+|company\s+|below\s+|vpa\s+|upi\s+id\s+)?(?:mobile(?:\s*(?:no\.?|number))?\s*[:\-]?\s*\d{6,}|phone(?:\s*(?:no\.?|number))?\s*[:\-]?\s*\d{6,}|account(?:\s*(?:no\.?|number))?\s*[:\-]?\s*\d{5,}|a/c(?:\s*no\.?)?\s*[:\-]?\s*\d{5,}|vpa\b|\S+@[A-Za-z0-9_-]{2,}\b(?!\.[A-Za-z0-9-]))", "std"),
        (r"\b(?:vpa|upi\s*(?:id|handle))\s*[:\-]?\s*[A-Za-z0-9._-]{2,}@[A-Za-z0-9_-]{2,}\b(?!\.[A-Za-z0-9-])", "std"),
        (r"\b[A-Za-z0-9._-]{2,}@(?:okaxis|okhdfcbank|okicici|oksbi|paytm|ybl|ibl|axl|upi|apl|ptyes|ptaxis|pthdfc|ptsbi|barodampay|kotak|federal|indus|sliceaxis|jupiteraxis|fam|fampay|ikwik|pingpay|waaxis|wahdfcbank|wasbi|waicici)\b(?!\.[A-Za-z0-9-])", "std"),
        (r"\b(?:first\s+(?:\d+\s+)?months?(?:'s)?\s+)?(?:stipend|salary|pay|earnings?)\s+(?:will\s+be\s+|is\s+)?deducted\b[^.\n]{0,30}\b(?:fee|charge|charges|deposit|training|security|registration|kit)\b", "std"),
        (r"\b(?:salary|stipend|pay)\s+deduction\b[^.\n]{0,20}\b(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?", "std"),
        (r"\b(?:bond\s+(?:amount|money|deposit|cheque|fee|security)|security\s+bond|training\s+bond|employment\s+bond)\s*(?:of\s*|for\s*|[:\-]\s*)?(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\b(?!\s*(?:years?|months?|weeks?|days?))", "std"),
        (r"\b(?:sign\s+(?:a\s+|an\s+)?bond|bond\s+agreement)\b[^.\n]{0,40}\b(?:pay|cheque|dd|penalty|rs\.?|inr|₹|\$|[1-9]\d{2,})", "std"),
        (r"\b(?:pay\s+(?:a\s+)?penalty|penalty\s*(?:of|amount|is|charges?)?\s*[:\-]?\s*(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?)\b", "std"),
        (r"\b(?:tds|gst|tax|insurance\s+premium|medical\s+premium|policy\s+premium|pf\s+contribution|provident\s+fund|esi\s+contribution|epf)\b[^.\n]{0,25}\b(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*(?:pay|paying|payable|upfront|before|first|now|required|mandatory|compulsory)\b", "std"),
        (r"\b(?:purchase|buy|order|avail)\b[^.\n]{0,45}\b(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*(?:mandatory|compulsory|required|upfront|only|pay)\b|\b(?:mandatory|compulsory)\s+(?:to\s+)?(?:purchase|buy|order|pay)\b|\b(?:[A-Za-z-]+\s+){1,4}(?:purchase|buying|lamination)\s*(?:of\s*)?(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\b", "std"),
        (r"\b(?!(?:[A-Za-z-]+\s+){0,3}?(?:stipend|salary|remuneration|compensation|ctc|package)\b)(?:[A-Za-z-]+\s+){1,4}?(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*(?:k|/-))?\s+(?:pay|paying|payable\s+upfront|mandatory|compulsory)\b", "std"),
        # 4. 18% GST / tax / cash / gift card / voucher / cheque return excess / invoice
        (r"(?:pay|send|transfer|deposit)\s+(?:in\s+)?cash(?:\s+no\s+receipt)?\b", "std"),
        (r"(?:pay|paying|send|deposit|remit)?\s*\b\d+(?:\.\d+)?\s*(?:%|percent)\s*(?:gst|tds|tax|service\s+charge|commission)\b[^.\n]{0,30}\b(?:on\s+stipend|stipend|upfront|before\b|first\b|fee|charge|pay\b)", "std"),
        (r"\bsettle\s+(?:the\s+)?invoice\b", "std"),
        (r"\b(?:gift\s*(?:card|voucher|code)|(?:amazon|flipkart|google\s*play|steam|itunes|apple|myntra|paytm)\s*(?:gift\s*)?(?:wallet\s*)?(?:card|voucher|code)|voucher\s+code|redeem\s+code)\b[^.\n]{0,45}\b(?:share|send|buy|purchase|give|enter|submit|provide|anuppunga|pannunga|kudunga|bhejo|dijiye|rs\.?|inr|₹|\$|\d)", "std"),
        (r"\b(?:buy|purchase|share|send|give|get)\s+(?:a\s+|an\s+|the\s+)?(?:gift\s*(?:card|voucher)|(?:amazon|flipkart|google\s*play|steam|itunes)\s*(?:gift\s*)?(?:wallet\s*)?(?:card|voucher|code)|wallet\s+code|voucher\s+code|redeem\s+code)\b", "std"),
        (r"\bdeposit\s+(?:a\s+|the\s+|this\s+)?cheque\b|\b(?:return|send\s+back|refund)\s+(?:the\s+)?excess\b", "std"),
        # 5. Tanglish & Hindi send/pay currency & cash/paise phrases + spaced/spelled via app
        (rf"\b(?:\d[\d,]*(?:\.\d+)?\s*k?|(?:{SPELLED_NUMBER_WORDS})(?:\s+(?:{SPELLED_NUMBER_WORDS})){{0,2}})\s*(?:rupai|roobai|roopa|rupaye|rupaya|rupees?|rs\.?|inr|paise|paisa|cash|amount|money|mattum|matum)?\s*(?:selavu\s+pann?(?:unga|u)|spend\s+pann?(?:unga|u)|(?:send|pay|transfer|share|deposit|remit)\s+(?:pann?(?:unga|ngo|idu|idunga|u|um)|seiy?(?:unga|anum|u)?|sei)|anupp?(?:unga|u)|katt?(?:unga|u)|pod?(?:unga|u)|kud?(?:unga|u)|kod?(?:unga|u)|bhej\s*do|bhejo|bhejiye|jama\s+karo|dijiye|dena\s+padega)\b", "std"),
        (r"\b(?:rs\.?|inr|₹|\$)\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*k)?\s*(?:only|mattum)?\s*(?:transfer|send|pay|deposit|remit|share|spend)\s*(?:pann?(?:unga|ngo|idu|idunga|u|um)|seiy?(?:unga|anum|u)?|karo|kijiye|dijiye)?\b", "std"),
        (r"\b[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*(?:k\s+)?(?:rupees?|inr|rs\.?|₹|rupai|roobai|rupaye)\s*(?:send|pay|transfer|deposit|remit|payable|upfront)\b", "std"),
        (r"\b(?:money|paise|paisa|cash|amount|funds|rupaye|rupai|roobai|roopa|rupees?|rs\.?|inr|₹)\s+(?:(?:send|pay|transfer|share|deposit|remit)\s+(?:pann?(?:unga|ngo|idu|idunga|u|um)|seiy?(?:unga|anum|u)?|karo|kijiye)|bhej\s*do|bhejo|bhejiye|jama\s+karo|karo|kijiye|dijiye|dena\s+padega|kud?(?:unga|u)|kod?(?:unga|u)|anupp?(?:unga|u)|katt?(?:unga|u)|pod?(?:unga|u)|selavu\s+pann?(?:unga|u))\s+(?:just\s+|only\s+)?(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*k?\b", "std"),
        (rf"\b(?:{SPELLED_NUMBER_WORDS})(?:\s+(?:{SPELLED_NUMBER_WORDS})){{0,4}}\s+(?:rupees?|inr|rs\.?|rupai|roobai|rupaye|only)\b[^.\n]{{0,30}}\b(?:via|through|by|using|on|to)\s+(?:any\s+)?(?:app|upi|gpay|paytm|phonepe|wallet|account|link|qr)\b", "std"),
        (r"\b(?:anuppunga|anupunga|kattunga|podunga|kudunga|kodunga|bhej\s+do|bhejo|bhejiye|jama\s+karo)\s+(?:rs\.?|inr|₹)?\s*\d[\d,]*(?:\.\d+)?\s*k?\b", "std"),
        # 6. Bare amount/- / Rs.2k only / "just 999/- for confirmation" / "amount 2500/- mattum" (guarded against stipend labels)
        (r"\b(?:just|only|amount)\s*[:\-]?\s*(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*/-", "bare_slash"),
        (r"(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*/-\s*(?:only|mattum|matum|bas|bus|for\s+(?:confirmation|confirming|booking|seat|slot|registration|training|id|kit|card|verification|processing|activation|onboarding|deposit|join|joining|admission|exam|interview))\b", "bare_slash"),
        (r"\b(?:amount|pay|fee|charges?)\s*[:\-]?\s*(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*(?:/-)?\s*(?:mattum|matum)\b", "bare_slash"),
        (r"\b(?:rs\.?|inr|₹|\$)\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*k(?:\s*(?:only|mattum|matum|upfront|fee|deposit|registration|training|booking|confirmation))?\b", "bare_slash"),
        (r"\b(?:rs\.?|inr|₹|\$)\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*(?:only|mattum|matum)\b", "bare_slash"),
        # Round 5: Payment / transaction instructions without requiring amount; cash arrange/bring/keep/parents/borrow; EMI; monthly deduction/Tanglish salary cut; payment proof/UTR; link/website pay; blank cheque / stamp paper / agreement penalty
        (r"\b(?:do|make|complete|proceed\s+with|initiate|process|finish|remit|submit|send)\s+(?:the\s+|your\s+|this\s+|a\s+|an\s+)?(?:needful\s+|required\s+|pending\s+|initial\s+|onboarding\s+|confirmation\s+|seat\s+|slot\s+|registration\s+)?(?:payment|transaction|remittance)\b(?:\s+(?:of\s*)?(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*)?", "std"),
        (r"\b(?:remit|deposit|transfer|send)\s+(?:the\s+|your\s+)?(?:onboarding|registration|training|security|booking|caution|confirmation|initial|pending|required)\s+(?:amount|fee|fees|charges?|money|sum)\b", "std"),
        (r"\b(?:payment|fees?|kattanam|kattaṇam|money|amount|cash|emi|installment|instalment|advance|deposit|balance|dues|transaction|transfer)\s+(?:pann?(?:unga|ngo|idu|idunga|u|um)|seiy?(?:unga|anum|u)?|sei|katt?(?:unga|u|anum)|seluth?(?:unga|u|anum)|pod?(?:unga|u)|kud?(?:unga|u)|kod?(?:unga|u)|anupp?(?:unga|u)|karo|kijiye|bhejo|dijiye)\b|\b(?:pay|transfer|send|deposit|remit|settle|clear|spend)\s+(?:pann?(?:unga|ngo|idu|idunga|u|um)|seiy?(?:unga|anum|u)?|sei|karo|kijiye)\b", "std"),
        (r"\b(?:kattanam|kattaṇam)\b[^.\n]{0,25}\b(?:seluth?(?:unga|u|anum)|katt?(?:unga|u|anum)|kud?(?:unga|u)|kod?(?:unga|u)|anupp?(?:unga|u)|pann?(?:unga|u|idu))\b|\b(?:seluth?(?:unga|u|anum)|katt?(?:unga|u|anum))\s*(?:rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*\b|\b[1-9]\d*(?:,\d+)*\s*(?:rs\.?|inr|₹|rupees?|rupai)?\s*(?:kattitu|katti|seluthi|seluthitu)\b", "std"),
        (r"\b(?:cash|money|amount|funds|panam)\s+(?:ready\s+)?(?:vech?uko|vach?iko|vainga|pann?(?:u|unga|idu)|seiy?(?:u|unga)|keep|rakho|rakhna)\b|\bkeep\s+(?:[1-9]\d{2,}(?:,\d+)*|cash|money|funds|amount)\s+ready\b", "std"),
        (r"\b(?:bring|carry|arrange|get)\s+(?:along\s+)?(?:your\s+)?(?:rs\.?|inr|₹|\$)?\s*(?:[1-9]\d*(?:,\d+)*\s+)?(?:cash|money|funds)\b|\b(?:bring|carry|arrange)\s+(?:rs\.?|inr|₹|\$)?\s*[1-9]\d{2,}(?:,\d+)*\b(?!\s*(?:mah\b|students?|candidates?|interns?|copies|resumes?|photos?|minutes?|mins?|hrs?|hours?|days?|weeks?|seats?))", "std"),
        (r"\b(?:collect|ask|get|take|borrow)\b[^.\n]{0,25}\b(?:from\s+(?:your\s+)?(?:parents|father|mother|family|friends|relatives)|and\s+pay|to\s+pay)\b[^.\n]{0,25}\b(?:give|pay|send|transfer|deposit|submit|ready|hand\s+over|confirm|join)?\b|\bborrow\s+(?:money|cash|funds|it)?\s*(?:and|to)\s*(?:pay|send|transfer|deposit|join|confirm)\b", "std"),
        (r"\b(?:office\s+(?:ku|kku|la|le)?\s*(?:vandhu|vanthu|vandu)\s+)?(?:cash|money|panam|amount)\s*(?:kud?(?:u|unga)|kod?(?:u|unga))\b|\b(?:office\s+(?:ku|kku|la|le)?\s*vandhu)\b[^.\n]{0,25}\b(?:cash|money|pay|kodu|kudu|katt?(?:unga|u)|[1-9]\d{2,})", "std"),
        (r"\b(?:emi|installment|instalment)\b[^.\n]{0,25}\b(?:pay|pann?(?:u|unga|idu)|seiy?(?:unga|u)|first|1st|initial|upfront|monthly|deduct)\b|\b(?:first|1st|initial)\s+(?:emi|installment|instalment)\b", "std"),
        (r"\b(?:monthly|salary|stipend)\s+deduction\b|\bdeduction\s+(?:from|in|on)\s+(?:your\s+)?(?:stipend|salary)\b|\b(?:stipend|salary|pay|panam)\b[^.\n]{0,25}\b(?:pidi(?:chiduvaanga|ppaanga|pom|chu|panga)|cut\s+pann?(?:uvaanga|iduvaanga|idunga|u|unga)|deduct\s+pann?(?:uvaanga|iduvaanga|u|unga)|kuraipp?(?:aanga|om))\b", "std"),
        (r"\b(?:utr(?:\s+(?:no\.?|number|num|id))?|transaction\s+(?:id|no\.?|number|ref(?:erence)?|receipt|screenshot)|payment\s+(?:screenshot|receipt|proof|slip|ref(?:erence)?|id)|(?:fee|deposit|upi|transfer)\s+(?:screenshot|receipt|proof|slip|id)|(?:screenshot|receipt|proof|slip|ref(?:erence)?(?:\s*(?:no\.?|number|num|id))?)\s+(?:share|send|upload|submit|anupp?(?:u|unga|idu)|kod?(?:u|unga)|kud?(?:u|unga)|pann?(?:u|unga|idu)|bhejo|dijiye)|(?:share|send|upload|submit|give|anupp?(?:u|unga)|kod?(?:u|unga)|kud?(?:u|unga)|bhejo)\s+(?:the\s+|your\s+)?(?:payment\s+)?(?:screenshot|receipt|ref(?:erence)?\s+(?:no\.?|number|id)))\b|\breference\s*(?:no\.?|number|num|id)?\b[^.\n]{0,25}\b(?:kod?(?:u|unga)|kud?(?:u|unga)|anupp?(?:u|unga)|share|send|bhejo)\b[^.\n]{0,25}\b(?:payment|upi|transfer|transaction|gpay|phonepe|paytm|fee)\b", "std"),
        (r"\b(?:open|click)\s+(?:the\s+|this\s+)?(?:payment\s+)?link\b[^.\n]{0,30}\b(?:pay|amount|rs|inr|fee|pod?(?:u|unga)|pann?(?:u|unga)|katt?(?:u|unga)|bhejo|transfer|deposit)\b|\bamount\s+pod?(?:u|unga|anum)\b|\b(?:website|portal|link|app)\s*(?:la|le|ku|kku|poi|poyi|open\s+panni)\s*(?:pay|payment|katt?(?:u|unga)|seluth?(?:unga|u)|pod?(?:u|unga)|transfer|amount)\b|\bpoi\s+(?:pay|katt?(?:u|unga)|seluth?(?:unga|u)|transfer|send)\b", "std"),
        (r"\b(?:blank|signed|undated)\s+cheque\b|\b(?:stamp\s+paper|non[- ]judicial\s+stamp|rs\.?\s*\d+\s*stamp)\b[^.\n]{0,30}\b(?:bond|agreement|undertaking|indemnity|sign|kud?(?:u|unga)|kod?(?:u|unga))|\b(?:bond|undertaking)\b[^.\n]{0,20}\bstamp\s+paper\b|\b(?:bond|agreement)\b[^.\n]{0,25}\bpenalt(?:y|ies)\b|\bpenalt(?:y|ies)\b[^.\n]{0,20}\b(?:agreement|bond|leaving|break|clause)\b", "std"),
        # Round 6: Chit fund / scheme; confirm/accept panna amount; <role/other> account ku transfer/anuppu; commission/reference/TPO gift; cover/direct/immediate kodu/anuppu; extortion threats pay pannala; letter ku charge; ID/internet/electricity advance; generalized purchase+mandatory
        (r"\b(?:chit\s+fund|mlm|pyramid\s+scheme|pooling\s+scheme|lucky\s+draw)\b(?:\s*(?:of|amount|rs\.?|inr|₹|\$)?\s*[1-9]\d*(?:,\d+)*)?|\bchit\s*(?:rs\.?|inr|₹|\$)?\s*[1-9]\d+\b", "std"),
        (r"\b(?:confirm|accept|book|join|activate|complete|approve|process|secure|reserve|verify)\s+pann?(?:a|u|unga)\b[^.\n]{0,25}\b(?:amount|payment|fee|fees|charges?|money|cash|deposit|advance|rs\.?|inr|₹|\$)\b", "std"),
        (r"\b(?:manager|hr|personal|vera|different|another|other|alternate|private|sir|madam|mam|agent|company|our|my|this)\s+(?:account|a/c|acc)\s*(?:ku|kku|la|le|me|mein|to|pe|par)?\s*(?:transfer|anupp?(?:u|unga)|send|pay|deposit|katt?(?:u|unga)|pod?(?:u|unga)|seluth?(?:u|unga)|bhejo|karo)\b|\b(?:transfer|anupp?(?:u|unga)|send|pay|deposit|bhejo)\b[^.\n]{0,25}\b(?:manager|hr|personal|vera|different|another|alternate|private|sir|madam|agent)\s+(?:account|a/c|acc)\b|\b(?:personal|manager|agent|hr(?:'s)?|vera|different|another|private|individual)\s+(?:bank\s+)?(?:account|a/c|acc)\b|\b(?:account|a/c)\s+nu\s+solli\b[^.\n]{0,30}\b(?:account|a/c)\b", "std"),
        (r"\b(?:agent|broker|recruiter|consultan(?:t|cy)|middleman|mediator|coordinator|handler)\s+(?:commission|cut|fee|fees|charges?|share|percentage|%)\b|\bcommission\b[^.\n]{0,20}\b(?:rs\.?|inr|₹|\$|[1-9]\d{2,}|pay|kud?(?:u|unga)|kod?(?:u|unga)|send|deduct)\b", "std"),
        (r"\b(?:reference|referee|contact|coordinator|manager|hr|sir|madam|officer|agent)\s+(?:person\s+)?(?:ku|kku|to)\s+(?:pay|payment|give|kud?(?:u|unga)|kod?(?:u|unga)|anupp?(?:u|unga)|send|transfer|gift)\b", "std"),
        (r"\b(?:placement\s+officer|tpo|hr|manager|interviewer|director|coordinator|sir|madam)\b[^.\n]{0,20}\b(?:gift|voucher|hamper|token\s+of\s+appreciation|cash\s+gift)\b|\b(?:gift|voucher|gift\s+card)\b[^.\n]{0,25}\b(?:kod?(?:u|unga)|kud?(?:u|unga)|anupp?(?:u|unga)|pann?(?:u|unga)|share|send|buy|bhejo|give)\b", "std"),
        (r"\b(?:cover|envelope)\b[^.\n]{0,20}\b(?:vechu|vachu|podu|put)\b[^.\n]{0,20}\b(?:kod?(?:u|unga)|kud?(?:u|unga)|anupp?(?:u|unga)|send|bring|give|hand\s+over)\b|\bdirect(?:\s+aa|\s+ah)?\s+(?:vandhu|vanthu|vandu|come)\b[^.\n]{0,20}\b(?:kod?(?:u|unga)|kud?(?:u|unga)|pay|submit|katt?(?:u|unga))\b", "std"),
        (r"\b(?:ippo|ipo|immediate(?:ly)?|urgent(?:ly)?|today)\b[^.\n]{0,20}\b(?:anupp?(?:u|unga)|katt?(?:u|unga)|seluth?(?:u|unga)|transfer\s*(?:pann?(?:u|unga))?|bhejo|pay)\b(?!\s*(?:resume|cv|portfolio|documents?|docs)\b)", "std"),
        (r"\b(?:offer\s+cancel|cancel\s+offer|warning|blacklist(?:ed)?|police(?:\s+action|\s+case|\s+complaint|\s+threats?)?|legal\s+(?:action|notice|case|threats?)|court|family|parents|college|principal|hod)\b[^.\n]{0,35}\b(?:pay(?:\s+(?:pann?(?:a|ala|ati|atti|unga)|katt?(?:ala|ati)|anuppala|seluthala|podala|kodukkala))?|payment|fee|dues|katt?(?:a|ala|ati|u)|seluth?(?:a|ala|ati|u)|clear|deposit)\b|\b(?:pay(?:\s+pann?(?:a|ala|ati|atti|unga))?|payment|fee|katt?(?:a|ala|ati|u))\b[^.\n]{0,35}\b(?:offer\s+cancel|cancel(?:led|ed)?|blacklist(?:ed)?|police|legal\s+action|warning|family|parents|college)\b", "std"),
        (r"\b(?:final\s+call|last\s+warning)\b[^.\n]{0,25}\b(?:payment|pay|fee|deposit|confirmation\s+amount|katt?(?:u|unga)|pann?(?:u|unga)|anupp?(?:u|unga))\b", "std"),
        (r"\b(?:offer|relieving|experience|internship|completion|joining|appointment|confirmation|bonafide|recommendation)\s+(?:letter|certificate|doc(?:ument)?)\s*(?:ku|kku|la|le|for|to\s+get|issue)?\s*(?:amount|pay|charge|charges|fee|fees|money|payment|cost|rs\.?|inr|₹|[1-9]\d*|kod?(?:u|unga)|kud?(?:u|unga)|katt?(?:u|unga)|pann?(?:u|unga)|seluth?(?:u|unga))\b|\b(?:pay|charge|fee|amount)\s+for\s+(?:offer|relieving|experience|completion|joining|appointment)\s+(?:letter|certificate)\b", "std"),
        (r"\b(?:[A-Za-z0-9/-]+\s+){1,4}?(?:purchase|buying|procure|procurement)\b[^.\n]{0,25}\b(?:mandatory|compulsory|required|must|needed|for\s+wfh|wfh)\b|\b(?:mandatory|compulsory|required|must)\s+(?:to\s+)?(?:purchase|buy|order|procure|subscribe)(?:\s+(?:item|kit|any))?|\b(?:software(?:\s+license)?|license|antivirus|vpn|headset|chair|desk|router|wifi|modem|dongle|webcam|mic|microphone|kit|uniform|id\s*card|equipment|hardware|device|course|training|subscription|pass|coupon|voucher)\s+(?:purchase|buy|buying|order|procure|procurement)\b|\b(?:purchase|buy|order|procure)\s+(?:your\s+own\s+|a\s+|the\s+|our\s+|mandatory\s+|compulsory\s+)?(?:[A-Za-z-]+\s+){0,2}?(?:headset|chair|desk|router|wifi|modem|dongle|webcam|mic|microphone|laptop|pc|computer|antivirus|vpn|software|tool|license|subscription|kit|uniform|id\s*card|coupon|pass|voucher|badge|welcome\s+pack|starter\s+pack|equipment|hardware|device)\b(?:\s+from\s+(?:this\s+|the\s+|our\s+|above\s+)?link\b)?", "std"),
        (r"\b(?:internet\s+bill|wifi\s+bill|broadband\s+bill|electricity(?:\s+bill)?|utility\s+bill|maintenance|id\s*card|uniform|seat|slot|registration|training|security|caution|onboarding|verification|documentation|processing|laptop|equipment|portal|booking|background\s+check|medical|exam|admission)(?:\s*(?:ku|kku|la|le|for|towards))?\s+(?:advance|deposit|fee|fees|charge|charges)\b", "std"),
        # Safety Net v1 Round 2: Demand draft / third-party vendor pay / refundable hold / <job-item> value deposit
        (r"\b(?:bring|submit|issue|give|send|get|carry|make|prepare)\s+(?:a\s+|an\s+|the\s+)?(?:demand\s+draft|dd|pay\s+order|banker'?s\s+cheque)\b|\b(?:demand\s+draft|dd)\b[^.\n]{0,35}\b(?:favouring|in\s+favour\s+of|payable\s+to|training\s+partner|partner)\b", "std"),
        (r"\b(?:book|reserve|confirm|lock|secure)\b[^.\n]{0,40}\b(?:with|using|via|by)\s+(?:a\s+|an\s+|the\s+)?(?:refundable\s+|temporary\s+|security\s+)?(?:hold|booking|seat|token|caution|induction|registration|verification)\s+(?:amount|sum|money|fund|balance|fee|deposit)\b|\b(?:refundable\s+)?(?:hold\s+amount|caution\s+value)\b", "std"),
        (r"\b(?:pay|paying|remit|transfer|send|settle(?:\s+with)?)\s+(?:the\s+|a\s+|our\s+|any\s+)?(?:vendor|supplier|partner|training\s+partner|agency|merchant|seller|coordinator|third[- ]?party|agent|trainer|courier|delivery)\b(?:\s+directly)?(?:\s+for\s+[^.\n]{1,45})?|\b(?:deposit|pay|transfer|send|move)\s+(?:the\s+|your\s+)?(?:uniform|kit|starter(?:\s+pack)?|caution|hold|badge|id\s*card|laptop|equipment|verification|onboarding|processing|welcome\s+pack)\s+(?:value|amount|cost|price|fee|deposit)\b", "std"),
        # Round 3 Safety Net v1+ generalizations: float/park amounts to desk/partner account, test/penny transaction, surety/goodwill/assurance/hospitality/handling/courier charges
        (r"\b(?:float|floating|park|parked|parking|route|routing|shift|shifting|move|moving|nudge|nudging|flick|flicking|send|sending|transfer|transferring|deposit|depositing|remit|remitting|pay|paying)\s+(?:just\s+|only\s+|a\s+|an\s+|the\s+|small\s+)?(?:(?:rs\.?|inr|re\.?|₹|\$)\s*)?[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*k?\s+(?:to|into|in|towards|for)\s+(?:the\s+|a\s+|an\s+|our\s+|my\s+|this\s+)?(?:[A-Za-z-]+\s+){0,2}?(?:account|a/c|acc|desk|wallet|handle|number|partner|coordinator|handler|escrow)\b", "std"),
        (r"\b(?:float|floating|park|parked|parking)\s+(?:just\s+|only\s+|your\s+|the\s+|this\s+|a\s+|an\s+)?(?:(?:rs\.?|inr|₹|\$)\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*k)?|[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*(?:k\b|rupees?|inr|rs\.?|₹|only|into|to|with)|(?:surety|assurance|goodwill|contribution)\s+(?:amount|sum|money|fund|deposit)|(?:caution|security|hold|booking|starter|assurance)\s+(?:amount|money|sum|fund|deposit|value)|money|funds|deposit|surety|assurance)\b|\b(?:amount|money|sum|fund|funds|deposit|surety|assurance|goodwill|contribution|value)\b[^.\n]{0,25}\b(?:is|are|be|gets?|stays?|remains?)\s+parked\b", "std"),
        (r"\b(?:tiny|small|nominal|token|test|penny|micro|dummy|sample|minimal)\s+(?:test\s+)?(?:transaction|transfer|payment|deposit|debit|charge)\b|\btest\s+(?:transaction|transfer|payment|deposit)\b", "std"),
        (r"\b(?:(?:small|tiny|nominal|token|minimal|refundable)\s+)?(?:surety|assurance(?:\s+(?:amount|sum|money|fund|deposit))?|goodwill\s+gesture|hospitality\s+(?:contribution|charge|charges|fee|fees)|handling\s+(?:charges?|fee|fees)|courier\s+(?:charges?|fee|fees)|dispatch\s+(?:charges?|fee|fees)|logistics\s+(?:charges?|fee|fees))\b", "std"),
        (r"\b(?:pay|paying|transfer|transferring|send|sending|remit|remitting|deposit|depositing|clear|settle)\b[^.\n]{0,35}\b(?:to|for)\s+(?:the\s+|a\s+|our\s+)?(?:courier(?:\s+partner)?|delivery\s+partner|dispatch\s+partner|logistics\s+partner|desk\s+account)\b", "std"),
        # Round 4 generalizations: wire/send processing/named amount, bridge-gap advance / adjusted month one, welcome/appreciation gesture, refundable caution collected, 1-rupee / penny-drop verification
        (r"\b(?:wire|wiring|remit|remitting|transfer|transferring|send|sending|pay|paying|deposit|depositing|float|floating|park|parking|move|moving|route|routing)\s+(?:the\s+|a\s+|an\s+|your\s+|this\s+|any\s+|our\s+)?(?:[A-Za-z-]+\s+){0,2}?(?:processing|onboarding|verification|registration|documentation|admin|administration|courier|handling|booking|seat|slot|kit|starter|welcome|caution|assurance|surety|goodwill|hospitality|token|service|confirmation|security|activation|refundable|nominal|small)\s+(?:amount|sum|money|fund|funds|fee|fees|charge|charges|deposit|cost|value|advance)\b", "std"),
        (r"\b(?:wire|wiring|transfer|transferring|remit|remitting|send|sending)\b[^.\n]{0,40}\b(?:to|into)\s+(?:the\s+|an?\s+|any\s+)?(?:account|a/c|acc|desk|wallet|vpa|upi|handle)\s+(?:shared|given|sent|provided)\b", "std"),
        (r"\b(?:bridge(?:\s+(?:the|this|a))?\s+gap)\b[^.\n]{0,35}\b(?:advance|amount|sum|money|fund|funds|deposit|payment|contribution|rs\.?|inr|₹|\$|[1-9]\d*)\b|\b(?:small|tiny|nominal|initial|bridge|temporary|refundable)\s+advance\b[^.\n]{0,45}\b(?:adjust(?:ed|able)?|deduct(?:ed)?|recover(?:ed)?|return(?:ed)?|refund(?:ed)?|settled|month\s+(?:one|1|first)|salary|stipend|first)\b", "std"),
        (r"\b(?:welcome|goodwill|token|onboarding|appreciation|courtesy|induction|activation|confirmation|hospitality|joining|starter)\s+(?:gesture|contribution|surety|assurance)\b", "std"),
        (r"\b(?:refundable|adjustable|returnable|temporary|security|initial|nominal|one[- ]time)\s+(?:caution|surety|assurance|hold|escrow|guarantee)\b|\b(?:caution|surety|assurance|hold\s+amount|booking\s+amount|fee|deposit)\b[^.\n]{0,30}\b(?:collected|taken|charged|deducted|recovered|retained)\s+(?:from\s+)?(?:candidates?|students?|interns?|trainees?|applicants?|freshers?|new\s+joiners?|every\s+(?:trainee|intern|candidate|student))\b", "std"),
        (r"\b(?:one|two|five|ten|hundred|1|2|5|10)[- ]?rupees?\s+(?:verification|test|token|penny|micro|confirm(?:ation)?|mapping|activation|transfer|payment|transaction|deposit|debit|charge)\b|\b(?:penny[- ]?drop|micro[- ]?deposit|1[- ]?rs)\s+(?:verification|test|mapping|check)\b", "std"),
        # Round 5 generalizations: seed/fund account with amount/token, earnest/token amount, paid mentor circle / club / plan gating
        (r"\b(?:seed|fund|prime|initiali[sz]e|charge|credit|load|top[- ]?up|activate)\s+(?:your\s+|the\s+|this\s+|an?\s+)?(?:account|profile|wallet|card|id|handle)\s+(?:with|by|using)\s+(?:a\s+|an\s+|the\s+|any\s+|small\s+|nominal\s+)?(?:[A-Za-z-]+\s+){0,2}?(?:amount|sum|money|fund|funds|deposit|token|earnest|balance|credits?|rs\.?|inr|₹|\$|[1-9]\d*)\b", "std"),
        (r"\b(?:token|earnest|seed)\s+(?:amount|sum|money|fund|deposit)\b", "std"),
        (r"\b(?:join|enroll|enrol|register(?:\s+for)?|subscribe(?:\s+to)?|unlock|upgrade\s+to|enter|activate|buy|purchase|get|take)\s+(?:in\s+|into\s+|for\s+|to\s+)?(?:a\s+|the\s+|an\s+|our\s+)?paid\s+(?:[A-Za-z0-9-]+\s+){0,2}?(?:circle|club|plan|tier|pass|group|community|cohort|batch|track|training|course|mentor\w*|coaching|membership|subscription|bootcamp|workshop|module|portal|access)\b|\b(?:paid|our\s+paid)\s+(?:mentor\w*|coaching\s+)?(?:circle|club|membership|subscription|training|course|plan|tier|cohort|bootcamp|workshop)\b", "std"),
        # Round 6: named processing/activation/onboarding/caution/security/training/refundable amount with rupee figure, and Hinglish payment-app karo/bhejo/de do
        (r"\b(?:processing|activation|onboarding|caution|security|training|refundable|registration|enrol+ment|joining|confirmation|verification|kit|badge|starter|welcome|induction|documentation|handling|assurance|earnest|token|surety|goodwill|hospitality|service)\s+(?:amount|sum|money|charge|charges|fee|fees|value|deposit|cost|payment)\b[^.\n]{0,35}(?:rs\.?|inr|₹|\$)\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?|\b(?:fully\s+)?refundable\b[^.\n]{0,25}\bwith\s+(?:first|1st)\s+salary\b", "std"),
        (r"(?:[1-9]\d*(?:,\d+)*\s*(?:rs\.?|inr|rupees?|rupai|rupaye|₹|/-)\s+)?\b(?:paytm|gpay|google\s*pay|phonepe|phone\s*pe|bhim|upi|amazon\s*pay)\b\s*(?:pe|par|me|mein|se|to)?\s*(?:karo|kijiye|krdo|kar\s+do|bhejo|bhejiye|bhej\s+do|bhej\s+dijiye|de\s*do|dedo|daal\s*do|dal\s*do|pann?(?:u|unga|idu)|anupp?(?:u|unga)|seluth?(?:u|unga))\b|\b[1-9]\d*(?:,\d+)*\s*(?:rs\.?|inr|rupees?|rupai|rupaye|₹|/-)\s+(?:paytm|gpay|phonepe|upi)?\s*(?:karo|kijiye|bhejo|bhej\s+do|de\s*do|dedo|daal\s*do|dal\s*do)\b", "std"),
        # 7. Obfuscated Payfee / Paytoken collapsed tokens
        (r"\bpay\s*fee\b|\bpayfee\b|\bpay\s*token\b|\bpaytoken\b", "std"),
    ]

    for view_idx, vtext in enumerate(views):
        for pat, ptag in fee_patterns:
            for m in re.finditer(pat, vtext, flags=re.IGNORECASE):
                snippet = m.group(0)
                tight_clause = _tight_clause_before(vtext, m.start(), 85)
                # If the match explicitly specifies a rupee/number amount after a comma (e.g. 'no hidden fee, refundable security Rs4999'), do not let a pre-comma negation suppress it
                if "," in tight_clause and re.search(r"\d", snippet):
                    tight_clause = tight_clause.rsplit(",", 1)[-1]
                combined_tight = f"{tight_clause} {snippet}".strip()
                if _has_negation_in_clause(combined_tight, fee_neg_pats):
                    continue
                # Avoid flagging 'deposit' in 'direct deposit for salary/stipend'
                if re.search(r"\bdirect\s+deposit\b", combined_tight, flags=re.IGNORECASE):
                    continue
                # Allow legit expense reimbursements (travel/relocation/internet Rs X will be reimbursed)
                after_clause = re.split(r"[.!?\n;]+", vtext[m.end():m.end() + 65])[0]
                if re.search(r"\b(?:travel|relocation|commute|conveyance|internet|broadband|meal|food|accommodation)\b", combined_tight, flags=re.IGNORECASE) and re.search(
                    r"\breimburs(?:ed|able)\b|\bpaid\s+by\s+(?:the\s+)?company\b",
                    after_clause,
                    flags=re.IGNORECASE,
                ):
                    continue
                # For bare 'amount 25,000/-' or '20,000/- only', skip when clearly a salary/stipend label without fee/confirmation/mattum terms
                if ptag == "bare_slash":
                    label_win = _clause_before(vtext, m.start(), 65)
                    after_win = re.split(r"[.!?\n;]+", vtext[m.end():m.end() + 30])[0]
                    is_fee_hint = bool(re.search(r"\b(?:confirmation|confirming|booking|seat|slot|deposit|fee|fees|charge|charges|mattum|matum|registration|training|verify|verification|activation|onboarding|upfront|advance|deductible|lend)\b", f"{label_win} {snippet}", flags=re.IGNORECASE))
                    if not is_fee_hint and (
                        re.search(r"\b(?:stipend|salary|remuneration|compensation|ctc|package|pocket\s+money)\b", label_win, flags=re.IGNORECASE)
                        or re.search(r"\b(?:per\s+month|per\s+annum|/\s*month|/\s*week|/\s*day|monthly|weekly|daily|lpa)\b", after_win, flags=re.IGNORECASE)
                    ):
                        continue
                if view_idx > 0 and pat == r"\bpay\s*fee\b|\bpayfee\b|\bpay\s*token\b|\bpaytoken\b":
                    return _clean_snippet(clean_text, 90) if len(clean_text) <= 90 else _clean_snippet(snippet, 90)
                return _clean_snippet(snippet, 95)

    return None


MULTI_LEVEL_PUBLIC_SUFFIXES = {
    "co.in", "org.in", "ac.in", "edu.in", "gov.in", "net.in", "res.in",
    "co.uk", "ac.uk", "org.uk", "gov.uk", "com.au", "net.au", "org.au",
    "co.jp", "com.sg",
}

MULTI_DOMAIN_COMPANY_GROUPS: tuple[tuple[str, ...], ...] = tuple(
    tuple(roots) for roots in KNOWN_BRAND_DOMAINS.values() if len(roots) > 1
)


def _registrable_domain(domain: str) -> str:
    """Return lowercase registrable base domain (e.g. careers.infosys.com -> infosys.com)."""
    d = re.sub(r"^www\.", "", (domain or "").strip().lower().rstrip("."))
    if not d or "." not in d:
        return d
    parts = d.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in MULTI_LEVEL_PUBLIC_SUFFIXES:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def _domains_match(d1: str, d2: str) -> bool:
    """Check if two domains share a registrable root or belong to the same known brand group."""
    r1 = _registrable_domain(d1)
    r2 = _registrable_domain(d2)
    if not r1 or not r2:
        return False
    if r1 == r2:
        return True
    for group in MULTI_DOMAIN_COMPANY_GROUPS:
        if r1 in group and r2 in group:
            return True
    return False


def _extract_role(clean_text: str) -> str:
    """Extract internship or placement role/designation when stated."""
    explicit = re.search(
        r"(?:^|\n)\s*(?:Role|Position|Designation|Post|Job\s+Title|Profile)\s*[:\-]\s*([^\n\r|]{2,70})",
        clean_text,
        flags=re.IGNORECASE,
    )
    if explicit:
        cand = _clean_snippet(explicit.group(1), 65).strip(" .,-")
        if cand and not re.match(r"^(?:not\s+mentioned|n/a|na)$", cand, flags=re.IGNORECASE):
            return cand

    selected_as = re.search(
        r"\b(?:selected|shortlisted|offered(?:\s+the\s+role)?|offer(?:\s+you)?(?:\s+the)?|position(?:\s+of)?)\s+(?:as|for)\s+(?:a|an|the)?\s*([A-Za-z][A-Za-z0-9/&\-\s]{1,50}?\b(?:Intern(?:ship)?|Trainee|Developer|Engineer|Analyst|Associate|Designer|Consultant))(?:\s+(?:at|with|in)\b|[.,\n]|$)",
        clean_text,
        flags=re.IGNORECASE,
    )
    if selected_as:
        cand = re.sub(r"^(?:role\s+of|position\s+of|post\s+of|the)\s+", "", selected_as.group(1).strip(), flags=re.IGNORECASE)
        cand = _clean_snippet(cand, 65).strip(" .,-")
        if len(cand) >= 4:
            return cand

    subject_role = re.search(
        r"(?:Subject|Re|Fwd)\s*[:\-][^\n]*?\b([A-Za-z][A-Za-z0-9/&\-\s]{1,42}?\b(?:Intern|Trainee))\b",
        clean_text,
        flags=re.IGNORECASE,
    )
    if subject_role:
        cand = re.sub(r"^(?:offer\s+of|offer\s+letter|internship\s+offer(?:\s+for)?)\s*[-:|]?\s*", "", subject_role.group(1), flags=re.IGNORECASE).strip(" .,-")
        if len(cand) >= 4:
            return _clean_snippet(cand, 65)

    role_phrase = re.search(
        r"\b((?:Software|SWE|Web|Full[- ]?Stack|Back[- ]?End|Front[- ]?End|Backend|Frontend|Data(?:\s+Science)?|Machine\s+Learning|ML|AI|QA|Quality\s+Assurance|Cloud|Cyber\s*Security|Bioinformatics|Product|UI/UX|UX|UI|Digital\s+Marketing|HR|Finance|Research|Summer|Project|Campus|Technical)\s+(?:Intern|Trainee|Developer|Engineer|Analyst))\b",
        clean_text,
        flags=re.IGNORECASE,
    )
    if role_phrase:
        return _clean_snippet(role_phrase.group(1), 65)

    if re.search(r"\b(?:summer\s+internship|internship\s+offer|offer\s+of\s+internship)\b", clean_text, flags=re.IGNORECASE):
        return "Intern"
    return "Not mentioned"


def _extract_contact_domain(
    clean_text: str,
    sender_domain: str,
    contact_matches: list[re.Match[str]],
    urls: list[str],
    all_domains: list[str],
) -> tuple[str, str]:
    """Return (from_domain, contact_domain) distinguishing header sender vs reply/link contact."""
    from_match = re.search(
        r"(?:^|\n)\s*From\s*[:\-][^\n]*?@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b",
        clean_text,
        flags=re.IGNORECASE,
    )
    from_domain = from_match.group(1).strip().lower() if from_match else (all_domains[0] if all_domains else sender_domain)

    url_domains: list[str] = []
    for u in urls:
        d = _extract_domain_from_url(u)
        if d:
            url_domains.append(d)

    if contact_matches:
        contact_domain = contact_matches[-1].group(2).strip().lower()
    elif sender_domain and from_domain and sender_domain != from_domain:
        contact_domain = sender_domain
    else:
        sender_root = _registrable_domain(sender_domain)
        diff_url_dom = next(
            (d for d in url_domains if sender_root and _registrable_domain(d) != sender_root),
            "",
        )
        if diff_url_dom:
            contact_domain = diff_url_dom
        elif url_domains:
            contact_domain = url_domains[0]
        else:
            contact_domain = sender_domain or from_domain
    return from_domain, contact_domain


def extract_details(text: str) -> dict[str, Any]:
    """Extract key structured fields directly from the pasted offer text."""
    clean_text, views = _build_text_views(text)

    # 1. Emails & URLs (Sender = contact / last email, NOT forwarded header email at top)
    full_emails = re.findall(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", clean_text)
    all_domains = [e.split("@", 1)[1].lower() for e in full_emails]

    sender_email = ""
    sender_domain = ""
    contact_matches = list(
        re.finditer(
            r"(?:Reply[- ]To|Contact(?:\s+Email)?|Send\s+(?:screenshot|resume|cv|docs|details|reply)\s+to|Email\s+(?:us\s+)?at|Revert\s+to|Apply\s+at)\s*[:\-]?\s*([A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,}))",
            clean_text,
            flags=re.IGNORECASE,
        )
    )
    if contact_matches:
        last_cm = contact_matches[-1]
        sender_email = last_cm.group(1).strip()
        sender_domain = last_cm.group(2).strip().lower()
    elif full_emails:
        sender_email = full_emails[-1].strip()
        sender_domain = all_domains[-1]

    urls = re.findall(r"(?:https?://|www\.)[^\s<>\"')]+", clean_text, flags=re.IGNORECASE)
    urls = [u.rstrip(".,;:") for u in urls]

    # 2. Company name
    company = "Not clearly stated"
    explicit_company = re.search(
        r"(?:^|\n)\s*(?:Company|Organisation|Organization|Employer|Firm)\s*[:\-]\s*([^\n\r|]{2,70})",
        clean_text,
        flags=re.IGNORECASE,
    )
    if explicit_company:
        company = explicit_company.group(1).strip(" ,-|")
    else:
        legal_entity = re.search(
            r"\b([A-Z][A-Za-z0-9&.'-]*(?:\s+[A-Z][A-Za-z0-9&.'-]*){0,4}\s+(?:Pvt\.?\s*Ltd\.?|Private Limited|Ltd\.?|LLP|Inc\.?|Corporation|Foundation|Labs|Systems|Technologies|Solutions))\b",
            clean_text,
        )
        if legal_entity:
            candidate = legal_entity.group(1).strip(" ,-")
            candidate = re.sub(
                r"^(?:Offer Letter|Internship Offer|Offer of Internship|Subject|Welcome to|Selected at)\s*[-:|]?\s*",
                "",
                candidate,
                flags=re.IGNORECASE,
            ).strip()
            if len(candidate) >= 3:
                company = candidate

        if company == "Not clearly stated":
            offer_at = re.search(
                r"(?:internship(?:\s+offer)?\s+(?:at|with|from)|welcome to|selected (?:for|at|by)|apply(?:ing)? to)\s+([A-Z][A-Za-z0-9&.'-]*(?:\s+[A-Z][A-Za-z0-9&.'-]*){0,3})",
                clean_text,
            )
            if offer_at:
                cand = re.sub(r"\s+(?:for|as|on|in|to)\b.*$", "", offer_at.group(1)).strip(" .,-")
                if len(cand) >= 2:
                    company = cand

        claimed_brands: list[str] = []
        if company == "Not clearly stated":
            clean_text_no_urls = re.sub(r"(?:https?://|www\.)\S+|\S+@\S+", " ", clean_text)
            matched_brands: list[tuple[str, str]] = []
            for brand in KNOWN_BRAND_DOMAINS:
                bm = re.search(
                    rf"\b({brand}(?:\s+(?:NextGen|Digital|Campus|Limited|Ltd|Corp|Corporation|India|Technologies|Systems)){{0,2}})\b",
                    clean_text_no_urls,
                    flags=re.IGNORECASE,
                )
                if bm:
                    matched_brands.append((brand, bm.group(1).strip()))
            if len(matched_brands) >= 2:
                claimed_brands = [b for b, _ in matched_brands]
                # Never pick one brand out of a claimed-partner list as the verified offering company
                company = "Multiple claimed brands (unverified): " + ", ".join(b.title() for b in claimed_brands[:4])
            elif len(matched_brands) == 1:
                company = matched_brands[0][1]

        # Recognize explicit third-party program/company claims (e.g. 'Launched Global', 'NASSCOM Academic Internship')
        # so college-forwarded notices do NOT misleadingly fall back to the college domain root (e.g. 'Svce').
        is_college_sender = bool(sender_domain and re.search(r"\.(?:ac\.in|edu\.in|edu)$", sender_domain, flags=re.IGNORECASE))
        if company == "Not clearly stated" and (is_college_sender or not sender_domain or sender_domain in FREE_MAIL_DOMAINS):
            lg_m = re.search(r"\b(Launched\s+Global|LaunchedGlobal)\b", clean_text, flags=re.IGNORECASE)
            if lg_m:
                company = "Launched Global"
            else:
                prog_m = re.search(
                    r"\b([A-Z][A-Za-z0-9&.'-]*(?:\s+[A-Z][A-Za-z0-9&.'-]*){0,2})\s+(?:Academic\s+Internship|Global\s+Internship|Industry\s+Track|Training\s+Program)\b",
                    clean_text,
                )
                if prog_m:
                    cand_p = re.sub(r"^(?:the|this|our|dear|welcome|join|free)\s+", "", prog_m.group(1), flags=re.IGNORECASE).strip()
                    if len(cand_p) >= 3 and cand_p.lower() not in ("nasscom", "aicte", "internship", "academic", "global"):
                        company = cand_p
            if company != "Not clearly stated" and re.search(r"\bNASSCOM\b", clean_text, flags=re.IGNORECASE) and "nasscom" not in company.lower():
                company = f"{company} (NASSCOM claim)"

        if company == "Not clearly stated" and sender_domain and sender_domain not in FREE_MAIL_DOMAINS:
            root = sender_domain.split(".")[0]
            if len(root) >= 2:
                company = root.capitalize()

    # 3. Fee asked (handles synonyms, obfuscations, Tanglish/Hindi, negation traps)
    fee_asked = _detect_fee_evidence(clean_text, views) or "None mentioned"

    # 4. Stipend (handles Rs, ₹, $, AND plain numbers like 'Stipend 25000' or 'Stipend: 25,000')
    stipend = "Not mentioned"
    stipend_line = re.search(
        r"(?:Intern[ \t]+|Monthly[ \t]+)?(?:Stipend|Salary|Remuneration|Compensation)[ \t]*[:\-]?[ \t]*((?:Rs\.?|INR|₹|\$)?[ \t]*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|lakh|lakhs|lac))?(?:[ \t]*(?:/[ \t]*(?:month|week|day)|per[ \t]+(?:month|week|day)|p\.m\.|monthly|weekly|daily))?)",
        clean_text,
        flags=re.IGNORECASE,
    )
    if stipend_line:
        stipend = _clean_snippet(stipend_line.group(1), 70)
    else:
        amt_period = re.search(
            r"((?:Rs\.?|INR|₹|\$)\s*\d[\d,]*(?:\.\d+)?\s*(?:k|lakh|lakhs|lac)?\s*(?:/\s*(?:month|week|day)|per\s+(?:month|week|day)|p\.m\.|monthly|weekly|daily))",
            clean_text,
            flags=re.IGNORECASE,
        )
        if amt_period:
            stipend = _clean_snippet(amt_period.group(1), 70)
        elif re.search(r"\bunpaid\s+internship\b", clean_text, flags=re.IGNORECASE):
            stipend = "Unpaid"

    # 5. Deadline
    deadline = "Not mentioned"
    deadline_patterns = [
        r"(?:Deadline|Last\s+date(?:\s+to\s+\w+)?|Offer\s+valid\s+till|Valid\s+until)\s*[:\-]\s*([^\n\r]+)",
        r"\b(?:today\s+only(?:\s+before\s+\d{1,2}\s*(?:AM|PM))?|within\s+\d+\s+(?:min|mins|minute|minutes|hr|hrs|hour|hours|day|days|working\s+days|business\s+days))\b",
        r"\b(?:by|before)\s+\d{1,2}\s+(?:Jan|January|Feb|February|Mar|March|Apr|April|May|Jun|June|Jul|July|Aug|August|Sep|September|Oct|October|Nov|November|Dec|December)(?:\s+\d{4})?\b",
    ]
    for pat in deadline_patterns:
        dm = re.search(pat, clean_text, flags=re.IGNORECASE)
        if dm:
            raw_d = dm.group(1) if dm.lastindex else dm.group(0)
            deadline = _clean_snippet(raw_d, 80)
            break

    # 6. Urgency phrases
    urgency_pats = [
        r"\btoday\s+only\b",
        r"\bonly\s+today\b",
        r"\bexpires?\s+today\b",
        r"\bexpires?\s+tonight\b",
        r"\bbefore\s+midnight\b",
        r"\bwithin\s+\d+\s+(?:min|mins|minute|minutes|hr|hrs|hour|hours)\b",
        r"\bseats?\s+(?:are\s+)?(?:filling\s+fast|almost\s+full|running\s+out)\b",
        r"\blimited\s+(?:seats|slots|spots)\b",
        r"\bonly\s+\d+\s+(?:seat|seats|slot|slots|spot|spots)\s+(?:left|remaining|available)\b",
        r"\bpay\s+(?:immediately|now|today|asap|urgently|right\s+away)\b",
        r"\bimmediate(?:ly)?\s+(?:payment|confirmation|action|deposit)\b",
        r"\breply\s+immediately\b",
        r"\bhurry(?:\s+up)?\b",
        r"\bact\s+fast\b",
        r"\blast\s+chance\b",
        r"\bfinal\s+(?:chance|call|date|deadline|reminder|notice|enrol+ment|opportunity)\b",
        r"\blast\s+(?:date|day)\s+(?:or|to\s+avoid)\b",
        r"\bforfeit(?:ed|ure)?\b",
        r"\blose\s+(?:your\s+)?(?:seat|slot|offer|opportunity|place|spot|enrol+ment)\b",
        r"\bstrictly\s+(?:no\s+extension|final)\b",
        r"\bdeadline\s+will\s+not\s+be\s+extended\b",
        r"\b(?:registration|application|enrol+ment|submission|form)\s+(?:closes|closing|ends)\b",
        r"\bcloses?\s+(?:on\s+|today\s+|at\s+)?\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*(?:\s+\d{1,2}:\d{2})?\b",
        r"\b(?:several|multiple|repeated|final|last|further|another)\s+reminders?\b",
        r"\bfirst[- ]come[- ]first[- ]served\b",
        r"\b(?:offer|seat|slot)\s+will\s+be\s+(?:cancelled|canceled|forfeited|revoked)\b",
        r"\b(?:offer|seat|slot)\s+expires?\s+unless\b[^.\n]{0,45}\b(?:in|within)\s+(?:\d+|one|two|three|four|an?)\s+(?:hour|hours|hr|hrs|min|mins|minute|minutes)\b|\bunless\b[^.\n]{1,35}\b(?:done|paid|completed|settled)\s+(?:in|within)\s+(?:\d+|one|two|three|four|an?)\s+(?:hour|hours|hr|hrs|min|mins|minute|minutes)\b",
        r"\b(?:final\s+call|blacklist(?:ed)?|police\s+(?:action|case|complaint)|legal\s+(?:action|notice)\s+against|threat(?:s|en(?:ing)?)?\s+(?:to\s+)?(?:cancel|blacklist|inform|report))\b",
        r"\b(?:family|parents|mother|father|college|hod|principal)\s*(?:ku|kku)\s*(?:call|inform|report|complaint|soll?(?:uvaanga|uvom|iduvom)|pann?(?:uvaanga|uvom))\b|\b(?:threat(?:en)?|blacklist)\b[^.\n]{0,20}\b(?:family|parents|college|hod|principal)\b",
        r"\bURGENT\b",
    ]
    urgency_phrases: list[str] = []
    seen_lower: set[str] = set()
    for pat in urgency_pats:
        for m in re.finditer(pat, clean_text, flags=re.IGNORECASE):
            phrase = _clean_snippet(m.group(0), 60)
            if phrase.lower() not in seen_lower:
                seen_lower.add(phrase.lower())
                urgency_phrases.append(phrase)

    role = _extract_role(clean_text)
    from_domain, contact_domain = _extract_contact_domain(
        clean_text, sender_domain, contact_matches, urls, all_domains
    )

    return {
        "company": company,
        "role": role,
        "sender_email": sender_email or "Not found",
        "sender_domain": sender_domain,
        "from_domain": from_domain,
        "contact_domain": contact_domain,
        "all_emails": full_emails,
        "all_domains": all_domains,
        "urls": urls,
        "fee_asked": fee_asked,
        "stipend": stipend,
        "deadline": deadline,
        "urgency_phrases": urgency_phrases,
        "non_offer_input": is_non_offer_input(clean_text),
    }


def run_checks(text: str, details: dict[str, Any]) -> list[dict[str, Any]]:
    """Run the 9 OfferShield rule-first checks with quoted evidence from text."""
    clean_text, views = _build_text_views(text)
    checks: list[dict[str, Any]] = []

    # Check 1: Any fee asked (AICTE Rule)
    if details["fee_asked"] != "None mentioned":
        checks.append({
            "id": 1,
            "name": "1. Fee Asked (AICTE Rule)",
            "status": "FLAG",
            "evidence": f'"{details["fee_asked"]}"',
            "why_it_matters": "AICTE rules forbid charging students registration, training, security, kit, course, or laptop fees for internships.",
            "weight": 45,
        })
    else:
        no_fee_match = re.search(
            r"[^.\n]*(?:no\s+(?:registration|training|security|laptop|hidden)?\s*(?:fee|fees|charges?)|zero\s+(?:registration|training)?\s*(?:fee|fees|charges?)|free\s+of\s+(?:cost|charge))[^.\n]*",
            clean_text,
            flags=re.IGNORECASE,
        )
        ev = f'"{_clean_snippet(no_fee_match.group(0), 95)}"' if no_fee_match else "No fee, purchase, or payment demand found in text."
        checks.append({
            "id": 1,
            "name": "1. Fee Asked (AICTE Rule)",
            "status": "PASS",
            "evidence": ev,
            "why_it_matters": "Real companies pay interns or offer unpaid learning; they do not charge upfront fees.",
            "weight": 0,
        })

    # Check 2: Free-mail sender claiming to be a company
    freemail_hits: list[str] = []
    for email in details["all_emails"]:
        dom = email.split("@", 1)[1].lower()
        if dom in FREE_MAIL_DOMAINS:
            idx = clean_text.lower().find(email.lower())
            clause = _clause_before(clean_text, idx, 60) if idx >= 0 else ""
            if not _has_negation_in_clause(clause, (r"\b(?:never|beware|avoid|do\s+not|don't)\b",)):
                freemail_hits.append(email)

    # Check 2: Free-mail OR student roll-number sender claiming to be official placement/company
    student_roll_re = re.compile(r"^(?:19|20)\d{2}[a-z]{2,5}\d{2,5}$|^\d{2}[a-z]{2,5}\d{3,5}$", flags=re.IGNORECASE)
    student_sender_hits: list[str] = []
    for email in details["all_emails"]:
        local_p, dom_p = email.split("@", 1)
        if re.search(r"\.(?:ac\.in|edu\.in|edu)$", dom_p.lower()) and student_roll_re.match(local_p.strip()):
            student_sender_hits.append(email)

    if freemail_hits:
        checks.append({
            "id": 2,
            "name": "2. Free-Mail Sender",
            "status": "FLAG",
            "evidence": f'"{freemail_hits[0]}"',
            "why_it_matters": "Real HR teams email from official company domains, not free Gmail/Yahoo/Outlook accounts.",
            "weight": 20,
        })
    elif student_sender_hits:
        checks.append({
            "id": 2,
            "name": "2. Free-Mail / Unofficial Sender",
            "status": "FLAG",
            "evidence": f'"{student_sender_hits[0]}" (student roll-number account, not official Placement Cell / HR)',
            "why_it_matters": "Personal student roll-number emails can forward unverified scams; confirm through the official Placement Cell address.",
            "weight": 20,
        })
    else:
        ev = f'Sender email: "{details["sender_email"]}"' if details["sender_email"] != "Not found" else "No free-mail address found (no sender email provided)."
        checks.append({
            "id": 2,
            "name": "2. Free-Mail Sender",
            "status": "PASS",
            "evidence": ev,
            "why_it_matters": "Official company email domains are harder to fake than disposable free webmail.",
            "weight": 0,
        })

    # Check 3: Lookalike / suspicious domain or shortened URL
    suspicious_hits: list[tuple[str, str]] = []
    checked_domains: list[str] = []
    for dom in details["all_domains"]:
        checked_domains.append(dom)
        reason = _inspect_domain_suspicion(dom)
        if reason:
            suspicious_hits.append((dom, reason))
    for url in details["urls"]:
        udom = _extract_domain_from_url(url)
        if udom and udom not in checked_domains:
            checked_domains.append(udom)
            reason = _inspect_domain_suspicion(udom)
            if reason:
                suspicious_hits.append((udom, reason))
    # Also catch shortener/short-form domain names written without https:// (e.g. 'bit.ly/demo123', 'forms.gle/abc')
    if not suspicious_hits:
        short_raw = re.search(r"\b((?:forms\.gle|bit\.ly|tinyurl\.com|rb\.gy|cutt\.ly|is\.gd|shorturl\.at|tiny\.cc|t\.co)/\S+)", clean_text, flags=re.IGNORECASE)
        if short_raw:
            sdom = short_raw.group(1).split("/", 1)[0].lower()
            reason = "shortened form link 'forms.gle' hides real destination and owner" if sdom == "forms.gle" else f"URL shortener '{sdom}' hides real destination"
            suspicious_hits.append((short_raw.group(1), reason))

    if suspicious_hits:
        dom, reason = suspicious_hits[0]
        checks.append({
            "id": 3,
            "name": "3. Lookalike Domain / Short Link",
            "status": "FLAG",
            "evidence": f'"{dom}" ({reason})',
            "why_it_matters": "Scammers hide behind shortened links or add hyphens, numbers, .xyz/.top endings, and fake brand prefixes.",
            "weight": 30,
        })
    else:
        ev = f'"{details["sender_domain"]}"' if details["sender_domain"] else "No suspicious domain or shortened link found in text."
        checks.append({
            "id": 3,
            "name": "3. Lookalike Domain / Short Link",
            "status": "PASS",
            "evidence": ev,
            "why_it_matters": "Domain has no obvious spoofing tricks, odd TLDs, or hidden short links.",
            "weight": 0,
        })

    # Check 4: Urgency pressure
    if details["urgency_phrases"]:
        quoted = ", ".join(f'"{p}"' for p in details["urgency_phrases"][:3])
        checks.append({
            "id": 4,
            "name": "4. Urgency Pressure",
            "status": "FLAG",
            "evidence": quoted,
            "why_it_matters": "Short timers like 'today only' or 'within 2 hours' rush you into paying before checking.",
            "weight": 20,
        })
    else:
        ev = f'Deadline: "{details["deadline"]}"' if details["deadline"] != "Not mentioned" else "No high-pressure countdown or panic language found."
        checks.append({
            "id": 4,
            "name": "4. Urgency Pressure",
            "status": "PASS",
            "evidence": ev,
            "why_it_matters": "Genuine offers give students reasonable time to read, ask parents/faculty, and decide.",
            "weight": 0,
        })

    # Check 5: Stipend too high to believe for an intern (allows Tier-1 official tech offers like Google up to Rs 1.5L/mo)
    unrealistic_evidence = None
    stipend_match_pats = [
        r"(?:Intern[ \t]+|Monthly[ \t]+)?(?:Stipend|Salary|Remuneration|Pay|Earn)[ \t]*[:\-]?[ \t]*(?:up[ \t]+to[ \t]+)?(Rs\.?|INR|₹|\$)?[ \t]*(\d[\d,]*(?:\.\d+)?)[ \t]*(k|lakh|lakhs|lac|lacs)?[ \t]*(?:/[ \t]*(month|week|day|annum|year)|per[ \t]+(month|week|day|annum|year)|(monthly|weekly|daily)|(LPA))?",
        r"(Rs\.?|INR|₹|\$)[ \t]*(\d[\d,]*(?:\.\d+)?)[ \t]*(k|lakh|lakhs|lac|lacs)?[ \t]*(?:/[ \t]*(month|week|day)|per[ \t]+(month|week|day)|(monthly|weekly|daily))",
    ]
    is_easy_wfh = bool(re.search(r"\b(?:part[- ]time|2\s*hours|1-2\s*hours|data\s*entry|copy[- ]?paste|no\s+experience|typing)\b", clean_text, flags=re.IGNORECASE))
    official_domain_present = bool(
        details["sender_domain"]
        and details["sender_domain"] not in FREE_MAIL_DOMAINS
        and _inspect_domain_suspicion(details["sender_domain"]) is None
    )
    is_tier1 = official_domain_present and _is_tier1_official_domain(details["sender_domain"]) and not is_easy_wfh

    for pat in stipend_match_pats:
        for m in re.finditer(pat, clean_text, flags=re.IGNORECASE):
            clause = _clause_before(clean_text, m.start(), 75)
            if re.search(r"\b(?:post[- ]conversion|full[- ]time\s+ctc|ppo|after\s+conversion|upon\s+conversion|ctc)\b", clause, flags=re.IGNORECASE):
                continue
            curr, num_s, mult, u1, u2, u3 = m.group(1) or "", m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
            u4 = m.group(7) if m.lastindex and m.lastindex >= 7 else None
            unit = (u1 or u2 or u3 or u4 or "month").lower()
            val = _parse_amount(num_s, mult)
            if val is None:
                continue
            is_usd = "$" in curr
            too_high = False
            if unit in {"day", "daily"}:
                too_high = (val >= 100) if is_usd else (val >= (5000 if is_tier1 else 2500))
            elif unit in {"week", "weekly"}:
                too_high = (val >= 600) if is_usd else (val >= (35000 if is_tier1 else 15000))
            elif unit in {"annum", "year", "lpa"}:
                if unit == "lpa" and val < 100:
                    val *= 100000.0
                too_high = (val >= 30000) if is_usd else (val >= (1800000 if is_tier1 else 720000))
            else:
                if is_usd:
                    too_high = val >= (8000 if is_tier1 else 2500)
                elif is_easy_wfh:
                    too_high = val >= 45000
                elif is_tier1:
                    too_high = val > 150000
                else:
                    too_high = val >= 60000
            if too_high:
                unrealistic_evidence = _clean_snippet(m.group(0), 80)
                break
        if unrealistic_evidence:
            break

    if unrealistic_evidence:
        checks.append({
            "id": 5,
            "name": "5. Unrealistic Stipend",
            "status": "FLAG",
            "evidence": f'"{unrealistic_evidence}"',
            "why_it_matters": "Unusually high intern pay (e.g. Rs. 60,000+/month from unverified senders or Rs. 15,000+/week) is a common bait.",
            "weight": 20,
        })
    else:
        ev = f'"{details["stipend"]}"' if details["stipend"] != "Not mentioned" else "No inflated stipend claim found."
        checks.append({
            "id": 5,
            "name": "5. Unrealistic Stipend",
            "status": "PASS",
            "evidence": ev,
            "why_it_matters": "Stipend aligns with typical student internship ranges for this company type.",
            "weight": 0,
        })

    # Check 6: Missing company address / no official website
    addr_match = re.search(
        r"(?:(?:Registered|Corporate)?\s*Office|Address|HQ|Headquarters)\s*[:\-]\s*([^\n\r]{10,120})|([^\n\r]{5,110}\b[1-9]\d{5}\b)",
        clean_text,
        flags=re.IGNORECASE,
    )
    address_snippet = ""
    if addr_match:
        cand_addr = (addr_match.group(1) or addr_match.group(2) or "").strip()
        if re.search(
            r"\b(?:floor|tower|road|rd|street|st|nagar|layout|sector|phase|block|park|campus|avenue|lane|plaza|complex|wing|building|plot|cross|main|estate|valley|point|guindy|taramani|estancia|bengaluru|bangalore|chennai|hyderabad|pune|mumbai|delhi|noida|gurugram|gurgaon|kolkata|coimbatore|madurai|india|\d{6})\b",
            cand_addr,
            flags=re.IGNORECASE,
        ):
            address_snippet = _clean_snippet(cand_addr, 90)

    official_urls: list[str] = []
    for u in details["urls"]:
        udom = _extract_domain_from_url(u)
        if udom and udom not in NON_OFFICIAL_SITE_DOMAINS and _inspect_domain_suspicion(udom) is None:
            official_urls.append(u)

    has_address = bool(address_snippet)
    has_website_or_domain = bool(official_urls) or official_domain_present

    if not has_address and not has_website_or_domain:
        checks.append({
            "id": 6,
            "name": "6. Missing Address / Website",
            "status": "FLAG",
            "evidence": "No physical office address and no official website URL found in text.",
            "why_it_matters": "Legitimate employers share a verifiable street address and official website.",
            "weight": 15,
        })
    elif has_address and not official_urls and not official_domain_present:
        checks.append({
            "id": 6,
            "name": "6. Missing Address / Website",
            "status": "FLAG",
            "evidence": f'Address found ("{address_snippet}"), but no official company website or domain found.',
            "why_it_matters": "A physical address alone can be copied; check their official website too.",
            "weight": 10,
        })
    elif not has_address and not official_domain_present:
        checks.append({
            "id": 6,
            "name": "6. Missing Address / Website",
            "status": "FLAG",
            "evidence": f'Site found ({official_urls[0]}), but no physical office address or official sender email domain found.',
            "why_it_matters": "Without an official email domain or office address, confirm the company physically exists.",
            "weight": 10,
        })
    else:
        site_ev = official_urls[0] if official_urls else details["sender_domain"]
        addr_ev = f'Address: "{address_snippet}"; ' if has_address else ""
        checks.append({
            "id": 6,
            "name": "6. Missing Address / Website",
            "status": "PASS",
            "evidence": f'{addr_ev}Official domain/site: "{site_ev}"',
            "why_it_matters": "Official company domain or verifiable office address is present.",
            "weight": 0,
        })

    # Check 7: Unofficial Chat Contact (WhatsApp / Telegram)
    chat_flag_evidence = None
    chat_patterns = [
        r"(?:message|contact|reply|confirm|revert|send|share|join|ping|dm|connect|reach|chat|submit)[^.\n]{0,120}(?:on\s+|via\s+|only\s+on\s+|through\s+|in\s+)?(?:whatsapp|telegram|wa\.me/\S+|chat\.whatsapp\.com/\S+|t\.me/\S+|telegram\.me/\S+)",
        r"(?:whatsapp\s+only|only\s+on\s+whatsapp|on\s+whatsapp\b|via\s+whatsapp\b|whatsapp\s*(?:number|no\.?)?\s*[:\-]\s*[\+\d\s-]+|telegram\s+only|only\s+on\s+telegram|on\s+telegram\b|via\s+telegram\b|telegram\s*(?:id|channel|group|handle)?\s*[:\-]?\s*@\w+)",
        r"(?:https?://)?(?:wa\.me|chat\.whatsapp\.com|api\.whatsapp\.com|t\.me|telegram\.me)/\S+",
    ]
    for pat in chat_patterns:
        for m in re.finditer(pat, clean_text, flags=re.IGNORECASE):
            clause = _clause_before(clean_text, m.start(), 65)
            snippet = m.group(0)
            if _has_negation_in_clause(clause, (r"\b(?:never|beware|avoid|do\s+not|don't)\b",)) or _has_negation_in_clause(snippet, (r"\b(?:never|beware|avoid|do\s+not|don't)\b",)):
                continue
            chat_flag_evidence = _clean_snippet(snippet, 95)
            break
        if chat_flag_evidence:
            break

    if chat_flag_evidence:
        checks.append({
            "id": 7,
            "name": "7. WhatsApp / Telegram Contact",
            "status": "FLAG",
            "evidence": f'"{chat_flag_evidence}"',
            "why_it_matters": "Scammers move students to WhatsApp or Telegram so chats leave no verifiable corporate email trail.",
            "weight": 18,
        })
    else:
        checks.append({
            "id": 7,
            "name": "7. WhatsApp / Telegram Contact",
            "status": "PASS",
            "evidence": "No WhatsApp-only or Telegram contact request found.",
            "why_it_matters": "Formal hiring uses verifiable company email portals rather than chat apps.",
            "weight": 0,
        })

    # Check 8: Aadhaar / Bank / OTP / Remote Access / APK Permissions Upfront
    critical_evidence = None
    id_bank_evidence = None
    id_neg_pats = (
        r"\b(?:never|do\s+not|don't|does\s+not|doesn't|not|won't|will\s+never|will\s+not)\s+(?:ever\s+)?(?:ask(?:\s+for)?|share|request|send|collect|require|reveal|tell|read|forward|give|disclose|pass)\b",
        r"\bdo\s+not\s+share(?:\s+(?:it|this|that|your|the|with\s+anyone))?\b",
        r"\bnever\s+share(?:\s+(?:it|this|that|your|the|with\s+anyone))?\b",
        r"\bbeware\b",
    )
    self_entry_code_re = re.compile(
        r"\b(?:enter|type|input)\s+(?:the\s+|your\s+)?(?:verification\s+|security\s+|sms\s+|login\s+)?(?:code|otp)\s+(?:only\s+)?(?:on|in|into)\s+(?:our\s+|the\s+)?official\s+(?:website|portal|site|app|page)\b"
        r"|\b(?:only\s+on\s+(?:our|the)\s+official\s+(?:website|portal|site|app))\b[^.\n]{0,30}\byourself\b"
        r"|\b(?:enter|type)\s+(?:the\s+|your\s+)?(?:code|otp)[^.\n]{0,40}\byourself\b",
        flags=re.IGNORECASE,
    )
    trailing_do_not_share_re = re.compile(
        r"\b(?:do\s+not|don't|never)\s+(?:share|tell|forward|give|disclose|read)\s+(?:it|this|that|with\s+anyone|to\s+anyone)\b",
        flags=re.IGNORECASE,
    )

    critical_pats = [
        r"\b(?:otp|one[- ]time\s+password|cvv|atm\s+pin|upi\s+pin|mpin|banking\s+pin|netbanking\s+password|debit\s+card|credit\s+card)\b",
        r"\b(?:share|send|give|tell|provide|enter|read|forward|reply(?:\s+with)?)\s+(?:me\s+|us\s+)?(?:the\s+|your\s+)?(?:4|6|four|six)[- ]?digit\s+(?:code|otp|pin|number|passcode)\b",
        r"\b(?:tell|give|read)\s+(?:me\s+|us\s+)?(?:the\s+|your\s+)?(?:verification\s+|security\s+|sms\s+|login\s+)?code\b",
        r"\b(?:share|send|give|tell|provide|enter|read|forward|reply(?:\s+with)?)\s+(?:me\s+|us\s+)?(?:the\s+|your\s+)?(?:verification|security|sms|login|confirm(?:ation)?)\s+code\b",
        r"\b(?:share|send|tell|give|forward|provide|enter|read|reply(?:\s+with)?)\s+(?:me\s+|us\s+)?(?:the\s+|your\s+)?(?:verification\s+|security\s+|sms\s+|login\s+|confirm(?:ation)?\s+)?code\s+(?:sent|received|delivered|messaged)\s+(?:to|on)\s+(?:your\s+)?(?:phone|mobile|number|sms)\b",
        r"\b(?:otp|pin|(?:verification|security|sms|login|confirm(?:ation)?)\s+code|code)\s+(?:anupp?(?:unga|u)|soll?(?:unga|u)|kud?(?:unga|u)|kod?(?:unga|u)|pod?(?:unga|u)|(?:send|share|tell|give|forward)\s*(?:pann?(?:unga|ngo|idu|idunga|u|um)|seiy?(?:unga|anum|u)?|karo|kijiye|bhejo|batao)|bhejo|bhejiye|batao|bataiye|dijiye)\b",
        r"\b(?:share|send|give|tell|forward|sollunga|anuppunga|kudunga|bhejo|batao)\b[^.\n]{0,35}\b(?:code|otp)\b[^.\n]{0,35}\b(?:phone|mobile|sms|msg|vandha|vanda|varra|aaya)\b",
        r"\b(?:phone|mobile|sms)\s*(?:ku|kku|pe|par|mein|me)?\s*(?:vandha|vanda|varra|aaya)\s+(?:otp|code|pin)\b",
        r"\b(?:4|6|four|six)[- ]?digit\s+(?:verification\s+code|security\s+code|otp|pin)\b",
        r"\b(?:share|send|give|tell|provide|enter|read|forward|reply(?:\s+with)?)\s+(?:me\s+|us\s+)?(?:the\s+|your\s+)?(?:(?:4|6|8|four|six|eight)[- ]?(?:digit|box|boxes|char(?:acter)?s?)|(?:authenticator|2fa|two[- ]?factor|totp|backup))\s+(?:code|otp|pin|number|passcode|token)\b[^.\n]{0,35}|\b(?:authenticator(?:\s+app)?|2fa|two[- ]?factor|totp)\b[^.\n]{0,30}\b(?:code|boxes?|token|key|number)\b",
        r"\b(?:enter|type|share|send|provide|confirm)\s+(?:your\s+)?(?:upi\s+|atm\s+|bank\s+|4[- ]digit\s+|6[- ]digit\s+)?pin\b(?!\s*code)",
        r"\b(?:share\s+(?:your\s+)?screen|screen[- ]?share|screen\s+sharing)\b[^.\n]{0,60}|\b(?:let\s+us\s+(?:view|see|watch|check|inspect|mirror|access)|view\s+your|mirror\s+your|cast\s+your|show\s+us)\s+(?:your\s+)?(?:phone|mobile|device|laptop|desktop|computer)?\s*screen\b",
        r"\b(?:login|log\s*in|sign\s*in)\b[^.\n]{0,30}\b(?:bank(?:ing)?\s+(?:app|portal|account|credentials)|netbanking|upi\s+(?:app|credentials))\b|\b(?:netbanking|net\s+banking|bank(?:ing)?(?:\s+app|\s+portal|\s+account)?|upi\s+app)\s+(?:login|sign\s*in|credentials|password|passcode|pin|user\s*id|userid|username|user\s+name|customer\s*id|cif|client\s*id|tpin|mpin)\b|\b(?:bank(?:ing)?|netbanking|upi|atm|card)\s+(?:credentials?|password|passcode|pin|login\s+details|user\s*id|userid|customer\s*id|username)\b",
        r"\b(?:debit|credit|atm|bank)\s*card\b[^.\n]{0,25}\b(?:details?|number|no\.?|expiry|cvv|pod?(?:u|unga)|enter|share|send|show|kaat?(?:u|unga))|\bcard\s+(?:details?|number|no\.?|expiry|cvv)\s*(?:and\s+(?:expiry|cvv|pin)\s*)?(?:pod?(?:u|unga)|enter|share|send|give|provide|type|fill|upload|submit|anupp?(?:u|unga)|kud?(?:u|unga)|bhejo)?(?=\s*(?:\b(?:and|kyc|before|for|to|within|today)\b|$))|\b(?:complete|do|finish|verify)\s+(?:your\s+)?kyc\b[^.\n]{0,40}\b(?:card|cvv|expiry|pin|otp|aadhaar|pan|bank)\b|\b(?:share|sharing|send|sending|give|giving|enter|entering|provide)\b[^.\n]{0,30}\b(?:card\s+number|expiry(?:\s+date)?|cvv)\b[^.\n]{0,25}\b(?:expiry|card|cvv|kyc|verification)?|\b(?:video\s+call|cam(?:era)?|screen\s*share)\b[^.\n]{0,30}\b(?:card|atm|debit|credit|pan|aadhaar)\b[^.\n]{0,20}\b(?:kaat?(?:u|unga)|show|hold|display)\b",
        r"\b(?:anydesk|teamviewer|quicksupport|rustdesk|ultraviewer)\b",
        r"\b(?:install|download|open|use|enable|run)\s+(?:a\s+|the\s+|this\s+|our\s+)?(?:remote\s+(?:access|desktop|control|support)|screen[- ]?shar(?:e|ing))\s+(?:app|software|tool|apk)\b",
        r"\bremote\b(?:\s+(?:la|le|ku|kku|via|through|by|desktop|pc|screen|laptop|system))?\s+(?:control|access|desktop|support)\b[^.\n]{0,30}\b(?:kud?(?:u|unga)|kod?(?:u|unga)|give|grant|allow|enable|share|accept|approve|annup?(?:u|unga)|pann?(?:u|unga|idu)|de|do)\b|\b(?:give|grant|allow|enable|share|take|kud?(?:u|unga)|kod?(?:u|unga))\b[^.\n]{0,20}\bremote\b[^.\n]{0,15}\b(?:control|access|desktop)\b",
        r"\b(?:install|download|run|execute|sideload)\s+(?:this|the|our|attached|following|special|custom)\s+(?:software|tool|program|application|installer|setup|launcher|utility|script)\b(?!\s+(?:zoom|teams|meet|webex|vscode|git|python|node|jdk)\b)",
        r"\b(?:install|download|sideload)\s+(?:this\s+|the\s+|our\s+|an\s+)?(?:android\s+)?\.?apk\b",
        r"\b[A-Za-z0-9._-]+\.(?:apk|exe|msi|bat|cmd|ps1|vbs|scr|hta|pif)\b",
        r"\b(?:download|install)\s+(?:this\s+|the\s+|our\s+)?app\b[^.\n]{0,60}\b(?:allow\s+(?:all\s+)?permissions?|grant\s+(?:all\s+)?permissions?)\b|\ballow\s+all\s+permissions?\b",
        # Round 3 + Round 4 + Round 5 credential/device hijacks: card swipe/tap/wave near reader/on link, lend login/password/user-id, take control of laptop, ANY-verb SMS/mobile codes, install profile/trust certificate
        r"\b(?:swipe|insert|tap|wave|touch|scan|hold|flash)\s+(?:your\s+|a\s+)?(?:(?:debit|credit|atm|bank|payment|rupay|visa|master(?:card)?)\s+)?card\b(?![^.\n]{0,20}\b(?:employee|office|id|access|entry|smart|rfid|attendance|lobby|turnstile)\b)(?:[^.\n]{0,35}?\b(?:at|on|via|near|by|through|in|to)\s+(?:this\s+|the\s+|our\s+|a\s+|an?\s+)?(?:link|url|portal|site|page|form|reader|scanner|terminal|pos|machine|block|book|lock|reserve|confirm|activate|unlock|verify|hold|secure|desk|workstation|seat|slot|pay|claim|complete|process|approve|finali[sz]e))",
        r"\b(?:lend|borrow|share|give|send|hand\s+over|let\s+us\s+use|provide|tell(?:\s+us|\s+me)?)\s+(?:me\s+|us\s+)?(?:your\s+|the\s+)?(?:[A-Za-z-]+\s+){0,2}?(?:netbanking\s+user\s*id|bank\s+user\s*id|login(?:\s+(?:id|details|credentials|access|for))?|password|passcode|credentials?|account\s+access)\b",
        r"\b(?:let|allow|grant|give)\s+(?:our\s+|the\s+|a\s+|an?\s+)?(?:(?:[A-Za-z]+\s+)?(?:technician|support|engineer|team|staff|coordinator|agent|admin|mentor|executive|specialist)|us|someone|him|her|them)\s+(?:to\s+)?(?:take\s+control\s+of|control|access|manage|operate)\s+(?:your\s+|the\s+)?(?:laptop|computer|pc|desktop|system|device|phone|mobile|machine|browser|screen)\b|\b(?:take|gain|have)\s+(?:full\s+|remote\s+)?control\s+(?:of|over)\s+(?:your\s+|the\s+)?(?:laptop|computer|pc|desktop|system|device|phone|mobile|machine)\b",
        r"\b(?:[a-z]{2,15}(?:\s+(?:out|over))?|verify\s+by\s+telling|hand\s+over|read\s+out|spell\s+out|pass\s+on|reply\s+with)\s+(?:me\s+|us\s+)?(?:the\s+|your\s+|any\s+|all\s+|that\s+)?(?:numbers?|digits?|codes?|otp|pin|passcode)\b[^.\n]{0,40}\b(?:arrived|came|sent|received|delivered|popped\s+up|just\s+came|just\s+arrived)\s+(?:by|on|via|in|to|through)\s+(?:your\s+|the\s+|this\s+|a\s+)?(?:message|messages|msg|text|sms|phone|mobile|whatsapp|call)\b",
        r"\b(?:whisper|read(?:\s+out)?|tell|say|speak|dictate|spell(?:\s+out)?|forward|relay|pass(?:\s+on)?|hand\s+over|confirm|recite|repeat|reveal|disclose|convey|ping|text|drop|share|send|give|verify\s+by\s+telling)\s+(?:me\s+|us\s+|to\s+us\s+|to\s+me\s+)?(?:the\s+|your\s+|that\s+)?(?:(?:one[- ]?time|verification|security|sms|login|confirm(?:ation)?|auth(?:entication)?|access)\s+)?(?:code|otp|pin|passcode|digits?|numbers?)\b(?![^.\n]{0,25}\b(?:only\s+)?(?:on|in|into)\s+(?:our|the)\s+official\b)(?:[^.\n]{0,35}\b(?:mobile|phone|sms|text|message|msg|whatsapp|call|arrived|came|sent|received|just\s+came)\b)?",
        r"\b(?:what(?:'s|\s+is)\s+(?:the\s+|your\s+)?(?:(?:one[- ]?time|verification|security|sms|login|confirm(?:ation)?)\s+)?(?:code|otp|pin|digits?))\b",
        r"\b(?:install|download|add|import|load|trust|enable)\s+(?:this\s+|the\s+|our\s+|an?\s+)?(?:(?:config(?:uration)?|provisioning|mdm|device)\s+profile|profile\b(?=\s+(?:and|on|to)\b)|(?:trust|root|ca|ssl|security)\s+certificate|(?:trusted\s+)?certificate\b|browser\s+extension|chrome\s+extension)\b|\btrust\s+(?:this\s+|the\s+|our\s+)?(?:certificate|root|ca|profile|developer|enterprise\s+app)\b",
    ]

    for vtext in views:
        for cpat in critical_pats:
            for m in re.finditer(cpat, vtext, flags=re.IGNORECASE):
                clause = _tight_clause_before(vtext, m.start(), 65)
                if _has_negation_in_clause(clause, id_neg_pats):
                    continue
                if _has_negation_in_clause(f"{clause}{m.group(0)[:24]}", id_neg_pats):
                    continue
                after_clause = re.split(r"[.!?\n;]+", vtext[m.end():m.end() + 75])[0]
                full_sent = f"{clause} {m.group(0)} {after_clause}"
                if re.search(r"\b(?:code|otp|pin|digits?|numbers?)\b", m.group(0), flags=re.IGNORECASE):
                    if trailing_do_not_share_re.search(after_clause) or self_entry_code_re.search(full_sent):
                        continue
                    # Only guard the broad any-verb pattern from benign 'confirm code' / 'pass code'
                    if cpat.startswith(r"\b(?:whisper|read(?:\s+out)?|tell|") and not re.search(
                        r"\b(?:otp|pin|passcode|verification|security|one[- ]?time|sms|mobile|phone|whatsapp|call|text|message|msg|arrived|came|sent|received|whisper|read\s+out|dictate|spell|relay|recite|reveal|disclose|hand\s+over|verify\s+by\s+telling|what(?:'s|\s+is))\b",
                        m.group(0),
                        flags=re.IGNORECASE,
                    ):
                        continue
                if cpat == r"\b[A-Za-z0-9._-]+\.(?:apk|exe|msi|bat|cmd|ps1|vbs|scr|hta|pif)\b" and re.search(
                    r"\b(?:build|compile|develop|create|generate|sign|release|publish|test)\b",
                    clause,
                    flags=re.IGNORECASE,
                ) and not re.search(r"\b(?:open\s+attachment|attachment|install|sideload|download|run|offer)\b", clause, flags=re.IGNORECASE):
                    continue
                ls = vtext.rfind("\n", 0, m.start()) + 1
                le = vtext.find("\n", m.end())
                if le == -1:
                    le = len(vtext)
                critical_evidence = _clean_snippet(vtext[ls:le], 105)
                break
            if critical_evidence:
                break
        if critical_evidence:
            break

    # Generalized 3-signal credential-sharing detector:
    # credential noun + received/channel context + communication/sharing/screenshot request
    cred_noun_re = re.compile(
        r"\b(?:otp|pin|passcode|(?:verification|security|one[- ]?time|login|sms|auth(?:entication)?|access)\s+(?:code|number|digits?)|(?:four|six|eight|4|6|8)[- ]?digits?|code|digits?|number)\b",
        flags=re.IGNORECASE,
    )
    cred_channel_re = re.compile(
        r"\b(?:arrived|came|popped\s+up|appeared|received|sent\s+to\s+you|you\s+(?:just\s+)?got|just\s+got|sms|text\s+message|message|msg|phone|mobile|screen|whatsapp|notification|inbox)\b",
        flags=re.IGNORECASE,
    )
    cred_share_re = re.compile(
        r"\b(?:murmur|echo(?:\s+back)?|repeat(?:\s+after\s+me)?|recite|chant|state|mention|disclose|reveal|show|screen[- ]?shot|photo|picture|snap|capture|read(?:\s+out)?|tell|whisper|relay|forward|pass(?:\s+on)?|hand\s+over|confirm|reply(?:\s+with)?|send|share|give|dictate|spell(?:\s+out)?|speak|say|voice\s+note|convey|ping|drop|text\s+(?:us|me)|utter|call\s+out|mouth)\b",
        flags=re.IGNORECASE,
    )
    cred_neg_sentence_re = re.compile(
        r"\b(?:never|do\s+not|don't|won't|will\s+never|will\s+not)\s+(?:ever\s+)?(?:ask(?:\s+for)?|share|tell|forward|give|disclose|read|send|repeat|reveal|show)\b"
        r"|\bdo\s+not\s+share\b|\bnever\s+share\b|\bbeware\b",
        flags=re.IGNORECASE,
    )
    # Verb-independent backstop: credential noun + (received-context OR recipient/channel) + imperative/request shape
    cred_recipient_or_channel_re = re.compile(
        r"\b(?:arrived|came|popped\s+up|appeared|received|we\s+sent(?:\s+you)?|sent\s+(?:to\s+)?you|you\s+(?:just\s+)?got|just\s+got|"
        r"sms|text\s+message|message|msg|phone|mobile|screen|whatsapp|telegram|notification|inbox|"
        r"to\s+(?:our|me|us|the)\s+(?:coordinator|officer|hr|mentor|team|manager|agent|support|admin|recruiter|lead|executive|staff|office|number|desk)|"
        r"to\s+(?:me|us)\b|"
        r"on\s+(?:video|call|video\s+call|zoom|meet|teams|whatsapp|telegram|chat|phone|mobile))\b",
        flags=re.IGNORECASE,
    )
    cred_imperative_shape_re = re.compile(
        r"^(?:(?:please|kindly|just|now|quickly|immediately|then|also|first|simply)\s+)*[a-z][a-z\-]{1,24}\s+(?:the|your|that|those|these|this|all|any|our|my|a|an|four|six|eight|4|6|8)\b[^.\n]{0,30}\b(?:otp|pin|passcode|code|digits?|numbers?)\b"
        r"|\b(?:please|kindly|just)\s+[a-z][a-z\-]{1,24}\s+(?:me\s+|us\s+)?(?:the|your|that|those|these|this|all|any|a|an)?[^.\n]{0,25}\b(?:otp|pin|passcode|code|digits?|numbers?)\b"
        r"|\byou\s+(?:must|should|need\s+to|have\s+to|will|can|may)\s+[a-z][a-z\-]{1,24}\s+(?:me\s+|us\s+)?(?:the|your|that|those|these|this|all|any)?[^.\n]{0,25}\b(?:otp|pin|passcode|code|digits?|numbers?)\b",
        flags=re.IGNORECASE,
    )
    cred_non_imperative_lead_re = re.compile(
        r"^(?:we|our|the|this|that|your|for|note|subject|from|to|role|stipend|salary|office|website|deadline|duration|registered|following|congratulations|security\s+reminder|disclaimer|warning|notice|remember|if|when|no|zero|do\s+not|don't|never|please\s+note|kindly\s+note)\b",
        flags=re.IGNORECASE,
    )
    if not critical_evidence:
        for vtext in views:
            for sent in re.split(r"[.!?\n;]+", vtext):
                s = sent.strip()
                if len(s) < 12:
                    continue
                if cred_neg_sentence_re.search(s) or self_entry_code_re.search(s):
                    continue
                if re.search(r"\b(?:only\s+)?on\s+(?:our|the)\s+official\s+(?:website|portal|site|app)\b", s, flags=re.IGNORECASE):
                    continue
                has_strong_cred = bool(re.search(r"\b(?:otp|pin|passcode|code|digits?)\b", s, flags=re.IGNORECASE))
                has_num_in_msg = bool(re.search(r"\bnumber\b", s, flags=re.IGNORECASE)) and bool(
                    re.search(r"\b(?:text\s+message|sms|arrived|came|popped\s+up|appeared|received|we\s+sent|you\s+(?:just\s+)?got|notification|inbox)\b", s, flags=re.IGNORECASE)
                )
                if not (has_strong_cred or has_num_in_msg):
                    continue
                if cred_noun_re.search(s) and cred_channel_re.search(s) and cred_share_re.search(s):
                    critical_evidence = _clean_snippet(s, 105)
                    break
                # Verb-independent fallback: unknown verb + credential noun + recipient/received channel
                if (
                    cred_noun_re.search(s)
                    and cred_recipient_or_channel_re.search(s)
                    and cred_imperative_shape_re.search(s)
                    and not cred_non_imperative_lead_re.search(s)
                ):
                    critical_evidence = _clean_snippet(s, 105)
                    break
            if critical_evidence:
                break

    if not critical_evidence:
        # Check Aadhaar / PAN / Bank / IFSC / Original Certificates / Passport upfront (sentence-scoped salary check)
        id_bank_pat = r"\b(?:aadhaar(?:\s+card|\s+number|\s+copy)?|aadhar(?:\s+card|\s+number|\s+copy)?|bank(?:ing)?\s+details|bank\s+account(?:\s+number)?|account\s+number|ifsc(?:\s+code)?|passbook|cancelled\s+cheque|canceled\s+cheque|pan\s+card|(?:submit(?:\s+pann?(?:u|unga|idu))?|hand\s+over|deposit|surrender|give|courier|post|send|hold|keep|retain|withhold|kud?(?:u|unga)|kod?(?:u|unga))\s+(?:your\s+|all\s+)?(?:original\s+(?:certificates?|marksheets?|mark\s*sheets?|degrees?|diplomas?|passports?|documents?|docs)|(?:certificates?|marksheets?|mark\s*sheets?|degrees?|diplomas?|documents?|docs)\s+original|passport\b|certificates?|marksheets?)|(?:original\s+(?:certificates?|marksheets?|mark\s*sheets?|degrees?|diplomas?|passports?|documents?|docs)|(?:certificates?|marksheets?|mark\s*sheets?|degrees?|diplomas?|documents?|docs)\s+original|passport|certificates?|marksheets?)\s+(?:must\s+be\s+|will\s+be\s+)?(?:submit(?:ted)?(?:\s+pann?(?:u|unga|idu))?|hand(?:ed)?\s+over|deposit(?:ed)?|surrender(?:ed)?|kept|held|hold|retained|withheld|in\s+our\s+custody|kud?(?:u|unga)|kod?(?:u|unga)|vaanga))\b"
        salary_payout_re = re.compile(r"\b(?:salary|stipend|payroll|payout|reimbursement|joining\s+day|on\s+joining|after\s+joining|direct\s+deposit)\b", flags=re.IGNORECASE)
        for m in re.finditer(id_bank_pat, clean_text, flags=re.IGNORECASE):
            clause = _clause_before(clean_text, m.start(), 75)
            if _has_negation_in_clause(clause, id_neg_pats):
                continue
            ls = clean_text.rfind("\n", 0, m.start()) + 1
            le = clean_text.find("\n", m.end())
            if le == -1:
                le = len(clean_text)
            line_ctx = clean_text[ls:le]
            ss = max((clean_text.rfind(sep, 0, m.start()) + 1 for sep in (".", "!", "?", "\n", ";")), default=0)
            se_cands = [clean_text.find(sep, m.end()) for sep in (".", "!", "?", "\n", ";") if clean_text.find(sep, m.end()) != -1]
            se = min(se_cands) if se_cands else len(clean_text)
            sent_ctx = clean_text[ss:se]
            matched_token = m.group(0).lower()
            is_bank_only = ("bank" in matched_token or "account" in matched_token or "ifsc" in matched_token) and not re.search(r"\b(?:aadhaar|aadhar|pan\s+card|passbook)\b", sent_ctx, flags=re.IGNORECASE)
            # Allow bank+IFSC explicitly for salary/stipend in the SAME sentence when sender domain is official and no chat/urgency/fee/Tanglish triggers
            if is_bank_only and official_domain_present and salary_payout_re.search(sent_ctx) and not re.search(r"\b(?:kudunga|kodunga|anuppunga|bhejo|pann?u)\b", sent_ctx, flags=re.IGNORECASE) and not details["urgency_phrases"] and not chat_flag_evidence and details["fee_asked"] == "None mentioned":
                continue
            if re.search(r"\b(?:viewing\s+only|view\s+only|for\s+viewing|verified\s+and\s+returned|for\s+verification\s+only)\b", sent_ctx, flags=re.IGNORECASE) and not re.search(r"\b(?:hold|held|submit|surrender|deposit|retain|withhold|kud?(?:u|unga)|kod?(?:u|unga))\b", sent_ctx, flags=re.IGNORECASE):
                continue
            id_bank_evidence = _clean_snippet(sent_ctx.strip() or line_ctx, 105)
            break

    if critical_evidence:
        checks.append({
            "id": 8,
            "name": "8. Aadhaar / Bank / OTP / Remote Access",
            "status": "FLAG",
            "evidence": f'"{critical_evidence}"',
            "why_it_matters": "Asking for an OTP, 6-digit code, screen-share, AnyDesk, APK permissions, or bank login is a direct financial/device hijack trap.",
            "weight": 45,
            "critical_otp": True,
        })
    elif id_bank_evidence:
        checks.append({
            "id": 8,
            "name": "8. Aadhaar / Bank / OTP / Remote Access",
            "status": "FLAG",
            "evidence": f'"{id_bank_evidence}"',
            "why_it_matters": "Do not email or message Aadhaar, PAN, or bank details before verifying the company.",
            "weight": 25,
            "critical_otp": False,
        })
    else:
        salary_bank_note = re.search(r"[^.\n]*(?:bank\s+account|ifsc)[^.\n]*(?:salary|stipend|payroll|joining)[^.\n]*", clean_text, flags=re.IGNORECASE)
        ev = (
            f'"{_clean_snippet(salary_bank_note.group(0), 95)}" (salary payout on official domain; verify via HR portal)'
            if salary_bank_note
            else "No upfront Aadhaar, OTP, screen-share, or suspicious permission request found."
        )
        checks.append({
            "id": 8,
            "name": "8. Aadhaar / Bank / OTP / Remote Access",
            "status": "PASS",
            "evidence": ev,
            "why_it_matters": "Genuine employers never ask for OTPs, screen sharing, or unknown APK permissions.",
            "weight": 0,
        })

    # Check 9: Selected without any interview / test
    no_interview_evidence = None
    no_int_pats = [
        r"\b(?:selected|shortlisted|hired|offer(?:ed)?)\s+(?:directly\s+)?without\s+(?:any\s+)?(?:interview|test|exam|assessment|screening|round)\b",
        r"\bno\s+(?:interview|test|exam|technical\s+round|coding\s+round|screening)(?:\s+(?:is\s+)?(?:required|needed))?\b",
        r"\b(?:directly\s+selected|direct\s+selection|direct\s+offer|auto[- ]selected|pre[- ]selected|spot\s+selection|spot\s+offer)\b",
        r"\b(?:100%\s+(?:placement|job|internship)\s+guarantee|guaranteed\s+(?:internship|placement|selection))\b",
        r"\b(?:exempted\s+from\s+(?:the\s+)?interview|skip\s+(?:the\s+)?interview)\b",
    ]
    for pat in no_int_pats:
        m = re.search(pat, clean_text, flags=re.IGNORECASE)
        if m:
            no_interview_evidence = _clean_snippet(m.group(0), 90)
            break

    if no_interview_evidence:
        checks.append({
            "id": 9,
            "name": "9. Selected Without Interview",
            "status": "FLAG",
            "evidence": f'"{no_interview_evidence}"',
            "why_it_matters": "Real internships screen candidates via interviews, tests, or faculty checks—not blind selection.",
            "weight": 25,
        })
    else:
        int_match = re.search(r"[^.\n]*(?:interview|coding\s+(?:test|assignment|round)|aptitude\s+test|technical\s+(?:round|assessment))[^.\n]*", clean_text, flags=re.IGNORECASE)
        ev = f'"{_clean_snippet(int_match.group(0), 95)}"' if int_match else "No 'selected without interview' claim found."
        checks.append({
            "id": 9,
            "name": "9. Selected Without Interview",
            "status": "PASS",
            "evidence": ev,
            "why_it_matters": "Proper screening rounds indicate a genuine selection process.",
            "weight": 0,
        })

    return checks


SAFETY_NET_REASON = "Safety net: possible payment ask in unfamiliar wording — verify before paying"

_SN_STRIP_PLACE_PHRASES_RE = re.compile(
    r"\b(?:it|tech|technology|tidel|business|industrial|science|software|knowledge|cyber|bio|biotech|eco|research|corporate|office|startup|innovation|info)\s+park\b|"
    r"\b(?:plot|building|bldg|block|sector|phase|floor|suite|door|flat|room|wing|tower|campus)\s*(?:no\.?|#|:)?\s*[a-z]?\d+[a-z]?\b|"
    r"\b\d+(?:st|nd|rd|th)\s+floor\b|\b(?:pin|pincode|postal\s+code|zip)\s*[:\-]?\s*\d{5,6}\b",
    flags=re.IGNORECASE,
)

_SN_STRIP_BENIGN_RE = re.compile(
    r"\S+@\S+|https?://\S+|\b[1-9]\d{5}\b(?=\s*(?:[,.\n]|india|$))|"
    r"\b(?:19\d{2}|20(?:1\d|2\d|3\d))\b|"
    r"\b\d+(?:\.\d+)?%\b|"
    r"\b\d+(?:\.\d+)?\s*(?:months?|weeks?|(?:(?:working|business|calendar)\s+)?days?|years?|hrs?|hours?|mins?|minutes?|copies|resumes|rounds?|openings?|positions?|lpa)\b",
    flags=re.IGNORECASE,
)

_SN_COMPENSATION_EXEMPT_RE = re.compile(
    r"\b(?:stipend|salary|remuneration|compensation|ctc|package|pocket\s+money|allowance)\b",
    flags=re.IGNORECASE,
)
_SN_SUSPICIOUS_IN_COMP_RE = re.compile(
    r"\b(?:moving|send|sending|transfer|wire|wiring|float|floating|comes\s+back|park|load|put|square|release|adding|deduct|cut|nudge|nudging|pidi(?:chiduvaanga|ppaanga)|"
    r"before\s+(?:joining|measurements)|prior\s+to\s+joining|reaches\s+us|lands\b|turns?\s+green|generates?\s+(?:after|once)|tentative\s+until|activates?\s+(?:by|once|after|when)|unlocks?\s+(?:by|once|after|when)|"
    r"adjusted\s+(?:in\s+)?month|bridge\s+gap|welcome\s+gesture|one[- ]rupee|from\s+your\s+side|salary\s+mapping|netbanking|user\s*id|take\s+control|tap\s+your\s+card|wave\s+card|"
    r"wallet|trainee\s+profile|qr\b|upi|pin\b|otp\b|cash\b|contribution|gesture|advance\b|seed\b|token\b|earnest\b|surety|assurance|goodwill|hospitality|handling|refundable\s+caution|test\s+transaction|map\s+account|swipe\s+card|paid\s+mentor|mentor\s+circle|trust\s+certificate|lend\s+(?:us\s+)?your\s+login|read\s+out\s+numbers|after\s+completing\s+step|"
    r"formalit(?:y|ies)|subscribe|small\s+sum|collect\s+request|escrow|(?:upi|vpa|payment|pay|escrow)\s+handle|demand\s+draft|voucher|hold\s+amount|caution|commitment|authenticator|phone\s+screen|card\s+number|expiry|vendor|training\s+partner|courier(?:\s+partner)?|adjusts?\s+later)\b",
    flags=re.IGNORECASE,
)
_SN_PAYROLL_ONBOARDING_EXEMPT_RE = re.compile(
    r"\b(?:salary|stipend|payroll|payout|direct\s+deposit|salary\s+account)\b[^.\n]{0,60}\b(?:account|ifsc|credited|assisted|opened|setup|after\s+joining|upon\s+joining|for\s+salary|for\s+stipend)\b|"
    r"\b(?:provide|share|submit|open|assist(?:ed)?)\b[^.\n]{0,45}\b(?:bank\s+account|salary\s+account|ifsc)\b[^.\n]{0,35}\b(?:for\s+(?:salary|stipend|payroll)|after\s+joining|upon\s+joining)\b",
    flags=re.IGNORECASE,
)
_SN_NEG_EXEMPT_RE = re.compile(
    r"\b(?:no\s+(?:[A-Za-z]+\s+){0,4}?(?:fee|fees|charge|charges|payment|cost|deposit|contribution|money)|"
    r"zero\s+(?:[A-Za-z]+\s+){0,3}?(?:fee|fees|charge|charges|cost|payment|contribution)|"
    r"without\s+(?:any\s+)?(?:fee|fees|charge|charges|payment|cost|deposit|contribution)|"
    r"free\s+of\s+(?:cost|charge)|at\s+(?:the\s+)?company(?:'s)?\s+(?:cost|expense)|"
    r"(?:company|employer|we)\s+(?:will\s+)?(?:bear|bears|cover|covers|pay|pays|reimburse|reimburses|provide|provides)|"
    r"paid\s+by\s+(?:the\s+)?(?:company|employer)|(?:will\s+be|are)\s+reimbursed|no\s+payment\s+required)\b",
    flags=re.IGNORECASE,
)
_SN_INNOCENT_VIEWING_RE = re.compile(
    r"\b(?:viewing\s+only|view\s+only|for\s+verification\s+only|verified\s+and\s+returned|returned\s+immediately)\b",
    flags=re.IGNORECASE,
)

# Context signal buckets: sentence fires Safety-Net when score >= 2 (combining >= 2 context clues).
_SN_MONEY_NOUN_RE = re.compile(
    r"\b(?:amount|sum|money|cash|funds|payment|contribution|commitment(?:\s+(?:step|value|amount|task))?|credits?(?!\s*(?:transfer|hours))|balance(?!\s*(?:work|life))|"
    r"ledger|dues|formalit(?:y|ies)|seed\s+(?:amount|money|fund)|token\b|starter\b|(?:[A-Za-z-]+\s+){0,1}(?:pack|kit|starter|uniform|badge|seat|slot|hold|caution|escrow|documentation|processing|commitment|welcome|allocation|security|bond|locker|equipment|laptop|hardware|device|asset|portal|joining|registration|onboarding|training)\s+value|"
    r"hold\s+(?:amount|sum|money|fund)|caution\s+(?:value|amount|money|fund)|refundable\s+(?:hold|surety|caution)|(?:small|tiny|nominal|initial|bridge)\s+advance|bridge(?:\s+(?:the|a))?\s+gap|demand\s+draft|voucher|assessment\s+voucher|"
    r"surety|assurance|earnest(?:\s+(?:amount|money|sum|deposit))?|goodwill(?:\s+gesture)?|welcome\s+gesture|gesture\b|hospitality(?:\s+contribution)?|handling(?:\s+charges?)?|processing\s+(?:amount|sum|fee)|test\s+transaction|one[- ]rupee(?:\s+verification)?|penny[- ]?drop|paid\s+(?:[A-Za-z-]+\s+){0,2}?(?:circle|club|plan|membership|subscription|mentor\w*)|trust\s+certificate|configuration\s+profile|"
    r"screenshot(?=\s+(?:after|of|for)\b[^.\n]{0,35}\b(?:completing|step|app|transfer|payment|task))|step\s+shown\s+in\s+(?:the\s+|this\s+)?app|"
    r"financial\s+(?:formalit(?:y|ies)|move|verification|step)|small\s+(?:move|sum|amount)|plan(?=$|\s)|recharge|subscription|kaasu|panam|paisa|paise|rupaye|rupai|roobai)\b",
    flags=re.IGNORECASE,
)
_SN_MONEY_EXCLUDE_RE = re.compile(
    r"\b(?:work[- ]life\s+balance|academic\s+credits?|college\s+credits?|course\s+credits?|company\s+values?|core\s+values?|business\s+value|project\s+plan|test\s+plan|career\s+plan|study\s+plan)\b",
    flags=re.IGNORECASE,
)
_SN_AMOUNT_RE = re.compile(
    r"(?:rs\.?|inr|re\.?|₹|\$)\s*[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*k)?\b|"
    r"\b[1-9]\d*(?:,\d+)*(?:\.\d+)?\s*k\b|"
    r"\b[1-9]\d{2,}(?:,\d+)*(?:\.\d+)?\b|"
    r"\b(?:eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|"
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:point\s+(?:zero|one|two|three|four|five|six|seven|eight|nine)|hundred|thousand|units)|"
    r"do|teen|char|paanch|chhe|saat|aath|nau|das|gyarah|barah|pandrah|bees|pachas|sau|hazaar|hazar|lakh|lakhs|units|bucks)\b",
    flags=re.IGNORECASE,
)
_SN_ACTION_VERB_RE = re.compile(
    r"\b(?:pay|paying|send|sending|transfer|transferring|wire|wiring|remit|remitting|deposit|depositing|park|parking|parked|float|floating|seed|seeding|prime|"
    r"put|putting|load|loading|add|adding|top[- ]?up|topping\s+up|recharge|square|squaring|release|releasing|"
    r"clear|clearing|settle|settling|move|moving|arrange|arranging|ready|hand\s+over|handing\s+over|collected(?:\s+from)?|"
    r"nudge|nudging|route|routing|forward|forwarding|drop|dropping|push|pushing|slide|sliding|swipe|swiping|tap|tapping|wave|touch|scan|lend|lending|read\s+out|whisper|say|speak|dictate|recite|repeat|reveal|take\s+control|"
    r"book|booking|reserve|reserving|favouring|favoring|issue|issuing|print|prints|adjust|adjusts|generates?|"
    r"subscribe|subscrib(?:ing|e\s+to)|enrol|enroll|purchase|buy|buying|approve|approving|install|trust|financially\s+verif\w+|"
    r"complete|completing|do\s+the\s+needful|karo|kijiye|karwa\s+do|krwa\s+do|daal\s*do|dal\s*do|"
    r"bhej(?:o|iye|\s+dijiye)?|dijiye|pann?(?:u|unga|idu|idunga|ina|a)|anupp?(?:u|unga|ina|idu)|"
    r"katt?(?:u|unga|ina|itu)|seluth?(?:u|unga)|pod?(?:u|unga)|kud?(?:u|unga)|kod?(?:u|unga))\b",
    flags=re.IGNORECASE,
)
_SN_AMT_TO_TARGET_RE = re.compile(
    r"\b[a-z]{3,15}\s+(?:(?:rs\.?|inr|₹|\$)\s*)?[1-9]\d*(?:,\d+)*(?:\.\d+)?(?:\s*k)?\s+to\s+(?:the\s+|our\s+|my\s+|a\s+)?(?:[A-Za-z-]+\s+){0,2}?(?:coordinator|handler|vendor|partner|escrow|handle|number|account|desk|wallet|id|manager|hr|agent|sir|mam)\b",
    flags=re.IGNORECASE,
)
_SN_INSTRUMENT_RE = re.compile(
    r"\b(?:wallet|trainee\s+wallet|coordinator\s+wallet|upi|vpa|gpay|google\s*pay|paytm|phonepe|phone\s*pe|bhim|"
    r"collect\s+request|payment\s+app|through\s+qr|via\s+qr|by\s+qr|qr\b|banking\s+app|net\s*banking|netbanking|"
    r"escrow(?:\s+(?:handle|account|wallet|id))?|(?:upi|vpa|payment|pay|escrow)\s+handle|\bto\s+(?:this\s+|the\s+|our\s+|an?\s+)?handle\b|"
    r"coordinator(?:\s+(?:number|id|handle|wallet|account))?|training\s+partner|courier(?:\s+partner)?|vendor(?:\s+directly)?|third[- ]?party|desk\s+account|"
    r"(?:on|from)\s+(?:this\s+|the\s+|our\s+|above\s+)?link|demand\s+draft|shown\s+in\s+(?:the\s+|this\s+)?app|completing\s+(?:the\s+)?step|"
    r"in\s+cash|with\s+accounts|accounts\s+(?:team|dept|department)|into\s+(?:this\s+|the\s+|our\s+|trainee\s+|coordinator\s+)?(?:number|profile|account|wallet)|"
    r"to\s+(?:coordinator|accounts|desk)|account\s+shared\s+by|this\s+number|mentor\s+plan)\b",
    flags=re.IGNORECASE,
)
_SN_GATING_RE = re.compile(
    r"\b(?:(?:when|once|after|until|unless)\s+[^.\n]{1,45}\s+(?:lands|arrives|reaches(?:\s+(?:us|accounts|desk))?|reflects|clears|settles|prints|done|completed|received|parked|paid|verified)|"
    r"reaches\s+(?:us|accounts|desk)|comes\s+back\s+(?:with|on|after)|turns?\s+green|tentative\s+until|expected\s+from|so\s+payroll\s+can|after\s+completing\s+(?:the\s+|any\s+)?step|"
    r"before\s+(?:joining|measurements|onboarding|dispatch|shipment|issue|printing|start)|prior\s+to\s+joining|"
    r"(?:unlocks?|activates?|releases?|opens?|enables?|confirms?|issues?|generates?|prints?|expires?)\s+(?:when|once|after|only\s+after|unless|by)|"
    r"confirmed\s+(?:after|once)|starts?\s+(?:after|once)|so\s+[^.\n]{1,35}\s+(?:prints|activates|unlocks|ships|issues|map)|"
    r"dhaan\b|to\s+activate|by\s+(?:adding|moving|sending|paying|completing|clearing|sharing)|"
    r"until\s+received|after\s+[^.\n]{0,25}\s+received|expected|upfront|in\s+advance|adjusts?\s+later|adjusted\s+(?:in\s+)?month\s+(?:one|1|first)|collected\s+from|from\s+your\s+side|confirms?\s+(?:your\s+)?(?:seriousness|commitment|intent)|to\s+unlock\s+(?:training|onboarding|internship|portal|offer|seat|access|badge))\b",
    flags=re.IGNORECASE,
)
_SN_CODE_REMOTE_OBJ_RE = re.compile(
    r"\b(?:otp|pin|cvv|access\s+(?:number|code|id)|verification\s+(?:code|number)|security\s+(?:code|number)|authenticator|2fa|two[- ]?factor|totp|"
    r"(?:six|6|four|4|eight|8|nine|9|ten|10)[- ]?(?:digit|box|boxes|char)\s+(?:access\s+)?(?:number|code|id|pin)|"
    r"(?:number|numbers|digits?|codes?|otp|pin)\s+(?:that\s+|which\s+)?(?:came|sent|received|arrived)\s+(?:by|on|via|through|in|to)\s+(?:sms|text|message|messages|msg|phone|mobile)|"
    r"(?:your|the)\s+(?:[A-Za-z-]+\s+){0,2}?(?:login(?:\s+(?:for|details|credentials))?|password|passcode|credentials?|account\s+access|user\s*id|userid|customer\s*id)|netbanking\s+user\s*id|control\s+(?:of\s+)?(?:your\s+|the\s+)?(?:laptop|computer|pc|device|phone)|(?:configuration\s+)?profile\s+and\s+trust\s+certificate|trust\s+certificate|"
    r"by\s+sms|via\s+sms|by\s+message|to\s+mobile|remote\s+(?:tool|app|software|desktop|access|control)|screen\s*shar(?:e|ing)|(?:phone|mobile|device|laptop|computer)\s+screen|"
    r"card(?:\s+(?:number|expiry|near\s+reader))?|expiry|collect\s+request|banking\s+app|prompt\s+inside\s+(?:banking|bank)\s+app)\b",
    flags=re.IGNORECASE,
)
_SN_CODE_REMOTE_ACT_RE = re.compile(
    r"\b(?:give|tell\s+us|tell\s+me|share|sharing|send|forward|read(?:\s+out)?|whisper|say|speak|dictate|spell(?:\s+out)?|relay|recite|repeat|reveal|disclose|convey|mention|pass|drop|ping|text|lend|swipe|tap|wave|touch|enter|type|approve|accept|confirm|install|download|run|open|view|mirror|cast|show|complete\s+kyc)\b",
    flags=re.IGNORECASE,
)
_SN_CODE_ANTI_SCAM_RE = re.compile(
    r"\b(?:never|do\s+not|don't|won't|will\s+never|will\s+not)\s+(?:ever\s+)?(?:ask(?:\s+for)?|share|tell|forward|give|disclose|read|send)\b[^.\n]{0,40}\b(?:otp|code|pin|it|this|that|anyone)\b"
    r"|\b(?:enter|type|input)\s+(?:the\s+|your\s+)?(?:verification\s+|security\s+|sms\s+|login\s+)?(?:code|otp)\s+(?:only\s+)?(?:on|in|into)\s+(?:our\s+|the\s+)?official\s+(?:website|portal|site|app|page)\b"
    r"|\b(?:enter|type)\s+(?:the\s+|your\s+)?(?:code|otp)[^.\n]{0,40}\byourself\b",
    flags=re.IGNORECASE,
)


def assess_safety_net(clean_text: str, views: list[str], details: dict[str, Any], checks: list[dict[str, Any]]) -> str | None:
    """Context-scoring safety net catching euphemistic payment, wallet, gating, SMS-code, and remote asks."""
    flagged_ids = {c["id"] for c in checks if c["status"] == "FLAG"}
    has_sender_domain = bool(details.get("sender_domain"))
    official_domain_present = has_sender_domain and (2 not in flagged_ids) and (3 not in flagged_ids)

    for vtext in views:
        sentences = [s.strip() for s in re.split(r"[.!?\n;]+", vtext) if s.strip()]
        for sent in sentences:
            # Handle negation-before-pivot tricks ('no fee, only small token') by looking at post-pivot segment too
            segments = re.split(r"\b(?:but|except|however|only)\b", sent, flags=re.IGNORECASE)
            check_parts = [sent] if len(segments) == 1 else [sent, segments[-1].strip()]
            for seg in check_parts:
                if not seg or len(seg) < 6:
                    continue
                # Skip explicit legit / employer-covered / compensation sentences
                if _SN_NEG_EXEMPT_RE.search(seg) and not _SN_SUSPICIOUS_IN_COMP_RE.search(seg):
                    continue
                if official_domain_present and _SN_PAYROLL_ONBOARDING_EXEMPT_RE.search(seg) and not _SN_SUSPICIOUS_IN_COMP_RE.search(seg):
                    continue
                if _SN_COMPENSATION_EXEMPT_RE.search(seg) and not _SN_SUSPICIOUS_IN_COMP_RE.search(seg):
                    continue
                if _SN_INNOCENT_VIEWING_RE.search(seg) and not _SN_SUSPICIOUS_IN_COMP_RE.search(seg):
                    continue

                seg_norm = _SN_STRIP_PLACE_PHRASES_RE.sub(" ", seg)
                stripped_for_nums = _SN_STRIP_BENIGN_RE.sub(" ", seg_norm)
                has_m = bool(_SN_MONEY_NOUN_RE.search(stripped_for_nums)) and not bool(_SN_MONEY_EXCLUDE_RE.search(seg_norm))
                has_n = bool(_SN_AMOUNT_RE.search(stripped_for_nums))
                has_v = bool(_SN_ACTION_VERB_RE.search(seg_norm)) or bool(_SN_AMT_TO_TARGET_RE.search(stripped_for_nums))
                has_i = bool(_SN_INSTRUMENT_RE.search(stripped_for_nums))
                has_g = bool(_SN_GATING_RE.search(seg_norm))
                has_c_pair = (
                    bool(_SN_CODE_REMOTE_OBJ_RE.search(seg_norm))
                    and bool(_SN_CODE_REMOTE_ACT_RE.search(seg_norm))
                    and not bool(_SN_CODE_ANTI_SCAM_RE.search(seg_norm))
                )

                ctx_score = int(has_m) + int(has_n) + int(has_v) + int(has_i) + int(has_g) + (2 if has_c_pair else 0)
                # Require combined signals (>= 2) to prevent single-word false positives
                if ctx_score >= 2:
                    return _clean_snippet(seg, 110)

    return None


_UNVERIFIED_MNC_DUAL_CERT_RE = re.compile(
    r"\b(?:dual|double|triple|joint)\s+(?:certificat(?:e|ion)|accredit(?:ation|ed))\b"
    r"|\b(?:mnc|multi[- ]?national(?:\s+compan(?:y|ies))?)\s+(?:certificat(?:e|ion)|partner|backed|verified|approved|co[- ]?branded)\b",
    flags=re.IGNORECASE,
)


def _has_unnamed_mnc_dual_cert_claim(clean_text: str, details: dict[str, Any]) -> str | None:
    """Flag vague 'dual certification' / 'MNC certificate' claims when no official named MNC domain is present."""
    if not clean_text:
        return None
    m = _UNVERIFIED_MNC_DUAL_CERT_RE.search(clean_text)
    if not m:
        return None
    snd = (details.get("sender_domain") or "").lower()
    if snd and any(_domains_match(snd, root) for roots in KNOWN_BRAND_DOMAINS.values() for root in roots):
        return None
    if details.get("claimed_brands"):
        return _clean_snippet(m.group(0), 80)
    # Also check if any known MNC brand is NOT present as sender/official domain
    return _clean_snippet(m.group(0), 80)


def score_and_verdict(
    checks: list[dict[str, Any]],
    details: dict[str, Any],
    clean_text: str = "",
    views: list[str] | None = None,
) -> tuple[int, str, list[str]]:
    """Compute risk score (0-100), strict verdict, and human-readable reasons."""
    if details.get("non_offer_input"):
        return (
            25,
            "VERIFY FIRST",
            [
                "No readable internship or placement offer content found. Please paste a real message (email, WhatsApp forward, or offer letter text)."
            ],
        )

    score = sum(c["weight"] for c in checks if c["status"] == "FLAG")
    reasons: list[str] = []

    flagged = {c["id"]: c for c in checks if c["status"] == "FLAG"}
    has_sender_domain = bool(details["sender_domain"])
    official_domain_ok = has_sender_domain and (2 not in flagged) and (3 not in flagged)

    if not has_sender_domain:
        score += 15
        reasons.append("No sender email/domain found in pasted text, so company identity cannot be verified.")

    mnc_cert_ev = _has_unnamed_mnc_dual_cert_claim(clean_text, details)
    if mnc_cert_ev:
        score += 15
        reasons.append(f'Unnamed MNC / dual certification claim ("{mnc_cert_ev}") with no official MNC domain verified.')

    fee_flagged = 1 in flagged
    otp_flagged = (8 in flagged) and bool(flagged[8].get("critical_otp"))

    if fee_flagged:
        score = max(score, 65)
        reasons.append("Offer asks for money/fee/purchase/deposit (violates AICTE zero-fee internship rule).")
    if otp_flagged:
        score = max(score, 65)
        reasons.append("Offer asks for OTP/code, screen sharing, remote-access app, or risky APK permissions.")

    safety_net_ev = None
    if not fee_flagged and not otp_flagged and clean_text:
        use_views = views if views is not None else _build_text_views(clean_text)[1]
        safety_net_ev = assess_safety_net(clean_text, use_views, details, checks)
        if safety_net_ev:
            score = max(score, 35)
            reasons.append(f'{SAFETY_NET_REASON} (Evidence: "{safety_net_ev}")')

    score = min(100, score)

    if fee_flagged or otp_flagged or score >= 50:
        verdict = "DO NOT PAY"
        if not reasons:
            reasons.append(f"Multiple high-risk scam indicators triggered (risk score {score}/100).")
    elif flagged or not official_domain_ok or safety_net_ev:
        verdict = "VERIFY FIRST"
        if not reasons:
            names = ", ".join(c["name"].split(". ", 1)[1] for c in flagged.values())
            reasons.append(f"Caution needed ({names}) before sharing personal data or accepting.")
    else:
        verdict = "LOOKS SAFE"
        reasons.append("All 9 OfferShield checks passed and sender email domain looks official.")

    return score, verdict, reasons


def build_next_steps(verdict: str, checks: list[dict[str, Any]], details: dict[str, Any]) -> list[str]:
    if details.get("non_offer_input"):
        return [
            "Paste a real internship or placement offer message (email, WhatsApp forward, or PDF offer text) so OfferShield can inspect it.",
            "Include the sender email header or link if available—that helps Check 2 and Check 3 verify who sent it.",
            "Or try one of the built-in synthetic presets (scam, borderline, legit) to see how HOLDLINE works.",
        ]
    if verdict == "DO NOT PAY":
        return [
            "STOP: Do NOT pay any registration, training, security, course, kit, GST, or token fee via UPI, card, gift card, or bank transfer.",
            "Do NOT share OTPs, 6-digit codes, screen-sharing access (AnyDesk/TeamViewer), Aadhaar/bank details, or install unknown APKs.",
            "Take screenshots of the message, sender email/phone, and any UPI ID or link.",
            "Forward the placement-cell alert draft below to your college Training & Placement Officer (TPO).",
            "If you already paid money or shared bank/OTP/screen access, call 1930 immediately and file a complaint at cybercrime.gov.in.",
        ]
    if verdict == "VERIFY FIRST":
        steps = [
            "Do NOT pay any money or share Aadhaar/bank/OTP until you confirm the offer independently.",
            f"Check the official website of {details['company']} (look it up yourself via search, not links inside the message).",
            "Ask your college Placement Cell or a faculty mentor to confirm whether this recruiter visited or contacted the campus.",
            "Request an official interview schedule or offer letter sent from a verifiable corporate domain.",
        ]
        if details["sender_domain"] in FREE_MAIL_DOMAINS:
            steps.insert(1, f"Sender uses a free webmail address ({details['sender_email']}). Ask them to reply from their official company domain.")
        return steps
    return [
        "All 9 OfferShield checks passed, but still double-check the sender domain character-by-character before replying.",
        "Inform your college Placement Cell / faculty mentor about the offer for your academic record.",
        "Never pay any fee later even after receiving a legitimate-looking offer letter.",
        "Keep a copy of the email headers and official website career page link for your records.",
    ]


def build_warning_card(verdict: str, details: dict[str, Any], checks: list[dict[str, Any]]) -> str:
    flagged_names = [c["name"].split(". ", 1)[1] for c in checks if c["status"] == "FLAG"]
    flagged_line = ", ".join(flagged_names) if flagged_names else "None"
    company = details["company"]
    fee_text = details["fee_asked"]

    if verdict == "DO NOT PAY":
        card_title = "HOLDLINE DO-NOT-PAY WARNING CARD"
        headline = "STOP: NEVER PAY MONEY FOR AN INTERNSHIP OR JOB OFFER!"
        guidance = "High-risk scam indicators triggered — do NOT transfer money, scan UPI QRs, share OTPs, or grant remote screen access."
    elif verdict == "VERIFY FIRST":
        card_title = "HOLDLINE VERIFY-FIRST SAFETY CARD"
        headline = "CAUTION: VERIFY WITH YOUR PLACEMENT CELL BEFORE ACTING!"
        guidance = "Hold off on sending money, Aadhaar, bank details, or clicking links until your college Placement Cell confirms this recruiter."
    else:
        card_title = "HOLDLINE STUDENT SAFETY REMINDER CARD"
        headline = "CHECKS PASSED: REMAIN ALERT AND NEVER PAY ANY FUTURE FEE!"
        guidance = "Legitimate companies never ask interns to pay registration, training, security, or laptop fees at any stage."

    return (
        "============================================================\n"
        f"   {card_title}\n"
        "============================================================\n"
        f"{headline}\n"
        f"Verdict: {verdict} | Company Stated: {company}\n"
        f"Fee Mentioned: {fee_text} | Flags: {flagged_line}\n"
        "------------------------------------------------------------\n"
        f"• {guidance}\n"
        "• AICTE Zero-Fee Rule: Approved internships NEVER charge registration,\n"
        "  training, kit, course, exam, or refundable laptop deposits.\n"
        "• Never share OTPs, 6-digit phone/authenticator codes, screen sharing\n"
        "  (AnyDesk/TeamViewer), bank PINs, or unverified KYC documents.\n"
        "• Always verify with your college Training & Placement Officer (TPO).\n"
        "• Report cyber fraud immediately: call 1930 or visit https://cybercrime.gov.in\n"
        "============================================================"
    )


def build_placement_alert(verdict: str, details: dict[str, Any], checks: list[dict[str, Any]]) -> str:
    flagged = [f"- {c['name']}: {c['evidence']}" for c in checks if c["status"] == "FLAG"]
    flag_summary = "\n".join(flagged) if flagged else "- No red flags triggered (routine verification check)."
    return (
        "Subject: Verification Alert - Internship Offer Claiming to Be From "
        f"{details['company']}\n\n"
        "Dear [Placement Officer / TPO Name],\n\n"
        "I received an internship/placement message and checked it with HOLDLINE. "
        "Please help verify whether this recruiter is genuine and warn other students if needed.\n\n"
        "Details extracted from the message:\n"
        f"- Claimed Company: {details['company']}\n"
        f"- Sender Email: {details['sender_email']}\n"
        f"- Fee Asked: {details['fee_asked']}\n"
        f"- Stipend Mentioned: {details['stipend']}\n"
        f"- Deadline Stated: {details['deadline']}\n"
        f"- HOLDLINE Verdict: {verdict}\n\n"
        "Checks flagged:\n"
        f"{flag_summary}\n\n"
        "My Details:\n"
        "- Student Name: [Student Full Name]\n"
        "- Roll Number / Department: [Roll Number, Department, Year]\n"
        "- Contact Number: [Student Phone Number]\n"
        "- Date Received: [Date Received]\n\n"
        "I have attached the original message/screenshots and have NOT paid any fee.\n\n"
        "Regards,\n"
        "[Student Full Name]\n"
        "[College Name]"
    )


def build_cybercrime_draft(verdict: str, details: dict[str, Any], checks: list[dict[str, Any]]) -> str:
    flagged = [f"- {c['name']}: {c['evidence']}" for c in checks if c["status"] == "FLAG"]
    flag_summary = "\n".join(flagged) if flagged else "- [Describe suspicious behaviour or attached proof]"
    return (
        "1930 HELPLINE / CYBERCRIME.GOV.IN COMPLAINT DRAFT\n"
        "(Fill ONLY the [bracket] fields with your real details before submitting)\n\n"
        "1. Complainant Details:\n"
        "- Full Name: [Your Full Name]\n"
        "- Mobile Number: [Your 10-Digit Mobile Number]\n"
        "- Email Address: [Your Email Address]\n"
        "- College / Institution: [Your College Name]\n"
        "- State / District: [Your State and District]\n\n"
        "2. Incident Summary:\n"
        "- Incident Category: Online Job / Internship Fraud\n"
        "- Date & Time Message Received: [Date and Time]\n"
        f"- Claimed Company Name: {details['company']}\n"
        f"- Suspected Sender Email / Domain: {details['sender_email']}\n"
        "- Suspected Phone / WhatsApp Number (if any): [Suspected Phone / WhatsApp Number from Message]\n"
        f"- Fee Demanded: {details['fee_asked']}\n"
        f"- HOLDLINE Verdict: {verdict}\n\n"
        "3. Evidence Observed in Offer Text:\n"
        f"{flag_summary}\n\n"
        "4. Financial Loss Details (leave as Rs. 0 if you did not pay):\n"
        "- Amount Paid: [Rs. 0 / Exact Amount Paid]\n"
        "- Payment Mode & UPI ID / Account: [UPI ID / Bank Account / Not Applicable]\n"
        "- Transaction ID / UTR Number: [12-Digit UTR Number / Not Applicable]\n\n"
        "5. Attachments Checklist:\n"
        "- [Attach full screenshot of offer email / WhatsApp chat]\n"
        "- [Attach payment receipt / UPI UTR screenshot, if paid]\n"
        "- [Attach copy of sender profile / link URL]"
    )


def build_hold_cooling_plan(
    verdict: str,
    details: dict[str, Any],
    checks: list[dict[str, Any]],
    reasons: list[str],
) -> dict[str, Any]:
    """Build 10-minute HOLD cooling-off plan & Family Alert draft when DO NOT PAY triggers."""
    active = verdict == "DO NOT PAY"
    flagged_names = [c["name"].split(". ", 1)[-1] for c in checks if c["status"] == "FLAG"][:3]
    summary_flags = ", ".join(flagged_names) if flagged_names else "high-risk scam indicators"
    if verdict == "DO NOT PAY":
        family_alert = (
            f"HOLD ON — HOLDLINE flagged this internship message from '{details['company']}' as DO NOT PAY.\n"
            f"Reasons: {summary_flags} (Fee asked: {details['fee_asked']}).\n"
            "AICTE rules prohibit internship fees. I am pausing for 10 minutes before replying, "
            "paying, scanning any QR, or sharing OTP/Aadhaar, and verifying with my college Placement Cell first."
        )
    elif verdict == "VERIFY FIRST":
        family_alert = (
            f"FYI — HOLDLINE marked this internship offer from '{details['company']}' as VERIFY FIRST.\n"
            "I am confirming the sender and official careers portal with my college Placement Cell before replying or sharing personal details."
        )
    else:
        family_alert = (
            f"Update: Internship offer from '{details['company']}' passed HOLDLINE's 9 OfferShield checks ({verdict}).\n"
            "No fee, urgency pressure, or risky data ask was detected; still doing a quick final check with my Placement Cell."
        )
    return {
        "active": active,
        "timer_seconds": 600,
        "checklist": [
            "Do NOT pay any money or scan any UPI QR code (AICTE rule: ₹0 internship fee).",
            "Call your college Training & Placement Cell to verify if this drive is real.",
            "Tell a parent, guardian, or trusted friend before replying to break countdown panic.",
            "Verify recruiter identity via official website domain only (never WhatsApp links).",
        ],
        "family_alert": family_alert,
    }


def build_verify_email_draft(
    details: dict[str, Any],
    checks: list[dict[str, Any]],
    cross_verification: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a MANUAL DRAFT-ONLY verification email using ONLY official HR email if found live (never invent)."""
    official_email = (cross_verification or {}).get("official_hr_email")
    official_src = (cross_verification or {}).get("official_hr_source_url", "")

    if official_email:
        to_line = official_email
        source_status = f"Official email observed on live corporate page: {official_src}"
    else:
        to_line = "[Official HR / Careers Email copied from company website — NEVER auto-guessed]"
        source_status = (
            "No official HR email was verified/published automatically (offline, browser CORS, or contact form only) — look up official Careers Contact page manually."
        )

    company = details.get("company", "Not clearly stated")
    role = details.get("role", "Not mentioned")
    sender = details.get("sender_email", "Not found")
    fee = details.get("fee_asked", "None mentioned")
    subject = f"Verification Request: Authenticity Check for {role} Offer ({company})"
    body = (
        f"[DRAFT ONLY — COPY AND SEND MANUALLY FROM YOUR EMAIL APP — HOLDLINE NEVER AUTO-SENDS]\n"
        f"To: {to_line}\n"
        f"Official Email Source: {source_status}\n"
        f"Subject: {subject}\n\n"
        f"Dear HR / Campus Recruitment Team ({company}),\n\n"
        f"I received an internship/placement message claiming to represent {company} for the role '{role}'.\n"
        f"Before proceeding, I want to verify whether this communication is genuine:\n"
        f"- Claimed Sender Email / Domain: {sender}\n"
        f"- Fee / Deposit / QR Claim Mentioned: {fee}\n\n"
        f"Could you kindly confirm whether this offer ID and sender are officially from {company}?\n\n"
        f"Thank you,\n"
        f"[Student Full Name]\n"
        f"[College Name & Roll / Registration Number]"
    )
    return {
        "draft_only": True,
        "official_hr_email": official_email,
        "official_hr_source_url": official_src,
        "source_status": source_status,
        "subject": subject,
        "draft_text": body,
    }


def parse_qr_payload(qr_text: str | None) -> dict[str, Any]:
    """Parse decoded QR string (UPI URI or URL) cleanly without network calls."""
    raw = (qr_text or "").strip()
    if not raw:
        return {"present": False, "kind": "none", "raw": "", "pa": "", "pn": "", "am": "", "tn": "", "url": "", "domain": ""}

    low = raw.lower()
    if low.startswith("upi://"):
        parsed = urllib.parse.urlsplit(raw)
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        pa = (qs.get("pa", [""])[0] or "").strip().lower()
        pn = urllib.parse.unquote_plus((qs.get("pn", [""])[0] or "").strip())
        am = (qs.get("am", [""])[0] or "").strip()
        cu = (qs.get("cu", ["INR"])[0] or "INR").strip()
        tn = urllib.parse.unquote_plus((qs.get("tn", [""])[0] or "").strip())
        return {
            "present": bool(pa or pn or am or "pa=" in low),
            "kind": "upi",
            "raw": raw,
            "pa": pa,
            "pn": pn,
            "am": am,
            "cu": cu,
            "tn": tn,
            "url": "",
            "domain": "",
        }

    if re.match(r"^(?:https?://|www\.)\S+$", raw, flags=re.IGNORECASE):
        dom = _extract_domain_from_url(raw)
        return {
            "present": True,
            "kind": "url",
            "raw": raw,
            "pa": "",
            "pn": "",
            "am": "",
            "tn": "",
            "url": raw,
            "domain": dom,
        }

    return {"present": True, "kind": "text", "raw": _clean_snippet(raw, 140), "pa": "", "pn": "", "am": "", "tn": "", "url": "", "domain": ""}


def assess_qr_company_mismatch(
    qr_payload: str | None,
    clean_text: str,
    details: dict[str, Any],
    ocr_status: str | None = None,
    ocr_message: str | None = None,
) -> dict[str, Any]:
    """Compare decoded QR payee/destination against company claim inside offer."""
    # Auto-detect inline upi:// URI pasted directly inside offer text if separate qr_payload not supplied
    effective_raw = (qr_payload or "").strip()
    if not effective_raw:
        inline_upi = re.search(r"upi://pay\?[^\s<>\"')]+", clean_text, flags=re.IGNORECASE)
        if inline_upi:
            effective_raw = inline_upi.group(0).rstrip(".,;:")

    qr_info = parse_qr_payload(effective_raw)
    company = details.get("company", "Not clearly stated")
    comp_tokens = _clean_company_tokens(company)

    # Check known brand roots associated with stated company
    expected_roots: list[str] = []
    for brand, roots in KNOWN_BRAND_DOMAINS.items():
        if re.search(rf"\b{re.escape(brand)}\b", company.lower()):
            expected_roots.extend(roots)
            if brand not in comp_tokens:
                comp_tokens.append(brand)

    if not qr_info["present"]:
        fallback_msg = (
            ocr_message
            or "No readable QR decoded or supplied. Honest fallback: upload a sharp QR screenshot or paste scanned UPI text (upi://pay?...) + visible message text."
        )
        return {
            "status": "FALLBACK" if (ocr_status or effective_raw) else "NONE",
            "mismatch": False,
            "fee_qr": False,
            "qr_info": qr_info,
            "ocr_status": ocr_status or "manual_text",
            "ocr_message": ocr_message or "Text read directly from input box (browser/CLI has no offline OCR library bundled).",
            "verdict_detail": fallback_msg,
        }

    if qr_info["kind"] == "upi":
        pa = qr_info["pa"]
        pn = qr_info["pn"]
        am_raw = qr_info["am"]
        try:
            am_val = float(re.sub(r"[^0-9.]", "", am_raw)) if am_raw else 0.0
        except ValueError:
            am_val = 0.0
        fee_qr = am_val > 0 or bool(pa)

        payee_tokens = set(re.findall(r"[a-z]{3,}", f"{pn.lower()} {pa.split('@')[0].lower()}"))
        has_company_match = bool(comp_tokens and any(ct in payee_tokens or any(ct in pt for pt in payee_tokens) for ct in comp_tokens))

        mismatch = False
        if company != "Not clearly stated" and comp_tokens and not has_company_match:
            mismatch = True
            detail = (
                f"QR Payee Mismatch: Offer claims '{company}', but UPI QR pays '{pn or pa}' (VPA: {pa or 'unknown'}"
                + (f", Amount: Rs {am_raw}" if am_raw else "")
                + "). Genuine companies do not collect internship payments on personal/mismatched UPI QRs — DO NOT PAY."
            )
            status = "MISMATCH"
        elif am_val > 0:
            detail = (
                f"UPI Payment QR demands Rs {am_raw} to '{pn or pa}' ({pa}) — violates AICTE ₹0 internship rule."
            )
            status = "FEE_QR"
        elif has_company_match:
            detail = f"QR payee '{pn or pa}' matches stated company '{company}' with zero payment amount."
            status = "MATCH"
        else:
            mismatch = bool(pa)
            detail = f"UPI QR points to '{pn or pa}' ({pa}); confirm via official Placement Cell before scanning."
            status = "CAUTION" if not mismatch else "MISMATCH"

        return {
            "status": status,
            "mismatch": mismatch,
            "fee_qr": fee_qr,
            "qr_info": qr_info,
            "ocr_status": ocr_status or "manual_text",
            "ocr_message": ocr_message or "UPI QR payload parsed locally.",
            "verdict_detail": detail,
        }

    if qr_info["kind"] == "url":
        qdom = qr_info["domain"]
        susp = _inspect_domain_suspicion(qdom)
        matches_brand = bool(expected_roots and any(_domains_match(qdom, r) for r in expected_roots))
        matches_sender = bool(details.get("sender_domain") and details["sender_domain"] not in FREE_MAIL_DOMAINS and _domains_match(qdom, details["sender_domain"]))
        matches_comp_tok = bool(comp_tokens and any(ct in _registrable_domain(qdom) for ct in comp_tokens))

        if susp or (company != "Not clearly stated" and not (matches_brand or matches_sender or matches_comp_tok)):
            return {
                "status": "MISMATCH",
                "mismatch": True,
                "fee_qr": False,
                "qr_info": qr_info,
                "ocr_status": ocr_status or "manual_text",
                "ocr_message": ocr_message or "URL QR parsed locally.",
                "verdict_detail": f"QR URL Mismatch: QR redirects to '{qdom}' ({susp or 'does not match official company domain'}). Do NOT scan or login.",
            }
        return {
            "status": "MATCH",
            "mismatch": False,
            "fee_qr": False,
            "qr_info": qr_info,
            "ocr_status": ocr_status or "manual_text",
            "ocr_message": ocr_message or "URL QR parsed locally.",
            "verdict_detail": f"QR link '{qdom}' matches stated company domain ({qr_info['url']}).",
        }

    return {
        "status": "CAUTION",
        "mismatch": False,
        "fee_qr": False,
        "qr_info": qr_info,
        "ocr_status": ocr_status or "manual_text",
        "ocr_message": ocr_message or "Non-UPI QR text read.",
        "verdict_detail": f"QR text decoded: \"{qr_info['raw']}\"",
    }


BROWSER_CORS_NOTE = (
    "Browser CORS note: standalone index.html can run Google Public DNS (DoH), Wikimedia/Wikidata (origin=*), "
    "and CORS-enabled RDAP registries directly. Live backend web reading (search snippets, scam/fee complaint checks, "
    "corporate /careers HTML, and universal RDAP) requires `python holdline.py --serve` or `--cross-verify`."
)

HttpFetcher = Callable[[str, float, dict[str, str] | None], tuple[int, str, dict[str, str], str]]

_LAST_HOST_REQUEST_TS: dict[str, float] = {}
_POLITE_HOST_INTERVAL_S = 0.25


def _now_utc_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _polite_rate_limit(url: str) -> None:
    try:
        import time
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        if not host:
            return
        now = time.monotonic()
        prev = _LAST_HOST_REQUEST_TS.get(host, 0.0)
        wait = _POLITE_HOST_INTERVAL_S - (now - prev)
        if 0 < wait <= 1.0:
            time.sleep(wait)
        _LAST_HOST_REQUEST_TS[host] = time.monotonic()
    except Exception:
        pass


def _default_http_get(
    url: str,
    timeout: float = 4.5,
    headers: dict[str, str] | None = None,
) -> tuple[int, str, dict[str, str], str]:
    """Perform a polite stdlib HTTPS/HTTP GET returning (status, final_url, headers_lower, body)."""
    _polite_rate_limit(url)
    req_headers = {
        "User-Agent": "HOLDLINE-OfferShield/1.0 (https://github.com/agentverse-holdline; student-safety-verification)",
        "Accept": "application/json, application/rss+xml, application/xml, text/html;q=0.9, */*;q=0.5",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read(160_000)
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return int(resp.getcode() or 200), resp.geturl() or url, hdrs, raw.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        raw = b""
        try:
            raw = err.read(64_000)
        except Exception:
            pass
        hdrs = {k.lower(): v for k, v in (err.headers.items() if err.headers else [])}
        return int(err.code), err.geturl() or url, hdrs, raw.decode("utf-8", errors="replace")


# Generic corporate/filler words ignored when counting distinctive company-name tokens in search results
_SEARCH_COMPANY_STOPWORDS = frozenset({
    "pvt", "private", "ltd", "limited", "llp", "inc", "corp", "corporation", "foundation",
    "technologies", "technology", "tech", "systems", "system", "solutions", "solution",
    "services", "service", "labs", "lab", "india", "indian", "global", "digital",
    "nextgen", "next", "gen", "group", "holdings", "company", "co", "enterprises",
    "enterprise", "software", "cloud", "online", "careers", "career", "intern",
    "internship", "internships", "official", "team", "hr", "program", "portal",
})


def _distinctive_company_tokens(company: str) -> list[str]:
    raw_tokens = re.findall(r"[a-z0-9]{3,}", (company or "").lower())
    out: list[str] = []
    for tok in raw_tokens:
        if tok in _SEARCH_COMPANY_STOPWORDS:
            continue
        if tok not in out:
            out.append(tok)
    return out


def _match_search_item_to_company(
    item: dict[str, str],
    company: str,
    official_domains: list[str],
) -> tuple[bool, str]:
    """
    Return (matched, match_basis) strictly requiring:
      - 'official_domain:<host>' if result URL host equals/subdomains an official/verified domain, OR
      - 'exact_phrase' if normalized company phrase appears word-bounded in title+snippet+url, OR
      - 'two_tokens:<t1,t2>' if >=2 distinctive non-stopword company tokens appear in title+snippet+url.
    Single-token weak matches are REJECTED to prevent fake evidence.
    """
    title = str(item.get("title", "") or "")
    snippet = str(item.get("snippet", "") or "")
    url = str(item.get("url", "") or "")
    hay_low = re.sub(r"\s+", " ", f"{title} {snippet} {url}".lower()).strip()

    item_host = _extract_domain_from_url(url)
    if item_host and official_domains:
        for dom in official_domains:
            reg = _registrable_domain(dom)
            if reg and _domains_match(item_host, reg):
                return True, f"official_domain:{reg}"

    comp_clean = re.sub(r"[^a-z0-9 ]+", " ", (company or "").lower())
    comp_clean = re.sub(r"\s+", " ", comp_clean).strip()
    dist_tokens = _distinctive_company_tokens(company)
    if comp_clean and len(comp_clean) >= 6 and dist_tokens and comp_clean not in ("not clearly stated",):
        if re.search(rf"(?<![a-z0-9]){re.escape(comp_clean)}(?![a-z0-9])", hay_low):
            return True, "exact_phrase"

    matched_toks = [tok for tok in dist_tokens if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", hay_low)]
    if len(matched_toks) >= 2:
        return True, f"two_tokens:{','.join(matched_toks[:3])}"

    return False, ""


def _clean_company_tokens(company: str) -> list[str]:
    low = re.sub(
        r"\b(?:pvt\.?|private|ltd\.?|limited|llp|inc\.?|corp\.?|corporation|foundation|"
        r"technologies|technology|systems|solutions|services|labs|india|global)\b",
        " ",
        (company or "").lower(),
    )
    return [tok for tok in re.findall(r"[a-z0-9]{3,}", low)]


def _parse_rdap_registration(rdap_data: dict[str, Any]) -> tuple[str | None, int | None]:
    """Extract (YYYY-MM-DD, age_days) from RDAP events."""
    events = rdap_data.get("events") or []
    reg_str = None
    for ev in events:
        if not isinstance(ev, dict):
            continue
        action = str(ev.get("eventAction", "")).lower()
        if action in ("registration", "created") and ev.get("eventDate"):
            reg_str = str(ev["eventDate"])
            break
    if not reg_str:
        return None, None
    m = re.match(r"(\d{4}-\d{2}-\d{2})", reg_str)
    if not m:
        return None, None
    iso_day = m.group(1)
    try:
        reg_date = datetime.date.fromisoformat(iso_day)
        today = datetime.datetime.now(datetime.timezone.utc).date()
        age_days = max(0, (today - reg_date).days)
        return iso_day, age_days
    except ValueError:
        return None, None


def _build_search_evidence_links(company: str, role: str, domain: str) -> list[dict[str, str]]:
    """Construct transparent manual verification links (never presented as pre-verified findings)."""
    comp_q = company if company and company != "Not clearly stated" else (domain or "internship")
    role_q = role if role and role != "Not mentioned" else "internship"
    links: list[dict[str, str]] = [
        {
            "label": "Google Search: Official Careers",
            "url": f"https://www.google.com/search?q={urllib.parse.quote_plus(f'{comp_q} {role_q} official careers')}",
        },
        {
            "label": "Google Search: Internship Fee / Scam Check",
            "url": f"https://www.google.com/search?q={urllib.parse.quote_plus(f'{comp_q} internship fee scam warning')}",
        },
        {
            "label": "DuckDuckGo: Company + Role",
            "url": f"https://duckduckgo.com/?q={urllib.parse.quote_plus(f'{comp_q} {role_q} internship')}",
        },
    ]
    reg_dom = _registrable_domain(domain)
    if reg_dom:
        links.append({"label": f"Public RDAP ({reg_dom})", "url": f"https://rdap.org/domain/{urllib.parse.quote(reg_dom)}"})
    links.append({"label": "AICTE Official Portal", "url": "https://www.aicte-india.org/"})
    links.append({"label": "National Cybercrime Portal", "url": "https://cybercrime.gov.in/"})
    return links


def _lookup_dns_doh(domain: str, fetcher: HttpFetcher, timeout: float) -> dict[str, Any]:
    reg_dom = _registrable_domain(domain) or domain
    url_mx = f"https://dns.google/resolve?name={urllib.parse.quote(reg_dom)}&type=MX"
    try:
        status, final_url, _, body = fetcher(url_mx, timeout, {"Accept": "application/dns-json"})
        if status != 200:
            return {"state": "unverified", "url": url_mx, "detail": f"DNS DoH returned HTTP {status} — could not verify."}
        data = json.loads(body)
        dns_status = int(data.get("Status", -1))
        answers = data.get("Answer") or []
        if dns_status == 3:
            return {"state": "nxdomain", "url": url_mx, "detail": f"DNS NXDOMAIN — '{reg_dom}' does not exist."}
        if dns_status == 0 and answers:
            return {"state": "active", "url": url_mx, "detail": f"Active MX record(s) found for '{reg_dom}' ({len(answers)} record(s))."}
        if dns_status == 0:
            url_a = f"https://dns.google/resolve?name={urllib.parse.quote(reg_dom)}&type=A"
            st_a, _, _, body_a = fetcher(url_a, timeout, {"Accept": "application/dns-json"})
            if st_a == 200:
                da = json.loads(body_a)
                if int(da.get("Status", -1)) == 3:
                    return {"state": "nxdomain", "url": url_a, "detail": f"DNS NXDOMAIN — '{reg_dom}' does not exist."}
                ans_a = da.get("Answer") or []
                if ans_a:
                    return {"state": "active", "url": url_a, "detail": f"DNS A record active for '{reg_dom}' (no MX mail server)."}
            return {"state": "no_records", "url": url_mx, "detail": f"Domain '{reg_dom}' returned empty DNS A/MX answers."}
        return {"state": "unverified", "url": url_mx, "detail": f"DNS status {dns_status} — could not verify."}
    except Exception:
        return {"state": "unverified", "url": url_mx, "detail": "Could not verify DNS online (offline or request failed)."}


def _lookup_rdap(domain: str, fetcher: HttpFetcher, timeout: float) -> dict[str, Any]:
    reg_dom = _registrable_domain(domain)
    if not reg_dom:
        return {"state": "unverified", "url": "https://rdap.org/", "detail": "No domain available for RDAP lookup."}
    url = f"https://rdap.org/domain/{urllib.parse.quote(reg_dom)}"
    try:
        status, final_url, _, body = fetcher(url, timeout, {"Accept": "application/rdap+json, application/json"})
        if status == 404:
            return {"state": "not_found", "url": url, "detail": f"RDAP returned 404 — '{reg_dom}' has no active registration record."}
        if status != 200:
            return {"state": "unverified", "url": url, "detail": f"RDAP lookup returned HTTP {status} — could not verify domain age."}
        data = json.loads(body)
        iso_day, age_days = _parse_rdap_registration(data)
        if age_days is None:
            return {"state": "unverified", "url": url, "detail": f"RDAP record fetched for '{reg_dom}', but registration date unavailable."}
        return {"state": "ok", "url": url, "iso_day": iso_day, "age_days": age_days}
    except Exception:
        return {"state": "unverified", "url": url, "detail": "Could not verify domain age via RDAP (offline or request blocked)."}


def _lookup_wikidata_official(company: str, fetcher: HttpFetcher, timeout: float) -> dict[str, Any]:
    tokens = _clean_company_tokens(company)
    if not company or company == "Not clearly stated" or not tokens:
        return {"state": "skipped", "url": "", "detail": "No specific company name extracted for knowledge-base lookup."}
    q = urllib.parse.quote(company)
    search_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={q}&srlimit=3&format=json&origin=*"
    try:
        st, _, _, body = fetcher(search_url, timeout, None)
        if st != 200:
            return {"state": "unverified", "url": search_url, "detail": f"Wikipedia API returned HTTP {st} — could not verify."}
        data = json.loads(body)
        hits = (data.get("query") or {}).get("search") or []
        best_hit = None
        for hit in hits:
            title = str(hit.get("title", ""))
            snip = re.sub(r"<[^>]+>", " ", str(hit.get("snippet", "")))
            title_low = title.lower()
            if tokens[0] in title_low:
                best_hit = (title, snip)
                break
        if not best_hit:
            return {"state": "not_found", "url": search_url, "detail": f"No Wikipedia entity found matching '{company}'."}

        title, _ = best_hit
        wiki_url = f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
        official_domains: list[str] = []
        official_url = ""
        pp_url = f"https://en.wikipedia.org/w/api.php?action=query&prop=pageprops&ppprop=wikibase_item&titles={urllib.parse.quote(title)}&format=json&origin=*"
        st_pp, _, _, body_pp = fetcher(pp_url, timeout, None)
        if st_pp == 200:
            pages = ((json.loads(body_pp).get("query") or {}).get("pages") or {}).values()
            qid = next((p.get("pageprops", {}).get("wikibase_item") for p in pages if p.get("pageprops")), None)
            if qid:
                wd_url = f"https://www.wikidata.org/w/api.php?action=wbgetentities&ids={urllib.parse.quote(qid)}&props=claims&format=json&origin=*"
                st_wd, _, _, body_wd = fetcher(wd_url, timeout, None)
                if st_wd == 200:
                    ent = ((json.loads(body_wd).get("entities") or {}).get(qid)) or {}
                    p856 = ((ent.get("claims") or {}).get("P856")) or []
                    for claim in p856:
                        val = (((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value"))
                        if isinstance(val, str) and val.startswith("http"):
                            dom = _extract_domain_from_url(val)
                            if dom:
                                if not official_url:
                                    official_url = val
                                official_domains.append(_registrable_domain(dom))
        return {
            "state": "verified",
            "title": title,
            "wiki_url": wiki_url,
            "official_url": official_url,
            "official_domains": list(dict.fromkeys(official_domains)),
        }
    except Exception:
        return {"state": "unverified", "url": search_url, "detail": "Could not verify company externally (offline or network error)."}


def _extract_official_hr_email_from_html(body: str, official_domain: str) -> str | None:
    """Extract real HR/careers email strictly matching verified official domain (NEVER invent)."""
    raw_emails = re.findall(r"\b([A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,}))\b", body or "")
    candidates: list[tuple[int, str]] = []
    seen: set[str] = set()
    for em, dom in raw_emails:
        em_low = em.strip().lower()
        dom_low = dom.strip().lower()
        if em_low in seen or not _domains_match(dom_low, official_domain):
            continue
        if re.search(r"\.(?:png|jpg|jpeg|svg|gif|webp|css|js)$", em_low):
            continue
        local = em_low.split("@", 1)[0]
        if any(bad in local for bad in ("noreply", "no-reply", "donotreply", "mailer-daemon", "example")):
            continue
        seen.add(em_low)
        priority = 0
        if any(kw in local for kw in ("career", "hr", "campus", "intern", "talent", "recruit", "jobs", "hiring")):
            priority = 2
        elif any(kw in local for kw in ("contact", "info", "support", "hello")):
            priority = 1
        candidates.append((priority, em_low))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (-item[0], item[1]))
    return candidates[0][1]


def _strip_html_snippet(raw_html: str, max_len: int = 220) -> str:
    txt = re.sub(r"(?is)<(?:script|style|noscript)[^>]*>.*?</(?:script|style|noscript)>", " ", raw_html or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return (txt[:max_len] + "…") if len(txt) > max_len else txt


def _parse_rss_items(xml_text: str, max_items: int = 5) -> list[dict[str, str]]:
    """Safely parse RSS <item> entries using stdlib ElementTree."""
    import xml.etree.ElementTree as ET
    items: list[dict[str, str]] = []
    if not xml_text or "<item" not in xml_text.lower():
        return items
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return items
    for el in root.findall(".//item")[:max_items]:
        title = _strip_html_snippet(el.findtext("title") or "", 160)
        link = (el.findtext("link") or "").strip()
        desc = _strip_html_snippet(el.findtext("description") or "", 220)
        pub_date = (el.findtext("pubDate") or "").strip()
        if title or link:
            items.append({
                "title": title,
                "url": link,
                "snippet": desc,
                "pub_date": pub_date,
            })
    return items


def _lookup_web_search_evidence(
    query: str,
    fetcher: HttpFetcher,
    timeout: float,
    source_kind: str = "careers",
) -> dict[str, Any]:
    """Read free public RSS search results (Bing RSS + polite Google News RSS fallback for complaints)."""
    fetched_at = _now_utc_iso()
    q_clean = re.sub(r"\s+", " ", (query or "").strip())
    if not q_clean:
        return {"state": "unverified", "source": "none", "url": "", "fetched_at": fetched_at, "items": [], "detail": "Empty query."}

    sources: list[tuple[str, str]] = [
        ("Bing RSS Search", f"https://www.bing.com/search?format=rss&q={urllib.parse.quote_plus(q_clean)}"),
    ]
    if source_kind == "scam_complaints":
        sources.append((
            "Google News RSS",
            f"https://news.google.com/rss/search?q={urllib.parse.quote_plus(q_clean)}&hl=en-IN&gl=IN&ceid=IN:en",
        ))

    last_url = sources[0][1]
    used_url = ""
    errors: list[str] = []
    all_items: list[dict[str, str]] = []
    used_sources: list[str] = []

    for src_name, url in sources:
        last_url = url
        try:
            st, final_url, _, body = fetcher(url, timeout, None)
            if st in (403, 429, 503):
                errors.append(f"{src_name} HTTP {st} (rate-limited/blocked)")
                continue
            if st == 404:
                errors.append(f"{src_name} HTTP 404")
                continue
            if st != 200:
                errors.append(f"{src_name} HTTP {st}")
                continue
            if re.search(r"\b(?:captcha|verify you are human|unusual traffic)\b", body[:4000], flags=re.IGNORECASE):
                errors.append(f"{src_name} gated by CAPTCHA (skipped)")
                continue
            parsed = _parse_rss_items(body, max_items=5)
            if parsed:
                for it in parsed:
                    it["source"] = src_name
                    it["fetched_at"] = fetched_at
                    all_items.append(it)
                used_sources.append(src_name)
                if not used_url:
                    used_url = final_url or url
                if source_kind == "careers":
                    break
        except Exception as exc:
            errors.append(f"{src_name} unreachable ({type(exc).__name__})")

    if all_items:
        return {
            "state": "verified",
            "source": ", ".join(used_sources),
            "url": used_url or last_url,
            "fetched_at": fetched_at,
            "items": all_items[:6],
            "detail": f"Fetched {len(all_items[:6])} result snippet(s) from {', '.join(used_sources)}."
            + (f" ({'; '.join(errors)})" if errors else ""),
        }
    if errors:
        return {
            "state": "unreachable",
            "source": sources[0][0],
            "url": last_url,
            "fetched_at": fetched_at,
            "items": [],
            "detail": f"Could not fetch live search snippets: {'; '.join(errors)}.",
        }
    return {
        "state": "not_found",
        "source": sources[0][0],
        "url": last_url,
        "fetched_at": fetched_at,
        "items": [],
        "detail": f"Search returned 0 readable RSS result items for '{q_clean}'.",
    }


def _extract_careers_snippet_from_html(body: str) -> str:
    title_m = re.search(r"(?is)<title[^>]*>(.*?)</title>", body or "")
    title = _strip_html_snippet(title_m.group(1), 90) if title_m else ""
    plain = _strip_html_snippet(body, 2200)
    sent_match = None
    fallback_match = None
    for part in re.split(r"(?<=[.!?])\s+", plain):
        if len(part) >= 24 and re.search(r"\b(?:no fee|never charge|do not charge|does not charge|zero[- ]fee)\b", part, flags=re.IGNORECASE):
            sent_match = part[:180].strip()
            break
        if not fallback_match and len(part) >= 28 and re.search(r"\b(?:career|careers|intern|internship|jobs?|hiring|openings|talent|join us)\b", part, flags=re.IGNORECASE):
            fallback_match = part[:180].strip()
    sent_match = sent_match or fallback_match
    if title and sent_match and sent_match.lower() not in title.lower():
        return f"{title} — {sent_match}"[:240]
    if sent_match:
        return sent_match[:240]
    if title:
        return title[:240]
    return plain[:180]


def _lookup_official_careers(
    domain: str,
    fetcher: HttpFetcher,
    timeout: float,
    extra_urls: list[str] | None = None,
) -> dict[str, Any]:
    fetched_at = _now_utc_iso()
    reg_dom = _registrable_domain(domain)
    if not reg_dom:
        return {"state": "unverified", "url": "", "fetched_at": fetched_at, "snippet": "", "official_email": None, "detail": "No official domain candidate to check."}
    candidates: list[str] = []
    if extra_urls:
        for eu in extra_urls:
            eh = _extract_domain_from_url(eu)
            if eh and _domains_match(eh, reg_dom) and re.search(r"career|job|intern|hire|talent", eu, flags=re.IGNORECASE):
                if eu not in candidates:
                    candidates.append(eu)
    for base_u in (f"https://{reg_dom}/careers", f"https://www.{reg_dom}/careers", f"https://{reg_dom}"):
        if base_u not in candidates:
            candidates.append(base_u)
    network_errors = 0
    blocked_statuses = 0
    not_found_count = 0
    for cand_url in candidates[:4]:
        try:
            st, final_url, _, body = fetcher(cand_url, timeout, None)
            if st in (403, 429, 503):
                blocked_statuses += 1
                continue
            if st == 404 or st >= 500:
                not_found_count += 1
                continue
            if 200 <= st < 400:
                final_host = _extract_domain_from_url(final_url)
                if final_host and not _domains_match(final_host, reg_dom):
                    return {
                        "state": "mismatch",
                        "url": final_url,
                        "fetched_at": fetched_at,
                        "snippet": _extract_careers_snippet_from_html(body),
                        "official_email": None,
                        "detail": f"Careers check redirected off-domain to '{final_host}' (expected '{reg_dom}').",
                    }
                text_low = re.sub(r"<[^>]+>", " ", body).lower()
                if re.search(r"\b(?:captcha|verify you are human|cloudflare|attention required)\b", text_low):
                    blocked_statuses += 1
                    continue
                if re.search(r"\b(?:domain (?:is )?for sale|buy this domain|sedo|parkingcrew|godaddy parked)\b", text_low):
                    return {
                        "state": "no_careers",
                        "url": final_url,
                        "fetched_at": fetched_at,
                        "snippet": _extract_careers_snippet_from_html(body),
                        "official_email": None,
                        "detail": f"Domain '{reg_dom}' looks parked/for-sale, with no real careers portal.",
                    }
                found_hr_email = _extract_official_hr_email_from_html(body, reg_dom)
                has_careers = bool(re.search(r"\b(?:career|careers|jobs?|intern|internship|hiring|openings|campus|talent|join us)\b", text_low))
                has_zero_fee = bool(re.search(r"\b(?:no fee|never charge|do not charge|does not charge|no registration fee)\b", text_low))
                snippet = _extract_careers_snippet_from_html(body)
                if has_careers or "/careers" in final_url.lower():
                    note = f"Careers portal reachable (HTTP {st}) on '{reg_dom}'."
                    if has_zero_fee:
                        note += " Page explicitly states zero-fee hiring."
                    if found_hr_email:
                        note += f" Official HR email observed: {found_hr_email}."
                    return {
                        "state": "verified",
                        "url": final_url,
                        "fetched_at": fetched_at,
                        "snippet": snippet,
                        "has_zero_fee": has_zero_fee,
                        "official_email": found_hr_email,
                        "detail": note,
                    }
                return {
                    "state": "no_careers",
                    "url": final_url,
                    "fetched_at": fetched_at,
                    "snippet": snippet,
                    "official_email": found_hr_email,
                    "detail": f"Homepage HTTP {st} reachable, but no careers/internship keywords found.",
                }
        except Exception:
            network_errors += 1

    if blocked_statuses > 0:
        return {
            "state": "unverified",
            "url": candidates[0],
            "fetched_at": fetched_at,
            "snippet": "",
            "official_email": None,
            "detail": "Site returned HTTP 403/429/challenge — could not verify automatically (inspect link manually).",
        }
    if not_found_count >= 2:
        return {
            "state": "no_careers",
            "url": candidates[0],
            "fetched_at": fetched_at,
            "snippet": "",
            "official_email": None,
            "detail": f"No careers page or active homepage found on '{reg_dom}' (HTTP 404).",
        }
    if network_errors == len(candidates[:4]):
        return {
            "state": "unverified",
            "url": candidates[0],
            "fetched_at": fetched_at,
            "snippet": "",
            "official_email": None,
            "detail": "Could not verify official careers page online (offline or connection timed out).",
        }
    return {"state": "no_careers", "url": candidates[0], "fetched_at": fetched_at, "snippet": "", "official_email": None, "detail": f"No careers evidence found for '{reg_dom}'."}


_CV_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_CV_CACHE_LOCK = threading.Lock()
_CV_CACHE_TTL_S = 600.0
_CV_CACHE_MAX = 256
_CV_OVERALL_DEADLINE_S = 20.0


def _cv_cache_get(key: str) -> dict[str, Any] | None:
    now = time.monotonic()
    with _CV_CACHE_LOCK:
        entry = _CV_CACHE.get(key)
        if not entry:
            return None
        ts, val = entry
        if now - ts > _CV_CACHE_TTL_S:
            _CV_CACHE.pop(key, None)
            return None
        return dict(val)


def _cv_cache_set(key: str, val: dict[str, Any]) -> None:
    now = time.monotonic()
    with _CV_CACHE_LOCK:
        if len(_CV_CACHE) >= _CV_CACHE_MAX:
            oldest_key = min(_CV_CACHE, key=lambda k: _CV_CACHE[k][0])
            _CV_CACHE.pop(oldest_key, None)
        _CV_CACHE[key] = (now, dict(val))


def cross_verify_online(
    result: dict[str, Any],
    fetcher: HttpFetcher | None = None,
    timeout: float = 4.0,
) -> dict[str, Any]:
    """Run parallel, bounded online detective verification with TTL cache (never hangs, never invents evidence)."""
    t_start = time.monotonic()
    deadline = t_start + _CV_OVERALL_DEADLINE_S
    per_source_timeout = max(1.0, min(float(timeout), 4.5))
    use_cache = fetcher is None
    cache_hits = 0
    http_get = fetcher or _default_http_get
    details = result["extracted"]
    checks = result["checks"]
    flagged_ids = {c["id"] for c in checks if c["status"] == "FLAG"}

    company = details.get("company", "Not clearly stated")
    role = details.get("role", "Not mentioned")
    sender_email = details.get("sender_email", "Not found")
    sender_domain = details.get("sender_domain", "")
    from_domain = details.get("from_domain", "") or sender_domain
    contact_domain = details.get("contact_domain", "") or sender_domain

    # 1. Identify known brand roots from offline map (never borrow trust for multi-brand lists)
    brand_roots: list[str] = []
    comp_low = company.lower()
    if not comp_low.startswith("multiple claimed brands"):
        for brand, roots in KNOWN_BRAND_DOMAINS.items():
            if re.search(rf"\b{re.escape(brand)}\b", comp_low):
                for r in roots:
                    if r not in brand_roots:
                        brand_roots.append(r)

    sender_usable = bool(sender_domain) and (sender_domain not in FREE_MAIL_DOMAINS) and (sender_domain not in URL_SHORTENERS)
    contact_usable = bool(contact_domain) and (contact_domain not in FREE_MAIL_DOMAINS) and (contact_domain not in URL_SHORTENERS)
    probe_domain = (
        sender_domain if sender_usable
        else (contact_domain if contact_usable else (brand_roots[0] if brand_roots else ""))
    )

    fetched_at = _now_utc_iso()
    comp_q = company if company and company != "Not clearly stated" else (probe_domain or "internship")
    role_q = role if role and role != "Not mentioned" else "internship"
    comp_q_search = re.sub(r"\s*\(NASSCOM claim\)\s*$", "", comp_q, flags=re.IGNORECASE).strip()

    def _cached(cache_key: str, fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        nonlocal cache_hits
        if use_cache:
            hit = _cv_cache_get(cache_key)
            if hit is not None:
                cache_hits += 1
                return hit
        val = fn()
        if use_cache and isinstance(val, dict) and val.get("state") in ("verified", "active", "ok", "nxdomain", "not_found", "no_careers"):
            _cv_cache_set(cache_key, val)
        return val

    def _await(fut, fallback_url: str, label: str) -> dict[str, Any]:
        rem = deadline - time.monotonic()
        if rem <= 0.05:
            return {"state": "unverified", "url": fallback_url, "fetched_at": fetched_at, "items": [], "detail": f"{label} timed out before overall deadline — could not verify."}
        try:
            return fut.result(timeout=min(rem, per_source_timeout + 1.5))
        except FuturesTimeoutError:
            return {"state": "unverified", "url": fallback_url, "fetched_at": fetched_at, "items": [], "detail": f"{label} timed out — could not verify."}
        except Exception as exc:
            return {"state": "unverified", "url": fallback_url, "fetched_at": fetched_at, "items": [], "detail": f"{label} failed ({type(exc).__name__}) — could not verify."}

    # 2. Fan out independent probes in parallel (DNS, RDAP, Wiki, Bing role search, complaint search)
    pool = ThreadPoolExecutor(max_workers=5)
    try:
        f_wiki = pool.submit(_cached, f"wiki:{comp_q_search.lower()}", lambda: _lookup_wikidata_official(comp_q_search, http_get, per_source_timeout))
        f_dns = (
            pool.submit(_cached, f"dns:{_registrable_domain(probe_domain) or probe_domain}", lambda: _lookup_dns_doh(probe_domain, http_get, per_source_timeout))
            if probe_domain else None
        )
        f_rdap = (
            pool.submit(_cached, f"rdap:{_registrable_domain(probe_domain) or probe_domain}", lambda: _lookup_rdap(probe_domain, http_get, per_source_timeout))
            if probe_domain else None
        )
        f_role = pool.submit(
            _cached,
            f"role:{comp_q_search.lower()}|{role_q.lower()}",
            lambda: _lookup_web_search_evidence(f"{comp_q_search} {role_q} internship careers", http_get, per_source_timeout, source_kind="careers"),
        )
        f_cmp = pool.submit(
            _cached,
            f"cmp:{comp_q_search.lower()}",
            lambda: _lookup_web_search_evidence(f"{comp_q_search} internship scam fee complaint warning", http_get, per_source_timeout, source_kind="scam_complaints"),
        )

        wiki_res = _await(f_wiki, "https://en.wikipedia.org/", "Wikipedia/Wikidata")
        dns_res = _await(f_dns, "https://dns.google/", "DNS DoH") if f_dns else {"state": "unverified", "url": "https://dns.google/", "detail": "No corporate domain to resolve in DNS."}
        rdap_res = _await(f_rdap, "https://rdap.org/", "RDAP") if f_rdap else {"state": "unverified", "url": "https://rdap.org/", "detail": "No corporate domain to check in public RDAP."}
        role_search_res = _await(f_role, "https://www.bing.com/", "Web search (company+role)")
        complaint_search_res = _await(f_cmp, "https://www.bing.com/", "Web search (complaints)")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    if wiki_res.get("state") == "verified":
        for wd_dom in wiki_res.get("official_domains", []):
            if wd_dom and wd_dom not in brand_roots:
                brand_roots.append(wd_dom)
    careers_target_domain = brand_roots[0] if brand_roots else probe_domain

    discovered_careers_urls = [
        it["url"] for it in role_search_res.get("items", [])
        if it.get("url") and re.search(r"career|job|intern|hire|talent", it["url"], flags=re.IGNORECASE)
    ]

    if dns_res.get("state") == "nxdomain":
        careers_res = {
            "state": "no_careers",
            "url": f"https://{_registrable_domain(probe_domain)}/careers",
            "fetched_at": fetched_at,
            "snippet": "",
            "detail": f"Domain '{probe_domain}' does not exist in DNS — no careers portal possible.",
        }
    elif careers_target_domain and (deadline - time.monotonic()) > 0.5:
        rem_t = max(1.0, min(per_source_timeout, deadline - time.monotonic()))
        careers_res = _cached(
            f"careers:{_registrable_domain(careers_target_domain) or careers_target_domain}",
            lambda: _lookup_official_careers(careers_target_domain, http_get, rem_t, extra_urls=discovered_careers_urls),
        )
    elif careers_target_domain:
        careers_res = {
            "state": "unverified",
            "url": f"https://{_registrable_domain(careers_target_domain)}/careers",
            "fetched_at": fetched_at,
            "snippet": "",
            "detail": "Skipped /careers HTML fetch (overall deadline reached) — could not verify.",
        }
    else:
        careers_res = {"state": "unverified", "url": "", "fetched_at": fetched_at, "snippet": "", "detail": "No official or corporate domain available to check /careers."}

    evidence_chain: list[dict[str, str]] = []
    extra_penalty = 0
    severe_live_flags: list[str] = []

    # Check A: Email vs Official Domain & Contact Domain Match
    has_freemail = bool(sender_domain and sender_domain in FREE_MAIL_DOMAINS) or (2 in flagged_ids)
    has_lookalike = (3 in flagged_ids) or bool(probe_domain and _inspect_domain_suspicion(probe_domain))
    contact_mismatch = (
        bool(from_domain and contact_domain and not _domains_match(from_domain, contact_domain))
        or bool(sender_domain and contact_domain and not _domains_match(sender_domain, contact_domain))
    )
    brand_mismatch = bool(brand_roots and sender_usable and not any(_domains_match(sender_domain, r) for r in brand_roots))
    official_link = (
        wiki_res.get("official_url")
        or (f"https://{brand_roots[0]}" if brand_roots else (f"https://{_registrable_domain(probe_domain)}" if probe_domain else ""))
    )

    chk_a_pts = 0
    if has_lookalike or brand_mismatch:
        st_lbl = "FLAG"
        vd_lbl = f"Lookalike / unofficial domain ('{sender_domain or probe_domain}' vs official {', '.join(brand_roots) or 'brand'})"
        if contact_mismatch:
            vd_lbl += f"; contact domain mismatch ('{contact_domain}' vs '{from_domain or sender_domain}')"
        chk_a_pts = 30
        extra_penalty += chk_a_pts
        severe_live_flags.append("Lookalike / unofficial domain")
    elif contact_mismatch:
        st_lbl = "MISMATCH"
        vd_lbl = f"Contact domain mismatch ('{contact_domain}' differs from sender '{from_domain or sender_domain}')"
        chk_a_pts = 25
        extra_penalty += chk_a_pts
        severe_live_flags.append("Contact domain mismatch")
    elif has_freemail:
        st_lbl = "FLAG"
        vd_lbl = f"Free-mail sender '{sender_domain or 'gmail/yahoo'}' instead of official company domain"
    elif brand_roots and sender_usable and any(_domains_match(sender_domain, r) for r in brand_roots):
        st_lbl = "VERIFIED"
        vd_lbl = f"Sender domain '{sender_domain}' matches official domain {', '.join(brand_roots)}."
    else:
        st_lbl = "UNVERIFIED"
        vd_lbl = "Could not confirm official domain ownership for unknown company online."

    evidence_chain.append({
        "check": "Email & Contact Domain Match",
        "claim": f"Company: {company} | Sender: {sender_email} | Contact: {contact_domain or 'Not found'}",
        "found_source_label": brand_roots[0] if brand_roots else (probe_domain or "No official URL found"),
        "found_source_url": official_link or "https://www.aicte-india.org/",
        "status": st_lbl,
        "verdict": vd_lbl,
        "points": chk_a_pts,
    })

    # Check B: DNS Existence (A / MX Records via DoH)
    chk_b_pts = 0
    if dns_res["state"] == "nxdomain":
        dns_status, dns_verdict = "FLAG", dns_res["detail"]
        chk_b_pts = 40
        extra_penalty += chk_b_pts
        severe_live_flags.append("Domain does not exist (NXDOMAIN)")
    elif dns_res["state"] == "active":
        dns_status, dns_verdict = "VERIFIED", dns_res["detail"]
    elif dns_res["state"] == "no_records":
        dns_status, dns_verdict = "MISMATCH", dns_res["detail"]
        chk_b_pts = 20
        extra_penalty += chk_b_pts
    else:
        dns_status, dns_verdict = "UNVERIFIED", dns_res["detail"]

    evidence_chain.append({
        "check": "DNS Existence (DoH MX / A)",
        "claim": f"Domain '{probe_domain or 'None'}' actively resolves & receives company mail",
        "found_source_label": "Google Public DNS (DoH)",
        "found_source_url": dns_res["url"],
        "status": dns_status,
        "verdict": dns_verdict,
        "points": chk_b_pts,
    })

    # Check C: Public RDAP Domain Age
    chk_c_pts = 0
    if rdap_res["state"] == "ok":
        age_days = int(rdap_res["age_days"])
        iso_day = rdap_res["iso_day"]
        if age_days < 180:
            rdap_status = "FLAG"
            rdap_verdict = f"Domain very new ({age_days} days old, created {iso_day}) — high scam indicator."
            chk_c_pts = 35
            extra_penalty += chk_c_pts
            severe_live_flags.append(f"Domain very new ({age_days} days)")
        elif age_days < 365:
            rdap_status = "MISMATCH"
            rdap_verdict = f"Domain under 1 year old ({age_days} days, created {iso_day}) — verify carefully."
            chk_c_pts = 15
            extra_penalty += chk_c_pts
        else:
            years_approx = round(age_days / 365.25, 1)
            rdap_status = "VERIFIED"
            rdap_verdict = f"Domain established: registered {iso_day} (~{years_approx} years ago)."
    elif rdap_res["state"] == "not_found":
        rdap_status, rdap_verdict = "FLAG", rdap_res["detail"]
        chk_c_pts = 35
        extra_penalty += chk_c_pts
        severe_live_flags.append("Domain not registered in RDAP")
    else:
        rdap_status, rdap_verdict = "UNVERIFIED", rdap_res["detail"]

    evidence_chain.append({
        "check": "Domain Age (Public RDAP)",
        "claim": f"Registrable domain '{_registrable_domain(probe_domain) or 'None'}' is established",
        "found_source_label": f"RDAP ({_registrable_domain(probe_domain) or 'rdap.org'})",
        "found_source_url": rdap_res["url"],
        "status": rdap_status,
        "verdict": rdap_verdict,
        "points": chk_c_pts,
    })

    # Check D: Official Website & /careers Existence
    chk_d_pts = 0
    if careers_res["state"] == "verified":
        car_status, car_verdict = "VERIFIED", careers_res["detail"]
    elif careers_res["state"] == "mismatch":
        car_status, car_verdict = "MISMATCH", careers_res["detail"]
        chk_d_pts = 25
        extra_penalty += chk_d_pts
        severe_live_flags.append("Careers URL redirects off-domain")
    elif careers_res["state"] == "no_careers":
        car_status, car_verdict = "FLAG", careers_res["detail"]
        chk_d_pts = 25
        extra_penalty += chk_d_pts
        severe_live_flags.append("No careers evidence found")
    else:
        car_status, car_verdict = "UNVERIFIED", careers_res["detail"]

    evidence_chain.append({
        "check": "Official Website & /careers",
        "claim": f"{company} ({careers_target_domain or 'unknown domain'}) publishes careers/internships",
        "found_source_label": careers_res["url"] or (careers_target_domain or "No official URL"),
        "found_source_url": careers_res["url"] or "https://www.google.com/",
        "status": car_status,
        "verdict": car_verdict,
        "points": chk_d_pts,
        "snippet": careers_res.get("snippet", ""),
        "fetched_at": careers_res.get("fetched_at", fetched_at),
        "proves": "Whether the official domain serves a reachable careers page (and any zero-fee policy or HR email printed on it)." if car_status == "VERIFIED" else "Whether a careers page could be confirmed on the target domain.",
        "does_not_prove": "Does NOT guarantee that a specific email/WhatsApp message actually came from that company's HR team.",
    })

    # Check E: Fee Ask vs Official Zero-Fee / AICTE Policy (offline rules already score Check 1)
    has_safety_net_money = any(SAFE_R.startswith(SAFETY_NET_REASON[:20]) for SAFE_R in result.get("verdict_reasons", []))
    fee_demand = (1 in flagged_ids) or has_safety_net_money
    if fee_demand:
        fee_status = "FLAG"
        fee_verdict = (
            f"Fee/money ask ('{details.get('fee_asked', 'flagged')}') contradicts AICTE zero-fee internship rule"
            + (" and official careers zero-fee policy." if careers_res.get("has_zero_fee") else ".")
        )
        severe_live_flags.append("Fee ask vs official no-fee policy")
    else:
        fee_status = "VERIFIED"
        fee_verdict = "No fee/payment asked; aligns with AICTE zero-fee internship mandate."

    evidence_chain.append({
        "check": "Fee Policy vs AICTE / Official Rule",
        "claim": f"Fee asked: {details.get('fee_asked', 'None mentioned')} | Role: {role}",
        "found_source_label": "AICTE Zero-Fee Mandate" + (f" + {careers_target_domain}" if careers_res.get("has_zero_fee") else ""),
        "found_source_url": "https://www.aicte-india.org/",
        "status": fee_status,
        "verdict": fee_verdict,
        "points": 0,
    })

    # Check F: External Company & Role Entity Verification (Wikipedia/Wikidata + Search Links)
    search_links = _build_search_evidence_links(company, role, probe_domain or careers_target_domain)
    chk_f_pts = 0
    if wiki_res["state"] == "verified":
        ext_status = "VERIFIED"
        ext_verdict = f"Verified public entity '{wiki_res['title']}' in Wikipedia/Wikidata."
        ext_src_label = f"Wikipedia: {wiki_res['title']}"
        ext_src_url = wiki_res["wiki_url"]
    elif wiki_res["state"] == "not_found" and (dns_res["state"] == "nxdomain" or careers_res["state"] == "no_careers"):
        ext_status = "FLAG"
        ext_verdict = f"No Wikipedia/Wikidata company entity and no valid careers site for '{company}'."
        ext_src_label = "Wikipedia Search + Manual Search Links"
        ext_src_url = search_links[0]["url"]
        chk_f_pts = 20
        extra_penalty += chk_f_pts
        severe_live_flags.append("Fake / unverified company entity")
    else:
        ext_status = "UNVERIFIED"
        ext_verdict = wiki_res.get("detail") or "Could not verify externally online — inspect the manual search links."
        ext_src_label = "Manual Google Careers Search Link"
        ext_src_url = search_links[0]["url"]

    evidence_chain.append({
        "check": "External Company & Role Evidence",
        "claim": f"Company '{company}' offers '{role}'",
        "found_source_label": ext_src_label,
        "found_source_url": ext_src_url,
        "status": ext_status,
        "verdict": ext_verdict,
        "points": chk_f_pts,
        "fetched_at": fetched_at,
        "proves": "Whether the company exists as a public entity in Wikipedia/Wikidata." if ext_status == "VERIFIED" else "Lack of public entity record combined with missing DNS/careers.",
        "does_not_prove": "Does NOT prove a specific internship offer message is genuine.",
    })

    # Domains eligible for URL-host matching in search results:
    # verified brand roots + active sender domain (never a nonexistent/NXDOMAIN/lookalike fake domain)
    trusted_search_domains: list[str] = list(dict.fromkeys(brand_roots))
    if sender_usable and dns_res.get("state") == "active" and not has_lookalike and not brand_mismatch:
        reg_s = _registrable_domain(sender_domain)
        if reg_s and reg_s not in trusted_search_domains:
            trusted_search_domains.append(reg_s)

    # Check G: Live Web Search Snippets (Company + Role + Internship)
    role_items = role_search_res.get("items", [])
    matched_role_item = None
    matched_role_basis = ""
    for it in role_items:
        is_match, basis = _match_search_item_to_company(it, comp_q, trusted_search_domains)
        if is_match:
            matched_role_item = it
            matched_role_basis = basis
            break
    if matched_role_item:
        ws_status = "VERIFIED"
        ws_snippet = f"{matched_role_item['title']} — {matched_role_item.get('snippet', '')}".strip(" —")[:240]
        if matched_role_basis.startswith("official_domain:"):
            dom_lbl = matched_role_basis.split(":", 1)[1]
            ws_verdict = (
                f"Result URL host matches official domain '{dom_lbl}' "
                f"(does NOT confirm sub-name '{comp_q}' or sender identity): \"{ws_snippet}\""
            )
        elif matched_role_basis == "exact_phrase":
            ws_verdict = f"Live search snippet matched exact company phrase '{comp_q}': \"{ws_snippet}\""
        else:
            tok_lbl = matched_role_basis.split(":", 1)[1]
            ws_verdict = f"Live search snippet matched distinctive tokens [{tok_lbl}] for '{comp_q}': \"{ws_snippet}\""
        ws_src_lbl = f"{matched_role_item.get('source', 'Web Search')}: {matched_role_item['title'][:55]}"
        ws_src_url = matched_role_item["url"] or role_search_res["url"]
    elif role_items:
        # Search returned results, but NONE passed strict company match -> NEVER mark VERIFIED
        ws_status = "NOT FOUND"
        closest = role_items[0]
        unmatched_ex = f"{closest.get('title', '')} ({closest.get('url', '')})".strip()
        ws_snippet = f"Unmatched example (NOT verified): {unmatched_ex}"[:240]
        ws_verdict = (
            f"Search returned {len(role_items)} result(s), but none matched '{comp_q}' closely enough "
            f"(requires exact phrase, 2+ distinctive tokens, or official domain URL). {ws_snippet}"
        )
        ws_src_lbl = f"{role_search_res.get('source', 'Bing RSS Search')} (no match)"
        ws_src_url = role_search_res["url"]
    elif role_search_res["state"] == "not_found":
        ws_status = "NOT FOUND"
        ws_snippet = ""
        ws_verdict = f"No live search result snippets returned for '{comp_q}' ({role_q})."
        ws_src_lbl = role_search_res.get("source", "Bing RSS Search")
        ws_src_url = role_search_res["url"]
    else:
        ws_status = "UNVERIFIED"
        ws_snippet = ""
        ws_verdict = role_search_res.get("detail") or "Live web search unreachable — could not verify."
        ws_src_lbl = role_search_res.get("source", "Bing RSS Search")
        ws_src_url = role_search_res["url"]

    evidence_chain.append({
        "check": "Web Search: Company & Role",
        "claim": f"Live web search corroborates '{comp_q}' hiring for '{role_q}'",
        "found_source_label": ws_src_lbl,
        "found_source_url": ws_src_url,
        "status": ws_status,
        "verdict": ws_verdict,
        "points": 0,
        "snippet": ws_snippet,
        "fetched_at": role_search_res.get("fetched_at", fetched_at),
        "proves": "Public web pages match this exact company phrase, 2+ distinctive tokens, or official domain URL." if ws_status == "VERIFIED" else "Search did not return a close enough match to corroborate this company name.",
        "does_not_prove": "Does NOT verify sender identity or rule out brand impersonation.",
    })

    # Check H: Live Web Search Snippets (Scam / Fee Complaints)
    complaint_items = complaint_search_res.get("items", [])
    complaint_kw_re = re.compile(
        r"\b(?:scam|fraud|fake|cheating|complaint|duped|phishing|impersonat\w*|extort\w*|beware|warning|alert|registration\s+fee|security\s+deposit)\b",
        flags=re.IGNORECASE,
    )
    advisory_no_fee_re = re.compile(
        r"\b(?:does\s+not\s+charge|do\s+not\s+charge|never\s+charges?|no\s+fee|zero\s+fee|beware\s+of\s+(?:fake|fraudulent))\b",
        flags=re.IGNORECASE,
    )
    complaint_hit = None
    advisory_hit = None
    matched_complaint_items: list[tuple[dict[str, str], str]] = []
    for it in complaint_items:
        is_match, basis = _match_search_item_to_company(it, comp_q, trusted_search_domains)
        if not is_match:
            continue
        matched_complaint_items.append((it, basis))
        hay = f"{it.get('title', '')} {it.get('snippet', '')}"
        item_host = _extract_domain_from_url(it.get("url", ""))
        on_official = bool(item_host and brand_roots and any(_domains_match(item_host, r) for r in brand_roots))
        if complaint_kw_re.search(hay):
            if on_official and advisory_no_fee_re.search(hay):
                advisory_hit = advisory_hit or it
            else:
                complaint_hit = complaint_hit or it

    chk_h_pts = 0
    if complaint_hit:
        cmp_status = "MISMATCH"
        chk_h_pts = 10
        extra_penalty += chk_h_pts
        cmp_snippet = f"{complaint_hit['title']} — {complaint_hit.get('snippet', '')}".strip(" —")[:240]
        cmp_verdict = f"Scam/fee complaint report found online matching '{comp_q}': \"{cmp_snippet}\""
        cmp_src_lbl = f"{complaint_hit.get('source', 'Web Search')}: {complaint_hit['title'][:55]}"
        cmp_src_url = complaint_hit["url"] or complaint_search_res["url"]
    elif advisory_hit:
        cmp_status = "VERIFIED"
        cmp_snippet = f"{advisory_hit['title']} — {advisory_hit.get('snippet', '')}".strip(" —")[:240]
        cmp_verdict = f"Official zero-fee / fake-offer advisory found: \"{cmp_snippet}\""
        cmp_src_lbl = f"Official Advisory: {advisory_hit['title'][:50]}"
        cmp_src_url = advisory_hit["url"] or complaint_search_res["url"]
    elif matched_complaint_items:
        cmp_status = "VERIFIED"
        first_it = matched_complaint_items[0][0]
        cmp_snippet = f"{first_it['title']} — {first_it.get('snippet', '')}".strip(" —")[:200]
        cmp_verdict = (
            f"Read {len(complaint_items)} result(s) ({len(matched_complaint_items)} closely matching '{comp_q}'); "
            f"no direct fee/scam complaint found — absence proves nothing."
        )
        cmp_src_lbl = complaint_search_res.get("source", "Bing RSS Search")
        cmp_src_url = complaint_search_res["url"]
    elif complaint_items:
        cmp_status = "NOT FOUND"
        closest_c = complaint_items[0]
        cmp_snippet = f"Unmatched example (NOT verified): {closest_c.get('title', '')} ({closest_c.get('url', '')})"[:240]
        cmp_verdict = (
            f"Read {len(complaint_items)} result(s), but none matched '{comp_q}' closely enough to evaluate complaints "
            f"— absence proves nothing."
        )
        cmp_src_lbl = f"{complaint_search_res.get('source', 'Bing RSS Search')} (no match)"
        cmp_src_url = complaint_search_res["url"]
    elif complaint_search_res["state"] == "not_found":
        cmp_status = "NOT FOUND"
        cmp_snippet = ""
        cmp_verdict = f"Read 0 complaint results for '{comp_q}' — absence proves nothing."
        cmp_src_lbl = complaint_search_res.get("source", "Bing RSS Search")
        cmp_src_url = complaint_search_res["url"]
    else:
        cmp_status = "UNVERIFIED"
        cmp_snippet = ""
        cmp_verdict = complaint_search_res.get("detail") or "Complaint search unreachable — could not verify."
        cmp_src_lbl = complaint_search_res.get("source", "Bing RSS Search")
        cmp_src_url = complaint_search_res["url"]

    evidence_chain.append({
        "check": "Web Search: Scam / Fee Complaints",
        "claim": f"Check public web & news for scam/fee complaints mentioning '{comp_q}'",
        "found_source_label": cmp_src_lbl,
        "found_source_url": cmp_src_url,
        "status": cmp_status,
        "verdict": cmp_verdict,
        "points": chk_h_pts,
        "snippet": cmp_snippet,
        "fetched_at": complaint_search_res.get("fetched_at", fetched_at),
        "proves": "Public warning/complaint reports mention this name and scam/fee terms." if complaint_hit else "What public search returned for complaint keywords today.",
        "does_not_prove": "Online complaints (or lack of complaints) alone do NOT prove this specific offer is fake or safe.",
    })

    backend_sources = [
        {"source": "Google Public DNS (DoH)", "state": dns_res.get("state", "unverified"), "url": dns_res.get("url", ""), "fetched_at": fetched_at, "detail": dns_res.get("detail", "")},
        {"source": "Public RDAP", "state": rdap_res.get("state", "unverified"), "url": rdap_res.get("url", ""), "fetched_at": fetched_at, "detail": rdap_res.get("detail", "")},
        {"source": "Wikipedia / Wikidata API", "state": wiki_res.get("state", "unverified"), "url": wiki_res.get("wiki_url") or wiki_res.get("url", ""), "fetched_at": fetched_at, "detail": wiki_res.get("detail", "") or wiki_res.get("title", "")},
        {"source": "Official Website & /careers HTML", "state": careers_res.get("state", "unverified"), "url": careers_res.get("url", ""), "fetched_at": careers_res.get("fetched_at", fetched_at), "detail": careers_res.get("detail", "")},
        {"source": "Web Search (Company + Role)", "state": role_search_res.get("state", "unverified"), "url": role_search_res.get("url", ""), "fetched_at": role_search_res.get("fetched_at", fetched_at), "detail": role_search_res.get("detail", "")},
        {"source": "Web Search (Scam / Fee Complaints)", "state": complaint_search_res.get("state", "unverified"), "url": complaint_search_res.get("url", ""), "fetched_at": complaint_search_res.get("fetched_at", fetched_at), "detail": complaint_search_res.get("detail", "")},
    ]

    # Compute honest combined verdict (NEVER upgrade on missing evidence)
    offline_verdict = result["verdict"]
    offline_score = result["risk_score"]
    combined_score = min(100, offline_score + extra_penalty)

    live_network_rows = evidence_chain[1:4] + [evidence_chain[5]]  # DNS, RDAP, Careers, External Entity
    live_verified_count = sum(1 for row in live_network_rows if row["status"] == "VERIFIED")
    domain_corroborated = (dns_res["state"] == "active") and (
        rdap_status == "VERIFIED" or car_status == "VERIFIED" or ext_status == "VERIFIED"
    )
    any_flag_or_mismatch = any(row["status"] in ("FLAG", "MISMATCH") for row in evidence_chain)

    if offline_verdict == "DO NOT PAY" or combined_score >= 50 or severe_live_flags:
        if any(f in severe_live_flags for f in (
            "Domain does not exist (NXDOMAIN)",
            "Fee ask vs official no-fee policy",
            "Lookalike / unofficial domain",
            "Fake / unverified company entity",
        )) or combined_score >= 50 or offline_verdict == "DO NOT PAY":
            combined_verdict = "DO NOT PAY"
            combined_score = max(combined_score, 65)
        else:
            combined_verdict = "VERIFY FIRST"
            combined_score = max(combined_score, 35)
    elif offline_verdict == "VERIFY FIRST" or any_flag_or_mismatch:
        combined_verdict = "VERIFY FIRST"
    elif domain_corroborated:
        combined_verdict = "LOOKS SAFE"
    else:
        combined_verdict = "VERIFY FIRST"
        combined_score = max(combined_score, 20)

    if live_verified_count == 0 and not severe_live_flags and not any_flag_or_mismatch:
        mode = "offline"
        summary = (
            "Could not verify online (offline / network unavailable). "
            f"Offline fallback kept ({offline_verdict} {offline_score}/100) — never upgraded to SAFE without evidence."
        )
    elif any_flag_or_mismatch:
        mode = "live" if live_verified_count > 0 else "partial"
        flags_text = "; ".join(row["verdict"] for row in evidence_chain if row["status"] in ("FLAG", "MISMATCH"))
        summary = f"Cross-verification detected discrepancies: {flags_text}"
    elif combined_verdict == "LOOKS SAFE":
        mode = "live"
        summary = "Online checks corroborated active DNS, established domain / official careers, and zero fee demand."
    else:
        mode = "partial"
        summary = "Some online checks could not complete — keep VERIFY FIRST and confirm with your Placement Cell."

    return {
        "mode": mode,
        "offline_fallback": {
            "verdict": offline_verdict,
            "risk_score": offline_score,
            "engine": "OfferShield 9-Check + Safety Net",
        },
        "combined_verdict": combined_verdict,
        "combined_score": combined_score,
        "summary": summary,
        "probe_domain": probe_domain,
        "official_candidates": brand_roots,
        "official_hr_email": careers_res.get("official_email"),
        "official_hr_source_url": careers_res.get("url") if careers_res.get("official_email") else "",
        "evidence_chain": evidence_chain,
        "backend_sources": backend_sources,
        "fetched_at": fetched_at,
        "elapsed_ms": int((time.monotonic() - t_start) * 1000),
        "cache_hits": cache_hits,
        "search_links": search_links,
        "cors_note": BROWSER_CORS_NOTE,
    }


FP_STORAGE_VERSION = 1

_FP_UPI_RE = re.compile(
    r"\b([a-z0-9._-]{2,}@(?:okaxis|okicici|okhdfcbank|oksbi|ybl|ibl|axl|paytm|ptyes|ptaxis|upi|"
    r"icici|sbi|hdfcbank|axisbank|kotak|apl|fampay|jupiteraxis|freecharge))\b",
    flags=re.IGNORECASE,
)
_FP_PHONE_RE = re.compile(
    r"(?:wa\.me\/(?:91)?|(?<!\d)(?:\+?91[\s\-./]?|0)?)([6-9]\d(?:[\s\-]?\d){8})(?!\d)",
    flags=re.IGNORECASE,
)


def _is_known_brand_domain_any(domain: str) -> bool:
    d = _registrable_domain(domain)
    if not d:
        return False
    return any(d == root or domain.lower().endswith("." + root) for roots in KNOWN_BRAND_DOMAINS.values() for root in roots)


def _hash_fingerprint(kind: str, canonical_value: str) -> str:
    payload = f"holdline-fp-v{FP_STORAGE_VERSION}:{kind}:{canonical_value}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _extract_fingerprint_candidates(clean_text: str, details: dict[str, Any]) -> list[tuple[str, str]]:
    """Extract privacy-safe SHA-256 (kind, hex_digest) pairs — never stores raw PII or offer text."""
    seen: set[str] = set()
    candidates: list[tuple[str, str]] = []

    def _add(kind: str, norm_val: str) -> None:
        if not norm_val:
            return
        digest = _hash_fingerprint(kind, norm_val)
        if digest not in seen:
            seen.add(digest)
            candidates.append((kind, digest))

    # 1. UPI / VPA handles (exclusively payment-collector identifiers)
    for m in _FP_UPI_RE.finditer(clean_text):
        _add("upi", m.group(1).strip().lower())

    # 2. 10-digit mobile / WhatsApp numbers (excluding currency amounts)
    for m in _FP_PHONE_RE.finditer(clean_text):
        prefix = clean_text[max(0, m.start() - 12):m.start()].lower()
        if re.search(r"(?:rs\.?|inr|₹|\$)\s*$", prefix):
            continue
        digits = re.sub(r"\D", "", m.group(1))
        if len(digits) == 10 and digits[0] in "6789":
            _add("phone", digits)

    # 3. Non-brand emails (hash exact email; protect known brand emails against spoof poisoning)
    for em in details.get("all_emails", []):
        em_low = em.strip().lower()
        if "@" not in em_low:
            continue
        _, em_dom = em_low.split("@", 1)
        if not _is_known_brand_domain_any(em_dom):
            _add("email", em_low)

    # 4. Non-freemail, non-brand custom scam domains (e.g. infosys-careers-hub.xyz)
    dom_pool = set(details.get("all_domains", []))
    if details.get("contact_domain"):
        dom_pool.add(details["contact_domain"])
    for url in details.get("urls", []):
        ud = _extract_domain_from_url(url)
        if ud:
            dom_pool.add(ud)
    for dom in dom_pool:
        reg = _registrable_domain(dom)
        if not reg or reg in FREE_MAIL_DOMAINS or reg in NON_OFFICIAL_SITE_DOMAINS or _is_known_brand_domain_any(reg):
            continue
        _add("domain", reg)

    # 5. Normalized message skeleton pattern (strips names, emails, URLs, phones, digits while keeping fee/negation wording)
    skel = clean_text.lower()
    skel = re.sub(r"^(?:dear|hi|hello)\s+[a-z][a-z\s.]{0,30}[,!:\n]", " ", skel)
    skel = re.sub(r"\b[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b", " <e> ", skel)
    skel = re.sub(r"(?:https?://|www\.)\S+", " <u> ", skel)
    skel = re.sub(r"\d[\d,./\-]*", " <n> ", skel)
    skel = re.sub(r"[^a-z<> ]+", " ", skel)
    skel = re.sub(r"\s+", " ", skel).strip()
    if len(skel) >= 35:
        _add("pattern", skel)

    return candidates


def load_fingerprint_store(store_path: Path | None) -> dict[str, Any]:
    """Load persisted hash-only fingerprint store safely (zero raw personal data)."""
    if store_path is None or not store_path.is_file():
        return {"version": FP_STORAGE_VERSION, "hashes": {}}
    try:
        data = json.loads(store_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("hashes"), dict):
            return {"version": int(data.get("version", FP_STORAGE_VERSION)), "hashes": data["hashes"]}
    except Exception:
        pass
    return {"version": FP_STORAGE_VERSION, "hashes": {}}


def save_fingerprint_store(store_path: Path | None, store_data: dict[str, Any]) -> None:
    if store_path is None:
        return
    store_path.parent.mkdir(parents=True, exist_ok=True)
    store_path.write_text(json.dumps(store_data, indent=2) + "\n", encoding="utf-8")


def clear_fingerprint_store(store_path: Path | None = ...) -> int:  # type: ignore[assignment]
    """Clear stored scammer hashes and return count cleared."""
    target_path = CAMPUS_FINGERPRINTS_PATH if store_path is ... else store_path
    prev = load_fingerprint_store(target_path).get("hashes", {})
    count = len(prev)
    if target_path is not None and target_path.is_file():
        target_path.unlink()
    return count


def _is_strong_scam_for_memory(
    verdict: str,
    risk_score: int,
    checks: list[dict[str, Any]],
    cross_verification: dict[str, Any] | None = None,
) -> bool:
    """Learn fingerprints ONLY from confirmed DO NOT PAY offers with strong scam evidence."""
    if verdict == "DO NOT PAY":
        flagged = {c["id"]: c for c in checks if c["status"] == "FLAG"}
        if 1 in flagged:
            return True
        if 8 in flagged and flagged[8].get("critical_otp"):
            return True
        if risk_score >= 65:
            return True
    if cross_verification and cross_verification.get("combined_verdict") == "DO NOT PAY":
        return True
    return False


def run_skeptic_check(
    clean_text: str,
    details: dict[str, Any],
    checks: list[dict[str, Any]],
    verdict: str,
    reasons: list[str],
    cross_verification: dict[str, Any] | None = None,
    fingerprint_hits: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Skeptic pass: actively try to prove the offer is legitimate before accusing as scam."""
    flagged = {c["id"]: c for c in checks if c["status"] == "FLAG"}
    legit_signals: list[str] = []
    disqualifiers: list[str] = []

    if 1 not in flagged and not any(r.startswith("Safety net:") for r in reasons):
        legit_signals.append("No direct fee, deposit, or hidden payment demand detected")
    if details.get("sender_domain") and 2 not in flagged and 3 not in flagged:
        legit_signals.append(f"Non-freemail, non-lookalike sender domain ({details['sender_domain']})")
    if 5 not in flagged and details.get("stipend", "Not mentioned") != "Not mentioned":
        legit_signals.append(f"Realistic intern stipend ({details['stipend']})")
    if 9 not in flagged and re.search(r"\b(?:interview|coding\s+test|aptitude\s+test|technical\s+round|assessment|panel)\b", clean_text, flags=re.IGNORECASE):
        legit_signals.append("Mentions completed interview/assessment step")
    if 6 not in flagged:
        legit_signals.append("Provides physical address and/or official website")
    if re.search(r"\b(?:salary\s+account|ifsc|after\s+joining|reimburs(?:ed|e)|viewing\s+only|provided\s+free)\b", clean_text, flags=re.IGNORECASE):
        legit_signals.append("Contains normal post-selection onboarding language")

    if cross_verification:
        for row in cross_verification.get("evidence_chain", []):
            if row["status"] == "VERIFIED" and row["check"] in ("DNS Existence (DoH MX / A)", "Domain Age (Public RDAP)", "Official Website & /careers", "External Company & Role Evidence"):
                legit_signals.append(f"Online {row['check']}: {row['verdict']}")
            elif row["status"] in ("FLAG", "MISMATCH"):
                disqualifiers.append(f"{row['check']}: {row['verdict']}")

    if fingerprint_hits:
        disqualifiers.append(
            f"Campus Shield memory matched {len(fingerprint_hits)} confirmed scammer hash(es) ({', '.join(h['kind'] for h in fingerprint_hits)})"
        )
    if 1 in flagged:
        disqualifiers.append(f"AICTE zero-fee rule broken ({flagged[1]['evidence']})")
    if 8 in flagged and flagged[8].get("critical_otp"):
        disqualifiers.append(f"OTP / remote-control / risky APK request ({flagged[8]['evidence']})")
    for r in reasons:
        if r.startswith("Safety net:"):
            disqualifiers.append(r)

    for cid in (2, 3, 4, 5, 7, 9):
        if cid in flagged and cid not in (1, 8):
            disqualifiers.append(f"{flagged[cid]['name']}: {flagged[cid]['evidence']}")

    effective_verdict = (cross_verification or {}).get("combined_verdict", verdict)
    if fingerprint_hits or effective_verdict == "DO NOT PAY" or verdict == "DO NOT PAY":
        outcome = "REFUTED"
        legit_str = "; ".join(legit_signals[:3]) if legit_signals else "No strong legit signals present"
        disq_str = "; ".join(disqualifiers[:3]) if disqualifiers else "Multiple high-risk scam flags"
        conclusion = (
            f"Tried proving offer is legit (noted: {legit_str}), but hard fraud evidence refutes innocence ({disq_str}). Accusation sustained: DO NOT PAY."
        )
    elif effective_verdict == "VERIFY FIRST" or verdict == "VERIFY FIRST":
        outcome = "CAUTION"
        if 2 in flagged and 1 not in flagged and not (8 in flagged and flagged[8].get("critical_otp")):
            conclusion = (
                "Benign startup explanation is plausible (webmail/early-stage domain with zero fee or OTP ask). Do not falsely accuse as DO NOT PAY — keep VERIFY FIRST."
            )
        else:
            conclusion = (
                "Could not confirm full legitimacy (missing domain verification or caution flags). Keep VERIFY FIRST and never auto-upgrade to SAFE."
            )
    else:
        outcome = "EXONERATED"
        conclusion = (
            f"Tried fraud hypotheses and found consistent exculpatory signals ({'; '.join(legit_signals[:4])}) with zero payment, OTP, or spoofing disqualifiers."
        )

    return {
        "outcome": outcome,
        "hypothesis": "Could this offer be explained as legitimate without fraud?",
        "legit_signals": legit_signals,
        "disqualifiers": disqualifiers,
        "conclusion": conclusion,
    }


def build_investigation_trace(
    details: dict[str, Any],
    checks: list[dict[str, Any]],
    reasons: list[str],
    risk_score: int,
    verdict: str,
    cross_verification: dict[str, Any] | None,
    skeptic: dict[str, Any],
    fp_mem: dict[str, Any],
) -> list[dict[str, str]]:
    """Produce ordered 6-step detective trace (extract -> safety_net -> cross_verify -> skeptic -> fingerprint -> verdict)."""
    flagged = [c for c in checks if c["status"] == "FLAG"]
    sn_reasons = [r for r in reasons if r.startswith("Safety net:")]

    # Step 1: Extract
    step1_detail = (
        f"Company: {details['company']} | Role: {details.get('role', 'Not mentioned')} | "
        f"Sender: {details['sender_domain'] or 'None'} | Contact: {details.get('contact_domain') or 'None'}"
    )
    # Step 2: Safety Net + 9 Rules
    if flagged or sn_reasons:
        st2 = "FLAGGED"
        det2 = f"{len(flagged)}/9 rule(s) flagged" + (f" + Safety Net triggered" if sn_reasons else "")
    else:
        st2 = "CLEAR"
        det2 = "0/9 rules flagged and 0 Safety-Net triggers"

    # Step 3: Cross-Verify
    if cross_verification:
        cv_mode = cross_verification["mode"].upper()
        st3 = "VERIFIED" if cross_verification["combined_verdict"] == "LOOKS SAFE" else (
            "UNVERIFIED" if cross_verification["mode"] == "offline" else "CHECKED"
        )
        det3 = f"[{cv_mode}] {cross_verification['summary']}"
    else:
        st3 = "OFFLINE"
        det3 = "Offline mode active (OfferShield 9-Check + Safety Net). Run --cross-verify or click Cross-verify online."

    # Step 4: Skeptic
    st4 = skeptic["outcome"]
    det4 = skeptic["conclusion"]

    # Step 5: Fingerprint Memory
    hits = fp_mem.get("hits", [])
    if hits:
        st5 = "HIT"
        h0 = hits[0]
        det5 = f"Matched confirmed scammer {h0['kind']} hash #{h0['hash_prefix']} (seen {h0['seen_count']}x since {h0['first_seen']}) even in new wording."
    elif fp_mem.get("learned_count", 0) > 0:
        st5 = "LEARNED"
        det5 = f"0 prior hits; hashed & stored {fp_mem['learned_count']} new scammer hash(es) (no PII). Campus Memory: {fp_mem['total_stored']} hash(es)."
    else:
        st5 = "CLEAR"
        det5 = f"0 hits across {fp_mem.get('candidate_count', 0)} hashed indicator(s); 0 learned (only strong DO NOT PAY offers learn). Memory: {fp_mem.get('total_stored', 0)}."

    # Step 6: Verdict
    final_v = (cross_verification or {}).get("combined_verdict", verdict) if cross_verification else verdict
    final_s = (cross_verification or {}).get("combined_score", risk_score) if cross_verification else risk_score
    st6 = final_v
    det6 = f"{final_v} ({final_s}/100)" + (" — backed by Campus Shield fingerprint" if hits else "")

    return [
        {"step": "01 Extract", "key": "extract", "status": "DONE", "detail": step1_detail},
        {"step": "02 Safety Net", "key": "safety_net", "status": st2, "detail": det2},
        {"step": "03 Cross-Verify", "key": "cross_verify", "status": st3, "detail": det3},
        {"step": "04 Skeptic Check", "key": "skeptic", "status": st4, "detail": det4},
        {"step": "05 Fingerprint Memory", "key": "fingerprint", "status": st5, "detail": det5},
        {"step": "06 Verdict", "key": "verdict", "status": st6, "detail": det6},
    ]


def _pdf_unescape_literal(raw_bytes: bytes) -> bytes:
    """Decode PDF literal string escapes inside (...) cleanly."""
    out = bytearray()
    i = 0
    n = len(raw_bytes)
    esc_map = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
    while i < n:
        ch = raw_bytes[i]
        if ch != 92:  # '\\'
            out.append(ch)
            i += 1
            continue
        i += 1
        if i >= n:
            break
        nxt = raw_bytes[i]
        if nxt in esc_map:
            out.append(esc_map[nxt])
            i += 1
        elif nxt in (10, 13):  # line continuation
            if nxt == 13 and i + 1 < n and raw_bytes[i + 1] == 10:
                i += 2
            else:
                i += 1
        elif 48 <= nxt <= 55:  # octal \ddd
            oct_digits = bytes([nxt])
            i += 1
            for _ in range(2):
                if i < n and 48 <= raw_bytes[i] <= 55:
                    oct_digits += bytes([raw_bytes[i]])
                    i += 1
                else:
                    break
            out.append(int(oct_digits, 8) & 0xFF)
        else:
            out.append(nxt)
            i += 1
    return bytes(out)


def _decode_pdf_hex_to_text(hex_str: str, cmap: dict[str, str]) -> str:
    """Decode a PDF <HEX> token using optional ToUnicode CMap or UTF-16BE / Latin1."""
    clean_hex = re.sub(r"\s+", "", hex_str)
    if not clean_hex:
        return ""
    if len(clean_hex) % 2 == 1:
        clean_hex += "0"
    if cmap:
        # Try 4-hex-digit (CID) then 2-hex-digit lookups
        if len(clean_hex) >= 4 and len(clean_hex) % 4 == 0:
            chunks = [clean_hex[i:i + 4].upper() for i in range(0, len(clean_hex), 4)]
            if any(c in cmap for c in chunks):
                return "".join(cmap.get(c, bytes.fromhex(c).decode("utf-16-be", errors="ignore")) for c in chunks)
        chunks2 = [clean_hex[i:i + 2].upper() for i in range(0, len(clean_hex), 2)]
        if any(c in cmap for c in chunks2):
            return "".join(cmap.get(c, bytes.fromhex(c).decode("latin-1", errors="ignore")) for c in chunks2)
    try:
        raw = bytes.fromhex(clean_hex)
    except ValueError:
        return ""
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="ignore")
    if len(raw) >= 2 and raw[0] == 0 and len(raw) % 2 == 0:
        return raw.decode("utf-16-be", errors="ignore")
    return raw.decode("latin-1", errors="ignore")


def _parse_tounicode_cmap(stream_text: str) -> dict[str, str]:
    """Parse beginbfchar / beginbfrange entries from a PDF ToUnicode CMap stream."""
    cmap: dict[str, str] = {}
    for blk in re.finditer(r"beginbfchar\s+(.*?)\s+endbfchar", stream_text, flags=re.DOTALL):
        for pair in re.finditer(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk.group(1)):
            src = pair.group(1).upper()
            dst_hex = pair.group(2)
            try:
                dst_raw = bytes.fromhex(dst_hex if len(dst_hex) % 2 == 0 else dst_hex + "0")
                dst = dst_raw.decode("utf-16-be" if len(dst_raw) >= 2 and len(dst_raw) % 2 == 0 else "latin-1", errors="ignore")
            except ValueError:
                dst = ""
            if dst:
                cmap[src] = dst
    for blk in re.finditer(r"beginbfrange\s+(.*?)\s+endbfrange", stream_text, flags=re.DOTALL):
        for row in re.finditer(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk.group(1)):
            s_hex, e_hex, d_hex = row.group(1), row.group(2), row.group(3)
            width = len(s_hex)
            start_v, end_v, dst_v = int(s_hex, 16), int(e_hex, 16), int(d_hex, 16)
            if 0 <= (end_v - start_v) <= 512:
                for offset in range(end_v - start_v + 1):
                    src_k = f"{start_v + offset:0{width}X}"
                    try:
                        cmap[src_k] = chr(dst_v + offset)
                    except ValueError:
                        pass
    return cmap


def _extract_pdf_bt_et_lines(stream_bytes: bytes, cmap: dict[str, str]) -> list[str]:
    """Extract text runs inside PDF BT ... ET blocks without tripping on 'ET' inside words."""
    out_lines: list[str] = []
    cur_line: list[str] = []
    m = len(stream_bytes)
    in_bt = False
    i = 0

    def _is_delim_or_ws(idx: int) -> bool:
        if idx < 0 or idx >= m:
            return True
        return stream_bytes[idx] in (0, 9, 10, 12, 13, 32, 40, 41, 60, 62, 91, 93, 123, 125, 47, 37)

    def _flush_line() -> None:
        if cur_line:
            txt = "".join(cur_line).strip()
            if txt:
                out_lines.append(txt)
            cur_line.clear()

    def _read_literal(idx: int) -> tuple[bytes, int]:
        depth = 1
        j = idx + 1
        buf = bytearray()
        while j < m and depth > 0:
            b = stream_bytes[j]
            if b == 92 and j + 1 < m:
                buf.append(b)
                buf.append(stream_bytes[j + 1])
                j += 2
                continue
            if b == 40:
                depth += 1
            elif b == 41:
                depth -= 1
                if depth == 0:
                    j += 1
                    break
            buf.append(b)
            j += 1
        return bytes(buf), j

    while i < m:
        b = stream_bytes[i]
        if b == 40:  # '(' literal string
            lit, next_i = _read_literal(i)
            if in_bt:
                cur_line.append(_pdf_unescape_literal(lit).decode("latin-1", errors="replace"))
            i = next_i
        elif b == 60 and i + 1 < m and stream_bytes[i + 1] != 60:  # '<HEX>'
            close = stream_bytes.find(b">", i + 1)
            if close > i:
                if in_bt:
                    hx = stream_bytes[i + 1:close].decode("ascii", errors="ignore")
                    cur_line.append(_decode_pdf_hex_to_text(hx, cmap))
                i = close + 1
            else:
                i += 1
        elif in_bt and b == 91:  # '[' TJ array inside BT..ET
            j = i + 1
            while j < m and stream_bytes[j] != 93:
                bj = stream_bytes[j]
                if bj == 40:
                    lit, next_j = _read_literal(j)
                    cur_line.append(_pdf_unescape_literal(lit).decode("latin-1", errors="replace"))
                    j = next_j
                elif bj == 60 and j + 1 < m and stream_bytes[j + 1] != 60:
                    close = stream_bytes.find(b">", j + 1)
                    if close > j:
                        hx = stream_bytes[j + 1:close].decode("ascii", errors="ignore")
                        cur_line.append(_decode_pdf_hex_to_text(hx, cmap))
                        j = close + 1
                    else:
                        j += 1
                elif bj in (45, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57):
                    k = j + 1
                    while k < m and (48 <= stream_bytes[k] <= 57 or stream_bytes[k] == 46):
                        k += 1
                    num_str = stream_bytes[j:k].decode("ascii", errors="ignore")
                    try:
                        if float(num_str) <= -120 and cur_line and not cur_line[-1].endswith(" "):
                            cur_line.append(" ")
                    except ValueError:
                        pass
                    j = k
                else:
                    j += 1
            i = (j + 1) if j < m else m
        elif stream_bytes[i:i + 2] == b"BT" and _is_delim_or_ws(i - 1) and _is_delim_or_ws(i + 2):
            in_bt = True
            i += 2
        elif stream_bytes[i:i + 2] == b"ET" and _is_delim_or_ws(i - 1) and _is_delim_or_ws(i + 2):
            _flush_line()
            in_bt = False
            i += 2
        elif in_bt and stream_bytes[i:i + 2] in (b"Td", b"TD", b"T*", b"Tm") and _is_delim_or_ws(i - 1) and _is_delim_or_ws(i + 2):
            _flush_line()
            i += 2
        elif in_bt and b == 39:  # '\'' next-line show
            _flush_line()
            i += 1
        else:
            i += 1
    _flush_line()
    return out_lines


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> dict[str, Any]:
    """Pure-stdlib offline PDF text extractor supporting uncompressed & FlateDecode streams."""
    if not pdf_bytes or b"%PDF-" not in pdf_bytes[:1024]:
        return {
            "status": "fallback_scanned",
            "text": "",
            "pages": 0,
            "note": "Honest PDF fallback: file does not have a valid readable PDF header — paste offer text manually.",
        }

    pages = max(1, len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", pdf_bytes)))
    if re.search(rb"/Encrypt\s+\d+\s+\d+\s+R|/Encrypt\s*<<", pdf_bytes):
        return {
            "status": "fallback_scanned",
            "text": "",
            "pages": pages,
            "note": "Honest PDF fallback: PDF is password-protected or encrypted — open the file yourself and paste its text here.",
        }

    decoded_streams: list[bytes] = []
    cmap: dict[str, str] = {}
    search_pos = 0
    stream_re = re.compile(rb"stream(?:\r\n|\n|\r)")
    for m in stream_re.finditer(pdf_bytes):
        start = m.end()
        if start < search_pos:
            continue
        end = pdf_bytes.find(b"endstream", start)
        if end < 0:
            break
        search_pos = end + 9
        header_slice = pdf_bytes[max(0, m.start() - 600):m.start()]
        raw_stream = pdf_bytes[start:end]
        trimmed_stream = (
            raw_stream[:-2] if raw_stream.endswith(b"\r\n") else (
                raw_stream[:-1] if raw_stream.endswith((b"\n", b"\r")) else raw_stream
            )
        )
        is_flate = bool(re.search(rb"/Filter\s*(?:\[[^\]]*)?/Fl(?:ateDecode)?\b", header_slice))
        is_other_filter = bool(re.search(rb"/Filter\s*/(?:DCTDecode|JPXDecode|JBIG2Decode|CCITTFaxDecode)\b", header_slice))
        if is_other_filter and not is_flate:
            continue
        stream_data = trimmed_stream
        if is_flate:
            decompressed = None
            for candidate in (trimmed_stream, raw_stream):
                for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
                    try:
                        decompressed = zlib.decompress(candidate, wbits)
                        break
                    except zlib.error:
                        continue
                if decompressed is not None:
                    break
            if decompressed is None:
                continue
            stream_data = decompressed

        if b"beginbfchar" in stream_data or b"beginbfrange" in stream_data:
            cmap.update(_parse_tounicode_cmap(stream_data.decode("latin-1", errors="ignore")))
        if b"BT" in stream_data and (b"Tj" in stream_data or b"TJ" in stream_data or b"'" in stream_data):
            decoded_streams.append(stream_data)

    all_lines: list[str] = []
    for st in decoded_streams:
        all_lines.extend(_extract_pdf_bt_et_lines(st, cmap))

    joined = "\n".join(line for line in all_lines if line.strip())
    joined = re.sub(r"[ \t]{2,}", " ", joined).strip()
    alpha_count = sum(1 for c in joined if c.isalpha())

    if len(joined) < 20 or alpha_count < 10:
        return {
            "status": "fallback_scanned",
            "text": "",
            "pages": pages,
            "note": (
                f"Honest PDF fallback: scanned/image-only PDF ({pages} page(s)) has no readable text layer. "
                "Paste the visible offer text manually or upload a screenshot + UPI QR."
            ),
        }

    return {
        "status": "ok",
        "text": joined,
        "pages": pages,
        "note": f"Extracted {len(joined)} character(s) locally offline from {pages}-page PDF.",
    }


def _parse_monthly_stipend_inr(stipend_str: str) -> int | None:
    if not stipend_str or stipend_str.lower() in {"not mentioned", "none mentioned"}:
        return None
    m = re.search(r"(\d[\d,]{2,})", stipend_str)
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return None


def compare_pdf_inconsistencies(
    pdf_text: str | None,
    msg_text: str,
    msg_details: dict[str, Any],
    msg_checks: list[dict[str, Any]],
    pdf_status: str | None = None,
    pdf_message: str | None = None,
) -> dict[str, Any]:
    """Compare locally extracted PDF offer text against pasted message & official brand expectations."""
    clean_pdf = _normalize_invisible(pdf_text or "")
    has_msg = bool(msg_text.strip()) and not msg_details.get("non_offer_input")

    if not clean_pdf and pdf_status != "fallback_scanned":
        return {
            "present": False,
            "status": "NONE",
            "mode": "none",
            "pdf_details": None,
            "inconsistencies": [],
            "total_points": 0,
            "severe": False,
            "note": "",
            "extracted_preview": "",
        }

    if pdf_status == "fallback_scanned" or (not clean_pdf and pdf_status):
        note = pdf_message or "Honest PDF fallback: scanned/image-only PDF has no readable digital text layer — verify manually before trusting."
        return {
            "present": True,
            "status": "FALLBACK",
            "mode": "fallback_scanned",
            "pdf_details": None,
            "inconsistencies": [
                {
                    "key": "pdf_unreadable_fallback",
                    "label": "Scanned / Unreadable PDF Offer Fallback",
                    "evidence": note,
                    "why": "Scanned or image-only PDFs can hide fees or lookalike domains that offline text extraction cannot verify.",
                    "source_label": "Local PDF Extractor (Honest Fallback)",
                    "source_url": "",
                    "points": 20 if has_msg else 25,
                    "severe": False,
                }
            ],
            "total_points": 20 if has_msg else 25,
            "severe": False,
            "note": note,
            "extracted_preview": "",
        }

    pdf_details = extract_details(clean_pdf)
    pdf_checks = run_checks(clean_pdf, pdf_details)
    _, pdf_views = _build_text_views(clean_pdf)
    pdf_chk_map = {c["id"]: c for c in pdf_checks}
    msg_chk_map = {c["id"]: c for c in msg_checks}

    if not has_msg:
        # Standalone PDF analysis: checks 1..9 ran directly on PDF text; inspect internal company vs domain mismatch only
        inconsistencies: list[dict[str, Any]] = []
        comp_l = pdf_details["company"].lower()
        pdf_snd = _registrable_domain(pdf_details["sender_domain"])
        pdf_cnt = _registrable_domain(pdf_details["contact_domain"])
        for brand, roots in KNOWN_BRAND_DOMAINS.items():
            if re.search(rf"\b{re.escape(brand)}\b", comp_l):
                for dom in (pdf_snd, pdf_cnt):
                    if dom and not any(_domains_match(dom, r) for r in roots):
                        inconsistencies.append({
                            "key": "pdf_brand_domain_mismatch",
                            "label": "PDF Brand vs Sender Domain Contradiction",
                            "evidence": f"PDF claims '{pdf_details['company']}' but uses domain '{dom}' (official: {', '.join(roots)})",
                            "why": "Genuine companies issue offer letters from their official domain, not third-party or lookalike domains.",
                            "source_label": "Attached PDF Text + Official Domain Rule",
                            "source_url": f"https://{roots[0]}",
                            "points": 25,
                            "severe": True,
                        })
                        break
        total_pts = sum(item["points"] for item in inconsistencies)
        return {
            "present": True,
            "status": "MISMATCH" if inconsistencies else "VERIFIED_STANDALONE",
            "mode": "pdf_only",
            "pdf_details": pdf_details,
            "inconsistencies": inconsistencies,
            "total_points": total_pts,
            "severe": any(item["severe"] for item in inconsistencies),
            "note": pdf_message or f"Analyzed PDF offer letter directly ({len(clean_pdf)} chars extracted offline).",
            "extracted_preview": _clean_snippet(clean_pdf, 260),
        }

    # Dual compare: pasted message vs extracted PDF text
    inconsistencies = []

    # 1. Hidden fee or OTP ask inside PDF not visible in message
    if pdf_chk_map[1]["status"] == "FLAG" and msg_chk_map[1]["status"] != "FLAG":
        inconsistencies.append({
            "key": "pdf_hidden_fee",
            "label": "PDF Reveals Hidden Fee / Payment Not in Message",
            "evidence": pdf_chk_map[1]["evidence"],
            "why": "Scam WhatsApp texts often omit the fee and hide it inside the attached PDF offer letter (violates AICTE zero-fee rule).",
            "source_label": "Attached PDF vs AICTE Zero-Fee Rule",
            "source_url": "https://www.aicte-india.org/",
            "points": 30,
            "severe": True,
        })
    elif pdf_chk_map[8]["status"] == "FLAG" and pdf_chk_map[8].get("critical_otp") and not (
        msg_chk_map[8]["status"] == "FLAG" and msg_chk_map[8].get("critical_otp")
    ):
        inconsistencies.append({
            "key": "pdf_hidden_otp",
            "label": "PDF Reveals Sensitive OTP / Remote / KYC Demand",
            "evidence": pdf_chk_map[8]["evidence"],
            "why": "Attached PDF demands OTP, remote access, or bank credentials not disclosed in the initial message.",
            "source_label": "Attached PDF Text",
            "source_url": "",
            "points": 30,
            "severe": True,
        })
    elif msg_chk_map[1]["status"] != "FLAG":
        pdf_sn = assess_safety_net(clean_pdf, pdf_views, pdf_details, pdf_checks)
        if pdf_sn:
            inconsistencies.append({
                "key": "pdf_safety_net",
                "label": "PDF Uses Disguised Payment / Commitment Wording",
                "evidence": f'Safety Net flagged inside PDF: "{pdf_sn}"',
                "why": "Attached PDF introduces an unfamiliar money/commitment requirement missing from the message.",
                "source_label": "Attached PDF Text (Safety Net)",
                "source_url": "https://www.aicte-india.org/",
                "points": 25,
                "severe": True,
            })

    # 2. Domain mismatch between message, PDF, and claimed official brand
    msg_domains = {d for d in (_registrable_domain(msg_details["sender_domain"]), _registrable_domain(msg_details["contact_domain"])) if d}
    pdf_domains = {d for d in (_registrable_domain(pdf_details["sender_domain"]), _registrable_domain(pdf_details["contact_domain"])) if d}

    brand_mismatch_ev = None
    combined_comp = f"{msg_details['company']} {pdf_details['company']}".lower()
    for brand, roots in KNOWN_BRAND_DOMAINS.items():
        if re.search(rf"\b{re.escape(brand)}\b", combined_comp):
            bad_pdf_doms = [d for d in sorted(pdf_domains) if not any(_domains_match(d, r) for r in roots)]
            if bad_pdf_doms:
                brand_mismatch_ev = (
                    f"PDF uses '{', '.join(bad_pdf_doms)}' while message/company claims '{brand}' (official: {', '.join(roots)})",
                    f"https://{roots[0]}",
                )
                break

    if brand_mismatch_ev:
        inconsistencies.append({
            "key": "pdf_domain_mismatch",
            "label": "PDF Domain Mismatches Message / Official Brand",
            "evidence": brand_mismatch_ev[0],
            "why": "Spoofed lookalike or unofficial domain inside PDF contradicts claimed company.",
            "source_label": "Attached PDF Domain Check",
            "source_url": brand_mismatch_ev[1],
            "points": 25,
            "severe": True,
        })
    elif pdf_chk_map[2]["status"] == "FLAG" and msg_chk_map[2]["status"] != "FLAG":
        inconsistencies.append({
            "key": "pdf_domain_suspicious",
            "label": "PDF Contains Lookalike / Suspicious Domain",
            "evidence": pdf_chk_map[2]["evidence"],
            "why": "Message looked clean, but PDF footer/header switches to a lookalike or suspicious domain.",
            "source_label": "Attached PDF Domain Check",
            "source_url": "",
            "points": 25,
            "severe": True,
        })
    elif msg_domains and pdf_domains and not (msg_domains & pdf_domains):
        inconsistencies.append({
            "key": "pdf_domain_differs",
            "label": "PDF Sender/Contact Domain Differs from Message",
            "evidence": f"Message domain ({', '.join(sorted(msg_domains))}) vs PDF domain ({', '.join(sorted(pdf_domains))})",
            "why": "Email/WhatsApp and attached PDF point to two different web/mail domains.",
            "source_label": "Message vs Attached PDF",
            "source_url": "",
            "points": 25,
            "severe": True,
        })

    # 3. Company mismatch
    if msg_details["company"] != "Not clearly stated" and pdf_details["company"] != "Not clearly stated":
        m_toks = _clean_company_tokens(msg_details["company"])
        p_toks = _clean_company_tokens(pdf_details["company"])
        if m_toks and p_toks and not (set(m_toks) & set(p_toks)):
            inconsistencies.append({
                "key": "pdf_company_mismatch",
                "label": "PDF Company Name Mismatch vs Message",
                "evidence": f"Message states '{msg_details['company']}' vs PDF states '{pdf_details['company']}'",
                "why": "Copy-pasted scam templates often forget to change company names inside the attached PDF.",
                "source_label": "Message vs Attached PDF",
                "source_url": "",
                "points": 20,
                "severe": False,
            })

    # 4. Stipend mismatch
    m_stip = _parse_monthly_stipend_inr(msg_details["stipend"])
    p_stip = _parse_monthly_stipend_inr(pdf_details["stipend"])
    if m_stip and p_stip and abs(m_stip - p_stip) >= 2000 and (abs(m_stip - p_stip) / max(m_stip, p_stip)) > 0.25:
        inconsistencies.append({
            "key": "pdf_stipend_mismatch",
            "label": "PDF Stipend Contradicts Message Stipend",
            "evidence": f"Message states '{msg_details['stipend']}' vs PDF states '{pdf_details['stipend']}'",
            "why": "Bait-and-switch offers advertise high stipends in WhatsApp texts while the PDF shows another amount.",
            "source_label": "Message vs Attached PDF",
            "source_url": "",
            "points": 15,
            "severe": False,
        })

    # 5. Deadline mismatch (compare extracted calendar dates when available so benign wording diffs do not false-flag)
    def _norm_deadline_core(s: str) -> str:
        low_s = re.sub(r"\s+", " ", s.lower().strip(" .,:;"))
        dm = re.search(r"\b(\d{1,2}\s+[a-z]+\s+\d{4}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b", low_s)
        return dm.group(1) if dm else low_s

    m_dl = msg_details.get("deadline", "Not mentioned")
    p_dl = pdf_details.get("deadline", "Not mentioned")
    if m_dl != "Not mentioned" and p_dl != "Not mentioned":
        if _norm_deadline_core(m_dl) != _norm_deadline_core(p_dl):
            inconsistencies.append({
                "key": "pdf_deadline_mismatch",
                "label": "PDF Deadline / Date Contradicts Message",
                "evidence": f"Message deadline '{m_dl}' vs PDF deadline '{p_dl}'",
                "why": "Conflicting dates between message and letter reveal reused scam templates.",
                "source_label": "Message vs Attached PDF",
                "source_url": "",
                "points": 10,
                "severe": False,
            })

    total_pts = sum(item["points"] for item in inconsistencies)
    return {
        "present": True,
        "status": "MISMATCH" if inconsistencies else "MATCH",
        "mode": "dual_compare",
        "pdf_details": pdf_details,
        "inconsistencies": inconsistencies,
        "total_points": total_pts,
        "severe": any(item["severe"] for item in inconsistencies),
        "note": (
            f"PDF comparison found {len(inconsistencies)} inconsistency/flag(s) (+{total_pts} pts)."
            if inconsistencies
            else (pdf_message or "PDF offer letter matches message details cleanly with zero hidden fees.")
        ),
        "extracted_preview": _clean_snippet(clean_pdf, 260),
    }


def _check_source_info(chk_id: int) -> tuple[str, str]:
    if chk_id == 1:
        return ("AICTE Zero-Fee Internship Rule", "https://www.aicte-india.org/")
    if chk_id == 8:
        return ("1930 / Cybercrime OTP & KYC Rule", "https://cybercrime.gov.in/")
    return ("OfferShield Offline Rule Engine", "")


def build_score_breakdown(
    checks: list[dict[str, Any]],
    details: dict[str, Any],
    clean_text: str,
    views: list[str],
    qr_analysis: dict[str, Any],
    pdf_analysis: dict[str, Any],
    fp_hits: list[dict[str, Any]],
    skeptic: dict[str, Any],
    base_reasons: list[str],
    cross_verification: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], int, str]:
    """
    Build exact signed (+/-) evidence-to-points ledger whose sum equals final score strictly.
    Returns (rows, final_score, formula_str).
    """
    rows: list[dict[str, Any]] = []
    running = 0

    if details.get("non_offer_input") and not qr_analysis["qr_info"]["present"] and not pdf_analysis["present"]:
        rows.append({
            "check": "Input Readability Check",
            "status": "VERIFY",
            "evidence": "No readable internship or placement offer content found in input.",
            "source_label": "OfferShield Parser",
            "source_url": "",
            "points": 25,
        })
        running = 25
        formula = "+25 (Input Check) = 25 / 100"
        return rows, 25, formula

    if details.get("non_offer_input") and pdf_analysis["mode"] == "fallback_scanned":
        item = pdf_analysis["inconsistencies"][0]
        pts = int(item["points"])
        rows.append({
            "check": item["label"],
            "status": "FALLBACK",
            "evidence": item["evidence"],
            "source_label": item["source_label"],
            "source_url": item["source_url"],
            "points": pts,
        })
        formula = f"+{pts} (Scanned PDF Fallback) = {pts} / 100"
        return rows, pts, formula

    # 1. Base 9 OfferShield Rule Checks
    flagged_ids: set[int] = set()
    for chk in checks:
        pts = int(chk["weight"]) if chk["status"] == "FLAG" else 0
        if pts > 0:
            flagged_ids.add(int(chk["id"]))
        src_lbl, src_url = _check_source_info(int(chk["id"]))
        rows.append({
            "check": chk["name"],
            "status": chk["status"],
            "evidence": chk["evidence"],
            "source_label": src_lbl,
            "source_url": src_url,
            "points": pts,
        })
        running += pts

    # 2. Missing Sender Domain Penalty
    if not details.get("sender_domain") and not details.get("non_offer_input"):
        rows.append({
            "check": "Sender Email / Domain Missing",
            "status": "FLAG",
            "evidence": "No sender email/domain found in pasted text — company identity cannot be verified.",
            "source_label": "OfferShield Header Check",
            "source_url": "",
            "points": 15,
        })
        running += 15

    # 2b. Unnamed MNC / Dual Certification Claim Penalty (+15 caution)
    mnc_cert_ev = _has_unnamed_mnc_dual_cert_claim(clean_text, details)
    if mnc_cert_ev:
        rows.append({
            "check": "Unnamed MNC / Dual Certification Claim",
            "status": "FLAG",
            "evidence": f'"{mnc_cert_ev}" — vague MNC/dual-certificate promise with no verified MNC corporate domain.',
            "source_label": "OfferShield Credential Check",
            "source_url": "",
            "points": 15,
        })
        running += 15

    # 3. AICTE Fee / Critical OTP Floor (min 65)
    fee_flagged = 1 in flagged_ids
    otp_flagged = any(int(c["id"]) == 8 and c["status"] == "FLAG" and c.get("critical_otp") for c in checks)
    if (fee_flagged or otp_flagged) and running < 65:
        delta = 65 - running
        rows.append({
            "check": "AICTE Zero-Fee / Critical OTP Floor (min 65)",
            "status": "FLOOR",
            "evidence": "Escalates any internship fee demand or critical OTP/remote-access ask to at least 65/100 (DO NOT PAY).",
            "source_label": "AICTE Zero-Fee Mandate",
            "source_url": "https://www.aicte-india.org/",
            "points": delta,
        })
        running += delta

    # 4. Safety Net Floor (min 35)
    sn_reasons = [r for r in base_reasons if r.startswith("Safety net:")]
    if not fee_flagged and not otp_flagged and sn_reasons and running < 35:
        delta = 35 - running
        rows.append({
            "check": "Safety Net Money-Context Floor (min 35)",
            "status": "FLOOR",
            "evidence": sn_reasons[0],
            "source_label": "AICTE Zero-Fee Mandate",
            "source_url": "https://www.aicte-india.org/",
            "points": delta,
        })
        running += delta

    # 5. QR Payee / URI Check
    qr_info = qr_analysis["qr_info"]
    if qr_analysis["mismatch"] or qr_analysis["fee_qr"]:
        target_qr = 90 if qr_analysis["mismatch"] else 80
        delta = max(0, target_qr - running)
        rows.append({
            "check": "Screenshot / UPI QR Payee Mismatch",
            "status": "FLAG",
            "evidence": qr_analysis["verdict_detail"],
            "source_label": f"UPI QR ({qr_info.get('pa') or qr_info.get('domain') or 'payload'})",
            "source_url": "",
            "points": delta,
        })
        running += delta
    elif qr_analysis["status"] == "MATCH":
        rows.append({
            "check": "Screenshot / UPI QR Verification",
            "status": "PASS",
            "evidence": qr_analysis["verdict_detail"],
            "source_label": "Decoded QR Payload",
            "source_url": "",
            "points": 0,
        })

    # 6. PDF Offer Letter Inconsistencies / Verification
    if pdf_analysis["present"]:
        if pdf_analysis["inconsistencies"]:
            for item in pdf_analysis["inconsistencies"]:
                rows.append({
                    "check": item["label"],
                    "status": "FALLBACK" if item["key"] == "pdf_unreadable_fallback" else "FLAG",
                    "evidence": item["evidence"],
                    "source_label": item["source_label"],
                    "source_url": item["source_url"],
                    "points": int(item["points"]),
                })
                running += int(item["points"])
            if pdf_analysis["severe"] and running < 65:
                delta = 65 - running
                rows.append({
                    "check": "PDF Severe Inconsistency Floor (min 65)",
                    "status": "FLOOR",
                    "evidence": "PDF hidden fee or spoofed domain escalates offer to DO NOT PAY (>= 65).",
                    "source_label": "Attached PDF Verification",
                    "source_url": "",
                    "points": delta,
                })
                running += delta
        else:
            rows.append({
                "check": "PDF Offer Letter Consistency Check",
                "status": "PASS",
                "evidence": pdf_analysis["note"],
                "source_label": "Local PDF Extractor",
                "source_url": "",
                "points": 0,
            })

    # 7. Campus Shield Fingerprint Memory
    if fp_hits:
        delta = max(0, 95 - running)
        hit_summary = ", ".join(f"{h['kind']} #{h['hash_prefix']} ({h['seen_count']}x)" for h in fp_hits[:3])
        rows.append({
            "check": "Campus Shield Scammer Fingerprint Memory",
            "status": "FLAG",
            "evidence": f"Matched hashed scammer fingerprint [{hit_summary}] even under changed wording.",
            "source_label": "Local SHA-256 Memory (zero PII)",
            "source_url": "",
            "points": delta,
        })
        running += delta

    # 8. Optional Live Online Cross-Verification Probes
    if cross_verification:
        for ev_row in cross_verification.get("evidence_chain", []):
            if ev_row.get("check") in ("Fee Policy vs AICTE / Official Rule", "Skeptic Check (Try Prove Legit First)"):
                continue
            pts = int(ev_row.get("points", 0))
            rows.append({
                "check": f"Online: {ev_row['check']}",
                "status": ev_row["status"],
                "evidence": f"{ev_row['claim']} -> {ev_row['verdict']}",
                "source_label": ev_row.get("found_source_label", "Public Endpoint"),
                "source_url": ev_row.get("found_source_url", ""),
                "points": pts,
                "snippet": ev_row.get("snippet", ""),
                "fetched_at": ev_row.get("fetched_at", ""),
                "proves": ev_row.get("proves", ""),
                "does_not_prove": ev_row.get("does_not_prove", ""),
            })
            running += pts
        target_combined = int(cross_verification.get("combined_score", min(100, running)))
        if min(100, running) < target_combined:
            delta = target_combined - running
            rows.append({
                "check": "Online Detective Escalation / Caution Floor",
                "status": "FLOOR",
                "evidence": cross_verification.get("summary", "Live online verification floor applied."),
                "source_label": "Detective Cross-Verifier",
                "source_url": "",
                "points": delta,
            })
            running += delta

    # 9. Skeptic Counter-Check (+0 audit row)
    rows.append({
        "check": f"Skeptic Counter-Check ({skeptic['outcome']})",
        "status": "PASS" if skeptic["outcome"] == "EXONERATED" else ("VERIFY" if skeptic["outcome"] == "CAUTION" else "FLAG"),
        "evidence": skeptic["conclusion"],
        "source_label": "Skeptic Counter-Hypothesis",
        "source_url": "",
        "points": 0,
    })

    # 10. Cap at 100
    if running > 100:
        cap_delta = -(running - 100)
        rows.append({
            "check": "Maximum Risk Scale Cap (100/100)",
            "status": "CAP",
            "evidence": f"Raw additive score reached {running}; capped cleanly at maximum scale 100.",
            "source_label": "OfferShield Score Normalization",
            "source_url": "",
            "points": cap_delta,
        })
        running = 100

    non_zero = [r for r in rows if r["points"] != 0]
    if non_zero:
        terms = [f"{'+' if r['points'] > 0 else ''}{r['points']}" for r in non_zero]
        rest = [f"+ {t[1:]}" if t.startswith("+") else f"- {t[1:]}" for t in terms[1:]]
        formula = " ".join([terms[0]] + rest) + f" = {running} / 100"
    else:
        formula = "0 (All checks passed) = 0 / 100"

    return rows, running, formula


def analyze_offer(
    text: str,
    source_label: str = "custom",
    cross_verify: bool = False,
    fetcher: HttpFetcher | None = None,
    fingerprint_store: Path | None = ...,  # type: ignore[assignment]
    learn_fingerprints: bool = True,
    qr_payload: str | None = None,
    ocr_status: str | None = None,
    ocr_message: str | None = None,
    pdf_text: str | None = None,
    pdf_status: str | None = None,
    pdf_message: str | None = None,
) -> dict[str, Any]:
    """Analyze pasted internship/placement text + optional QR/screenshot/PDF offer scan."""
    use_store = CAMPUS_FINGERPRINTS_PATH if fingerprint_store is ... else fingerprint_store
    msg_clean = _normalize_invisible(text)
    clean_pdf = _normalize_invisible(pdf_text or "")
    effective_text = text if msg_clean else (pdf_text or "")

    clean_text, views = _build_text_views(effective_text)
    details = extract_details(effective_text)
    checks = run_checks(effective_text, details)
    risk_score, verdict, reasons = score_and_verdict(checks, details, clean_text, views)

    # Compare PDF inconsistencies against message (or brand consistency for standalone PDF)
    pdf_analysis = compare_pdf_inconsistencies(
        pdf_text=pdf_text,
        msg_text=text if msg_clean else "",
        msg_details=details,
        msg_checks=checks,
        pdf_status=pdf_status,
        pdf_message=pdf_message,
    )

    if pdf_analysis["present"] and pdf_analysis["inconsistencies"]:
        if details.get("non_offer_input") and pdf_analysis["mode"] == "fallback_scanned":
            risk_score = 25
            verdict = "VERIFY FIRST"
            reasons = [pdf_analysis["note"]]
        else:
            risk_score = min(100, risk_score + int(pdf_analysis["total_points"]))
            if pdf_analysis["severe"]:
                risk_score = max(risk_score, 65)
                verdict = "DO NOT PAY"
            elif verdict == "LOOKS SAFE":
                verdict = "VERIFY FIRST"
            reasons.insert(0, f"PDF Offer Inconsistency: {pdf_analysis['note']}")

    # QR payload / Company mismatch evaluation (handles pasted or screenshot-decoded UPI/URL QRs)
    qr_analysis = assess_qr_company_mismatch(
        qr_payload=qr_payload,
        clean_text=clean_text,
        details=details,
        ocr_status=ocr_status,
        ocr_message=ocr_message,
    )
    if qr_analysis["mismatch"] or qr_analysis["fee_qr"]:
        verdict = "DO NOT PAY"
        risk_score = max(risk_score, 90 if qr_analysis["mismatch"] else 80)
        reasons.insert(0, qr_analysis["verdict_detail"])
        if qr_analysis["fee_qr"] and checks[0]["status"] != "FLAG":
            checks[0]["status"] = "FLAG"
            checks[0]["evidence"] = f"UPI QR payment ask: {qr_analysis['qr_info']['raw'][:95]}"
            checks[0]["weight"] = 45
            # Re-floor at least 65 after mutating Check 1
            risk_score = max(risk_score, 65)

    # Include QR UPI VPA / domain + PDF text in fingerprint candidate extraction
    fp_parts = [p for p in (clean_text, qr_analysis["qr_info"]["raw"] if qr_analysis["qr_info"]["present"] else "", clean_pdf) if p]
    fp_source_text = "\n".join(fp_parts)

    # Check Campus Shield Scammer Fingerprint Memory BEFORE drafts/verdict finalization
    store_data = load_fingerprint_store(use_store)
    hashes_map = store_data.get("hashes", {})
    fp_candidates = _extract_fingerprint_candidates(fp_source_text, details) if (not details.get("non_offer_input") or qr_analysis["qr_info"]["present"]) else []
    fp_hits: list[dict[str, Any]] = []
    seen_hit_digests: set[str] = set()
    for kind, digest in fp_candidates:
        if digest in hashes_map and digest not in seen_hit_digests:
            seen_hit_digests.add(digest)
            meta = hashes_map[digest]
            fp_hits.append({
                "kind": kind,
                "hash_prefix": digest[:12],
                "seen_count": int(meta.get("seen_count", 1)),
                "first_seen": str(meta.get("first_seen", "")),
                "origin_verdict": str(meta.get("origin_verdict", "DO NOT PAY")),
            })

    if fp_hits:
        risk_score = max(risk_score, 95) if risk_score < 100 else 100
        verdict = "DO NOT PAY"
        hit_summary = ", ".join(f"{h['kind']} #{h['hash_prefix']} ({h['seen_count']}x)" for h in fp_hits[:3])
        reasons.insert(
            0,
            f"Campus Shield Scammer Memory HIT (seen before): matched hashed scammer fingerprint [{hit_summary}] even with changed wording.",
        )

    next_steps = build_next_steps(verdict, checks, details)
    warning_card = build_warning_card(verdict, details, checks)
    placement_alert = build_placement_alert(verdict, details, checks)
    cybercrime_draft = build_cybercrime_draft(verdict, details, checks)
    hold_cooling = build_hold_cooling_plan(verdict, details, checks, reasons)

    report_data: dict[str, Any] = {
        "source_label": source_label,
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "risk_score": risk_score,
        "verdict": verdict,
        "verdict_reasons": reasons,
        "extracted": details,
        "checks": checks,
        "qr_analysis": qr_analysis,
        "pdf_analysis": pdf_analysis,
        "next_steps": next_steps,
        "hold_cooling": hold_cooling,
        "warning_card": warning_card,
        "placement_alert": placement_alert,
        "cybercrime_draft": cybercrime_draft,
        "verify_email_draft": build_verify_email_draft(details, checks, None),
    }

    cv = None
    if cross_verify:
        cv = cross_verify_online(report_data, fetcher=fetcher)
        report_data["cross_verification"] = cv
        report_data["verify_email_draft"] = build_verify_email_draft(details, checks, cv)
        if qr_analysis["mismatch"] or qr_analysis["fee_qr"] or fp_hits or pdf_analysis["severe"]:
            cv["combined_verdict"] = "DO NOT PAY"
            cv["combined_score"] = max(cv["combined_score"], risk_score)
            if pdf_analysis["severe"]:
                cv["summary"] = f"PDF Inconsistency: {pdf_analysis['note']} {cv['summary']}"
            if qr_analysis["mismatch"] or qr_analysis["fee_qr"]:
                cv["summary"] = f"{qr_analysis['verdict_detail']} {cv['summary']}"
            if fp_hits:
                cv["summary"] = f"Campus Shield Scammer Memory HIT: matched seen-before fraudster hash even in new wording. {cv['summary']}"
        elif pdf_analysis["present"] and pdf_analysis["inconsistencies"] and cv["combined_verdict"] == "LOOKS SAFE":
            cv["combined_verdict"] = "VERIFY FIRST"
            cv["combined_score"] = max(cv["combined_score"], risk_score)

    # Learn fingerprints ONLY from DO NOT PAY / strong scam verdicts (never poison from SAFE/mild VERIFY FIRST)
    learned_count = 0
    today_str = datetime.date.today().isoformat()
    if use_store is not None and learn_fingerprints and fp_candidates and _is_strong_scam_for_memory(verdict, risk_score, checks, cv):
        changed = False
        for kind, digest in fp_candidates:
            if digest in hashes_map:
                hashes_map[digest]["seen_count"] = int(hashes_map[digest].get("seen_count", 1)) + 1
                hashes_map[digest]["last_seen"] = today_str
                changed = True
            else:
                hashes_map[digest] = {
                    "kind": kind,
                    "seen_count": 1,
                    "first_seen": today_str,
                    "last_seen": today_str,
                    "origin_verdict": "DO NOT PAY",
                }
                learned_count += 1
                changed = True
        if changed:
            save_fingerprint_store(use_store, store_data)
    elif use_store is not None and fp_hits and learn_fingerprints:
        for h in fp_hits:
            for kind, digest in fp_candidates:
                if digest[:12] == h["hash_prefix"] and digest in hashes_map:
                    hashes_map[digest]["seen_count"] = int(hashes_map[digest].get("seen_count", 1)) + 1
                    hashes_map[digest]["last_seen"] = today_str
        save_fingerprint_store(use_store, store_data)

    fp_mem = {
        "hits": fp_hits,
        "learned_count": learned_count,
        "total_stored": len(hashes_map),
        "candidate_count": len(fp_candidates),
        "hashes_only": True,
        "store_backend": use_store.name if use_store else "disabled",
    }
    report_data["fingerprint_memory"] = fp_mem

    skeptic = run_skeptic_check(clean_text, details, checks, verdict, reasons, cv, fp_hits)
    report_data["skeptic_check"] = skeptic

    # Build exact offline (+/-) Score Math Breakdown matching risk_score
    sb_rows, sb_score, sb_formula = build_score_breakdown(
        checks=checks,
        details=details,
        clean_text=clean_text,
        views=views,
        qr_analysis=qr_analysis,
        pdf_analysis=pdf_analysis,
        fp_hits=fp_hits,
        skeptic=skeptic,
        base_reasons=reasons,
        cross_verification=None,
    )
    report_data["score_breakdown"] = sb_rows
    report_data["score_math_formula"] = sb_formula
    report_data["risk_score"] = sb_score

    if cv is not None:
        cv["evidence_chain"].append({
            "check": "Skeptic Check (Try Prove Legit First)",
            "claim": skeptic["hypothesis"],
            "found_source_label": f"Skeptic Outcome: {skeptic['outcome']}",
            "found_source_url": "https://www.aicte-india.org/",
            "status": "VERIFIED" if skeptic["outcome"] == "EXONERATED" else ("UNVERIFIED" if skeptic["outcome"] == "CAUTION" else "FLAG"),
            "verdict": skeptic["conclusion"],
            "points": 0,
        })
        cv_rows, cv_score, cv_formula = build_score_breakdown(
            checks=checks,
            details=details,
            clean_text=clean_text,
            views=views,
            qr_analysis=qr_analysis,
            pdf_analysis=pdf_analysis,
            fp_hits=fp_hits,
            skeptic=skeptic,
            base_reasons=reasons,
            cross_verification=cv,
        )
        cv["score_breakdown"] = cv_rows
        cv["combined_score"] = cv_score
        cv["score_math_formula"] = cv_formula

    report_data["investigation_trace"] = build_investigation_trace(
        details, checks, reasons, report_data["risk_score"], verdict, cv, skeptic, fp_mem
    )
    return report_data


def format_cross_verify_section(cv: dict[str, Any]) -> list[str]:
    """Render plain-English Detective Cross-Verification block for CLI and saved reports."""
    lines = [
        "",
        "------------------------------------------------------------------------",
        "7. DETECTIVE CROSS-VERIFICATION ONLINE (PUBLIC ENDPOINTS)",
        "------------------------------------------------------------------------",
        f"  Mode              : {cv['mode'].upper()}",
        f"  Combined Verdict  : >>> {cv['combined_verdict']} <<< (Score {cv['combined_score']} / 100)",
        f"  Offline Fallback  : {cv['offline_fallback']['verdict']} ({cv['offline_fallback']['risk_score']} / 100)",
        f"  Summary           : {cv['summary']}",
        "",
        "  Evidence Chain (Claim | Found Source | Verdict):",
    ]
    for row in cv["evidence_chain"]:
        lines.append(f"  [{row['status']}] {row['check']}")
        lines.append(f"         Claim        : {row['claim']}")
        lines.append(f"         Found Source : {row['found_source_label']} ({row['found_source_url']})")
        lines.append(f"         Verdict      : {row['verdict']}")
        lines.append("")
    lines.append("  Manual Verification Search Links (never pre-assumed safe):")
    for sl in cv["search_links"]:
        lines.append(f"    - {sl['label']}: {sl['url']}")
    lines.append(f"  Note: {cv['cors_note']}")
    return lines


def format_report(result: dict[str, Any]) -> str:
    """Format a clear, beginner-friendly plain-English report for terminal & .txt output."""
    ext = result["extracted"]
    urgency_str = ", ".join(ext["urgency_phrases"]) if ext["urgency_phrases"] else "None found"
    lines: list[str] = [
        "========================================================================",
        "  HOLDLINE - INTERNSHIP & PLACEMENT OFFER VERIFICATION REPORT",
        "  OfferShield Rule-First Engine (Offline | Zero Paid APIs)",
        "========================================================================",
        f"Source        : {result['source_label']}",
        f"Checked At    : {result['timestamp']}",
        "",
        f"VERDICT       : >>> {result['verdict']} <<<",
        f"RISK SCORE    : {result['risk_score']} / 100",
        "WHY           : " + " ".join(result["verdict_reasons"]),
        "",
        "------------------------------------------------------------------------",
        "1. EXTRACTED DETAILS",
        "------------------------------------------------------------------------",
        f"  Company         : {ext['company']}",
        f"  Role            : {ext.get('role', 'Not mentioned')}",
        f"  Sender Email    : {ext['sender_email']}",
        f"  Sender Domain   : {ext['sender_domain'] or 'Not found'}",
        f"  Contact Domain  : {ext.get('contact_domain') or 'Not found'}",
        f"  Fee Asked       : {ext['fee_asked']}",
        f"  Stipend         : {ext['stipend']}",
        f"  Deadline        : {ext['deadline']}",
        f"  Urgency Phrases : {urgency_str}",
        "",
        "------------------------------------------------------------------------",
        "2. OFFERSHIELD 9-CHECK EVIDENCE TABLE",
        "------------------------------------------------------------------------",
    ]

    for chk in result["checks"]:
        lines.append(f"  [{chk['status']}] {chk['name']}")
        lines.append(f"         Evidence       : {chk['evidence']}")
        lines.append(f"         Why it matters : {chk['why_it_matters']}")
        lines.append("")

    lines.extend([
        "------------------------------------------------------------------------",
        "2B. SCORE MATH BREAKDOWN (RECOMPUTABLE +/-)",
        "------------------------------------------------------------------------",
        f"  Formula: {result.get('score_math_formula', 'N/A')}",
        "",
    ])
    for sb in result.get("score_breakdown", []):
        pts = sb["points"]
        pts_str = f"{pts:+d}" if pts != 0 else " 0"
        src = sb["source_label"] + (f" ({sb['source_url']})" if sb.get("source_url") else "")
        lines.append(f"  [{pts_str:>4}] {sb['check']} [{sb['status']}]")
        lines.append(f"         Evidence : {sb['evidence']}")
        lines.append(f"         Source   : {src}")

    if result.get("pdf_analysis") and result["pdf_analysis"]["present"]:
        pa = result["pdf_analysis"]
        lines.extend([
            "",
            "------------------------------------------------------------------------",
            "2C. PDF OFFER LETTER EXTRACTION & INCONSISTENCY CHECK",
            "------------------------------------------------------------------------",
            f"  PDF Status : {pa['status']} ({pa['mode']})",
            f"  PDF Finding: {pa['note']}",
        ])
        for inc in pa["inconsistencies"]:
            lines.append(f"  [+{inc['points']}] {inc['label']}: {inc['evidence']}")

    lines.extend([
        "",
        "------------------------------------------------------------------------",
        "3. NEXT STEPS FOR STUDENT",
        "------------------------------------------------------------------------",
    ])
    for idx, step in enumerate(result["next_steps"], start=1):
        lines.append(f"  {idx}. {step}")

    lines.extend([
        "",
        "------------------------------------------------------------------------",
        "4. ENGLISH SAFETY / WARNING CARD",
        "------------------------------------------------------------------------",
        result["warning_card"],
        "",
        "------------------------------------------------------------------------",
        "5. PLACEMENT-CELL ALERT DRAFT",
        "------------------------------------------------------------------------",
        result["placement_alert"],
        "",
        "------------------------------------------------------------------------",
        "6. 1930 / CYBERCRIME.GOV.IN COMPLAINT DRAFT",
        "------------------------------------------------------------------------",
        result["cybercrime_draft"],
    ])
    if result.get("qr_analysis") and (
        result["qr_analysis"]["qr_info"]["present"] or result["qr_analysis"]["status"] == "FALLBACK"
    ):
        qa = result["qr_analysis"]
        lines.extend([
            "",
            "------------------------------------------------------------------------",
            "QR / SCREENSHOT SCAN & PAYEE MATCH",
            "------------------------------------------------------------------------",
            f"  QR Status     : {qa['status']}",
            f"  OCR Fallback  : {qa['ocr_message']}",
            f"  QR Finding    : {qa['verdict_detail']}",
        ])
        if qa["qr_info"]["present"]:
            qi = qa["qr_info"]
            if qi["kind"] == "upi":
                lines.append(f"  QR Payee (pn) : {qi['pn'] or 'Not specified'} | VPA (pa): {qi['pa'] or 'Not specified'} | Amount: {qi['am'] or 'None'}")
            else:
                lines.append(f"  QR Payload    : {qi['raw']}")

    if result.get("hold_cooling") and result["hold_cooling"]["active"]:
        hc = result["hold_cooling"]
        lines.extend([
            "",
            "------------------------------------------------------------------------",
            "HOLD COOLING-OFF PLAN (10-MINUTE PAUSE - DO NOT PAY)",
            "------------------------------------------------------------------------",
            "  Timer: Wait 10:00 minutes before acting:",
        ])
        for c_item in hc["checklist"]:
            lines.append(f"    [ ] {c_item}")
        lines.extend(["", "  Family / Friend Alert Draft (Ready to Forward):", hc["family_alert"]])

    if result.get("verify_email_draft"):
        ve = result["verify_email_draft"]
        lines.extend([
            "",
            "------------------------------------------------------------------------",
            "VERIFY-BY-EMAIL DRAFT (DRAFT ONLY - NEVER AUTO-SENT)",
            "------------------------------------------------------------------------",
            ve["draft_text"],
        ])

    if result.get("cross_verification"):
        lines.extend(format_cross_verify_section(result["cross_verification"]))
    if result.get("skeptic_check"):
        sk = result["skeptic_check"]
        lines.extend([
            "",
            "------------------------------------------------------------------------",
            "8. SKEPTIC COUNTER-CHECK & CAMPUS SHIELD TRACE",
            "------------------------------------------------------------------------",
            f"  Skeptic Outcome : {sk['outcome']}",
            f"  Conclusion      : {sk['conclusion']}",
            "  Step-by-Step Investigation Trace:",
        ])
        for tr in result.get("investigation_trace", []):
            lines.append(f"    {tr['step']:<22} [{tr['status']}] {tr['detail']}")
    lines.append("========================================================================")
    return "\n".join(lines)


def save_report(result: dict[str, Any], report_text: str, output_dir: Path | None = None) -> Path:
    target_dir = output_dir or OUTPUTS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    safe_label = re.sub(r"[^a-zA-Z0-9_-]+", "_", result["source_label"]).strip("_") or "offer"
    out_path = target_dir / f"holdline_{safe_label}_{ts}.txt"
    out_path.write_text(report_text + "\n", encoding="utf-8")
    return out_path


def load_demo_presets(path: Path = DEMO_CASES_PATH) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["presets"]


def run_evaluation(
    eval_path: Path = EVAL_CASES_PATH,
    results_md_path: Path = EVAL_RESULTS_PATH,
) -> dict[str, Any]:
    """Run HOLDLINE on all synthetic eval cases, print accuracy/confusion, write eval_results.md."""
    data = json.loads(eval_path.read_text(encoding="utf-8"))
    cases = data["cases"]

    confusion: dict[str, dict[str, int]] = {
        exp: {pred: 0 for pred in VERDICTS} for exp in VERDICTS
    }
    rows: list[dict[str, Any]] = []
    correct = 0

    for case in cases:
        res = analyze_offer(
            case["text"],
            source_label=case["id"],
            fingerprint_store=None,
            learn_fingerprints=False,
        )
        expected = case["expected_verdict"]
        predicted = res["verdict"]
        is_ok = expected == predicted
        if is_ok:
            correct += 1
        confusion[expected][predicted] += 1
        flagged_ids = [str(c["id"]) for c in res["checks"] if c["status"] == "FLAG"]
        rows.append({
            "id": case["id"],
            "category": case.get("category", ""),
            "expected": expected,
            "predicted": predicted,
            "score": res["risk_score"],
            "flags": ", ".join(flagged_ids) if flagged_ids else "None",
            "match": "PASS" if is_ok else "MISS",
        })

    total = len(cases)
    accuracy = (correct / total * 100.0) if total else 0.0
    run_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    print("========================================================================")
    print("  HOLDLINE EVALUATION RESULTS (SYNTHETIC LABELLED CASES)")
    print("========================================================================")
    print(f"Total Cases : {total}")
    print(f"Correct     : {correct}")
    print(f"Accuracy    : {accuracy:.2f}% ({correct}/{total})")
    print("")
    print("Confusion Matrix (Rows = Expected, Cols = Predicted):")
    header_label = "Expected \\ Pred"
    print(f"{header_label:<16} | {'DO NOT PAY':>10} | {'VERIFY FIRST':>12} | {'LOOKS SAFE':>10}")
    print("-" * 57)
    for exp in VERDICTS:
        c = confusion[exp]
        print(f"{exp:<16} | {c['DO NOT PAY']:>10} | {c['VERIFY FIRST']:>12} | {c['LOOKS SAFE']:>10}")

    if correct < total:
        print("\nMisclassified cases:")
        for r in rows:
            if r["match"] == "MISS":
                print(f"  - {r['id']} ({r['category']}): expected {r['expected']}, got {r['predicted']} (score {r['score']}, flags {r['flags']})")

    md_lines = [
        "# HOLDLINE Evaluation Results",
        "",
        f"- **Dataset**: `{eval_path.name}` (all **{total}** cases are **synthetic labelled cases** created for HOLDLINE testing)",
        f"- **Run Timestamp**: {run_ts}",
        f"- **Accuracy**: **{accuracy:.2f}%** ({correct} / {total} correct)",
        "",
        "## Confusion Matrix",
        "",
        "Rows = Expected Verdict, Columns = Predicted Verdict",
        "",
        "| Expected \\ Predicted | DO NOT PAY | VERIFY FIRST | LOOKS SAFE |",
        "| --- | ---: | ---: | ---: |",
    ]
    for exp in VERDICTS:
        c = confusion[exp]
        md_lines.append(f"| {exp} | {c['DO NOT PAY']} | {c['VERIFY FIRST']} | {c['LOOKS SAFE']} |")

    md_lines.extend([
        "",
        "## Per-Case Breakdown",
        "",
        "| Case ID | Category | Expected | Predicted | Score | Flags | Result |",
        "| --- | --- | --- | --- | ---: | --- | --- |",
    ])
    for r in rows:
        md_lines.append(
            f"| {r['id']} | {r['category']} | {r['expected']} | {r['predicted']} | {r['score']} | {r['flags']} | {r['match']} |"
        )
    md_lines.append("")

    results_md_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"\nSaved evaluation report to: {results_md_path}")

    return {
        "total": total,
        "correct": correct,
        "accuracy": accuracy,
        "confusion": confusion,
        "rows": rows,
    }


def run_text_and_report(
    text: str,
    source_label: str,
    cross_verify: bool = False,
    fetcher: HttpFetcher | None = None,
    qr_payload: str | None = None,
    ocr_status: str | None = None,
    ocr_message: str | None = None,
    pdf_text: str | None = None,
    pdf_status: str | None = None,
    pdf_message: str | None = None,
) -> dict[str, Any]:
    result = analyze_offer(
        text,
        source_label=source_label,
        cross_verify=cross_verify,
        fetcher=fetcher,
        qr_payload=qr_payload,
        ocr_status=ocr_status,
        ocr_message=ocr_message,
        pdf_text=pdf_text,
        pdf_status=pdf_status,
        pdf_message=pdf_message,
    )
    report = format_report(result)
    out_path = save_report(result, report)
    print(report)
    print(f"\n[Saved report to: {out_path}]")
    return result


def make_http_handler(fetcher: HttpFetcher | None = None) -> type[BaseHTTPRequestHandler]:
    """Build local localhost HTTP handler serving index.html and POST /api/cross-verify."""
    index_path = BASE_DIR / "index.html"

    class HoldlineHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                if not index_path.is_file():
                    self._send_json(404, {"error": "index.html not found"})
                    return
                body = index_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if parsed.path == "/demo_whatsapp_scam.png":
                demo_png = BASE_DIR / "demo_whatsapp_scam.png"
                if not demo_png.is_file():
                    self._send_json(404, {"error": "demo_whatsapp_scam.png not found"})
                    return
                body = demo_png.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if parsed.path == "/api/health":
                self._send_json(200, {"ok": True, "engine": "holdline-cross-verify"})
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/clear-fingerprints":
                cleared = clear_fingerprint_store()
                self._send_json(200, {"ok": True, "cleared": cleared})
                return
            if parsed.path != "/api/cross-verify":
                self._send_json(404, {"error": "Not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length <= 0 or length > 250_000:
                self._send_json(400, {"error": "Invalid or empty payload"})
                return
            try:
                req_json = json.loads(self.rfile.read(length).decode("utf-8", errors="replace"))
            except json.JSONDecodeError:
                self._send_json(400, {"error": "Malformed JSON"})
                return
            offer_text = str(req_json.get("text", ""))
            qr_payload = req_json.get("qr_payload")
            pdf_text = req_json.get("pdf_text")
            pdf_status = req_json.get("pdf_status")
            pdf_message = req_json.get("pdf_message")
            res = analyze_offer(
                offer_text,
                source_label="web_cross_verify",
                cross_verify=True,
                fetcher=fetcher,
                qr_payload=str(qr_payload) if qr_payload else None,
                pdf_text=str(pdf_text) if pdf_text else None,
                pdf_status=str(pdf_status) if pdf_status else None,
                pdf_message=str(pdf_message) if pdf_message else None,
            )
            cv_out = res.get("cross_verification") or {}
            self._send_json(200, {
                "cross_verification": res.get("cross_verification"),
                "skeptic_check": res.get("skeptic_check"),
                "fingerprint_memory": res.get("fingerprint_memory"),
                "investigation_trace": res.get("investigation_trace"),
                "verify_email_draft": res.get("verify_email_draft"),
                "score_breakdown": cv_out.get("score_breakdown") or res.get("score_breakdown"),
                "score_math_formula": cv_out.get("score_math_formula") or res.get("score_math_formula"),
                "pdf_analysis": res.get("pdf_analysis"),
                "offline_verdict": res["verdict"],
                "offline_score": res["risk_score"],
                "extracted": {
                    "company": res["extracted"]["company"],
                    "role": res["extracted"].get("role", "Not mentioned"),
                    "sender_domain": res["extracted"]["sender_domain"],
                    "contact_domain": res["extracted"].get("contact_domain", ""),
                },
            })

    return HoldlineHandler


def serve_web_demo(port: int | None = None, host: str | None = None) -> None:
    """Serve HOLDLINE UI + /api/cross-verify backend (supports Render $PORT and HOST binding)."""
    env_port = os.environ.get("PORT", "").strip()
    if port is None:
        port = int(env_port) if env_port.isdigit() else 8765
    if host is None:
        env_host = os.environ.get("HOST", "").strip()
        host = env_host or ("0.0.0.0" if env_port else "127.0.0.1")
    handler = make_http_handler()
    server = ThreadingHTTPServer((host, port), handler)
    display_host = "127.0.0.1" if host == "0.0.0.0" else host
    print(f"HOLDLINE server listening on {host}:{port} (http://{display_host}:{port}/)", flush=True)
    print("Full online cross-verification (/careers HTML + universal RDAP + RSS search) active via /api/cross-verify.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server.")
    finally:
        server.server_close()


def interactive_mode(cross_verify_default: bool = False) -> None:
    presets = load_demo_presets()
    cross_verify_on = cross_verify_default
    print("========================================================================")
    print("  HOLDLINE - Hold the line. Do not pay for a job.")
    print("  Offline Internship & Placement Offer Verifier (OfferShield Engine)")
    print("========================================================================")

    while True:
        print("\nChoose an option:")
        print("  1 = Scam preset (synthetic)")
        print("  2 = Borderline preset (synthetic)")
        print("  3 = Legit preset (synthetic)")
        print("  4 = Paste your own text (finish with END on its own line)")
        print("  5 = Quit")
        print(f"  6 = Toggle online cross-verify (currently {'ON' if cross_verify_on else 'OFF'})")
        print("  7 = Clear saved scammer fingerprint memory")
        try:
            choice = input("Enter choice (1-7): ").strip()
        except EOFError:
            print("\nExiting HOLDLINE.")
            break

        if choice == "1":
            run_text_and_report(presets["scam"]["text"], "preset_scam", cross_verify=cross_verify_on)
        elif choice == "2":
            run_text_and_report(presets["borderline"]["text"], "preset_borderline", cross_verify=cross_verify_on)
        elif choice == "3":
            run_text_and_report(presets["legit"]["text"], "preset_legit", cross_verify=cross_verify_on)
        elif choice == "4":
            print("\nPaste the offer / WhatsApp message / email / PDF text below.")
            print("Type END on its own line when finished:")
            pasted_lines: list[str] = []
            while True:
                try:
                    line = input()
                except EOFError:
                    break
                if line.strip() == "END":
                    break
                pasted_lines.append(line)
            pasted_text = "\n".join(pasted_lines).strip()
            run_text_and_report(pasted_text, "custom_paste", cross_verify=cross_verify_on)
        elif choice == "5":
            print("Goodbye. Hold the line. Do not pay for a job.")
            break
        elif choice == "6":
            cross_verify_on = not cross_verify_on
            print(f"Online cross-verification is now {'ON' if cross_verify_on else 'OFF'}.")
        elif choice == "7":
            cleared = clear_fingerprint_store()
            print(f"Cleared {cleared} saved scammer fingerprint hash(es).")
        else:
            print("Please enter 1, 2, 3, 4, 5, 6, or 7.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="HOLDLINE - Offline internship and placement offer verifier (OfferShield rules + optional online cross-verify)."
    )
    parser.add_argument(
        "--preset",
        choices=["scam", "borderline", "legit"],
        help="Run a built-in synthetic demo preset.",
    )
    parser.add_argument(
        "--file",
        type=str,
        help="Path to a .txt file containing an offer message to verify.",
    )
    parser.add_argument(
        "--eval",
        action="store_true",
        help="Run evaluation on eval_cases.json and write eval_results.md.",
    )
    parser.add_argument(
        "--cross-verify",
        action="store_true",
        help="Run online detective cross-verification via public DNS DoH, RDAP, Wikipedia/Wikidata, and official /careers.",
    )
    parser.add_argument(
        "--clear-fingerprints",
        action="store_true",
        help="Clear hashed scammer fingerprint store (campus_fingerprints.json).",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start local localhost server for index.html with full non-CORS /api/cross-verify backend.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port for --serve (default: $PORT env var if set, else 8765).",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=None,
        help="Host interface for --serve (default: $HOST env var, 0.0.0.0 when $PORT is set, else 127.0.0.1).",
    )
    parser.add_argument(
        "--qr-payload",
        type=str,
        default=None,
        help="Optional decoded QR payload URI/URL (e.g. 'upi://pay?pa=...') to check for payee vs company mismatch.",
    )
    parser.add_argument(
        "--pdf",
        type=str,
        default=None,
        help="Optional PDF offer letter path to extract locally and compare against --file / --preset message.",
    )

    args = parser.parse_args(argv)

    pdf_extra: dict[str, Any] = {"pdf_text": None, "pdf_status": None, "pdf_message": None}
    if args.pdf:
        pdf_path = Path(args.pdf)
        if not pdf_path.is_file():
            print(f"Error: PDF file not found: {pdf_path}", file=sys.stderr)
            return 1
        pdf_ext = extract_text_from_pdf_bytes(pdf_path.read_bytes())
        pdf_extra = {
            "pdf_text": pdf_ext["text"],
            "pdf_status": pdf_ext["status"],
            "pdf_message": pdf_ext["note"],
        }

    if args.clear_fingerprints:
        cleared = clear_fingerprint_store()
        print(f"Cleared {cleared} saved scammer fingerprint hash(es).")
        return 0

    if args.serve:
        serve_web_demo(port=args.port, host=args.host)
        return 0

    if args.eval:
        run_evaluation()
        return 0

    if args.preset:
        presets = load_demo_presets()
        run_text_and_report(
            presets[args.preset]["text"],
            f"preset_{args.preset}",
            cross_verify=args.cross_verify,
            qr_payload=args.qr_payload,
            **pdf_extra,
        )
        return 0

    if args.file:
        target = Path(args.file)
        if not target.is_file():
            print(f"Error: File not found: {target}", file=sys.stderr)
            return 1
        if target.suffix.lower() == ".pdf":
            pdf_ext = extract_text_from_pdf_bytes(target.read_bytes())
            run_text_and_report(
                "",
                f"pdf_{target.stem}",
                cross_verify=args.cross_verify,
                qr_payload=args.qr_payload,
                pdf_text=pdf_ext["text"],
                pdf_status=pdf_ext["status"],
                pdf_message=pdf_ext["note"],
            )
            return 0
        if target.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}:
            # Honest fallback for binary screenshots in stdlib CLI (no external OCR/QR binary library assumed)
            msg = (
                f"Honest OCR/QR fallback: '{target.name}' is an image file. "
                "Python stdlib CLI has no offline OCR engine bundled — open index.html to preview & attempt browser BarcodeDetector QR scan, "
                "or pass visible text + '--qr-payload \"upi://pay?...\"'."
            )
            run_text_and_report(
                "",
                f"image_{target.stem}",
                cross_verify=args.cross_verify,
                qr_payload=args.qr_payload,
                ocr_status="fallback_manual",
                ocr_message=msg,
                **pdf_extra,
            )
            return 0
        text = target.read_text(encoding="utf-8", errors="replace").strip()
        run_text_and_report(
            text,
            f"file_{target.stem}",
            cross_verify=args.cross_verify,
            qr_payload=args.qr_payload,
            **pdf_extra,
        )
        return 0

    interactive_mode(cross_verify_default=args.cross_verify)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
