"""Scan page: upload a CSV, call POST /predict, explore the results.

Owner: Person 2 (Full Stack). The screen's question: "Which connections in this file look like
attacks, and which need a review?" The title row answers it in one sentence; the Attack count is the
largest figure. With the hybrid detector each row has one of three statuses: Attack, Suspicious unknown
activity - needs review (amber, never shown as an attack), Normal. Without it (v1 fallback) the page
shows two statuses and hides what the detector would add. Results live in st.session_state.
"""

from html import escape
from pathlib import Path

import streamlit as st

import api
import charts
import data
import styles as ui
import theme as t
import utils

SAMPLE_PATH = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "sample.csv"
SHAP_NOTE = "SHAP shows the model's contributions, not proof of cause."


def _mode() -> str:
    return st.session_state.get("theme_mode", t.DEFAULT_MODE)


def mode_pill(health) -> str:
    """Active model mode from /health, beside the page title."""
    if health.kind != "ok":
        return ui.pill("neutral", "API offline", "x")
    text, kind, _ = utils.mode_info(health.data)
    pill_kind = {"ok": "normal", "warn": "warning", "bad": "attack"}.get(kind, "neutral")
    return ui.pill(pill_kind, f"Mode: {text}", "shield")


def render() -> None:
    scan = st.session_state.get("scan")
    error = st.session_state.get("scan_error")
    health = data.health()
    if scan:
        r = scan["response"]
        kpis = utils.compute_kpis(r["summary"])
        counts = utils.status_counts(r["predictions"])
        sentence = escape(utils.scan_finding(kpis, scan["filename"], float(r["threshold"]), counts["suspicious"]))
    else:
        sentence = "Upload a CSV of NSL-KDD connection records. The model labels every row Normal or Attack."
    ui.html(ui.title_row("Scan", sentence, mode_pill(health)))
    if health.kind == "ok":
        text, kind, reason = utils.mode_info(health.data)
        if kind == "warn" and reason:
            ui.html(ui.notice("warn", "alert", f"Running in {text} mode",
                              f"<p>{escape(reason)}</p><p>Labels and Detection scores are the v1 model's. "
                              "Statuses, families and explanations need the hybrid detector.</p>"))

    _upload_panel()
    _error_panel(error)
    if scan:
        _results(scan)
    elif not error:
        ui.html(ui.empty_state(
            "No scan yet",
            "Choose a file and press Analyze. Results stay here while you switch pages, until the next scan.",
        ))


# --- upload -----------------------------------------------------------------------


def _upload_panel() -> None:
    with st.container(key="sx-upload"):
        left, right = st.columns([3, 1], gap="medium", vertical_alignment="center")
        with left:
            uploaded = st.file_uploader("Connection records (CSV)", type=["csv"])
            st.caption("41 NSL-KDD feature columns with a header row, any order. label and difficulty are ignored. "
                       "Up to 10 MB and 50,000 rows.")
        with right:
            clicked = st.button("Analyze", type="primary", disabled=uploaded is None, use_container_width=True)
            if SAMPLE_PATH.is_file():
                st.download_button("Sample CSV", data=SAMPLE_PATH.read_bytes(), file_name="sentinelai_sample.csv",
                                   mime="text/csv", use_container_width=True,
                                   help="A 20-row demo file to try the scanner.")
    if clicked and uploaded is not None:
        _analyze(uploaded.name, uploaded.getvalue())
        st.rerun()  # redraw the title row with the new finding


def _analyze(filename: str, raw: bytes) -> None:
    with st.spinner("Scoring connections..."):
        result = api.post_predict(filename, raw)
    if result.kind != "ok":
        st.session_state.scan = None
        st.session_state.scan_error = result
        return
    try:
        features = utils.parse_features(raw)
    except Exception:  # display-only data; the scan itself succeeded
        features = None
    st.session_state.scan = {"filename": filename, "response": result.data, "features": features}
    st.session_state.scan_error = None


def _error_panel(result) -> None:
    if result is None:
        return
    url = escape(api.api_url())
    if result.kind == "invalid":
        body = "<p>Fix these problems and upload the file again. Rows are counted from 1, after the header.</p>"
        ui.html(ui.notice("bad", "alert", "This file can't be scanned",
                          body + ui.bullet_list(utils.humanize_errors(result.detail))))
    elif result.kind == "too_large":
        ui.html(ui.notice("bad", "file", "File too large",
                          f"<p>{escape(str(result.detail))}</p><p>Split the file, or raise <code>MAX_UPLOAD_MB</code> on the API.</p>"))
    elif result.kind == "no_model":
        reason = ""
        health = data.health()
        if health.kind == "ok" and health.data.get("model_error"):
            reason = f"<p>Reason given by the API: {escape(str(health.data['model_error']))}</p>"
        ui.html(ui.notice("warn", "alert", "No model loaded",
                          f"<p>{escape(str(result.detail or 'The API has no model loaded.'))}</p>{reason}"))
    elif result.kind == "offline":
        ui.html(ui.notice("bad", "plug", "The API is not running",
                          f"<p>Nothing answers at <code>{url}</code>. Start it: "
                          "<code>python -m uvicorn backend.main:app</code></p>"))
    elif result.kind == "timeout":
        ui.html(ui.notice("warn", "clock", "The API did not answer in time",
                          "<p>Try a smaller file, or check the API terminal for errors.</p>"))
    else:
        ui.html(ui.notice("bad", "alert", "Unexpected API error",
                          f"<p>HTTP {result.status}: {escape(str(result.detail or 'no details'))}. "
                          "The API terminal has the full error.</p>"))


# --- results ----------------------------------------------------------------------


def export_buttons(analysis_id: int, key: str) -> None:
    """Export CSV / Export PDF from GET /export/{id}. Shared with the History page."""
    c1, c2 = st.columns(2)
    for col, fmt, label, mime in ((c1, "csv", "Export CSV", "text/csv"), (c2, "pdf", "Export PDF", "application/pdf")):
        result = data.export(analysis_id, fmt)
        with col:
            if result.kind == "ok":
                st.download_button(label, data=result.content, file_name=f"sentinelai_analysis_{analysis_id}.{fmt}",
                                   mime=mime, use_container_width=True, key=f"{key}-{fmt}")
            else:
                st.button(label, disabled=True, use_container_width=True, key=f"{key}-{fmt}",
                          help=f"Export unavailable ({result.kind}).")


def _results(scan: dict) -> None:
    resp, features = scan["response"], scan["features"]
    predictions, threshold = resp["predictions"], float(resp["threshold"])
    kpis = utils.compute_kpis(resp["summary"])
    counts = utils.status_counts(predictions)
    mode = _mode()

    head, actions = st.columns([5, 3], vertical_alignment="bottom")
    with head:
        ui.html(ui.section("Overview", f"Scan {resp['analysis_id']} of {scan['filename']}, model {resp['model']}, "
                                       f"threshold {threshold:g}."))
    with actions:
        export_buttons(int(resp["analysis_id"]), "scan-export")
    if counts["suspicious"] is None:
        why = "novelty detector off (v1 only)" if utils.has_statuses(predictions) else "needs the hybrid detector"
        review = ui.kpi("Suspicious", "—", note=why)
    else:
        review = ui.kpi("Suspicious", f"{counts['suspicious']:,}", note="unusual, needs review",
                        review=counts["suspicious"] > 0)
    ui.html(ui.kpi_strip([
        ui.kpi("Attack", f"{counts['attack']:,}", note="at or above the threshold", lead=True, bad=counts["attack"] > 0),
        review,
        ui.kpi("Normal", f"{counts['normal']:,}", note="below the threshold, not unusual"
               if counts["suspicious"] is not None else "below the threshold"),
        ui.kpi("Connections", f"{counts['total']:,}", note="rows scored"),
        ui.kpi("Attack share", f"{kpis['attack_pct']:.1f}", "%", note="of all rows"),
    ]))

    tape_col, hist_col = st.columns([2, 1], gap="medium")
    with tape_col:
        rows, scores, statuses = utils.tape_points(predictions)
        ui.html(ui.section("Connection tape", "Every row in file order. Bar height is its Detection score."))
        st.plotly_chart(charts.connection_tape(rows, scores, statuses, threshold, mode), use_container_width=True,
                        theme=None, config=t.PLOTLY_CONFIG)
    with hist_col:
        ui.html(ui.section("Score distribution", "Rows per Detection score band of 0.05."))
        st.plotly_chart(charts.score_histogram([p["attack_probability"] for p in predictions],
                                               [utils.STATUS_SHORT[utils.status_of(p)] for p in predictions],
                                               threshold, mode),
                        use_container_width=True, theme=None, config=t.PLOTLY_CONFIG)

    _attack_surface(predictions, features)
    _results_table(predictions, features)
    _inspector(predictions, features, threshold)


def _attack_surface(predictions: list[dict], features) -> None:
    ui.html(ui.section("Attack surface", "Among the Attack rows: the family the model predicts, and the most frequent "
                                         "protocols, services and flags read from your file."))
    attack_total = sum(utils.status_of(p) == utils.DETECTED for p in predictions)
    if not attack_total:
        ui.html(ui.notice("info", "check", "No Attack rows", "<p>There is nothing to break down for this file.</p>"))
        return
    blocks = []
    families = utils.family_counts(predictions)
    if families:
        items = [(name, float(n), f"{n:,}", f"{100 * n / attack_total:.0f} %") for name, n in families]
        blocks.append("<h4>Attack family</h4>" + ui.bar_list(items, scale=float(max(n for _, n in families))))
    if features is not None:
        for name, title in (("protocol_type", "Protocol"), ("service", "Service"), ("flag", "Flag")):
            table = utils.attack_surface(predictions, features, name, top=6)
            if table.empty:
                continue
            items = [(str(v), float(c), f"{int(c):,}", f"{100 * c / attack_total:.0f} %")
                     for v, c in zip(table["value"], table["count"])]
            blocks.append(f"<h4>{title}</h4>" + ui.bar_list(items, scale=float(table["count"].max())))
    if not blocks:
        ui.html(ui.notice("info", "info", "Not available", "<p>The uploaded file could not be re-read for this view.</p>"))
        return
    ui.html(ui.panel(ui.columns(blocks)))


STATUS_GLYPH = {"Attack": "▲ Attack", "Suspicious": "◆ Suspicious", "Normal": "● Normal"}


def _results_table(predictions: list[dict], features) -> None:
    ui.html(ui.section("Connections", "Every scored row. Rows are counted from 1."))
    f_col, s_col = st.columns(2)
    options = (["All", "Attack", "Suspicious", "Normal"] if utils.novelty_checked(predictions)
               else ["All", "Attack", "Normal"])
    with f_col:
        label = st.segmented_control("Show", options, default="All", key="table_filter") or "All"
    with s_col:
        sort = st.segmented_control("Sort by", ["Highest score", "File order"], default="Highest score",
                                    key="table_sort") or "Highest score"
    table = utils.filter_and_sort(utils.build_results_table(predictions, features), label,
                                  "score" if sort == "Highest score" else "row")
    p = t.palette(_mode())
    colour = {"Attack": p["attack"], "Suspicious": p["suspicious"], "Normal": p["normal"]}
    shown = table.assign(Status=table["Status"].map(STATUS_GLYPH))  # icon + word + colour, never colour alone
    styled = shown.style.map(lambda v: f"color: {colour.get(str(v).split(' ', 1)[-1], p['text'])}", subset=["Status"])
    st.dataframe(
        styled, hide_index=True, use_container_width=True, height=min(420, 38 + 35 * max(len(table), 1)),
        column_config={
            "Row": st.column_config.NumberColumn("Row", format="%d", width="small"),
            "Status": st.column_config.TextColumn("Status", width="small"),
            "Detection score": st.column_config.ProgressColumn(
                "Detection score", min_value=0.0, max_value=1.0, format="%.3f",
                help="Raw model score, not a calibrated probability. Attack if score >= threshold.",
            ),
            "Risk score": st.column_config.NumberColumn("Risk score", format="%d", help="Detection score x 100, rounded."),
        },
    )
    st.caption(f"{len(table):,} of {len(predictions):,} rows shown.")


def _inspector(predictions: list[dict], features, threshold: float) -> None:
    ui.html(ui.section("Connection inspector", "The status, the score and the 41 values the model received for one row. "
                                               "Alerts also show why."))
    by_row = {p["row"]: p for p in predictions}
    rank = {utils.DETECTED: 0, utils.SUSPICIOUS: 1, utils.NORMAL_ACTIVITY: 2}
    default = min(predictions, key=lambda p: (rank[utils.status_of(p)], -p["attack_probability"]))["row"]
    rows = list(by_row)
    if st.session_state.get("inspect_row") not in by_row:  # first view or a new scan: the strongest alert
        st.session_state["inspect_row"] = default
    choice = st.selectbox(
        "Connection", rows, key="inspect_row",
        format_func=lambda r: (f"Row {r + 1}: {utils.STATUS_SHORT[utils.status_of(by_row[r])]}, "
                               f"Detection score {by_row[r]['attack_probability']:.3f}"),
    )
    p = by_row[choice]

    flags: dict[str, str] = {}
    baseline_size = 0
    row_values = None
    if features is not None and choice in features.index:
        row_values = features.loc[choice].to_dict()
        baseline = utils.normal_baseline(predictions, features, choice)
        baseline_size = len(baseline)
        flags = utils.unusual_features(row_values, baseline)

    ui.html(_inspect_head(p, threshold, choice, flags, row_values is not None))
    if utils.status_of(p) in (utils.DETECTED, utils.SUSPICIOUS) and utils.has_statuses(predictions):
        ui.html(_alert_details(p))
    if row_values is None:
        return
    groups = ""
    for name, items in utils.group_features(row_values).items():
        kv = ""
        for k, v in items:
            if k in flags:
                kv += (f'<dt class="unusual">{escape(str(k))}</dt><dd class="unusual">▲ {escape(str(v))}</dd>'
                       f'<dd class="why">{escape(flags[k])}</dd>')
            else:
                kv += f"<dt>{escape(str(k))}</dt><dd>{escape(str(v))}</dd>"
        groups += f'<div class="sx-group"><h4>{escape(name)}</h4><dl class="sx-kv">{kv}</dl></div>'
    ui.html(f'<div class="sx-groups">{groups}</div>')
    if baseline_size >= 5:
        note = ("<b>▲ Marked</b> values are far from the Normal rows of this file. "
                "Compared with Normal rows in this file — not a model explanation.")
    else:
        note = f"Only {baseline_size} other Normal rows in this file: at least 5 are needed to mark unusual values."
    ui.html(f'<div class="sx-legend">{ui.icon("info", 14)}<span>{note}</span></div>')


def _alert_details(p: dict) -> str:
    """Why this row is an alert: source, family, action, SHAP top 5 (each only if the API sent it)."""
    suspicious = utils.status_of(p) == utils.SUSPICIOUS
    family = p.get("attack_category") or "—"
    facts = ui.kv([
        ("Status", ui.status_pill(utils.status_of(p), short=True)),
        ("Detection source", escape(utils.source_text(p.get("detection_source")))),
        ("Predicted family", escape(family) if not suspicious else "— (not predicted for suspicious rows)"),
        ("Recommended action", escape(p.get("recommended_action") or "—")),
    ])
    if suspicious:
        facts += ("<p style='margin-top:10px'>Unusual compared with normal training traffic. This is not a "
                  "confirmed attack: check it before acting.</p>")
    items = utils.shap_items(p.get("top_features"))
    if items:
        why = ("<h4>Top 5 contributions to the Detection score (SHAP)</h4>" + ui.shap_bars(items)
               + f"<p style='margin-top:10px'>{SHAP_NOTE}</p>")
    else:
        why = ("<h4>Contributions (SHAP)</h4><p>No explanation for this row: the API explains up to 200 alerts "
               "per scan, and only with the hybrid detector.</p>")
    return f'<div class="sx-panel sx-alert"><div>{facts}</div><div>{why}</div></div>'


def _inspect_head(p: dict, threshold: float, choice: int, flags: dict, has_features: bool) -> str:
    score = float(p["attack_probability"])
    status = utils.status_of(p)
    kind = {utils.DETECTED: "attack", utils.SUSPICIOUS: "suspicious"}.get(status, "normal")
    th = max(0.0, min(1.0, threshold)) * 100
    scorebar = (
        f'<div><div class="sx-score-top"><span>Detection score</span><b>{score:.4f}</b></div>'
        f'<div class="sx-track"><div class="sx-fill {kind}" style="width:{score * 100:.2f}%"></div>'
        f'<div class="sx-mark" style="left:{th:.2f}%"></div></div>'
        f'<div class="sx-scale"><span style="left:0">0</span><span class="th" style="left:{th:.2f}%">threshold {threshold:g}</span>'
        '<span style="left:100%">1</span></div></div>'
    )
    unusual = (f'<div class="sx-fact{" warn" if flags else ""}"><span>Unusual values</span><b>{len(flags)}</b></div>'
               if has_features else "")
    facts = (f'<div class="sx-facts"><div class="sx-fact"><span>Row</span><b>{choice + 1:,}</b></div>'
             f'<div class="sx-fact"><span>Risk score</span><b>{int(p["risk_score"])}</b></div>{unusual}</div>')
    return f'<div class="sx-panel sx-inspect">{ui.status_pill(status, big=True, short=True)}{scorebar}{facts}</div>'
