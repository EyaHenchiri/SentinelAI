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
        margin=dict(l=18, r=18, t=52, b=14),
    )
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig


def threat_gauge(attack_pct: float) -> go.Figure:
    """Share of rows classified Attack, 0-100 %."""
    color = t.ATTACK if attack_pct > 0 else t.NORMAL
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=attack_pct,
            number=dict(suffix=" %", valueformat=".1f", font=dict(family=t.FONT_MONO, size=40, color=color)),
            gauge=dict(
                axis=dict(range=[0, 100], tickwidth=1, tickcolor=t.GRID, ticksuffix="%",
                          tickfont=dict(family=t.FONT_MONO, size=10, color=t.TEXT_MUTED)),
                bar=dict(color=color, thickness=0.78),
                bgcolor="rgba(148, 163, 184, 0.08)",
                borderwidth=0,
            ),
            domain=dict(x=[0, 1], y=[0, 1]),
        )
    )
    fig = _layout(fig, "Threat level", 300)
    fig.update_layout(margin=dict(l=40, r=40))  # room for the 0% / 100% tick labels
    return fig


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


def surface_bars(values: list[str], counts: list[int], title: str) -> go.Figure:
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
    return _layout(fig, title, 90 + 30 * max(len(values), 1))
