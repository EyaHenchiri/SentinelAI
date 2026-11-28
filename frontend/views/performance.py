"""AI Performance page. Real metrics come from GET /metrics (step 5); nothing is shown until then."""

import styles as ui


def render() -> None:
    ui.html(ui.section(
        "AI performance",
        "Validation and final test results of the trained model, read from the API.",
    ))
    ui.html(ui.empty_state(
        "Not yet evaluated",
        "Metrics will be loaded from the API (GET /metrics). Until then this page shows no numbers.",
        icon_name="clock",
    ))
