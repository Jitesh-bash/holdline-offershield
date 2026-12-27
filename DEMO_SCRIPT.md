# HOLDLINE — 30-Second Story & 2-Minute Demo Script

**Tagline:** *Hold the line. Do not pay for a job.*

---

## 30-Second Elevator Story (For Busy Judges)

> "Every placement season, students get WhatsApp internship offers saying *'Selected without interview—pay ₹1,499 deposit today.'*
> **HOLDLINE** stops that fraud on the student's own laptop—100% offline. You paste the message or drop a screenshot/PDF into the prominent **Attach** box, and our rule-first **OfferShield + Safety Net** checks quote every red flag inside a **Source-Link Evidence & Score Math Table** so you can add the exact points yourself (`+45 + 30 + ... = 100 / 100`).
> Unlike single-message checkers, HOLDLINE opens a **10-minute HOLD pause**, learns **SHA-256 scammer hashes** so repeat scammers fail even when they rewrite the offer, catches hidden fees/domain switches inside PDFs and UPI QRs, and hands the student ready English warning, Placement-Cell, Verify-by-Email, and 1930 drafts."

---

## Before You Start (Quick Setup)

1. Open `index.html` in your browser (100% offline via `file://`, or run `python holdline.py --serve` for unrestricted live `/careers` & RDAP cross-verification on `http://127.0.0.1:8765/`).
2. Keep `demo_scam_offer.pdf` and `demo_whatsapp_scam.png` handy in the folder if a judge asks to drag-and-drop real files.

---

## 2-Minute Presenter Script (Simple English)

### 0:00 – 0:25 | The Problem
> "Hello judges! College students regularly get fake WhatsApp forwards or offer PDFs saying: *'Congratulations, you are selected—pay ₹1,500 onboarding deposit within 2 hours.'*
> **AICTE rules strictly ban internship fees**, yet countdown panic tricks students into paying before calling their Placement Cell—and cloud chatbots leak private phone numbers, emails, and roll numbers."

### 0:25 – 0:50 | Why HOLDLINE + Campus Shield Is Unique
> "So we built **HOLDLINE**—an offline internship verification detective with **OfferShield** and **Campus Shield** inside.
> First, every unknown payment phrasing gets caught by our **Safety Net** (never marked `LOOKS SAFE`). Second, the **Source-Link Evidence & Score Math Table** shows exact quoted proof and signed `+`/`-` math totaling 0–100. Third, **Campus Fingerprint Memory** hashes scammer UPI IDs and phone numbers with SHA-256 (zero PII stored) to catch repeat scammers across rewrites."

### 0:50 – 1:35 | Live Demo: Scam, Fake PDF, QR Mismatch & Repeat Scammer vs Legit
*(Show `index.html` clean white UI)*
> "Watch four fast checks:
> 1. Click **1. Scam** — HOLDLINE hits `DO NOT PAY` (`100 / 100`), opens the **10-minute HOLD cooling-off screen**, shows the **6-Step Live Trace**, and breaks down every point in the **Score Math Table** (`+45 + 30 + ... - 98 = 100 / 100`).
> 2. Click **Demo: Fake PDF** (or drop `demo_scam_offer.pdf` into the big **Attach Photo / Screenshot / PDF** box) — a clean-looking Infosys email hides a `.xyz` domain, wrong stipend, wrong deadline, and `Rs 1,499` UPI demand inside the PDF (`+30 + 25 + 15 + 10 = 80 / 100 DO NOT PAY`).
> 3. Click **Demo: Repeat Scammer** — completely new orientation wording sharing the same scammer phone still triggers `DO NOT PAY 95 / 100` via Campus Shield hash memory.
> 4. Click **3. Legit** — official domain `veridiansystems.in`, real interviews, zero fee, verified Skeptic exoneration -> `LOOKS SAFE 0 / 100`."

### 1:35 – 2:00 | Real Student Action & Synthetic Benchmarks
*(Point to One-Tap Protect Class & Action Draft tabs)*
> "With one click, the student copies an **English Warning Card**, a **Placement-Cell Alert**, a manual **Verify-by-Email Draft** (never auto-sent, never guessed), or a **1930 / cybercrime.gov.in Draft** using `[bracket]` placeholders only.
> On our synthetic benchmarks—**24/24 (100.00%)** on `eval_cases.json` plus **32/32 passing test suites** covering **260 adversarial attack cases** (`49+46+51+58+56`), PDF inconsistencies, QR mismatches, and Safety-Net v1 breaks—HOLDLINE holds both accuracy and zero false positives on legitimate offers. Thank you!"

---

## 5 Likely Judge Questions & Simple Answers

### 1. Why rule-first + Safety Net instead of calling GPT/Gemini APIs on every offer?
> "Students verify offers on low-connectivity campuses and letters contain Aadhaar, bank info, and phone numbers. Our rule-first Python + local JS engine runs offline in milliseconds, never hallucinates fake quotes, proves its exact score with `+`/`-` addition math, and keeps personal text 100% on the student's laptop."

### 2. What if a scammer disguises the fee or hides it inside an attached PDF?
> "Our **Safety-Net layer** catches unfamiliar payment phrasings (`release onboarding value`, `nudge 1.5k to coordinator`) and never marks unknown money asks `LOOKS SAFE`. Our built-in offline PDF extractor reads PDFs without cloud uploads and cross-checks PDF vs message for hidden fees, lookalike domains, stipends, and dates (giving an honest fallback on scanned image-only PDFs)."

### 3. Why doesn't single-browser live cross-verify fetch corporate `/careers` pages directly?
> "Honesty first: browsers enforce CORS security rules on corporate websites, so we never fake a check. `index.html` runs CORS-safe Google DNS DoH, Wikimedia, and public RDAP directly, while running `python holdline.py --serve` enables the local Python stdlib `/careers` fetcher cleanly."

### 4. Why make `LOOKS SAFE` so strict, and how do you protect real early-stage startups?
> "False confidence costs students money. `LOOKS SAFE` requires zero flags and an official-looking sender domain. For genuine Gmail startups or unverified domains with zero fees, our **Skeptic Counter-Check** tests benign explanations and assigns `VERIFY FIRST` instead of falsely accusing `DO NOT PAY`."

### 5. What are the honest limits, and what comes next?
> "Honest limit: rules check visible text and local PDFs—a scammer could ask for cash later on a voice call, and our `24/24` eval and `260` adversarial cases are synthetic benchmarks. Next, we would add signed college Placement-Cell verified company directories, an optional offline WASM OCR pack for scanned screenshots/PDFs, and community-signed scam pattern feeds."
