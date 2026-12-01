"""Plotly figures for the console, on the "sentinel-dark" / "sentinel-light" templates from theme.py.

Owner: Person 2 (Full Stack). Chart rules (design review, Step 5B): one question per chart, colour on
the data only (Attack red, Suspicious amber, Normal green, the threshold in the accent),
3-5 faint horizontal gridlines, no axis lines, round ticks, no rotated labels, straight segments.
"""

import plotly.graph_objects as go

import theme as t
from i18n import t as tr


def _layout(fig: go.Figure, mode: str, height: int, title: str = "") -> go.Figure:
    p = t.palette(mode)
    fig.update_layout(
        template=t.plotly_template(mode), height=height,
        margin=dict(l=16, r=20, t=48 if title else 16, b=12),
        title=dict(text=title, x=0.02, xanchor="left", y=0.97, yanchor="top",
                   font=dict(family=t.FONT_SANS, size=15, color=p["text"])) if title else None,
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(automargin=True, showgrid=False)
    fig.update_yaxes(automargin=True)
    return fig


def _legend(mode: str) -> dict:
    p = t.palette(mode)
    return dict(orientation="h", x=1, xanchor="right", y=1.02, yanchor="bottom",
                font=dict(family=t.FONT_SANS, size=12, color=p["muted"]), itemwidth=30)


STATUS_SERIES = (("Normal", "normal"), ("Suspicious", "suspicious"), ("Attack", "attack"))  # (status, colour role)
STATUS_KEY = {"Normal": "status.normal", "Suspicious": "status.suspicious", "Attack": "status.attack"}


def connection_tape(rows: list[int], scores: list[float], statuses: list[str], threshold: float, mode: str) -> go.Figure:
    """The file in row order: one bar per connection (or per bucket of rows), height = Detection score.

    Colour by status: Attack (attack colour), Suspicious - needs review (amber), Normal (normal colour).
    A status with no row gets no legend entry.
    """
    p = t.palette(mode)
    fig = go.Figure()
    for status, role in STATUS_SERIES:
        idx = [i for i, s in enumerate(statuses) if s == status]
        if not idx:
            continue
        name = tr(STATUS_KEY[status])
        fig.add_trace(go.Bar(
            x=[rows[i] for i in idx], y=[scores[i] for i in idx], name=name, marker_color=p[role], marker_line_width=0,
            hovertemplate=tr("chart.hover_row") + " %{x}<br>" + tr("common.detection_score") + " %{y:.3f}<extra>"
                          + name + "</extra>",
        ))
    fig.add_hline(y=threshold, line=dict(color=p["accent"], width=1, dash="dash"))
    fig.add_annotation(x=1, xref="paper", xanchor="left", xshift=6, y=threshold, yanchor="middle", showarrow=False,
                       text=f"{threshold:g}", font=dict(family=t.FONT_MONO, size=11, color=p["accent"]))
    n = max(rows) if rows else 1
    fig.update_layout(barmode="overlay", bargap=0.25 if len(rows) < 80 else 0, legend=_legend(mode))
    fig.update_xaxes(title=dict(text=tr("chart.row_in_file"), standoff=6), range=[0.4, n + 0.6],
                     tickformat=",d", nticks=8)
    fig.update_yaxes(range=[0, 1.05], tickvals=[0, 0.25, 0.5, 0.75, 1], tickformat=".2f", title=None)
    _layout(fig, mode, 300)
    fig.update_layout(margin=dict(r=44))  # room for the threshold value at the right end of its line
    return fig


def score_histogram(scores: list[float], statuses: list[str], threshold: float, mode: str) -> go.Figure:
    """How the Detection scores are distributed, one series per status (same colours as the tape)."""
    p = t.palette(mode)
    bins = dict(start=0.0, end=1.0, size=0.05)
    fig = go.Figure()
    for status, role in STATUS_SERIES:
        xs = [sc for sc, s in zip(scores, statuses) if s == status]
        if xs:
            name = tr(STATUS_KEY[status])
            fig.add_trace(go.Histogram(x=xs, xbins=bins, name=name, marker_color=p[role],
                                       hovertemplate=tr("common.detection_score") + " %{x}<br>%{y} "
                                       + tr("chart.hover_rows") + "<extra>" + name + "</extra>"))
    fig.add_vline(x=threshold, line=dict(color=p["accent"], width=1, dash="dash"))
    fig.update_layout(barmode="stack", bargap=0.1, showlegend=False)  # same colours as the tape's legend
    fig.update_xaxes(range=[0, 1], tickvals=[0, 0.5, 1], tickformat=".1f", ticklabelstandoff=6,
                     title=dict(text=tr("common.detection_score"), standoff=6))
    counts = [0] * 20
    for sc in scores:
        counts[min(int(float(sc) / 0.05), 19)] += 1
    top = max(counts + [1])
    step = next(s for s in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000) if top / s <= 4)
    upper = (top // step + 1) * step  # the top tick sits above the tallest bar
    fig.update_yaxes(title=None, range=[0, upper], tickvals=list(range(0, upper + 1, step)), tickformat=",d",
                     ticklabelstandoff=6)
    return _layout(fig, mode, 300)


def confusion_heatmap(cells: dict[str, int], mode: str) -> go.Figure:
    """Rows = actual class, columns = predicted class (Normal first). One hue ramp."""
    p = t.palette(mode)
    z = [[cells["tn"], cells["fp"]], [cells["fn"], cells["tp"]]]
    names = [["TN", "FP"], ["FN", "TP"]]
    meaning = [[tr("cm.tn"), tr("cm.fp")], [tr("cm.fn"), tr("cm.tp")]]
    classes = [tr("status.normal"), tr("status.attack")]
    fig = go.Figure(go.Heatmap(
        z=z, x=classes, y=classes, xgap=2, ygap=2, showscale=False,
        colorscale=[[0, p["heat_low"]], [1, p["heat_high"]]],
        hovertemplate=tr("cm.hover", x="%{x}", y="%{y}") + "<br>%{z:,}<extra></extra>",
    ))
    for i, actual in enumerate(classes):
        row_total = sum(z[i])
        for j, predicted in enumerate(classes):
            share = tr("cm.share", pct=f"{100 * z[i][j] / row_total:.1f}", cls=actual) if row_total else ""
            for text, size, color, shift in (
                (f"{names[i][j]}  {meaning[i][j]}", 12, p["text"], 26),
                (f"{z[i][j]:,}", 22, p["text"], 0),
                (share, 11, p["text"], -24),
            ):
                fig.add_annotation(x=predicted, y=actual, text=text, showarrow=False, yshift=shift,
                                   font=dict(family=t.FONT_MONO, size=size, color=color))
    fig.update_xaxes(title=dict(text=tr("cm.predicted"), standoff=6), side="bottom",
                     tickfont=dict(family=t.FONT_SANS, size=12, color=p["text"]))
    fig.update_yaxes(title=dict(text=tr("cm.actual"), standoff=6), autorange="reversed", showgrid=False,
                     tickfont=dict(family=t.FONT_SANS, size=12, color=p["text"]))
    return _layout(fig, mode, 260)


def trend_line(labels: list[str], shares: list[float], mode: str) -> go.Figure:
    """Share of Attack rows per scan, oldest to newest. Straight segments, the accent as its one hue."""
    p = t.palette(mode)
    fig = go.Figure(go.Scatter(
        x=labels, y=shares, mode="lines+markers" if len(shares) < 12 else "lines",
        line=dict(color=p["accent"], width=2), marker=dict(size=6, color=p["accent"]),
        hovertemplate="%{x}<br>%{y:.1f} " + tr("hist.trend_hover") + "<extra></extra>",
    ))
    top = max(shares + [0])
    upper, step = next(((u, s) for u, s in ((10, 2), (25, 5), (60, 10), (100, 20)) if u > top), (100, 20))
    ticks = list(range(0, upper + 1, step))
    fig.update_yaxes(range=[0, upper], tickvals=ticks, ticktext=[f"{v} %" for v in ticks], title=None,
                     ticklabelstandoff=6)
    fig.update_xaxes(type="category", title=None, nticks=8, ticklabelstandoff=6)
    return _layout(fig, mode, 260)
