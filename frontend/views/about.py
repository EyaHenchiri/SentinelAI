"""About page: what SentinelAI is, how a scan travels through it, and its limits."""

import styles as ui


def render() -> None:
    ui.html(ui.title_row(
        "About",
        "SentinelAI labels network connection records Normal or Attack with a model trained on NSL-KDD. "
        "A hackathon prototype.",
    ))
    journey = (
        "<ol style='margin:0;padding-left:20px;color:var(--muted)'>"
        "<li><b>You upload a CSV</b> on the Scan page. This console only talks to the API; it never loads the model.</li>"
        "<li><b>The API checks the file</b>: the 41 columns, their types, 10 MB and 50,000 rows at most.</li>"
        "<li><b>One scikit-learn pipeline</b> (preprocessing and the selected classifier, saved together) scores "
        "every row. A score at or above the threshold means Attack.</li>"
        "<li><b>The API stores the scan</b> in SQLite: the summary and, per row, the label and the scores. "
        "Your traffic features are not stored.</li>"
        "<li><b>You review and export</b> it on the Scan and History pages, as CSV or as a PDF report.</li></ol>"
    )
    limits = ui.bullet_list([
        "NSL-KDD is a historical research dataset. Real networks today look different.",
        "There is no live capture: only the CSV rows you upload are scored.",
        "The Detection score is the model's raw output, not a calibrated probability.",
        "The threshold was chosen on validation data, before the final test.",
        "The colour theme is shared by everyone using the same server (a Streamlit limit).",
        "Fonts: Public Sans and JetBrains Mono, SIL Open Font License, served locally.",
    ])
    ui.html(f'<div class="sx-duo">{ui.panel(journey, "How a scan travels")}{ui.panel(limits, "Limits")}</div>')
