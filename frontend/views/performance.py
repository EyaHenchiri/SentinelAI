"""AI Performance page: real validation and KDDTest+ results from GET /metrics.

Owner: Person 2 (Full Stack). Every number comes from models/metrics.json as served by the API.
A null value is shown as "Not computed yet", never replaced by a guess.
"""

from html import escape

import streamlit as st

import charts
import data
import styles as ui
import theme as t
import utils


def render() -> None:
    result = data.metrics()
    with ui.section_container(0):
        ui.html(ui.section(
            "", "AI performance", "How well the model detects attacks",
            "Real results written by the training and evaluation scripts, read from the API (GET /metrics).",
            first=True,
        ))
        if result.kind != "ok":
            _error(result)
            return
        metrics = result.data
        mismatch = utils.model_mismatch(metrics, (st.session_state.get("scan") or {}).get("response"))
        if mismatch:
            ui.html(ui.notice("warn", "alert", "These metrics may not describe the model in use",
                              f"<p>{escape(mismatch)} Check MODELS_DIR on the API.</p>"))

    with ui.section_container(1):
        _selection(metrics)
    with ui.section_container(2):
        _final(metrics)
    with ui.section_container(3):
        _reading(metrics)


def _error(result) -> None:
    if result.kind == "no_model":
        body = (f"<p>{escape(str(result.detail or 'metrics.json is missing or unreadable.'))}</p>"
                "<p>Put <code>metrics.json</code> next to the model files (folder set by <code>MODELS_DIR</code>). "
                "No number is shown until then.</p>")
        ui.html(ui.notice("warn", "clock", "Metrics not available yet", body))
    elif result.kind in ("offline", "timeout"):
        ui.html(ui.notice("bad", "plug", "Start the API",
                          "<p>The metrics are served by the API. Start it with "
                          "<code>python -m uvicorn backend.main:app</code>.</p>"))
    else:
        ui.html(ui.notice("bad", "alert", "Unexpected API error",
                          f"<p>HTTP {result.status}: {escape(str(result.detail or 'no details'))}</p>"))


# --- 01 model selection (validation) ----------------------------------------------


def _selection(metrics: dict) -> None:
    ui.html(ui.section(
        "01", "Model selection", "Model selection (validation split)",
        "Three candidates trained on the same data, compared on the validation split. The best F1 was kept.",
        tag=ui.tag("validation", "Validation", "flask"),
    ))
    rows = utils.validation_comparison(metrics)
    if not rows:
        ui.html(ui.notice("info", "clock", utils.NOT_COMPUTED, "<p>metrics.json has no validation comparison.</p>"))
        return
    body = ""
    for r in rows:
        thr = f"{r['threshold']:g}" if utils.is_number(r["threshold"]) else utils.NOT_COMPUTED
        chosen = ui.tag("selected", "Selected", "check") if r["selected"] else '<span class="muted">Candidate</span>'
        cells = [utils.fmt_pct(r[k], 2) for k in ("f1", "recall", "false_positive_rate")]
        cells = [c if c != utils.NOT_COMPUTED else f'<span class="muted">{c}</span>' for c in cells]
        body += (
            f'<tr class="{"selected" if r["selected"] else ""}"><td>{escape(r["name"])}</td><td>{thr}</td>'
            + "".join(f"<td>{c}</td>" for c in cells)
            + f'<td style="text-align:right">{chosen}</td></tr>'
        )
    ui.html(
        '<div class="sx-card sx-table-wrap"><table class="sx-table"><thead><tr><th>Model</th><th>Threshold</th>'
        '<th>F1</th><th>Recall</th><th>FPR</th><th></th></tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
    )
    st.caption("Validation comes from the same distribution as training, so these scores are optimistic. "
               "The independent test below is the number to quote.")


# --- 02 final evaluation (KDDTest+) -----------------------------------------------


def _final(metrics: dict) -> None:
    b = utils.binary_metrics(metrics)
    model = utils.model_display_name(metrics.get("selected_model", "the selected model"))
    thr = metrics.get("threshold")
    n = f"{b['sample_count']:,} connections" if utils.is_number(b["sample_count"]) else "The test set"
    at = f" at threshold {thr:g}" if utils.is_number(thr) else ""
    ui.html(ui.section(
        "02", "Final evaluation", f"Final evaluation ({metrics.get('evaluated_on') or 'KDDTest+'})",
        f"{n} never seen during training or selection, scored once by the frozen {model}{at}.",
        tag=ui.tag("test", "Independent test", "target"),
    ))

    def pct(key: str) -> float | None:
        return b[key] * 100 if utils.is_number(b[key]) else None

    tiles = [
        ui.kpi_tile("total", "target", "Accuracy", pct("accuracy"), "rows labeled correctly", 1, "%"),
        ui.kpi_tile("total", "check", "Precision", pct("precision"), "Attack alerts that were real", 1, "%"),
        ui.kpi_tile("total", "radar", "Recall", pct("recall"), "attacks that were caught", 1, "%"),
        ui.kpi_tile("total", "activity", "F1 score", pct("f1"), "balance of precision and recall", 1, "%"),
        ui.kpi_tile("pct", "alert", "FPR", pct("false_positive_rate"),
                    "false positive rate: normal rows flagged", 2, "%"),
    ]
    with st.container(key="sx-kpis"):
        ui.animated_block(ui.kpi_strip(tiles), 158)

    cells = utils.confusion_cells(metrics)
    families = utils.family_recall(metrics)
    left, right = st.columns([3, 2], gap="medium") if families else (st.container(), None)
    with left:
        if cells:
            st.plotly_chart(charts.confusion_heatmap(cells), use_container_width=True, theme=None, config=t.PLOTLY_CONFIG)
        else:
            ui.html(ui.notice("info", "clock", "Confusion matrix: " + utils.NOT_COMPUTED,
                              "<p>metrics.json has no complete confusion matrix yet.</p>"))
    if right is not None:
        with right:
            st.plotly_chart(charts.family_recall_bars(families), use_container_width=True, theme=None,
                            config=t.PLOTLY_CONFIG)
            weak = [f["family"] for f in families if utils.is_number(f["recall"]) and f["recall"] < 0.5]
            if weak:
                st.caption(f"Recall below 50 % for {', '.join(weak)}: most of these attacks were missed on the test set.")


# --- 03 reading the numbers --------------------------------------------------------


def _reading(metrics: dict) -> None:
    ui.html(ui.section("03", "Reading the numbers", "What the errors mean and how the test was run"))
    cells = utils.confusion_cells(metrics)
    if cells:
        normal_total, attack_total = cells["tn"] + cells["fp"], cells["fn"] + cells["tp"]
        fp_fact = f" On the test set: <b>{cells['fp']:,}</b> of {normal_total:,} normal connections."
        fn_fact = f" On the test set: <b>{cells['fn']:,}</b> of {attack_total:,} attacks."
    else:
        fp_fact = fn_fact = ""
    errors = (
        f'<div class="sx-card sx-notice">{ui.icon("book", 22)}<div><h4>Two kinds of mistakes</h4>'
        '<dl class="sx-def">'
        f'<dt class="fp">FP</dt><dd><b>False alarm.</b> A normal connection flagged as Attack.{fp_fact}</dd>'
        f'<dt class="fn">FN</dt><dd><b>Missed attack.</b> An attack labeled Normal.{fn_fact}</dd></dl>'
        "<p><b>Why recall matters.</b> Recall is the share of attacks the model catches. "
        "A missed attack goes through silently, so an IDS needs high recall.</p>"
        "<p><b>Why the FPR matters too.</b> The false positive rate is the share of normal traffic flagged. "
        "Every false alarm costs analyst time, and too many of them bury the real alerts.</p></div></div>"
    )

    val = next((r for r in utils.validation_comparison(metrics) if r["selected"]), None)
    test_f1 = utils.binary_metrics(metrics)["f1"]
    gap = ""
    if val and utils.is_number(val["f1"]) and utils.is_number(test_f1):
        gap = (f"<li>Selected model F1: <b>{utils.fmt_pct(val['f1'])}</b> on validation, "
               f"<b>{utils.fmt_pct(test_f1)}</b> on KDDTest+.</li>")
    note = metrics.get("note")
    note_html = f"<p>{escape(str(note))}</p>" if note else ""
    when = str(metrics.get("evaluated_at") or "")[:10]
    when_html = f"<p>Evaluated on {escape(when)}.</p>" if when else ""
    method = (
        f'<div class="sx-card sx-notice">{ui.icon("flask", 22)}<div><h4>Methodology</h4><ul>'
        "<li>KDDTrain+ split 80/20 into train and validation, stratified by attack family, seed 42.</li>"
        "<li>Preprocessing and model are one scikit-learn pipeline, fitted on the train split only.</li>"
        "<li>Threshold chosen on validation: the highest F1 with an FPR of 1 % or less.</li>"
        "<li>KDDTest+ was used once, after the model and threshold were frozen.</li>"
        "<li>KDDTest+ contains attack types absent from training, so test scores are lower than validation.</li>"
        f"{gap}</ul>{note_html}{when_html}</div></div>"
    )
    ui.html(f'<div class="sx-duo">{errors}{method}</div>')
