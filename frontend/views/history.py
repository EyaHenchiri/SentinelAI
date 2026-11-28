"""History page: past scans from GET /history, a trend of their Attack share, one scan's summary.

Owner: Person 2 (Full Stack). The screen's question: "What did past scans find?" Click a row of the
table to see that scan's summary and export it (GET /export/{id}).
"""

from html import escape

import streamlit as st

import charts
import data
import styles as ui
import theme as t
import utils
from views.scan import export_buttons


def render() -> None:
    result = data.history()
    if result.kind != "ok":
        ui.html(ui.title_row("History", "Every scan the API has stored."))
        if result.kind in ("offline", "timeout"):
            ui.html(ui.notice("bad", "plug", "The API is not running",
                              "<p>History is stored by the API. Start it: <code>python -m uvicorn backend.main:app</code></p>"))
        else:
            ui.html(ui.notice("bad", "alert", "Unexpected API error",
                              f"<p>HTTP {result.status}: {escape(str(result.detail or 'no details'))}</p>"))
        return

    items = result.data or []
    ui.html(ui.title_row("History", escape(utils.history_finding(items))))
    if not items:
        ui.html(ui.empty_state("No scans yet", "Scan a file on the Scan page. Each scan is stored with its results "
                                               "and can be exported here as CSV or PDF."))
        return

    table = utils.history_table(items)
    selected_id = _selected_id(table)
    mode = st.session_state.get("theme_mode", t.DEFAULT_MODE)

    trend_col, summary_col = st.columns([2, 1], gap="medium")
    with trend_col:
        ui.html(ui.section("Attack share per scan", "Oldest to newest. One point per stored scan."))
        labels, shares = utils.trend_points(items)
        st.plotly_chart(charts.trend_line(labels, shares, mode), use_container_width=True, theme=None,
                        config=t.PLOTLY_CONFIG)
    with summary_col:
        ui.html(ui.section(f"Scan {selected_id}"))
        _summary(next(it for it in items if int(it["id"]) == selected_id))

    ui.html(ui.section("All scans", "Newest first. Click a row to see its summary."))
    st.dataframe(
        table, hide_index=True, use_container_width=True, key="history_table",
        on_select="rerun", selection_mode="single-row", height=min(420, 38 + 35 * len(table)),
        column_config={
            "Scan": st.column_config.NumberColumn("Scan", format="%d", width="small"),
            "Connections": st.column_config.NumberColumn("Connections", format="%d"),
            "Attack": st.column_config.NumberColumn("Attack", format="%d"),
            "Attack share": st.column_config.NumberColumn("Attack share", format="%.1f %%"),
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
            ("File", escape(str(item["filename"]))),
            ("Date (UTC)", escape(str(item["created_at"]).replace("T", " ").replace("Z", "")[:16])),
            ("Connections", f"{total:,}"),
            ("Normal", f"{total - attack:,}"),
            ("Attack", f"{attack:,}"),
            ("Attack share", f"{share:.1f} %"),
    ])))
    export_buttons(int(item["id"]), f"hist-export-{item['id']}")
