"""About page: what SentinelAI is, how it is built, and its limits."""

import styles as ui


def render() -> None:
    with ui.section_container(0):
        ui.html(ui.section("", "About", "About SentinelAI",
                           "A hackathon prototype of an AI-powered intrusion detection system.", first=True))
        ui.html(
            '<div class="sx-card"><p>SentinelAI classifies network connection records as <b>Normal</b> or <b>Attack</b>. '
            "It uses a machine learning model trained on the public NSL-KDD dataset. Upload a CSV and the model "
            "scores every connection.</p></div>"
        )

    with ui.section_container(1):
        ui.html(ui.section("01", "Architecture", "How it works"))
        ui.html(
            '<div class="sx-groups">'
            '<div class="sx-card sx-group"><h5>Dashboard</h5><p>This Streamlit app. It sends your file to the API '
            "and displays the answer. It never loads the model itself.</p></div>"
            '<div class="sx-card sx-group"><h5>FastAPI</h5><p>Checks the CSV (columns, types, limits), runs the model, '
            "stores a summary of each analysis in SQLite and serves the evaluation metrics.</p></div>"
            '<div class="sx-card sx-group"><h5>Model pipeline</h5><p>One scikit-learn pipeline: preprocessing and the '
            "selected classifier, saved together so training and prediction transform data the same way.</p></div>"
            "</div>"
        )

    with ui.section_container(2):
        ui.html(ui.section("02", "Limits", "Read results with these limits in mind"))
        ui.html(ui.notice(
            "warn", "alert", "Known limits",
            ui.bullet_list([
                "NSL-KDD is a historical, research dataset. Real networks today look different.",
                "There is no live packet capture. The app only scores the CSV rows you upload.",
                "The Attack score is the model's raw output, not a calibrated probability.",
                "A row is labeled Attack when its score is at or above the threshold chosen on validation data.",
                "Fonts: Inter and JetBrains Mono, SIL Open Font License, served locally.",
            ]),
        ))
