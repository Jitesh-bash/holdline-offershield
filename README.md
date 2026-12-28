<div align="center">

# HOLDLINE

**Hold the line. Do not pay for a job.**

An autonomous internship & placement-offer verification agent for students — powered by the rule-first **OfferShield** engine, live free-source cross-verification, and privacy-first **Campus Shield** fingerprint memory.

[![Live Demo](https://img.shields.io/badge/Live%20Demo-holdline--offershield.onrender.com-B91C1C?style=for-the-badge)](https://holdline-offershield.onrender.com)
[![AgentVerse 2026](https://img.shields.io/badge/AgentVerse%202026-Education%20Domain-0F172A?style=for-the-badge)](#agentverse-2026-context)
[![Tests](https://img.shields.io/badge/Unit%20Tests-42%2F42%20Passing-166534?style=for-the-badge)](#testing--verification)
[![Synthetic Eval](https://img.shields.io/badge/Synthetic%20Eval-24%2F24-166534?style=for-the-badge)](#testing--verification)
[![Zero Paid APIs](https://img.shields.io/badge/Paid%20APIs-Zero%20%7C%20Stdlib%20Only-334155?style=for-the-badge)](#tech-stack--privacy)

[Live App](https://holdline-offershield.onrender.com) · [Features](#features) · [Screenshots](#screenshots) · [How It Works](#how-it-works) · [Run Locally](#run-locally) · [Presentation Deck](HOLDLINE_AgentVerse2026.pptx)

</div>

---

## The Problem

Students regularly receive fake internship and placement offers over WhatsApp, Telegram, and email that:

- **Impersonate trusted brands** using lookalike domains (e.g., `hr@infosys-careers-hub.xyz`),
- **Disguise illegal fees** as *"refundable registration deposits"*, *"processing amounts"*, *"laptop kit value"*, or Hinglish/Tanglish payment-app asks (*"Paytm karo"*),
- **Trigger urgency panic** (*"within 2 hours"*, *"final chance"*, *"seats forfeited"*),
- **Harvest OTPs, Aadhaar, bank details, or remote access** before any real interview takes place.

> **AICTE Rule:** Legitimate internships must **not** charge students any registration, training, or security fee.

HOLDLINE catches these signals **before** a student pays or replies — quoting exact evidence from the message and showing every point in the score.

---

## Screenshots

### Desktop Dashboard — `DO NOT PAY (100 / 100)` with Independent Dual-Pane Scrollers
![HOLDLINE desktop dashboard showing DO NOT PAY verdict, 100/100 score, 10-minute HOLD cooling-off screen, and Campus Shield memory](docs/assets/dashboard-desktop.png)

<p align="center">
  <img src="docs/assets/dashboard-legit.png" alt="HOLDLINE LOOKS SAFE 0/100 verdict on Zoho format offer" width="66%" />
  &nbsp;&nbsp;
  <img src="docs/assets/dashboard-mobile.png" alt="HOLDLINE responsive phone view at 390px" width="29%" />
</p>

<p align="center"><sub>Left: <code>LOOKS SAFE (0 / 100)</code> on a Zoho-format offer (real <code>zoho.com</code> domain) · Right: Responsive phone layout (<code>390 × 844</code>, zero horizontal scroll)</sub></p>

### Presentation Deck — 12 Formal White Slides (`HOLDLINE_AgentVerse2026.pptx`)
![Contact sheet of all 12 white formal HOLDLINE AgentVerse 2026 presentation slides](docs/assets/ppt-contact-sheet.png)

---

## Features

| Capability | What It Does |
| :--- | :--- |
| **9 Rule-First OfferShield Checks** | Flags fees/deposits/Hinglish & Tanglish asks, free-mail senders, lookalike domains & short links (`bit.ly`, `forms.gle`), urgency/forfeiture wording, inflated stipends, missing office/site, WhatsApp-only contact, OTP/KYC/remote asks, and no-interview selections. |
| **Safety Net & Verb-Independent Backstop** | Unknown payment euphemisms never pass as `LOOKS SAFE` (minimum `VERIFY FIRST`). Any imperative request combining a credential noun (`code`/`digits`/`OTP`/`PIN`) with a recipient or message channel is caught even with invented/unseen verbs. |
| **Live Free-Source Cross-Verification** | `python holdline.py --serve` reads Google Public DNS (DoH), Public RDAP domain age, Wikipedia/Wikidata, Bing RSS search (+ Google News RSS fallback for complaints), and official `/careers` HTML **in parallel** (per-source timeout `3.5–4s`, hard deadline `20s`, 10-min TTL cache) — with UTC timestamps and strict multi-token matching. |
| **Campus Shield Fingerprint Memory** | Stores **SHA-256 hashes only** (zero raw PII, phone numbers, UPI IDs, or text) of confirmed scam signals. Repeat scammers using brand-new wording trigger an instant `DO NOT PAY (95 / 100)` alert. Falls back cleanly to session-only memory when `file://` blocks `localStorage`. |
| **Screenshot, UPI QR & PDF Checks** | Prominent attach button inspects local digital PDFs for hidden fees or domain/stipend mismatches and decodes UPI QR payloads to flag personal payee mismatches — with honest fallbacks for scanned PDFs or missing OCR. |
| **Student Action Suite (English Only)** | Automatic **10-minute HOLD cooling-off screen** on `DO NOT PAY`, **Verify-by-Email draft** (uses only real HR emails found on official HTML, draft-only — never auto-sends), class warning card, placement-cell alert, and 1930 / `cybercrime.gov.in` draft with `[bracket]` placeholders. |
| **Recomputable Evidence & Score Math** | Every check, quoted sentence, real source URL, and signed point (`+`/`−`) is displayed in one ledger. Headline, risk score, trace step `06`, detective status, and score math always agree. |
| **Responsive Dual-Pane UI** | Independent left/right scrolling panes on desktop (`1024px–1920px+`) with zero scroll chaining; clean stacked layout on tablet and phone (`360px–768px`). |

---

## How It Works

```text
  [01] Paste / Attach        [02] Extract            [03] 9 Checks + Safety Net
  Email, WhatsApp text,  ──► Company, role, domain, ─► Rule-first flags + quoted
  screenshot, QR, or PDF     fee, stipend, deadline    evidence + code-sharing guard
                                                               │
                                                               ▼
  [06] Verdict & Action      [05] Campus Memory      [04] Cross-Verify + Skeptic
  One verdict, score math, ◄── SHA-256 hash check    ◄── DNS DoH, RDAP, Wikipedia,
  HOLD timer & copy drafts   catches repeat scammers   Bing/News RSS & /careers HTML
```

---

## Recomputable Score Math

Risk runs from **`0` (Looks Safe)** to **`100` (High Danger)**. Below is the exact real output produced by `holdline.py` on the synthetic scam preset (`demo_cases.json`):

| Status | Check / Rule | Evidence Summary (Synthetic Scam Preset) | Source | Points |
| :---: | :--- | :--- | :--- | ---: |
| `FLAG` | 1. Fee Asked (AICTE Rule) | *"refundable registration and laptop security deposit of Rs. 1,499/-"* | AICTE Rule | **+45** |
| `FLAG` | 3. Lookalike Domain / Short Link | `infosys-careers-hub.xyz` (brand name inside unofficial `.xyz` domain) | Domain Check | **+30** |
| `FLAG` | 4. Urgency Pressure | *"today only"*, *"within 2 hours"*, *"seats are filling fast"* | OfferShield | **+20** |
| `FLAG` | 5. Unrealistic Stipend | *"Rs. 85,000/month"* (high for a typical fresher internship) | OfferShield | **+20** |
| `FLAG` | 6. Missing Address / Website | No physical office address and no official website URL | OfferShield | **+15** |
| `FLAG` | 7. WhatsApp / Telegram Contact | *"on WhatsApp only: +91-90000-00001"* | OfferShield | **+18** |
| `FLAG` | 8. Aadhaar / Bank / OTP / Remote | *"send your payment screenshot, Aadhaar card copy, bank account..."* | 1930 Rule | **+45** |
| `FLAG` | 9. Selected Without Interview | *"selected without any interview or online test"* | OfferShield | **+25** |
| `CAP` | Maximum Risk Scale Cap | Raw additive total = `218`; normalized cleanly to max `100` | Scale Cap | **−118** |

```text
Formula:  +45 + 30 + 20 + 20 + 15 + 18 + 45 + 25 − 118  =  100 / 100   →   DO NOT PAY
```

---

## Testing & Verification

All numbers below are from real runs in this workspace. Evaluation benchmarks are **synthetic** (not real-world field accuracy claims).

| Check | Result | Notes |
| :--- | :---: | :--- |
| **Unit Tests (`test_holdline.py`)** | **`42 / 42`** | Covers fees, free-mail, student-roll senders, lookalikes, urgency/reminders, WhatsApp, OTP/whisper/hum/sign/invented-verb backstop, SVCE multi-brand + `forms.gle`, *Launched Global* (`85/100`), Round-6 Hinglish & refundable fees, PDF/QR/HOLD, mocked backend states (200/404/timeout/NXDOMAIN), parallel CV timeout safety, strict snippet matching, storage-denied Edge simulation, and Python ↔ HTML JS parity. |
| **Synthetic Evaluation (`eval_cases.json`)** | **`24 / 24`** | Balanced synthetic benchmark: `8` `DO NOT PAY` · `8` `VERIFY FIRST` · `8` `LOOKS SAFE`. See [`eval_results.md`](eval_results.md). |
| **Python ↔ HTML JS Parity** | **Verified** | Checked automatically via Node VM inside `test_holdline.py`. |
| **Browser Verification** | **Edge & Chrome** | `0` JS runtime/console errors; responsive audit passed at `360`, `390`, `430`, `768`, `1024`, and `1920px` (`0` horizontal overflow). |
| **Live Preset Verdicts** | **Verified** | Scam: `DO NOT PAY (100/100)` · Borderline: `VERIFY FIRST (20/100)` · Zoho Format (real domain): `LOOKS SAFE (0/100)`. |

### Honest Limits (Read Before Relying on Any Verdict)

- **Synthetic benchmark only:** `24 / 24` measures our labelled synthetic test set — it does **not** claim 100% real-world accuracy.
- **Real-world mail caution:** After hardening student-roll sender, `forms.gle`, reminder-urgency, and unnamed-MNC/dual-cert checks, the *Launched Global* email now scores **`DO NOT PAY (85 / 100)`** (up from an earlier partial catch of `VERIFY FIRST 30 / 100`). Other real-world messages can still score lower or need human review — always verify independently with your college Placement Cell.
- **New scam wording can slip:** Creative phishing language or social-engineering calls outside pasted text may not trigger high-severity flags.
- **Live web sources can fail or rate-limit:** On free-tier Render hosting (and depending on network conditions), external cross-verify requests can return HTTP `403`, `429`, CAPTCHA challenges, or timeouts. HOLDLINE never bypasses CAPTCHAs or invents evidence — unreachable checks stay honestly marked `UNVERIFIED`.
- **Snippets do not prove sender identity:** A matching domain, careers page, or search result shows a company exists publicly; it does **not** verify who sent a specific email or WhatsApp message.
- **Browser storage on `file://`:** Strict browsers (such as Microsoft Edge on `file://`) may deny `localStorage`; HOLDLINE safely falls back to session-only in-memory fingerprint storage.
- **OCR / scanned PDFs:** No offline OCR engine is bundled; scanned image-only PDFs and screenshots require manual text paste (with honest fallback messaging).

---

## Run Locally

Requires **Python 3.10+** (standard library only — **zero `pip install` needed**).

```bash
# 1. Clone the repository
git clone https://github.com/Jitesh-bash/holdline-offershield.git
cd holdline-offershield

# 2. Start the local web dashboard + live cross-verify backend
python holdline.py --serve
# Open http://127.0.0.1:8765/
```

**Other useful CLI commands:**

```bash
python holdline.py                          # Interactive CLI menu
python holdline.py --preset scam            # Test synthetic scam preset
python holdline.py --preset borderline      # Test synthetic borderline preset
python holdline.py --preset legit           # Test Zoho-format legit preset
python holdline.py --file offer.txt         # Check a saved offer or PDF
python holdline.py --cross-verify --preset legit
python holdline.py --eval                   # Run 24-case synthetic eval
python holdline.py --clear-fingerprints     # Reset local SHA-256 scam memory
python -m unittest -v test_holdline.py      # Run all 42 unit tests
```

> **Standalone Offline Mode:** You can also open `index.html` directly in a browser without starting Python. All 9 rules, Safety Net, PDF check, HOLD timer, and drafts work offline (full backend web reading requires `python holdline.py --serve`).

---

## Deploy on Render (Free Tier)

This repository includes a ready-to-use [`render.yaml`](render.yaml) Blueprint (single free Python web service serving both frontend and backend):

1. Open [dashboard.render.com](https://dashboard.render.com/) and connect `Jitesh-bash/holdline-offershield`.
2. Choose **New → Web Service** (or **Blueprint** using `render.yaml`).
3. Confirm settings:
   - **Plan:** `Free`
   - **Runtime:** `Python` (`3.11.9`)
   - **Build Command:** *(empty — stdlib only)*
   - **Start Command:** `python holdline.py --serve`
   - **Health Check Path:** `/api/health`
   - **Environment Variable:** `HOST=0.0.0.0` (`PORT` is injected automatically by Render)
4. Click **Deploy**. Live instance: **https://holdline-offershield.onrender.com**

---

## Tech Stack & Privacy

- **Backend:** Python standard library only (`http.server`, `urllib`, `xml.etree.ElementTree`, `hashlib`, `re`, `zlib`, `json`, `ssl`). Zero paid APIs, zero API keys, zero external Python packages.
- **Frontend:** Single-file `index.html` (vanilla HTML/CSS/JS, zero external CDNs, zero web fonts, zero tracking scripts).
- **Privacy:** Offer text is processed locally on your laptop (or on the single stateless instance you host). Campus Shield saves **SHA-256 digests only** — never raw emails, phone numbers, UPI IDs, or student details. Complaint drafts use `[bracket]` placeholders only.

---

## Project Structure

```text
holdline-offershield/
├── holdline.py                   # OfferShield engine, CLI, PDF/QR helpers & HTTP backend
├── index.html                    # Single-file responsive dashboard (standalone or served)
├── render.yaml                   # Render free-tier single-service blueprint
├── requirements.txt              # Documents zero third-party pip dependencies
├── test_holdline.py              # 42 unit, parity, mocked-backend & regression tests
├── demo_cases.json               # 3 labelled synthetic presets (scam / borderline / legit)
├── eval_cases.json               # 24 labelled synthetic evaluation cases
├── eval_results.md               # Generated evaluation output & confusion matrix
├── DEMO_SCRIPT.md                # Beginner-friendly 2-minute demo script + judge Q&A
├── HOLDLINE_AgentVerse2026.pptx  # 12-slide white formal deck with speaker notes
├── demo_whatsapp_scam.png        # Synthetic demo screenshot for QR/attach testing
├── demo_scam_offer.pdf           # Synthetic demo PDF for offer-letter audit testing
└── docs/assets/                  # Curated README screenshots & slide contact sheet
```

---

## AgentVerse 2026 Context

- **Event:** AgentVerse 2026
- **Domain:** Education (Student Safety & Career Protection)
- **Author:** Jitesh (`Jitesh-bash`)
- **Demo Guide:** See [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md) for a concise 2-minute walkthrough and likely judge questions.

<div align="center">

*Rule-based student safety aid — not a guarantee. Always confirm internship offers with your college Training & Placement Cell.*

</div>
