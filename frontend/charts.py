"""Plotly figures for the dashboard, all on the shared "sentinel" template from theme.py.

Owner: Person 2 (Full Stack).
"""

import plotly.graph_objects as go

import theme as t

_TITLE = dict(font=dict(family=t.FONT_SANS, size=14, color=t.TEXT), x=0, xref="paper", xanchor="left",
              y=1, yref="container", yanchor="top", pad=dict(t=16))


def _layout(fig: go.Figure, title: str, height: int) -> go.Figure:
    fig.update_layout(
        template=t.PLOTLY_TEMPLATE, title=dict(text=title, **_TITLE), height=height,
        margin=dict(l=18, r=18, t=52, b=14), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig


def confusion_heatmap(cells: dict[str, int]) -> go.Figure:
    """KDDTest+ confusion matrix. Rows = actual class, columns = predicted class (Normal first)."""
    z = [[cells["tn"], cells["fp"]], [cells["fn"], cells["tp"]]]
    names = [["TN", "FP"], ["FN", "TP"]]
    meaning = [["Normal, correctly passed", "False alarm"], ["Missed attack", "Attack detected"]]
    classes = ["Normal", "Attack"]
    fig = go.Figure(
        go.Heatmap(
            z=z, x=classes, y=classes, xgap=4, ygap=4, showscale=False,
            colorscale=[[0, "#0D1B2A"], [1, "#0E7490"]],  # dark navy -> deep cyan, light text stays readable
            hovertemplate="Actual %{y}, predicted %{x}<br>%{z:,} connections<extra></extra>",
        )
    )
    for i, actual in enumerate(classes):
        row_total = sum(z[i])
        for j, predicted in enumerate(classes):
            share = f"{100 * z[i][j] / row_total:.1f} % of actual {actual}" if row_total else ""
            lines = [(f"<b>{names[i][j]}</b>  {meaning[i][j]}", 12, t.TEXT, 30),
                     (f"<b>{z[i][j]:,}</b>", 24, t.TEXT, 0),
                     (share, 11, t.TEXT_MUTED, -28)]
            for text, size, color, shift in lines:  # one annotation per line: mixed sizes overlap otherwise
                fig.add_annotation(x=predicted, y=actual, text=text, showarrow=False, yshift=shift,
                                   font=dict(family=t.FONT_MONO, size=size, color=color))
    fig.update_layout(
        xaxis=dict(title=dict(text="Predicted class", standoff=8), side="bottom", showgrid=False,
                   tickfont=dict(family=t.FONT_SANS, size=12, color=t.TEXT)),
        yaxis=dict(title=dict(text="Actual class", standoff=8), autorange="reversed", showgrid=False,
                   tickfont=dict(family=t.FONT_SANS, size=12, color=t.TEXT)),
    )
    return _layout(fig, "Confusion matrix (KDDTest+)", 380)


def family_recall_bars(items: list[dict]) -> go.Figure:
    """Detection recall per attack family; support (number of test rows) in the label."""
    labels = [f"{it['family']}  ({it['support']:,})" if isinstance(it.get("support"), int) else it["family"]
              for it in items]
    values = [it["recall"] if isinstance(it.get("recall"), (int, float)) else None for it in items]
    text = [f"{v * 100:.1f} %" if v is not None else "Not computed yet" for v in values]
    fig = go.Figure(
        go.Bar(
            x=[v or 0 for v in values], y=labels, orientation="h", marker_color=t.ACCENT, marker_line_width=0,
            text=text, textposition="outside", cliponaxis=False,
            textfont=dict(family=t.FONT_MONO, size=12, color=t.TEXT),
            hovertemplate="%{y}<br>recall %{x:.1%}<extra></extra>",
        )
    )
    fig.update_layout(
        bargap=0.38,
        yaxis=dict(autorange="reversed", showgrid=False, ticksuffix="  ",
                   tickfont=dict(family=t.FONT_MONO, size=12, color=t.TEXT)),
        xaxis=dict(range=[0, 1.18], tickformat=".0%", tickvals=[0, 0.25, 0.5, 0.75, 1], showgrid=True),
    )
    return _layout(fig, "Recall by attack family (KDDTest+)", 380)


def label_donut(normal: int, attack: int) -> go.Figure:
    fig = go.Figure(
        go.Pie(
            labels=["Normal", "Attack"],
            values=[normal, attack],
            hole=0.72,
            sort=False,
            direction="clockwise",
            marker=dict(colors=[t.NORMAL, t.ATTACK], line=dict(color=t.BG, width=3)),
            textinfo="none",
            hovertemplate="%{label}: %{value} connections (%{percent})<extra></extra>",
        )
    )
    fig.add_annotation(
        text=f"<b>{normal + attack}</b><br><span style='font-size:11px;color:{t.TEXT_MUTED}'>connections</span>",
        showarrow=False, font=dict(family=t.FONT_MONO, size=26, color=t.TEXT),
    )
    fig.update_layout(legend=dict(orientation="h", y=-0.05, x=0.5, xanchor="center"))
    return _layout(fig, "Normal vs Attack", 320)


def score_histogram(scores: list[float], threshold: float) -> go.Figure:
    """Distribution of Attack scores, split at the decision threshold."""
    below = [s for s in scores if s < threshold]
    above = [s for s in scores if s >= threshold]
    bins = dict(start=0.0, end=1.0, size=0.05)
    fig = go.Figure()
    fig.add_vrect(x0=0, x1=threshold, fillcolor=t.NORMAL, opacity=0.06, line_width=0, layer="below")
    fig.add_vrect(x0=threshold, x1=1, fillcolor=t.ATTACK, opacity=0.07, line_width=0, layer="below")
    fig.add_trace(go.Histogram(x=below, xbins=bins, name="Classified Normal", marker_color=t.NORMAL,
                               hovertemplate="score %{x}<br>%{y} connections<extra>Normal</extra>"))
    fig.add_trace(go.Histogram(x=above, xbins=bins, name="Classified Attack", marker_color=t.ATTACK,
                               hovertemplate="score %{x}<br>%{y} connections<extra>Attack</extra>"))
    fig.add_vline(x=threshold, line=dict(color=t.ACCENT, width=2, dash="dash"))
    fig.add_annotation(x=threshold, y=1, yref="paper", text=f"threshold {threshold:g}", showarrow=False,
                       xanchor="left", xshift=6, font=dict(family=t.FONT_MONO, size=11, color=t.ACCENT))
    fig.update_layout(
        barmode="overlay", bargap=0.08,
        xaxis=dict(title=dict(text="Attack score", standoff=8), range=[0, 1]),
        yaxis=dict(title=dict(text="Connections", standoff=10)),
        legend=dict(orientation="h", y=-0.25, x=0),
    )
    return _layout(fig, "Attack score distribution", 320)


def surface_bars(values: list[str], counts: list[int], title: str, rows: int | None = None) -> go.Figure:
    """rows: height in bars, so side-by-side charts can share one height."""
    fig = go.Figure(
        go.Bar(
            x=counts, y=values, orientation="h", marker_color=t.ATTACK, marker_line_width=0,
            text=counts, textposition="outside", textfont=dict(family=t.FONT_MONO, size=11, color=t.TEXT_MUTED),
            hovertemplate="%{y}: %{x} Attack connections<extra></extra>",
        )
    )
    fig.update_layout(
        yaxis=dict(autorange="reversed", showgrid=False, ticksuffix="  ",
                   tickfont=dict(family=t.FONT_MONO, size=12, color=t.TEXT)),
        xaxis=dict(showticklabels=False, showgrid=False, range=[0, max(counts or [1]) * 1.18]),
    )
    return _layout(fig, title, 90 + 30 * max(rows or len(values), 1))
