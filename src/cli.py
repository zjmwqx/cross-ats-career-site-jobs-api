import argparse
import asyncio
import csv
import json
from pathlib import Path

from .fetcher import collect
from .feed_client import fetch_feed_jobs
from .preview import preview
from .records import FIELDS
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
        writer = csv.DictWriter(f, fieldnames=list(FIELDS))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: csv_cell(v) for k, v in row.items()})


async def main(argv=None):
    p = argparse.ArgumentParser(description="Export indexed tech jobs, authorized ATS boards or a free preview.")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--demo", action="store_true", help="Run the free synthetic preview")
    group.add_argument("--query", help="Search the pre-indexed jobs feed")
    group.add_argument("--boards", help="Comma-separated provider:slug pairs. Supplying these confirms your authorization.")
    p.add_argument("--out-dir", type=Path, default=Path("work/out"))
    p.add_argument("--max-total-jobs", type=int, default=500)
    args = p.parse_args(argv)
    boards = []
    if args.boards is not None:
        for pair in args.boards.split(","):
            provider, sep, slug = pair.strip().partition(":")
            if not sep:
                p.error("Each board must use provider:slug")
            boards.append({"provider": provider, "slug": slug})
    value = {"boards": boards, "authorized": bool(boards), "demoMode": args.demo,
             "maxTotalJobs": args.max_total_jobs}
    if args.query is not None:
        value["query"] = args.query
    settings = parse_input(value)
    if settings.demo:
        summary = preview(settings)
        rows = summary.pop("rows")
    elif settings.mode == "feed":
        rows, meta = await fetch_feed_jobs(settings, settings.total)
        summary = {"mode": "feed", "demo": False, "exported": len(rows), "indexMeta": meta}
    else:
        rows, statuses = await collect(settings, settings.total)
        summary = {"mode": "direct", "demo": False, "exported": len(rows), "boards": statuses}
    export(args.out_dir, rows, summary)
    print(f"Exported {len(rows)} jobs to {args.out_dir}")


if __name__ == "__main__":
    asyncio.run(main())
