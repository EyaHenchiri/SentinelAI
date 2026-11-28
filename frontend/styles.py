"""Custom CSS and small HTML components for the SentinelAI dashboard.

Owner: Person 2 (Full Stack). Colors and fonts come from theme.py only.
HTML is built on single lines: indented lines would be rendered as code blocks by Markdown.
"""

from html import escape

import streamlit as st

import theme as t

# Inline SVG icons (stroke style), so nothing is loaded from the internet.
_ICON_PATHS = {
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6l8-3z"/>',
    "shield_check": '<path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6l8-3z"/><path d="M9 12l2 2 4-4"/>',
    "alert": '<path d="M12 3L2 20h20L12 3z"/><path d="M12 10v4"/><path d="M12 17h.01"/>',
    "list": '<path d="M8 6h13M8 12h13M8 18h13"/><path d="M3 6h.01M3 12h.01M3 18h.01"/>',
    "percent": '<path d="M19 5L5 19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
    "radar": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="M12 12l6-6"/><circle cx="12" cy="12" r="1"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "dot": '<circle cx="12" cy="12" r="4" fill="currentColor" stroke="none"/>',
    "plug": '<path d="M9 2v6M15 2v6"/><path d="M6 8h12v3a6 6 0 0 1-12 0V8z"/><path d="M12 17v5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/>',
    "file": '<path d="M14 3H6v18h12V7l-4-4z"/><path d="M14 3v4h4"/>',
}


def icon(name: str, size: int = 18) -> str:
    return (
        f'<svg class="sx-icon" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">{_ICON_PATHS[name]}</svg>'
    )


CSS = f"""
<style>
:root {{
  --sx-bg: {t.BG}; --sx-surface: {t.SURFACE}; --sx-border: {t.BORDER};
  --sx-text: {t.TEXT}; --sx-muted: {t.TEXT_MUTED}; --sx-accent: {t.ACCENT};
  --sx-normal: {t.NORMAL}; --sx-attack: {t.ATTACK}; --sx-warning: {t.WARNING};
  --sx-radius: {t.RADIUS}; --sx-sans: {t.FONT_SANS}; --sx-mono: {t.FONT_MONO};
}}

/* Streamlit chrome: hide menu, footer, toolbar, colored top line; keep the sidebar toggle. */
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"] {{ display: none !important; }}
[data-testid="stHeader"] {{ background: transparent; height: 2.5rem; }}

/* Page */
.stApp {{
  background-color: var(--sx-bg);
  background-image:
    radial-gradient(900px 420px at 12% -8%, rgba(34, 211, 238, 0.08), transparent 60%),
    linear-gradient(rgba(148, 163, 184, 0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.035) 1px, transparent 1px);
  background-size: auto, 32px 32px, 32px 32px;
  color: var(--sx-text);
  font-family: var(--sx-sans);
}}
[data-testid="stMainBlockContainer"] {{ padding-top: 1.25rem; padding-bottom: 4rem; max-width: 1360px; }}
h1, h2, h3, h4 {{ font-family: var(--sx-sans); letter-spacing: -0.01em; color: var(--sx-text); }}
code, pre {{ font-family: var(--sx-mono) !important; }}

/* Sidebar */
[data-testid="stSidebar"] {{ background: rgba(10, 14, 20, 0.92); border-right: 1px solid var(--sx-border); }}
[data-testid="stSidebarNav"] a {{ border-radius: 10px; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: rgba(34, 211, 238, 0.10); }}

/* Glass cards: our HTML cards and every Plotly chart share one look. */
.sx-card, [data-testid="stPlotlyChart"] {{
  background: rgba(17, 24, 39, 0.72);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border: 1px solid var(--sx-border) !important;
  border-radius: var(--sx-radius) !important;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
  transition: border-color 160ms ease, transform 160ms ease;
}}
.sx-card {{ padding: 1.1rem 1.25rem; }}
[data-testid="stPlotlyChart"] {{ padding: 0; overflow: hidden; }}
.sx-card:hover {{ border-color: rgba(34, 211, 238, 0.30) !important; transform: translateY(-1px); }}

/* Header */
.sx-header {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
  gap: 1rem; padding: 0.9rem 1.25rem; margin-bottom: 1.5rem; }}
.sx-brand {{ display: flex; align-items: center; gap: 0.85rem; }}
.sx-logo {{ display: grid; place-items: center; width: 42px; height: 42px; border-radius: 12px;
  color: var(--sx-accent); background: rgba(34, 211, 238, 0.10); border: 1px solid rgba(34, 211, 238, 0.35); }}
.sx-wordmark {{ font-size: 1.35rem; font-weight: 700; letter-spacing: -0.02em; line-height: 1.1; }}
.sx-tagline {{ color: var(--sx-muted); font-size: 0.85rem; }}
.sx-pills {{ display: flex; flex-wrap: wrap; gap: 0.5rem; }}
.sx-pill {{ display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.3rem 0.7rem;
  border-radius: 999px; font-size: 0.8rem; border: 1px solid var(--sx-border);
  background: rgba(17, 24, 39, 0.8); color: var(--sx-text); }}
.sx-pill b {{ font-family: var(--sx-mono); font-weight: 600; }}
.sx-pill.ok {{ color: var(--sx-normal); border-color: rgba(16, 185, 129, 0.35); }}
.sx-pill.bad {{ color: var(--sx-attack); border-color: rgba(244, 63, 94, 0.40); }}
.sx-pill.warn {{ color: var(--sx-warning); border-color: rgba(245, 158, 11, 0.40); }}
.sx-pill.info {{ color: var(--sx-accent); border-color: rgba(34, 211, 238, 0.35); }}
.sx-pill span {{ color: var(--sx-text); }}

/* Section titles */
.sx-section {{ margin: 2rem 0 0.75rem; }}
.sx-section h3 {{ font-size: 1.15rem; font-weight: 650; margin: 0; padding: 0; }}
.sx-section p {{ color: var(--sx-muted); font-size: 0.9rem; margin: 0.2rem 0 0; max-width: 72ch; }}

/* KPI cards */
.sx-kpis {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.9rem; height: 100%; }}
.sx-kpi {{ display: flex; flex-direction: column; gap: 0.35rem; min-height: 128px; justify-content: space-between; }}
.sx-kpi-top {{ display: flex; align-items: center; justify-content: space-between; color: var(--sx-muted); font-size: 0.85rem; }}
.sx-kpi-value {{ font-family: var(--sx-mono); font-size: 2.1rem; font-weight: 600; line-height: 1; color: var(--sx-text);
  font-variant-numeric: tabular-nums; }}
.sx-kpi-sub {{ font-size: 0.8rem; color: var(--sx-muted); }}
.sx-kpi.total .sx-icon {{ color: var(--sx-accent); }}
.sx-kpi.normal .sx-icon {{ color: var(--sx-normal); }}
.sx-kpi.attack .sx-icon {{ color: var(--sx-attack); }}
.sx-kpi.pct .sx-icon {{ color: var(--sx-warning); }}
.sx-kpi.attack.glow {{ border-color: rgba(244, 63, 94, 0.55) !important;
  box-shadow: 0 0 0 1px rgba(244, 63, 94, 0.25), 0 0 32px rgba(244, 63, 94, 0.22), 0 10px 30px rgba(0, 0, 0, 0.35); }}
.sx-kpi.attack.glow .sx-kpi-value {{ color: var(--sx-attack); }}

/* Notices (errors, empty state) */
.sx-notice {{ display: flex; gap: 0.9rem; align-items: flex-start; border-left: 3px solid var(--sx-accent) !important; }}
.sx-notice.bad {{ border-left-color: var(--sx-attack) !important; }}
.sx-notice.warn {{ border-left-color: var(--sx-warning) !important; }}
.sx-notice .sx-icon {{ flex: none; margin-top: 2px; }}
.sx-notice.bad .sx-icon {{ color: var(--sx-attack); }}
.sx-notice.warn .sx-icon {{ color: var(--sx-warning); }}
.sx-notice h4 {{ margin: 0 0 0.25rem; padding: 0; font-size: 1rem; }}
.sx-notice p, .sx-notice li {{ color: var(--sx-muted); font-size: 0.9rem; margin: 0; }}
.sx-notice p + p {{ margin-top: 0.35rem; }}
.sx-notice ul {{ margin: 0.4rem 0 0; padding-left: 1.1rem; }}
.sx-notice code {{ color: var(--sx-text); background: rgba(148, 163, 184, 0.12); padding: 0.05rem 0.35rem; border-radius: 6px; }}
.sx-empty {{ text-align: center; padding: 3.5rem 1.5rem; }}
.sx-empty .sx-icon {{ color: var(--sx-accent); opacity: 0.9; }}
.sx-empty h4 {{ margin: 0.9rem 0 0.35rem; font-size: 1.1rem; }}
.sx-empty p {{ color: var(--sx-muted); margin: 0 auto; max-width: 52ch; }}

/* Connection inspector */
.sx-badge {{ display: inline-flex; align-items: center; gap: 0.35rem; padding: 0.2rem 0.65rem; border-radius: 999px;
  font-weight: 600; font-size: 0.85rem; }}
.sx-badge.attack {{ color: var(--sx-attack); background: rgba(244, 63, 94, 0.12); border: 1px solid rgba(244, 63, 94, 0.4); }}
.sx-badge.normal {{ color: var(--sx-normal); background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.4); }}
.sx-inspect-head {{ display: flex; flex-wrap: wrap; align-items: center; gap: 1.25rem; }}
.sx-inspect-head .sx-metric {{ font-family: var(--sx-mono); font-size: 1.05rem; }}
.sx-inspect-head .sx-metric small {{ display: block; font-family: var(--sx-sans); color: var(--sx-muted); font-size: 0.75rem; }}
.sx-groups {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 0.9rem; margin-top: 0.9rem; }}
.sx-card p {{ margin: 0; line-height: 1.6; max-width: 80ch; }}
.sx-group p {{ color: var(--sx-muted); font-size: 0.9rem; }}
.sx-group h5 {{ margin: 0 0 0.5rem; padding: 0; font-size: 0.9rem; color: var(--sx-accent); font-weight: 600; }}
.sx-kv {{ display: grid; grid-template-columns: 1fr auto; gap: 0.2rem 1rem; font-size: 0.82rem; }}
.sx-kv dt {{ font-family: var(--sx-mono); color: var(--sx-muted); overflow-wrap: anywhere; }}
.sx-kv dd {{ font-family: var(--sx-mono); margin: 0; text-align: right; color: var(--sx-text); }}

/* Widgets */
[data-testid="stFileUploaderDropzone"] {{ background: rgba(17, 24, 39, 0.6); border: 1px dashed rgba(34, 211, 238, 0.35);
  border-radius: var(--sx-radius); transition: border-color 160ms ease, background 160ms ease; }}
[data-testid="stFileUploaderDropzone"]:hover {{ border-color: var(--sx-accent); background: rgba(34, 211, 238, 0.05); }}
[data-testid="stBaseButton-primary"] {{ background: var(--sx-accent) !important; color: #04222A !important; border: none !important;
  font-weight: 650; border-radius: 10px; box-shadow: 0 0 22px rgba(34, 211, 238, 0.25); transition: box-shadow 160ms ease, transform 160ms ease; }}
[data-testid="stBaseButton-primary"]:hover {{ box-shadow: 0 0 30px rgba(34, 211, 238, 0.45); transform: translateY(-1px); }}
[data-testid="stBaseButton-primary"]:disabled {{ background: rgba(34, 211, 238, 0.18) !important; color: rgba(229, 231, 235, 0.6) !important; box-shadow: none; }}
[data-testid="stBaseButton-secondary"] {{ border-radius: 10px; border-color: var(--sx-border); }}
[data-testid="stDataFrame"] {{ border: 1px solid var(--sx-border); border-radius: var(--sx-radius); overflow: hidden; }}
.stCaption, [data-testid="stCaptionContainer"] {{ color: var(--sx-muted); }}
.sx-mono {{ font-family: var(--sx-mono); }}

/* Keyboard focus stays visible */
a:focus-visible, button:focus-visible, [role="radio"]:focus-visible {{ outline: 2px solid var(--sx-accent) !important; outline-offset: 2px; }}

@media (max-width: 768px) {{ .sx-kpis {{ grid-template-columns: 1fr; }} .sx-header {{ padding: 0.8rem; }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; transform: none !important; }} }}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


# --- components ---------------------------------------------------------------


def pill(kind: str, icon_name: str, text: str) -> str:
    return f'<span class="sx-pill {kind}">{icon(icon_name, 12)}{text}</span>'


def header(pills: list[str]) -> str:
    return (
        '<div class="sx-card sx-header"><div class="sx-brand">'
        f'<div class="sx-logo">{icon("shield", 22)}</div>'
        '<div><div class="sx-wordmark">SentinelAI</div>'
        '<div class="sx-tagline">AI-powered Network Intrusion Detection</div></div></div>'
        f'<div class="sx-pills">{"".join(pills)}</div></div>'
    )


def section(title: str, description: str = "") -> str:
    desc = f"<p>{escape(description)}</p>" if description else ""
    return f'<div class="sx-section"><h3>{escape(title)}</h3>{desc}</div>'


def kpi_card(kind: str, icon_name: str, label: str, value: str, sub: str, glow: bool = False) -> str:
    cls = f"sx-card sx-kpi {kind}" + (" glow" if glow else "")
    return (
        f'<div class="{cls}"><div class="sx-kpi-top"><span>{escape(label)}</span>{icon(icon_name, 20)}</div>'
        f'<div class="sx-kpi-value">{escape(value)}</div><div class="sx-kpi-sub">{escape(sub)}</div></div>'
    )


def kpi_grid(cards: list[str]) -> str:
    return f'<div class="sx-kpis">{"".join(cards)}</div>'


def notice(kind: str, icon_name: str, title: str, body_html: str) -> str:
    """kind: bad | warn | info. body_html must already be escaped."""
    return (
        f'<div class="sx-card sx-notice {kind}">{icon(icon_name, 22)}'
        f"<div><h4>{escape(title)}</h4>{body_html}</div></div>"
    )


def bullet_list(lines: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{escape(line)}</li>" for line in lines) + "</ul>"


def empty_state(title: str, text: str, icon_name: str = "radar") -> str:
    return (
        f'<div class="sx-card sx-empty">{icon(icon_name, 44)}'
        f"<h4>{escape(title)}</h4><p>{escape(text)}</p></div>"
    )


def badge(label: str) -> str:
    kind = "attack" if label == "Attack" else "normal"
    icon_name = "alert" if label == "Attack" else "shield_check"
    return f'<span class="sx-badge {kind}">{icon(icon_name, 14)}{escape(label)}</span>'
