import json
from pathlib import Path

from .fetcher import now
from .parsers import matches, normalize
from .records import record_hash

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
                row.update(sourceApiUrl=None, companyName="Example Robotics", enrichmentSource="synthetic")
                row.update(job.get("fictionalEnrichment", {}))
                row["recordHash"] = record_hash(row)
                selected.append(row)
        rows.extend(selected[:settings.per_board])
    rows = rows[:settings.total]
    return {"mode": "demo", "demo": True, "source": "fictional offline fixtures", "datasetItems": 0,
            "previewCount": len(rows), "rows": rows}
