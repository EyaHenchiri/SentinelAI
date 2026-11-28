"""AI performance page: real validation, KDDTest+ and KDDTest-21 results from GET /metrics.

Owner: Person 2 (Full Stack). The screen's question: "How well does the frozen model catch attacks
on data it never saw?" It is answered first (KDDTest+), then the stress test, then how the model
was chosen. Every number comes from models/metrics.json; null shows as "Not computed yet".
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
    if result.kind != "ok":
        ui.html(ui.title_row("AI performance", "Results of the trained model on held-out data."))
        _error(result)
        return
    metrics = result.data
    ui.html(ui.title_row("AI performance", escape(utils.performance_finding(metrics))))
    mismatch = utils.model_mismatch(metrics, (st.session_state.get("scan") or {}).get("response"))
    if mismatch:
        ui.html(ui.notice("warn", "alert", "These results may not describe the model in use",
                          f"<p>{escape(mismatch)} Check MODELS_DIR on the API.</p>"))
    _final(metrics)
    _stress(metrics)
    _selection(metrics)
    _reading(metrics)


def _error(result) -> None:
    if result.kind == "no_model":
        ui.html(ui.notice("warn", "clock", "No results yet",
                          f"<p>{escape(str(result.detail or 'metrics.json is missing or unreadable.'))}</p>"
                          "<p>Put <code>metrics.json</code> next to the model files (<code>MODELS_DIR</code>). "
                          "No number is shown until then.</p>"))
    elif result.kind in ("offline", "timeout"):
        ui.html(ui.notice("bad", "plug", "The API is not running",
                          "<p>Results are served by the API. Start it: <code>python -m uvicorn backend.main:app</code></p>"))
    else:
        ui.html(ui.notice("bad", "alert", "Unexpected API error",
                          f"<p>HTTP {result.status}: {escape(str(result.detail or 'no details'))}</p>"))


def _metric_strip(m: dict, lead: str = "recall") -> str:
    def cell(key: str, label: str, note: str, digits: int = 1) -> str:
        v = m.get(key)
        value = f"{v * 100:.{digits}f}" if utils.is_number(v) else None
        return ui.kpi(label, value, "%" if value else "", note=note, lead=key == lead)

    return ui.kpi_strip([
        cell("recall", "Recall", "attacks caught"),
        cell("false_positive_rate", "False positive rate", "normal rows flagged", 2),
        cell("precision", "Precision", "alerts that were real"),
        cell("f1", "F1", "precision and recall together"),
        cell("accuracy", "Accuracy", "rows labeled correctly"),
    ])


def _final(metrics: dict) -> None:
    b = utils.binary_metrics(metrics)
    model = utils.model_display_name(metrics.get("selected_model", "the selected model"))
    thr = metrics.get("threshold")
    n = f"{b['sample_count']:,} connections" if utils.is_number(b["sample_count"]) else "Connections"
    at = f" at threshold {thr:g}" if utils.is_number(thr) else ""
    ui.html(ui.section(
        f"Final evaluation on {metrics.get('evaluated_on') or 'KDDTest+'}",
        f"{n} never seen in training or selection, scored once by the frozen {model}{at}.",
        ui.pill("normal", "Independent test", "check"),
    ))
    ui.html(_metric_strip(b))

    cells = utils.confusion_cells(metrics)
    families = utils.family_recall(metrics)
    left, right = st.columns([1, 1], gap="medium")
    with left:
        if cells:
            st.plotly_chart(charts.confusion_heatmap(cells, st.session_state.get("theme_mode", t.DEFAULT_MODE)),
                            use_container_width=True, theme=None, config=t.PLOTLY_CONFIG)
        else:
            ui.html(ui.notice("info", "clock", "Confusion matrix: " + utils.NOT_COMPUTED,
                              "<p>metrics.json has no complete confusion matrix.</p>"))
    with right:
        if families:
            items = []
            for f in families:
                r = f["recall"]
                support = f"{f['support']:,} rows" if utils.is_number(f.get("support")) else ""
                items.append((f["family"], r if utils.is_number(r) else 0.0, utils.fmt_pct(r), support))
            weak = [f["family"] for f in families if utils.is_number(f["recall"]) and f["recall"] < 0.5]
            note = (f"<p>Below 50 % for {escape(', '.join(weak))}: most of these attacks were missed.</p>" if weak else "")
            ui.html(ui.panel(ui.bar_list(items, 1.0, kind="hue") + note, "Recall by attack family",
                             "share of each family's test rows caught"))
        else:
            ui.html(ui.notice("info", "clock", "Recall by family: " + utils.NOT_COMPUTED,
                              "<p>metrics.json has no family breakdown.</p>"))


def _stress(metrics: dict) -> None:
    m = utils.stress_metrics(metrics)
    if m is None:
        return
    n = f"{m['sample_count']:,} connections" if utils.is_number(m["sample_count"]) else "A subset"
    ui.html(ui.section(
        "Stress test on KDDTest-21",
        f"{n}. Harder subset, evaluated once after freezing, never used for tuning.",
        ui.pill("warning", "Stress test", "alert"),
    ))
    ui.html(_metric_strip(m))


def _selection(metrics: dict) -> None:
    ui.html(ui.section("Model selection on the validation split",
                       "Three candidates trained on the same data; the best F1 with at most 1 % false positives won.",
                       ui.pill("neutral", "Validation")))
    rows = utils.validation_comparison(metrics)
    if not rows:
        ui.html(ui.notice("info", "clock", utils.NOT_COMPUTED, "<p>metrics.json has no validation comparison.</p>"))
        return
    body = ""
    for r in rows:
        thr = f"{r['threshold']:g}" if utils.is_number(r["threshold"]) else "—"
        cells = [utils.fmt_pct(r[k], 2) if utils.is_number(r[k]) else "—" for k in ("f1", "recall", "false_positive_rate")]
        name = f"<span>{escape(r['name'])}</span>"
        chosen = ui.pill("normal", "Selected", "check") if r["selected"] else ""
        body += (f'<tr class="{"selected" if r["selected"] else ""}"><td>{name}</td><td>{thr}</td>'
                 + "".join(f"<td>{c}</td>" for c in cells) + f"<td>{chosen}</td></tr>")
    ui.html(ui.panel(
        '<table class="sx-table"><thead><tr><th>Model</th><th>Threshold</th><th>F1</th><th>Recall</th>'
        f"<th>False positive rate</th><th></th></tr></thead><tbody>{body}</tbody></table>"
        "<p style='margin-top:12px'>Validation comes from the same distribution as training, so these scores are "
        "optimistic. Quote the independent test above.</p>"
    ))


def _reading(metrics: dict) -> None:
    ui.html(ui.section("How to read these results"))
    cells = utils.confusion_cells(metrics)
    if cells:
        fp_fact = f" On KDDTest+: <b>{cells['fp']:,}</b> of {cells['tn'] + cells['fp']:,} normal connections."
        fn_fact = f" On KDDTest+: <b>{cells['fn']:,}</b> of {cells['fn'] + cells['tp']:,} attacks."
    else:
        fp_fact = fn_fact = ""
    errors = (
        '<dl class="sx-def">'
        f'<dt>{ui.pill("warning", "FP")}</dt><dd><b>False alarm.</b> A normal connection flagged as Attack.{fp_fact}</dd>'
        f'<dt>{ui.pill("attack", "FN")}</dt><dd><b>Missed attack.</b> An attack labeled Normal.{fn_fact}</dd></dl>'
        "<p><b>Recall</b> is the share of attacks caught. A missed attack goes through silently, so an "
        "intrusion detector needs high recall.</p>"
        "<p><b>The false positive rate</b> is the share of normal traffic flagged. Every false alarm costs "
        "analyst time, and too many of them bury the real alerts.</p>"
    )
    val = next((r for r in utils.validation_comparison(metrics) if r["selected"]), None)
    test_f1 = utils.binary_metrics(metrics)["f1"]
    gap = ""
    if val and utils.is_number(val["f1"]) and utils.is_number(test_f1):
        gap = (f"<li>Selected model F1: <b>{utils.fmt_pct(val['f1'])}</b> on validation, "
               f"<b>{utils.fmt_pct(test_f1)}</b> on KDDTest+.</li>")
    when = str(metrics.get("evaluated_at") or "")[:10]
    method = (
        "<ul>"
        "<li>KDDTrain+ split 80/20 into train and validation, stratified by attack family, seed 42.</li>"
        "<li>Preprocessing and model are one scikit-learn pipeline, fitted on the train split only.</li>"
        "<li>Threshold chosen on validation: the highest F1 with a false positive rate of 1 % or less.</li>"
        "<li>KDDTest+ was used once, after the model and the threshold were frozen.</li>"
        "<li>KDDTest+ contains attack types absent from training, so test scores are lower than validation.</li>"
        f"{gap}</ul>"
        + (f"<p style='margin-top:10px'>{escape(str(metrics['note']))}</p>" if metrics.get("note") else "")
        + (f"<p>Evaluated on {escape(when)}.</p>" if when else "")
    )
    ui.html(f'<div class="sx-duo">{ui.panel(errors, "Two kinds of mistakes")}{ui.panel(method, "Methodology")}</div>')
