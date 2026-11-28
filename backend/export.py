"""CSV and PDF exports of one stored analysis (GET /export/{id}).

Owner: Person 2 (Full Stack). Built only from what the database holds: the analysis summary
and its per-row label and scores. Rows are numbered from 1 for people.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime

from fpdf import FPDF
from fpdf.enums import XPos, YPos

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
DISCLAIMER = (
    "Attack score is a model score, not a calibrated probability. "
    "NSL-KDD historical data, not live traffic."
)
TOP_ROWS = 20


def sanitize_cell(value: object) -> object:
    """Prefix text that a spreadsheet would run as a formula (CSV/formula injection)."""
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


def analysis_csv(predictions: list[dict]) -> bytes:
    """row (from 1), label, attack_score, risk_score; UTF-8, safe to open in a spreadsheet."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["row", "label", "attack_score", "risk_score"])
    for p in predictions:
        writer.writerow([
            p["row"] + 1,
            sanitize_cell(str(p["label"])),
            f"{float(p['attack_probability']):.6f}",
            int(p["risk_score"]),
        ])
    return out.getvalue().encode("utf-8")


def short_sha(sha: str | None) -> str:
    return f"{sha[:8]}...{sha[-5:]}" if sha and len(sha) == 64 else "not recorded"


def top_rows(predictions: list[dict], n: int = TOP_ROWS) -> list[dict]:
    """Highest Attack score first; ties keep file order."""
    return sorted(predictions, key=lambda p: (-float(p["attack_probability"]), p["row"]))[:n]


# --- PDF (light, A4) --------------------------------------------------------------

INK = (17, 17, 17)
MUTED = (95, 99, 104)  # 6.2:1 on white
RULE = (229, 231, 235)
NORMAL = (36, 123, 80)  # 5.2:1 on white
ATTACK = (196, 36, 42)  # 5.9:1 on white


def _latin1(text: object) -> str:
    """The PDF core font is Latin-1: replace anything outside it instead of failing."""
    return str(text).encode("latin-1", "replace").decode("latin-1")


def _when(created_at: str) -> str:
    try:
        return datetime.strptime(created_at, "%Y-%m-%dT%H:%M:%SZ").strftime("%Y-%m-%d %H:%M UTC")
    except (TypeError, ValueError):
        return str(created_at)


def analysis_pdf(analysis: dict, predictions: list[dict]) -> bytes:
    """1-2 page report: header, scan facts, KPIs, Normal/Attack bar, top 20 rows, disclaimer."""
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 18, 18)
    pdf.set_auto_page_break(True, margin=18)
    pdf.set_title(_latin1(f"SentinelAI analysis {analysis['id']}"))
    pdf.set_author("SentinelAI")
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    # Header: product and report name left, date right.
    pdf.set_text_color(*INK)
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(width / 2, 10, "SentinelAI", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*MUTED)
    pdf.cell(width / 2, 10, _latin1(_when(analysis["created_at"])), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(width, 6, _latin1(f"Intrusion detection report, analysis {analysis['id']}"),
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(6)

    # Scan facts as a two-column key/value list.
    facts = [
        ("File", analysis["filename"]),
        ("Model", analysis["model"]),
        ("Threshold", f"{float(analysis['threshold']):g}  (Attack if score >= threshold)"),
        ("Model SHA-256", short_sha(analysis.get("model_sha256"))),
    ]
    for key, value in facts:
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*MUTED)
        pdf.cell(38, 6, key, new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.set_text_color(*INK)
        pdf.cell(width - 38, 6, _latin1(value), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)

    # KPIs: four equal columns, label over value.
    total, normal, attack = int(analysis["total"]), int(analysis["normal"]), int(analysis["attack"])
    share = 100.0 * attack / total if total else 0.0
    kpis = [("Connections", f"{total:,}"), ("Normal", f"{normal:,}"), ("Attack", f"{attack:,}"),
            ("Attack share", f"{share:.1f} %")]
    col = width / 4
    top = pdf.get_y()
    pdf.set_draw_color(*RULE)
    pdf.line(pdf.l_margin, top, pdf.l_margin + width, top)
    for i, (label, value) in enumerate(kpis):
        x = pdf.l_margin + i * col
        pdf.set_xy(x, top + 3)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*MUTED)
        pdf.cell(col, 5, label)
        pdf.set_xy(x, top + 9)
        pdf.set_font("Helvetica", "B", 17)
        pdf.set_text_color(*(ATTACK if label == "Attack" and attack else INK))
        pdf.cell(col, 9, value)
    pdf.set_y(top + 22)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + width, pdf.get_y())
    pdf.ln(7)

    # Normal / Attack as one 100% bar, each part labelled with its count and share.
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(*INK)
    pdf.cell(width, 6, "Normal and Attack connections", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)
    bar_y, bar_h = pdf.get_y(), 9
    normal_w = width * (normal / total) if total else 0
    if normal_w > 0:
        pdf.set_fill_color(*NORMAL)
        pdf.rect(pdf.l_margin, bar_y, normal_w, bar_h, style="F")
    if total and attack:
        pdf.set_fill_color(*ATTACK)
        pdf.rect(pdf.l_margin + normal_w, bar_y, width - normal_w, bar_h, style="F")
    if not total:
        pdf.set_fill_color(*RULE)
        pdf.rect(pdf.l_margin, bar_y, width, bar_h, style="F")
    pdf.set_y(bar_y + bar_h + 2)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(*NORMAL)
    pdf.cell(width / 2, 5, f"Normal  {normal:,}  ({100 - share if total else 0:.1f} %)",
             new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.set_text_color(*ATTACK)
    pdf.cell(width / 2, 5, f"Attack  {attack:,}  ({share:.1f} %)", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(6)

    # Top rows by Attack score.
    rows = top_rows(predictions)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(*INK)
    pdf.cell(width, 6, f"Top {len(rows)} connections by Attack score", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1)
    widths = [width * 0.16, width * 0.30, width * 0.30, width * 0.24]
    heads = ["Row", "Label", "Attack score", "Risk score"]
    aligns = ["R", "L", "R", "R"]
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*MUTED)
    for w, h, a in zip(widths, heads, aligns):
        pdf.cell(w, 7, h, align=a, new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.ln(7)
    pdf.set_draw_color(*RULE)
    for p in rows:
        y = pdf.get_y()
        pdf.line(pdf.l_margin, y, pdf.l_margin + width, y)
        values = [f"{p['row'] + 1:,}", p["label"], f"{float(p['attack_probability']):.4f}", str(int(p["risk_score"]))]
        for w, v, a, i in zip(widths, values, aligns, range(4)):
            pdf.set_font("Helvetica", "B" if i == 1 and v == "Attack" else "", 9.5)
            pdf.set_text_color(*(ATTACK if i == 1 and v == "Attack" else INK))
            pdf.cell(w, 6, _latin1(v), align=a, new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.ln(6)
    if not rows:
        pdf.set_text_color(*MUTED)
        pdf.cell(width, 7, "No rows stored for this analysis.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(5)

    # Disclaimer.
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(width, 4.8, DISCLAIMER)
    return bytes(pdf.output())
