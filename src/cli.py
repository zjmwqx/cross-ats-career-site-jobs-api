import argparse
import asyncio
import csv
import json
from pathlib import Path

from .fetcher import collect
from .preview import preview
from .settings import parse_input


def csv_cell(value):
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        value = json.dumps(value, ensure_ascii=False)
    if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@"))
                                   or value.startswith(("\t", "\r", "\n"))):
        return "'" + value
    return value


def export(out, rows, summary):
    out.mkdir(parents=True, exist_ok=True)
    for name, data in (("jobs", rows), ("summary", summary)):
        (out / (name + ".json")).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    with (out / "jobs.csv").open("w", encoding="utf-8-sig", newline="") as f:
        schema = Path(__file__).resolve().parents[1] / ".actor" / "dataset_schema.json"
        fields = list(json.loads(schema.read_text(encoding="utf-8"))["fields"]["properties"])
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: csv_cell(v) for k, v in row.items()})


async def main(argv=None):
    p = argparse.ArgumentParser(description="Export authorized public ATS boards or an offline synthetic preview.")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--demo", action="store_true", help="Run the free synthetic preview")
    group.add_argument("--boards", help="Comma-separated provider:slug pairs. Supplying these confirms your authorization.")
    p.add_argument("--out-dir", type=Path, default=Path("work/out"))
    p.add_argument("--max-total-jobs", type=int, default=500)
    args = p.parse_args(argv)
    boards = []
    if args.boards:
        for pair in args.boards.split(","):
            provider, sep, slug = pair.strip().partition(":")
            if not sep:
                p.error("Each board must use provider:slug")
            boards.append({"provider": provider, "slug": slug})
    settings = parse_input({"boards": boards, "authorized": bool(boards), "maxTotalJobs": args.max_total_jobs})
    if settings.demo:
        summary = preview(settings)
        rows = summary.pop("rows")
    else:
        rows, statuses = await collect(settings, settings.total)
        summary = {"demo": False, "exported": len(rows), "boards": statuses}
    export(args.out_dir, rows, summary)
    print(f"Exported {len(rows)} jobs to {args.out_dir}")


if __name__ == "__main__":
    asyncio.run(main())
