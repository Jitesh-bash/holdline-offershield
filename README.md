# HOLDLINE — Hold the line. Do not pay for a job.

**AgentVerse 2026 · Education Domain**

HOLDLINE is an offline internship and placement-offer verification agent for students, powered by **OfferShield** rule-first checks.

Students receive fake internship or job messages on WhatsApp, email, or PDF offer letters asking for a "registration fee", "training fee", "starter pack value", or "laptop security deposit". HOLDLINE inspects pasted messages, attached PDFs, and UPI QR screenshots **100% locally offline**, quotes exact evidence in a **Source-Link Evidence & Score Math Table (`+/-`)**, explains why each point was added, and produces copy-ready action drafts with a **10-minute HOLD cooling-off timer**.

---

## Key Features

- **100% Offline & Private**: Python standard library CLI (`holdline.py`) + single-file white editorial web app (`index.html`). Zero paid APIs, zero external fonts/CDNs. Your offer text, PDFs, and screenshots never leave your laptop.
- **Prominent Photo / Screenshot / PDF Attach UI**: Clear drag-and-drop and click-to-attach workflow supporting screenshots (`PNG, JPG, WebP`) for UPI QR checks plus **local offline PDF offer letter text extraction** (`zlib` / `DecompressionStream`) and **cross-document inconsistency detection** (flags hidden PDF fees, domain switches, company mismatches, stipend contradictions, and date conflicts — with an honest fallback for scanned image-only PDFs).
- **Centerpiece Source-Link Evidence & Recomputable Score Math (`+/-`)**: Every point (`+N` or `-N`) is tied directly to quoted evidence and its rule/online source link (`AICTE`, `dns.google`, `rdap.org`, official `/careers`, `Wikipedia`), with a visible addition equation summing strictly to the final Risk Score (`0–100`).
- **9 OfferShield Rules + Safety-Net Context Layer**: Catches disguised payment verbs (`nudge 1.5k`, `top up wallet`, `wire`, `vendor pay`, Tanglish/Hindi demands), spoofs, urgency timers, unrealistic stipends (with Tier-1 company & reimbursement guards), WhatsApp/Telegram channels, OTP/screen-share/APK traps, and direct no-interview selection. Unfamiliar payment phrasing is floored at `VERIFY FIRST` (`35+`), never `LOOKS SAFE`.
- **Campus Shield Breakthroughs & Top 3 Interventions**:
  - **6-Step Live Investigation Trace**: `Extract -> Safety Net -> Cross-Verify -> Skeptic -> Fingerprint -> Verdict`.
  - **Skeptic Counter-Check**: Tests benign explanations (`early Gmail startup with ₹0 fee`, `salary bank IFSC`) before accusing.
  - **Privacy-Safe Scammer Fingerprint Memory**: Stores **SHA-256 hashes only** (never raw phone/UPI/email/text) in `campus_fingerprints.json` / `localStorage`, learning strictly from confirmed `DO NOT PAY` verdicts to catch repeat scammers under rewritten text.
  - **HOLD 10-Minute Cooling-Off Screen**: Opens automatically on `DO NOT PAY` with a live `10:00` pause countdown, checklist, and Family/Placement alerts.
  - **Verify-by-Email (Draft Only)**: Uses an official HR email ONLY if observed live on a real corporate `/careers` page; otherwise keeps explicit `[bracket]` placeholders and never guesses or auto-sends.
  - **One-Tap Protect Class (English Only)**: **English DO-NOT-PAY Warning Card**, **Placement-Cell Alert Draft**, and **1930 / cybercrime.gov.in Complaint Draft** using `[bracket]` placeholders only (no personal data invented).

---

## Exact Run Commands

Run all commands inside this folder (`agentverse-offershield`):

### 1. Interactive Command-Prompt Mode
```powershell
python holdline.py
```

### 2. Run Built-in Synthetic Presets
```powershell
python holdline.py --preset scam
python holdline.py --preset borderline
python holdline.py --preset legit
```

### 3. Check a Saved Text File or PDF Offer Letter
```powershell
python holdline.py --file offer.txt
python holdline.py --file demo_scam_offer.pdf
python holdline.py --file whatsapp_msg.txt --pdf demo_scam_offer.pdf
```

### 4. Run Evaluation Suite (`eval_cases.json` -> `eval_results.md`)
```powershell
python holdline.py --eval
```

### 5. Run Automated Unit Tests
```powershell
python -m unittest -v test_holdline.py
```

### 6. Open the Offline Web Demo
Double-click `index.html` (or open it in Chrome/Edge/Firefox). No server or internet connection is required.

### 7. Optional Detective Cross-Verify, QR Check & Campus Shield Commands
```powershell
python holdline.py --file offer.txt --cross-verify
python holdline.py --file demo_whatsapp_scam.png --qr-payload "upi://pay?pa=ramesh.kumar99@okaxis&pn=Ramesh%20Kumar&am=1499"
python holdline.py --serve
python holdline.py --clear-fingerprints
```
Open `http://127.0.0.1:8765/` when using `--serve` so the web UI can route **Cross-verify online** through the unrestricted Python stdlib backend.

## Campus Shield & Top-3 Features

- **Screenshot + UPI QR Payee Check (`demo_whatsapp_scam.png` sample included)**: Upload a WhatsApp screenshot or PDF in `index.html` using the prominent **Attach Photo / Screenshot / PDF** dropzone. Browser QR decoding uses native `BarcodeDetector` when supported; because offline OCR/QR libraries require heavy external CDN/WASM assets, HOLDLINE uses an honest fallback (lets you paste the screenshot's visible text + UPI QR payload link). Claims like `Zoho Corporation` paired with personal UPI payees (`Ramesh Kumar`) trigger an immediate `DO NOT PAY` QR mismatch flag.
- **Local PDF Offer Reader & Inconsistency Detector (`demo_scam_offer.pdf` sample included)**: Extracts readable digital text locally offline (`zlib` in Python, native `DecompressionStream` in `index.html`) without uploading files. When paired with a WhatsApp/email message, HOLDLINE flags hidden PDF fees (`+30`), lookalike/mismatched domains (`+25`), company contradictions (`+20`), stipend mismatches (`+15`), and date conflicts (`+10`). Scanned image-only or encrypted PDFs receive an honest fallback (`VERIFY FIRST`, never `LOOKS SAFE` and never fabricated OCR text).
- **HOLD 10-Minute Cooling-Off Screen**: Any `DO NOT PAY` verdict opens a 10:00 countdown pause with an interactive 4-step safety checklist (`Do not pay`, `Call Placement Cell`, `Tell family/friend`, `Verify official email`) and one-tap **Family Alert** + **Placement-Cell Alert** + **English Warning Card** copy buttons.
- **Verify-by-Email (Draft Only — Never Auto-Sent, Never Invented)**: When `python holdline.py --cross-verify` or `--serve` observes an official HR email on a real company's live `/careers` HTML, it populates the verification email draft (`DRAFT ONLY` — copied & sent manually by the student). If unavailable offline or due to browser CORS, the recipient stays an explicit `[bracket]` placeholder and is never guessed.
- **Skeptic Counter-Check (`Try Prove Legit First`)**: Before finalizing an accusation, HOLDLINE tests benign explanations (early-stage startup webmail with zero fees, post-joining salary IFSC, completed interviews) and cleanly separates `REFUTED`, `CAUTION`, and `EXONERATED` outcomes.
- **Privacy-Safe Scammer Fingerprint Memory**: Stores **SHA-256 hashes only** (`campus_fingerprints.json` in CLI / `localStorage` in browser — zero raw UPI IDs, phone numbers, emails, or offer text saved). Learns strictly from confirmed `DO NOT PAY` offers (never from `LOOKS SAFE` or mild `VERIFY FIRST` startups) and catches repeat fraudsters immediately even if they rewrite the entire message.
- **One-Tap Protect Class & Live Agent Trace**: Prominent one-tap buttons copy the **English Warning Card** or **Placement-Cell Alert**, alongside the **6-step Live Investigation Trace** (`Extract -> Safety Net -> Cross-Verify -> Skeptic -> Fingerprint -> Verdict`) and the **Centerpiece Recomputable Score Math Table**.

---

## Cross-Verification Online & Browser CORS Limits

HOLDLINE works **100% offline by default** (OfferShield 9-check rules + Safety Net). When network access is available, you can optionally run the Detective cross-verification layer (`Cross-verify online` button/auto-toggle in `index.html`, or `--cross-verify` / interactive option `6` / `--serve` in `holdline.py`):

| Check | Standalone Browser (`index.html` via `file://`) | Python Backend (`holdline.py --cross-verify` or `--serve`) | Offline / Error Fallback |
| --- | --- | --- | --- |
| **9 OfferShield Rules + Safety Net** | Live locally (zero network) | Live locally (zero network) | Full offline engine active |
| **DNS A / MX Existence** | Works live via Google Public DNS DoH (`Access-Control-Allow-Origin: *`) | Works live via `dns.google` DoH | Reports `UNVERIFIED` ("could not verify"), keeps `VERIFY FIRST` |
| **Company Entity & Official Site** | Works live via Wikipedia/Wikidata MediaWiki API (`origin=*`) | Works live via Wikipedia/Wikidata API | Shows manual search links only (never fake evidence) |
| **Domain Age (Public RDAP)** | Works for CORS-enabled registries (`.com`, `.org`, `.xyz`, etc.); redirecting TLDs blocked by browser CORS | Works live across all RDAP TLDs (`urllib` follows redirects server-side) | Reports `UNVERIFIED` + public RDAP link |
| **Official Website `/careers` HTTP Check** | **Blocked by browser CORS** on corporate domains; shows direct link + CORS note | Checks `https://<domain>/careers` politely (honors 403/429 blocks; zero bypass) | Keeps offline verdict; never upgrades to `LOOKS SAFE` |
| **Company + Role Search Evidence** | Clickable Google/DuckDuckGo/RDAP/AICTE search links (manual verify) | Clickable Google/DuckDuckGo/RDAP/AICTE search links | Same clickable links shown |

---

## How to Talk to HOLDLINE in Command Prompt

When you run `python holdline.py`, you will see this menu:

```text
Choose an option:
  1 = Scam preset (synthetic)
  2 = Borderline preset (synthetic)
  3 = Legit preset (synthetic)
  4 = Paste your own text (finish with END on its own line)
  5 = Quit
Enter choice (1-5):
```

- Type `1`, `2`, or `3` and press **Enter** to test the built-in synthetic examples.
- Type `4` and press **Enter** to paste your own WhatsApp message, email, or PDF offer text:
  1. Paste all lines of the offer message into the command prompt.
  2. On a brand-new line, type `END` (in capital letters) and press **Enter**.
  3. HOLDLINE prints the full report and saves a `.txt` copy inside the `outputs/` folder.
- Type `5` and press **Enter** to exit.

---

## File List

| File | Purpose |
| --- | --- |
| `holdline.py` | Main offline Python CLI & optional localhost backend (`--serve`, `--cross-verify`, `--pdf`, `--qr-payload`, `--eval`) |
| `index.html` | Single-file offline white editorial web UI (`#FFFFFF` + `#DC2626` accent) with prominent Attach dropzone, Centerpiece Score Math Evidence Table, HOLD timer, Live Trace, and drafts |
| `demo_cases.json` | The 3 synthetic preset offers (`scam`, `borderline`, `legit`) |
| `demo_scam_offer.pdf` | Synthetic sample FlateDecode scam PDF fixture for local PDF extraction & inconsistency demos |
| `demo_whatsapp_scam.png` | Synthetic sample WhatsApp scam screenshot with mismatched UPI QR fixture |
| `eval_cases.json` | 24 synthetic labelled test cases covering scam, borderline, legit, and tricky edge cases |
| `eval_results.md` | Generated evaluation report with real accuracy and confusion matrix from `python holdline.py --eval` |
| `test_holdline.py` | Automated unit, CLI, PDF, Score Math, Safety-Net, Campus Shield, and adversarial regression tests (`unittest`, 32 test methods) |
| `outputs/` | Folder where every analyzed report is saved as a `.txt` file |
| `README.md` | Simple guide, commands, file list, and honest limits |
| `DEMO_SCRIPT.md` | 30-second & 2-minute beginner presentation scripts + 5 judge Q&As |
| `HOLDLINE_AgentVerse2026.pptx` | Formal white-background 12-slide presentation deck for AgentVerse 2026 (`#FFFFFF` + `#DC2626` accent) |

---

## Synthetic Evaluation & Adversarial Benchmarks

- **24-Case Synthetic Evaluation (`eval_cases.json` -> `eval_results.md`)**: **24 / 24 (100.00%)** across synthetic scam (`8`), borderline (`8`), and legit (`8`) offers, verified in both Python (`holdline.py`) and JS (`index.html`).
- **Automated Regression Suite (`test_holdline.py`)**: **32 / 32 passing test methods** covering 5 adversarial break rounds (`49+46+51+58+56 = 260` synthetic cases), Safety-Net v1 Round 1 & Break Round 2 (`nudge 1.5k`, `escrow handle`, `authenticator`, Freshworks Rs 1L guard), Campus Shield Fingerprint Memory & Skeptic Check, Top-3 QR Mismatch + HOLD + Verify-by-Email, local PDF parsing & inconsistencies, and strict recomputable Score Math. All metrics are **synthetic test results**, with zero fabricated real-world claims.

---

## Honest Limits (Please Read)

- **Rule-based, not a guarantee**: HOLDLINE uses transparent rule-first checks, not magic or live company databases. It cannot look up private company records offline.
- **Scammers evolve**: A clever scammer might buy a clean-looking domain, avoid obvious urgency words, or skip asking for a fee in the first message and ask later on a phone call.
- **Genuine startups can look borderline**: Early-stage startups sometimes message from `@gmail.com` or lack a full street address while remote. That is why HOLDLINE marks them `VERIFY FIRST` instead of blindly calling them `DO NOT PAY` or `LOOKS SAFE`.
- **Always verify offline with humans**: Check the company's real website via your own search, confirm with your **college Training & Placement Cell**, and remember the AICTE rule—**never pay money for an internship or share an OTP**.
