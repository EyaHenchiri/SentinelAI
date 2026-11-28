"""AI performance page: real validation, KDDTest+ and KDDTest-21 results from GET /metrics.

Owner: Person 2 (Full Stack). The screen's question: "How well does the frozen model catch attacks
on data it never saw?" It is answered first (KDDTest+), then the stress test, then how the model
was chosen. Every number comes from models/metrics.json; null shows as "Not computed yet".
Every visible text comes from i18n.t(); metrics.json's own "note" is shown as written.
"""

from html import escape

import streamlit as st

import charts
import data
import styles as ui
import theme as t
import utils
from i18n import current_lang
from i18n import t as tr

START_API = "<code>python -m uvicorn backend.main:app</code>"


def render() -> None:
    lang = current_lang()
    result = data.metrics()
    if result.kind != "ok":
        ui.html(ui.title_row(tr("perf.title"), escape(tr("perf.intro"))))
        _error(result)
        return
    metrics = result.data
    ui.html(ui.title_row(tr("perf.title"), escape(utils.performance_finding(metrics, lang))))
    mismatch = utils.model_mismatch(metrics, (st.session_state.get("scan") or {}).get("response"), lang)
    if mismatch:
        ui.html(ui.notice("warn", "alert", tr("perf.mismatch.title"),
                          f"<p>{escape(mismatch)} {escape(tr('perf.mismatch.hint'))}</p>"))
    _final(metrics)
    _stress(metrics)
    _selection(metrics)
    _reading(metrics)


def _error(result) -> None:
    if result.kind == "no_model":
        ui.html(ui.notice("warn", "clock", tr("perf.no_results.title"),
                          f"<p>{escape(str(result.detail or ''))}</p><p>{escape(tr('perf.no_results.body'))}</p>"))
    elif result.kind in ("offline", "timeout"):
        ui.html(ui.notice("bad", "plug", tr("err.offline.title"), f"<p>{escape(tr('perf.offline.body'))} {START_API}</p>"))
    else:
        ui.html(ui.notice("bad", "alert", tr("err.unexpected.title"),
                          f"<p>HTTP {result.status}: {escape(str(result.detail or tr('err.no_details')))}</p>"))


def _metric_strip(m: dict, lead: str = "recall") -> str:
    def cell(key: str, label: str, note: str, digits: int = 1) -> str:
        v = m.get(key)
        value = f"{v * 100:.{digits}f}" if utils.is_number(v) else None
        if value is None:
            return ui.kpi(tr(label), "—", note=tr("common.not_computed"))
        return ui.kpi(tr(label), value, "%", note=tr(note), lead=key == lead)

    return ui.kpi_strip([
        cell("recall", "metric.recall", "metric.recall_note"),
        cell("false_positive_rate", "metric.fpr", "metric.fpr_note", 2),
        cell("precision", "metric.precision", "metric.precision_note"),
        cell("f1", "metric.f1", "metric.f1_note"),
        cell("accuracy", "metric.accuracy", "metric.accuracy_note"),
    ])


def _final(metrics: dict) -> None:
    b = utils.binary_metrics(metrics)
    model = utils.model_display_name(metrics.get("selected_model", "?"))
    thr = metrics.get("threshold")
    n = tr("perf.n_connections", n=f"{b['sample_count']:,}") if utils.is_number(b["sample_count"]) else tr("perf.connections")
    at = tr("perf.at_threshold", value=f"{thr:g}") if utils.is_number(thr) else ""
    ui.html(ui.section(
        tr("perf.final", dataset=metrics.get("evaluated_on") or "KDDTest+"),
        tr("perf.final_sub", n=n, model=model, at=at),
        ui.pill("normal", tr("perf.pill.test"), "check"),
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
            ui.html(ui.notice("info", "clock", f"{tr('perf.cm_title')}: {tr('common.not_computed')}",
                              f"<p>{escape(tr('perf.cm_missing'))}</p>"))
    with right:
        if families:
            items = []
            for f in families:
                r = f["recall"]
                support = tr("perf.family_rows", n=f"{f['support']:,}") if utils.is_number(f.get("support")) else ""
                items.append((f["family"], r if utils.is_number(r) else 0.0, utils.fmt_pct(r, lang=current_lang()), support))
            weak = [f["family"] for f in families if utils.is_number(f["recall"]) and f["recall"] < 0.5]
            note = f"<p>{escape(tr('perf.family_weak', families=', '.join(weak)))}</p>" if weak else ""
            ui.html(ui.panel(ui.bar_list(items, 1.0, kind="hue") + note, tr("perf.family_title"), tr("perf.family_meta")))
        else:
            ui.html(ui.notice("info", "clock", f"{tr('perf.family_title')}: {tr('common.not_computed')}",
                              f"<p>{escape(tr('perf.family_missing'))}</p>"))


def _stress(metrics: dict) -> None:
    m = utils.stress_metrics(metrics)
    if m is None:
        return
    n = tr("perf.n_connections", n=f"{m['sample_count']:,}") if utils.is_number(m["sample_count"]) else tr("perf.subset")
    ui.html(ui.section(tr("perf.stress"), tr("perf.stress_sub", n=n), ui.pill("warning", tr("perf.pill.stress"), "alert")))
    ui.html(_metric_strip(m))


def _selection(metrics: dict) -> None:
    ui.html(ui.section(tr("perf.selection"), tr("perf.selection_sub"), ui.pill("neutral", tr("perf.pill.validation"))))
    rows = utils.validation_comparison(metrics)
    if not rows:
        ui.html(ui.notice("info", "clock", tr("common.not_computed"), f"<p>{escape(tr('perf.no_comparison'))}</p>"))
        return
    body = ""
    for r in rows:
        thr = f"{r['threshold']:g}" if utils.is_number(r["threshold"]) else "—"
        cells = [utils.fmt_pct(r[k], 2) if utils.is_number(r[k]) else "—" for k in ("f1", "recall", "false_positive_rate")]
        name = f"<span>{escape(r['name'])}</span>"
        chosen = ui.pill("normal", tr("perf.selected"), "check") if r["selected"] else ""
        body += (f'<tr class="{"selected" if r["selected"] else ""}"><td>{name}</td><td>{thr}</td>'
                 + "".join(f"<td>{c}</td>" for c in cells) + f"<td>{chosen}</td></tr>")
    heads = (f"<th>{escape(tr('perf.col.model'))}</th><th>{escape(tr('perf.col.threshold'))}</th><th>F1</th>"
             f"<th>{escape(tr('metric.recall'))}</th><th>{escape(tr('perf.col.fpr'))}</th><th></th>")
    ui.html(ui.panel(
        f'<table class="sx-table"><thead><tr>{heads}</tr></thead><tbody>{body}</tbody></table>'
        f"<p style='margin-top:12px'>{escape(tr('perf.optimistic'))}</p>"
    ))


def _reading(metrics: dict) -> None:
    ui.html(ui.section(tr("perf.read")))
    cells = utils.confusion_cells(metrics)
    if cells:
        fp_fact = tr("perf.fp_fact", n=f"{cells['fp']:,}", total=f"{cells['tn'] + cells['fp']:,}")
        fn_fact = tr("perf.fn_fact", n=f"{cells['fn']:,}", total=f"{cells['fn'] + cells['tp']:,}")
    else:
        fp_fact = fn_fact = ""
    errors = (
        '<dl class="sx-def">'
        f'<dt>{ui.pill("warning", "FP")}</dt><dd>{tr("perf.fp")}{fp_fact}</dd>'
        f'<dt>{ui.pill("attack", "FN")}</dt><dd>{tr("perf.fn")}{fn_fact}</dd></dl>'
        f"<p>{tr('perf.why_recall')}</p><p>{tr('perf.why_fpr')}</p>"
    )
    val = next((r for r in utils.validation_comparison(metrics) if r["selected"]), None)
    test_f1 = utils.binary_metrics(metrics)["f1"]
    gap = ""
    if val and utils.is_number(val["f1"]) and utils.is_number(test_f1):
        gap = f"<li>{tr('perf.method.gap', val=utils.fmt_pct(val['f1']), test=utils.fmt_pct(test_f1))}</li>"
    when = str(metrics.get("evaluated_at") or "")[:10]
    method = (
        "<ul>"
        + "".join(f"<li>{escape(tr(k))}</li>" for k in ("perf.method.split", "perf.method.pipeline",
                                                         "perf.method.threshold", "perf.method.once",
                                                         "perf.method.unseen"))
        + f"{gap}</ul>"
        + (f"<p style='margin-top:10px'>{escape(str(metrics['note']))}</p>" if metrics.get("note") else "")
        + (f"<p>{escape(tr('perf.evaluated_on', date=when))}</p>" if when else "")
    )
    ui.html(f'<div class="sx-duo">{ui.panel(errors, tr("perf.mistakes"))}{ui.panel(method, tr("perf.method"))}</div>')
