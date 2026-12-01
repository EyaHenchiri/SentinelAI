"""History page: past scans from GET /history, a trend of their Attack share, one scan's summary.

Owner: Person 2 (Full Stack). The screen's question: "What did past scans find?" Click a row of the
table to see that scan's summary and export it (GET /export/{id}). Texts come from i18n.t().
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
from views.scan import START_API, export_buttons


def render() -> None:
    result = data.history()
    if result.kind != "ok":
        ui.html(ui.title_row(tr("hist.title"), escape(tr("hist.intro"))))
        if result.kind in ("offline", "timeout"):
            ui.html(ui.notice("bad", "plug", tr("err.offline.title"), f"<p>{escape(tr('hist.offline.body'))} {START_API}</p>"))
        else:
            ui.html(ui.notice("bad", "alert", tr("err.unexpected.title"),
                              f"<p>HTTP {result.status}: {escape(str(result.detail or tr('err.no_details')))}</p>"))
        return

    items = result.data or []
    ui.html(ui.title_row(tr("hist.title"), escape(utils.history_finding(items, current_lang()))))
    if not items:
        ui.html(ui.empty_state(tr("hist.empty.title"), tr("hist.empty.body")))
        return

    table = utils.history_table(items)
    selected_id = _selected_id(table)
    mode = st.session_state.get("theme_mode", t.DEFAULT_MODE)

    trend_col, summary_col = st.columns([2, 1], gap="medium")
    with trend_col:
        ui.html(ui.section(tr("hist.trend"), tr("hist.trend_sub")))
        labels, shares = utils.trend_points(items)
        st.plotly_chart(charts.trend_line(labels, shares, mode), use_container_width=True, theme=None,
                        config=t.PLOTLY_CONFIG)
    with summary_col:
        ui.html(ui.section(tr("hist.scan", id=selected_id)))
        _summary(next(it for it in items if int(it["id"]) == selected_id))

    ui.html(ui.section(tr("hist.all"), tr("hist.all_sub")))
    st.dataframe(
        table, hide_index=True, use_container_width=True, key="history_table",
        on_select="rerun", selection_mode="single-row", height=min(420, 38 + 35 * len(table)),
        column_config={  # data columns keep their internal names; headers follow the language
            "Scan": st.column_config.NumberColumn(tr("hist.col.scan"), format="%d", width="small"),
            "Date (UTC)": st.column_config.TextColumn(tr("common.date_utc")),
            "File": st.column_config.TextColumn(tr("common.file")),
            "Connections": st.column_config.NumberColumn(tr("common.connections"), format="%d"),
            "Attack": st.column_config.NumberColumn(tr("status.attack"), format="%d"),
            "Attack share": st.column_config.NumberColumn(tr("common.attack_share"), format="%.1f %%"),
        },
    )


def _selected_id(table) -> int:
    """The clicked row's scan id; the newest scan when nothing is selected."""
    state = st.session_state.get("history_table")
    rows = getattr(getattr(state, "selection", None), "rows", None) or []
    if rows and rows[0] < len(table):
        return int(table.iloc[rows[0]]["Scan"])
    return int(table.iloc[0]["Scan"])


def _summary(item: dict) -> None:
    total, attack = int(item["total"]), int(item["attack"])
    share = 100.0 * attack / total if total else 0.0
    ui.html(ui.panel(ui.kv([
        (tr("common.file"), escape(str(item["filename"]))),
        (tr("common.date_utc"), escape(str(item["created_at"]).replace("T", " ").replace("Z", "")[:16])),
        (tr("common.connections"), f"{total:,}"),
        (tr("status.normal"), f"{total - attack:,}"),
        (tr("status.attack"), f"{attack:,}"),
        (tr("common.attack_share"), f"{share:.1f} %"),
    ])))
    export_buttons(int(item["id"]), f"hist-export-{item['id']}")
