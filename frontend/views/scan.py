"""Scan page: upload a CSV, call POST /predict, explore the results.

Owner: Person 2 (Full Stack). Results live in st.session_state, so changing a filter or a
page never sends the file again; only the Analyze button calls the API.
"""

from html import escape
from pathlib import Path

import streamlit as st

import api
import charts
import styles as ui
import theme as t
import utils

SAMPLE_PATH = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "sample.csv"


def render() -> None:
    ui.html(ui.section(
        "Scan network connections",
        "Upload connection records in NSL-KDD format. Each row is classified Normal or Attack by the trained model.",
    ))
    _upload_panel()
    _error_panel(st.session_state.get("scan_error"))

    scan = st.session_state.get("scan")
    if scan:
        _results(scan)
    elif not st.session_state.get("scan_error"):
        ui.html(ui.empty_state(
            "No scan yet",
            "Choose a CSV file above and press Analyze. Results, charts and the connection inspector appear here.",
        ))


# --- upload -----------------------------------------------------------------------


def _upload_panel() -> None:
    left, right = st.columns([3, 2], gap="large")
    with left:
        uploaded = st.file_uploader("Connection records (CSV)", type=["csv"])
        clicked = st.button("Analyze", type="primary", icon=":material/radar:", disabled=uploaded is None)
    with right:
        ui.html(ui.notice(
            "info", "file", "Expected format",
            "<p>A header row with the 41 NSL-KDD feature names, in any order. "
            "<code>label</code> and <code>difficulty</code> columns are allowed and ignored. "
            "Default API limits: 10 MB and 50,000 rows.</p>",
        ))
        if SAMPLE_PATH.is_file():
            st.download_button(
                "Download sample CSV", data=SAMPLE_PATH.read_bytes(), file_name="sentinelai_sample.csv",
                mime="text/csv", icon=":material/download:",
            )
    if clicked and uploaded is not None:
        _analyze(uploaded.name, uploaded.getvalue())


def _analyze(filename: str, raw: bytes) -> None:
    with st.spinner("Analyzing connections..."):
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
        lines = utils.humanize_errors(result.detail)
        body = "<p>Fix these problems and upload the file again. Rows are counted from 1, after the header.</p>"
        ui.html(ui.notice("bad", "alert", "This file can't be analyzed", body + ui.bullet_list(lines)))
    elif result.kind == "too_large":
        body = f"<p>{escape(str(result.detail))}</p><p>Split the file into smaller parts, or raise <code>MAX_UPLOAD_MB</code> on the API.</p>"
        ui.html(ui.notice("bad", "file", "File too large", body))
    elif result.kind == "no_model":
        body = (
            "<p>The API is running but has no trained model, so it can't classify connections.</p>"
            "<p>Put <code>pipeline.joblib</code>, <code>config.json</code> and <code>schema.json</code> in the models folder "
            "(or set <code>MODELS_DIR</code>), then restart the API.</p>"
        )
        ui.html(ui.notice("warn", "alert", "Model not loaded", body))
    elif result.kind == "offline":
        body = f"<p>Nothing answers at <code>{url}</code>.</p><p>Start it in another terminal: <code>python -m uvicorn backend.main:app</code></p>"
        ui.html(ui.notice("bad", "plug", "Start the API", body))
    elif result.kind == "timeout":
        body = "<p>The API took too long to answer. Try a smaller file, or check the API terminal for errors.</p>"
        ui.html(ui.notice("warn", "clock", "The API did not answer in time", body))
    else:
        detail = escape(str(result.detail or "no details"))
        body = f"<p>HTTP {result.status}: {detail}</p><p>Check the API terminal for the full error.</p>"
        ui.html(ui.notice("bad", "alert", "Unexpected API error", body))


# --- results ----------------------------------------------------------------------


def _results(scan: dict) -> None:
    resp, features = scan["response"], scan["features"]
    predictions, threshold = resp["predictions"], float(resp["threshold"])
    kpis = utils.compute_kpis(resp["summary"])

    head, export = st.columns([5, 2], vertical_alignment="bottom")
    with head:
        ui.html(ui.section(
            f"Results for {scan['filename']}",
            f"Analysis {resp['analysis_id']}, model {resp['model']}, threshold {threshold:g}.",
        ))
    with export:
        st.download_button(
            "Export results (CSV)", data=utils.export_results_csv(predictions, features),
            file_name=f"sentinelai_analysis_{resp['analysis_id']}.csv", mime="text/csv",
            icon=":material/download:", use_container_width=True,
        )

    gauge_col, kpi_col = st.columns([2, 3], gap="medium")
    with gauge_col:
        st.plotly_chart(charts.threat_gauge(kpis["attack_pct"]), use_container_width=True,
                        theme=None, config=t.PLOTLY_CONFIG)
        st.caption("Share of rows the model classified Attack. It is not a severity measure.")
    with kpi_col:
        ui.html(ui.kpi_grid([
            ui.kpi_card("total", "list", "Total connections", f"{kpis['total']:,}", "rows analyzed"),
            ui.kpi_card("normal", "shield_check", "Normal", f"{kpis['normal']:,}", "below the threshold"),
            ui.kpi_card("attack", "alert", "Attack", f"{kpis['attack']:,}", "at or above the threshold",
                        glow=kpis["attack"] > 0),
            ui.kpi_card("pct", "percent", "Attack share", f"{kpis['attack_pct']:.1f} %", "of all rows"),
        ]))

    donut_col, hist_col = st.columns([2, 3], gap="medium")
    with donut_col:
        st.plotly_chart(charts.label_donut(kpis["normal"], kpis["attack"]), use_container_width=True,
                        theme=None, config=t.PLOTLY_CONFIG)
    with hist_col:
        scores = [p["attack_probability"] for p in predictions]
        st.plotly_chart(charts.score_histogram(scores, threshold), use_container_width=True,
                        theme=None, config=t.PLOTLY_CONFIG)

    _attack_surface(predictions, features)
    _results_table(predictions, features)
    _inspector(predictions, features)


def _attack_surface(predictions: list[dict], features) -> None:
    ui.html(ui.section(
        "Attack surface",
        "Most frequent protocols, services and connection flags among the rows classified Attack, read from your file.",
    ))
    if features is None:
        st.caption("The uploaded file could not be re-read for this view.")
        return
    if not any(p["label"] == "Attack" for p in predictions):
        ui.html(ui.notice("info", "shield_check", "No connection classified Attack",
                          "<p>There is nothing to break down for this file.</p>"))
        return
    cols = st.columns(3, gap="medium")
    for col, (name, title) in zip(cols, [("protocol_type", "Protocol"), ("service", "Service"), ("flag", "Flag")]):
        data = utils.attack_surface(predictions, features, name)
        with col:
            st.plotly_chart(charts.surface_bars(data["value"].tolist(), data["count"].tolist(), title),
                            use_container_width=True, theme=None, config=t.PLOTLY_CONFIG)


def _results_table(predictions: list[dict], features) -> None:
    ui.html(ui.section("Connections", "Every row of your file with its label and Attack score. Rows are counted from 1."))
    f_col, s_col = st.columns(2)
    with f_col:
        label = st.segmented_control("Show", ["All", "Attack", "Normal"], default="All", key="table_filter") or "All"
    with s_col:
        sort = st.segmented_control("Sort by", ["Highest score", "File order"], default="Highest score",
                                    key="table_sort") or "Highest score"
    table = utils.filter_and_sort(utils.build_results_table(predictions, features), label,
                                  "score" if sort == "Highest score" else "row")
    st.dataframe(
        table, hide_index=True, use_container_width=True, height=min(420, 38 + 35 * max(len(table), 1)),
        column_config={
            "Row": st.column_config.NumberColumn("Row", format="%d", width="small"),
            "Label": st.column_config.TextColumn("Label", width="small"),
            "Attack score": st.column_config.ProgressColumn(
                "Attack score", min_value=0.0, max_value=1.0, format="%.3f",
                help="Raw model score, not a calibrated probability. Attack if score >= threshold.",
            ),
            "Risk score": st.column_config.NumberColumn("Risk score", format="%d", help="Attack score x 100, rounded. Display only."),
        },
    )
    st.caption(f"{len(table)} of {len(predictions)} rows shown.")


def _inspector(predictions: list[dict], features) -> None:
    ui.html(ui.section("Connection inspector", "Pick a row to see its label, its score and the 41 features the model received."))
    by_row = {p["row"]: p for p in predictions}
    default = max(predictions, key=lambda p: p["attack_probability"])["row"]
    rows = list(by_row)
    choice = st.selectbox(
        "Connection", rows, index=rows.index(default),
        format_func=lambda r: f"Row {r + 1}: {by_row[r]['label']}, score {by_row[r]['attack_probability']:.3f}",
    )
    p = by_row[choice]
    head = (
        '<div class="sx-inspect-head">'
        f"{ui.badge(p['label'])}"
        f'<div class="sx-metric"><small>Attack score</small>{p["attack_probability"]:.6f}</div>'
        f'<div class="sx-metric"><small>Risk score</small>{p["risk_score"]}</div>'
        f'<div class="sx-metric"><small>Row</small>{choice + 1}</div></div>'
    )
    groups_html = ""
    if features is not None and choice in features.index:
        groups = utils.group_features(features.loc[choice].to_dict())
        for name, items in groups.items():
            kv = "".join(f"<dt>{escape(str(k))}</dt><dd>{escape(str(v))}</dd>" for k, v in items)
            groups_html += f'<div class="sx-card sx-group"><h5>{escape(name)}</h5><dl class="sx-kv">{kv}</dl></div>'
        groups_html = f'<div class="sx-groups">{groups_html}</div>'
    ui.html(f'<div class="sx-card">{head}</div>{groups_html}')
    st.caption("Raw values from your file. Per-feature explanations (SHAP) are not available yet, so no reason is shown.")
