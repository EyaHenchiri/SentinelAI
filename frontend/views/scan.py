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
    with ui.section_container(0):
        ui.html(ui.section(
            "", "Scan", "Scan network connections",
            "Upload connection records in NSL-KDD format. The model classifies each row Normal or Attack.",
            first=True,
        ))
        _upload_panel()
        _error_panel(st.session_state.get("scan_error"))

    scan = st.session_state.get("scan")
    if scan:
        _results(scan)
    elif not st.session_state.get("scan_error"):
        with ui.section_container(1):
            ui.html(ui.empty_state(
                "No scan yet",
                "Choose a CSV file above and press Analyze. The threat level, charts and the connection "
                "inspector appear here.",
            ))


# --- upload -----------------------------------------------------------------------


def _upload_panel() -> None:
    with st.container(key="sx-upload"):
        left, right = st.columns([3, 1], gap="medium", vertical_alignment="center")
        with left:
            uploaded = st.file_uploader("Connection records (CSV)", type=["csv"], label_visibility="collapsed")
            ui.html(
                '<p class="sx-format"><b>Expected format.</b> A header row with the 41 NSL-KDD feature names, '
                "any order. <code>label</code> and <code>difficulty</code> are ignored. Max 10 MB, 50,000 rows.</p>"
            )
        with right:
            clicked = st.button("Analyze", type="primary", icon=":material/radar:", disabled=uploaded is None,
                                use_container_width=True)
            if SAMPLE_PATH.is_file():
                st.download_button(
                    "Sample CSV", data=SAMPLE_PATH.read_bytes(), file_name="sentinelai_sample.csv",
                    mime="text/csv", icon=":material/download:", use_container_width=True,
                    help="Download a 20-row demo file to try the scanner.",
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

    with ui.section_container(1):
        head, export = st.columns([4, 1], vertical_alignment="bottom")
        with head:
            ui.html(ui.section(
                "01", "Overview", f"Results for {scan['filename']}",
                f"Analysis {resp['analysis_id']}, model {resp['model']}, threshold {threshold:g}.",
            ))
        with export:
            st.download_button(
                "Export CSV", data=utils.export_results_csv(predictions, features),
                file_name=f"sentinelai_analysis_{resp['analysis_id']}.csv", mime="text/csv",
                icon=":material/download:", use_container_width=True, help="All rows with label, score and features.",
            )
        _overview(kpis)

    with ui.section_container(2):
        ui.html(ui.section("02", "Distribution", "How the scores split",
                           "Each row gets an Attack score. At or above the threshold it is labeled Attack."))
        donut_col, hist_col = st.columns([2, 3], gap="medium")
        with donut_col:
            st.plotly_chart(charts.label_donut(kpis["normal"], kpis["attack"]), use_container_width=True,
                            theme=None, config=t.PLOTLY_CONFIG)
        with hist_col:
            scores = [p["attack_probability"] for p in predictions]
            st.plotly_chart(charts.score_histogram(scores, threshold), use_container_width=True,
                            theme=None, config=t.PLOTLY_CONFIG)

    with ui.section_container(3):
        _attack_surface(predictions, features)
    with ui.section_container(4):
        _results_table(predictions, features)
    with ui.section_container(5):
        _inspector(predictions, features, threshold)


def _overview(kpis: dict) -> None:
    _, band_label, band_color = utils.gauge_band(kpis["attack_pct"], t.GAUGE_BANDS)
    tiles = [
        ui.kpi_tile("total", "list", "Total connections", kpis["total"], "rows analyzed"),
        ui.kpi_tile("normal", "shield_check", "Normal", kpis["normal"], "score below the threshold"),
        ui.kpi_tile("attack", "alert", "Attack", kpis["attack"], "score at or above the threshold",
                    glow=kpis["attack"] > 0),
        ui.kpi_tile("pct", "percent", "Attack share", kpis["attack_pct"], "of all rows", decimals=1, unit="%"),
    ]
    with st.container(key="sx-overview"):
        ui.animated_block(ui.overview_grid(ui.gauge_tile(kpis["attack_pct"], band_label, band_color), tiles), 330)


def _attack_surface(predictions: list[dict], features) -> None:
    ui.html(ui.section(
        "03", "Attack surface", "Where the Attack rows come from",
        "Most frequent protocols, services and connection flags among the rows classified Attack, read from your file.",
    ))
    if features is None:
        st.caption("The uploaded file could not be re-read for this view.")
        return
    if not any(p["label"] == "Attack" for p in predictions):
        ui.html(ui.notice("info", "shield_check", "No connection classified Attack",
                          "<p>There is nothing to break down for this file.</p>"))
        return
    specs = [("protocol_type", "Protocol"), ("service", "Service"), ("flag", "Flag")]
    tables = [utils.attack_surface(predictions, features, name) for name, _ in specs]
    rows = max(len(d) for d in tables)  # same height for the three cards
    for col, (_, title), data in zip(st.columns(3, gap="medium"), specs, tables):
        with col:
            st.plotly_chart(charts.surface_bars(data["value"].tolist(), data["count"].tolist(), title, rows),
                            use_container_width=True, theme=None, config=t.PLOTLY_CONFIG)


def _results_table(predictions: list[dict], features) -> None:
    ui.html(ui.section("04", "Connections", "Every scored row",
                       "Each row of your file with its label and Attack score. Rows are counted from 1."))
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


def _inspector(predictions: list[dict], features, threshold: float) -> None:
    ui.html(ui.section("05", "Inspector", "Connection inspector",
                       "Pick a row to see its label, its score and the 41 features the model received."))
    by_row = {p["row"]: p for p in predictions}
    default = max(predictions, key=lambda p: p["attack_probability"])["row"]
    rows = list(by_row)
    choice = st.selectbox(
        "Connection", rows, index=rows.index(default),
        format_func=lambda r: f"Row {r + 1}: {by_row[r]['label']}, score {by_row[r]['attack_probability']:.3f}",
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

    if row_values is not None:
        cards = ""
        for name, items in utils.group_features(row_values).items():
            kv = ""
            for k, v in items:
                if k in flags:
                    kv += (f'<dt class="unusual">{escape(str(k))}</dt><dd class="unusual">▲ {escape(str(v))}'
                           f'</dd><dd class="why">{escape(flags[k])}</dd>')
                else:
                    kv += f"<dt>{escape(str(k))}</dt><dd>{escape(str(v))}</dd>"
            cards += f'<div class="sx-card sx-group"><h5>{escape(name)}</h5><dl class="sx-kv">{kv}</dl></div>'
        ui.html(f'<div class="sx-groups">{cards}</div>')
        if baseline_size >= 5:
            note = ("<b>▲ Amber</b> marks values far from the Normal rows of this file. "
                    "Compared with Normal rows in this file — not a model explanation.")
        else:
            note = (f"Only {baseline_size} other Normal rows in this file, too few to highlight unusual values "
                    "(5 needed).")
        ui.html(f'<div class="sx-legend">{ui.icon("activity", 14)}<span>{note}</span></div>')
    st.caption("Raw values from your file. Per-feature model explanations (SHAP) are not available yet.")


def _inspect_head(p: dict, threshold: float, choice: int, flags: dict, has_features: bool) -> str:
    score = float(p["attack_probability"])
    kind = "attack" if p["label"] == "Attack" else "normal"
    th = max(0.0, min(1.0, threshold)) * 100
    scorebar = (
        '<div class="sx-scorebar"><div class="sx-scorebar-top"><span>Attack score</span>'
        f"<b>{score:.4f}</b></div>"
        f'<div class="sx-track"><div class="sx-fill {kind}" style="width:{score * 100:.2f}%"></div>'
        f'<div class="sx-mark" style="left:calc({th:.2f}% - 1px)" title="threshold {threshold:g}"></div></div>'
        f'<div class="sx-scale"><span style="left:0">0</span><span class="th" style="left:{th:.2f}%">threshold {threshold:g}</span>'
        '<span style="left:100%">1</span></div></div>'
    )
    differ = (f'<div class="sx-fact amber"><small>Unusual values</small>{len(flags)}</div>' if has_features else "")
    facts = (
        f'<div class="sx-facts"><div class="sx-fact"><small>Row</small>{choice + 1}</div>'
        f'<div class="sx-fact"><small>Risk score</small>{int(p["risk_score"])}</div>{differ}</div>'
    )
    return f'<div class="sx-card sx-inspect {kind}">{ui.badge(p["label"], big=True)}{scorebar}{facts}</div>'
