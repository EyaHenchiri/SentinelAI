"""Design tokens for the SentinelAI dashboard: one palette, one type system, one Plotly template.

Owner: Person 2 (Full Stack). Every color and font used by the UI comes from here.
Fonts are system stacks only, so the app works offline during the demo.
"""

import plotly.graph_objects as go
import plotly.io as pio

# --- color ------------------------------------------------------------------
BG = "#0A0E14"  # app background, near-black blue
SURFACE = "#111827"  # cards and panels
BORDER = "rgba(148, 163, 184, 0.14)"  # thin translucent card border
TEXT = "#E5E7EB"
TEXT_MUTED = "#9CA3AF"
ACCENT = "#22D3EE"  # cyan: actions, focus, neutral data
NORMAL = "#10B981"  # emerald
ATTACK = "#F43F5E"  # coral red
WARNING = "#F59E0B"  # amber
GRID = "rgba(148, 163, 184, 0.10)"

# --- type -------------------------------------------------------------------
FONT_SANS = '"Inter", "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, Roboto, "Helvetica Neue", Arial, sans-serif'
FONT_MONO = '"JetBrains Mono", "Cascadia Mono", "Cascadia Code", Consolas, "SF Mono", Menlo, "Liberation Mono", monospace'

# --- shape ------------------------------------------------------------------
RADIUS = "14px"

# --- Plotly -----------------------------------------------------------------
PLOTLY_TEMPLATE = "sentinel"
PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}


def _register_plotly_template() -> None:
    axis = dict(
        gridcolor=GRID,
        zerolinecolor=GRID,
        linecolor=BORDER,
        tickfont=dict(family=FONT_MONO, size=11, color=TEXT_MUTED),
        title=dict(font=dict(family=FONT_SANS, size=12, color=TEXT_MUTED)),
    )
    pio.templates[PLOTLY_TEMPLATE] = go.layout.Template(
        layout=dict(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family=FONT_MONO, size=12, color=TEXT),
            colorway=[ACCENT, ATTACK, NORMAL, WARNING, TEXT_MUTED],
            xaxis=axis,
            yaxis=axis,
            margin=dict(l=8, r=8, t=8, b=8),
            hoverlabel=dict(bgcolor=SURFACE, bordercolor=ACCENT, font=dict(family=FONT_MONO, color=TEXT)),
            legend=dict(font=dict(family=FONT_SANS, color=TEXT_MUTED), bgcolor="rgba(0,0,0,0)"),
        )
    )


_register_plotly_template()
