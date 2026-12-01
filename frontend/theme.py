"""Design tokens for the SentinelAI console: two palettes (dark, light), type, spacing, Plotly templates.

Owner: Person 2 (Full Stack). Every colour, font and spacing value used by the UI comes from here.
Direction: "data terminal" (a monitoring screen read in long sessions). True neutral greys, colour only
on data and status, every selection marked by the same 1px accent line, every figure in a monospace.
Text colours reach WCAG AA (4.5:1) on ground, surface and raised in both modes (checked in tests).
Fonts are local files (frontend/static/fonts, SIL OFL) served at /app/static/.
"""

import plotly.graph_objects as go
import plotly.io as pio

MODES = ("dark", "light")
DEFAULT_MODE = "dark"

# Roles: ground (page), surface (panels), raised (inputs, nested), border/rule (1px lines),
# text/muted (two greys that read apart), accent (selection line + main data), attack/normal/warning
# (status), neutral (the Normal series in charts), grid (chart gridlines), primary (filled button).
PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "ground": "#171719",
        "surface": "#131217",  # panels sit darker than the ground (the style's move)
        "raised": "#212023",
        "border": "#2a292e",
        "rule": "#201f24",
        "control": "#3a3a3e",
        "text": "#f2f2f3",
        "muted": "#9a9ca2",
        "accent": "#22d3ee",
        "attack": "#ef6b81",
        "normal": "#4fb38f",
        "warning": "#d9a441",
        "suspicious": "#e0a93b",  # amber: "needs review", never shown as an attack
        "neutral": "#6e7076",
        "grid": "#2b2b2e",
        "primary": "#f2f2f3",  # inverted: light fill, dark label
        "on_primary": "#131217",
        "attack_bg": "#2c1a20",
        "normal_bg": "#1b2828",
        "warning_bg": "#2a2416",
        "suspicious_bg": "#2e2513",
        "heat_low": "#1d1c21",
        "heat_high": "#0e6e85",
    },
    "light": {
        "ground": "#f6f7f8",
        "surface": "#ffffff",
        "raised": "#f1f2f4",
        "border": "#e3e5e8",
        "rule": "#eef0f2",
        "control": "#cfd3d8",
        "text": "#111111",
        "muted": "#5b6068",
        "accent": "#0e7490",
        "attack": "#c4242a",
        "normal": "#247b50",
        "warning": "#92400e",
        "suspicious": "#9a5b00",  # amber, 5.4:1 on white
        "neutral": "#a3a7ae",
        "grid": "#e8e9ec",
        "primary": "#1d1f20",  # near-black fill, white label
        "on_primary": "#ffffff",
        "attack_bg": "#ffedea",
        "normal_bg": "#dcfae5",
        "warning_bg": "#fffbeb",
        "suspicious_bg": "#fff4dc",
        "heat_low": "#f1f5f7",
        "heat_high": "#7cc4d6",
    },
}

# Text roles checked for 4.5:1 against these backgrounds (tests/test_frontend.py).
TEXT_ROLES = ("text", "muted", "accent", "attack", "normal", "warning", "suspicious")
BACKGROUND_ROLES = ("ground", "surface", "raised")


def palette(mode: str) -> dict[str, str]:
    return PALETTES.get(mode, PALETTES[DEFAULT_MODE])


def rgba(hex_color: str, alpha: float) -> str:
    """'#22D3EE', 0.3 -> 'rgba(34, 211, 238, 0.3)'."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alpha})"


def contrast(fg: str, bg: str) -> float:
    """WCAG 2 contrast ratio between two hex colours."""

    def lum(hex_color: str) -> float:
        h = hex_color.lstrip("#")
        c = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

    hi, lo = sorted((lum(fg), lum(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def streamlit_theme(mode: str) -> dict[str, str]:
    """Native Streamlit theme options for this mode (widgets, dataframe, selectbox)."""
    p = palette(mode)
    return {
        "theme.base": "dark" if mode == "dark" else "light",
        "theme.primaryColor": p["accent"],
        "theme.backgroundColor": p["ground"],
        "theme.secondaryBackgroundColor": p["raised"],
        "theme.textColor": p["text"],
    }


# --- type -------------------------------------------------------------------
# One grotesk for words, one monospace for every figure (the style's decision: digits that stack).
FONT_SANS = '"Public Sans", "Segoe UI", system-ui, -apple-system, Roboto, Arial, sans-serif'
FONT_MONO = '"JetBrains Mono", "Cascadia Mono", Consolas, "SF Mono", Menlo, monospace'
FONT_FILES = {"Public Sans": "PublicSans-latin-var.woff2", "JetBrains Mono": "JetBrainsMono-latin-var.woff2"}
STATIC_URL = "/app/static"
FS_TITLE, FS_SECTION, FS_BODY, FS_SMALL = 26, 20, 14, 12  # px
FS_KPI, FS_KPI_LEAD = 22, 32  # the answer figure is about 1.45x its siblings

# --- shape, spacing, motion ---------------------------------------------------
RADIUS = "6px"  # panels (tight)
RADIUS_CONTROL = "999px"  # buttons and pills
GAP = "24px"  # one gap, horizontal and vertical
PAD = "20px"  # panel padding
PRESS_MS = 160  # button press feedback; the only motion besides hover colour changes
EASE_OUT = "cubic-bezier(0.23, 1, 0.32, 1)"

# --- Plotly -----------------------------------------------------------------
PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}


def plotly_template(mode: str) -> str:
    return f"sentinel-{mode if mode in MODES else DEFAULT_MODE}"


def _register_plotly_templates() -> None:
    for mode in MODES:
        p = palette(mode)
        axis = dict(
            gridcolor=p["grid"], zeroline=False, showline=False,
            tickfont=dict(family=FONT_MONO, size=11, color=p["muted"]),
            title=dict(font=dict(family=FONT_SANS, size=12, color=p["muted"])),
        )
        pio.templates[plotly_template(mode)] = go.layout.Template(
            layout=dict(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family=FONT_SANS, size=12, color=p["text"]),
                colorway=[p["accent"], p["attack"], p["normal"], p["neutral"]],
                xaxis=axis,
                yaxis=axis,
                margin=dict(l=8, r=8, t=8, b=8),
                hoverlabel=dict(bgcolor=p["raised"], bordercolor=p["border"],
                                font=dict(family=FONT_MONO, size=12, color=p["text"])),
                legend=dict(font=dict(family=FONT_SANS, size=12, color=p["muted"]), bgcolor="rgba(0,0,0,0)"),
            )
        )


_register_plotly_templates()
