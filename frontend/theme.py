"""Design tokens for the SentinelAI dashboard: palette, type, spacing, motion, Plotly template.

Owner: Person 2 (Full Stack). Every color, font and spacing value used by the UI comes from here.
Fonts are local files (frontend/static/fonts, SIL OFL) served by Streamlit at /app/static/,
so the app works offline. System fonts are the fallback if they fail to load.
"""

import plotly.graph_objects as go
import plotly.io as pio

# --- color ------------------------------------------------------------------
BG = "#0A0E14"  # app background, near-black blue
SURFACE = "#111827"  # cards and panels
SURFACE_GLASS = "rgba(17, 24, 39, 0.66)"  # frosted card fill
BORDER = "rgba(148, 163, 184, 0.14)"  # thin translucent border
TEXT = "#E5E7EB"
TEXT_MUTED = "#9CA3AF"
ACCENT = "#22D3EE"  # cyan: actions, focus, neutral data
NORMAL = "#10B981"  # emerald
ATTACK = "#F43F5E"  # coral red
WARNING = "#F59E0B"  # amber
GRID = "rgba(148, 163, 184, 0.10)"
GLOW_CYAN = "rgba(34, 211, 238, 0.10)"  # background radial, top left
GLOW_VIOLET = "rgba(76, 29, 149, 0.22)"  # background radial, bottom right (very dark violet)
GRID_LINE = "rgba(148, 163, 184, 0.035)"  # background grid
ON_ACCENT = "#04222A"  # text on a cyan button

# Card accents (1px gradient edge + icon color), one per card type.
CARD_ACCENT = {"total": ACCENT, "normal": NORMAL, "attack": ATTACK, "pct": WARNING, "neutral": ACCENT}


def rgba(hex_color: str, alpha: float) -> str:
    """'#22D3EE', 0.3 -> 'rgba(34, 211, 238, 0.3)'."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alpha})"


# --- type -------------------------------------------------------------------
FONT_SANS = '"Inter", "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, Roboto, Arial, sans-serif'
FONT_MONO = '"JetBrains Mono", "Cascadia Mono", Consolas, "SF Mono", Menlo, "Liberation Mono", monospace'
FONT_FILES = {  # family -> file in frontend/static/fonts (variable weight, Latin subset)
    "Inter": "Inter-latin-var.woff2",
    "JetBrains Mono": "JetBrainsMono-latin-var.woff2",
}
STATIC_URL = "/app/static"  # where Streamlit serves frontend/static/

# --- shape and spacing --------------------------------------------------------
RADIUS = "14px"
RADIUS_SM = "10px"
GAP = "14px"  # bento grid gap
PAD = "18px"  # card padding

# --- motion -------------------------------------------------------------------
# Disabled entirely when the OS asks for reduced motion (see styles.py).
REVEAL_MS = 460  # section fade + 8px slide
REVEAL_STEP_MS = 60  # stagger between sections
COUNT_UP_MS = 900  # KPI count-up on first display
RADAR_SWEEP_S = 6  # header radar, one turn

# --- gauge bands (display cue only, not a model output) ---------------------
# Share of rows classified Attack, in %: below 5 low, below 25 elevated, else high.
GAUGE_BANDS = [(5.0, "Low share", NORMAL), (25.0, "Elevated share", WARNING), (100.0, "High share", ATTACK)]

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
