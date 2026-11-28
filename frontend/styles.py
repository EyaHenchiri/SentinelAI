"""CSS and small HTML components for the SentinelAI console ("data terminal" direction).

Owner: Person 2 (Full Stack). Colours, fonts and spacing come from theme.py only; the CSS is built
for the active mode (dark or light) on every run. HTML is built on single lines: indented lines
would be rendered as code blocks by Markdown.

Rules kept on purpose (design review, Step 5B): flat surfaces one tone step from the ground, no
gradients, glows, glass or entrance animations; colour on data and status only; every selection is a
1px accent line as wide as its label; figures in a monospace with tabular digits; sentence case.
"""

from html import escape

import streamlit as st

import theme as t
from i18n import t as tr

# Outline icons, 1.6px stroke, grey by default. Used inline before a label, never in a tinted box.
_ICON_PATHS = {
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6l8-3z"/>',
    "alert": '<path d="M12 3L2 20h20L12 3z"/><path d="M12 10v4"/><path d="M12 17h.01"/>',
    "check": '<path d="M5 12l4 4 10-10"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "plug": '<path d="M9 2v6M15 2v6"/><path d="M6 8h12v3a6 6 0 0 1-12 0V8z"/><path d="M12 17v5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/>',
    "file": '<path d="M14 3H6v18h12V7l-4-4z"/><path d="M14 3v4h4"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/>',
    "eye": '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
}


def icon(name: str, size: int = 16) -> str:
    return (
        f'<svg class="sx-icon" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">{_ICON_PATHS[name]}</svg>'
    )


FONT_FACE = "".join(
    f'@font-face{{font-family:"{family}";src:url("{t.STATIC_URL}/fonts/{file}") format("woff2");'
    f"font-weight:100 900;font-style:normal;font-display:swap}}"
    for family, file in t.FONT_FILES.items()
)


def css(mode: str) -> str:
    p = t.palette(mode)
    return f"""
<style>
{FONT_FACE}
:root {{
  --ground: {p['ground']}; --surface: {p['surface']}; --raised: {p['raised']}; --border: {p['border']};
  --rule: {p['rule']}; --control: {p['control']}; --text: {p['text']}; --muted: {p['muted']};
  --accent: {p['accent']}; --attack: {p['attack']}; --normal: {p['normal']}; --warning: {p['warning']};
  --attack-bg: {p['attack_bg']}; --normal-bg: {p['normal_bg']}; --warning-bg: {p['warning_bg']};
  --suspicious: {p['suspicious']}; --suspicious-bg: {p['suspicious_bg']};
  --primary: {p['primary']}; --on-primary: {p['on_primary']}; --neutral: {p['neutral']};
  --sans: {t.FONT_SANS}; --mono: {t.FONT_MONO};
  --radius: {t.RADIUS}; --radius-control: {t.RADIUS_CONTROL}; --gap: {t.GAP}; --pad: {t.PAD};
  --ease-out: {t.EASE_OUT};
}}

/* Streamlit chrome off; keep the sidebar toggle. */
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"] {{ display: none !important; }}
[data-testid="stHeader"] {{ background: transparent; height: 2.5rem; }}

/* Ground, type */
.stApp {{ background: var(--ground); color: var(--text); }}
.stApp, .stApp p, .stApp li, .stApp label, .stApp button, .stApp input, .stApp textarea,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp small,
.stApp div[data-testid="stMarkdownContainer"] {{ font-family: var(--sans); }}
.stApp p, .stApp li {{ font-size: {t.FS_BODY}px; line-height: 1.55; }}
[data-testid="stMainBlockContainer"] {{ padding: 1.5rem 2rem 4rem; max-width: 1320px; }}
code, pre, .num {{ font-family: var(--mono) !important; font-variant-numeric: tabular-nums; }}
::selection {{ background: {t.rgba(p['accent'], 0.25)}; }}

/* Title row: a noun, then one sentence about the data */
.sx-title {{ margin: 0 0 var(--gap); }}
.sx-title h1 {{ font-size: {t.FS_TITLE}px; font-weight: 700; letter-spacing: -0.01em; line-height: 1.2; margin: 0; padding: 0;
  color: var(--text); }}
.sx-title p {{ color: var(--muted); font-size: 15px; margin: 6px 0 0; max-width: 78ch; }}
.sx-title p b {{ color: var(--text); font-weight: 600; }}

/* Section titles: 20/400 in the muted grey, a pill beside when the data has a status */
.sx-section {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 40px 0 12px; }}
.sx-section h2 {{ font-size: {t.FS_SECTION}px; font-weight: 400; color: var(--muted); margin: 0; padding: 0; letter-spacing: 0; }}
.sx-section p {{ flex-basis: 100%; color: var(--muted); margin: 0; font-size: 13px; }}

/* Panels: one tone step from the ground, 1px edge, tight radius, no shadow */
.sx-panel, [data-testid="stPlotlyChart"], .st-key-sx-upload {{
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); }}
.sx-panel {{ padding: var(--pad); margin-bottom: 8px; }}
.st-key-sx-upload {{ padding: var(--pad); gap: 12px; }}
[data-testid="stPlotlyChart"] {{ padding: 4px 0 0; overflow: hidden; }}
.sx-panel h3 {{ font-size: 16px; font-weight: 600; margin: 0 0 12px; padding: 0; color: var(--text); }}
.sx-panel h3 small {{ font-weight: 400; color: var(--muted); font-size: 13px; margin-left: 8px; }}
.sx-panel p {{ color: var(--muted); margin: 0; max-width: 80ch; }}
.sx-panel p + p {{ margin-top: 8px; }}
.sx-panel p b {{ color: var(--text); font-weight: 600; }}
.sx-panel ul {{ margin: 0; padding-left: 18px; color: var(--muted); }}
.sx-panel li + li {{ margin-top: 4px; }}
.sx-panel li b {{ color: var(--text); font-weight: 600; }}
.sx-panel code {{ font-size: 12px; color: var(--text); background: var(--raised); padding: 1px 5px; border-radius: 4px; }}

/* KPI strip: one container split by 1px dividers, label over value, figures in mono */
.sx-kpis, .sx-cols {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }}
.n2 {{ grid-template-columns: repeat(2, minmax(0, 1fr)) !important; }} .n3 {{ grid-template-columns: repeat(3, minmax(0, 1fr)) !important; }}
.n5 {{ grid-template-columns: repeat(5, minmax(0, 1fr)) !important; }} .n6 {{ grid-template-columns: repeat(6, minmax(0, 1fr)) !important; }}
.sx-kpis {{ margin-bottom: 8px; background: var(--surface);
  border: 1px solid var(--border); border-radius: var(--radius); }}
.sx-kpi {{ padding: 16px var(--pad); min-width: 0; }}
.sx-kpi + .sx-kpi {{ border-left: 1px solid var(--border); }}
.sx-kpi span {{ display: block; color: var(--muted); font-size: 13px; }}
.sx-kpi b {{ display: block; font-family: var(--mono); font-variant-numeric: tabular-nums; font-weight: 500;
  font-size: {t.FS_KPI}px; line-height: 1.25; margin-top: 6px; color: var(--text); white-space: nowrap; }}
.sx-kpi b small {{ font-size: 0.6em; color: var(--muted); margin-left: 3px; font-weight: 400; }}
.sx-kpi.lead b {{ font-size: {t.FS_KPI_LEAD}px; }}
.sx-kpi.bad b {{ color: var(--attack); }}
.sx-kpi.review b {{ color: var(--suspicious); }}
.sx-kpi em {{ display: block; font-style: normal; color: var(--muted); font-size: 12px; margin-top: 4px; }}
.sx-kpi .na {{ font-family: var(--sans); font-size: 14px; color: var(--muted); font-weight: 400; }}

/* Pills: pale tint, dark text of the same hue; beside a title or a value, never above */
.sx-pill {{ display: inline-flex; align-items: center; gap: 5px; flex: none; white-space: nowrap; font-size: 12px;
  font-weight: 500; line-height: 1; padding: 5px 9px; border-radius: var(--radius-control); }}
.sx-pill.attack {{ background: var(--attack-bg); color: var(--attack); }}
.sx-pill.normal {{ background: var(--normal-bg); color: var(--normal); }}
.sx-pill.warning {{ background: var(--warning-bg); color: var(--warning); }}
.sx-pill.neutral {{ background: var(--raised); color: var(--muted); }}
.sx-pill.suspicious {{ background: var(--suspicious-bg); color: var(--suspicious); }}
.sx-pill.big {{ font-size: 15px; padding: 8px 14px; gap: 7px; }}

/* Bar lists (attack surface, recall by family): label, figure right, a thin bar under */
.sx-cols > div {{ padding: 0 var(--pad); min-width: 0; }}
.sx-cols > div:first-child {{ padding-left: 0; }}
.sx-cols > div:last-child {{ padding-right: 0; }}
.sx-cols > div + div {{ border-left: 1px solid var(--border); }}
.sx-cols h4 {{ font-size: 13px; font-weight: 500; color: var(--muted); margin: 0 0 8px; padding: 0; }}
.sx-bar {{ padding: 6px 0 7px; }}
.sx-bar-top {{ display: flex; justify-content: space-between; gap: 12px; font-size: 13px; }}
.sx-bar-top span {{ font-family: var(--mono); color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.sx-bar-top b {{ font-family: var(--mono); font-variant-numeric: tabular-nums; font-weight: 500; color: var(--text); white-space: nowrap; }}
.sx-bar-top b small {{ color: var(--muted); font-weight: 400; margin-left: 6px; }}
.sx-bar-track {{ height: 3px; margin-top: 5px; background: var(--raised); border-radius: 2px; }}
.sx-bar-fill {{ height: 3px; border-radius: 2px; background: var(--neutral); }}
.sx-bar.top .sx-bar-fill {{ background: var(--text); }}
.sx-bar.hue .sx-bar-fill {{ background: var(--accent); }}
.sx-bar.low .sx-bar-top b {{ color: var(--attack); }}

/* Key-value rows (sidebar, summaries) */
.sx-kv {{ display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 0 16px; margin: 0; min-width: 0; }}
.stApp .sx-kv dt, .stApp .sx-kv dd {{ font-size: 13px; line-height: 1.45; }}
.sx-kv dt {{ color: var(--muted); padding: 5px 0; }}
.sx-kv dd {{ margin: 0; padding: 5px 0; text-align: right; color: var(--text); font-family: var(--mono); min-width: 0;
  font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }}
.sx-state {{ display: inline-flex; align-items: center; gap: 5px; font-family: var(--sans); }}
.sx-state.ok {{ color: var(--normal); }} .sx-state.bad {{ color: var(--attack); }}
.sx-state.warn {{ color: var(--warning); }} .sx-state.muted {{ color: var(--muted); }}

/* Sidebar: page ground, 1px edge, plain blocks */
[data-testid="stSidebar"] {{ background: var(--ground); border-right: 1px solid var(--border); }}
[data-testid="stSidebarHeader"] {{ padding-top: 1.1rem; }}
[data-testid="stLogo"] {{ height: 1.9rem; max-width: 100%; }}
[data-testid="stSidebarNavLink"] {{ background: transparent !important; border-radius: 0; }}
[data-testid="stSidebarNavLink"] span {{ color: var(--muted); transition: color 120ms ease; }}
[data-testid="stSidebarNavLink"]:hover span {{ color: var(--text); }}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{ color: var(--text); }}
[data-testid="stSidebarNavLink"][aria-current="page"] span[data-testid="stIconMaterial"] {{ color: var(--accent); }}
[data-testid="stSidebarNavLink"][aria-current="page"] span:not([data-testid="stIconMaterial"]) {{
  box-shadow: inset 0 -1px 0 var(--accent); }}
[data-testid="stSidebarNavSeparator"] {{ border-color: var(--border); }}
.sx-side {{ margin-top: 18px; }}
.sx-side h6 {{ font-size: 12px; font-weight: 500; color: var(--muted); margin: 0 0 4px; padding: 0; letter-spacing: 0; }}
.sx-side small {{ display: block; color: var(--muted); font-size: 12px; line-height: 1.45; margin-top: 4px; }}

/* Notices: inside the block, one small status icon, the text in ink and muted */
.sx-notice {{ display: flex; gap: 12px; align-items: flex-start; }}
.sx-notice .sx-icon {{ flex: none; margin-top: 2px; color: var(--muted); }}
.sx-notice.bad .sx-icon {{ color: var(--attack); }} .sx-notice.warn .sx-icon {{ color: var(--warning); }}
.sx-notice h4 {{ font-size: 15px; font-weight: 600; margin: 0 0 4px; padding: 0; color: var(--text); }}
.sx-notice ul {{ margin-top: 6px; }}
.sx-empty h4 {{ font-size: 16px; font-weight: 600; margin: 0 0 6px; padding: 0; color: var(--text); }}

/* Comparison table: rules and alignment, sentence-case grey headers, no bands */
.sx-table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
.sx-table, .sx-table tr, .sx-table th, .sx-table td {{ border: none !important; background: transparent !important; }}
.sx-table th {{ text-align: right; font-weight: 400; font-size: 12px; color: var(--muted); padding: 0 12px 10px; }}
.sx-table td {{ text-align: right; padding: 11px 12px; font-family: var(--mono); font-variant-numeric: tabular-nums;
  border-top: 1px solid var(--rule) !important; color: var(--muted); }}
.sx-table th:first-child, .sx-table td:first-child {{ text-align: left; padding-left: 0; }}
.sx-table th:last-child, .sx-table td:last-child {{ padding-right: 0; }}
.sx-table td:first-child {{ font-family: var(--sans); color: var(--text); }}
.sx-table tr.selected td {{ color: var(--text); }}
.sx-table tr.selected td:first-child span {{ box-shadow: inset 0 -1px 0 var(--accent); font-weight: 600; }}

/* Two-column text panels */
.sx-duo {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--gap); align-items: start; }}
.sx-def {{ display: grid; grid-template-columns: auto 1fr; gap: 8px 12px; margin: 0 0 12px; align-items: baseline; }}
.sx-def dt {{ margin: 0; }}
.sx-def dd {{ margin: 0; color: var(--muted); font-size: 14px; line-height: 1.5; }}
.sx-def dd b {{ color: var(--text); font-weight: 600; }}

/* Connection inspector */
.sx-inspect {{ display: grid; grid-template-columns: auto minmax(220px, 1fr) auto; gap: 28px; align-items: center; }}
.sx-score-top {{ display: flex; justify-content: space-between; align-items: baseline; font-size: 13px; color: var(--muted); }}
.sx-score-top b {{ font-family: var(--mono); font-size: 22px; font-weight: 500; color: var(--text); }}
.sx-track {{ position: relative; height: 6px; margin-top: 8px; border-radius: 3px; background: var(--raised); }}
.sx-fill {{ position: absolute; inset: 0 auto 0 0; border-radius: 3px; }}
.sx-fill.attack {{ background: var(--attack); }} .sx-fill.normal {{ background: var(--normal); }}
.sx-fill.suspicious {{ background: var(--suspicious); }}
.sx-mark {{ position: absolute; top: -4px; bottom: -4px; width: 1px; background: var(--accent); }}
.sx-scale {{ position: relative; height: 18px; margin-top: 4px; font-family: var(--mono); font-size: 11px; color: var(--muted); }}
.sx-scale span {{ position: absolute; transform: translateX(-50%); white-space: nowrap; top: 2px; }}
.sx-scale span.th {{ color: var(--accent); }}
.sx-scale span:first-child {{ transform: none; }} .sx-scale span:last-child {{ transform: translateX(-100%); }}
.sx-facts {{ display: flex; gap: 28px; }}
.sx-fact span {{ display: block; color: var(--muted); font-size: 12px; }}
.sx-fact b {{ display: block; font-family: var(--mono); font-weight: 500; font-size: 20px; margin-top: 2px; }}
.sx-fact.warn b {{ color: var(--accent); }}
.sx-groups {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); background: var(--surface);
  border: 1px solid var(--border); border-radius: var(--radius); margin-top: 12px; }}
.sx-group {{ padding: 16px var(--pad); min-width: 0; }}
.sx-group:nth-child(even) {{ border-left: 1px solid var(--border); }}
.sx-group:nth-child(n+3) {{ border-top: 1px solid var(--border); }}
.sx-group h4 {{ font-size: 13px; font-weight: 500; color: var(--muted); margin: 0 0 6px; padding: 0; }}
.stApp .sx-group .sx-kv dt {{ font-family: var(--mono); font-size: 12px; padding: 3px 0; }}
.stApp .sx-group .sx-kv dd {{ font-size: 12px; padding: 3px 0; }}
.sx-group .sx-kv dt.unusual, .sx-group .sx-kv dd.unusual {{ color: var(--accent); }}
.sx-group .sx-kv dd.why {{ grid-column: 1 / -1; font-family: var(--sans); color: var(--accent); padding: 0 0 4px; }}
.sx-legend {{ display: flex; gap: 8px; align-items: center; color: var(--muted); font-size: 13px; margin-top: 10px; }}
.sx-legend b {{ color: var(--accent); font-weight: 600; }}

/* Alert details: source, family, action, then SHAP as signed bars around a centre line */
.sx-alert {{ display: grid; grid-template-columns: minmax(260px, 1fr) minmax(0, 1.6fr); gap: 28px; }}
.sx-alert .sx-kv {{ grid-template-columns: 130px minmax(0, 1fr); }}
.sx-alert .sx-kv dd {{ font-family: var(--sans); text-align: left; }}
.sx-alert h4 {{ font-size: 13px; font-weight: 500; color: var(--muted); margin: 0 0 8px; padding: 0; }}
.sx-shap {{ display: flex; flex-direction: column; gap: 12px; }}
.sx-shap-row {{ display: grid; grid-template-columns: minmax(0, 1fr) 70px; gap: 4px 12px; align-items: center; }}
.sx-shap-name {{ font-family: var(--mono); font-size: 13px; color: var(--text); overflow-wrap: anywhere; }}
.sx-shap-name small {{ color: var(--muted); margin-left: 6px; }}
.sx-shap-val {{ font-family: var(--mono); font-size: 13px; text-align: right; font-variant-numeric: tabular-nums; }}
.sx-shap-val.up {{ color: var(--attack); }} .sx-shap-val.down {{ color: var(--normal); }}
.sx-shap-track {{ grid-column: 1 / -1; position: relative; height: 8px; background: var(--raised); border-radius: 2px; }}
.sx-shap-track::after {{ content: ""; position: absolute; left: 50%; top: -3px; bottom: -3px; width: 1px; background: var(--muted); }}
.sx-shap-bar {{ position: absolute; top: 0; bottom: 0; border-radius: 2px; }}
.sx-shap-bar.up {{ left: 50%; background: var(--attack); }}
.sx-shap-bar.down {{ right: 50%; background: var(--normal); }}
.sx-shap-why {{ grid-column: 1 / -1; color: var(--muted); font-size: 13px; line-height: 1.45; }}
.sx-shap-axis {{ display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); }}
.sx-shap-axis span:first-child {{ color: var(--normal); }} .sx-shap-axis span:last-child {{ color: var(--attack); }}
.sx-title-row {{ display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }}

/* Widgets */
[data-testid="stFileUploaderDropzone"] {{ background: var(--raised); border: 1px dashed var(--control);
  border-radius: var(--radius); }}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-secondary"] {{
  border-radius: var(--radius-control) !important; min-height: 36px; font-weight: 500;
  transition: transform {t.PRESS_MS}ms var(--ease-out), border-color 120ms ease; }}
[data-testid="stBaseButton-primary"] {{ background: var(--primary) !important; border: 1px solid var(--primary) !important; }}
[data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-primary"] span {{ color: var(--on-primary) !important; }}
[data-testid="stBaseButton-primary"]:disabled {{ background: var(--raised) !important; border-color: var(--border) !important; }}
button[data-testid="stBaseButton-primary"]:disabled, button[data-testid="stBaseButton-primary"]:disabled * {{ color: var(--muted) !important; }}
[data-testid="stBaseButton-secondary"] {{ background: transparent !important; border: 1px solid var(--control) !important; }}
[data-testid="stBaseButton-secondary"] p {{ color: var(--text) !important; }}
[data-testid="stBaseButton-secondary"]:hover {{ border-color: var(--text) !important; }}
button:active:not(:disabled) {{ transform: scale(0.97); }}
[data-testid^="stBaseButton"] p {{ white-space: nowrap; }}
/* Segmented controls: no filled pill; the selected option carries the 1px accent line */
[data-testid="stBaseButton-segmented_control"], [data-testid="stBaseButton-segmented_controlActive"] {{
  background: transparent !important; border: none !important; border-radius: 0 !important; padding: 4px 2px !important;
  margin-right: 14px; min-height: 30px; box-shadow: none !important; }}
[data-testid="stBaseButton-segmented_control"] p {{ color: var(--muted) !important; }}
[data-testid="stBaseButton-segmented_control"]:hover p {{ color: var(--text) !important; }}
[data-testid="stBaseButton-segmented_controlActive"] p {{ color: var(--text) !important; box-shadow: inset 0 -1px 0 var(--accent); }}
[data-testid="stDataFrame"] {{ border: 1px solid var(--border); border-radius: var(--radius); overflow: hidden; }}
.stCaption, [data-testid="stCaptionContainer"] {{ color: var(--muted) !important; }}
[data-testid="stWidgetLabel"] p {{ color: var(--muted); font-size: 13px; }}
/* Demo dataset buttons: error tests get a dashed attack-coloured edge (and say so in their text) */
[class*="st-key-sx-demo-error"] button {{ border-style: dashed !important; border-color: var(--attack) !important; }}
[class*="st-key-sx-demo-error"] button p {{ color: var(--attack) !important; }}
[class*="st-key-sx-demo-"] button p {{ white-space: normal !important; text-align: left; }}
[class*="st-key-sx-demo-"] button {{ border-radius: var(--radius) !important; justify-content: flex-start; min-height: 44px; }}
.stApp p.sx-wlabel {{ color: var(--muted); font-size: 13px; margin: 0 0 -6px; }}

/* Keyboard focus stays visible */
a:focus-visible, button:focus-visible, [role="radio"]:focus-visible, [role="option"]:focus-visible {{
  outline: 2px solid var(--accent) !important; outline-offset: 2px; }}

@media (max-width: 900px) {{
  .sx-kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)) !important; }}
  .sx-kpi:nth-child(odd) {{ border-left: none; }} .sx-kpi:nth-child(n+3) {{ border-top: 1px solid var(--border); }}
  .sx-duo, .sx-groups, .sx-inspect, .sx-alert {{ grid-template-columns: 1fr; }}
  .sx-group:nth-child(even) {{ border-left: none; }} .sx-group + .sx-group {{ border-top: 1px solid var(--border); }}
  .sx-cols {{ grid-template-columns: 1fr !important; }} .sx-cols > div {{ padding: 0; }}
  .sx-cols > div + div {{ border-left: none; border-top: 1px solid var(--border); padding-top: 12px; margin-top: 12px; }}
  [data-testid="stMainBlockContainer"] {{ padding: 1rem 1rem 3rem; }}
}}
@media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ transition: none !important; }}
  button:active:not(:disabled) {{ transform: none; }} }}
</style>
"""


def inject_css(mode: str) -> None:
    st.markdown(css(mode), unsafe_allow_html=True)


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def lang_key(name: str) -> str:
    """Widget key for the current language.

    Streamlit identifies a widget by its label AND by its displayed options, so a translated widget
    becomes a new widget when the language changes. Each language gets its own key, and the chosen
    value is kept in st.session_state[name + "__value"] (see kept / keep) to seed the other one."""
    from i18n import current_lang

    return f"{name}_{current_lang()}"


def kept(name: str, fallback):
    return st.session_state.get(f"{name}__value", fallback)


def keep(name: str, value) -> None:
    st.session_state[f"{name}__value"] = value


def widget_label(text: str) -> None:
    """Translated label shown above a widget whose own label is fixed and hidden.

    Streamlit identifies a widget partly by its label: a label that changes with the language would
    reset the widget (theme, filters, chosen row, uploaded file). So widgets keep a constant label."""
    st.markdown(f'<p class="sx-wlabel">{escape(text)}</p>', unsafe_allow_html=True)


# --- components -------------------------------------------------------------------


def title_row(title: str, sentence_html: str = "", pill_html: str = "") -> str:
    """The screen's h1 (a noun), an optional status pill beside it, and one sentence about the data."""
    line = f"<p>{sentence_html}</p>" if sentence_html else ""
    return f'<div class="sx-title"><div class="sx-title-row"><h1>{escape(title)}</h1>{pill_html}</div>{line}</div>'


def section(title: str, sentence: str = "", pill_html: str = "") -> str:
    desc = f"<p>{escape(sentence)}</p>" if sentence else ""
    return f'<div class="sx-section"><h2>{escape(title)}</h2>{pill_html}{desc}</div>'


def pill(kind: str, text: str, icon_name: str | None = None, big: bool = False) -> str:
    """kind: attack | normal | warning | neutral."""
    ico = icon(icon_name, 15 if big else 12) if icon_name else ""
    return f'<span class="sx-pill {kind}{" big" if big else ""}">{ico}{escape(text)}</span>'


STATUS_PILL = {  # colour + text key + icon for each status: never colour alone
    "detected_attack": ("attack", "status.attack", "alert"),
    "suspicious_unknown": ("suspicious", "status.suspicious_long", "eye"),
    "normal_activity": ("normal", "status.normal", "check"),
}


def status_pill(status: str, big: bool = False, short: bool = False) -> str:
    kind, key, icon_name = STATUS_PILL.get(status, STATUS_PILL["normal_activity"])
    if short and status == "suspicious_unknown":
        key = "status.suspicious_short"
    return pill(kind, tr(key), icon_name, big)


def label_pill(label: str, big: bool = False) -> str:
    """Attack / Normal as a pale pill with an icon: never colour alone."""
    if label == "Attack":
        return pill("attack", "Attack", "alert", big)
    return pill("normal", "Normal", "check", big)


def kpi(label: str, value: str | None, unit: str = "", note: str = "", lead: bool = False, bad: bool = False,
        review: bool = False) -> str:
    """One cell of a KPI strip. value None -> 'Not computed yet' (never a made-up number).

    bad colours the figure as Attack, review as Suspicious (amber)."""
    cls = "sx-kpi" + (" lead" if lead else "") + (" bad" if bad else "") + (" review" if review else "")
    if value is None:
        figure = '<b class="na">Not computed yet</b>'
    else:
        unit_html = f"<small>{escape(unit)}</small>" if unit else ""
        figure = f"<b>{escape(value)}{unit_html}</b>"
    note_html = f"<em>{escape(note)}</em>" if note else ""
    return f'<div class="{cls}"><span>{escape(label)}</span>{figure}{note_html}</div>'


def kpi_strip(cells: list[str]) -> str:
    return f'<div class="sx-kpis n{len(cells)}">{"".join(cells)}</div>'


def panel(body_html: str, title: str = "", meta: str = "") -> str:
    meta_html = f"<small>{escape(meta)}</small>" if meta else ""
    head = f"<h3>{escape(title)}{meta_html}</h3>" if title else ""
    return f'<div class="sx-panel">{head}{body_html}</div>'


def notice(kind: str, icon_name: str, title: str, body_html: str) -> str:
    """kind: bad | warn | info. body_html must already be escaped."""
    return (f'<div class="sx-panel sx-notice {kind}">{icon(icon_name, 18)}'
            f"<div><h4>{escape(title)}</h4>{body_html}</div></div>")


def bullet_list(lines: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{escape(line)}</li>" for line in lines) + "</ul>"


def empty_state(title: str, text: str) -> str:
    return f'<div class="sx-panel sx-empty"><h4>{escape(title)}</h4><p>{escape(text)}</p></div>'


def bar_list(items: list[tuple[str, float, str, str]], scale: float, kind: str = "") -> str:
    """Ranked rows: (label, value, shown value, note). Thin bar at value/scale; top item in ink.

    kind "hue" draws the bars in the accent (the screen's main data); "" keeps them grey.
    """
    out = ""
    for i, (label, value, shown, note) in enumerate(items):
        width = 0 if not scale else max(0.0, min(1.0, value / scale)) * 100
        cls = "sx-bar" + (" top" if i == 0 and kind != "hue" else "") + (f" {kind}" if kind else "")
        note_html = f"<small>{escape(note)}</small>" if note else ""
        out += (f'<div class="{cls}"><div class="sx-bar-top"><span>{escape(label)}</span><b>{escape(shown)}{note_html}</b></div>'
                f'<div class="sx-bar-track"><div class="sx-bar-fill" style="width:{width:.1f}%"></div></div></div>')
    return out


def columns(blocks: list[str]) -> str:
    """Blocks side by side in one panel, split by 1px dividers."""
    return f'<div class="sx-cols n{len(blocks)}">{"".join(f"<div>{b}</div>" for b in blocks)}</div>'


def kv(rows: list[tuple[str, str]]) -> str:
    """Key-value list; values are trusted HTML (escape them before)."""
    return '<dl class="sx-kv">' + "".join(f"<dt>{escape(k)}</dt><dd>{v}</dd>" for k, v in rows) + "</dl>"


def state(kind: str, text: str) -> str:
    """Status value with an icon, so the meaning never depends on colour alone."""
    ico = {"ok": "check", "bad": "x", "warn": "alert"}.get(kind)
    return f'<span class="sx-state {kind}">{icon(ico, 12) if ico else ""}{escape(text)}</span>'


def side_block(title: str, rows: list[tuple[str, str]], note: str = "") -> str:
    small = f"<small>{escape(note)}</small>" if note else ""
    return f'<div class="sx-side"><h6>{escape(title)}</h6>{kv(rows)}{small}</div>'


def logo_svg(mode: str) -> str:
    """Product mark and name for st.logo: a shield cut by a scan line, in the accent (inline SVG)."""
    p = t.palette(mode)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="168" height="28" viewBox="0 0 168 28">'
        f'<path d="M12 2.5l8.5 3.2v6.4c0 5.3-3.6 9.7-8.5 11.1-4.9-1.4-8.5-5.8-8.5-11.1V5.7L12 2.5z" fill="none" '
        f'stroke="{p["accent"]}" stroke-width="1.8" stroke-linejoin="round"/>'
        f'<path d="M5 13h14" stroke="{p["accent"]}" stroke-width="1.8" stroke-linecap="round"/>'
        f'<text x="30" y="19.5" fill="{p["text"]}" font-family=\'"Public Sans", "Segoe UI", sans-serif\' font-size="16" '
        'font-weight="700" letter-spacing="-0.2">SentinelAI</text></svg>'
    )


def shap_bars(items: list[dict]) -> str:
    """Signed SHAP bars around a centre line: right (attack colour) pushes towards Attack, left (normal
    colour) towards Normal. Width is |value| over the largest |value| of the row. Text says it too."""
    if not items:
        return ""
    biggest = max(abs(i["value"]) for i in items) or 1.0
    rows = ""
    for i in items:
        up = i["direction"] == "towards_attack"
        side = "up" if up else "down"
        width = 50 * abs(i["value"]) / biggest
        shown = "" if i["feature_value"] is None else f"<small>= {escape(str(i['feature_value']))}</small>"
        word = tr("insp.pushes_attack") if up else tr("insp.pushes_normal")
        why = f'<div class="sx-shap-why">{escape(i["reason"])}</div>' if i["reason"] else ""
        rows += (
            f'<div class="sx-shap-row"><div class="sx-shap-name">{escape(i["feature"])}{shown}</div>'
            f'<div class="sx-shap-val {side}">{i["value"]:+.2f}</div>'
            f'<div class="sx-shap-track" role="img" aria-label="{escape(i["feature"])}: {escape(word)}">'
            f'<div class="sx-shap-bar {side}" style="width:{width:.1f}%"></div></div>{why}</div>'
        )
    axis = (f'<div class="sx-shap-axis"><span>{escape(tr("insp.towards_normal"))}</span>'
            f'<span>{escape(tr("insp.towards_attack"))}</span></div>')
    return f'<div class="sx-shap">{axis}{rows}</div>'
