"""CSV and PDF exports of one stored analysis (GET /export/{id}).

Owner: Person 2 (Full Stack). Built only from what the database holds: the analysis summary and,
per row, its label, scores and (with the hybrid detector) status, family and recommended action.
Rows are numbered from 1 for people. The score is shown as "Detection score": it is not calibrated.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime

from fpdf import FPDF
from fpdf.enums import XPos, YPos

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
DISCLAIMER = (
    "Detection score is a model score, not a calibrated probability. "
    "NSL-KDD historical data, not live traffic. Suspicious rows need a human review; "
    "they are not confirmed attacks."
)
TOP_ROWS = 20
CSV_HEADER = ["Row", "Label", "Status", "Detection score", "Risk score", "Attack family", "Recommended action"]
STATUS_TEXT = {  # plain ASCII: the PDF core font is Latin-1 (no en dash)
    "detected_attack": "Attack",
    "suspicious_unknown": "Suspicious - needs review",
    "normal_activity": "Normal",
}
MODE_TEXT = {"hybrid": "Hybrid (v1 + novelty detector)", "v1_only": "v1 only (novelty off)",
             "v1_fallback": "v1 fallback (a v2 file was missing)"}


def sanitize_cell(value: object) -> object:
    """Prefix text that a spreadsheet would run as a formula (CSV/formula injection)."""
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


def status_text(p: dict) -> str:
    """Display text of a stored status; empty when the scan ran without the hybrid detector."""
    return STATUS_TEXT.get(p.get("status") or "", "")


def analysis_csv(predictions: list[dict]) -> bytes:
    """One line per row, readable headers; UTF-8, safe to open in a spreadsheet."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(CSV_HEADER)
    for p in predictions:
        writer.writerow([sanitize_cell(v) for v in (
            p["row"] + 1,
            str(p["label"]),
            status_text(p),
            f"{float(p['attack_probability']):.6f}",
            int(p["risk_score"]),
            p.get("attack_category") or "",
            p.get("recommended_action") or "",
        )])
    return out.getvalue().encode("utf-8")


def short_sha(sha: str | None) -> str:
    return f"{sha[:8]}...{sha[-5:]}" if sha and len(sha) == 64 else "not recorded"


def top_rows(predictions: list[dict], n: int = TOP_ROWS) -> list[dict]:
    """Highest Detection score first; ties keep file order."""
    return sorted(predictions, key=lambda p: (-float(p["attack_probability"]), p["row"]))[:n]


def status_counts(analysis: dict, predictions: list[dict]) -> dict:
    """Attack / Suspicious / Normal counts. Suspicious is None when no status was stored."""
    has_status = any(p.get("status") for p in predictions)
    suspicious = sum(p.get("status") == "suspicious_unknown" for p in predictions) if has_status else None
    attack = int(analysis["attack"])
    normal = int(analysis["total"]) - attack - (suspicious or 0)
    return {"attack": attack, "suspicious": suspicious, "normal": normal, "total": int(analysis["total"])}


# --- PDF (light, A4) --------------------------------------------------------------

INK = (17, 17, 17)
MUTED = (95, 99, 104)  # 6.2:1 on white
RULE = (229, 231, 235)
NORMAL = (36, 123, 80)  # 5.2:1 on white
ATTACK = (196, 36, 42)  # 5.9:1 on white
SUSPICIOUS = (146, 64, 14)  # amber 700, 7:1 on white
STATUS_COLOUR = {"detected_attack": ATTACK, "suspicious_unknown": SUSPICIOUS, "normal_activity": NORMAL}


def _latin1(text: object) -> str:
    """The PDF core font is Latin-1: replace anything outside it instead of failing."""
    return str(text).encode("latin-1", "replace").decode("latin-1")


def _when(created_at: str) -> str:
    try:
        return datetime.strptime(created_at, "%Y-%m-%dT%H:%M:%SZ").strftime("%Y-%m-%d %H:%M UTC")
    except (TypeError, ValueError):
        return str(created_at)


def analysis_pdf(analysis: dict, predictions: list[dict]) -> bytes:
    """1-2 page report: header, scan facts, KPIs, status bar, top 20 rows, actions, disclaimer."""
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, margin=16)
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
    pdf.ln(4)

    facts = [
        ("File", analysis["filename"]),
        ("Model", analysis["model"]),
        ("Mode", MODE_TEXT.get(analysis.get("model_mode") or "", "not recorded")),
        ("Threshold", f"{float(analysis['threshold']):g}  (Attack if Detection score >= threshold)"),
        ("Model SHA-256", short_sha(analysis.get("model_sha256"))),
    ]
    for key, value in facts:
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*MUTED)
        pdf.cell(38, 5.6, key, new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.set_text_color(*INK)
        pdf.cell(width - 38, 5.6, _latin1(value), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    # KPIs: five equal columns, label over value.
    c = status_counts(analysis, predictions)
    total = c["total"]
    share = 100.0 * c["attack"] / total if total else 0.0
    kpis = [("Connections", f"{total:,}", INK), ("Attack", f"{c['attack']:,}", ATTACK if c["attack"] else INK),
            ("Suspicious", "-" if c["suspicious"] is None else f"{c['suspicious']:,}",
             SUSPICIOUS if c["suspicious"] else INK),
            ("Normal", f"{c['normal']:,}", INK), ("Attack share", f"{share:.1f} %", INK)]
    col = width / len(kpis)
    top = pdf.get_y()
    pdf.set_draw_color(*RULE)
    pdf.line(pdf.l_margin, top, pdf.l_margin + width, top)
    for i, (label, value, colour) in enumerate(kpis):
        x = pdf.l_margin + i * col
        pdf.set_xy(x, top + 3)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*MUTED)
        pdf.cell(col, 5, label)
        pdf.set_xy(x, top + 9)
        pdf.set_font("Helvetica", "B", 16)
        pdf.set_text_color(*colour)
        pdf.cell(col, 8, value)
    pdf.set_y(top + 20)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + width, pdf.get_y())
    pdf.ln(5)

    # One 100% bar: Attack, Suspicious, Normal, each labelled with its count and share.
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(*INK)
    pdf.cell(width, 6, "Connections by status", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1)
    parts = [("Attack", c["attack"], ATTACK), ("Suspicious - needs review", c["suspicious"] or 0, SUSPICIOUS),
             ("Normal", c["normal"], NORMAL)]
    bar_y, bar_h, x = pdf.get_y(), 7, pdf.l_margin
    for _, n, colour in parts:
        w = width * n / total if total else 0
        if w > 0:
            pdf.set_fill_color(*colour)
            pdf.rect(x, bar_y, w, bar_h, style="F")
            x += w
    if not total:
        pdf.set_fill_color(*RULE)
        pdf.rect(pdf.l_margin, bar_y, width, bar_h, style="F")
    pdf.set_y(bar_y + bar_h + 1.5)
    pdf.set_font("Helvetica", "", 9)
    shown = [p for p in parts if p[1] or p[0] != "Suspicious - needs review" or c["suspicious"] is not None]
    for name, n, colour in shown:
        pdf.set_text_color(*colour)
        pdf.cell(width / len(shown), 5, f"{name}  {n:,}  ({100 * n / total if total else 0:.1f} %)",
                 new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.ln(9)

    # Top rows by Detection score.
    rows = top_rows(predictions)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(*INK)
    pdf.cell(width, 6, f"Top {len(rows)} connections by Detection score", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    widths = [width * 0.09, width * 0.31, width * 0.2, width * 0.14, width * 0.26]
    heads = ["Row", "Status", "Detection score", "Risk score", "Attack family"]
    aligns = ["R", "L", "R", "R", "L"]
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*MUTED)
    for w, h, a in zip(widths, heads, aligns):
        pdf.cell(w, 6, ("  " + h) if a == "L" else h, align=a, new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.ln(6)
    pdf.set_draw_color(*RULE)
    for p in rows:
        y = pdf.get_y()
        pdf.line(pdf.l_margin, y, pdf.l_margin + width, y)
        status = p.get("status") or ""
        values = [f"{p['row'] + 1:,}", "  " + (status_text(p) or p["label"]), f"{float(p['attack_probability']):.4f}",
                  str(int(p["risk_score"])), "  " + (p.get("attack_category") or "-")]
        for i, (w, v, a) in enumerate(zip(widths, values, aligns)):
            alert = i == 1 and (status in ("detected_attack", "suspicious_unknown") or (not status and p["label"] == "Attack"))
            pdf.set_font("Helvetica", "B" if alert else "", 9)
            pdf.set_text_color(*(STATUS_COLOUR.get(status, ATTACK) if alert else INK))
            pdf.cell(w, 5.4, _latin1(v), align=a, new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.ln(5.4)
    if not rows:
        pdf.set_text_color(*MUTED)
        pdf.cell(width, 7, "No rows stored for this analysis.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)

    # Recommended actions, one line per distinct action with the number of rows it applies to.
    actions: dict[str, int] = {}
    for p in predictions:
        if p.get("status") in ("detected_attack", "suspicious_unknown") and p.get("recommended_action"):
            actions[p["recommended_action"]] = actions.get(p["recommended_action"], 0) + 1
    if actions:
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(*INK)
        pdf.cell(width, 6, "Recommended actions (decision support, not automated)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 9)
        for action, n in sorted(actions.items(), key=lambda kv: -kv[1]):
            pdf.set_text_color(*MUTED)
            pdf.cell(16, 4.8, f"{n:,} row{'s' if n != 1 else ''}", new_x=XPos.RIGHT, new_y=YPos.TOP)
            pdf.set_text_color(*INK)
            pdf.multi_cell(width - 16, 4.8, _latin1(action), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(3)

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(width, 4.6, DISCLAIMER)
    return bytes(pdf.output())
