"""About page: what SentinelAI is, how a scan travels through it, and its limits. Texts from i18n.t()."""

import styles as ui
from i18n import t as tr


def render() -> None:
    ui.html(ui.title_row(tr("about.title"), tr("about.intro")))
    journey = ("<ol style='margin:0;padding-left:20px;color:var(--muted)'>"
               + "".join(f"<li>{tr(f'about.j{i}')}</li>" for i in range(1, 6)) + "</ol>")
    limits = ui.bullet_list([tr(f"about.l{i}") for i in range(1, 8)])
    ui.html(f'<div class="sx-duo">{ui.panel(journey, tr("about.journey"))}{ui.panel(limits, tr("about.limits"))}</div>')
