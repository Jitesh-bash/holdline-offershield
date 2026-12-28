#!/usr/bin/env python3
"""Rebuild HOLDLINE_AgentVerse2026.pptx from scratch on ONE strict layout grid.

Specs:
- 12 slides, 16:9 (13.333 x 7.500 in), white formal business theme, one crimson accent.
- Identical margins (0.600 in left/right) across all slides.
- Identical title position/size (x=0.600, y=0.450, 34 pt) and accent rule (y=1.180) on slides 2-12.
- Identical footer (y=6.920 divider, y=7.000 text, 12 pt) on all 12 slides.
- Large readable text: titles 34 pt, body >= 18 pt, labels/captions/table cells >= 12 pt.
- Single font family: Segoe UI.
- Real speaker notes (3-5 lines) on all 12 slides.
- Programmatic bounds/alignment/font/notes verification.
- Renders fresh PNG previews: outputs/ppt_preview/slide-01.png..slide-12.png + contact_sheet.png.
"""
from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

BASE_DIR = Path(__file__).resolve().parent
OUT_PPTX = BASE_DIR / "HOLDLINE_AgentVerse2026.pptx"
PREVIEW_DIR = BASE_DIR / "outputs" / "ppt_preview"
CONTACT_SHEET = PREVIEW_DIR / "contact_sheet.png"

# ── Strict Single Layout Grid (16:9) ─────────────────────────────────────────
SLIDE_W = 13.333
SLIDE_H = 7.500
MX = 0.600                       # Identical left & right margin
CW = SLIDE_W - 2 * MX            # 12.133 in exact content width
TITLE_X = MX
TITLE_Y = 0.450
TITLE_H = 0.660
RULE_Y = 1.180
RULE_H = 0.032
RULE_ACCENT_W = 1.600
Y_TOP = 1.540                    # Content zone top (Slides 2-12)
Y_BOT = 6.660                    # Content zone bottom (Slides 2-12)
CH = Y_BOT - Y_TOP               # 5.120 in exact content height
FOOTER_RULE_Y = 6.900
FOOTER_Y = 6.980
FOOTER_H = 0.340
TOTAL_SLIDES = 12

FONT = "Segoe UI"

# Restrained white formal palette — one crimson accent
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x0F, 0x17, 0x2A)       # Near-black text
BODY = RGBColor(0x33, 0x41, 0x55)      # Dark slate body
MUTED = RGBColor(0x64, 0x74, 0x8B)     # Captions / labels
ACCENT = RGBColor(0xB9, 0x1C, 0x1C)    # One primary crimson accent
ACCENT_BG = RGBColor(0xFE, 0xF2, 0xF2)
ACCENT_BD = RGBColor(0xFE, 0xCA, 0xCA)
SURFACE = RGBColor(0xF8, 0xFA, 0xFC)
BORDER = RGBColor(0xE2, 0xE8, 0xF0)
PASS_FG = RGBColor(0x16, 0x65, 0x34)   # Used strictly for PASS / SAFE badges
PASS_BG = RGBColor(0xF0, 0xFD, 0xF4)
PASS_BD = RGBColor(0xBB, 0xF7, 0xD0)


def cols(n: int, gap: float) -> list[tuple[float, float]]:
    w = (CW - gap * (n - 1)) / n
    return [(MX + i * (w + gap), w) for i in range(n)]


def set_bg(slide, color: RGBColor = WHITE) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def rect(
    slide, x: float, y: float, w: float, h: float,
    fill_color: RGBColor | None = None,
    border_color: RGBColor | None = None,
    border_pt: float = 1.0,
    rounded: bool = False,
):
    stype = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(stype, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        sh.adjustments[0] = 0.04
    if fill_color is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill_color
    if border_color is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = border_color
        sh.line.width = Pt(border_pt)
    return sh


def txt(
    slide, x: float, y: float, w: float, h: float,
    text: str,
    size: int = 18,
    color: RGBColor = INK,
    bold: bool = False,
    italic: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.18,
    para_gap_pt: float = 8.0,
):
    """Add textbox using EXACT Pt line spacing (spcPts) so PowerPoint,
    Google Slides, and LibreOffice never inflate Segoe UI by 1.34x * line_spacing.
    Double newlines ('\\n\\n') become controlled space_after gaps instead of
    full-height blank lines.
    """
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.0)
    tf.margin_right = Inches(0.0)
    tf.margin_top = Inches(0.0)
    tf.margin_bottom = Inches(0.0)

    # Split into paragraphs separated by '\n\n', keeping single '\n' lines tight
    blocks = [b for b in text.split("\n\n")]
    p_idx = 0
    for bi, block in enumerate(blocks):
        lines = block.split("\n")
        for li, line in enumerate(lines):
            p = tf.paragraphs[0] if p_idx == 0 else tf.add_paragraph()
            p_idx += 1
            p.alignment = align
            # Exact spcPts prevents PowerPoint's 1.34x Segoe UI natural line box blow-up
            p.line_spacing = Pt(round(size * line_spacing, 1))
            p.space_before = Pt(0)
            is_last_line_of_block = (li == len(lines) - 1)
            is_last_block = (bi == len(blocks) - 1)
            p.space_after = Pt(para_gap_pt if (is_last_line_of_block and not is_last_block) else 0)
            r = p.add_run()
            r.text = line
            r.font.name = FONT
            r.font.size = Pt(size)
            r.font.color.rgb = color
            r.font.bold = bold
            r.font.italic = italic
    return tb


def pill(
    slide, x: float, y: float, w: float, h: float,
    label: str, fg: RGBColor, bg: RGBColor, bd: RGBColor, size: int = 12,
):
    rect(slide, x, y, w, h, fill_color=bg, border_color=bd, border_pt=1.0, rounded=True)
    txt(slide, x + 0.04, y, w - 0.08, h, label, size=size, color=fg, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0)


def footer(slide, slide_num: int) -> None:
    rect(slide, MX, FOOTER_RULE_Y, CW, 0.015, fill_color=BORDER)
    txt(slide, MX, FOOTER_Y, 8.000, FOOTER_H, "HOLDLINE · AgentVerse 2026", size=12, color=MUTED, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0)
    txt(slide, MX + CW - 2.000, FOOTER_Y, 2.000, FOOTER_H, f"{slide_num} / {TOTAL_SLIDES}", size=12, color=MUTED, bold=True, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0)


def chrome(slide, slide_num: int, title: str) -> None:
    set_bg(slide, WHITE)
    # Identical top-left/full title on Slides 2-12
    txt(slide, TITLE_X, TITLE_Y, CW, TITLE_H, title, size=34, color=INK, bold=True, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0)
    # Identical thin accent rule under title
    rect(slide, MX, RULE_Y, CW, RULE_H, fill_color=BORDER)
    rect(slide, MX, RULE_Y, RULE_ACCENT_W, RULE_H, fill_color=ACCENT)
    footer(slide, slide_num)


def notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


def add_table(
    slide, x: float, y: float, w: float, h: float,
    headers: list[str], rows: list[list[str]],
    col_widths: list[float],
    aligns: list[PP_ALIGN],
    header_pt: int = 14,
    cell_pt: int = 14,
):
    assert abs(sum(col_widths) - w) < 0.02, f"sum({col_widths}) != {w}"
    tshape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = tshape.table
    for ci, cw in enumerate(col_widths):
        tbl.columns[ci].width = Inches(cw)
    rh = h / (len(rows) + 1)
    for ri in range(len(rows) + 1):
        tbl.rows[ri].height = Inches(rh)

    for ci, htxt in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = INK
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.14)
        cell.margin_right = Inches(0.14)
        cell.margin_top = Inches(0.05)
        cell.margin_bottom = Inches(0.05)
        p = cell.text_frame.paragraphs[0]
        p.alignment = aligns[ci]
        r = p.add_run()
        r.text = htxt
        r.font.name = FONT
        r.font.size = Pt(header_pt)
        r.font.bold = True
        r.font.color.rgb = WHITE

    for ri, row in enumerate(rows):
        bg = WHITE if ri % 2 == 0 else SURFACE
        for ci, val in enumerate(row):
            cell = tbl.cell(ri + 1, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.14)
            cell.margin_right = Inches(0.14)
            cell.margin_top = Inches(0.05)
            cell.margin_bottom = Inches(0.05)
            p = cell.text_frame.paragraphs[0]
            p.alignment = aligns[ci]
            r = p.add_run()
            r.text = val
            r.font.name = FONT
            r.font.size = Pt(cell_pt)
            if val in ("FLAG", "DO NOT PAY") or (val.startswith("+") and val != "+0"):
                r.font.bold = True
                r.font.color.rgb = ACCENT
            elif val in ("PASS", "LOOKS SAFE", "VERIFIED"):
                r.font.bold = True
                r.font.color.rgb = PASS_FG
            else:
                r.font.color.rgb = INK if ci == 0 else BODY
    return tshape


def build_deck() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]

    # ── SLIDE 1: TITLE ───────────────────────────────────────────────────────
    s = prs.slides.add_slide(blank)
    set_bg(s, WHITE)
    rect(s, MX, 1.050, RULE_ACCENT_W, 0.060, fill_color=ACCENT)
    txt(s, MX, 1.320, CW, 0.360, "AGENTVERSE 2026  ·  EDUCATION DOMAIN", size=14, color=ACCENT, bold=True, line_spacing=1.0)
    txt(s, MX, 1.880, CW, 1.380, "HOLDLINE", size=76, color=INK, bold=True, line_spacing=1.05)
    txt(s, MX, 3.280, CW, 0.720, "Hold the line. Do not pay for a job.", size=32, color=ACCENT, bold=True, line_spacing=1.08)
    txt(
        s, MX, 4.180, 11.400, 0.960,
        "Autonomous internship and placement-offer verification agent for students.\n"
        "Rule-first checks, quoted evidence, and live free-source verification.",
        size=20, color=BODY, line_spacing=1.22,
    )
    c1 = cols(3, 0.300)
    meta = [
        ("LIVE APP", "Render free tier web service\nSingle Python backend + UI"),
        ("RULE-FIRST", "9 checks + safety net\nExact quotes & score math"),
        ("PRIVACY-FIRST", "Zero paid APIs or keys\nSHA-256 hashes only"),
    ]
    for i, ((x, w), (k, v)) in enumerate(zip(c1, meta)):
        rect(s, x, 5.400, w, 1.280, fill_color=SURFACE, border_color=BORDER, border_pt=1.0, rounded=True)
        rect(s, x, 5.400, w, 0.060, fill_color=ACCENT if i == 0 else INK)
        txt(s, x + 0.240, 5.620, w - 0.480, 0.280, k, size=12, color=ACCENT if i == 0 else INK, bold=True, line_spacing=1.05)
        txt(s, x + 0.240, 5.960, w - 0.480, 0.580, v, size=14, color=BODY, line_spacing=1.22)
    footer(s, 1)
    notes(
        s,
        "Welcome judges. This is HOLDLINE, built for AgentVerse 2026 in the Education domain.\n"
        "Our goal is simple: help students verify internship and placement offers before paying money or sharing OTPs.\n"
        "Every check quotes exact evidence from the message and shows transparent point-by-point scoring.\n"
        "It runs with zero paid APIs and keeps student text private."
    )

    # ── SLIDE 2: THE PROBLEM ─────────────────────────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 2, "The Problem: Fake Offers Target Students")
    (lx, lw), (rx, rw) = cols(2, 0.380)
    # Left card
    rect(s, lx, Y_TOP, lw, CH, fill_color=ACCENT_BG, border_color=ACCENT_BD, border_pt=1.5, rounded=True)
    pill(s, lx + 0.300, Y_TOP + 0.280, 2.900, 0.380, "SYNTHETIC SCAM EXAMPLE", ACCENT, WHITE, ACCENT_BD, size=12)
    txt(
        s, lx + 0.300, Y_TOP + 0.900, lw - 0.600, CH - 1.160,
        "From: hr@infosys-careers-hub.xyz\n"
        "Subject: Direct Internship Selection\n\n"
        "Selected with zero interview.\n"
        "Stipend: Rs. 85,000 / month.\n\n"
        "Pay Rs. 1,499 refundable deposit\n"
        "via UPI within 2 hours.\n\n"
        "Send Aadhaar, bank details, and OTP\n"
        "on WhatsApp immediately.",
        size=18, color=INK, line_spacing=1.24, para_gap_pt=14.0,
    )
    # Right column: 3 equal cards + bottom rule bar
    cards_2 = [
        ("Borrowed Brand Trust", "Lookalike domains and vague MNC promises make fake offers look official."),
        ("Disguised Fee Pressure", "Fees hide as deposits, processing amounts, or short deadlines with reminders."),
        ("Off-Email Isolation", "WhatsApp chats and forms.gle links hide who owns the form."),
    ]
    ch2 = 1.320
    g2 = 0.220
    for i, (h2, b2) in enumerate(cards_2):
        y2 = Y_TOP + i * (ch2 + g2)
        rect(s, rx, y2, rw, ch2, fill_color=SURFACE, border_color=BORDER, border_pt=1.0, rounded=True)
        rect(s, rx, y2, 0.080, ch2, fill_color=ACCENT)
        txt(s, rx + 0.280, y2 + 0.160, rw - 0.500, 0.380, h2, size=19, color=INK, bold=True, line_spacing=1.08)
        txt(s, rx + 0.280, y2 + 0.560, rw - 0.500, 0.640, b2, size=15, color=BODY, line_spacing=1.20)
    bar2_h = 0.720
    rect(s, rx, Y_BOT - bar2_h, rw, bar2_h, fill_color=INK, rounded=True)
    txt(
        s, rx + 0.240, Y_BOT - bar2_h, rw - 0.480, bar2_h,
        "AICTE Rule: Zero fee for internships.",
        size=18, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0,
    )
    notes(
        s,
        "Students lose money and personal data every placement season to fake internship messages.\n"
        "On the left is a clearly labelled synthetic example mimicking a famous brand with urgency and a UPI fee.\n"
        "Scammers rely on brand trust, disguised fees, and shortened links or WhatsApp chats to rush students.\n"
        "Under AICTE rules, legitimate internships must never charge students any fee."
    )

    # ── SLIDE 3: WHAT HOLDLINE DOES ──────────────────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 3, "What HOLDLINE Does")
    c3 = cols(3, 0.320)
    top_h3 = 3.260
    steps3 = [
        ("01", "Paste & Extract", "Email, WhatsApp, QR payloads, and digital PDFs.\n\nExtracts sender, company, fee, stipend, and links."),
        ("02", "Verify & Score", "9 OfferShield rules, safety net, and live web checks.\n\nQuotes exact text for every point."),
        ("03", "Pause & Act", "10-min HOLD timer breaks countdown panic.\n\nDrafts placement alerts, HR emails, and 1930 text."),
    ]
    for i, ((x, w), (num, h3, b3)) in enumerate(zip(c3, steps3)):
        rect(s, x, Y_TOP, w, top_h3, fill_color=ACCENT_BG if i == 2 else SURFACE, border_color=ACCENT if i == 2 else BORDER, border_pt=1.5 if i == 2 else 1.0, rounded=True)
        rect(s, x, Y_TOP, w, 0.070, fill_color=ACCENT if i == 2 else INK)
        txt(s, x + 0.280, Y_TOP + 0.200, 1.000, 0.440, num, size=22, color=ACCENT, bold=True, line_spacing=1.05)
        txt(s, x + 0.280, Y_TOP + 0.660, w - 0.560, 0.440, h3, size=22, color=INK, bold=True, line_spacing=1.08)
        rect(s, x + 0.280, Y_TOP + 1.160, w - 0.560, 0.015, fill_color=ACCENT_BD if i == 2 else BORDER)
        txt(s, x + 0.280, Y_TOP + 1.340, w - 0.560, 1.720, b3, size=18, color=BODY, line_spacing=1.22, para_gap_pt=12.0)
    # Bottom promise strip
    bot_y3 = Y_TOP + top_h3 + 0.300
    bot_h3 = Y_BOT - bot_y3  # 1.560
    rect(s, MX, bot_y3, CW, bot_h3, fill_color=SURFACE, border_color=BORDER, border_pt=1.0, rounded=True)
    b3_cols = cols(2, 0.380)
    b3_items = [
        ("Campus Shield Hash Memory", "SHA-256 hashes only — zero raw student PII.\nRepeat scammers caught even with new wording."),
        ("One Consistent Verdict Everywhere", "Headline, score, evidence table, and math\nalways agree on screen."),
    ]
    for i, ((bx, bw), (bt, bd)) in enumerate(zip(b3_cols, b3_items)):
        ix = bx + 0.280 if i == 0 else bx + 0.080
        iw = bw - 0.360
        rect(s, ix, bot_y3 + 0.280, 0.080, 1.000, fill_color=ACCENT if i == 0 else INK)
        txt(s, ix + 0.260, bot_y3 + 0.240, iw - 0.280, 0.400, bt, size=19, color=INK, bold=True, line_spacing=1.08)
        txt(s, ix + 0.260, bot_y3 + 0.680, iw - 0.280, 0.700, bd, size=15, color=BODY, line_spacing=1.22)
    notes(
        s,
        "HOLDLINE guides a student from raw message to safe action in three steps.\n"
        "First it extracts the real sender, company claim, links, fees, and deadlines.\n"
        "Next it runs transparent rule-first checks and optional live verification, quoting exact evidence.\n"
        "Finally, on danger verdicts it opens a 10-minute HOLD screen with ready-to-copy alert drafts."
    )

    # ── SLIDE 4: HOW SCORING WORKS ───────────────────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 4, "How Scoring Works (Point-by-Point Math)")
    add_table(
        s, MX, Y_TOP, CW, 4.100,
        ["Check", "What Triggers Points", "Weight"],
        [
            ["1. Fee Asked (AICTE Rule)", "Deposits, processing fees, Hinglish/Tanglish pay asks", "+45"],
            ["2. Free-Mail / Student Sender", "Gmail/Yahoo or student roll-number email (not official HR)", "+20"],
            ["3. Lookalike / Short Link", "Odd TLDs, spoofed brands, bit.ly, or forms.gle links", "+30"],
            ["4. Urgency & Reminders", "Countdown timers, forfeiture threats, repeated reminders", "+20"],
            ["5. Unrealistic Stipend", "Inflated fresher intern pay designed to rush acceptance", "+20"],
            ["6. Missing Address / Website", "No physical office address and no official site URL", "+15"],
            ["7. WhatsApp / Telegram Only", "Hiring isolated to chat apps with no email trail", "+18"],
            ["8. OTP / Code / KYC / Remote", "Any-verb code sharing, Aadhaar, screen-share, or APK", "+45"],
            ["9. No Interview / Test", "Instant selection with zero assessment or round", "+25"],
        ],
        [3.600, 6.833, 1.700],
        [PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.RIGHT],
        header_pt=14, cell_pt=14,
    )
    band_h4 = 0.780
    rect(s, MX, Y_BOT - band_h4, CW, band_h4, fill_color=ACCENT_BG, border_color=ACCENT, border_pt=1.5, rounded=True)
    txt(
        s, MX + 0.280, Y_BOT - band_h4, CW - 0.560, band_h4,
        "Scale: 0 = Looks Safe  ·  20–49 = Verify First  ·  50–100 = Do Not Pay  (capped at 100)",
        size=18, color=INK, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0,
    )
    notes(
        s,
        "Every score in HOLDLINE can be recomputed by hand from the evidence table.\n"
        "Zero means all checks passed with an official-looking domain; higher numbers mean more red flags.\n"
        "Any fee demand or OTP-sharing request escalates to at least 65 out of 100 (DO NOT PAY).\n"
        "Unnamed MNC or dual-certification claims add a +15 caution row when no MNC domain is present."
    )

    # ── SLIDE 5: CROSS-VERIFY EVIDENCE (13.6s) ───────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 5, "Live Cross-Verify Evidence (13.6s)")
    # Left KPI panel + Right source table
    left_w5 = 3.550
    gap5 = 0.340
    right_x5 = MX + left_w5 + gap5
    right_w5 = CW - left_w5 - gap5  # 8.243

    rect(s, MX, Y_TOP, left_w5, CH, fill_color=SURFACE, border_color=BORDER, border_pt=1.0, rounded=True)
    rect(s, MX, Y_TOP, left_w5, 0.070, fill_color=ACCENT)
    txt(s, MX + 0.280, Y_TOP + 0.260, left_w5 - 0.560, 0.280, "COMPLETED IN", size=12, color=ACCENT, bold=True, line_spacing=1.05)
    txt(s, MX + 0.280, Y_TOP + 0.580, left_w5 - 0.560, 0.980, "13.6 s", size=50, color=INK, bold=True, line_spacing=1.05)
    rect(s, MX + 0.280, Y_TOP + 1.660, left_w5 - 0.560, 0.015, fill_color=BORDER)
    txt(
        s, MX + 0.280, Y_TOP + 1.880, left_w5 - 0.560, 2.980,
        "Parallel worker pool.\n"
        "Free checks run\n"
        "at the same time.\n\n"
        "20s hard deadline.\n"
        "Never hangs past 30s.\n\n"
        "10-min TTL cache.\n"
        "Errors stay UNVERIFIED.",
        size=18, color=BODY, line_spacing=1.20, para_gap_pt=14.0,
    )

    add_table(
        s, right_x5, Y_TOP, right_w5, CH,
        ["Free Public Source", "What It Checks", "Honest State"],
        [
            ["Google Public DNS (DoH)", "Active MX & A mail records", "VERIFIED / NXDOMAIN"],
            ["Public RDAP (rdap.org)", "Domain registration date & age", "VERIFIED / 404"],
            ["Wikipedia / Wikidata", "Public entity & official site", "VERIFIED / NOT FOUND"],
            ["Bing / News RSS Search", "Role snippets & fee complaints", "VERIFIED / NOT FOUND"],
            ["Official /careers HTML", "Page snippet & zero-fee policy", "VERIFIED / UNVERIFIED"],
        ],
        [2.750, 3.050, 2.443],
        [PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT],
        header_pt=14, cell_pt=14,
    )
    notes(
        s,
        "HOLDLINE's Python backend runs live free-source verification in parallel — no paid API keys required.\n"
        "In our live run, backend cross-verification completed in 13.6 seconds, with a 20-second hard deadline.\n"
        "If any public source times out, rate-limits, or shows a CAPTCHA, it is honestly marked UNVERIFIED.\n"
        "Remember: these checks show whether a company exists publicly — they do not prove who sent an email."
    )

    # ── SLIDE 6: LAUNCHED GLOBAL CASE (85/100) ───────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 6, "Real-World Case: Launched Global (85 / 100)")
    # Top verdict strip
    vh6 = 1.040
    rect(s, MX, Y_TOP, CW, vh6, fill_color=ACCENT_BG, border_color=ACCENT, border_pt=1.5, rounded=True)
    pill(s, MX + 0.280, Y_TOP + 0.300, 2.050, 0.440, "DO NOT PAY", WHITE, ACCENT, ACCENT, size=14)
    txt(s, MX + 2.540, Y_TOP + 0.100, 7.000, 0.460, "Launched Global (NASSCOM claim)", size=22, color=INK, bold=True, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.05)
    txt(s, MX + 2.540, Y_TOP + 0.580, 7.000, 0.340, "From: 2026cs1457@svce.ac.in  ·  forms.gle/6G2TEACHuSfSo5XF7", size=14, color=BODY, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.05)
    txt(s, MX + CW - 2.380, Y_TOP, 2.100, vh6, "85 / 100", size=34, color=ACCENT, bold=True, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0)

    # Breakdown table
    add_table(
        s, MX, Y_TOP + vh6 + 0.280, CW, 2.760,
        ["Status", "Signal Flagged", "Exact Evidence From Message", "Points"],
        [
            ["FLAG", "Unofficial / Student Sender", "2026cs1457@svce.ac.in (student roll, not official HR)", "+20"],
            ["FLAG", "Shortened Form Link", "forms.gle/6G2TEACHuSfSo5XF7 (hides owner/target)", "+30"],
            ["FLAG", "Urgency & Reminders", "Registration Closes 28 Dec 12:30 · further reminder", "+20"],
            ["FLAG", "Unnamed MNC / Dual Cert", "Dual certification MNC (no MNC domain verified)", "+15"],
        ],
        [1.300, 3.300, 6.133, 1.400],
        [PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.RIGHT],
        header_pt=14, cell_pt=14,
    )

    # Formula bar aligned to Y_BOT
    fb_h6 = 0.760
    rect(s, MX, Y_BOT - fb_h6, CW, fb_h6, fill_color=INK, rounded=True)
    txt(
        s, MX + 0.300, Y_BOT - fb_h6, CW - 0.600, fb_h6,
        "Score Math:   +20  +  30  +  20  +  15   =   85 / 100    (Python & HTML JS Parity)",
        size=19, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0,
    )
    notes(
        s,
        "Here is a real-world message test: the Launched Global NASSCOM Academic Internship notice.\n"
        "Previously HOLDLINE only scored it VERIFY FIRST 30/100 and mislabelled the sender as Svce.\n"
        "Now it extracts Launched Global with the NASSCOM claim and scores 85/100 DO NOT PAY from four honest signals:\n"
        "student roll sender +20, forms.gle short link +30, deadline/reminder urgency +20, and unnamed MNC dual-cert claim +15."
    )

    # ── SLIDE 7: OFFICIAL-SENDER GUARD PASS ──────────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 7, "Precision Guard: Official College Sender PASS")
    (lx7, lw7), (rx7, rw7) = cols(2, 0.380)

    # Left: Flagged student roll
    rect(s, lx7, Y_TOP, lw7, CH, fill_color=ACCENT_BG, border_color=ACCENT_BD, border_pt=1.5, rounded=True)
    rect(s, lx7, Y_TOP, lw7, 0.070, fill_color=ACCENT)
    pill(s, lx7 + 0.300, Y_TOP + 0.300, 1.800, 0.380, "FLAG  (+20)", WHITE, ACCENT, ACCENT, size=12)
    txt(s, lx7 + 0.300, Y_TOP + 0.880, lw7 - 0.600, 0.520, "2026cs1457@svce.ac.in", size=24, color=INK, bold=True, line_spacing=1.08)
    rect(s, lx7 + 0.300, Y_TOP + 1.500, lw7 - 0.600, 0.015, fill_color=ACCENT_BD)
    txt(
        s, lx7 + 0.300, Y_TOP + 1.760, lw7 - 0.600, 3.060,
        "• Student roll-number pattern\n"
        "  (year + dept + roll digits).\n\n"
        "• Not an official Placement Cell\n"
        "  or corporate HR account.\n\n"
        "• Flags forwarded promos before\n"
        "  students share personal data.",
        size=18, color=BODY, line_spacing=1.24, para_gap_pt=16.0,
    )

    # Right: Official placement PASS
    rect(s, rx7, Y_TOP, rw7, CH, fill_color=PASS_BG, border_color=PASS_BD, border_pt=1.5, rounded=True)
    rect(s, rx7, Y_TOP, rw7, 0.070, fill_color=PASS_FG)
    pill(s, rx7 + 0.300, Y_TOP + 0.300, 1.800, 0.380, "PASS  (0)", WHITE, PASS_FG, PASS_FG, size=12)
    txt(s, rx7 + 0.300, Y_TOP + 0.880, rw7 - 0.600, 0.520, "placement@svce.ac.in", size=24, color=INK, bold=True, line_spacing=1.08)
    rect(s, rx7 + 0.300, Y_TOP + 1.500, rw7 - 0.600, 0.015, fill_color=PASS_BD)
    txt(
        s, rx7 + 0.300, Y_TOP + 1.760, rw7 - 0.600, 3.060,
        "• Role-based college address\n"
        "  on a verified .ac.in domain.\n\n"
        "• Check 2 stays PASS (0 pts)\n"
        "  with no fee or short link.\n\n"
        "• Avoids false alarms on real\n"
        "  Training & Placement notices.",
        size=18, color=BODY, line_spacing=1.24, para_gap_pt=16.0,
    )
    notes(
        s,
        "A good scam detector must avoid flooding students with false alarms.\n"
        "On the left, a student roll-number email like 2026cs1457@svce.ac.in is flagged +20 as unofficial.\n"
        "On the right, an official role-based address like placement@svce.ac.in stays PASS with zero penalty.\n"
        "That gives judges proof of precision, not just aggressive blocking."
    )

    # ── SLIDE 8: ARCHITECTURE ────────────────────────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 8, "System Architecture")
    a_cols = cols(3, 0.320)
    a_h = 3.400
    a_cards = [
        ("FRONTEND", "index.html", "Single offline-capable file.\n\nResponsive 360–1920px.\n\nDual-pane desktop scroll."),
        ("BACKEND", "holdline.py --serve", "Python stdlib HTTP server.\n\nZero pip packages.\n\nParallel DNS, RDAP & RSS."),
        ("MEMORY & PRIVACY", "SHA-256 Only", "Hashed UPI & domain only.\n\nZero raw student PII saved.\n\nSession storage fallback."),
    ]
    for i, ((ax, aw), (ak, at, ab)) in enumerate(zip(a_cols, a_cards)):
        rect(s, ax, Y_TOP, aw, a_h, fill_color=SURFACE, border_color=BORDER, border_pt=1.0, rounded=True)
        rect(s, ax, Y_TOP, aw, 0.070, fill_color=ACCENT if i == 1 else INK)
        txt(s, ax + 0.280, Y_TOP + 0.220, aw - 0.560, 0.260, ak, size=12, color=ACCENT if i == 1 else MUTED, bold=True, line_spacing=1.05)
        txt(s, ax + 0.280, Y_TOP + 0.540, aw - 0.560, 0.480, at, size=22, color=INK, bold=True, line_spacing=1.08)
        rect(s, ax + 0.280, Y_TOP + 1.080, aw - 0.560, 0.015, fill_color=BORDER)
        txt(s, ax + 0.280, Y_TOP + 1.260, aw - 0.560, 1.980, ab, size=18, color=BODY, line_spacing=1.20, para_gap_pt=10.0)
    # Deployment bar aligned to Y_BOT
    db_y = Y_TOP + a_h + 0.280
    db_h = Y_BOT - db_y  # 1.440
    rect(s, MX, db_y, CW, db_h, fill_color=INK, rounded=True)
    txt(
        s, MX + 0.400, db_y + 0.240, CW - 0.800, 0.340,
        "SINGLE-SERVICE FREE DEPLOYMENT  (RENDER BLUEPRINT: render.yaml)",
        size=13, color=WHITE, bold=True, align=PP_ALIGN.CENTER, line_spacing=1.05,
    )
    txt(
        s, MX + 0.400, db_y + 0.640, CW - 0.800, 0.680,
        "Binds 0.0.0.0:$PORT  ·  Health check: /api/health  ·  API: /api/cross-verify\n"
        "Zero paid APIs  ·  Zero API keys  ·  Works standalone offline via file://",
        size=16, color=RGBColor(0xE2, 0xE8, 0xF0), align=PP_ALIGN.CENTER, line_spacing=1.24,
    )
    notes(
        s,
        "HOLDLINE is intentionally simple and cheap to run — one Python stdlib server serves both UI and API.\n"
        "There are no external pip packages, no API keys, and no cloud database storing student text.\n"
        "Campus Shield keeps only one-way SHA-256 hashes, with safe in-memory fallback if storage is blocked.\n"
        "The same repo runs offline from disk or deployed on Render's free tier."
    )

    # ── SLIDE 9: TEST RESULTS ────────────────────────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 9, "Test Results (42 / 42 + Synthetic 24 / 24)")
    k9 = cols(4, 0.260)
    kh9 = 1.720
    kpis9 = [
        ("42 / 42", "UNIT TESTS PASSING", "Rules, parity & SVCE.\nLaunched Global & mocks."),
        ("24 / 24", "SYNTHETIC EVAL", "8 scam · 8 border · 8 legit.\nLabelled synthetic only."),
        ("13.6 s", "LIVE CROSS-VERIFY", "Parallel public sources.\n20s hard deadline."),
        ("0", "HORIZONTAL OVERFLOW", "Verified at 360–1920px\nin Microsoft Edge."),
    ]
    for i, ((kx, kw), (kv, kl, ks)) in enumerate(zip(k9, kpis9)):
        rect(s, kx, Y_TOP, kw, kh9, fill_color=SURFACE, border_color=BORDER, border_pt=1.0, rounded=True)
        rect(s, kx, Y_TOP, kw, 0.065, fill_color=ACCENT if i == 0 else INK)
        txt(s, kx + 0.220, Y_TOP + 0.200, kw - 0.440, 0.660, kv, size=34, color=ACCENT if i == 0 else INK, bold=True, line_spacing=1.05)
        txt(s, kx + 0.220, Y_TOP + 0.900, kw - 0.440, 0.260, kl, size=12, color=INK, bold=True, line_spacing=1.05)
        txt(s, kx + 0.220, Y_TOP + 1.180, kw - 0.440, 0.460, ks, size=12, color=MUTED, line_spacing=1.20)

    ty9 = Y_TOP + kh9 + 0.320
    th9 = Y_BOT - ty9  # 3.080
    txt(s, MX, ty9, CW, 0.380, "Synthetic Evaluation Confusion Matrix (eval_cases.json — NOT real-world field proof)", size=16, color=INK, bold=True, line_spacing=1.08)
    add_table(
        s, MX, ty9 + 0.460, CW, th9 - 0.460,
        ["Expected \\ Predicted", "DO NOT PAY", "VERIFY FIRST", "LOOKS SAFE"],
        [
            ["DO NOT PAY (8 synthetic)", "8", "0", "0"],
            ["VERIFY FIRST (8 synthetic)", "0", "8", "0"],
            ["LOOKS SAFE (8 synthetic)", "0", "0", "8"],
        ],
        [4.033, 2.700, 2.700, 2.700],
        [PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER],
        header_pt=15, cell_pt=16,
    )
    notes(
        s,
        "Every number on this slide comes from real automated runs in this workspace.\n"
        "All 42 unit tests pass, including Python-to-JavaScript parity, mocked backend errors, and Edge storage safety.\n"
        "The 24-case evaluation matrix is strictly synthetic — 8 scam, 8 borderline, and 8 legit cases.\n"
        "It confirms our rules behave consistently, NOT that we claim 100 percent real-world accuracy."
    )

    # ── SLIDE 10: HONEST LIMITS ──────────────────────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 10, "Honest Limits")
    l10_cols = cols(3, 0.320)
    lim_h = 3.600
    limits = [
        ("01", "Synthetic Cases ≠\nReal-World Proof", "24/24 eval is synthetic.\n\nNew or spoken scams can slip past rules."),
        ("02", "Free Render Tier\nCan Sleep", "Free instances sleep when idle.\n\nFirst load can take seconds to wake up."),
        ("03", "Checks Do Not Prove\nSender Identity", "DNS, RDAP & search confirm a company exists.\n\nNever proves who sent a message."),
    ]
    for i, ((lx, lw), (ln, lt, lb)) in enumerate(zip(l10_cols, limits)):
        rect(s, lx, Y_TOP, lw, lim_h, fill_color=ACCENT_BG, border_color=ACCENT_BD, border_pt=1.2, rounded=True)
        rect(s, lx, Y_TOP, lw, 0.070, fill_color=ACCENT)
        txt(s, lx + 0.280, Y_TOP + 0.220, 1.000, 0.440, ln, size=22, color=ACCENT, bold=True, line_spacing=1.05)
        txt(s, lx + 0.280, Y_TOP + 0.680, lw - 0.560, 0.840, lt, size=20, color=INK, bold=True, line_spacing=1.18)
        rect(s, lx + 0.280, Y_TOP + 1.560, lw - 0.560, 0.015, fill_color=ACCENT_BD)
        txt(s, lx + 0.280, Y_TOP + 1.760, lw - 0.560, 1.620, lb, size=18, color=BODY, line_spacing=1.22, para_gap_pt=14.0)
    # Bottom disclaimer bar
    d10_y = Y_TOP + lim_h + 0.300
    d10_h = Y_BOT - d10_y  # 1.220
    rect(s, MX, d10_y, CW, d10_h, fill_color=SURFACE, border_color=BORDER, border_pt=1.0, rounded=True)
    txt(
        s, MX + 0.360, d10_y, CW - 0.720, d10_h,
        "Public web sources may return 403 / 429 / CAPTCHA; offline OCR is not bundled.\n"
        "HOLDLINE is a student safety aid — always confirm offers with your Placement Cell.",
        size=17, color=INK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.24,
    )
    notes(
        s,
        "We want to be completely transparent with judges about what HOLDLINE cannot guarantee.\n"
        "First, our 24/24 evaluation is synthetic and is not proof of real-world field accuracy.\n"
        "Second, the free Render hosting tier sleeps when idle, so the first visit can be slow.\n"
        "Third, public web checks do not prove who actually sent an email — always verify with your Placement Cell."
    )

    # ── SLIDE 11: TRY IT ─────────────────────────────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 11, "Try It Live")
    (lx11, lw11), (rx11, rw11) = cols(2, 0.380)
    card_h11 = 3.240

    # Live URL Card
    rect(s, lx11, Y_TOP + 0.160, lw11, card_h11, fill_color=ACCENT_BG, border_color=ACCENT, border_pt=1.5, rounded=True)
    pill(s, lx11 + 0.320, Y_TOP + 0.480, 1.900, 0.380, "LIVE WEB APP", WHITE, ACCENT, ACCENT, size=12)
    txt(s, lx11 + 0.320, Y_TOP + 1.060, lw11 - 0.640, 0.520, "HOLDLINE on Render", size=24, color=INK, bold=True, line_spacing=1.08)
    txt(
        s, lx11 + 0.320, Y_TOP + 1.660, lw11 - 0.640, 0.900,
        "https://holdline-offershield.onrender.com",
        size=18, color=ACCENT, bold=True, line_spacing=1.24,
    )
    txt(s, lx11 + 0.320, Y_TOP + 2.660, lw11 - 0.640, 0.400, "Free tier — allow a few seconds on first wake.", size=14, color=MUTED, line_spacing=1.10)

    # GitHub URL Card
    rect(s, rx11, Y_TOP + 0.160, rw11, card_h11, fill_color=SURFACE, border_color=BORDER, border_pt=1.5, rounded=True)
    pill(s, rx11 + 0.320, Y_TOP + 0.480, 1.900, 0.380, "SOURCE CODE", WHITE, INK, INK, size=12)
    txt(s, rx11 + 0.320, Y_TOP + 1.060, rw11 - 0.640, 0.520, "GitHub Repository", size=24, color=INK, bold=True, line_spacing=1.08)
    txt(
        s, rx11 + 0.320, Y_TOP + 1.660, rw11 - 0.640, 0.900,
        "https://github.com/Jitesh-bash/\nholdline-offershield",
        size=19, color=INK, bold=True, line_spacing=1.22,
    )
    txt(s, rx11 + 0.320, Y_TOP + 2.660, rw11 - 0.640, 0.400, "42 tests · render.yaml · demo PDF & screenshot.", size=14, color=MUTED, line_spacing=1.10)

    # Run locally bar aligned to Y_BOT
    rl_y = Y_TOP + 0.160 + card_h11 + 0.360
    rl_h = Y_BOT - rl_y  # 1.360
    rect(s, MX, rl_y, CW, rl_h, fill_color=INK, rounded=True)
    txt(s, MX + 0.320, rl_y + 0.240, CW - 0.640, 0.300, "RUN LOCALLY  (PYTHON STDLIB ONLY — ZERO PIP INSTALL)", size=12, color=RGBColor(0xCB, 0xD5, 0xE1), bold=True, align=PP_ALIGN.CENTER)
    txt(s, MX + 0.320, rl_y + 0.620, CW - 0.640, 0.480, "python holdline.py --serve      →      http://127.0.0.1:8765/", size=20, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0)
    notes(
        s,
        "Judges can test HOLDLINE right now using either the live Render link or the public GitHub repository.\n"
        "On the live link, note honestly that the free Render tier sleeps when idle, so the first open may take a moment.\n"
        "Anyone can also clone the repo and run python holdline.py --serve locally with zero pip installs.\n"
        "Both sample demo attachments — a scam PDF and WhatsApp screenshot — are included."
    )

    # ── SLIDE 12: CLOSING / NEXT STEPS ───────────────────────────────────────
    s = prs.slides.add_slide(blank)
    chrome(s, 12, "Closing & Next Steps")
    c12 = cols(3, 0.320)
    nh12 = 3.260
    next_items = [
        ("PHASE 1", "Campus Pilot", "Test with Placement Cells on real notices.\n\nMeasure real precision and false alarms."),
        ("PHASE 2", "Header Checks", "Verify SPF, DKIM & DMARC on raw email headers.\n\nStronger sender proof."),
        ("PHASE 3", "Offline OCR", "Bundle local OCR for screenshots & scanned PDFs.\n\nMore regional rules."),
    ]
    for i, ((nx, nw), (np, nt, nb)) in enumerate(zip(c12, next_items)):
        rect(s, nx, Y_TOP, nw, nh12, fill_color=SURFACE, border_color=BORDER, border_pt=1.0, rounded=True)
        rect(s, nx, Y_TOP, nw, 0.070, fill_color=ACCENT if i == 0 else INK)
        txt(s, nx + 0.280, Y_TOP + 0.220, nw - 0.560, 0.260, np, size=12, color=ACCENT if i == 0 else MUTED, bold=True, line_spacing=1.05)
        txt(s, nx + 0.280, Y_TOP + 0.540, nw - 0.560, 0.480, nt, size=22, color=INK, bold=True, line_spacing=1.08)
        rect(s, nx + 0.280, Y_TOP + 1.080, nw - 0.560, 0.015, fill_color=BORDER)
        txt(s, nx + 0.280, Y_TOP + 1.300, nw - 0.560, 1.720, nb, size=18, color=BODY, line_spacing=1.22, para_gap_pt=14.0)
    # Closing banner aligned to Y_BOT
    cb_y = Y_TOP + nh12 + 0.320
    cb_h = Y_BOT - cb_y  # 1.540
    rect(s, MX, cb_y, CW, cb_h, fill_color=INK, rounded=True)
    txt(
        s, MX + 0.360, cb_y + 0.260, CW - 0.720, 0.580,
        "Hold the line. Do not pay for a job.",
        size=30, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.05,
    )
    txt(
        s, MX + 0.360, cb_y + 0.900, CW - 0.720, 0.360,
        "Thank you, judges.   ·   Jitesh-bash / holdline-offershield",
        size=16, color=RGBColor(0xCB, 0xD5, 0xE1), align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0,
    )
    notes(
        s,
        "Our next steps are grounded and practical: pilot with real Placement Cells, add email header authentication, "
        "and bundle offline OCR for screenshots.\n"
        "Until then, remember our honest limit: HOLDLINE is a decision aid, not a guarantee.\n"
        "Thank you for your time — hold the line, do not pay for a job."
    )

    prs.save(str(OUT_PPTX))
    return OUT_PPTX


# ── Programmatic Bounds, Alignment, Font-Size & Notes Audit ──────────────────
def verify_pptx(pptx_path: Path) -> None:
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) == TOTAL_SLIDES, f"Slide count {len(prs.slides)} != {TOTAL_SLIDES}"
    tamil_re = re.compile(r"[\u0B80-\u0BFF]")
    emu_in = 914400.0
    tol = 0.02

    ref_title = None
    ref_footer_l = None
    ref_footer_r = None
    min_font_seen = 999.0
    notes_ok = 0

    for idx, slide in enumerate(prs.slides, start=1):
        for sh in slide.shapes:
            x = sh.left / emu_in
            y = sh.top / emu_in
            r = (sh.left + sh.width) / emu_in
            b = (sh.top + sh.height) / emu_in
            assert x >= MX - tol, f"Slide {idx} shape crosses left margin: x={x:.3f}"
            assert r <= SLIDE_W - MX + tol, f"Slide {idx} shape crosses right margin: r={r:.3f}"
            assert y >= -tol and b <= SLIDE_H + tol, f"Slide {idx} shape out of vertical bounds: y={y:.3f}, b={b:.3f}"

            if sh.has_text_frame:
                txt_val = sh.text_frame.text.strip()
                assert not tamil_re.search(txt_val), f"Slide {idx} contains Tamil!"
                assert "lorem ipsum" not in txt_val.lower(), f"Slide {idx} contains lorem ipsum!"
                for p in sh.text_frame.paragraphs:
                    for run in p.runs:
                        if run.font.size is not None:
                            pt = run.font.size.pt
                            min_font_seen = min(min_font_seen, pt)
                            assert pt >= 12.0, f"Slide {idx} font {pt}pt < 12pt minimum: {run.text[:40]!r}"
                            assert run.font.name == FONT, f"Slide {idx} font family {run.font.name} != {FONT}"

                # Check identical title positions on slides 2-12
                if idx >= 2 and abs(y - TITLE_Y) < 0.01 and abs(x - TITLE_X) < 0.01:
                    sig = (round(x, 3), round(y, 3), round(sh.width / emu_in, 3), round(sh.height / emu_in, 3))
                    if ref_title is None:
                        ref_title = sig
                    assert sig == ref_title, f"Slide {idx} title mismatch: {sig} != {ref_title}"

                # Check identical footer positions on all 12 slides
                if abs(y - FOOTER_Y) < 0.01:
                    if txt_val.startswith("HOLDLINE"):
                        sig = (round(x, 3), round(y, 3), round(sh.width / emu_in, 3))
                        if ref_footer_l is None:
                            ref_footer_l = sig
                        assert sig == ref_footer_l, f"Slide {idx} left footer mismatch: {sig} != {ref_footer_l}"
                    elif txt_val.endswith(f"/ {TOTAL_SLIDES}"):
                        sig = (round(x, 3), round(y, 3), round(sh.width / emu_in, 3))
                        if ref_footer_r is None:
                            ref_footer_r = sig
                        assert sig == ref_footer_r, f"Slide {idx} right footer mismatch: {sig} != {ref_footer_r}"

            if sh.has_table:
                for row in sh.table.rows:
                    for cell in row.cells:
                        assert not tamil_re.search(cell.text), f"Slide {idx} table contains Tamil!"
                        for p in cell.text_frame.paragraphs:
                            for run in p.runs:
                                if run.font.size is not None:
                                    pt = run.font.size.pt
                                    min_font_seen = min(min_font_seen, pt)
                                    assert pt >= 12.0, f"Slide {idx} table font {pt}pt < 12pt: {run.text[:30]!r}"
                                    assert run.font.name == FONT, f"Slide {idx} table font {run.font.name} != {FONT}"

        nt = slide.notes_slide.notes_text_frame.text.strip()
        assert len(nt) >= 80, f"Slide {idx} notes too short ({len(nt)} chars)"
        assert not tamil_re.search(nt), f"Slide {idx} notes contain Tamil!"
        notes_ok += 1

    # Strict real-viewer overflow check (handles both exact Pt spcPts AND fallback 12% wider fonts)
    _probe = ImageDraw.Draw(Image.new("RGB", (64, 64)))
    overflow_errors: list[str] = []
    for idx, slide in enumerate(prs.slides, start=1):
        for sh in slide.shapes:
            if not sh.has_text_frame or not sh.text_frame.text.strip():
                continue
            w_in = sh.width / emu_in
            h_in = sh.height / emu_in
            tf = sh.text_frame
            # Leave 12% width safety margin for Google Slides / LibreOffice font substitution
            avail_w_px = w_in * 72.0 * 2.0 * 0.88
            tot_pt = 0.0
            for p in tf.paragraphs:
                run = p.runs[0] if p.runs else None
                pt = run.font.size.pt if (run and run.font.size) else 18.0
                f = _get_font(int(pt * 2), bold=bool(run and run.font.bold), italic=bool(run and run.font.italic))
                wrapped = _wrap(_probe, p.text, f, int(max(10, avail_w_px)))
                ls = p.line_spacing
                if hasattr(ls, "pt") and ls.pt is not None:
                    line_h = float(ls.pt)
                elif isinstance(ls, (int, float)):
                    # Float multiplier inflates Segoe UI by natural 1.34x box height in PowerPoint!
                    line_h = pt * 1.34 * float(ls)
                else:
                    line_h = pt * 1.34
                sa = float(p.space_after.pt) if (p.space_after is not None and hasattr(p.space_after, "pt")) else 0.0
                sb = float(p.space_before.pt) if (p.space_before is not None and hasattr(p.space_before, "pt")) else 0.0
                tot_pt += sb + len(wrapped) * line_h + sa
            tot_in = tot_pt / 72.0
            if tot_in > h_in + 0.03:
                overflow_errors.append(
                    f"S{idx:02d} box_h={h_in:.2f}in < real_h={tot_in:.2f}in (+{tot_in-h_in:.2f}in): {tf.text.strip()[:48]!r}"
                )
    if overflow_errors:
        raise AssertionError("REAL OVERFLOW AUDIT FAILED:\n  " + "\n  ".join(overflow_errors))

    print(f"AUDIT PASS: slides={len(prs.slides)}, notes={notes_ok}/{TOTAL_SLIDES}, min_font={min_font_seen:.1f}pt, overflows=0, title_pos={ref_title}, footer_l={ref_footer_l}, footer_r={ref_footer_r}")
    print(f"PPTX_SIZE={pptx_path.stat().st_size}")


# ── Render Fresh PNG Previews + Contact Sheet ────────────────────────────────
def _get_font(size_px: int, bold: bool = False, italic: bool = False) -> ImageFont.FreeTypeFont:
    cands = (
        [r"C:\Windows\Fonts\segoeuiz.ttf", r"C:\Windows\Fonts\calibriz.ttf"] if (bold and italic) else
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\calibrib.ttf", r"C:\Windows\Fonts\arialbd.ttf"] if bold else
        [r"C:\Windows\Fonts\segoeuii.ttf", r"C:\Windows\Fonts\calibrii.ttf", r"C:\Windows\Fonts\ariali.ttf"] if italic else
        [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\calibri.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for p in cands:
        if Path(p).is_file():
            return ImageFont.truetype(p, max(8, size_px))
    return ImageFont.load_default()


def _rgb(color_obj, default=(15, 23, 42)) -> tuple[int, int, int]:
    try:
        rgb = color_obj.rgb
        return (rgb[0], rgb[1], rgb[2])
    except Exception:
        return default


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    if not text:
        return [""]
    words = text.split(" ")
    out: list[str] = []
    cur = ""
    for w in words:
        trial = w if not cur else f"{cur} {w}"
        bb = draw.textbbox((0, 0), trial, font=font)
        if bb[2] - bb[0] <= max_w or not cur:
            cur = trial
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out


def render_previews(pptx_path: Path, out_dir: Path, sheet_path: Path, img_w: int = 1600, img_h: int = 900) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        old.unlink()
    prs = Presentation(str(pptx_path))
    sx = img_w / float(prs.slide_width)
    sy = img_h / float(prs.slide_height)
    emu_per_pt = 12700.0
    saved: list[Path] = []
    slides_pil: list[Image.Image] = []

    for idx, slide in enumerate(prs.slides, start=1):
        img = Image.new("RGB", (img_w, img_h), (255, 255, 255))
        draw = ImageDraw.Draw(img)

        for sh in slide.shapes:
            x1 = int(sh.left * sx)
            y1 = int(sh.top * sy)
            x2 = int((sh.left + sh.width) * sx)
            y2 = int((sh.top + sh.height) * sy)
            w_px = max(1, x2 - x1)
            h_px = max(1, y2 - y1)

            if sh.has_table:
                tbl = sh.table
                nrows, ncols = len(tbl.rows), len(tbl.columns)
                cws = [int(c.width * sx) for c in tbl.columns]
                rhs = [int(r.height * sy) for r in tbl.rows]
                cy = y1
                for ri in range(nrows):
                    rh = rhs[ri] if rhs[ri] > 0 else max(20, h_px // nrows)
                    cx = x1
                    for ci in range(ncols):
                        cw = cws[ci] if cws[ci] > 0 else max(20, w_px // ncols)
                        cell = tbl.cell(ri, ci)
                        fc = (255, 255, 255)
                        try:
                            if cell.fill.type == 1:
                                fc = _rgb(cell.fill.fore_color, fc)
                        except Exception:
                            pass
                        draw.rectangle([cx, cy, cx + cw, cy + rh], fill=fc, outline=(226, 232, 240), width=1)
                        p = cell.text_frame.paragraphs[0]
                        run = p.runs[0] if p.runs else None
                        pt = run.font.size.pt if (run and run.font.size) else 14.0
                        fpx = int(pt * emu_per_pt * sy)
                        font = _get_font(fpx, bold=bool(run and run.font.bold))
                        fg = _rgb(run.font.color) if run else (15, 23, 42)
                        pad_x = 16
                        lines = _wrap(draw, cell.text or "", font, max(20, cw - pad_x * 2))
                        lh = int(fpx * 1.2)
                        ty = cy + max(4, (rh - lh * len(lines)) // 2)
                        for ln in lines:
                            bb = draw.textbbox((0, 0), ln, font=font)
                            lw = bb[2] - bb[0]
                            tx = (cx + cw - pad_x - lw) if p.alignment == PP_ALIGN.RIGHT else ((cx + (cw - lw) // 2) if p.alignment == PP_ALIGN.CENTER else cx + pad_x)
                            draw.text((tx, ty), ln, font=font, fill=fg)
                            ty += lh
                        cx += cw
                    cy += rh
                continue

            if not sh.has_text_frame or sh.shape_type in (MSO_SHAPE.RECTANGLE, MSO_SHAPE.ROUNDED_RECTANGLE):
                fc = None
                oc = None
                bw = 1
                try:
                    if sh.fill.type == 1:
                        fc = _rgb(sh.fill.fore_color)
                except Exception:
                    pass
                try:
                    if sh.line.fill.type == 1:
                        oc = _rgb(sh.line.color)
                        if sh.line.width:
                            bw = max(1, int(sh.line.width * sy))
                except Exception:
                    pass
                if fc is not None or oc is not None:
                    if sh.shape_type == MSO_SHAPE.ROUNDED_RECTANGLE:
                        rad = max(4, min(14, min(w_px, h_px) // 8))
                        draw.rounded_rectangle([x1, y1, x2, y2], radius=rad, fill=fc, outline=oc, width=bw)
                    else:
                        draw.rectangle([x1, y1, x2, y2], fill=fc, outline=oc, width=bw)

            if sh.has_text_frame and sh.text_frame.text.strip():
                tf = sh.text_frame
                ml = int((tf.margin_left or 0) * sx)
                mr = int((tf.margin_right or 0) * sx)
                mt = int((tf.margin_top or 0) * sy)
                avail_w = max(20, w_px - ml - mr)
                rendered = []
                for p in tf.paragraphs:
                    run = p.runs[0] if p.runs else None
                    pt = run.font.size.pt if (run and run.font.size) else 18.0
                    fpx = int(pt * emu_per_pt * sy)
                    font = _get_font(fpx, bold=bool(run and run.font.bold), italic=bool(run and run.font.italic))
                    fg = _rgb(run.font.color) if run else (15, 23, 42)
                    ls = p.line_spacing
                    if hasattr(ls, "pt") and ls.pt is not None:
                        lh = max(10, int(float(ls.pt) * emu_per_pt * sy))
                    elif isinstance(ls, (int, float)):
                        lh = max(10, int(fpx * 1.34 * float(ls)))
                    else:
                        lh = max(10, int(fpx * 1.34))
                    sa_px = int(float(p.space_after.pt) * emu_per_pt * sy) if (p.space_after is not None and hasattr(p.space_after, "pt")) else 0
                    align = p.alignment or PP_ALIGN.LEFT
                    wlines = _wrap(draw, p.text, font, avail_w)
                    for wi, wl in enumerate(wlines):
                        extra = sa_px if wi == len(wlines) - 1 else 0
                        rendered.append((wl, font, fg, align, lh + extra))
                total_h = sum(r[4] for r in rendered)
                ty = (y1 + max(0, (h_px - total_h) // 2)) if tf.vertical_anchor == MSO_ANCHOR.MIDDLE else ((y2 - total_h - mt) if tf.vertical_anchor == MSO_ANCHOR.BOTTOM else y1 + mt)
                for wl, font, fg, align, lh in rendered:
                    bb = draw.textbbox((0, 0), wl, font=font)
                    lw = bb[2] - bb[0]
                    tx = (x1 + (w_px - lw) // 2) if align == PP_ALIGN.CENTER else ((x2 - mr - lw) if align == PP_ALIGN.RIGHT else x1 + ml)
                    draw.text((tx, ty), wl, font=font, fill=fg)
                    ty += lh

        out_png = out_dir / f"slide-{idx:02d}.png"
        img.save(str(out_png), "PNG")
        saved.append(out_png)
        slides_pil.append(img)

    # Large 4x3 contact sheet
    tw, th = 640, 360
    pad, gap, lh_lbl = 32, 24, 30
    cols_n, rows_n = 4, 3
    sw_px = pad * 2 + cols_n * tw + (cols_n - 1) * gap
    sh_px = pad * 2 + rows_n * (th + lh_lbl) + (rows_n - 1) * gap
    sheet = Image.new("RGB", (sw_px, sh_px), (241, 245, 249))
    sdraw = ImageDraw.Draw(sheet)
    lfont = _get_font(18, bold=True)
    for i, simg in enumerate(slides_pil):
        c, r = i % cols_n, i // cols_n
        px = pad + c * (tw + gap)
        py = pad + r * (th + lh_lbl + gap)
        sheet.paste(simg.resize((tw, th), Image.Resampling.LANCZOS), (px, py))
        sdraw.rectangle([px, py, px + tw, py + th], outline=(203, 213, 225), width=2)
        sdraw.text((px, py + th + 6), f"Slide {i + 1:02d}", font=lfont, fill=(15, 23, 42))
    sheet.save(str(sheet_path), "PNG")
    return saved


if __name__ == "__main__":
    out = build_deck()
    verify_pptx(out)
    pngs = render_previews(out, PREVIEW_DIR, CONTACT_SHEET)
    print(f"RENDERED={len(pngs)} -> {PREVIEW_DIR}")
    print(f"CONTACT_SHEET_SIZE={CONTACT_SHEET.stat().st_size}")
