"""About page: what SentinelAI is, how it is built, and its limits."""

import styles as ui


def render() -> None:
    ui.html(ui.section("About SentinelAI", "A hackathon prototype of an AI-powered intrusion detection system."))
    ui.html(
        '<div class="sx-card"><p>SentinelAI classifies network connection records as <b>Normal</b> or <b>Attack</b>. '
        "It uses a machine learning model trained on the public NSL-KDD dataset. Upload a CSV and the model "
        "scores every connection.</p></div>"
    )

    ui.html(ui.section("How it works"))
    ui.html(
        '<div class="sx-groups">'
        '<div class="sx-card sx-group"><h5>Dashboard</h5><p>This Streamlit app. It sends your file to the API '
        "and displays the answer. It never loads the model itself.</p></div>"
        '<div class="sx-card sx-group"><h5>FastAPI</h5><p>Checks the CSV (columns, types, limits), runs the model, '
        "stores a summary of each analysis in SQLite.</p></div>"
        '<div class="sx-card sx-group"><h5>Model pipeline</h5><p>One scikit-learn pipeline: preprocessing and the '
        "selected classifier, saved together so training and prediction transform data the same way.</p></div>"
        "</div>"
    )

    ui.html(ui.section("Limits"))
    ui.html(ui.notice(
        "warn", "alert", "Read results with these limits in mind",
        ui.bullet_list([
            "NSL-KDD is a historical, research dataset. Real networks today look different.",
            "There is no live packet capture. The app only scores the CSV rows you upload.",
            "The Attack score is the model's raw output, not a calibrated probability.",
            "A row is labeled Attack when its score is at or above the threshold chosen on validation data.",
        ]),
    ))
