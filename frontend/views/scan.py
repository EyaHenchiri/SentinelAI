"""Scan page: upload a CSV, call POST /predict, explore the results.

Owner: Person 2 (Full Stack). The screen's question: "Which connections in this file look like
attacks, and which need a review?" The title row answers it in one sentence; the Attack count is the
largest figure. With the hybrid detector each row has one of three statuses: Attack, Suspicious unknown
activity - needs review (amber, never shown as an attack), Normal. Without it (v1 fallback) the page
shows two statuses and hides what the detector would add. Results live in st.session_state.
Every visible text comes from i18n.t(); values written by the API (errors, actions) are shown as they are.
"""

from html import escape
from pathlib import Path

import streamlit as st

import api
import charts
import data
import demos
import styles as ui
import theme as t
import utils
from i18n import current_lang
from i18n import t as tr

SAMPLE_PATH = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "sample.csv"
STATUS_KEY = {"Attack": "status.attack", "Suspicious": "status.suspicious", "Normal": "status.normal"}
STATUS_GLYPH = {"Attack": "▲", "Suspicious": "◆", "Normal": "●"}
GROUP_KEY = {"Basic connection": "group.basic", "Content": "group.content",
             "Traffic (time-based, 2 s window)": "group.traffic", "Host-based (last 100 connections)": "group.host",
             "Other": "group.other"}
START_API = "<code>python -m uvicorn backend.main:app</code>"


def _mode() -> str:
    return st.session_state.get("theme_mode", t.DEFAULT_MODE)


def mode_pill(health) -> str:
    """Active model mode from /health, beside the page title."""
    if health.kind != "ok":
        return ui.pill("neutral", tr("mode.api_offline"), "x")
    text, kind, _ = utils.mode_info(health.data, current_lang())
    pill_kind = {"ok": "normal", "warn": "warning", "bad": "attack"}.get(kind, "neutral")
    return ui.pill(pill_kind, tr("mode.pill", mode=text), "shield")


def render() -> None:
    lang = current_lang()
    scan = st.session_state.get("scan")
    error = st.session_state.get("scan_error")
    health = data.health()
    if scan:
        r = scan["response"]
        kpis = utils.compute_kpis(r["summary"])
        counts = utils.status_counts(r["predictions"])
        sentence = escape(utils.scan_finding(kpis, scan["filename"], float(r["threshold"]), counts["suspicious"], lang))
    else:
        sentence = escape(tr("scan.intro"))
    ui.html(ui.title_row(tr("scan.title"), sentence, mode_pill(health)))
    if health.kind == "ok":
        text, kind, reason = utils.mode_info(health.data, lang)
        if kind == "warn" and reason:
            ui.html(ui.notice("warn", "alert", tr("mode.notice_title", mode=text),
                              f"<p>{escape(reason)}</p><p>{escape(tr('mode.notice_body'))}</p>"))

    _upload_panel()
    _demo_panel()
    _error_panel(error)
    if scan:
        _results(scan)
    elif not error:
        ui.html(ui.empty_state(tr("scan.empty.title"), tr("scan.empty.body")))


# --- upload -----------------------------------------------------------------------


def _upload_panel() -> None:
    with st.container(key="sx-upload"):
        left, right = st.columns([3, 1], gap="medium", vertical_alignment="center")
        with left:
            ui.widget_label(tr("scan.upload_label"))
            uploaded = st.file_uploader("Connection records (CSV)", type=["csv"], label_visibility="collapsed")
            st.caption(tr("scan.upload_help"))
        with right:
            clicked = st.button(tr("scan.analyze"), type="primary", disabled=uploaded is None, use_container_width=True)
            if SAMPLE_PATH.is_file():
                st.download_button(tr("scan.sample"), data=SAMPLE_PATH.read_bytes(), file_name="sentinelai_sample.csv",
                                   mime="text/csv", use_container_width=True, help=tr("scan.sample_help"))
    if clicked and uploaded is not None:
        _analyze(uploaded.name, uploaded.getvalue())
        st.rerun()  # redraw the title row with the new finding


def _demo_panel() -> None:
    """One button per entry of demos.DEMO_DATASETS; a click scans the file through the API."""
    ui.html(ui.section(tr("demo.title"), tr("demo.sub")))
    columns = st.columns(3, gap="medium")
    clicked = None
    for i, entry in enumerate(demos.DEMO_DATASETS):
        with columns[i % 3]:
            with st.container(key=f"sx-demo-{entry['kind']}-{entry['key']}"):
                if st.button(tr(f"demo.{entry['key']}.label"), use_container_width=True):
                    clicked = entry
                st.caption(tr(f"demo.{entry['key']}.desc"))
    if clicked is not None:
        _analyze(*demos.dataset_bytes(clicked))
        st.rerun()


def _analyze(filename: str, raw: bytes) -> None:
    with st.spinner(tr("scan.spinner")):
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
    """One card per error. The title is translated; the API's own message is shown as it is."""
    if result is None:
        return
    if result.kind == "invalid":
        body = f"<p>{escape(tr('err.invalid.body'))}</p>"
        ui.html(ui.notice("bad", "alert", tr("err.invalid.title"),
                          body + ui.bullet_list(utils.humanize_errors(result.detail))))
    elif result.kind == "too_large":
        ui.html(ui.notice("bad", "file", tr("err.too_large.title"),
                          f"<p>{escape(str(result.detail))}</p><p>{escape(tr('err.too_large.body'))}</p>"))
    elif result.kind == "no_model":
        reason = ""
        health = data.health()
        if health.kind == "ok" and health.data.get("model_error"):
            reason = f"<p>{escape(tr('err.no_model.reason'))} {escape(str(health.data['model_error']))}</p>"
        ui.html(ui.notice("warn", "alert", tr("err.no_model.title"),
                          f"<p>{escape(str(result.detail or tr('err.no_model.default')))}</p>{reason}"))
    elif result.kind == "offline":
        url = f"<code>{escape(api.api_url())}</code>"
        ui.html(ui.notice("bad", "plug", tr("err.offline.title"),
                          f"<p>{escape(tr('err.offline.body', url='{url}')).replace('{url}', url)} {START_API}</p>"))
    elif result.kind == "timeout":
        ui.html(ui.notice("warn", "clock", tr("err.timeout.title"), f"<p>{escape(tr('err.timeout.body'))}</p>"))
    else:
        detail = escape(str(result.detail or tr("err.no_details")))
        ui.html(ui.notice("bad", "alert", tr("err.unexpected.title"),
                          f"<p>HTTP {result.status}: {detail}. {escape(tr('err.unexpected.body'))}</p>"))


# --- results ----------------------------------------------------------------------


def export_buttons(analysis_id: int, key: str) -> None:
    """Export CSV / Export PDF from GET /export/{id}, in the interface language. Shared with History."""
    lang = current_lang()
    c1, c2 = st.columns(2)
    for col, fmt, label, mime in ((c1, "csv", tr("common.export_csv"), "text/csv"),
                                  (c2, "pdf", tr("common.export_pdf"), "application/pdf")):
        result = data.export(analysis_id, fmt, lang)
        with col:
            if result.kind == "ok":
                st.download_button(label, data=result.content,
                                   file_name=f"sentinelai_analysis_{analysis_id}_{lang}.{fmt}",
                                   mime=mime, use_container_width=True, key=f"{key}-{fmt}")
            else:
                st.button(label, disabled=True, use_container_width=True, key=f"{key}-{fmt}",
                          help=tr("common.export_unavailable", reason=result.kind))


def _results(scan: dict) -> None:
    resp, features = scan["response"], scan["features"]
    predictions, threshold = resp["predictions"], float(resp["threshold"])
    kpis = utils.compute_kpis(resp["summary"])
    counts = utils.status_counts(predictions)
    mode = _mode()

    head, actions = st.columns([5, 3], vertical_alignment="bottom")
    with head:
        ui.html(ui.section(tr("scan.overview"), tr("scan.overview_sub", id=resp["analysis_id"], file=scan["filename"],
                                                   model=resp["model"], threshold=f"{threshold:g}")))
    with actions:
        export_buttons(int(resp["analysis_id"]), "scan-export")
    if counts["suspicious"] is None:
        why = tr("kpi.suspicious_off") if utils.has_statuses(predictions) else tr("kpi.suspicious_na")
        review = ui.kpi(tr("status.suspicious"), "—", note=why)
    else:
        review = ui.kpi(tr("status.suspicious"), f"{counts['suspicious']:,}", note=tr("kpi.suspicious_note"),
                        review=counts["suspicious"] > 0)
    ui.html(ui.kpi_strip([
        ui.kpi(tr("status.attack"), f"{counts['attack']:,}", note=tr("kpi.attack_note"), lead=True,
               bad=counts["attack"] > 0),
        review,
        ui.kpi(tr("status.normal"), f"{counts['normal']:,}",
               note=tr("kpi.normal_note") if counts["suspicious"] is not None else tr("kpi.normal_note_v1")),
        ui.kpi(tr("common.connections"), f"{counts['total']:,}", note=tr("kpi.connections_note")),
        ui.kpi(tr("common.attack_share"), f"{kpis['attack_pct']:.1f}", "%", note=tr("kpi.share_note")),
    ]))

    tape_col, hist_col = st.columns([2, 1], gap="medium")
    with tape_col:
        rows, scores, statuses = utils.tape_points(predictions)
        ui.html(ui.section(tr("scan.tape"), tr("scan.tape_sub")))
        st.plotly_chart(charts.connection_tape(rows, scores, statuses, threshold, mode), use_container_width=True,
                        theme=None, config=t.PLOTLY_CONFIG)
    with hist_col:
        ui.html(ui.section(tr("scan.dist"), tr("scan.dist_sub")))
        st.plotly_chart(charts.score_histogram([p["attack_probability"] for p in predictions],
                                               [utils.STATUS_SHORT[utils.status_of(p)] for p in predictions],
                                               threshold, mode),
                        use_container_width=True, theme=None, config=t.PLOTLY_CONFIG)

    _attack_surface(predictions, features)
    _results_table(predictions, features)
    _inspector(predictions, features, threshold)


def _attack_surface(predictions: list[dict], features) -> None:
    ui.html(ui.section(tr("scan.surface"), tr("scan.surface_sub")))
    attack_total = sum(utils.status_of(p) == utils.DETECTED for p in predictions)
    if not attack_total:
        ui.html(ui.notice("info", "check", tr("scan.no_attack.title"), f"<p>{escape(tr('scan.no_attack.body'))}</p>"))
        return
    blocks = []
    families = utils.family_counts(predictions)
    if families:
        items = [(tr("common.not_identified") if name == "Not identified" else name, float(n), f"{n:,}",
                  f"{100 * n / attack_total:.0f} %") for name, n in families]
        blocks.append(f"<h4>{escape(tr('common.attack_family'))}</h4>"
                      + ui.bar_list(items, scale=float(max(n for _, n in families))))
    if features is not None:
        for name, key in (("protocol_type", "scan.protocol"), ("service", "scan.service"), ("flag", "scan.flag")):
            table = utils.attack_surface(predictions, features, name, top=6)
            if table.empty:
                continue
            items = [(str(v), float(c), f"{int(c):,}", f"{100 * c / attack_total:.0f} %")
                     for v, c in zip(table["value"], table["count"])]
            blocks.append(f"<h4>{escape(tr(key))}</h4>" + ui.bar_list(items, scale=float(table["count"].max())))
    if not blocks:
        ui.html(ui.notice("info", "info", tr("scan.not_available.title"),
                          f"<p>{escape(tr('scan.not_available.body'))}</p>"))
        return
    ui.html(ui.panel(ui.columns(blocks)))


def _results_table(predictions: list[dict], features) -> None:
    ui.html(ui.section(tr("scan.table"), tr("scan.table_sub")))
    f_col, s_col = st.columns(2)
    options = (["All", "Attack", "Suspicious", "Normal"] if utils.novelty_checked(predictions)
               else ["All", "Attack", "Normal"])
    with f_col:
        ui.widget_label(tr("scan.show"))
        start = ui.kept("table_filter", "All")
        label = st.segmented_control(
            "Show", options, default=start if start in options else "All", key=ui.lang_key("table_filter"),
            label_visibility="collapsed",
            format_func=lambda o: tr("filter.all") if o == "All" else tr(STATUS_KEY[o]),
        ) or "All"
        ui.keep("table_filter", label)
    with s_col:
        ui.widget_label(tr("scan.sort"))
        sort = st.segmented_control(
            "Sort by", ["score", "row"], default=ui.kept("table_sort", "score"), key=ui.lang_key("table_sort"),
            label_visibility="collapsed",
            format_func=lambda o: tr("sort.score") if o == "score" else tr("sort.row"),
        ) or "score"
        ui.keep("table_sort", sort)
    table = utils.filter_and_sort(utils.build_results_table(predictions, features), label, sort)
    p = t.palette(_mode())
    colour = {tr(STATUS_KEY[k]): p[role] for k, role in (("Attack", "attack"), ("Suspicious", "suspicious"),
                                                         ("Normal", "normal"))}
    shown = table.assign(Status=[f"{STATUS_GLYPH[s]} {tr(STATUS_KEY[s])}" for s in table["Status"]])
    if "Family" in shown:
        shown["Family"] = shown["Family"].replace({"Not identified": tr("common.not_identified")})
    styled = shown.style.map(lambda v: f"color: {colour.get(str(v).split(' ', 1)[-1], p['text'])}", subset=["Status"])
    st.dataframe(
        styled, hide_index=True, use_container_width=True, height=min(420, 38 + 35 * max(len(table), 1)),
        column_config={  # data columns keep their internal names; headers follow the language
            "Row": st.column_config.NumberColumn(tr("common.row"), format="%d", width="small"),
            "Status": st.column_config.TextColumn(tr("common.status"), width="small"),
            "Detection score": st.column_config.ProgressColumn(
                tr("common.detection_score"), min_value=0.0, max_value=1.0, format="%.3f", help=tr("scan.score_help"),
            ),
            "Risk score": st.column_config.NumberColumn(tr("common.risk_score"), format="%d", help=tr("scan.risk_help")),
            "Family": st.column_config.TextColumn(tr("common.family")),
        },
    )
    st.caption(tr("scan.rows_shown", shown=f"{len(table):,}", total=f"{len(predictions):,}"))


def _inspector(predictions: list[dict], features, threshold: float) -> None:
    lang = current_lang()
    ui.html(ui.section(tr("insp.title"), tr("insp.sub")))
    by_row = {p["row"]: p for p in predictions}
    rank = {utils.DETECTED: 0, utils.SUSPICIOUS: 1, utils.NORMAL_ACTIVITY: 2}
    default = min(predictions, key=lambda p: (rank[utils.status_of(p)], -p["attack_probability"]))["row"]
    rows = list(by_row)
    start = ui.kept("inspect_row", default)
    if start not in by_row:  # a new scan: start on the strongest alert
        start = default
    ui.widget_label(tr("insp.connection"))
    choice = st.selectbox(
        "Connection", rows, index=rows.index(start), key=ui.lang_key(f"inspect_row_{len(rows)}_{default}"),
        label_visibility="collapsed",
        format_func=lambda r: tr("insp.option", row=r + 1, status=tr(STATUS_KEY[utils.STATUS_SHORT[utils.status_of(by_row[r])]]),
                                 score=f"{by_row[r]['attack_probability']:.3f}"),
    )
    ui.keep("inspect_row", choice)
    p = by_row[choice]

    flags: dict[str, str] = {}
    baseline_size = 0
    row_values = None
    if features is not None and choice in features.index:
        row_values = features.loc[choice].to_dict()
        baseline = utils.normal_baseline(predictions, features, choice)
        baseline_size = len(baseline)
        flags = utils.unusual_features(row_values, baseline, lang=lang)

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
        title = tr(GROUP_KEY[name]) if name in GROUP_KEY else name
        groups += f'<div class="sx-group"><h4>{escape(title)}</h4><dl class="sx-kv">{kv}</dl></div>'
    ui.html(f'<div class="sx-groups">{groups}</div>')
    note = tr("insp.marked") if baseline_size >= 5 else escape(tr("insp.too_few", n=baseline_size))
    ui.html(f'<div class="sx-legend">{ui.icon("info", 14)}<span>{note}</span></div>')


def _alert_details(p: dict) -> str:
    """Why this row is an alert: source, family, action, SHAP top 5 (each only if the API sent it)."""
    suspicious = utils.status_of(p) == utils.SUSPICIOUS
    family = p.get("attack_category") or "—"
    facts = ui.kv([
        (tr("common.status"), ui.status_pill(utils.status_of(p), short=True)),
        (tr("insp.source"), escape(utils.source_text(p.get("detection_source"), current_lang()))),
        (tr("insp.family"), escape(family) if not suspicious else escape(tr("insp.family_suspicious"))),
        (tr("common.recommended_action"), escape(p.get("recommended_action") or "—")),
    ])
    if suspicious:
        facts += f"<p style='margin-top:10px'>{escape(tr('insp.suspicious_note'))}</p>"
    items = utils.shap_items(p.get("top_features"))
    if items:
        why = (f"<h4>{escape(tr('insp.shap_title'))}</h4>" + ui.shap_bars(items)
               + f"<p style='margin-top:10px'>{escape(tr('insp.shap_note'))}</p>")
    else:
        why = f"<h4>{escape(tr('insp.no_shap_title'))}</h4><p>{escape(tr('insp.no_shap'))}</p>"
    return f'<div class="sx-panel sx-alert"><div>{facts}</div><div>{why}</div></div>'


def _inspect_head(p: dict, threshold: float, choice: int, flags: dict, has_features: bool) -> str:
    score = float(p["attack_probability"])
    status = utils.status_of(p)
    kind = {utils.DETECTED: "attack", utils.SUSPICIOUS: "suspicious"}.get(status, "normal")
    th = max(0.0, min(1.0, threshold)) * 100
    scorebar = (
        f'<div><div class="sx-score-top"><span>{escape(tr("common.detection_score"))}</span><b>{score:.4f}</b></div>'
        f'<div class="sx-track"><div class="sx-fill {kind}" style="width:{score * 100:.2f}%"></div>'
        f'<div class="sx-mark" style="left:{th:.2f}%"></div></div>'
        f'<div class="sx-scale"><span style="left:0">0</span><span class="th" style="left:{th:.2f}%">'
        f'{escape(tr("common.threshold_mark", value=f"{threshold:g}"))}</span>'
        '<span style="left:100%">1</span></div></div>'
    )
    unusual = (f'<div class="sx-fact{" warn" if flags else ""}"><span>{escape(tr("insp.unusual"))}</span>'
               f'<b>{len(flags)}</b></div>' if has_features else "")
    facts = (f'<div class="sx-facts"><div class="sx-fact"><span>{escape(tr("common.row"))}</span><b>{choice + 1:,}</b></div>'
             f'<div class="sx-fact"><span>{escape(tr("common.risk_score"))}</span><b>{int(p["risk_score"])}</b></div>'
             f"{unusual}</div>")
    return f'<div class="sx-panel sx-inspect">{ui.status_pill(status, big=True)}{scorebar}{facts}</div>'
