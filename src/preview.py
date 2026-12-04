import json
from pathlib import Path

from .fetcher import now
from .parsers import matches, normalize

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "synthetic.json"


def preview(settings):
    fixtures = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    captured = now()
    rows = []
    for provider, payload in fixtures.items():
        jobs = payload if provider == "lever" else payload["jobs"]
        selected = []
        for job in jobs:
            row = normalize(provider, "synthetic-demo", job, captured)
            if row and matches(row, settings):
                row["sourceApiUrl"] = None
                selected.append(row)
        rows.extend(selected[:settings.per_board])
    rows = rows[:settings.total]
    return {"demo": True, "source": "fictional offline fixtures", "datasetItems": 0,
            "previewCount": len(rows), "rows": rows}
