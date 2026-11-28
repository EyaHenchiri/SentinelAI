"""CSS and small HTML components for the SentinelAI dashboard.

Owner: Person 2 (Full Stack). Colors, fonts, spacing and motion values come from theme.py only.
HTML is built on single lines: indented lines would be rendered as code blocks by Markdown.
Animated blocks (count-up KPIs, gauge) run in a small iframe via st.components.v1.html.
"""

from html import escape
from math import cos, radians, sin

import streamlit as st
import streamlit.components.v1 as components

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
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    "check": '<path d="M5 12l4 4 10-10"/>',
    "book": '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2V5z"/><path d="M4 19a2 2 0 0 1 2-2h13"/>',
    "flask": '<path d="M9 3h6M10 3v6L4.5 19a1.5 1.5 0 0 0 1.3 2h12.4a1.5 1.5 0 0 0 1.3-2L14 9V3"/><path d="M7 15h10"/>',
    "cpu": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "activity": '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
}


def icon(name: str, size: int = 18) -> str:
    return (
        f'<svg class="sx-icon" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">{_ICON_PATHS[name]}</svg>'
    )


# --- shared CSS pieces --------------------------------------------------------------

FONT_FACE = "".join(
    f'@font-face{{font-family:"{family}";src:url("{t.STATIC_URL}/fonts/{file}") format("woff2");'
    f"font-weight:100 900;font-style:normal;font-display:swap}}"
    for family, file in t.FONT_FILES.items()
)

_VARS = f"""
:root {{
  --sx-bg: {t.BG}; --sx-surface: {t.SURFACE}; --sx-glass: {t.SURFACE_GLASS}; --sx-border: {t.BORDER};
  --sx-text: {t.TEXT}; --sx-muted: {t.TEXT_MUTED}; --sx-accent: {t.ACCENT};
  --sx-normal: {t.NORMAL}; --sx-attack: {t.ATTACK}; --sx-warning: {t.WARNING};
  --sx-radius: {t.RADIUS}; --sx-radius-sm: {t.RADIUS_SM}; --sx-gap: {t.GAP}; --sx-pad: {t.PAD};
  --sx-sans: {t.FONT_SANS}; --sx-mono: {t.FONT_MONO};
  --edge: {t.rgba(t.ACCENT, 0.55)};
}}
"""

# Frosted glass card with a 1px gradient edge (accent -> nearly transparent), drawn by ::before
# with a mask so the edge stays crisp on a translucent fill. Each card sets its own --edge.
_CARD = f"""
{{SEL}} {{
  position: relative; background: var(--sx-glass);
  backdrop-filter: blur(12px) saturate(120%); -webkit-backdrop-filter: blur(12px) saturate(120%);
  border: none !important; border-radius: var(--sx-radius) !important;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.03), 0 14px 32px -14px rgba(0, 0, 0, 0.7);
  transition: transform 180ms ease, box-shadow 180ms ease;
}}
{{BEFORE}} {{
  content: ""; position: absolute; inset: 0; border-radius: inherit; padding: 1px; pointer-events: none; z-index: 2;
  background: linear-gradient(135deg, var(--edge) 0%, {t.rgba("#94A3B8", 0.10)} 42%, {t.rgba("#94A3B8", 0.07)} 100%);
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor; mask-composite: exclude;
}}
{{HOVER}} {{ transform: translateY(-2px); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04), 0 18px 38px -14px rgba(0, 0, 0, 0.8); }}
"""


def _card_css(selectors: list[str]) -> str:
    return (
        _CARD.replace("{SEL}", ", ".join(selectors))
        .replace("{BEFORE}", ", ".join(f"{s}::before" for s in selectors))
        .replace("{HOVER}", ", ".join(f"{s}:hover" for s in selectors))
    )


_CARD_SELECTORS = ['.sx-card', '[data-testid="stPlotlyChart"]', ".st-key-sx-upload"]
_REVEAL_KEYS = 10  # sections sx-sec-0 .. sx-sec-9 get a staggered entrance

_REVEAL = "".join(
    f".st-key-sx-sec-{i} {{ animation: sx-rise {t.REVEAL_MS}ms cubic-bezier(.2,.7,.2,1) {i * t.REVEAL_STEP_MS}ms both; }}"
    for i in range(_REVEAL_KEYS)
)

CSS = f"""
<style>
{FONT_FACE}
{_VARS}

/* Streamlit chrome: hide menu, footer, toolbar, colored top line; keep the sidebar toggle. */
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"] {{ display: none !important; }}
[data-testid="stHeader"] {{ background: transparent; height: 2.5rem; }}

/* Page: fine grid + cyan glow top left + very dark violet glow bottom right */
.stApp {{
  background-color: var(--sx-bg);
  background-image:
    radial-gradient(1100px 620px at 0% 0%, {t.GLOW_CYAN}, transparent 62%),
    radial-gradient(1000px 680px at 100% 100%, {t.GLOW_VIOLET}, transparent 64%),
    linear-gradient({t.GRID_LINE} 1px, transparent 1px),
    linear-gradient(90deg, {t.GRID_LINE} 1px, transparent 1px);
  background-size: auto, auto, 32px 32px, 32px 32px;
  background-attachment: fixed;
  color: var(--sx-text);
}}
.stApp, .stApp p, .stApp li, .stApp label, .stApp button, .stApp input, .stApp textarea, .stApp h1, .stApp h2,
.stApp h3, .stApp h4, .stApp h5, .stApp small, .stApp div[data-testid="stMarkdownContainer"] {{ font-family: var(--sx-sans); }}
[data-testid="stMainBlockContainer"] {{ padding-top: 1rem; padding-bottom: 4rem; max-width: 1400px; }}
h1, h2, h3, h4, h5 {{ letter-spacing: -0.01em; color: var(--sx-text); }}
code, pre, .sx-mono {{ font-family: var(--sx-mono) !important; }}

/* Cards */
{_card_css(_CARD_SELECTORS)}
.sx-card {{ padding: var(--sx-pad); }}
[data-testid="stPlotlyChart"] {{ padding: 0; overflow: hidden; }}
.st-key-sx-upload {{ padding: var(--sx-pad); gap: 0.6rem; }}

/* Entrance: each section fades in and rises 8px, one after another (once per mount). */
@keyframes sx-rise {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
{_REVEAL}

/* Hero header */
.sx-hero {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 1rem;
  padding: 1rem 1.25rem; margin-bottom: 0.4rem; --edge: {t.rgba(t.ACCENT, 0.7)}; }}
.sx-hero:hover {{ transform: none; }}
.sx-brand {{ display: flex; align-items: center; gap: 0.95rem; }}
.sx-logo {{ position: relative; display: grid; place-items: center; width: 46px; height: 46px; border-radius: 13px;
  color: var(--sx-accent); background: {t.rgba(t.ACCENT, 0.10)}; border: 1px solid {t.rgba(t.ACCENT, 0.40)};
  box-shadow: 0 0 0 6px {t.rgba(t.ACCENT, 0.05)}, 0 0 28px {t.rgba(t.ACCENT, 0.35)}; }}
.sx-wordmark {{ font-size: 1.45rem; font-weight: 700; letter-spacing: -0.025em; line-height: 1.1; }}
.sx-tagline {{ color: var(--sx-muted); font-size: 0.85rem; }}
.sx-radar {{ position: relative; width: 46px; height: 46px; border-radius: 50%; overflow: hidden; flex: none;
  margin-left: 0.4rem; border: 1px solid {t.rgba(t.ACCENT, 0.30)};
  background:
    repeating-radial-gradient(circle, transparent 0 7px, {t.rgba(t.ACCENT, 0.22)} 7px 8px),
    linear-gradient({t.rgba(t.ACCENT, 0.16)}, {t.rgba(t.ACCENT, 0.16)}) center / 1px 100% no-repeat,
    linear-gradient({t.rgba(t.ACCENT, 0.16)}, {t.rgba(t.ACCENT, 0.16)}) center / 100% 1px no-repeat,
    {t.rgba(t.ACCENT, 0.04)}; }}
.sx-radar::before {{ content: ""; position: absolute; inset: 0; border-radius: 50%;
  background: conic-gradient(from 0deg, {t.rgba(t.ACCENT, 0.55)}, {t.rgba(t.ACCENT, 0.0)} 70deg, transparent 360deg);
  animation: sx-sweep {t.RADAR_SWEEP_S}s linear infinite; }}
.sx-radar::after {{ content: ""; position: absolute; width: 4px; height: 4px; border-radius: 50%; top: 30%; left: 64%;
  background: var(--sx-accent); box-shadow: 0 0 8px var(--sx-accent); animation: sx-blip {t.RADAR_SWEEP_S}s linear infinite; }}
@keyframes sx-sweep {{ to {{ transform: rotate(360deg); }} }}
@keyframes sx-blip {{ 0%, 8% {{ opacity: 1; }} 40%, 100% {{ opacity: 0.15; }} }}
.sx-pills {{ display: flex; flex-wrap: wrap; gap: 0.5rem; }}
.sx-pill {{ display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.3rem 0.65rem; border-radius: 999px; white-space: nowrap;
  font-size: 0.78rem; border: 1px solid var(--sx-border); background: rgba(10, 14, 20, 0.6); color: var(--sx-text); }}
.sx-pill b {{ font-family: var(--sx-mono); font-weight: 600; }}
.sx-pill.ok {{ color: var(--sx-normal); border-color: {t.rgba(t.NORMAL, 0.35)}; }}
.sx-pill.bad {{ color: var(--sx-attack); border-color: {t.rgba(t.ATTACK, 0.40)}; }}
.sx-pill.warn {{ color: var(--sx-warning); border-color: {t.rgba(t.WARNING, 0.40)}; }}
.sx-pill.info {{ color: var(--sx-accent); border-color: {t.rgba(t.ACCENT, 0.35)}; }}

/* Section titles: numbered eyebrow in spaced small capitals, then the title */
.sx-section {{ margin: 1.9rem 0 0.8rem; }}
.sx-section.first {{ margin-top: 0.9rem; }}
.sx-eyebrow {{ display: flex; align-items: center; gap: 0.6rem; font-size: 0.72rem; font-weight: 600;
  letter-spacing: 0.16em; text-transform: uppercase; color: var(--sx-muted); margin-bottom: 0.35rem; }}
.sx-eyebrow .n {{ font-family: var(--sx-mono); color: var(--sx-accent); letter-spacing: 0.04em; }}
.sx-eyebrow::after {{ content: ""; flex: 1; height: 1px; background: linear-gradient(90deg, var(--sx-border), transparent); }}
.sx-section h3 {{ font-size: 1.2rem; font-weight: 650; margin: 0; padding: 0; display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }}
.sx-section p {{ color: var(--sx-muted); font-size: 0.9rem; margin: 0.25rem 0 0; max-width: 78ch; }}
.sx-tag {{ display: inline-flex; align-items: center; gap: 0.35rem; font-family: var(--sx-mono); font-size: 0.68rem;
  font-weight: 600; letter-spacing: 0.1em; padding: 0.2rem 0.55rem; border-radius: 6px; text-transform: uppercase; }}
.sx-tag.validation {{ color: var(--sx-warning); background: {t.rgba(t.WARNING, 0.10)}; border: 1px solid {t.rgba(t.WARNING, 0.40)}; }}
.sx-tag.test {{ color: var(--sx-accent); background: {t.rgba(t.ACCENT, 0.10)}; border: 1px solid {t.rgba(t.ACCENT, 0.45)}; }}
.sx-tag.selected {{ color: var(--sx-normal); background: {t.rgba(t.NORMAL, 0.10)}; border: 1px solid {t.rgba(t.NORMAL, 0.40)}; }}

/* Sidebar */
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, rgba(17, 24, 39, 0.88), rgba(10, 14, 20, 0.96));
  border-right: 1px solid var(--sx-border); }}
[data-testid="stSidebarHeader"] {{ padding-top: 1.1rem; }}
[data-testid="stLogo"] {{ height: 2.1rem; max-width: 100%; }}
[data-testid="stSidebarNavLink"] {{ border-radius: var(--sx-radius-sm); margin: 1px 0; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{ background: {t.rgba(t.ACCENT, 0.10)};
  box-shadow: inset 2px 0 0 var(--sx-accent); }}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{ color: var(--sx-text); font-weight: 600; }}
.sx-side {{ margin-top: 0.6rem; padding: 0.95rem 1rem; }}
.sx-side h6 {{ margin: 0 0 0.6rem; padding: 0; font-size: 0.68rem; font-weight: 600; letter-spacing: 0.16em;
  text-transform: uppercase; color: var(--sx-muted); }}
.sx-row {{ display: flex; align-items: center; justify-content: space-between; gap: 0.6rem; font-size: 0.84rem; padding: 0.22rem 0; }}
.sx-row > span:first-child {{ color: var(--sx-muted); }}
.sx-row b {{ font-family: var(--sx-mono); font-weight: 600; font-size: 0.8rem; text-align: right; overflow-wrap: anywhere; }}
.sx-state {{ display: inline-flex; align-items: center; gap: 0.35rem; font-weight: 600; font-size: 0.8rem; }}
.sx-state.ok {{ color: var(--sx-normal); }} .sx-state.bad {{ color: var(--sx-attack); }} .sx-state.warn {{ color: var(--sx-warning); }}
.sx-state.muted {{ color: var(--sx-muted); font-weight: 500; }}
.sx-side small {{ display: block; color: var(--sx-muted); font-size: 0.74rem; line-height: 1.45; margin-top: 0.55rem; }}

/* Notices (errors, empty state, info boxes) */
.sx-notice {{ display: flex; gap: 0.9rem; align-items: flex-start; }}
.sx-notice.bad {{ --edge: {t.rgba(t.ATTACK, 0.75)}; }} .sx-notice.warn {{ --edge: {t.rgba(t.WARNING, 0.75)}; }}
.sx-notice .sx-icon {{ flex: none; margin-top: 2px; color: var(--sx-accent); }}
.sx-notice.bad .sx-icon {{ color: var(--sx-attack); }} .sx-notice.warn .sx-icon {{ color: var(--sx-warning); }}
.sx-notice h4 {{ margin: 0 0 0.3rem; padding: 0; font-size: 1rem; font-weight: 650; }}
.sx-notice p, .sx-notice li {{ color: var(--sx-muted); font-size: 0.9rem; margin: 0; line-height: 1.55; }}
.sx-notice p + p {{ margin-top: 0.4rem; }}
.sx-notice ul {{ margin: 0.4rem 0 0.5rem; padding-left: 1.1rem; }}
.sx-notice li + li {{ margin-top: 0.25rem; }}
.sx-notice b, .sx-notice strong {{ color: var(--sx-text); }}
.sx-card code {{ color: var(--sx-text); background: rgba(148, 163, 184, 0.12); padding: 0.05rem 0.35rem; border-radius: 6px; font-size: 0.85em; }}
.sx-empty {{ text-align: center; padding: 3rem 1.5rem; }}
.sx-empty .sx-icon {{ color: var(--sx-accent); opacity: 0.9; }}
.sx-empty h4 {{ margin: 0.9rem 0 0.35rem; font-size: 1.1rem; }}
.sx-empty p {{ color: var(--sx-muted); margin: 0 auto; max-width: 52ch; }}
.sx-card p {{ margin: 0; line-height: 1.6; max-width: 80ch; }}

/* Upload panel */
.sx-format {{ color: var(--sx-muted); font-size: 0.84rem; line-height: 1.55; margin: 0; }}
.sx-format b {{ color: var(--sx-text); font-weight: 600; }}
.sx-format code {{ font-size: 0.8rem; color: var(--sx-text); background: rgba(148, 163, 184, 0.12); padding: 0.05rem 0.3rem; border-radius: 5px; }}

/* Model comparison table */
.sx-table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
.sx-table, .sx-table tr, .sx-table th, .sx-table td {{ border-left: none !important; border-right: none !important; border-top: none !important; background: transparent; }}
.sx-table th {{ text-align: right; font-weight: 600; font-size: 0.72rem; letter-spacing: 0.12em; text-transform: uppercase;
  color: var(--sx-muted); padding: 0 0.9rem 0.6rem; border-bottom: 1px solid var(--sx-border); }}
.sx-table th:first-child, .sx-table td:first-child {{ text-align: left; }}
.sx-table td {{ padding: 0.8rem 0.9rem; text-align: right; font-family: var(--sx-mono); border-bottom: 1px solid {t.rgba("#94A3B8", 0.07)}; }}
.sx-table td:first-child {{ font-family: var(--sx-sans); font-weight: 600; }}
.sx-table tr:last-child td {{ border-bottom: none; }}
.sx-table tr.selected td {{ background: {t.rgba(t.NORMAL, 0.06)}; }}
.sx-table tr.selected td:first-child {{ box-shadow: inset 3px 0 0 var(--sx-normal); }}
.sx-table .muted {{ color: var(--sx-muted); font-family: var(--sx-sans); font-size: 0.82rem; }}
.sx-table-wrap {{ overflow-x: auto; }}

/* Two-column explainer boxes */
.sx-duo {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: var(--sx-gap); }}
.sx-def {{ display: grid; grid-template-columns: auto 1fr; gap: 0.55rem 0.8rem; margin: 0.5rem 0 0.2rem; align-items: baseline; }}
.sx-def dt {{ font-family: var(--sx-mono); font-weight: 700; font-size: 0.8rem; padding: 0.1rem 0.45rem; border-radius: 6px; text-align: center; }}
.sx-def dt.fp {{ color: var(--sx-warning); background: {t.rgba(t.WARNING, 0.12)}; }}
.sx-def dt.fn {{ color: var(--sx-attack); background: {t.rgba(t.ATTACK, 0.12)}; }}
.sx-def dd {{ margin: 0; color: var(--sx-muted); font-size: 0.9rem; line-height: 1.5; }}
.sx-def dd b {{ color: var(--sx-text); }}

/* Connection inspector */
.sx-badge {{ display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.22rem 0.7rem; border-radius: 999px;
  font-weight: 650; font-size: 0.85rem; }}
.sx-badge.attack {{ color: var(--sx-attack); background: {t.rgba(t.ATTACK, 0.12)}; border: 1px solid {t.rgba(t.ATTACK, 0.45)}; }}
.sx-badge.normal {{ color: var(--sx-normal); background: {t.rgba(t.NORMAL, 0.12)}; border: 1px solid {t.rgba(t.NORMAL, 0.45)}; }}
.sx-badge.big {{ font-size: 1.15rem; padding: 0.5rem 1.05rem; gap: 0.55rem; border-radius: 12px; }}
.sx-inspect {{ display: grid; grid-template-columns: auto minmax(220px, 1fr) auto; gap: 1.4rem; align-items: center; }}
.sx-inspect.attack {{ --edge: {t.rgba(t.ATTACK, 0.75)}; }} .sx-inspect.normal {{ --edge: {t.rgba(t.NORMAL, 0.7)}; }}
.sx-scorebar {{ display: flex; flex-direction: column; gap: 0.45rem; }}
.sx-scorebar-top {{ display: flex; justify-content: space-between; align-items: baseline; font-size: 0.78rem; color: var(--sx-muted); }}
.sx-scorebar-top b {{ font-family: var(--sx-mono); font-size: 1.35rem; color: var(--sx-text); font-weight: 600; }}
.sx-track {{ position: relative; height: 10px; border-radius: 999px; background: rgba(148, 163, 184, 0.12); }}
.sx-fill {{ position: absolute; inset: 0 auto 0 0; border-radius: 999px; }}
.sx-fill.attack {{ background: linear-gradient(90deg, {t.rgba(t.ATTACK, 0.55)}, var(--sx-attack)); box-shadow: 0 0 14px {t.rgba(t.ATTACK, 0.45)}; }}
.sx-fill.normal {{ background: linear-gradient(90deg, {t.rgba(t.NORMAL, 0.55)}, var(--sx-normal)); }}
.sx-mark {{ position: absolute; top: -5px; bottom: -5px; width: 2px; background: var(--sx-accent); border-radius: 2px; }}
.sx-scale {{ position: relative; height: 1rem; font-family: var(--sx-mono); font-size: 0.7rem; color: var(--sx-muted); }}
.sx-scale span {{ position: absolute; transform: translateX(-50%); white-space: nowrap; }}
.sx-scale span.th {{ color: var(--sx-accent); }}
.sx-scale span:first-child {{ transform: none; }} .sx-scale span:last-child {{ transform: translateX(-100%); }}
.sx-facts {{ display: flex; gap: 1.4rem; }}
.sx-fact {{ font-family: var(--sx-mono); font-size: 1.2rem; font-weight: 600; }}
.sx-fact small {{ display: block; font-family: var(--sx-sans); color: var(--sx-muted); font-size: 0.72rem; font-weight: 500; margin-bottom: 0.15rem; }}
.sx-fact.amber {{ color: var(--sx-warning); }}
.sx-groups {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: var(--sx-gap); margin-top: var(--sx-gap); }}
.sx-group h5 {{ margin: 0 0 0.6rem; padding: 0; font-size: 0.72rem; font-weight: 600; letter-spacing: 0.14em;
  text-transform: uppercase; color: var(--sx-accent); }}
.sx-group p {{ color: var(--sx-muted); font-size: 0.9rem; }}
.sx-kv {{ display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 0.15rem 1rem; font-size: 0.82rem; margin: 0; }}
.sx-kv dt {{ font-family: var(--sx-mono); color: var(--sx-muted); overflow-wrap: break-word; padding: 0.15rem 0; }}
.sx-kv dd {{ font-family: var(--sx-mono); margin: 0; text-align: right; color: var(--sx-text); padding: 0.15rem 0; }}
.sx-kv dt.unusual {{ color: var(--sx-warning); }}
.sx-kv dd.unusual {{ color: var(--sx-warning); font-weight: 700; }}
.sx-kv dd.why {{ grid-column: 1 / -1; font-family: var(--sx-sans); font-size: 0.72rem; font-weight: 500; color: {t.rgba(t.WARNING, 0.85)};
  margin-top: -0.2rem; padding: 0 0 0.2rem; }}
.sx-legend {{ display: flex; align-items: center; gap: 0.5rem; color: var(--sx-muted); font-size: 0.82rem; margin-top: 0.7rem; }}
.sx-legend b {{ color: var(--sx-warning); }}

/* Widgets */
[data-testid="stFileUploaderDropzone"] {{ background: rgba(10, 14, 20, 0.55); border: 1px dashed {t.rgba(t.ACCENT, 0.35)};
  border-radius: var(--sx-radius-sm); transition: border-color 160ms ease, background 160ms ease; }}
[data-testid="stFileUploaderDropzone"]:hover {{ border-color: var(--sx-accent); background: {t.rgba(t.ACCENT, 0.05)}; }}
[data-testid="stBaseButton-primary"] {{ background: var(--sx-accent) !important; color: {t.ON_ACCENT} !important; border: none !important;
  font-weight: 650; border-radius: var(--sx-radius-sm); box-shadow: 0 0 22px {t.rgba(t.ACCENT, 0.25)}; transition: box-shadow 160ms ease, transform 160ms ease; }}
[data-testid="stBaseButton-primary"]:hover {{ box-shadow: 0 0 30px {t.rgba(t.ACCENT, 0.45)}; transform: translateY(-1px); }}
[data-testid="stBaseButton-primary"]:disabled {{ background: {t.rgba(t.ACCENT, 0.18)} !important; color: rgba(229, 231, 235, 0.6) !important; box-shadow: none; }}
[data-testid^="stBaseButton"] p {{ white-space: nowrap; }}
[data-testid="stBaseButton-secondary"] {{ border-radius: var(--sx-radius-sm); border-color: var(--sx-border); background: rgba(10, 14, 20, 0.5); }}
[data-testid="stDataFrame"] {{ border: 1px solid var(--sx-border); border-radius: var(--sx-radius); overflow: hidden; }}
.stCaption, [data-testid="stCaptionContainer"] {{ color: var(--sx-muted); }}
.st-key-sx-overview iframe, .st-key-sx-kpis iframe {{ display: block; }}

/* Keyboard focus stays visible */
a:focus-visible, button:focus-visible, [role="radio"]:focus-visible, [role="option"]:focus-visible {{
  outline: 2px solid var(--sx-accent) !important; outline-offset: 2px; }}

@media (max-width: 768px) {{ .sx-hero {{ padding: 0.8rem; }} .sx-radar {{ display: none; }}
  .sx-inspect {{ grid-template-columns: 1fr; }} .sx-duo {{ grid-template-columns: 1fr; }} }}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
  .sx-card:hover, [data-testid="stPlotlyChart"]:hover {{ transform: none; }}
}}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def section_container(index: int):
    """Keyed container for one page section: it gets the staggered entrance animation."""
    return st.container(key=f"sx-sec-{index % _REVEAL_KEYS}")


# --- small components -----------------------------------------------------------


def pill(kind: str, icon_name: str, text: str) -> str:
    return f'<span class="sx-pill {kind}">{icon(icon_name, 12)}{text}</span>'


def header(pills: list[str]) -> str:
    return (
        '<header class="sx-card sx-hero"><div class="sx-brand">'
        f'<div class="sx-logo">{icon("shield", 24)}</div>'
        '<div><div class="sx-wordmark">SentinelAI</div>'
        '<div class="sx-tagline">Network intrusion detection</div></div>'
        '<div class="sx-radar" aria-hidden="true"></div></div>'
        f'<div class="sx-pills">{"".join(pills)}</div></header>'
    )


def section(number: str, eyebrow: str, title: str, description: str = "", tag: str = "", first: bool = False) -> str:
    """Numbered eyebrow ("01 Overview"), title with an optional tag, short description. tag is trusted HTML."""
    desc = f"<p>{escape(description)}</p>" if description else ""
    cls = "sx-section first" if first else "sx-section"
    num = f'<span class="n">{escape(number)}</span>' if number else ""
    return (
        f'<div class="{cls}"><div class="sx-eyebrow">{num}<span>{escape(eyebrow)}</span></div>'
        f"<h3>{escape(title)}{tag}</h3>{desc}</div>"
    )


def tag(kind: str, text: str, icon_name: str | None = None) -> str:
    ico = icon(icon_name, 12) if icon_name else ""
    return f'<span class="sx-tag {kind}">{ico}{escape(text)}</span>'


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


def badge(label: str, big: bool = False) -> str:
    kind = "attack" if label == "Attack" else "normal"
    icon_name = "alert" if label == "Attack" else "shield_check"
    size = " big" if big else ""
    return f'<span class="sx-badge {kind}{size}">{icon(icon_name, 20 if big else 14)}{escape(label)}</span>'


def side_block(title: str, rows: list[tuple[str, str]], note: str = "") -> str:
    """Sidebar card. rows: (label, value_html); values must already be escaped."""
    body = "".join(f'<div class="sx-row"><span>{escape(k)}</span>{v}</div>' for k, v in rows)
    small = f"<small>{escape(note)}</small>" if note else ""
    return f'<div class="sx-card sx-side"><h6>{escape(title)}</h6>{body}{small}</div>'


def state(kind: str, text: str) -> str:
    """Status value with an icon, so the meaning never depends on color alone."""
    ico = {"ok": "check", "bad": "x", "warn": "alert"}.get(kind, "dot")
    return f'<span class="sx-state {kind}">{icon(ico, 12)}{escape(text)}</span>'


def logo_svg() -> str:
    """Sidebar wordmark for st.logo (inline SVG, offline)."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="180" height="32" viewBox="0 0 180 32">'
        f'<rect x="1" y="1" width="30" height="30" rx="9" fill="{t.rgba(t.ACCENT, 0.12)}" stroke="{t.rgba(t.ACCENT, 0.5)}"/>'
        f'<path d="M16 7l7 2.6v5.2c0 3.9-3 7.2-7 7.8-4-.6-7-3.9-7-7.8V9.6L16 7z" fill="none" stroke="{t.ACCENT}" '
        'stroke-width="1.8" stroke-linejoin="round"/>'
        f'<text x="40" y="21.5" fill="{t.TEXT}" font-family=\'Inter, "Segoe UI", sans-serif\' font-size="16" '
        'font-weight="700" letter-spacing="-0.3">SentinelAI</text></svg>'
    )


# --- animated blocks (iframe): count-up KPIs and the threat gauge ---------------------

_COMPONENT_CSS = f"""
{FONT_FACE}
{_VARS}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; background: transparent; color: var(--sx-text); font-family: var(--sx-sans); overflow: hidden; }}
body {{ padding: 2px 2px 10px; }}
{_card_css([".card"])}
.card {{ padding: 16px 18px; display: flex; flex-direction: column; justify-content: space-between; min-width: 0; }}
.top {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; color: var(--sx-muted); font-size: 13px; font-weight: 500; }}
.top .sx-icon {{ color: var(--edge-solid); flex: none; }}
.ico {{ display: grid; place-items: center; width: 30px; height: 30px; border-radius: 9px; background: var(--edge-soft); }}
.value {{ font-family: var(--sx-mono); font-size: 34px; font-weight: 600; line-height: 1; letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums; white-space: nowrap; }}
.value .unit {{ font-size: 0.5em; color: var(--sx-muted); margin-left: 4px; font-weight: 500; }}
.value.na {{ font-family: var(--sx-sans); font-size: 15px; color: var(--sx-muted); font-weight: 500; }}
.sub {{ color: var(--sx-muted); font-size: 12px; line-height: 1.4; }}
.card.glow {{ box-shadow: 0 0 0 1px {t.rgba(t.ATTACK, 0.30)}, 0 0 26px -2px {t.rgba(t.ATTACK, 0.35)}, 0 14px 32px -14px rgba(0,0,0,.7); }}
.card.glow .value {{ color: var(--sx-attack); }}
.grid {{ display: grid; gap: var(--sx-gap); height: calc(100vh - 12px); }}
.overview {{ grid-template-columns: minmax(250px, 1.2fr) 1fr 1fr; grid-template-rows: 1fr 1fr; }}
.overview .gauge {{ grid-row: 1 / span 2; }}
.strip {{ grid-template-columns: repeat(var(--cols), minmax(0, 1fr)); }}
.strip .sub {{ min-height: 2.8em; }}  /* one or two lines: values stay aligned */
.gauge {{ align-items: center; justify-content: flex-start; gap: 2px; padding-top: 14px; }}
.gauge .top {{ width: 100%; }}
.dial {{ position: relative; width: 100%; max-width: 280px; margin-top: 4px; }}
.dial svg {{ display: block; width: 100%; height: auto; overflow: visible; }}
.halo {{ position: absolute; left: 50%; top: 58%; width: 62%; aspect-ratio: 1; transform: translate(-50%, -50%);
  border-radius: 50%; background: radial-gradient(circle, var(--halo) 0%, transparent 68%); filter: blur(6px); }}
.readout {{ position: absolute; left: 0; right: 0; top: 44%; text-align: center; }}
.readout .value {{ font-size: 40px; }}
.band {{ white-space: nowrap; display: inline-flex; align-items: center; gap: 6px; margin-top: 6px; font-size: 12px; font-weight: 600;
  padding: 3px 10px; border-radius: 999px; border: 1px solid var(--band-line); color: var(--band); background: var(--band-soft); }}
.gauge .sub {{ text-align: center; max-width: 30ch; margin-top: -4px; }}
@media (max-width: 720px) {{ .overview {{ grid-template-columns: 1fr 1fr; grid-template-rows: auto; }}
  .overview .gauge {{ grid-column: 1 / span 2; grid-row: auto; }} .value {{ font-size: 26px; }} }}
@media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ animation: none !important; transition: none !important; }}
  .card:hover {{ transform: none; }} }}
"""

# Count-up: the HTML already holds the final values (correct even without JS); on first mount
# the numbers and the gauge arc run from 0 to their value. Skipped for reduced motion.
_COUNT_UP_JS = f"""
(function () {{
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  var nums = document.querySelectorAll('[data-to]');
  var arc = document.querySelector('[data-arc]');
  var dur = {t.COUNT_UP_MS}, t0 = null;
  function fmt(v, d) {{ return v.toLocaleString('en-US', {{minimumFractionDigits: d, maximumFractionDigits: d}}); }}
  function frame(now) {{
    if (t0 === null) t0 = now;
    var p = Math.min(1, (now - t0) / dur), k = 1 - Math.pow(1 - p, 3);
    nums.forEach(function (el) {{ el.firstChild.nodeValue = fmt(parseFloat(el.dataset.to) * k, +el.dataset.dec || 0); }});
    if (arc) arc.setAttribute('stroke-dasharray', (parseFloat(arc.dataset.arc) * k).toFixed(2) + ' 100');
    if (p < 1) requestAnimationFrame(frame);
  }}
  requestAnimationFrame(frame);
}})();
"""


def _edge_vars(kind: str) -> str:
    c = t.CARD_ACCENT.get(kind, t.ACCENT)
    return f"--edge:{t.rgba(c, 0.65)};--edge-solid:{c};--edge-soft:{t.rgba(c, 0.12)}"


def kpi_tile(kind: str, icon_name: str, label: str, value: float | None, sub: str,
             decimals: int = 0, unit: str = "", glow: bool = False) -> str:
    """One KPI card. value None -> 'Not computed yet' (never a made-up number)."""
    if value is None:
        number = '<div class="value na">Not computed yet</div>'
    else:
        shown = f"{value:,.{decimals}f}"
        unit_html = f'<span class="unit">{escape(unit)}</span>' if unit else ""
        number = f'<div class="value"><span data-to="{value}" data-dec="{decimals}">{shown}</span>{unit_html}</div>'
    cls = "card glow" if glow else "card"
    return (
        f'<div class="{cls}" style="{_edge_vars(kind)}"><div class="top"><span>{escape(label)}</span>'
        f'<span class="ico">{icon(icon_name, 16)}</span></div>{number}<div class="sub">{escape(sub)}</div></div>'
    )


def _arc_point(cx: float, cy: float, r: float, angle_deg: float) -> tuple[float, float]:
    a = radians(angle_deg)
    return cx + r * cos(a), cy - r * sin(a)


def _arc_path(cx: float, cy: float, r: float, start_pct: float, end_pct: float) -> str:
    """SVG arc for a 240-degree gauge (0 % bottom left, 100 % bottom right, clockwise)."""
    a0, a1 = 210 - 2.4 * start_pct, 210 - 2.4 * end_pct
    (x0, y0), (x1, y1) = _arc_point(cx, cy, r, a0), _arc_point(cx, cy, r, a1)
    large = 1 if (a0 - a1) > 180 else 0
    return f"M {x0:.2f} {y0:.2f} A {r} {r} 0 {large} 1 {x1:.2f} {y1:.2f}"


def _mix(c1: str, c2: str, k: float) -> str:
    a = [int(c1.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]
    b = [int(c2.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * k):02X}" for x, y in zip(a, b))


# Arc color along the scale: emerald -> amber -> coral, matching the display bands.
_ARC_STOPS = [(0, t.NORMAL), (5, t.NORMAL), (15, t.WARNING), (25, t.WARNING), (40, t.ATTACK), (100, t.ATTACK)]


def _arc_color(pct: float) -> str:
    for (p0, c0), (p1, c1) in zip(_ARC_STOPS, _ARC_STOPS[1:]):
        if pct <= p1:
            return _mix(c0, c1, (pct - p0) / (p1 - p0) if p1 > p0 else 0)
    return _ARC_STOPS[-1][1]


def gauge_tile(pct: float, band_label: str, band_color: str) -> str:
    """Threat level: thick 240-degree arc with an emerald -> amber -> coral scale, value in the center."""
    cx, cy, r, w = 100, 98, 78, 16
    segments = "".join(
        f'<path d="{_arc_path(cx, cy, r, i, min(i + 1.4, 100))}" stroke="{_arc_color(i + 0.5)}"/>' for i in range(100)
    )
    full = _arc_path(cx, cy, r, 0, 100)
    pct = max(0.0, min(100.0, pct))
    value_arc = (
        f'<mask id="m"><path d="{full}" pathLength="100" stroke="#fff" stroke-width="{w}" fill="none" '
        f'stroke-linecap="round" stroke-dasharray="{pct:.2f} 100" data-arc="{pct:.2f}"/></mask>'
        f'<g mask="url(#m)" fill="none" stroke-width="{w + 2}" style="filter:drop-shadow(0 0 6px {t.rgba(band_color, 0.55)})">'
        f"{segments}</g>"
        if pct > 0 else ""
    )
    (x0, y0), (x1, y1) = _arc_point(cx, cy, r, 210), _arc_point(cx, cy, r, -30)
    ticks = (f'<text x="{x0:.1f}" y="{y0 + 17:.1f}" text-anchor="middle">0%</text>'
             f'<text x="{x1:.1f}" y="{y1 + 17:.1f}" text-anchor="middle">100%</text>')
    svg = (
        '<svg viewBox="0 0 200 160" role="img" aria-label="Threat level gauge">'
        f'<path d="{full}" fill="none" stroke="rgba(148,163,184,0.13)" stroke-width="{w}" stroke-linecap="round"/>'
        f"{value_arc}"
        f'<g fill="{t.TEXT_MUTED}" font-family=\'{t.FONT_MONO}\' font-size="8" opacity="0.8">{ticks}</g></svg>'
    )
    style = (
        f"{_edge_vars('attack' if pct > 0 else 'normal')};--halo:{t.rgba(band_color, 0.22)};--band:{band_color};"
        f"--band-line:{t.rgba(band_color, 0.45)};--band-soft:{t.rgba(band_color, 0.10)}"
    )
    return (
        f'<div class="card gauge" style="{style}"><div class="top"><span>Threat level</span>'
        f'<span class="ico">{icon("radar", 16)}</span></div>'
        f'<div class="dial"><div class="halo"></div>{svg}<div class="readout">'
        f'<div class="value"><span data-to="{pct}" data-dec="1">{pct:.1f}</span><span class="unit">%</span></div>'
        f'<div class="band">{icon("activity", 12)}{escape(band_label)}</div></div></div>'
        '<div class="sub">Share of rows classified Attack. Bands are a reading aid, not a severity score.</div></div>'
    )


def animated_block(body: str, height: int) -> None:
    """Render cards in a small iframe so the count-up script can run. Same HTML on rerun = no replay."""
    doc = (
        '<!doctype html><html><head><meta charset="utf-8">'
        f"<style>{_COMPONENT_CSS}</style></head><body>{body}<script>{_COUNT_UP_JS}</script></body></html>"
    )
    components.html(doc, height=height)


def overview_grid(gauge: str, tiles: list[str]) -> str:
    return f'<div class="grid overview">{gauge}{"".join(tiles)}</div>'


def kpi_strip(tiles: list[str]) -> str:
    return f'<div class="grid strip" style="--cols:{len(tiles)}">{"".join(tiles)}</div>'
